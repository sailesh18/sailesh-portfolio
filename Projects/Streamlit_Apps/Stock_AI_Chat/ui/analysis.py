"""Stock Analysis tab - deep dives over the ingested MDIF warehouse tables.

Read-only SQL over Serverless Spark Connect (Databricks Connect), using the app's
runtime service-principal identity, cached with st.cache_data. Every loader raises
DataUnavailable on any compute problem, and the view turns that into a friendly
inline card - a slow session can never crash the page.

Charts + stat cards are real HTML/CSS/JS rendered through ui/charts.py (the theme
iframe engine). Chat lives on the AI Chat tab: its unified agent executes the
warehouse tools (schemas in services/mdif_agent.py) through _mdif_tool here, so
this tab stays read-only visuals with no chat box of its own.

Tables used (workspace catalog, granted to the app service principal):
  mdif_silver.dim_stock, fact_daily_candles, fact_news_scored, dim_stock_fundamentals
  mdif_gold.rpt_market_pulse, market_brief
"""
import datetime as _dt
import decimal
import uuid
import pandas as pd
import streamlit as st
from databricks.sdk import WorkspaceClient

from . import charts, panels
from .theme import _rail_icon
from services.news import market_news, news_for
from services import flows as flows_svc, screen as screen_svc, technicals as technicals_svc
from services.yahoo import candles as yahoo_candles

WAREHOUSE_ID = "8d003f645faf8d43"  # unused: queries run on serverless Spark Connect

_SENT_DOT = {
    "positive": '<svg width="9" height="9" viewBox="0 0 9 9"><circle cx="4.5" cy="4.5" r="4.5" fill="#0c9d6e"/></svg>',
    "negative": '<svg width="9" height="9" viewBox="0 0 9 9"><circle cx="4.5" cy="4.5" r="4.5" fill="#e8535e"/></svg>',
    "neutral": '<svg width="9" height="9" viewBox="0 0 9 9"><circle cx="4.5" cy="4.5" r="4.5" fill="#b9c5d8"/></svg>',
}
_RATING_TXT = {"strong_buy": "Strong buy", "buy": "Buy", "hold": "Hold",
               "underperform": "Underperform", "sell": "Sell"}
# (the per-tab chatbot and its avatars are gone: the unified agent on the AI Chat
#  tab runs these same warehouse tools through _mdif_tool above)


class DataUnavailable(Exception):
    """Warehouse/table problem - rendered as an inline card, never a crash."""


_w = None
_spark = None


def _client():
    global _w
    if _w is None:
        _w = WorkspaceClient()
    return _w


def _connect_url():
    """Spark Connect URL for the workspace's serverless endpoint with a fresh
    service-principal OAuth token. The x-databricks-session-id header is how
    Databricks routes a Spark Connect session to serverless compute."""
    cfg = _client().config
    tok = cfg.authenticate()["Authorization"].split(" ", 1)[1]
    host = str(cfg.host or "").replace("https://", "").rstrip("/")
    # Serverless REQUIRES the UserContext proto field on every RPC. pyspark fills it
    # from the user_id URL param or SPARK_USER/USER env vars - Apps containers have
    # none of those, so without this the request is rejected with INVALID_ARGUMENT.
    uid = getattr(cfg, "client_id", None) or "stock-ai-chat"
    return f"sc://{host}:443/;token={tok};x-databricks-session-id={uuid.uuid4()};user_id={uid}"


def _session():
    """Lazy OSS-pyspark Spark Connect session on Serverless compute (the workspace's
    only engine). Auth comes from the app runtime's service-principal credentials
    via the SDK env chain."""
    global _spark
    if _spark is None:
        try:
            from pyspark.sql import SparkSession
            _spark = SparkSession.builder.remote(_connect_url()).getOrCreate()
        except Exception as exc:  # noqa: BLE001
            raise DataUnavailable(f"could not start the serverless Spark session: {exc}") from exc
    return _spark


