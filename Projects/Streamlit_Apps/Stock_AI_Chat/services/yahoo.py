"""Yahoo Finance market data + UC-volume portfolio store for Stock AI Chat.

The Angel One SmartAPI is gone; this module is the drop-in data provider:
  - quotes & candles: Yahoo Finance chart API (query1.finance.yahoo.com/v8),
    no key or login - the same route the MDIF pipeline uses.
  - symbol search:    Yahoo search API (/v1/finance/search), NSE equities (.NS).
  - portfolio:        YOUR holdings (symbol, qty, cost per share) in one JSON
    file on a Unity Catalog volume (workspace.stock_ai_chat.data), read and
    written over the /api/2.0/fs/files REST route with the app's own
    service principal.
"""
import datetime as dt
import json
import threading
import time

import pandas as pd
import requests
from databricks.sdk import WorkspaceClient

CHART_URL = "https://query1.finance.yahoo.com/v8/finance/chart"
SEARCH_URL = "https://query1.finance.yahoo.com/v1/finance/search"
# exact UA of the proven MDIF yahoo_api source (runs daily in production)
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}
PORTFOLIO_PATH = "/Volumes/workspace/stock_ai_chat/data/portfolio.json"

# common index / commodity aliases a user or the model may type in plain caps
INDEX_ALIASES = {
    "NIFTY": "^NSEI", "NIFTY50": "^NSEI", "NIFTY-50": "^NSEI", "NIFTY500": "^NSEI",
    "SENSEX": "^BSESN", "BANKNIFTY": "^NSEBANK", "BANK-NIFTY": "^NSEBANK",
    "VIX": "^INDIAVIX", "INDIAVIX": "^INDIAVIX", "USDINR": "USDINR=X",
    "USD-INR": "USDINR=X", "CRUDE": "CL=F", "BRENT": "BZ=F", "GOLD": "GC=F",
}

_RANGE_BY_DAYS = ((31, "1mo"), (95, "3mo"), (190, "6mo"), (380, "1y"), (10**6, "2y"))
POLITE_GAP = 0.35             # seconds between per-symbol quote calls


class DataUnavailable(RuntimeError):
    """Market data or the portfolio store could not be reached."""


# ------------------------------------------------------------------ internals
_client_lock = threading.Lock()
_client = None


def _wclient():
    """One WorkspaceClient for the process (auth headers for the files API)."""
    global _client
    with _client_lock:
        if _client is None:
            _client = WorkspaceClient()
        return _client


def _files_api(method, data=None, path=PORTFOLIO_PATH, timeout=30):
    """One call against the UC volume files API (runs as the app SP)."""
    w = _wclient()
    resp = requests.request(method, w.config.host.rstrip("/") + "/api/2.0/fs/files" + path,
                            data=data, headers=w.config.authenticate(), timeout=timeout)
    if resp.status_code == 404 and method == "GET":
        return None                       # no portfolio file yet - not an error
    if resp.status_code >= 400:
        raise DataUnavailable(f"Volume {method} failed (HTTP {resp.status_code}): "
                               f"{resp.text[:180]}")
    return resp


def _chart(symbol, params, _retries=3):
    """GET the chart API and return result[0]; raise DataUnavailable on failure.

    Yahoo throttles by IP (Databricks egress IPs are shared), so 429/5xx get an
    exponential backoff before giving up."""
    for attempt in range(_retries + 1):
        try:
            r = requests.get(f"{CHART_URL}/{requests.utils.quote(str(symbol))}",
                             params=params, headers=HEADERS, timeout=20)
        except requests.RequestException as exc:
            if attempt >= _retries:
                raise DataUnavailable(f"Yahoo Finance request failed: {exc}") from exc
            time.sleep(2)
            continue
        if r.status_code == 404:
            raise DataUnavailable(f"'{symbol}' not found on Yahoo Finance "
                                   "(delisted or wrong ticker?)")
        if r.status_code in (429, 500, 502, 503) and attempt < _retries:
            time.sleep(2 + 2 * attempt)             # 2s, 4s, 6s backoff
            continue
        if r.status_code == 429:
            raise DataUnavailable("Yahoo Finance rate limit hit - wait a minute "
                                   "and refresh.")
        if r.status_code != 200:
            raise DataUnavailable(f"Yahoo Finance chart API returned HTTP {r.status_code}")
        body = r.json().get("chart") or {}
        if body.get("error") or not body.get("result"):
            raise DataUnavailable(f"Yahoo Finance returned no data for '{symbol}'")
        return body["result"][0]
    raise DataUnavailable(f"Yahoo Finance request failed for '{symbol}'")


