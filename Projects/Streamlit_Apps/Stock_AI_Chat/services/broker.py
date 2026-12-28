"""Angel One broker access for Stock AI Chat.

SmartAPI session credentials live in Unity Catalog secrets (workspace.angel_one), read over
REST with the app's own service principal. Market-data helpers return plain pandas/dict
structures ready for prompt building and view rendering.
"""
import datetime as dt
import threading
import time

import pandas as pd
import pyotp
import re
import requests
from SmartApi import SmartConnect
from databricks.sdk import WorkspaceClient

UC_SCHEMA = "workspace.angel_one_app"   # app-SP-owned copies of workspace.angel_one
# (this metastore has UC Secrets privileges disabled - only the secret OWNER can read
#  a value, so the app SP must own its own copies. Originals stay in workspace.angel_one.)
KEYS = ("api_key", "client_id", "pin", "top_secret")
EXCHANGE = "NSE"


class BrokerUnavailable(RuntimeError):
    """Angel One login or market data could not be retrieved."""


def _uc_secret(name):
    """Read one Angel One credential from the UC schema secrets (workspace.angel_one)
    over REST, as the app's own service principal. No legacy scope involved."""
    w = WorkspaceClient()
    try:
        r = requests.get(
            f"{str(w.config.host)}/api/2.1/unity-catalog/secrets/{UC_SCHEMA}.{name}",
            params={"include_value": "true"},
            headers=w.config.authenticate(), timeout=15)
        if not r.ok:
            raise RuntimeError(f"HTTP {r.status_code}: {r.text[:200]}")
        value = (r.json() or {}).get("effective_value")
        if value is None:
            raise RuntimeError("response had no effective_value")
    except Exception as exc:  # noqa: BLE001 - clear error, never leak the value
        raise BrokerUnavailable(
            f"Could not read secret '{name}' from '{UC_SCHEMA}': "
            f"{str(exc)[:300]}") from exc
    if not value:
        raise BrokerUnavailable(f"Secret '{name}' is empty or unreadable.")
    return value