def _cell(v):
    """JSON/warehouse-safe scalar: None for nulls, ISO strings for dates, native numbers."""
    if v is None or v is pd.NaT:
        return None
    if isinstance(v, float):
        return None if v != v else v  # NaN -> None
    if isinstance(v, _dt.datetime):
        return v.isoformat(sep=" ")
    if isinstance(v, _dt.date):
        return v.isoformat()
    if isinstance(v, decimal.Decimal):
        return float(v)
    if hasattr(v, "item"):  # numpy scalars
        try:
            return _cell(v.item())
        except (TypeError, ValueError):
            return str(v)
    return v


def _sql(statement: str) -> list:
    """Run one read-only query on Serverless Spark Connect; return rows as list[dict].
    The first query after idle pays the session/serverless startup (~10-30s).
    SP OAuth tokens expire (~1h): on an auth failure the session is rebuilt with a
    fresh token and the query retried once."""
    global _spark
    try:
        df = _session().sql(statement)
        records = df.toPandas().to_dict("records")
    except DataUnavailable:
        raise
    except Exception as exc:  # noqa: BLE001
        msg = str(exc)
        if "UNAUTHENTICATED" in msg or "401" in msg or "PERMISSION_DENIED" in msg:
            _spark = None
            try:
                df = _session().sql(statement)
                records = df.toPandas().to_dict("records")
            except Exception as exc2:  # noqa: BLE001
                raise DataUnavailable(f"query failed on serverless compute: {exc2}") from exc2
        else:
            raise DataUnavailable(f"query failed on serverless compute: {exc}") from exc
    return [{k: _cell(v) for k, v in rec.items()} for rec in records]


# ----------------------------------------------------------------- loaders
@st.cache_data(ttl=300, show_spinner=False)
def symbols() -> list:
    rows = _sql("SELECT symbol, sector FROM workspace.mdif_silver.dim_stock "
                "WHERE is_current ORDER BY symbol")
    return [{"symbol": r["symbol"],
             "short": str(r["symbol"]).replace(".NS", ""),
             "sector": r["sector"]} for r in rows]


@st.cache_data(ttl=300, show_spinner=False)
def pulse() -> pd.DataFrame:
    rows = _sql("SELECT symbol, sector, trade_date, close, prev_close, day_change_pct, "
                "rel_to_benchmark_pct, pct_below_52w_high, trailing_pe, dividend_yield, "
                "analyst_rating, analyst_target_price, news_count_3d, news_sentiment_avg, "
                "latest_headline FROM workspace.mdif_gold.rpt_market_pulse WHERE is_current")
    return pd.DataFrame(rows)


@st.cache_data(ttl=300, show_spinner=False)
def candles(symbol: str) -> pd.DataFrame:
    rows = _sql(f"SELECT date_key, close, volume FROM workspace.mdif_silver.fact_daily_candles "
                f"WHERE symbol = '{symbol}' AND is_current ORDER BY date_key")
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["date"] = pd.to_datetime(df["date_key"].astype(int).astype(str), format="%Y%m%d")
    df = df.set_index("date")
    for col in ("close", "volume"):
        df[col] = pd.to_numeric(df[col])
    return df[["close", "volume"]]


@st.cache_data(ttl=300, show_spinner=False)
def sentiment_daily(symbol: str) -> pd.DataFrame:
    """Daily news-sentiment score in [-1, 1]: (pos - neg) / total per day."""
    rows = _sql(f"SELECT CAST(published_ts AS DATE) AS d, sentiment, COUNT(*) AS n "
                f"FROM workspace.mdif_silver.fact_news_scored "
                f"WHERE symbol = '{symbol}' AND is_current AND sentiment IS NOT NULL "
                f"GROUP BY 1, 2 ORDER BY 1")
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    df["n"] = df["n"].astype(int)
    df["score"] = df["sentiment"].map({"positive": 1.0, "negative": -1.0, "neutral": 0.0}) * df["n"]
    g = df.groupby("d").agg(score=("score", "sum"), n=("n", "sum"))
    g["score"] = (g["score"] / g["n"]).round(3)
    g.index = pd.to_datetime(g.index)
    return g


