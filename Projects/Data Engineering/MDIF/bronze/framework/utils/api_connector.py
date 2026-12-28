# Databricks notebook source
"""Bronze API connector: fetch source data from REST APIs.

Implements the Angel One SmartAPI provider - the same REST calls the
Stock_AI_Chat app makes, replicated with plain `requests` so no SmartApi
package is needed on serverless compute:

    login    POST /rest/auth/angelbroking/user/v1/loginByPassword
    candles  POST /rest/secure/angelbroking/historical/v1/getCandleData
    search   POST /rest/secure/angelbroking/order/v1/searchScrip
    quote    POST /rest/secure/angelbroking/order/v1/getLtpData

Credentials are read from Unity Catalog secrets (default scope
`workspace.angel_one`: api_key, client_id, pin, top_secret) and are never
logged. Connection metadata (_source.json):

    {"provider": "angel_one", "secrets_scope": "workspace.angel_one",
     "exchange": "NSE"}

Table metadata drives the fetch (source.api block):

    endpoint     "candles" (default; daily OHLCV) | "quote" (live snapshot)
    symbol       trading symbol, e.g. RELIANCE-EQ (resolved via search if no token)
    symboltoken  Angel One symbol token, e.g. 2885
    exchange     default NSE
    interval     default ONE_DAY (candles)
    days         lookback window, default 400 (candles)
"""

# COMMAND ----------
import base64
import datetime as dt
import hashlib
import hmac
import json
import re
import struct
import time
import uuid

import requests

from .logger import get_logger

log = get_logger("mdif.bronze.api")

ANGEL_ROOT = "https://apiconnect.angelone.in"
ANGEL_ROUTES = {
    "login": "/rest/auth/angelbroking/user/v1/loginByPassword",
    "candles": "/rest/secure/angelbroking/historical/v1/getCandleData",
    "search": "/rest/secure/angelbroking/order/v1/searchScrip",
    "quote": "/rest/secure/angelbroking/order/v1/getLtpData",
}
DEFAULT_SECRETS_SCOPE = "workspace.angel_one"
DEFAULT_EXCHANGE = "NSE"

# Header values observed from smartapi-python's requestHeaders(): the public
# IP is the hardcoded fallback the SDK itself sends; local IP is loopback.
_MAC = ":".join(re.findall("..", "%012x" % uuid.getnode()))
# COMMAND ----------


class ApiSourceError(RuntimeError):
    """API login or fetch failed."""
# COMMAND ----------


