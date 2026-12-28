"""Market-regime inputs for the screening layer.

Two live inputs, both fail-safe (a failure loses one regime signal, never a
page or an answer):
  - Nifty 50 trend: Yahoo chart API (^NSEI), the same proven route the app
    already uses everywhere.
  - FII/DII cash flows: NSE's public fii-dii JSON. NSE blocks non-browser
    clients aggressively, so this is best effort by design - when it returns
    nothing the regime simply runs on the other signals.
"""
import requests

FII_URL = "https://www.nseindia.com/api/fiidiiTradeReact"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.nseindia.com/reports/fii-dii",
}
TIMEOUT = 8


def nifty_regime(candles_fn, days=400):
    """Nifty trend state off daily closes via candles_fn(symbol, days)
    (services.yahoo.candles). {} on any failure."""
    try:
        df = candles_fn("^NSEI", days=days)
    except Exception:  # noqa: BLE001 - regime input must never raise
        return {}
    if df is None or df.empty or len(df) < 210:
        return {}
    c = df["close"].astype(float).reset_index(drop=True)
    last = float(c.iloc[-1])
    out = {"nifty_close": round(last, 1)}
    if len(c) >= 50:
        s50 = float(c.tail(50).mean())
        out["nifty_sma50"] = round(s50, 1)
        out["nifty_above_50dma"] = bool(last > s50)
        out["nifty_dist_50dma_pct"] = round((last / s50 - 1) * 100, 1)
    if len(c) >= 200:
        s200 = float(c.tail(200).mean())
        out["nifty_sma200"] = round(s200, 1)
        out["nifty_above_200dma"] = bool(last > s200)
        out["nifty_dist_200dma_pct"] = round((last / s200 - 1) * 100, 1)
    if len(c) >= 22:
        out["nifty_ret_1m_pct"] = round((last / float(c.iloc[-22]) - 1) * 100, 1)
    return out


def _cr(v):
    """'1,234.56' / 1234.56 -> float; None when not parseable."""
    try:
        return float(str(v).replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def fii_dii(days=5):
    """Recent FII/DII cash-segment net flows (Rs crore) from NSE; {} when blocked."""
    try:
        s = requests.Session()
        s.get("https://www.nseindia.com", headers=HEADERS, timeout=TIMEOUT)  # cookie warm-up
        r = s.get(FII_URL, headers=HEADERS, timeout=TIMEOUT)
        if r.status_code != 200:
            return {}
        rows = r.json()
    except Exception:  # noqa: BLE001 - blocked/unreachable -> no signal
        return {}
    if not isinstance(rows, list):
        return {}
    out = []
    for row in rows[:days]:
        if not isinstance(row, dict):
            continue
        fii = _cr(row.get("fiiinpvalue") or row.get("fiiinpVal") or row.get("fii_value"))
        dii = _cr(row.get("diipvalue") or row.get("diiinpVal") or row.get("dii_value"))
        if fii is None and dii is None:
            continue
        out.append({"date": str(row.get("date") or "")[:10],
                    "fii_cr": fii or 0.0, "dii_cr": dii or 0.0})
    return {"rows": out}