@st.cache_data(ttl=300, show_spinner=False)
def headlines(symbol: str, limit: int = 10) -> list:
    return _sql(f"SELECT title, publisher, sentiment, CAST(published_ts AS DATE) AS d "
                f"FROM workspace.mdif_silver.fact_news_scored "
                f"WHERE symbol = '{symbol}' AND is_current "
                f"ORDER BY published_ts DESC LIMIT {int(limit)}")


@st.cache_data(ttl=300, show_spinner=False)
def fundamentals(symbol: str) -> dict:
    rows = _sql(f"SELECT * FROM workspace.mdif_silver.dim_stock_fundamentals "
                f"WHERE symbol = '{symbol}' AND is_current LIMIT 1")
    return rows[0] if rows else {}


@st.cache_data(ttl=900, show_spinner=False)
def brief() -> dict:
    rows = _sql("SELECT brief_date, brief_md, model FROM workspace.mdif_gold.market_brief "
                "ORDER BY brief_date DESC LIMIT 1")
    return rows[0] if rows else {}


@st.cache_data(ttl=300, show_spinner=False)
def freshness() -> dict:
    """Latest ingested date per source - drives the data-provenance strip."""
    rows = _sql(
        "SELECT (SELECT MAX(trade_date) FROM workspace.mdif_gold.rpt_market_pulse "
        "WHERE is_current) AS pulse_date, "
        "(SELECT MAX(date_key) FROM workspace.mdif_silver.fact_daily_candles "
        "WHERE is_current) AS candle_key, "
        "(SELECT MAX(CAST(published_ts AS DATE)) FROM workspace.mdif_silver.fact_news_scored "
        "WHERE is_current) AS news_date, "
        "(SELECT MAX(brief_date) FROM workspace.mdif_gold.market_brief) AS brief_date")
    return rows[0] if rows else {}


@st.cache_data(ttl=300, show_spinner=False)
def macro() -> dict:
    """Macro context off the latest pulse row (VIX, USD/INR, crude, gold)."""
    rows = _sql("SELECT vix, usdinr, crude_chg_pct, gold_chg_pct "
                "FROM workspace.mdif_gold.rpt_market_pulse WHERE is_current LIMIT 1")
    return rows[0] if rows else {}


# ----------------------------------------------------------------- formatting
def _num(v, nd=2):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _pct(v, nd=1, signed=True):
    """Format a fraction as a percentage string (None-safe)."""
    f = _num(v)
    if f is None:
        return "—"
    txt = f"{f * 100:+.{nd}f}%" if signed else f"{f * 100:.{nd}f}%"
    return txt


def _rupee(v):
    f = _num(v)
    return "—" if f is None else f"₹{f:,.2f}"


def _f(v, fmt="{:+.2f}"):
    """None-safe numeric format for tool output / stat lines."""
    n = _num(v)
    return "n/a" if n is None else fmt.format(n)


def _sec(icon, text, color="#0f57c2", bg="var(--inkbg)", sub=""):
    """Compact SVG-chip section header - no emoji anywhere in the UI."""
    s = ('<div style="display:flex;align-items:center;gap:9px;margin:2px 0 8px">'
         '<span style="width:28px;height:28px;border-radius:9px;background:' + bg + ';flex:none;'
         'display:inline-flex;align-items:center;justify-content:center;color:' + color + '">'
         + _rail_icon(icon, 15) + '</span>'
         '<span style="font-size:15.5px;font-weight:800;letter-spacing:-.01em">' + text + '</span>')
    if sub:
        s += ('<span style="font-size:11.5px;color:var(--muted);font-weight:600">' + sub + '</span>')
    st.markdown(s + '</div>', unsafe_allow_html=True)


def _provenance() -> None:
    """One plain line: how fresh the ingested dataset is (non-technical wording)."""
    try:
        fr = freshness()
    except DataUnavailable:
        return

    def _d(v):
        s = str(v or "")[:10]
        try:
            if len(s) == 8 and s.isdigit():
                return _dt.datetime.strptime(s, "%Y%m%d").date()
            return _dt.date.fromisoformat(s)
        except ValueError:
            return None

    latest = max([d for d in map(_d, fr.values()) if d], default=None)
    if latest is None:
        return
    age = (_dt.date.today() - latest).days
    age_txt = "today" if age <= 0 else (f"{age} day{'s' if age > 1 else ''} ago")
    st.caption(f"Data as of {latest:%d %b %Y} \u00b7 daily batch, refreshed {age_txt} "
               "\u00b7 news and market backdrop are live")