def norm_symbol(raw):
    """Normalize anything typed or model-supplied into a Yahoo symbol."""
    s = str(raw).upper().strip()
    if s in INDEX_ALIASES:
        return INDEX_ALIASES[s]
    if s.startswith("^") or "=" in s or s.endswith((".NS", ".BO")):
        return s
    return f"{s}.NS"


def display_symbol(yahoo_symbol):
    """HDFCBANK.NS -> HDFCBANK (indices keep their ^ prefix)."""
    s = str(yahoo_symbol).upper()
    return s[:-3] if s.endswith(".NS") else s


# --------------------------------------------------------------- portfolio CRUD
def load_portfolio():
    """The saved holdings list: [{symbol, name, qty, cost, added_ts}]."""
    resp = _files_api("GET")
    try:
        rows = json.loads(resp.content) if resp is not None else []
    except ValueError:
        raise DataUnavailable("portfolio.json is not valid JSON - fix or delete it "
                              "under /Volumes/workspace/stock_ai_chat/data/")
    if not isinstance(rows, list):
        raise DataUnavailable("portfolio.json must contain a JSON list")
    return [r for r in rows if r.get("symbol") and float(r.get("qty") or 0) > 0]


def save_portfolio(rows):
    _files_api("PUT", data=json.dumps(rows, indent=2).encode("utf-8"))


def add_holding(symbol, name="", qty=0.0, cost=0.0):
    """Add shares of a Yahoo symbol; re-adding averages the cost up weighted."""
    ysym = norm_symbol(symbol)
    qty, cost = float(qty), float(cost)
    if qty <= 0:
        raise ValueError("quantity must be positive")
    if cost < 0:
        raise ValueError("cost cannot be negative")
    rows = load_portfolio()
    for r in rows:
        if norm_symbol(r["symbol"]) == ysym:
            total = float(r["qty"]) + qty
            r["cost"] = (float(r["qty"]) * float(r["cost"]) + qty * cost) / total
            r["qty"] = total
            if name:
                r["name"] = name
            break
    else:
        rows.append({"symbol": ysym, "name": name or display_symbol(ysym), "qty": qty,
                     "cost": cost, "added_ts": dt.datetime.now(dt.timezone.utc).isoformat()})
    save_portfolio(rows)


def update_holding(symbol, qty, cost):
    """Overwrite qty / cost per share for one holding."""
    ysym = norm_symbol(symbol)
    qty, cost = float(qty), float(cost)
    if qty <= 0:
        raise ValueError("quantity must be positive")
    if cost < 0:
        raise ValueError("cost cannot be negative")
    rows = load_portfolio()
    for r in rows:
        if norm_symbol(r["symbol"]) == ysym:
            r["qty"], r["cost"] = qty, cost
            break
    else:
        raise ValueError(f"'{symbol}' is not in the portfolio")
    save_portfolio(rows)


def remove_holding(symbol):
    """Drop one holding from the portfolio file."""
    ysym = norm_symbol(symbol)
    rows = load_portfolio()
    kept = [r for r in rows if norm_symbol(r["symbol"]) != ysym]
    if len(kept) == len(rows):
        raise ValueError(f"'{symbol}' is not in the portfolio")
    save_portfolio(kept)


# ------------------------------------------------------------------ market data
def search(query, limit=8):
    """NSE equity matches for a free-text company name or ticker."""
    try:
        r = requests.get(SEARCH_URL, params={"q": str(query)[:40], "quotesCount": 12,
                                             "newsCount": 0, "listsCount": 0},
                         headers=HEADERS, timeout=15)
    except requests.RequestException:
        return []
    if r.status_code != 200:
        return []
    out = []
    for q in r.json().get("quotes") or []:
        sym = str(q.get("symbol") or "")
        if q.get("quoteType") == "EQUITY" and sym.endswith(".NS"):
            out.append({"symbol": sym[:-3], "yahoo": sym,
                        "name": q.get("shortname") or q.get("longname") or sym})
            if len(out) >= limit:
                break
    return out


def search_best(query):
    """Best NSE match for a token, or None (used for symbol detection)."""
    hits = search(query, limit=6)
    if not hits:
        return None
    q = str(query).upper().strip().rstrip(".NS").rstrip(".")
    for h in hits:
        if h["symbol"] == q:
            return h
    return hits[0]


