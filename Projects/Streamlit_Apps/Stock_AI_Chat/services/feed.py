"""Live Angel One tick feed for Stock AI Chat.

SmartAPI WebSocket V2 (LTP mode) streams ticks for every portfolio holding into a
process-wide snapshot; a REST polling loop (broker.quote) takes over automatically
when the socket keeps failing. One daemon worker owns the connection, so Streamlit
reruns and fragment refreshes only read the shared snapshot - they never block on
the network.

Verified live (2026-12-20) against the SmartApi package shipped with the app:
  - auth header = "Bearer " + SmartConnect.access_token (raw JWT, no prefix)
  - feed_token  = SmartConnect.feed_token
  - subscribe() is called from on_open(); tokens arrive in on_data() as
    {token, last_traded_price, ...} with last_traded_price in PAISE (divide by 100)
  - connect() is plain websocket-client run_forever(): blocks, thread-friendly
"""
import datetime as dt
import threading
import time
import zoneinfo

import logzero
from SmartApi.smartWebSocketV2 import SmartWebSocketV2

CORR_ID = "stockailv1"      # 10-char correlation id echoed in server errors
POLL_INTERVAL = 20.0        # seconds between REST polls in fallback mode
WS_STALE_AFTER = 120.0      # connect() returned with no tick for this long -> failure
POLL_RECOVERY = 600.0      # stay in poll mode this long before retrying the socket
TICK_MAX_AGE = 900.0       # ticks older than this are ignored by merge_live

_STATE = {
    "lock": threading.Lock(),
    "thread": None,          # the singleton worker thread
    "current": None,         # live SmartWebSocketV2 instance (for close/resubscribe)
    "broker": None,
    "symbols": {},           # token(str) -> tradingsymbol
    "ticks": {},             # token(str) -> {"ltp": float, "ts": epoch}
    "source": "off",         # off | ws | poll
    "last_tick": 0.0,
    "poll_until": 0.0,
}


def market_open():
    """NSE cash market: 9:15-15:30 IST, Mon-Fri."""
    try:
        now = dt.datetime.now(zoneinfo.ZoneInfo("Asia/Kolkata"))
    except Exception:  # noqa: BLE001 - fall back to IST offset
        now = dt.datetime.utcnow() + dt.timedelta(hours=5, minutes=30)
    if now.weekday() >= 5:
        return False
    minutes = now.hour * 60 + now.minute
    return 9 * 60 + 15 <= minutes <= 15 * 60 + 30


class _FeedSocket(SmartWebSocketV2):
    """SmartWebSocketV2 with our callbacks; every tick lands in the shared snapshot."""

    def on_open(self, wsapp):
        with _STATE["lock"]:
            tokens = list(_STATE["symbols"].keys())
        if tokens:
            self.subscribe(CORR_ID, SmartWebSocketV2.LTP_MODE,
                           [{"exchangeType": 1, "tokens": tokens}])

    def on_data(self, wsapp, data):
        try:
            token = str(data.get("token", ""))
            ltp = float(data.get("last_traded_price", 0)) / 100.0   # feed is in paise
            if not token or ltp <= 0:
                return
            with _STATE["lock"]:
                _STATE["ticks"][token] = {"ltp": ltp, "ts": time.time()}
                _STATE["source"] = "ws"
                _STATE["last_tick"] = time.time()
        except Exception:  # noqa: BLE001 - a bad frame must never kill the feed
            pass

    def on_error(self, err_type, err_msg=""):   # the worker owns reconnect policy
        pass

    def on_close(self, wsapp):
        pass

    def on_message(self, wsapp, message):
        pass


def ensure_feed(broker, records):
    """Start (or re-target) the singleton feed worker. Safe to call on every rerun."""
    symbols = {str(r.get("symboltoken")): r.get("tradingsymbol")
               for r in (records or []) if r.get("symboltoken")}
    if not symbols:
        return
    with _STATE["lock"]:
        changed = set(symbols) != set(_STATE["symbols"])
        _STATE["symbols"] = symbols
        _STATE["broker"] = broker
        current, thread = _STATE["current"], _STATE["thread"]
    if current is not None and (changed or not market_open()):
        try:                       # drop the socket so the worker reconnects fresh
            current.close_connection()
        except Exception:  # noqa: BLE001
            pass
    if thread is None or not thread.is_alive():
        t = threading.Thread(target=_worker, daemon=True, name="angel-live-feed")
        with _STATE["lock"]:
            _STATE["thread"] = t
        t.start()