# ----------------------------------------------------- chatbot tools (MDIF agent)

def _resolve(token, syms):
    """Resolve a symbol token (TCS, tcs.NS, 'HDFC Bank') to its ingested dict."""
    t = str(token or "").strip().upper().replace(".NS", "").replace("-EQ", "").replace(" ", "")
    if not t:
        raise ValueError("no symbol given")
    for s in syms:
        if s["short"].upper().replace(" ", "") == t:
            return s
    for s in syms:
        if t in s["short"].upper():
            return s
    raise ValueError(f"'{token}' is not one of the 17 ingested stocks. Ingested: "
                    + ", ".join(s["short"] for s in syms))


def _pulse_row(sym_full, dfp):
    r = dfp[dfp["symbol"] == sym_full]
    if r.empty:
        raise ValueError("no pulse row for this symbol yet")
    return r.iloc[0]


def _mdif_tool(name, args):
    """Executor for the Stock Analysis chatbot: MDIF warehouse, read-only, cached."""
    syms = symbols()
    a = args or {}
    if name == "list_stocks":
        return "\n".join(f"{s['short']} ({s['symbol']}) - {s['sector']}" for s in syms)
    if name == "get_stock_pulse":
        s = _resolve(a.get("symbol"), syms)
        r = _pulse_row(s["symbol"], pulse())
        out = [f"{s['short']} ({s['symbol']}) - {s['sector']}",
               f"close: {_rupee(r['close'])} (day {_f(r['day_change_pct'])}%)",
               f"vs benchmark: {_f(r['rel_to_benchmark_pct'])}%",
               f"from 52w high: {_f(r['pct_below_52w_high'], '{:+.1f}')}%",
               f"trailing P/E: {_f(r['trailing_pe'], '{:.1f}x')}",
               f"dividend yield: {_pct(r['dividend_yield'], signed=False)}"]
        tgt = _num(r["analyst_target_price"])
        if tgt is not None:
            out.append(f"analyst target: {_rupee(tgt)} - rating "
                       + _RATING_TXT.get(str(r["analyst_rating"]).lower(), r["analyst_rating"]))
        out.append(f"news (3d): {int(r['news_count_3d'] or 0)} headlines, "
                   f"sentiment {_f(r['news_sentiment_avg'])}")
        if r.get("latest_headline"):
            out.append(f"latest headline: {r['latest_headline']}")
        m = macro()
        if m:
            out.append(f"macro: VIX {_f(m.get('vix'), '{:.1f}')}, USD/INR {_f(m.get('usdinr'), '{:.2f}')}, "
                       f"crude {_f(m.get('crude_chg_pct'), '{:+.1f}%')} (day), "
                       f"gold {_f(m.get('gold_chg_pct'), '{:+.1f}%')} (day)")
        return "\n".join(out)
    if name == "get_price_history":
        s = _resolve(a.get("symbol"), syms)
        days = max(5, min(270, int(a.get("days") or 90)))
        dfc = candles(s["symbol"])
        if dfc.empty:
            raise ValueError("no candles ingested for this symbol yet")
        d = dfc.tail(min(days, len(dfc)))
        first, last = float(d["close"].iloc[0]), float(d["close"].iloc[-1])
        ret = (last / first - 1) * 100 if first else 0.0
        hi, lo = float(d["close"].max()), float(d["close"].min())
        hi_d, lo_d = d["close"].idxmax(), d["close"].idxmin()
        avg_v = float(d["volume"].mean()) if len(d) else 0.0
        out = [f"{s['short']} last {len(d)} sessions "
               f"({d.index[0]:%d %b %Y} to {d.index[-1]:%d %b %Y}):",
               f"first close {_rupee(first)} -> last close {_rupee(last)} ({ret:+.2f}%)",
               f"period high {_rupee(hi)} ({hi_d:%d %b}), low {_rupee(lo)} ({lo_d:%d %b})",
               f"avg volume {avg_v:,.0f}"]
        p5 = d["close"].iloc[-10:-5]
        if len(p5) and p5.mean():
            trend = (d["close"].tail(5).mean() / p5.mean() - 1) * 100
            out.append(f"recent trend: last 5 sessions {'up' if trend >= 0 else 'down'} "
                       f"{abs(trend):.2f}% vs prior 5")
        return "\n".join(out)
    if name == "get_news_sentiment":
        days = max(1, min(30, int(a.get("days") or 7)))
        if a.get("symbol"):
            s = _resolve(a["symbol"], syms)
            daily = sentiment_daily(s["symbol"])
            if daily.empty:
                return f"{s['short']}: no scored news ingested."
            daily = daily.tail(days)
            sline = ", ".join(f"{dt:%d %b} {sc:+.2f} ({int(n)}h)"
                              for dt, sc, n in zip(daily.index, daily["score"], daily["n"]))
            out = [f"{s['short']} daily sentiment, (pos-neg)/total per day: {sline}", "Headlines:"]
            for it in headlines(s["symbol"], min(30, days * 6)):
                out.append(f"[{str(it['sentiment']).lower()}] {it['d']} - "
                           f"{it['title']} ({it['publisher']})")
            return "\n".join(out)
        rows = _sql(f"SELECT symbol, sentiment, title, publisher, CAST(published_ts AS DATE) AS d "
                    f"FROM workspace.mdif_silver.fact_news_scored WHERE is_current "
                    f"AND CAST(published_ts AS DATE) >= DATE_SUB(CURRENT_DATE(), {days}) "
                    f"ORDER BY published_ts DESC LIMIT 15")
        if not rows:
            return f"no scored news found in the last {days} days"
        out = [f"Market-wide scored news, latest {len(rows)} from the last {days} days:"]
        for r in rows:
            out.append(f"[{str(r['sentiment']).lower()}] {r['symbol']} {r['d']} - "
                       f"{r['title']} ({r['publisher']})")
        return "\n".join(out)
    if name == "get_fundamentals":
        s = _resolve(a.get("symbol"), syms)
        f = fundamentals(s["symbol"])
        if not f:
            raise ValueError(f"no fundamentals ingested for {s['short']}")
        def g(key, fmt="{:.2f}"):
            v = _num(f.get(key))
            return "—" if v is None else fmt.format(v)
        return "\n".join([
            f"{s['short']} fundamentals:",
            f"price {g('price', '₹{:.2f}')}, trailing PE {g('trailing_pe', '{:.1f}x')}, "
            f"forward PE {g('forward_pe', '{:.1f}x')}",
            f"EPS trailing {g('trailing_eps', '₹{:.2f}')}, forward {g('forward_eps', '₹{:.2f}')}, "
            f"dividend yield {_pct(f.get('dividend_yield'), signed=False)}",
            f"beta {g('beta')}, 52w range {g('fifty_two_week_low', '₹{:.1f}')}"
            f"- {g('fifty_two_week_high', '₹{:.1f}')}",
            f"analyst target {g('analyst_target_price', '₹{:.1f}')}, rating {f.get('analyst_rating')}",
            f"gross margin {_pct(f.get('gross_margin'), signed=False)}, "
            f"profit {_pct(f.get('profit_margin'), signed=False)}, "
            f"operating {_pct(f.get('operating_margin'), signed=False)}",
            f"revenue growth {_pct(f.get('revenue_growth'))}, "
            f"earnings growth {_pct(f.get('earnings_growth'))}",
            f"ROE {_pct(f.get('roe'), signed=False)}, "
            + ("debt/equity n/a" if _num(f.get("debt_to_equity")) is None
               else f"debt/equity {_num(f.get('debt_to_equity')) / 100:.2f}x"),
        ])
    if name == "compare_stocks":
        want = a.get("symbols") or []
        if len(want) < 2:
            raise ValueError("give 2-5 symbols to compare")
        picks = [_resolve(t, syms) for t in want[:5]]
        dfp = pulse()
        out = [f"Comparing {len(picks)} stocks (latest batch):"]
        for p in picks:
            r = _pulse_row(p["symbol"], dfp)
            out.append(
                f"{p['short']} ({p['sector']}): close {_rupee(r['close'])}, "
                f"day {_f(r['day_change_pct'])}%, vs bench {_f(r['rel_to_benchmark_pct'])}%, "
                f"from 52w high {_f(r['pct_below_52w_high'], '{:+.1f}')}%, "
                + (f"PE {_f(r['trailing_pe'], '{:.1f}x')}, " if r["trailing_pe"] is not None else "")
                + f"sentiment {_f(r['news_sentiment_avg'])}, rating "
                + _RATING_TXT.get(str(r["analyst_rating"]).lower(), r["analyst_rating"]))
        return "\n".join(out)
    if name == "market_overview":
        dfp = pulse().copy()
        for c in ("close", "day_change_pct", "rel_to_benchmark_pct",
                  "pct_below_52w_high", "news_sentiment_avg"):
            dfp[c] = pd.to_numeric(dfp[c], errors="coerce")
        dfp["short"] = dfp["symbol"].str.replace(".NS", "", regex=False)
        date = str(dfp["trade_date"].iloc[0]) if "trade_date" in dfp else "latest"
        out = [f"Market pulse, batch {date}, {len(dfp)} stocks:"]
        up = dfp.sort_values("day_change_pct", ascending=False)
        out.append("top movers: " + ", ".join(
            f"{r['short']} {_f(r['day_change_pct'])}% ({_rupee(r['close'])})"
            for _, r in up.head(3).iterrows()))
        out.append("worst: " + ", ".join(
            f"{r['short']} {_f(r['day_change_pct'])}%" for _, r in up.tail(3).iloc[::-1].iterrows()))
        sn = dfp.dropna(subset=["news_sentiment_avg"]).sort_values("news_sentiment_avg", ascending=False)
        if not sn.empty:
            out.append("best sentiment: " + ", ".join(
                f"{r['short']} {_f(r['news_sentiment_avg'])}" for _, r in sn.head(3).iterrows()))
            out.append("worst sentiment: " + ", ".join(
                f"{r['short']} {_f(r['news_sentiment_avg'])}"
                for _, r in sn.tail(3).iloc[::-1].iterrows()))
        bm = dfp.sort_values("rel_to_benchmark_pct", ascending=False)
        out.append("strongest vs benchmark: " + ", ".join(
            f"{r['short']} {_f(r['rel_to_benchmark_pct'])}%" for _, r in bm.head(3).iterrows()))
        sec = dfp.groupby("sector").agg(day=("day_change_pct", "mean"),
                                        sent=("news_sentiment_avg", "mean"),
                                        n=("symbol", "count")).sort_values("day", ascending=False)
        out.append("sectors (avg day %): " + ", ".join(
            f"{i} {r['day']:+.2f}% ({int(r['n'])} stocks)" for i, r in sec.iterrows()))
        hl = dfp[dfp["latest_headline"].notna()]
        if not hl.empty:
            out.append(f"latest headline: {hl.iloc[0]['latest_headline']} ({hl.iloc[0]['short']})")
        return "\n".join(out)
    if name == "get_live_news":
        days = max(1, min(14, int(a.get("days") or 4)))
        if a.get("symbol"):
            s = _resolve(a["symbol"], syms)
            items = news_for(s["symbol"], days=days, limit=8)
            label = s["short"]
        else:
            items = market_news(days=days, limit=8)
            label = "the Indian market"
        if not items:
            return (f"No live headlines found for {label} in the last {days} days "
                    "(the live news feed is unreachable right now).")
        out = [f"Live headlines for {label} (Google News, fetched just now, last {days} days):"]
        for it in items:
            when = f" ({it['ago']})" if it["ago"] else ""
            pub = f" - {it['publisher']}" if it["publisher"] else ""
            out.append(f"- {it['title']}{pub}{when}")
        return "\n".join(out)
    if name == "get_market_brief":
        b = brief()
        if not b:
            raise ValueError("no market brief generated yet")
        return (f"AI daily market brief for {b['brief_date']} "
                f"(model {b.get('model', '?')}):\n{b['brief_md']}")
    if name == "get_technicals":
        s = _resolve(a.get("symbol"), syms)
        t = technicals_svc.compute(candles(s["symbol"]))
        if not t:
            raise ValueError(f"no candles ingested for {s['short']} yet")
        out = [f"{s['short']} technicals (from ingested daily candles, "
               f"latest close {_rupee(t.get('close'))}):"]
        if t.get("sma50") is not None:
            out.append(f"50-DMA {_rupee(t['sma50'])} - price {t['dist_sma50_pct']:+.1f}% from it")
        if t.get("sma200") is not None:
            cross = ("golden-cross state: 50-DMA above 200-DMA" if t.get("golden")
                     else "50-DMA below 200-DMA")
            out.append(f"200-DMA {_rupee(t['sma200'])} - price {t['dist_sma200_pct']:+.1f}% "
                       f"from it ({cross})")
        if t.get("rsi14") is not None:
            mood = (" - overbought" if t["rsi14"] > 72 else
                    " - weak momentum" if t["rsi14"] < 35 else "")
            out.append(f"RSI(14) {t['rsi14']:.1f}{mood}")
        if t.get("volume_z") is not None:
            tail = " - SPIKE, check the news" if t["volume_z"] >= 2 else ""
            out.append(f"latest volume {t['volume']:,.0f} ({t['volume_z']:+.1f} sd vs its "
                       f"20-day average){tail}")
        if t.get("ret_5d_pct") is not None:
            out.append(f"5-day move {t['ret_5d_pct']:+.1f}%")
        if t.get("trend_5v5_pct") is not None:
            out.append(f"last 5 sessions vs prior 5: {t['trend_5v5_pct']:+.1f}%")
        if t.get("low_20d") is not None:
            out.append(f"20-session low {_rupee(t['low_20d'])}")
        return "\n".join(out)
    if name == "get_watchlist_screen":
        dfp_all = pulse()
        res = screen_svc.run(dfp_all, syms, fundamentals, candles, macro(),
                             nifty=flows_svc.nifty_regime(yahoo_candles),
                             fii=flows_svc.fii_dii(5))
        out = [f"Watchlist screen - market regime: {res['regime'].upper()} "
               f"({'; '.join(res['regime_why'])})",
               "Verdicts from fixed rules (quality filter first, then valuation, trend, "
               "regime - no LLM in the scoring):"]
        for r in res["rows"]:
            why = "; ".join(r["reasons"][:3]) or "no signals"
            exit_s = "-" if r["exit_level"] is None else _rupee(r["exit_level"])
            out.append(f"{r['short']}: {r['status'].upper()}, score {r['score']}/100 - {why}. "
                       f"exit below {exit_s}, size cap {r['size_limit_pct']:.0f}% of portfolio")
        return "\n".join(out)
    raise ValueError(f"unknown tool: {name}")


