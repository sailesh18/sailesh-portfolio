"""Stock AI Chat - a live-data LLM analyst over your Angel One portfolio.

Flow only: plumbing -> data -> sidebar widgets -> canvas (render iframes + chat).
All visuals live in ui/ (rendered iframes + restyled native widgets); all market data
in services/broker.py; all LLM access in services/llm.py.
"""
import datetime as dt
import json
import re
import zoneinfo
from contextlib import contextmanager

import streamlit as st

from services.agent import run_agent, tool_label
from services.broker import AngelBroker, BrokerUnavailable
from services.llm import CHAT_MODELS, ChatClient, build_messages
from ui import views
from ui.theme import inject_global_css, inject_parent_fx, inject_sidebar_state, render

st.set_page_config(page_title="Stock AI - Portfolio Analyst", page_icon="📈", layout="wide")

WELCOME = (
    "**Hi, I'm your portfolio analyst.** I pull **live quotes, daily candles and your "
    "positions** from Angel One before answering, so every number is real.\n\n"
    "Try: *\"What should I buy today?\"* · *\"How is my portfolio doing?\"* · "
    "*\"Deep dive on ONGC-EQ\"* · *\"Is ITC-EQ overbought?\"*"
)

DEFAULTS = {
    "model": CHAT_MODELS["gpt-oss-120b"]["label"],
    "custom_model": "",
    "persona": "Research analyst",
    "length": "Concise",
    "holdings_ctx": True,
    "months": 6,
}
for key, value in DEFAULTS.items():
    st.session_state.setdefault(key, value)
if "messages" not in st.session_state:
    st.session_state["messages"] = [{"role": "assistant", "content": WELCOME}]

MODEL_LABELS = [m["label"] for m in CHAT_MODELS.values()]
# A picker value saved from an older release may no longer exist; fall back safely.
if st.session_state.get("model") not in MODEL_LABELS:
    st.session_state["model"] = DEFAULTS["model"]

QUICK = [
    {"label": "💡  What should I buy?",
     "prompt": "Suggest stocks worth buying now: shortlist 3 NSE candidates (my holdings or the wider market), "
               "pull live quotes and history for each with your tools, compare them, and pick ONE with a clear "
               "view, entry zone and key risks."},
    {"label": "📊  Analyse my portfolio",
     "prompt": "Analyse my overall portfolio: allocation, winners, losers and concentration risk."},
    {"label": "🔍  Weakest holding?",
     "prompt": "Which of my holdings looks the weakest right now, and why?"},
    {"label": "⚖️  Rank by risk",
     "prompt": "Rank my holdings by risk (volatility, distance from 52-week high) and explain each briefly."},
    {"label": "🩺  ONGC-EQ deep dive",
     "prompt": "Give me a deep dive on ONGC-EQ: trend, technicals, my position and what to watch."},
]

STOPWORDS = {
    "PORTFOLIO", "MY", "STOCKS", "STOCK", "ALL", "THE", "A", "AN", "IS", "WHAT", "HOW", "WHY",
    "SHOULD", "I", "ON", "OF", "FOR", "IN", "ARE", "DO", "DOES", "AND", "TO", "WHICH", "BEST",
    "WORST", "SELL", "BUY", "HOLD", "ANALYSIS", "ANALYSE", "ANALYZE", "DEEP", "DIVE", "TELL",
    "ABOUT", "RISK", "RETURN", "RETURNS", "PERFORMANCE", "TODAY", "NOW", "IT", "ITS", "TREND",
    "TECHNICAL", "FUNDAMENTAL", "MARKET", "NSE", "INDIA", "OVERBOUGHT", "OVERSOLD", "WEAKEST",
    "STRONGEST", "RANK", "LOOKS", "LOOK", "GIVE", "ME", "PLEASE", "ANY", "CAN", "YOU", "BE",
    "WORRIED", "LOSERS", "WINNERS", "DONE", "DOING", "ALLOCATION", "CONCENTRATION", "BRIEFLY",
    "EXPLAIN", "EACH", "EVERY", "MINE", "HOLDINGS", "HOLDING",
}


# ----------------------------------------------------------------- helpers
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


@st.cache_resource(show_spinner=False)
def get_broker():
    return AngelBroker()


@st.cache_data(ttl=300, show_spinner=False)
def load_holdings():
    return get_broker().holdings()