def quote(symbol):
    """Live quote from the chart-API meta block (no auth needed).

    Same request shape as the proven MDIF source: interval=1d with a 5-day
    period1/period2 window - the meta block carries the live price.
    """
    ysym = norm_symbol(symbol)
    now = int(time.time())
    res = _chart(ysym, {"interval": "1d",
                        "period1": str(now - 5 * 86400), "period2": str(now)})
    m = res.get("meta") or {}
    ltp = float(m.get("regularMarketPrice") or 0.0)
    if ltp <= 0:
        raise DataUnavailable(f"no live price for {ysym}")
    opens = (((res.get("indicators") or {}).get("quote") or [{}])[0].get("open") or [])
    day_open = next((float(v) for v in opens if v is not None), None)
    return {
        "symbol": str(m.get("symbol") or ysym),
        "name": m.get("shortName") or m.get("longName") or "",
        "ltp": ltp,
        "prev_close": float(m.get("previousClose") or m.get("chartPreviousClose") or 0.0),
        "open": day_open or 0.0,
        "high": float(m.get("regularMarketDayHigh") or 0.0),
        "low": float(m.get("regularMarketDayLow") or 0.0),
        "volume": float(m.get("regularMarketVolume") or 0.0),
        "wk52_high": float(m.get("fiftyTwoWeekHigh") or 0.0),
        "wk52_low": float(m.get("fiftyTwoWeekLow") or 0.0),
        "market_time": m.get("regularMarketTime"),
        "exchange": m.get("fullExchangeName") or "NSE",
    }