class AngelBroker:
    """A logged-in SmartConnect wrapper with market-data helpers."""

    def __init__(self):
        self._login()

    # ---------------------------------------------------------------- session
    def _login(self):
        creds = {k: (_uc_secret(k) or "").strip() for k in KEYS}
        totp_secret = re.sub(r"[^A-Z2-7=]", "", creds["top_secret"].upper())
        self.api = SmartConnect(creds["api_key"])
        last_err = None
        for attempt in range(3):
            try:
                res = self.api.generateSession(
                    creds["client_id"], creds["pin"], pyotp.TOTP(totp_secret).now())
                if res.get("status"):
                    d = res.get("data") or {}
                    jwt = str(d.get("jwtToken") or "")
                    # stash websocket credentials for services/feed.py (SmartWebSocketV2)
                    self.ws_creds = {
                        "auth": jwt if jwt.startswith("Bearer") else "Bearer " + jwt,
                        "api_key": creds["api_key"],
                        "client": creds["client_id"],
                        "feed_token": str(d.get("feedToken") or self.api.feed_token or ""),
                    }
                    return
                last_err = res.get("message", "login rejected")
            except Exception as exc:  # noqa: BLE001 - report the last raw error
                last_err = str(exc)
            time.sleep(2 * (attempt + 1))
        print(f"[broker] Angel One login failed after 3 attempts: {str(last_err)[:160]}")
        raise BrokerUnavailable(f"Angel One login failed: {last_err}")

    def _call(self, fn, *args, **kwargs):
        """Call a SmartConnect API; re-login once and retry on session errors."""
        try:
            return fn(*args, **kwargs)
        except Exception as exc:  # noqa: BLE001
            if "token" in str(exc).lower() or "session" in str(exc).lower():
                self._login()
                return fn(*args, **kwargs)
            raise

    # ---------------------------------------------------------------- portfolio
    def holdings(self):
        """Return (records, totals) for the current holdings, like the source notebook."""
        data = self._call(self.api.allholding).get("data") or {}
        rows = pd.DataFrame(data.get("holdings", []))
        empty_totals = {"invested": 0.0, "current": 0.0, "pnl": 0.0, "pnl_pct": 0.0,
                         "day_pnl": 0.0, "n": 0}
        if rows.empty:
            return [], empty_totals
        rows["invested"] = rows["averageprice"] * rows["quantity"]
        rows["current"] = rows["ltp"] * rows["quantity"]
        rows["day_pnl"] = (rows["ltp"] - rows["close"]) * rows["quantity"]
        rows["day_pct"] = (rows["ltp"] / rows["close"] - 1) * 100
        out = rows[["tradingsymbol", "symboltoken", "exchange", "quantity", "averageprice",
                    "ltp", "close", "invested", "current", "day_pnl", "day_pct",
                    "profitandloss", "pnlpercentage"]]
        out = out.rename(columns={"profitandloss": "pnl", "pnlpercentage": "pnl_pct"})
        out = out.sort_values("pnl_pct", ascending=False)
        invested = float(out["invested"].sum())
        current = float(out["current"].sum())
        totals = {
            "invested": invested,
            "current": current,
            "pnl": float(out["pnl"].sum()),
            "pnl_pct": (current / invested - 1) * 100 if invested else 0.0,
            "day_pnl": float(out["day_pnl"].sum()),
            "n": int(len(out)),
        }
        return out.to_dict("records"), totals

    # ------------------------------------------------------- symbols & quotes
    def search(self, query):
        res = self._call(self.api.searchScrip, EXCHANGE, query)
        if not res.get("status"):
            return []
        return res.get("data") or []

    def search_best(self, query):
        """Best NSE symbol match for a free-text token (prefers exact -EQ)."""
        hits = self.search(query)
        if not hits:
            return None
        q = query.upper()
        for h in hits:
            if h.get("tradingsymbol", "").upper() == f"{q}-EQ":
                return h
        for h in hits:
            if h.get("tradingsymbol", "").endswith("-EQ"):
                return h
        return hits[0]

    def quote(self, symbol, token):
        res = self._call(self.api.ltpData, EXCHANGE, symbol, str(token))
        if res.get("status"):
            return res.get("data") or {}
        return {}

    def candles(self, symbol, token, days=370):
        """Daily OHLCV candles as a DataFrame (ts, open, high, low, close, volume)."""
        end = dt.datetime.now()
        start = end - dt.timedelta(days=days)
        params = {"exchange": EXCHANGE, "symboltoken": str(token), "interval": "ONE_DAY",
                  "fromdate": start.strftime("%Y-%m-%d %H:%M"),
                  "todate": end.strftime("%Y-%m-%d %H:%M")}
        res = self._call(self.api.getCandleData, params)
        data = res.get("data") or []
        if isinstance(data, dict):
            data = data.get("data") or []
        df = pd.DataFrame(data, columns=["ts", "open", "high", "low", "close", "volume"])
        if df.empty:
            return df
        df["ts"] = pd.to_datetime(df["ts"])
        df = df.sort_values("ts").reset_index(drop=True)
        for col in ("open", "high", "low", "close", "volume"):
            df[col] = pd.to_numeric(df[col], errors="coerce")
        return df

    def quotes_many(self, pairs):
        """{display_symbol: ltp} for [(display_symbol, token), ...] via LTP calls."""
        out = {}
        for sym, tok in pairs or []:
            try:
                q = self._call(self.api.ltpData, EXCHANGE, sym, str(tok))
                if isinstance(q, dict) and q.get("status"):
                    ltp = float((q.get("data") or {}).get("ltp") or 0)
                    if ltp > 0:
                        out[sym] = ltp
            except Exception:  # noqa: BLE001 - one bad scrip must not stop the rest
                pass
            time.sleep(0.25)   # stay inside Angel One's API rate limits
        return out

    def resolve_token(self, tradingsymbol):
        """(angel_symbol, token) for a display symbol like 'ONGC' via scrip search."""
        best = self.search_best(str(tradingsymbol))
        if not best:
            raise BrokerUnavailable(f"No Angel One scrip found for '{tradingsymbol}'.")
        return str(best.get("tradingsymbol")), str(best.get("symboltoken"))

    # ------------------------------------------------------------- purse (funds)
    def funds(self):
        """The purse: available trading cash from the Angel One RMS limit API."""
        res = self._call(self.api.rmsLimit) or {}
        data = res.get("data") or {}

        def _f(key):
            try:
                return float(data.get(key) or 0.0)
            except (TypeError, ValueError):
                return 0.0

        return {"available_cash": _f("availablecash"), "collateral": _f("collateral"),
                "net": _f("net"), "utilised": _f("utiliseddebits")}

    def _reject_reason(self, symbol):
        """Best-effort rejection reason for this symbol from today's order book."""
        try:
            data = self._call(self.api.orderBook).get("data") or {}
            rows = data if isinstance(data, list) else (data.get("data") or [])
            mine = [r for r in rows
                    if str(r.get("tradingsymbol", "")).upper() == str(symbol).upper()
                    and str(r.get("orderstatus", "")).lower() == "rejected"]
            if mine:
                latest = mine[-1]
                txt = str(latest.get("text") or latest.get("status") or "").strip()
                return txt or None
        except Exception:  # noqa: BLE001 - the reason is best-effort, never fatal
            pass
        return None

    # ----------------------------------------------------------------- trading
    def place_order(self, side, symbol, token, quantity, order_type="MARKET",
                    price=0.0, product="DELIVERY"):
        """Place a REAL order on Angel One (money moves when it fills).

        side: 'BUY' | 'SELL'; order_type: 'MARKET' | 'LIMIT'; product: 'DELIVERY' (CNC)
        | 'INTRADAY' (MIS). `price` is the limit price (ignored for MARKET).
        Returns the Angel One order-id string; raises BrokerUnavailable with the REAL
        rejection reason when Angel One refuses the order.
        Note: SmartConnect.placeOrder (smartapi-python 1.5+) returns ONLY the orderid
        and swallows the API's rejection message, so we post through the same private
        route it uses and keep the full response (message/errorcode included).
        """
        side = "BUY" if str(side).upper() == "BUY" else "SELL"
        payload = {
            "variety": "NORMAL",
            "tradingsymbol": str(symbol),
            "symboltoken": str(token),
            "transactiontype": side,
            "exchange": EXCHANGE,
            "ordertype": str(order_type).upper(),
            "producttype": str(product).upper(),
            "duration": "DAY",
            "price": float(price or 0.0),
            "squareoff": 0,
            "stoploss": 0,
            "quantity": int(quantity),
        }

        # Preflight: never send an order the purse cannot pay for (best-effort -
        # if funds can't be read, let the API make the final margin call).
        try:
            need_px = float(price or 0.0)
            if need_px <= 0:
                q = self.quote(symbol, token) or {}
                need_px = float(q.get("ltp") or 0.0)
            cash = self.funds().get("available_cash") or 0.0
            need = int(quantity) * need_px
            if need_px > 0 and cash + 1e-9 < need:
                raise BrokerUnavailable(
                    f"Insufficient funds in your purse: available \u20b9{cash:,.2f}, "
                    f"this order needs ~\u20b9{need:,.2f}. Add funds to your Angel One "
                    "account or lower the quantity.")
        except BrokerUnavailable:
            raise
        except Exception:  # noqa: BLE001
            pass

        orderid, msg = None, None
        post = getattr(self.api, "_postRequest", None)
        if post is not None:
            try:
                resp = self._call(post, "api.order.place", payload)
            except Exception:  # noqa: BLE001 - do NOT retry the placement (double order)
                resp = None
            if isinstance(resp, dict):
                if resp.get("status"):
                    d = resp.get("data")
                    if isinstance(d, dict):
                        orderid = d.get("orderid")
                    elif isinstance(d, list) and d and isinstance(d[0], dict):
                        orderid = d[0].get("orderid")
                    if not orderid:
                        msg = "Angel One accepted the request but returned no order id"
                else:
                    msg = str(resp.get("message") or resp.get("errorcode") or "").strip()
        else:  # older/newer library layout: fall back to the public wrapper
            orderid = self._call(self.api.placeOrder, payload)

        if not orderid:
            reason = msg or self._reject_reason(symbol)
            if reason:
                raise BrokerUnavailable(f"Angel One rejected the order: {reason}")
            raise BrokerUnavailable(
                "Angel One rejected the order (no order id returned). Check quantity, "
                "margin and symbol, then try again.")
        return str(orderid)

    # ------------------------------------------------------------- analytics
    @staticmethod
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

    # --------------------------------------------------------- prompt context
    def context_for(self, symbol, token, months=6, detailed=False, held_qty=None, held_avg=None):
        """Markdown context block about one stock, ready to drop into the system prompt."""
        q = self.quote(symbol, token)
        df = self.candles(symbol, token, days=370)
        t = self.technicals(df, months)
        L = [f"## {symbol} ({EXCHANGE}) - live snapshot"]
        if q:
            L.append(f"LTP \u20b9{q.get('ltp')} | open \u20b9{q.get('open')} | "
                     f"high \u20b9{q.get('high')} | low \u20b9{q.get('low')} | "
                     f"prev close \u20b9{q.get('close')}")
        else:
            L.append("(live quote unavailable)")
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
            L.append(f"## Your position in {symbol}")
            L.append(f"{held_qty:g} shares @ avg \u20b9{held_avg:.2f}; "
                     f"unrealised P&L {(ltp - float(held_avg)) * float(held_qty):+,.0f} \u20b9 "
                     f"({(ltp / float(held_avg) - 1) * 100:+.1f}%)")
        return "\n".join(L)


# ---------------------------------------------------------------- singleton
_LOCK = threading.Lock()
_BROKER = None


def get_broker():
    """Process-wide logged-in AngelBroker - one SmartAPI login per app container."""
    global _BROKER
    with _LOCK:
        if _BROKER is None:
            _BROKER = AngelBroker()
        return _BROKER