def _totp(secret_b32: str) -> str:
    """RFC 6238 TOTP (30s step, 6 digits, SHA1) - no pyotp dependency."""
    key = base64.b32decode(secret_b32 + "=" * ((8 - len(secret_b32) % 8) % 8))
    digest = hmac.new(key, struct.pack(">Q", int(time.time()) // 30), hashlib.sha1).digest()
    o = digest[-1] & 0x0F
    code = (struct.unpack(">I", digest[o:o + 4])[0] & 0x7FFFFFFF) % 1_000_000
    return f"{code:06d}"
# COMMAND ----------


def read_uc_secrets(scope: str, names) -> dict:
    """Read Unity Catalog secret values (never logged)."""
    from databricks.sdk import WorkspaceClient  # present on Databricks runtimes

    w = WorkspaceClient()
    base = f"{w.config.host.rstrip('/')}/api/2.1/unity-catalog/secrets"
    out = {}
    for name in names:
        resp = requests.get(f"{base}/{scope}.{name}", params={"include_value": "true"},
                            headers={**w.config.authenticate()}, timeout=30)
        if resp.status_code != 200:
            raise ApiSourceError(
                f"could not read secret '{name}' (HTTP {resp.status_code}); the job "
                "owner needs READ SECRET on the secret scope")
        value = resp.json().get("effective_value")
        if not value:
            raise ApiSourceError(f"secret '{name}' is empty")
        out[name] = value
    return out
# COMMAND ----------


class AngelOneClient:
    """Minimal Angel One SmartAPI REST client (requests only)."""

    def __init__(self, secrets_scope=DEFAULT_SECRETS_SCOPE):
        creds = read_uc_secrets(secrets_scope, ("api_key", "client_id", "pin", "top_secret"))
        self._api_key = creds["api_key"]
        self._jwt = ""
        self._login(creds)

    # ------------------------------------------------------------- internals
    def _headers(self, authed=False):
        h = {"Content-type": "application/json",
             "X-ClientLocalIP": "127.0.0.1",
             "X-ClientPublicIP": "106.193.147.98",
             "X-MACAddress": _MAC,
             "Accept": "application/json",
             "X-PrivateKey": self._api_key,
             "X-UserType": "USER",
             "X-SourceID": "WEB"}
        if authed:
            h["Authorization"] = f"Bearer {self._jwt}"
        return h

    def _login(self, creds, retries=3):
        last = None
        for attempt in range(retries):
            try:
                body = {"clientcode": creds["client_id"], "password": creds["pin"],
                        "totp": _totp(creds["top_secret"])}
                r = requests.post(ANGEL_ROOT + ANGEL_ROUTES["login"],
                                  data=json.dumps(body), headers=self._headers(), timeout=15)
                res = r.json()
                if res.get("status"):
                    jwt = str((res.get("data") or {}).get("jwtToken") or "")
                    if jwt:
                        self._jwt = jwt.removeprefix("Bearer").strip()
                        log.info("angel one login ok")
                        return
                    last = "login returned no jwtToken"
                else:
                    last = res.get("message") or "login rejected"
            except Exception as exc:  # noqa: BLE001 - keep the last raw error
                last = f"{type(exc).__name__}: {exc}"
            time.sleep(2 * (attempt + 1))
        raise ApiSourceError(f"angel one login failed: {last}")

    def _post(self, route, params):
        r = requests.post(ANGEL_ROOT + ANGEL_ROUTES[route], data=json.dumps(params),
                          headers=self._headers(authed=True), timeout=15)
        try:
            res = r.json()
        except ValueError:
            res = {}
        if not res.get("status"):
            raise ApiSourceError(
                f"angel one {route} failed: {res.get('message') or r.text[:120]}")
        return res

    # ------------------------------------------------------------- endpoints
    def search(self, query, exchange=DEFAULT_EXCHANGE):
        hits = self._post("search", {"exchange": exchange, "searchscrip": query}).get("data") or []
        return hits if isinstance(hits, list) else []

    def resolve_token(self, symbol, exchange=DEFAULT_EXCHANGE):
        """Best-effort symbol-token lookup (prefers an exact tradingsymbol match)."""
        hits = self.search(symbol, exchange)
        for h in hits:
            if h.get("tradingsymbol") == symbol:
                return str(h.get("symboltoken"))
        for h in hits:
            if str(h.get("tradingsymbol", "")).endswith("-EQ"):
                return str(h.get("symboltoken"))
        if hits:
            return str(hits[0].get("symboltoken"))
        raise ApiSourceError(f"no symbol token found for '{symbol}' on {exchange}")

    def candles(self, symbol, symboltoken=None, exchange=DEFAULT_EXCHANGE,
                interval="ONE_DAY", days=400):
        """Daily (or other interval) OHLCV candles as a list of row dicts."""
        token = symboltoken or self.resolve_token(symbol, exchange)
        end = dt.datetime.now()
        start = end - dt.timedelta(days=days)
        params = {"exchange": exchange, "symboltoken": str(token), "interval": interval,
                  "fromdate": start.strftime("%Y-%m-%d %H:%M"),
                  "todate": end.strftime("%Y-%m-%d %H:%M")}
        rows = self._post("candles", params).get("data") or []
        out = []
        for row in rows if isinstance(rows, list) else []:
            ts, o, h, low, c, v = row
            out.append({"symbol": symbol, "trade_date": str(ts)[:10],
                        "open": float(o), "high": float(h), "low": float(low),
                        "close": float(c), "volume": int(v)})
        return out

    def quote(self, symbol, symboltoken=None, exchange=DEFAULT_EXCHANGE):
        """Live quote snapshot as a one-row list (ltp as close)."""
        token = symboltoken or self.resolve_token(symbol, exchange)
        d = self._post("quote", {"exchange": exchange, "tradingsymbol": symbol,
                                  "symboltoken": str(token)}).get("data") or {}
        return [{"symbol": symbol, "trade_date": dt.date.today().isoformat(),
                 "open": float(d.get("open") or 0), "high": float(d.get("high") or 0),
                 "low": float(d.get("low") or 0),
                 "close": float(d.get("ltp") or d.get("close") or 0),
                 "volume": int(float(d.get("volume") or 0))}]
# COMMAND ----------


def fetch_api_dataframe(spark, src, tbl):
    """Fetch one table's data from its configured API -> Spark DataFrame."""
    conn = src.get("connection") or {}
    provider = conn.get("provider", "angel_one")
    api = tbl["source"].get("api") or {}
    endpoint = api.get("endpoint", "candles")

    if provider != "angel_one":
        raise ApiSourceError(f"unsupported api provider '{provider}'")
    if endpoint not in ("candles", "quote"):
        raise ApiSourceError(f"unsupported api endpoint '{endpoint}' (use candles|quote)")

    client = AngelOneClient(conn.get("secrets_scope", DEFAULT_SECRETS_SCOPE))
    symbol = api.get("symbol") or tbl["table_name"]
    kwargs = {"symbol": symbol,
              "symboltoken": api.get("symboltoken"),
              "exchange": api.get("exchange", conn.get("exchange", DEFAULT_EXCHANGE))}
    if endpoint == "candles":
        kwargs.update(interval=api.get("interval", "ONE_DAY"),
                      days=int(api.get("days", 400)))
        rows = client.candles(**kwargs)
    else:
        rows = client.quote(**kwargs)

    log.info(f"api fetch {endpoint} {symbol}: {len(rows)} rows")
    if not rows:
        raise ApiSourceError(f"api fetch returned 0 rows for {symbol} ({endpoint})")
    return spark.createDataFrame(rows)