def candles(symbol, days=370):
    """Daily OHLCV candles as a DataFrame (ts, open, high, low, close, volume)."""
    ysym = norm_symbol(symbol)
    days = max(30, min(int(days), 730))
    now = int(time.time())
    res = _chart(ysym, {"interval": "1d",
                        "period1": str(now - days * 86400), "period2": str(now)})
    ts = res.get("timestamp") or []
    q = ((res.get("indicators") or {}).get("quote") or [{}])[0]
    cols = {"ts": ts, "open": q.get("open") or [], "high": q.get("high") or [],
            "low": q.get("low") or [], "close": q.get("close") or [],
            "volume": q.get("volume") or []}
    n = min(len(v) for v in cols.values())
    if n == 0:
        return pd.DataFrame(columns=["ts", "open", "high", "low", "close", "volume"])
    df = pd.DataFrame({k: v[:n] for k, v in cols.items()})
    df["ts"] = pd.to_datetime(df["ts"], unit="s")
    df = df.dropna(subset=["close"]).reset_index(drop=True)
    for col in ("open", "high", "low", "close", "volume"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


# ------------------------------------------------------------------- analytics
def technicals(df, months=6):
    """Compact metrics from a daily-candle DataFrame (52w stats from the full frame)."""
    if df is None or df.empty:
        return {}
    close = df["close"].dropna()
    if len(close) < 5:
        return {"last_close": round(float(close.iloc[-1]), 2)}

    def sma(n):
        return round(float(close.tail(n).mean()), 2) if len(close) >= n else None

    win = close.tail(max(21, months * 21))

    def ret(trading_days):
        if len(win) > trading_days and float(win.iloc[-trading_days - 1]) > 0:
            return round((float(win.iloc[-1]) / float(win.iloc[-trading_days - 1]) - 1) * 100, 2)
        return None

    hi = float(df["high"].max())
    lo = float(df["low"].min())
    last = float(close.iloc[-1])
    pct = win.pct_change().dropna()
    vol = round(float(pct.std()) * (252 ** 0.5) * 100, 1) if len(pct) > 20 else None
    rsi = None
    if len(close) > 15:
        delta = close.diff().dropna().tail(14)
        up = float(delta.clip(lower=0).mean())
        down = float(-delta.clip(upper=0).mean())
        if down > 0:
            rsi = round(100 - 100 / (1 + up / down), 1)
    return {
        "last_close": round(last, 2),
        "ret_1m": ret(21), "ret_3m": ret(63), "ret_6m": ret(126),
        "hi_52w": round(hi, 2), "lo_52w": round(lo, 2),
        "pct_off_high": round((last / hi - 1) * 100, 1),
        "pct_off_low": round((last / lo - 1) * 100, 1),
        "hi_date": str(df.loc[df["high"].idxmax(), "ts"])[:10],
        "lo_date": str(df.loc[df["low"].idxmin(), "ts"])[:10],
        "sma20": sma(20), "sma50": sma(50), "sma200": sma(200),
        "vol_ann_pct": vol, "rsi14": rsi,
    }


# ------------------------------------------------------------- live portfolio
def holdings():
    """(records, totals) for the saved portfolio, live-priced from Yahoo."""
    records, failures = [], []
    for row in load_portfolio():
        ysym = norm_symbol(row["symbol"])
        try:
            q = quote(ysym)
        except Exception as exc:            # noqa: BLE001 - keep the rest live
            failures.append(f"{display_symbol(ysym)}: {exc}")
            continue
        time.sleep(POLITE_GAP)                 # be polite to the shared IP
        qty = float(row.get("qty") or 0.0)
        cost = float(row.get("cost") or 0.0)
        ltp = float(q["ltp"])
        prev = float(q["prev_close"] or ltp)
        records.append({
            "tradingsymbol": display_symbol(ysym),   # HDFCBANK
            "symbol": ysym,                          # HDFCBANK.NS (API key)
            "name": row.get("name") or q.get("name") or ysym,
            "quantity": qty, "averageprice": cost,
            "ltp": ltp, "close": prev,
            "invested": qty * cost, "current": qty * ltp,
            "day_pnl": (ltp - prev) * qty,
            "day_pct": (ltp / prev - 1) * 100 if prev else 0.0,
            "pnl": (ltp - cost) * qty,
            "pnl_pct": (ltp / cost - 1) * 100 if cost else 0.0,
            "wk52_high": q["wk52_high"], "wk52_low": q["wk52_low"],
        })
    records.sort(key=lambda r: r["pnl_pct"], reverse=True)
    invested = sum(r["invested"] for r in records)
    current = sum(r["current"] for r in records)
    totals = {"invested": invested, "current": current,
              "pnl": current - invested,
              "pnl_pct": (current / invested - 1) * 100 if invested else 0.0,
              "day_pnl": sum(r["day_pnl"] for r in records), "n": len(records)}
    if failures:
        totals["warnings"] = failures
    return records, totals


# --------------------------------------------------------------- prompt context
def context_for(symbol, months=6, detailed=False, held_qty=None, held_avg=None):
    """Markdown context block about one stock, ready for the system prompt."""
    ysym = norm_symbol(symbol)
    disp = display_symbol(ysym)
    q = quote(ysym)
    df = candles(ysym, days=max(190, months * 30 + 40))
    t = technicals(df, months)
    L = [f"## {disp} ({q.get('exchange') or 'NSE'}) - live snapshot"]
    L.append(f"LTP \u20b9{q['ltp']:,.2f} | open \u20b9{q['open']:,.2f} | "
             f"high \u20b9{q['high']:,.2f} | low \u20b9{q['low']:,.2f} | "
             f"prev close \u20b9{q['prev_close']:,.2f} | volume {q['volume']:,.0f}")
    if q.get("wk52_high"):
        L.append(f"52w range \u20b9{q['wk52_low']:,.2f} - \u20b9{q['wk52_high']:,.2f}")
    if t:
        L.append("Returns (close): " + " | ".join(
            f"{lb} {t[k]:+.1f}%" if t.get(k) is not None else f"{lb} n/a"
            for k, lb in (("ret_1m", "1m"), ("ret_3m", "3m"), ("ret_6m", "6m"))))
        if t.get("hi_52w"):
            L.append(f"52w range \u20b9{t['lo_52w']} - \u20b9{t['hi_52w']} "
                     f"(low {t['lo_date']}, high {t['hi_date']}); "
                     f"now {t['pct_off_high']:+.1f}% off high, +{t['pct_off_low']:.1f}% above low")
        smas = [f"SMA{lab} \u20b9{t[k]}" for k, lab in (("sma20", "20"), ("sma50", "50"), ("sma200", "200"))
                if t.get(k) is not None]
        if smas:
            L.append("Moving averages: " + " | ".join(smas))
        extra = []
        if t.get("vol_ann_pct") is not None:
            extra.append(f"annualised vol ~{t['vol_ann_pct']}%")
        if t.get("rsi14") is not None:
            extra.append(f"RSI14 {t['rsi14']}")
        if extra:
            L.append("Risk/technical: " + " | ".join(extra))
    if detailed and not df.empty:
        tail = df.tail(10).reset_index(drop=True)
        segs = []
        for i in range(len(tail)):
            r = tail.iloc[i]
            chg = "" if i == 0 else f" {(r.close / tail.iloc[i - 1].close - 1) * 100:+.1f}%"
            segs.append(f"{str(r.ts)[:10]} \u20b9{r.close:.2f}{chg}")
        L.append("Last sessions (date, close, day change): " + "; ".join(segs))
    if held_qty:
        ltp = float(q.get("ltp") or t.get("last_close") or 0)
        L.append(f"## Your position in {disp}")
        L.append(f"{held_qty:g} shares @ avg \u20b9{held_avg:.2f}; "
                 f"unrealised P&L {(ltp - float(held_avg)) * float(held_qty):+,.0f} \u20b9 "
                 f"({(ltp / float(held_avg) - 1) * 100:+.1f}%)")
    return "\n".join(L)