@st.cache_data(ttl=300, show_spinner=False)
def load_symbol_context(symbol, token, months, detailed, held_qty, held_avg):
    return get_broker().context_for(symbol, token, months=months, detailed=detailed,
                                    held_qty=held_qty, held_avg=held_avg)


@st.cache_data(ttl=600, show_spinner=False)
def resolve_symbol_cached(query):
    hit = get_broker().search_best(query)
    return {"tradingsymbol": hit.get("tradingsymbol"),
            "symboltoken": hit.get("symboltoken")} if hit else None


def _resolve_symbol(raw):
    """(tradingsymbol, token) for a model-supplied symbol like 'TCS' or 'TCS-EQ'."""
    q = str(raw).upper().strip()
    base = q.split("-")[0]
    for r in records:
        if r["tradingsymbol"].upper() in (q, base + "-EQ"):
            return r["tradingsymbol"], r["symboltoken"]
    hit = resolve_symbol_cached(base)
    if hit:
        return hit["tradingsymbol"], hit["symboltoken"]
    raise ValueError(f"No NSE symbol found for '{raw}'. Try search_symbol first.")


def _held(sym):
    return next((r for r in records if r["tradingsymbol"] == sym), None)


def run_tool(name, args):
    """Execute one model tool call against Angel One; returns compact text for the model."""
    if name == "search_symbol":
        hits = get_broker().search(str(args.get("query", ""))[:30])
        rows = [{"symbol": h.get("tradingsymbol"), "token": h.get("symboltoken"),
                 "name": h.get("name") or h.get("companyname") or ""}
                for h in (hits or [])[:5]]
        return json.dumps(rows) if rows else f"No NSE match for '{args.get('query')}'."
    if name == "get_quote":
        sym, tok = _resolve_symbol(args.get("symbol", ""))
        q = get_broker().quote(sym, tok) or {}
        if not q:
            return f"Quote unavailable for {sym}."
        held = _held(sym)
        pos = (f" | your position: {int(float(held['quantity']))} sh @ avg {float(held['averageprice']):.2f}"
               if held else " | not in your portfolio")
        return (f"{sym}: LTP {float(q.get('ltp', 0)):,.2f} | open {float(q.get('open', 0)):,.2f} | "
                f"high {float(q.get('high', 0)):,.2f} | low {float(q.get('low', 0)):,.2f} | "
                f"prev close {float(q.get('close', 0)):,.2f} (INR){pos}")
    if name == "get_history":
        sym, tok = _resolve_symbol(args.get("symbol", ""))
        months = max(3, min(12, int(args.get("months") or st.session_state["months"])))
        df = get_broker().candles(sym, tok, days=months * 30 + 40)
        if df.empty:
            return f"No candle data for {sym}."
        t = AngelBroker.technicals(df, months)
        lines = [f"{sym} | window {months}m (INR, NSE):",
                 ", ".join(f"{k}: {v}" for k, v in t.items())]
        held = _held(sym)
        if held:
            lines.append(f"your position: {int(float(held['quantity']))} sh @ avg "
                         f"{float(held['averageprice']):.2f}, P&L {float(held['pnl']):,.0f}")
        return "\n".join(lines)
    raise ValueError(f"Unknown tool '{name}'.")


def detect_symbol(prompt, records):
    """(symbol, token) for a stock mentioned in the prompt, else None.
    Holdings first (longest base names first), then Angel One symbol search."""
    words = set(re.findall(r"[A-Za-z]{2,}", prompt.upper()))
    symbols = {r["tradingsymbol"]: r["symboltoken"] for r in records}
    for sym in sorted(symbols, key=lambda s: len(s.split("-")[0]), reverse=True):
        if sym.split("-")[0] in words:
            return sym, symbols[sym]
    # Only hit the (slow) Angel One search API for ticker-like tokens typed in
    # ALL CAPS (e.g. ONGC, TCS); plain questions resolve to None instantly.
    caps = set(re.findall(r"\b[A-Z][A-Z0-9&.\-]{1,14}\b", prompt))
    for word in sorted(caps - STOPWORDS, key=len, reverse=True)[:2]:
        try:
            hit = get_broker().search_best(word)
        except Exception:  # noqa: BLE001 - search is best-effort
            hit = None
        if hit:
            return hit["tradingsymbol"], hit["symboltoken"]
    return None


