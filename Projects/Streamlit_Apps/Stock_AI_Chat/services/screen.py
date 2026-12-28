"""The deterministic screen: fixed rules -> buy candidate / watch / avoid.

Framework of record:
  1. quality filter - high debt, falling profits or thin margins are OUT first;
  2. the rest are scored on valuation (PE vs sector), trend (DMAs, RSI,
     momentum) and the market regime - fixed weights, no LLM anywhere;
  3. every row carries reasons, an exit level and a position size cap.

The LLM's only job (in the chatbot and the brief) is to explain this output.
Units: fundamentals arrive as FRACTIONS (growth 0.21 = +21%); pulse PE and
day_change_pct are plain numbers.
"""
from services import technicals

BUY_MIN = 60
WATCH_MIN = 40
_SIZE_BY_REGIME = {"positive": 8.0, "mixed": 5.0, "negative": 3.0}


def _f(v):
    try:
        f = float(v)
        return None if f != f else f
    except (TypeError, ValueError):
        return None


# ------------------------------------------------------------------ regime
def regime(macro_row, nifty, fii):
    """(label, reasons): positive / mixed / negative from Nifty trend, VIX,
    FII/DII flows. Missing inputs simply don't vote."""
    votes, why = 0, []
    if nifty.get("nifty_above_50dma") is not None:
        d = nifty.get("nifty_dist_50dma_pct") or 0.0
        if nifty["nifty_above_50dma"]:
            votes += 1
            why.append(f"Nifty {d:+.1f}% above its 50-DMA")
        else:
            votes -= 1
            why.append(f"Nifty {d:+.1f}% below its 50-DMA")
    vix = _f((macro_row or {}).get("vix"))
    if vix is not None:
        if vix <= 15:
            votes += 1
            why.append(f"India VIX calm at {vix:.1f}")
        elif vix >= 20:
            votes -= 1
            why.append(f"India VIX elevated at {vix:.1f}")
        else:
            why.append(f"India VIX neutral at {vix:.1f}")
    rows = (fii or {}).get("rows") or []
    if rows:
        net = sum(r.get("fii_cr") or 0.0 for r in rows)
        if net > 0:
            votes += 1
            why.append(f"FII net buyers of Rs {net:,.0f} cr recently")
        elif net < 0:
            votes -= 1
            why.append(f"FII net sellers of Rs {abs(net):,.0f} cr recently")
    if votes >= 2:
        label = "positive"
    elif votes <= -2:
        label = "negative"
    else:
        label = "mixed"
    if not why:
        why = ["regime signals unavailable - scored on stock factors alone"]
    return label, why