def live_snapshot():
    """Copy of {token: {ltp, ts}} plus feed source / last-tick time for the UI."""
    with _STATE["lock"]:
        return {"ticks": dict(_STATE["ticks"]), "source": _STATE["source"],
                "last_tick": _STATE["last_tick"]}


def merge_live(records, totals, snap):
    """Overlay streamed LTPs onto holdings rows; recompute value/P&L columns."""
    ticks = (snap or {}).get("ticks") or {}
    now = time.time()
    out = []
    for r in records:
        r = dict(r)
        tok = str(r.get("symboltoken") or "")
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
def _poll_once():
    """REST quote per tracked symbol (fallback while the socket is down)."""
    with _STATE["lock"]:
        broker = _STATE["broker"]
        symbols = dict(_STATE["symbols"])
    if not broker or not symbols:
        return
    landed = False
    for tok, sym in symbols.items():
        try:
            q = broker.quote(sym, tok) or {}
            ltp = float(q.get("ltp") or 0)
            if ltp > 0:
                with _STATE["lock"]:
                    _STATE["ticks"][tok] = {"ltp": ltp, "ts": time.time()}
                landed = True
        except Exception:  # noqa: BLE001 - one symbol failing must not stop the rest
            pass
        time.sleep(0.35)               # stay under Angel One's rate limits
    if landed:
        with _STATE["lock"]:
            _STATE["source"] = "poll"
            _STATE["last_tick"] = time.time()


def _connect_ws():
    """Open one SmartWebSocketV2 and block until it drops for good."""
    with _STATE["lock"]:
        broker = _STATE["broker"]
    creds = getattr(broker, "ws_creds", None) or {}
    auth = creds.get("auth") or ""
    if not auth:                      # fall back to whatever SmartConnect still holds
        api = broker.api
        raw = getattr(api, "access_token", "") or ""
        auth = raw if raw.startswith("Bearer") else "Bearer " + raw
        creds = {"api_key": getattr(api, "api_key", "") or "",
                 "client": creds.get("client", ""),
                 "feed_token": getattr(api, "feed_token", "") or ""}
    sws = _FeedSocket(auth, creds.get("api_key", ""), creds.get("client", ""),
                      creds.get("feed_token", ""),
                      max_retry_attempt=2, retry_strategy=1, retry_delay=4)
    logzero.logfile(None)             # the lib re-opens a file handler per instance;
    with _STATE["lock"]:              # ticks at INFO would grow it without bound
        _STATE["current"] = sws
    sws.connect()


def _worker():
    """Own the feed for the life of the app process.

    WebSocket-first: reconnect quickly after healthy drops; after three dead
    connect attempts, fall back to REST polling for POLL_RECOVERY seconds and
    re-login (feed tokens expire), then try the socket again.
    """
    fails = 0
    while True:
        if not market_open():
            _STATE["source"] = "off"
            time.sleep(45)
            continue
        if time.time() < _STATE["poll_until"]:
            _poll_once()
            time.sleep(POLL_INTERVAL)
            continue
        try:
            _connect_ws()
        except Exception:  # noqa: BLE001 - failures drive the fail counter below
            pass
        if time.time() - _STATE["last_tick"] < WS_STALE_AFTER:
            fails = 0                 # it was streaming and just dropped: reconnect now
            time.sleep(3)
            continue
        fails += 1
        if fails >= 3:
            with _STATE["lock"]:
                _STATE["poll_until"] = time.time() + POLL_RECOVERY
            fails = 0
            try:                       # expired session? re-login before the next try
                with _STATE["lock"]:
                    broker = _STATE["broker"]
                if broker is not None:
                    broker._login()
            except Exception:  # noqa: BLE001
                pass
        else:
            time.sleep(3 * fails)