def portfolio_context(records, totals):
    """Markdown table of the live portfolio for the system prompt."""
    if not records:
        return "# Your portfolio\nNo holdings found in this Angel One account."
    lines = [f"# Your portfolio (live, {totals['n']} holdings)",
             f"Invested \u20b9{totals['invested']:,.0f} | current \u20b9{totals['current']:,.0f} | "
             f"total P&L \u20b9{totals['pnl']:,.0f} ({totals['pnl_pct']:+.2f}%) | "
             f"day P&L \u20b9{totals['day_pnl']:,.0f}",
             "| Symbol | Qty | Avg | LTP | All-time % | Day % |",
             "| --- | --- | --- | --- | --- | --- |"]
    for r in records:
        lines.append(
            f"| {r['tradingsymbol']} | {int(float(r['quantity']))} | \u20b9{float(r['averageprice']):.2f} "
            f"| \u20b9{float(r['ltp']):.2f} | {float(r['pnl_pct']):+.1f}% | {float(r['day_pct']):+.2f}% |")
    return "\n".join(lines)


def build_context(prompt, records, totals):
    """Live-data blocks for the system prompt: stock deep-dive + portfolio table."""
    blocks = []
    sym = detect_symbol(prompt, records)
    if sym:
        symbol, token = sym
        held = next((r for r in records if r["tradingsymbol"] == symbol), None)
        held_qty = float(held["quantity"]) if held else None
        held_avg = float(held["averageprice"]) if held else None
        try:
            blocks.append(load_symbol_context(
                symbol, str(token), int(st.session_state["months"]),
                st.session_state["length"] == "Detailed", held_qty, held_avg))
        except Exception as exc:  # noqa: BLE001
            blocks.append(f"(live data for {symbol} unavailable: {exc})")
    if st.session_state["holdings_ctx"] or sym is None:
        blocks.append(portfolio_context(records, totals))
    return "\n\n".join(blocks)


def active_service():
    custom = st.session_state["custom_model"].strip()
    if custom:
        return custom
    for m in CHAT_MODELS.values():
        if m["label"] == st.session_state["model"]:
            return m["service"]
    return CHAT_MODELS["gpt-oss-120b"]["service"]


def llm_error(exc):
    text = str(exc)
    if "403" in text or "permission" in text.lower():
        return ("I couldn't reach that model (permission denied for the app). "
                "Try another model from the sidebar, or paste a model service the app can "
                "execute (e.g. `workspace.default.databricks-gpt-oss-120b`) into "
                "**Custom model service** and try again.")
    return f"Something went wrong while calling the model:\n\n`{text[:400]}`"


@contextmanager
def group(key, title, expanded=True):
    with st.container(key=f"grp_{key}"):
        with st.expander(title, expanded=expanded):
            yield


# ----------------------------------------------------------------- data (before UI)
inject_global_css()
inject_parent_fx()

mkt = market_open()
records, totals = [], {"invested": 0.0, "current": 0.0, "pnl": 0.0, "pnl_pct": 0.0,
                         "day_pnl": 0.0, "n": 0}
broker_ok = True
broker_err = ""
try:
    records, totals = load_holdings()
except BrokerUnavailable as exc:
    broker_ok, broker_err = False, str(exc)
except Exception as exc:  # noqa: BLE001
    broker_ok, broker_err = False, f"Unexpected error while loading holdings: {exc}"

