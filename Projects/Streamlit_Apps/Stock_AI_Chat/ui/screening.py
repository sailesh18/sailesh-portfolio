"""Screening tab - the weekly decision view (buy candidate / watch / avoid).

Runs the deterministic screen (services/screen.py) over the ingested dataset
plus live regime inputs, renders it in plain language for a non-technical user,
and keeps the paper-trading record in workspace.screening.paper_trades
(SELECT + INSERT granted to the app's service principal; never updated or
deleted by the app). All dynamic text is escaped server-side - no JS bridges.
"""
import datetime as _dt
import html as _html

import streamlit as st

from services import flows
from services import screen as screen_svc
from services.yahoo import candles as yahoo_candles
from .analysis import (DataUnavailable, _sec, _sql, candles, fundamentals,
                       macro, pulse, symbols)

_RS = "\u20b9"   # rupee sign (kept out of f-string expressions: py3.11 forbids backslashes there)

_STATUS_STYLE = {
    "buy candidate": ("#ecfdf3", "#067a53"),
    "watch": ("#fff7e6", "#b45309"),
    "avoid": ("#fdecec", "#c03540"),
}
_REGIME_STYLE = {
    "positive": ("#ecfdf3", "#067a53", "Market backdrop: supportive"),
    "mixed": ("#fff7e6", "#b45309", "Market backdrop: mixed"),
    "negative": ("#fdecec", "#c03540", "Market backdrop: hostile"),
}


def _esc(v) -> str:
    return _html.escape(str(v), quote=True)


def _q(v) -> str:
    """SQL string literal (our own data, still escaped)."""
    return "'" + str(v).replace("'", "''") + "'"


@st.cache_data(ttl=900, show_spinner=False)
def _nifty() -> dict:
    return flows.nifty_regime(yahoo_candles)


@st.cache_data(ttl=900, show_spinner=False)
def _fii() -> dict:
    return flows.fii_dii(days=5)


_LOADER_HTML = """
<div style="background:#f7f9fc;border:1px solid #e3e9f2;border-radius:16px;padding:20px 22px;margin:2px 0 14px">
<b style="font-size:14px;color:#22314f">Loading your wishlist and scoring the fixed rules</b><br>
<span style="font-size:12px;color:#5c6b85">Pulling each stock's price history - the first run takes up to ~30 s.</span></div>
"""


# ------------------------------------------------------------------ pieces
def _pill(status: str) -> str:
    bg, fg = _STATUS_STYLE.get(status, ("#eef2f8", "#4a5872"))
    return (f'<span style="font:700 11px var(--ui);padding:3px 10px;border-radius:999px;'
            f'background:{bg};color:{fg}">{_esc(status.title())}</span>')


def _regime_strip(res: dict) -> None:
    bg, fg, label = _REGIME_STYLE.get(res["regime"], ("#eef2f8", "#4a5872", res["regime"]))
    whys = "".join(
        f'<span style="font:600 11.5px var(--ui);color:var(--muted);background:var(--surface2);'
        f'border:1px solid var(--line);padding:4px 10px;border-radius:999px">{_esc(w)}</span>'
        for w in res["regime_why"][:4])
    st.markdown(
        '<div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;background:var(--surface);'
        'border:1px solid var(--line);border-radius:14px;padding:12px 16px;margin:2px 0 14px">'
        f'<span style="font:800 13px var(--ui);padding:5px 12px;border-radius:999px;background:{bg};'
        f'color:{fg}">{_esc(label)}</span>' + whys + "</div>",
        unsafe_allow_html=True)