# (chatbot UI removed - the AI Chat tab answers these questions with the same tools)


# (plain-words fundamentals card removed - user found it noise; the agent still has
#  get_fundamentals and the warehouse tools keep full data access)


# ----------------------------------------------------------------- view
_LOADER_HTML = """
<style>
@keyframes saPulse{0%,80%,100%{opacity:.25}40%{opacity:1}}
.sa-loader{background:#f7f9fc;border:1px solid #e3e9f2;border-radius:16px;padding:20px 22px;margin:2px 0 14px}
.sa-loader .dots span{display:inline-block;width:8px;height:8px;border-radius:50%;background:#0f57c2;margin-right:6px;animation:saPulse 1.2s infinite}
.sa-loader .dots span:nth-child(2){animation-delay:.2s}
.sa-loader .dots span:nth-child(3){animation-delay:.4s}
.sa-loader b{font-size:14px;color:#22314f}
.sa-loader .sub{font-size:12px;color:#5c6b85}
</style>
<div class="sa-loader"><div class="dots"><span></span><span></span><span></span></div>
<b>Loading the Stock analysis project's ingested dataset</b><br>
<span class="sub">Starting the compute session - the first load takes up to ~30 s. Data is ingested daily, not live.</span></div>
"""


def render(records: list = None) -> None:
    """The whole Stock Analysis tab. records = live portfolio (for the held badge)."""
    boot = st.empty()
    boot.markdown(_LOADER_HTML, unsafe_allow_html=True)
    try:
        syms = symbols()
        dfp = pulse()
    except DataUnavailable as exc:
        boot.empty()
        st.error(f"Stock analysis data is not reachable right now: {exc}")
        return
    boot.empty()
    if dfp.empty or not syms:
        st.warning("The market-pulse table is empty - run the daily pipeline once and refresh.")
        return

    dfp = dfp.copy()
    dfp["short"] = dfp["symbol"].str.replace(".NS", "", regex=False)
    held = {str(r.get("tradingsymbol")) for r in (records or [])}

    # stock picker
    pick = st.selectbox(
        "Stock",
        options=syms,
        format_func=lambda s: (f"{s['short']} · {s['sector'].title()}"
                               + ("  · held" if s["short"] in held else "")),
        label_visibility="collapsed")
    sym = pick["symbol"]
    row = dfp[dfp["symbol"] == sym]
    row = row.iloc[0] if not row.empty else None

    # ------------------------------------ data provenance strip (layers + freshness)
    _provenance()

    # ------------------------------------------------ top metric cards
    close = _num(row["close"]) if row is not None else None
    prev = _num(row["prev_close"]) if row is not None else None
    day = _num(row["day_change_pct"]) if row is not None else None
    below_hi = _num(row["pct_below_52w_high"]) if row is not None else None
    sent = _num(row["news_sentiment_avg"]) if row is not None else None
    ncount = _num(row["news_count_3d"]) if row is not None else None
    rating = row["analyst_rating"] if row is not None else None
    target = _num(row["analyst_target_price"]) if row is not None else None
    upside = (target / close - 1) if (target and close) else None

    def _signed(label, icon, v, dec, suf, sub, pos_col="pos", neg_col="neg", mid_col=""):
        if v is None:
            return {"label": label, "icon": icon, "value": None}
        col = pos_col if v > 0.05 else (neg_col if v < -0.05 else mid_col)
        return {"label": label, "icon": icon, "value": abs(v), "dec": dec,
                "pre": "+" if v >= 0 else "−", "suf": suf, "color": col, "sub": sub}

    charts.render_stat_cards([
        {"label": "Close", "icon": "banknote", "value": close, "pre": "₹", "dec": 2,
         "sub": (f"prev ₹{prev:,.2f}" if prev else "")},
        _signed("Day change", "zap", day, 2, "%", "vs previous close"),
        _signed("From 52w high", "target", below_hi, 1, "%", "below the peak",
                pos_col="warm", neg_col="warm"),
        _signed("Analyst upside", "sparkles", (upside * 100) if upside is not None else None,
                1, "%",
                (f"target ₹{target:,.0f} · {_RATING_TXT.get(str(rating).lower(), rating)}"
                 if target else ""), mid_col="ink"),
    ])

    # ---------------- price chart (full width now the chat lives on the AI Chat tab)
    try:
        dfc = candles(sym)
        if dfc.empty:
            st.caption("No candles ingested for this symbol yet.")
        else:
            charts.render_price(dfc, pick["short"])
    except DataUnavailable as exc:
        st.caption(f"Price history unavailable: {exc}")

    # ------------------------------------------------ interactive panels
    try:
        items = news_for(sym, days=5, limit=10)   # live headlines, fetched now
        if items:
            panels.render_live_headlines(items, pick["short"])
        else:
            items = headlines(sym)                # ingested fallback if live is down
            if items:
                panels.render_headlines(items, pick["short"])
            else:
                st.caption("No headlines available right now.")
    except DataUnavailable as exc:
        st.caption(f"Headlines unavailable: {exc}")
    st.caption("Want comparisons, sentiment history or the full screen verdict? Ask the "
               "AI Chat tab - it reads this same ingested dataset live.")
