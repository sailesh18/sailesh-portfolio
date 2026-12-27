"""Live Yahoo Finance price poller for Stock AI Chat.

A single daemon thread REST-polls the Yahoo chart API (services/yahoo.py) for
every portfolio holding into a process-wide snapshot. Streamlit reruns and
fragment refreshes only read the shared snapshot - they never block on the
network. The old SmartAPI WebSocket feed is gone with Angel One; a gentle poll
every POLL_INTERVAL seconds (with a polite gap between symbols) is plenty for
a 5-second UI bridge and keeps Yahoo's shared-IP rate limits happy.
"""
import threading
import time

from .yahoo import norm_symbol, quote as _quote

POLL_INTERVAL = 30.0        # seconds between full portfolio polls
POLITE_GAP = 0.5            # seconds between per-symbol quote calls
TICK_MAX_AGE = 300.0       # ticks older than this are ignored by merge_live

_STATE = {
    "lock": threading.Lock(),
    "thread": None,          # the singleton worker thread
    "symbols": {},           # yahoo symbol -> display symbol
    "ticks": {},             # yahoo symbol -> {"ltp": float, "ts": epoch}
    "source": "off",         # off | poll
    "last_tick": 0.0,
}


def ensure_feed(records):
    """Start (or re-target) the singleton poller. Safe to call on every rerun."""
    symbols = {str(r.get("symbol") or norm_symbol(r.get("tradingsymbol", ""))):
               str(r.get("tradingsymbol") or "")
               for r in (records or [])}
    symbols.pop("", None)
    if not symbols:
        return
    with _STATE["lock"]:
        _STATE["symbols"] = symbols
        thread = _STATE["thread"]
    if thread is None or not thread.is_alive():
        t = threading.Thread(target=_worker, daemon=True, name="yahoo-live-feed")
        with _STATE["lock"]:
            _STATE["thread"] = t
        t.start()


def live_snapshot():
    """Copy of {symbol: {ltp, ts}} plus feed source / last-tick time for the UI."""
    with _STATE["lock"]:
        return {"ticks": dict(_STATE["ticks"]), "source": _STATE["source"],
                "last_tick": _STATE["last_tick"]}


def merge_live(records, totals, snap):
    """Overlay polled LTPs onto holdings rows; recompute value/P&L columns."""
    ticks = (snap or {}).get("ticks") or {}
    now = time.time()
    out = []
    for r in records:
        r = dict(r)
        tok = str(r.get("symbol") or "")
        t = ticks.get(tok)
        if t and t.get("ltp") and now - float(t.get("ts") or 0) < TICK_MAX_AGE:
            ltp = float(t["ltp"])
            qty = float(r.get("quantity") or 0)
            avg = float(r.get("averageprice") or 0)
            close = float(r.get("close") or 0)
            r["ltp"] = ltp
            if qty:
                r["current"] = ltp * qty
                r["day_pnl"] = (ltp - close) * qty
                r["day_pct"] = (ltp / close - 1) * 100 if close else 0.0
                r["pnl"] = (ltp - avg) * qty
                r["pnl_pct"] = (ltp / avg - 1) * 100 if avg else 0.0
        out.append(r)
    invested = sum(float(r.get("invested") or 0) for r in out)
    current = sum(float(r.get("current") or 0) for r in out)
    merged = dict(totals or {})
    merged["current"] = current
    if invested:
        merged["pnl"] = current - invested
        merged["pnl_pct"] = (current / invested - 1) * 100
    merged["day_pnl"] = sum(float(r.get("day_pnl") or 0) for r in out)
    return out, merged


# ------------------------------------------------------------------ worker
def _worker():
    """Own the poller for the life of the app process."""
    while True:
        with _STATE["lock"]:
            symbols = dict(_STATE["symbols"])
        if symbols:
            landed = False
            for ysym in symbols:
                try:
                    q = _quote(ysym) or {}
                    ltp = float(q.get("ltp") or 0)
                    if ltp > 0:
                        with _STATE["lock"]:
                            _STATE["ticks"][ysym] = {"ltp": ltp, "ts": time.time()}
                        landed = True
                except Exception:  # noqa: BLE001 - one symbol failing must not stop the rest
                    pass
                time.sleep(POLITE_GAP)      # stay under Yahoo's rate limits
            if landed:
                with _STATE["lock"]:
                    _STATE["source"] = "poll"
                    _STATE["last_tick"] = time.time()
        time.sleep(POLL_INTERVAL)