# ------------------------------------------------------------------- scoring
def score_stock(row, fund, tech, sector_pe, regime_label):
    """One stock -> {status, score, reasons, exit_level, size_limit_pct}.

    row: pulse-table row; fund: fundamentals dict; tech: technicals.compute();
    sector_pe: mean trailing PE of the stock's sector (None if unknown)."""
    close = _f(row.get("close"))
    pe = _f(row.get("trailing_pe"))
    roe = _f(fund.get("roe"))
    rg = _f(fund.get("revenue_growth"))
    eg = _f(fund.get("earnings_growth"))
    pm = _f(fund.get("profit_margin"))
    de = _f(fund.get("debt_to_equity"))
    if de is not None:
        de = de / 100.0   # the ingested snapshot ships debt/equity as a percent (105.3 = 1.05x)
    score, why = 50, []

    # quality filter first: weak companies never become candidates
    weak = []
    if de is not None and de > 2.0:
        weak.append(f"high debt (D/E {de:.1f}x)")
    if eg is not None and eg < -0.10:
        weak.append(f"profits falling ({eg * 100:+.0f}% YoY)")
    if pm is not None and pm < 0.02:
        weak.append(f"thin margins ({pm * 100:.1f}%)")

    # valuation
    if pe and sector_pe:
        if pe < sector_pe * 0.85:
            score += 15
            why.append(f"cheap vs sector (PE {pe:.0f} vs {sector_pe:.0f})")
        elif pe < sector_pe:
            score += 8
            why.append(f"below-sector PE ({pe:.0f} vs {sector_pe:.0f})")
        elif pe > sector_pe * 1.25:
            score -= 12
            why.append(f"expensive vs sector (PE {pe:.0f} vs {sector_pe:.0f})")
        else:
            score -= 4
            why.append(f"slightly rich PE ({pe:.0f} vs {sector_pe:.0f})")

    # quality bonuses
    if roe is not None and roe >= 0.15:
        score += 8
        why.append(f"strong ROE {roe * 100:.0f}%")
    if rg is not None and rg >= 0.15:
        score += 7
        why.append(f"revenue +{rg * 100:.0f}% a year")
    if eg is not None and eg >= 0.10:
        score += 7
        why.append(f"earnings +{eg * 100:.0f}% a year")

    # trend
    d50 = tech.get("dist_sma50_pct")
    if d50 is not None:
        if d50 >= 0:
            score += 8
            why.append(f"above 50-DMA ({d50:+.1f}%)")
        else:
            score -= 8
            why.append(f"below 50-DMA ({d50:+.1f}%)")
    d200 = tech.get("dist_sma200_pct")
    if d200 is not None:
        if d200 >= 0:
            score += 8
            why.append(f"above 200-DMA ({d200:+.1f}%)")
        else:
            score -= 10
            why.append(f"below 200-DMA ({d200:+.1f}%)")
    golden = tech.get("golden")
    if golden is True:
        score += 6
        why.append("50-DMA over 200-DMA (golden-cross state)")
    elif golden is False:
        score -= 6
        why.append("50-DMA under 200-DMA")
    r = tech.get("rsi14")
    if r is not None:
        if 50 <= r <= 68:
            score += 6
            why.append(f"RSI {r:.0f} - healthy momentum")
        elif r > 72:
            score -= 6
            why.append(f"RSI {r:.0f} - overbought")
        elif r < 35:
            score -= 4
            why.append(f"RSI {r:.0f} - weak momentum")
    t55 = tech.get("trend_5v5_pct")
    if t55 is not None:
        if t55 > 0:
            score += 4
            why.append(f"5-day momentum +{t55:.1f}%")
        else:
            score -= 4
            why.append(f"5-day momentum {t55:.1f}%")
    vz = tech.get("volume_z")
    if vz is not None and vz >= 2:
        why.append(f"volume spike ({vz:.1f}x normal) - check the news")

    # regime tilt
    if regime_label == "positive":
        score += 6
    elif regime_label == "negative":
        score -= 8
    score = int(max(0, min(100, score)))

    if weak:
        status = "avoid"
        why = weak + why
    elif score >= BUY_MIN:
        status = "buy candidate"
    elif score >= WATCH_MIN:
        status = "watch"
    else:
        status = "avoid"

    exit_level = None
    if close:
        low20 = tech.get("low_20d")
        floor = close * 0.88                      # never wider than -12%
        swing = low20 * 0.99 if low20 else 0.0    # just under the 20-session low
        exit_level = round(round(max(swing, floor) / 0.05) * 0.05, 2) if swing else round(floor, 2)

    base = _SIZE_BY_REGIME.get(regime_label, 5.0)
    if status == "watch":
        size = base / 2
    elif status == "avoid":
        size = 0.0
    else:
        size = base
    if status != "avoid" and pe and sector_pe and pe > sector_pe * 1.25:
        size = round(size / 2, 1)                 # expensive names get half size
    return {"status": status, "score": score, "reasons": why,
            "exit_level": exit_level, "size_limit_pct": size}


# ------------------------------------------------------------------ full run
def run(dfp, syms, fundamentals, candles_fn, macro_row, nifty=None, fii=None):
    """Screen the whole pulse table.

    dfp: pulse DataFrame (is_current rows); syms: symbols() list;
    fundamentals(symbol)->dict; candles_fn(symbol)->DataFrame.
    Returns {regime, regime_why, rows:[{symbol, short, sector, tech, ...}]}.
    """
    lbl, lbl_why = regime(macro_row, nifty or {}, fii or {})
    tmp = dfp.copy()
    tmp["pe_num"] = pd_to_num(tmp.get("trailing_pe"))
    sector_pe = tmp.dropna(subset=["pe_num"]).groupby("sector")["pe_num"].mean().to_dict()
    rows = []
    for s in syms:
        match = dfp[dfp["symbol"] == s["symbol"]]
        if match.empty:
            continue
        r = match.iloc[0]
        try:
            tech = technicals.compute(candles_fn(s["symbol"]))
        except Exception:  # noqa: BLE001 - a stock with no candles still gets scored
            tech = {}
        fund = fundamentals(s["symbol"]) or {}
        res = score_stock(r, fund, tech, sector_pe.get(s["sector"]), lbl)
        rows.append({"symbol": s["symbol"], "short": s["short"], "sector": s["sector"],
                     "tech": tech, **res})
    rows.sort(key=lambda x: x["score"], reverse=True)
    return {"regime": lbl, "regime_why": lbl_why, "rows": rows}


def pd_to_num(series):
    """NaN-safe numeric cast for a pandas Series (keeps screen import-light)."""
    import pandas as pd
    try:
        return pd.to_numeric(series, errors="coerce")
    except Exception:  # noqa: BLE001
        return series