def _summary(res: dict) -> None:
    counts = {"buy candidate": 0, "watch": 0, "avoid": 0}
    for r in res["rows"]:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    cols = st.columns(3)
    for col, (status, style) in zip(cols, _STATUS_STYLE.items()):
        bg, fg = style
        col.markdown(
            f'<div style="background:var(--surface);border:1px solid var(--line);border-radius:14px;'
            f'padding:14px 18px;text-align:center">'
            f'<div style="font-size:1.7rem;font-weight:800;letter-spacing:-.02em;color:{fg}">'
            f'{counts.get(status, 0)}</div>'
            f'<div style="font:700 11px var(--ui);letter-spacing:.06em;text-transform:uppercase;'
            f'color:var(--muted)">{_esc(status)}</div></div>',
            unsafe_allow_html=True)


def _table(res: dict) -> None:
    head = ("<tr>"
            '<th style="text-align:left">Stock</th><th style="text-align:left">Verdict</th>'
            "<th>Score</th><th>Exit level</th><th>Size cap</th>"
            '<th style="text-align:left">Why</th></tr>')
    body = ""
    for r in res["rows"]:
        why = " \u00b7 ".join(r["reasons"][:3]) + ("\u2026" if len(r["reasons"]) > 3 else "")
        exit_s = ("exit below " + f"\u20b9{r['exit_level']:,.2f}") if r["exit_level"] else "\u2014"
        size_s = f"{r['size_limit_pct']:.0f}% of portfolio" if r["size_limit_pct"] else "\u2014"
        body += ("<tr>"
                 f'<td style="text-align:left"><b>{_esc(r["short"])}</b><br>'
                 f'<small style="color:var(--muted)">{_esc(r["sector"])}</small></td>'
                 f'<td style="text-align:left">{_pill(r["status"])}</td>'
                 f'<td style="font-weight:800">{r["score"]}</td>'
                 f'<td style="white-space:nowrap">{_esc(exit_s)}</td>'
                 f'<td style="white-space:nowrap">{_esc(size_s)}</td>'
                 f'<td style="text-align:left">{_esc(why)}</td></tr>')
    st.markdown(
        '<div style="background:var(--surface);border:1px solid var(--line);border-radius:14px;'
        'padding:6px 14px 10px;overflow-x:auto"><table style="width:100%;border-collapse:collapse;'
        'font:600 13px var(--ui);color:var(--text)">'
        '<style>th{font:700 10px var(--ui);letter-spacing:.06em;text-transform:uppercase;'
        'color:var(--muted);padding:10px 10px 6px;text-align:center;border-bottom:1px solid var(--line)}'
        'td{padding:10px;text-align:center;border-bottom:1px dashed var(--line);vertical-align:middle}'
        'tr:last-child td{border-bottom:none}</style>' + head + body + "</table></div>",
        unsafe_allow_html=True)


def _log_button(res: dict, dfp) -> None:
    trade_date = str(dfp["trade_date"].iloc[0])[:10] if "trade_date" in dfp else str(_dt.date.today())
    cols = st.columns([3, 2])
    with cols[0]:
        st.caption("Log today's verdicts to start building the track record - the paper-trade "
                   "proof of whether these rules actually work. One log per batch date.")
    if cols[1].button("Log this week's screen", type="primary", use_container_width=True):
        try:
            done = _sql(f"SELECT COUNT(*) AS n FROM workspace.screening.paper_trades "
                        f"WHERE trade_date = '{trade_date}'")
            if done and done[0].get("n"):
                st.info(f"Already logged for batch date {trade_date} - nothing duplicated.")
            else:
                regime_lbl = res["regime"]
                stamp = _dt.datetime.now().isoformat(sep=" ")
                values = []
                for r in res["rows"]:
                    reasons = " | ".join(r["reasons"][:4])
                    close = "NULL" if r["tech"].get("close") is None else f"{float(r['tech']['close'])}"
                    exit_v = "NULL" if not r["exit_level"] else f"{float(r['exit_level'])}"
                    values.append(f"({_q(stamp)}, {_q(trade_date)}, {_q(r['symbol'])}, "
                                  f"{_q(r['status'])}, {close}, {exit_v}, "
                                  f"{float(r['size_limit_pct'])}, {int(r['score'])}, "
                                  f"{_q(reasons)}, {_q(regime_lbl)})")
                _sql("INSERT INTO workspace.screening.paper_trades VALUES " + ", ".join(values))
                st.success(f"Logged {len(values)} verdicts for {trade_date}.")
                st.rerun()
        except DataUnavailable as exc:
            st.error(f"Could not write the paper-trade record: {exc}")