# ----------------------------------------------------------------- sidebar
with st.sidebar:
    st.markdown('<div class="sb-label">Analyst</div>', unsafe_allow_html=True)
    with group("analyst", "Model & style"):
        st.selectbox("Model", options=MODEL_LABELS, key="model")
        st.text_input("Custom model (or model service)", key="custom_model",
                      placeholder="system.ai.gpt-oss-20b or workspace.default.my-model")
        st.radio("Persona", options=("Research analyst", "Balanced coach", "Explainer"), key="persona")
        st.radio("Reply length", options=("Concise", "Detailed"), key="length")

    st.markdown('<div class="sb-label">Live data</div>', unsafe_allow_html=True)
    with group("data", "Data context"):
        st.checkbox("Include my portfolio in every answer", key="holdings_ctx")
        st.slider("Chart window (months)", 3, 12, key="months")

    with group("prompts", "Quick prompts", expanded=False):
        for i, quick in enumerate(QUICK):
            if st.button(quick["label"], key=f"qp_{i}", use_container_width=True):
                st.session_state["pending"] = quick["prompt"]
                st.rerun()

    # status footer pinned to the bottom
    with st.container(key="sb_footer"):
        state = "Angel One · connected" if broker_ok else "Angel One · offline"
        status_cls = "" if broker_ok else " idle"
        detail = (f"{totals['n']} holdings · NSE {'open' if mkt else 'closed'}"
                  if broker_ok else "retry via the button below")
        st.markdown(
            f'<div class="sb-status{status_cls}"><span class="dot"></span>'
            f"<div><b>{state}</b><small>{detail}</small></div></div>",
            unsafe_allow_html=True)
        with st.container(key="sb_refresh"):
            if st.button("Refresh live data", use_container_width=True):
                st.cache_data.clear()
                st.rerun()

    pill_model = "custom service" if st.session_state["custom_model"].strip() else st.session_state["model"]
    inject_sidebar_state({
        "analyst": f"{st.session_state['persona'].split()[0]} · {st.session_state['length']}",
        "data": f"{'portfolio+' if st.session_state['holdings_ctx'] else 'stock only'} · {st.session_state['months']}m",
        "prompts": f"{len(QUICK)} ready",
    })

# ----------------------------------------------------------------- canvas
model_label = st.session_state["custom_model"].strip() or st.session_state["model"]
html, css = views.topbar(model_label=model_label, connected=broker_ok, market_open=mkt)
render(html, height=92, css=css)

if broker_ok:
    html, css, height = views.portfolio_snapshot(records, totals)
    render(html, height=height, css=css)
else:
    html, css, height = views.error_card("Angel One data unavailable", broker_err)
    render(html, height=height, css=css)

# ----------------------------------------------------------------- chat
for msg in st.session_state["messages"]:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

prompt = st.chat_input("Ask about any NSE stock or your portfolio…")
if not prompt:
    prompt = st.session_state.pop("pending", None)
else:
    st.session_state.pop("pending", None)

if prompt:
    st.session_state["messages"].append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.spinner("Reading live data from Angel One…"):
        context_md = build_context(prompt, records, totals)
    client = ChatClient(active_service())
    messages = build_messages(st.session_state["messages"], context_md,
                              persona=st.session_state["persona"])
    max_tokens = 2000 if st.session_state["length"] == "Detailed" else 1200
    reasoning = "medium" if st.session_state["length"] == "Detailed" else "low"

    with st.chat_message("assistant"):
        reply = None
        with st.status("Thinking through live data…", expanded=True) as status:
            def _on_start(name, args):
                st.write(f"⏳ {tool_label(name, args)}…")

            def _on_done(name, args, result):
                brief = " ".join(str(result).split())[:120]
                st.write(f"✔ {tool_label(name, args)} → {brief}…")

            try:
                text, msgs = run_agent(client, messages, run_tool,
                                       on_tool_start=_on_start, on_tool_done=_on_done,
                                       max_tokens=max_tokens, temperature=0.35,
                                       reasoning=reasoning)
            except Exception as exc:  # noqa: BLE001
                text, msgs = llm_error(exc), messages
            n_tools = sum(1 for m in msgs if m.get("role") == "tool")
            status.update(label=(f"Used {n_tools} live data lookup"
                                 f"{'s' if n_tools != 1 else ''}") if n_tools else "Answered from portfolio data",
                          state="complete", expanded=False)

        if text is not None:
            reply = text
            st.markdown(reply)
        else:
            # Tool-round cap hit: force one final streamed answer without tools.
            think = st.empty()
            think.markdown("_Working out the answer…_")

            # Belt and braces: drop any streamed chunk that is leaked tool syntax.
            _TOOL_SYNTAX = ("<tool_call", "</tool_call", "<function=", "</function>",
                            "<parameter=", "</parameter>")

            def _final():
                started = False
                for chunk in client.stream(msgs, max_tokens=max_tokens,
                                           temperature=0.35, reasoning=reasoning):
                    if any(bad in chunk for bad in _TOOL_SYNTAX):
                        continue
                    if not started:
                        think.empty()
                        started = True
                    yield chunk

            try:
                reply = st.write_stream(_final())
            except Exception as exc:  # noqa: BLE001
                think.empty()
                reply = llm_error(exc)
                st.markdown(reply)
    st.session_state["messages"].append(
        {"role": "assistant", "content": reply or "_(no response from the model)_"})
