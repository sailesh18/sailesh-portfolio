"""Stock Analysis tab - deep dives over the ingested MDIF warehouse tables.

Read-only SQL via the Statement Execution API (the app's runtime identity), cached with
st.cache_data. Every loader raises DataUnavailable on any warehouse problem, and the
view turns that into a friendly inline card - a slow or stopped warehouse can never
crash the page.

Charts + stat cards are real HTML/CSS/JS rendered through ui/charts.py (the theme
iframe engine). The tab also embeds its own chatbot: an agent with warehouse tools
(schemas in services/mdif_agent.py, executed here by _mdif_tool) that answers strictly
from the ingested data.

Tables used (workspace catalog, granted to the app service principal):
  mdif_silver.dim_stock, fact_daily_candles, fact_news_scored, dim_stock_fundamentals
  mdif_gold.rpt_market_pulse, market_brief
"""
import time

import pandas as pd
import streamlit as st
from databricks.sdk import WorkspaceClient

from . import charts, panels
from .icons import bg_url
from .theme import _rail_icon
from services.llm import CHAT_MODELS, ChatClient
from services.mdif_agent import build_mdif_messages, run_mdif_agent
from services.mdif_agent import tool_label as mdif_tool_label

WAREHOUSE_ID = "8d003f645faf8d43"

_SENT_DOT = {
    "positive": '<svg width="9" height="9" viewBox="0 0 9 9"><circle cx="4.5" cy="4.5" r="4.5" fill="#0c9d6e"/></svg>',
    "negative": '<svg width="9" height="9" viewBox="0 0 9 9"><circle cx="4.5" cy="4.5" r="4.5" fill="#e8535e"/></svg>',
    "neutral": '<svg width="9" height="9" viewBox="0 0 9 9"><circle cx="4.5" cy="4.5" r="4.5" fill="#b9c5d8"/></svg>',
}
_RATING_TXT = {"strong_buy": "Strong buy", "buy": "Buy", "hold": "Hold",
               "underperform": "Underperform", "sell": "Sell"}
_AV_BOT = bg_url("bot", "#0f57c2")
_AV_USER = bg_url("user", "#5c6b85")


class DataUnavailable(Exception):
    """Warehouse/table problem - rendered as an inline card, never a crash."""


_w = None


def _client():
    global _w
    if _w is None:
        _w = WorkspaceClient()
    return _w


def _sql(statement: str) -> list:
    """Run one read-only statement on the warehouse; return rows as list[dict].
    The warehouse auto-resumes, so the first query after idle can take ~30s."""
    try:
        resp = _client().statement_execution.execute_statement(
            warehouse_id=WAREHOUSE_ID, statement=statement, wait_timeout="50s")
    except Exception as exc:  # noqa: BLE001
        raise DataUnavailable(f"could not reach the SQL warehouse: {exc}") from exc
    deadline = time.time() + 90
    while resp.status.state.value == "PENDING":
        if time.time() > deadline:
            raise DataUnavailable("warehouse query timed out - it may still be waking up, try again")
        time.sleep(1.5)
        resp = _client().statement_execution.get_statement(resp.statement_id)
    if resp.status.state.value != "SUCCEEDED":
        err = resp.status.error
        raise DataUnavailable(str(err.message if err else resp.status.state.value))
    cols = [c.name for c in resp.manifest.schema.columns]
    return [dict(zip(cols, row)) for row in (resp.result.data_array if resp.result else [])]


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
    """Thin strip: which medallion layers power this tab + how fresh the data is.
    Every date is derived from the ingested tables themselves (MAX of the batch keys)."""
    try:
        fr = freshness()
    except DataUnavailable:
        return
    import datetime as _dt

    def _d(v):
        s = str(v or "")[:10]
        try:
            if len(s) == 8 and s.isdigit():
                return _dt.datetime.strptime(s, "%Y%m%d").date()
            return _dt.date.fromisoformat(s)
        except ValueError:
            return None

    dates = {k: _d(fr.get(k)) for k in
             ("pulse_date", "candle_key", "news_date", "brief_date")}
    latest = max([d for d in dates.values() if d], default=None)
    if latest is None:
        return
    age = (_dt.date.today() - latest).days
    age_txt = "today" if age <= 0 else (f"{age} day{'s' if age > 1 else ''} ago")
    age_col = "var(--pos-ink)" if age <= 1 else ("#b45309" if age <= 3 else "var(--neg-ink)")

    def pill(txt, bg, fg):
        return ('<span style="font:700 9.5px var(--ui);letter-spacing:.06em;text-transform:uppercase;'
                'background:' + bg + ';color:' + fg + ';padding:2.5px 9px;border-radius:999px;">'
                + txt + '</span>')

    def src(label, d):
        return ('<span style="font:600 11px var(--ui);color:var(--muted)">' + label
                + ' <b style="color:var(--text);font-weight:700">'
                + (f"{d:%d %b}" if d else "\u2014") + '</b></span>')

    html = ('<div style="display:flex;align-items:center;gap:9px;flex-wrap:wrap;'
            'background:var(--surface2);border:1px solid var(--line);border-radius:12px;'
            'padding:8px 14px;margin:2px 0 6px">'
            '<span style="width:26px;height:26px;border-radius:8px;background:var(--inkbg);flex:none;'
            'display:inline-flex;align-items:center;justify-content:center;color:var(--ink)">'
            + _rail_icon("info", 14) + '</span>'
            '<span style="font-size:12.5px;font-weight:700;color:var(--text)">'
            "Stock analysis project's ingested dataset</span>"
            + pill("Silver layer", "#eef2f8", "#4a5872")
            + '<span style="font:600 11px var(--ui);color:var(--muted)">candles \u00b7 news \u00b7 fundamentals</span>'
            + pill("Gold layer", "#fdf1d8", "#b45309")
            + '<span style="font:600 11px var(--ui);color:var(--muted)">market pulse \u00b7 daily brief</span>'
            + '<span style="flex:1"></span>'
            + '<span style="font:700 12px var(--ui);color:' + age_col + '">Data as of '
            + f"{latest:%d %b %Y}" + ' \u00b7 refreshed ' + age_txt + '</span>'
            + '</div>'
            '<div style="display:flex;gap:14px;flex-wrap:wrap;align-items:center;'
            'margin:-2px 0 12px 15px">'
            + src("candles", dates["candle_key"]) + src("news", dates["news_date"])
            + src("pulse", dates["pulse_date"]) + src("brief", dates["brief_date"])
            + '<span style="font:600 11px var(--ui);color:var(--muted)">'
            'ingested daily, not live</span></div>')
    st.markdown(html, unsafe_allow_html=True)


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
            f"ROE {_pct(f.get('roe'), signed=False)}, debt/equity {g('debt_to_equity', '{:.1f}')}",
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
    if name == "get_market_brief":
        b = brief()
        if not b:
            raise ValueError("no market brief generated yet")
        return (f"AI daily market brief for {b['brief_date']} "
                f"(model {b.get('model', '?')}):\n{b['brief_md']}")
    raise ValueError(f"unknown tool: {name}")


