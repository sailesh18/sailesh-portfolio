"""Live price poller for Stock AI Chat.

A single daemon thread polls every portfolio holding into a process-wide
snapshot. Angel One LTP is the primary source (real broker prices); if the
broker session is unavailable, it falls back to the Yahoo chart API.
Streamlit reruns and fragment refreshes only read the shared snapshot - they
never block on the network.
"""
import threading
import time

from .yahoo import norm_symbol, quote as _quote

POLL_INTERVAL = 6.0         # seconds between full portfolio polls (near-realtime)
POLITE_GAP = 0.5            # seconds between per-symbol Yahoo quote calls
TICK_MAX_AGE = 300.0        # ticks older than this are ignored by merge_live
YAHOO_SKIP_AGE = 12.0       # skip Yahoo for symbols with a tick this fresh
BROKER_RETRY_AFTER = 600.0  # seconds before re-trying Angel One after a failure

_STATE = {
    "lock": threading.Lock(),
    "thread": None,          # the singleton worker thread
    "pairs": {},             # display symbol -> {"token": str|None, "ysym": str}
    "ticks": {},             # display symbol -> {"ltp": float, "ts": epoch}
    "source": "off",         # off | angel | poll
    "last_tick": 0.0,
    "broker_retry_at": 0.0,  # when to try Angel One again after a failure
}


def ensure_feed(records):
    """Start (or re-target) the singleton poller. Safe to call on every rerun."""
    pairs = {}
    for r in (records or []):
        sym = str(r.get("tradingsymbol") or "")
        if not sym:
            continue
        pairs[sym] = {"token": (str(r.get("symboltoken") or "") or None),
                      "ysym": str(r.get("symbol") or norm_symbol(sym))}
    pairs = {k: v for k, v in pairs.items() if v["ysym"] or v["token"]}
    if not pairs:
        return
    with _STATE["lock"]:
        # union, not replace: the Stocks tab adds wishlist symbols without
        # dropping the portfolio symbols the header card depends on
        merged = dict(_STATE["pairs"])
        merged.update(pairs)
        _STATE["pairs"] = merged
        thread = _STATE["thread"]
    if thread is None or not thread.is_alive():
        t = threading.Thread(target=_worker, daemon=True, name="live-feed")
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
        t = ticks.get(str(r.get("tradingsymbol") or ""))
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
            pairs = dict(_STATE["pairs"])
        if pairs:
            landed = False
            # 1) Angel One first: real broker LTPs for holdings with tokens.
            with _STATE["lock"]:
                try_broker = time.time() >= _STATE["broker_retry_at"]
            if try_broker:
                token_pairs = [(s, v["token"]) for s, v in pairs.items() if v["token"]]
                if token_pairs:
                    try:
                        from .broker import get_broker
                        ltps = get_broker().quotes_many(token_pairs)
                        if ltps:
                            now = time.time()
                            with _STATE["lock"]:
                                for s, ltp in ltps.items():
                                    _STATE["ticks"][s] = {"ltp": ltp, "ts": now}
                            landed = True
                            with _STATE["lock"]:
                                _STATE["source"] = "angel"
                                _STATE["last_tick"] = time.time()
                    except Exception:  # noqa: BLE001 - broker down: cool off, Yahoo takes over
                        with _STATE["lock"]:
                            _STATE["broker_retry_at"] = time.time() + BROKER_RETRY_AFTER
            # 2) Yahoo fallback for everything (keeps non-token symbols alive too).
            for sym, v in pairs.items():
                ysym = v["ysym"]
                if not ysym:
                    continue
                with _STATE["lock"]:
                    _t = _STATE["ticks"].get(sym)
                if _t and time.time() - float(_t.get("ts") or 0) < YAHOO_SKIP_AGE:
                    continue    # fresh broker/Yahoo tick already on file
                try:
                    q = _quote(ysym) or {}
                    ltp = float(q.get("ltp") or 0)
                    if ltp > 0:
                        with _STATE["lock"]:
                            _STATE["ticks"][sym] = {"ltp": ltp, "ts": time.time()}
                        landed = True
                except Exception:  # noqa: BLE001 - one symbol failing must not stop the rest
                    pass
                time.sleep(POLITE_GAP)      # stay under Yahoo's rate limits
            if landed:
                with _STATE["lock"]:
                    if _STATE["source"] != "angel":
                        _STATE["source"] = "poll"
                    _STATE["last_tick"] = time.time()
        time.sleep(POLL_INTERVAL)