def _track_record(dfp) -> None:
    try:
        rows = _sql("SELECT trade_date, symbol, status, close, exit_level, score, reasons "
                    "FROM workspace.screening.paper_trades "
                    "ORDER BY trade_date DESC, score DESC LIMIT 60")
    except DataUnavailable as exc:
        st.caption(f"Track record unavailable: {exc}")
        return
    if not rows:
        st.caption("No logged screens yet - hit the button above after this week's verdicts, "
                   "and this table will track what happened next.")
        return
    now = {r["symbol"]: r["close"] for _, r in dfp.iterrows()}
    body = ""
    for r in rows:
        logged = r.get("close")
        cur = now.get(r["symbol"])
        if logged and cur:
            ret = (float(cur) / float(logged) - 1) * 100
            ret_s = f"{ret:+.1f}%"
            color = "var(--pos-ink)" if ret >= 0 else "var(--neg-ink)"
        else:
            ret_s, color = "\u2014", "var(--muted)"
        stop = ("stop hit" if (r.get("exit_level") and cur and float(cur) < float(r["exit_level"]))
                else "")
        body += ("<tr>"
                 f'<td style="text-align:left">{_esc(r["symbol"].replace(".NS", ""))}</td>'
                 f'<td style="text-align:left">{_pill(r["status"])}</td>'
                 f'<td>{_esc(str(r["trade_date"])[:10])}</td>'
                 f'<td>{_RS}{float(logged):,.2f}</td>'
                 f'<td style="color:{color};font-weight:800">{_esc(ret_s)}</td>'
                 f'<td>{_esc(stop)}</td></tr>')
    st.markdown(
        '<div style="background:var(--surface);border:1px solid var(--line);border-radius:14px;'
        'padding:6px 14px 10px;overflow-x:auto"><table style="width:100%;border-collapse:collapse;'
        'font:600 12.5px var(--ui);color:var(--text)">'
        '<style>th{font:700 10px var(--ui);letter-spacing:.06em;text-transform:uppercase;'
        'color:var(--muted);padding:9px 10px 5px;text-align:center;border-bottom:1px solid var(--line)}'
        'td{padding:8px 10px;text-align:center;border-bottom:1px dashed var(--line)}'
        'tr:last-child td{border-bottom:none}</style>'
        '<tr><th style="text-align:left">Stock</th><th style="text-align:left">Verdict</th>'
        "<th>Logged</th><th>Then</th><th>Now</th><th>Stop</th></tr>" + body + "</table></div>",
        unsafe_allow_html=True)


# --------------------------------------------------------------- wishlist
def _numv(v):
    """float or None (NaN-safe) - pulse values arrive already _cell-cleaned."""
    try:
        f = float(v)
        return None if f != f else f
    except (TypeError, ValueError):
        return None


@st.cache_data(ttl=900, show_spinner=False)
def _perf_rets() -> dict:
    """1W / 1M / 3M price returns per symbol from the ingested daily candles."""
    rows = _sql("SELECT symbol, date_key, close FROM workspace.mdif_silver.fact_daily_candles "
                "WHERE is_current ORDER BY symbol, date_key")
    series = {}
    for r in rows:
        series.setdefault(r["symbol"], []).append(float(r["close"]))
    rets = {}
    for sym, closes in series.items():
        n = len(closes)
        if n < 2:
            continue
        c = closes[-1]

        def back(k):
            return (c / closes[-1 - k] - 1) * 100 if n > k else None

        rets[sym] = {"w": back(5), "m": back(21), "q": back(63)}
    return rets