# ----------------------------------------------------- chatbot UI

_QUICK_PROMPTS = [
    "Which sector looks strongest today?",
    "Compare TCS and INFY",
    "Best and worst sentiment today",
    "How is my selected stock doing?",
]


def _active_service() -> str:
    """Mirror the model choice made in the sidebar (custom model overrides)."""
    custom = str(st.session_state.get("custom_model", "") or "").strip()
    if custom:
        return custom
    label = st.session_state.get("model")
    for m in CHAT_MODELS.values():
        if m.get("label") == label:
            return m["service"]
    return CHAT_MODELS["gpt-oss-120b"]["service"]


def _chat_context(dfp, pick, row) -> str:
    """DATA section for the analysis chatbot: what is ingested right now."""
    try:
        b = brief()
    except DataUnavailable:
        b = {}
    date = str(dfp["trade_date"].iloc[0]) if "trade_date" in dfp else "latest"
    lines = [f"Latest ingested batch (trade date): {date}",
             f"Selected in the tab right now: {pick['short']} ({pick['sector']})",
             "Ingested stocks: " + ", ".join(s["short"] for s in symbols())]
    if row is not None:
        lines.append(f"Selected stock pulse: close {_rupee(row['close'])}, "
                     f"day {_f(row['day_change_pct'])}%, "
                     f"sentiment {_f(row['news_sentiment_avg'])}, rating {row['analyst_rating']}")
    if b:
        lines.append(f"A daily market brief exists for {b['brief_date']} "
                     "(use get_market_brief when asked for a summary).")
    return "\n".join(lines)