def _pct_cell(v) -> str:
    if v is None:
        return '<td style="color:var(--muted)">\u2014</td>'
    color = "var(--pos-ink)" if v >= 0 else "var(--neg-ink)"
    return f'<td style="color:{color};font-weight:700">{v:+.1f}%</td>'


def _wishlist(dfp) -> None:
    """The wishlist: how each ingested stock is performing, at a glance."""
    _sec("activity", "Your 17 stocks", color="#0f57c2", bg="var(--inkbg)",
         sub="the wishlist \u00b7 how they're performing")
    try:
        rets = _perf_rets()
    except DataUnavailable as exc:
        st.caption(f"Performance history unavailable: {exc}")
        return
    body = ""
    for _, r in dfp.iterrows():
        pr = rets.get(r["symbol"], {})
        body += ("<tr>"
                 f'<td style="text-align:left"><b>{_esc(str(r.get("symbol", "")).replace(".NS", ""))}</b><br>'
                 f'<small style="color:var(--muted)">{_esc(str(r.get("sector", "")))}</small></td>'
                 f'<td style="font-weight:700">\u20b9{float(r["close"]):,.1f}</td>'
                 + _pct_cell(_numv(r["day_change_pct"]))
                 + _pct_cell(pr.get("w")) + _pct_cell(pr.get("m")) + _pct_cell(pr.get("q"))
                 + "</tr>")
    st.markdown(
        '<div style="background:var(--surface);border:1px solid var(--line);border-radius:14px;'
        'padding:6px 14px 10px;overflow-x:auto"><table style="width:100%;border-collapse:collapse;'
        'font:600 13px var(--ui);color:var(--text)">'
        '<style>th{font:700 10px var(--ui);letter-spacing:.06em;text-transform:uppercase;'
        'color:var(--muted);padding:10px 10px 6px;text-align:center;border-bottom:1px solid var(--line)}'
        'td{padding:10px;text-align:center;border-bottom:1px dashed var(--line);vertical-align:middle}'
        'tr:last-child td{border-bottom:none}</style>'
        '<tr><th style="text-align:left">Stock</th><th>Price</th><th>Today</th>'
        '<th>1W</th><th>1M</th><th>3M</th></tr>' + body + "</table></div>",
        unsafe_allow_html=True)


# --------------------------------------------------------------------- view
def render(records: list = None) -> None:
    """The Stocks tab: wishlist performance + the weekly screen + track record."""
    boot = st.empty()
    boot.markdown(_LOADER_HTML, unsafe_allow_html=True)
    try:
        dfp = pulse()
        res = screen_svc.run(dfp, symbols(), fundamentals, candles, macro(),
                             nifty=_nifty(), fii=_fii())
    except DataUnavailable as exc:
        boot.empty()
        st.error(f"The Stocks tab needs the ingested dataset and it is not reachable right now: {exc}")
        return
    boot.empty()
    if not res["rows"]:
        st.warning("The market-pulse table is empty - run the daily pipeline once and refresh.")
        return
    _wishlist(dfp)
    st.markdown("")
    _sec("sparkles", "Weekly screen", color="#6d28d9", bg="var(--inkbg)",
         sub="buy candidate / watch / avoid \u00b7 fixed rules, no guessing")
    _regime_strip(res)
    _summary(res)
    st.markdown("")
    _table(res)
    st.markdown("")
    _log_button(res, dfp)
    st.markdown("")
    _sec("info", "Track record", color="#0a8272", bg="var(--tealbg)",
         sub="what happened after past verdicts")
    _track_record(dfp)
    st.caption("Screening aid, not investment advice. Verdicts come from fixed rules over the "
               "Stock analysis project's ingested dataset plus live market signals - ask the "
               "AI Chat tab about any row in plain words.")