def _render_chat(dfp, pick, row) -> None:
    """Warehouse-grounded chatbot, docked top-right beside the charts."""
    if "mdif_messages" not in st.session_state:
        st.session_state["mdif_messages"] = [{
            "role": "assistant",
            "content": ("I answer strictly from the Stock analysis project's ingested "
                        "dataset - 17 NSE stocks, daily batch. Tap a quick prompt or ask anything.")}]
    _sec("message", "Ask the data", color="#0a8272", bg="var(--tealbg)",
         sub="ingested dataset only · not live")
    qcols = st.columns(2)
    for i, qp in enumerate(_QUICK_PROMPTS):
        if qcols[i % 2].button(qp, key=f"mdif_qp{i}", use_container_width=True):
            st.session_state["mdif_pending"] = qp
    for m in st.session_state["mdif_messages"]:
        with st.chat_message(m["role"], avatar=_AV_BOT if m["role"] == "assistant" else _AV_USER):
            st.markdown(m["content"])
    prompt = st.chat_input("Ask about the 17 tracked stocks…", key="mdif_chat_input")
    if not prompt:
        prompt = st.session_state.pop("mdif_pending", None)
    else:
        st.session_state.pop("mdif_pending", None)
    if not prompt:
        return
    st.session_state["mdif_messages"].append({"role": "user", "content": prompt})
    with st.chat_message("user", avatar=_AV_USER):
        st.markdown(prompt)
    with st.chat_message("assistant", avatar=_AV_BOT):
        try:
            msgs = build_mdif_messages(st.session_state["mdif_messages"],
                                       _chat_context(dfp, pick, row))
            client = ChatClient(_active_service())

            def _ots(name, args):
                st.write(mdif_tool_label(name, args))

            def _otd(name, args, result):
                st.caption("done")

            with st.status("Reading the ingested data…", expanded=True) as stt:
                text, _ = run_mdif_agent(client, msgs, _mdif_tool,
                                         on_tool_start=_ots, on_tool_done=_otd)
                stt.update(label="Answer ready", state="complete", expanded=False)
            reply = text or "(no answer was produced - please ask again)"
        except Exception as exc:  # noqa: BLE001 - never crash the tab
            reply = f"The data chat hit an error: {exc}"
        st.markdown(reply)
        st.session_state["mdif_messages"].append({"role": "assistant", "content": reply})


# ----------------------------------------------------------------- view
def render(records: list = None) -> None:
    """The whole Stock Analysis tab. records = live portfolio (for the held badge)."""
    try:
        syms = symbols()
        dfp = pulse()
    except DataUnavailable as exc:
        st.error(f"Stock analysis data is not reachable right now: {exc}")
        return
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
        _signed("News sentiment 3d", "message", sent, 2, "",
                (f"{int(ncount)} headlines" if ncount else "")),
        _signed("Analyst upside", "sparkles", (upside * 100) if upside is not None else None,
                1, "%",
                (f"target ₹{target:,.0f} · {_RATING_TXT.get(str(rating).lower(), rating)}"
                 if target else ""), mid_col="ink"),
    ])

    # ---------------- charts (left) + the data chatbot up top (right)
    cc1, cc2 = st.columns([3, 2], gap="medium")
    with cc1:
        try:
            dfc = candles(sym)
            if dfc.empty:
                st.caption("No candles ingested for this symbol yet.")
            else:
                charts.render_price(dfc, pick["short"])
        except DataUnavailable as exc:
            st.caption(f"Price history unavailable: {exc}")
        try:
            dfs = sentiment_daily(sym)
            if dfs.empty:
                st.caption("No scored news for this symbol yet.")
            else:
                charts.render_sentiment(dfs, pick["short"])
        except DataUnavailable as exc:
            st.caption(f"Sentiment history unavailable: {exc}")
    with cc2:
        _render_chat(dfp, pick, row)

    # ------------------------------------------------ interactive panels
    try:
        items = headlines(sym)
        if items:
            panels.render_headlines(items, pick["short"])
        else:
            st.caption("No scored news for this symbol yet.")
    except DataUnavailable as exc:
        st.caption(f"Headlines unavailable: {exc}")
    try:
        f = fundamentals(sym)
        if f:
            panels.render_fundamentals(f, pick["short"])
        else:
            st.caption("No fundamentals ingested for this symbol yet.")
    except DataUnavailable as exc:
        st.caption(f"Fundamentals unavailable: {exc}")

    # ------------------------------------------------ market pulse table
    try:
        def _numcol(v):
            try:
                return None if pd.isna(v) else float(v)
            except (TypeError, ValueError):
                return None
        rows = []
        for _, r in dfp.iterrows():
            rows.append({"short": r["short"], "sector": r["sector"],
                         "held": bool(r["short"] in held),
                         "close": _numcol(r.get("close")),
                         "day_change_pct": _numcol(r.get("day_change_pct")),
                         "rel_to_benchmark_pct": _numcol(r.get("rel_to_benchmark_pct")),
                         "pct_below_52w_high": _numcol(r.get("pct_below_52w_high")),
                         "trailing_pe": _numcol(r.get("trailing_pe")),
                         "news_count_3d": _numcol(r.get("news_count_3d")),
                         "news_sentiment_avg": _numcol(r.get("news_sentiment_avg")),
                         "analyst_rating": r.get("analyst_rating")})
        pulse_date = dfp["trade_date"].iloc[0] if "trade_date" in dfp else ""
        panels.render_pulse(rows, pulse_date, held)
    except DataUnavailable as exc:
        st.caption(f"Market pulse unavailable: {exc}")

    # ------------------------------------------------ AI daily brief
    try:
        b = brief()
        if b:
            with st.expander(f"AI daily market brief · {b['brief_date']}", expanded=False):
                st.markdown(b["brief_md"])
    except DataUnavailable as exc:
        st.caption(f"Daily brief unavailable: {exc}")
