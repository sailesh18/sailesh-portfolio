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

from services import feed
from services.agent import run_agent, tool_label
from services.broker import AngelBroker, BrokerUnavailable
from services.llm import CHAT_MODELS, ChatClient, build_messages
from ui import views
from ui.theme import (inject_global_css, inject_parent_fx, inject_sidebar_state,
                      render, render_bridge)

st.set_page_config(page_title="Stock AI - Portfolio Analyst", page_icon="📈", layout="wide", initial_sidebar_state="expanded")

WELCOME = (
    "**Hi, I'm your portfolio analyst.** I pull **live quotes, daily candles and your "
    "positions** from Angel One before answering, so every number is real.\n\n"
    "Try: *\"What should I buy today?\"* · *\"How is my portfolio doing?\"* · "
    "*\"Deep dive on ONGC-EQ\"* · *\"Is ITC-EQ overbought?\"* · "
    "*\"Draft an order: buy 5 ONGC under ₹240\"* — I draft the ticket, "
    "**you** confirm before anything executes."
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
    {"label": "🧾  Draft a buy order",
     "prompt": "I want to act on your analysis: pick the single best stock to buy today from my "
               "holdings or the wider NSE market, size it sensibly (1-5% of my current portfolio "
               "value), and draft the order ticket for my confirmation."},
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


@st.cache_data(ttl=120, show_spinner=False)
def load_funds():
    """The purse: available cash from Angel One; None when it can't be read."""
    try:
        return get_broker().funds()
    except Exception:  # noqa: BLE001 - the purse display must never break the page
        return None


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
    if name == "draft_order":
        sym, tok = _resolve_symbol(args.get("symbol", ""))
        side = str(args.get("side") or "BUY").upper()
        if side not in ("BUY", "SELL"):
            raise ValueError("side must be BUY or SELL")
        qty = int(float(args.get("quantity") or 0))
        if qty <= 0:
            raise ValueError("quantity must be a positive number of shares")
        otype = "LIMIT" if str(args.get("order_type") or "").upper() == "LIMIT" else "MARKET"
        product = "INTRADAY" if str(args.get("product") or "").upper() == "INTRADAY" else "DELIVERY"
        q = get_broker().quote(sym, tok) or {}
        ltp = float(q.get("ltp") or 0.0)
        price = float(args.get("price") or 0.0)
        if otype == "LIMIT" and price <= 0:
            price = ltp
        held = _held(sym)
        held_qty = int(float(held["quantity"])) if held else 0
        if side == "SELL" and product == "DELIVERY":
            if held_qty <= 0:
                raise ValueError(f"you do not hold {sym}; only an INTRADAY (MIS) sell "
                                 "can be drafted for it")
            qty = min(qty, held_qty)   # a CNC sell can never exceed the held quantity
        # Store the ticket for the UI confirmation gate. NOTHING is placed here.
        st.session_state["order_ticket"] = {
            "side": side, "symbol": sym, "token": str(tok), "quantity": qty,
            "order_type": otype, "price": round(price, 2), "product": product,
            "ltp": ltp, "status": "awaiting",
        }
        return json.dumps({
            "drafted": True, "symbol": sym, "side": side, "quantity": qty,
            "order_type": otype, "price": round(price, 2), "product": product, "ltp": ltp,
            "note": ("Ticket card created for the user. The order has NOT been placed - it "
                     "executes only if the user presses Confirm on the card. Say it awaits "
                     "their confirmation."),
        })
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


def portfolio_context(records, totals, funds=None):
    """Markdown table of the live portfolio for the system prompt."""
    if not records:
        return "# Your portfolio\nNo holdings found in this Angel One account."
    lines = [f"# Your portfolio (live, {totals['n']} holdings)",
             f"Invested \u20b9{totals['invested']:,.0f} | current \u20b9{totals['current']:,.0f} | "
             f"total P&L \u20b9{totals['pnl']:,.0f} ({totals['pnl_pct']:+.2f}%) | "
             f"day P&L \u20b9{totals['day_pnl']:,.0f}",
             "| Symbol | Qty | Avg | LTP | All-time % | Day % |",
             "| --- | --- | --- | --- | --- | --- |"]
    if funds is not None:
        lines.insert(2, f"Available cash (purse) \u20b9{float(funds.get('available_cash') or 0):,.2f} "
                        "- any BUY draft must fit inside this budget.")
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
        blocks.append(portfolio_context(records, totals, load_funds()))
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


# ----------------------------------------------------------------- live feed
_MARK_SNAP = "window.frameElement&&window.frameElement.setAttribute('data-live-snap','1')"
_MARK_TOP = "window.frameElement&&window.frameElement.setAttribute('data-live-top','1')"


def _live_payload(snap, lr, lt):
    """{data-p key: {text/class}} patches for the snapshot + topbar iframes."""
    R = views.RUPEE
    src = (snap or {}).get("source") or "off"
    label, badge_cls = views.src_label(src)
    out = {"src": {"t": "● " + label, "c": f"live-badge {badge_cls}"}}
    out["cur"] = {"t": R + views._inr(float(lt.get("current") or 0.0), 0)}
    pnl = float(lt.get("pnl") or 0.0)
    pnl_pct = float(lt.get("pnl_pct") or 0.0)
    out["pnl"] = {"t": (R if pnl >= 0 else "-" + R) + views._inr(abs(pnl), 0)}
    out["pnlv"] = {"c": "stat-value " + ("pos" if pnl >= 0 else "neg")}
    out["pnlp"] = {"t": f"{'+' if pnl_pct >= 0 else ''}{views._inr(pnl_pct, 2)}% all-time",
                   "c": "stat-sub " + ("pos" if pnl_pct >= 0 else "neg")}
    day = float(lt.get("day_pnl") or 0.0)
    out["day"] = {"t": (R if day >= 0 else "-" + R) + views._inr(abs(day), 0)}
    out["dayv"] = {"c": "stat-value " + ("pos" if day >= 0 else "neg")}
    out["days"] = {"c": "stat-sub " + ("pos" if day >= 0 else "neg")}
    for r in lr:
        sym = str(r.get("tradingsymbol") or "")
        if not sym:
            continue
        p = float(r.get("pnl_pct") or 0.0)
        d = float(r.get("day_pct") or 0.0)
        out[f"ltp|{sym}"] = {"t": R + views._inr(r.get("ltp") or 0, 2)}
        out[f"pnlc|{sym}"] = {"t": ("+" if p >= 0 else "") + views._inr(p, 1) + "%",
                              "c": "pnl " + ("pos" if p >= 0 else "neg")}
        out[f"dpc|{sym}"] = {"t": ("+" if d >= 0 else "") + views._inr(d, 2) + "%",
                             "c": "dpc " + ("pos" if d >= 0 else "neg")}
    if src == "ws":
        mkt_txt = "NSE · Streaming"
    elif src == "poll":
        mkt_txt = "NSE · Polling"
    else:
        mkt_txt = "NSE · " + ("Open" if market_open() else "Closed")
    dot = "pos" if src in ("ws", "poll") else ("pos" if market_open() else "mut")
    out["mkt"] = {"t": mkt_txt}
    out["mktdot"] = {"c": f"dot {dot}"}
    return out


@st.fragment(run_every=5)
def live_bridge():
    """Every 5s: patch streamed LTPs into the already-rendered iframes (zero-height)."""
    if not broker_ok:
        return
    try:
        snap = feed.live_snapshot()
        lr, lt = feed.merge_live(records, totals, snap)
        render_bridge(_live_payload(snap, lr, lt))
    except Exception:  # noqa: BLE001
        pass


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

# live tick stream: WebSocket LTP feed for every holding (REST-poll fallback)
_snap = {"source": "off", "ticks": {}, "last_tick": 0.0}
if broker_ok and records:
    try:
        feed.ensure_feed(get_broker(), records)
        _snap = feed.live_snapshot()
        records, totals = feed.merge_live(records, totals, _snap)
    except Exception:  # noqa: BLE001 - the feed must never break the page
        pass

# the purse: available cash to trade (read-only, cached briefly)
funds = None
if broker_ok:
    try:
        funds = load_funds()
    except Exception:  # noqa: BLE001 - never break the page on funds
        funds = None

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

    # footer pinned to the bottom
    with st.container(key="sb_footer"):
        with st.container(key="sb_refresh"):
            if st.button("Refresh live data", use_container_width=True):
                with st.spinner("Refreshing live data from Angel One…"):
                    st.cache_data.clear()
                    load_holdings()   # force a fresh Angel One fetch right now
                st.session_state["last_refresh"] = dt.datetime.now(
                    zoneinfo.ZoneInfo("Asia/Kolkata")).strftime("%H:%M:%S IST")
                st.rerun()
        stamp = st.session_state.get("last_refresh")
        if stamp:
            st.markdown(f'<div class="sb-updated">Updated {stamp}</div>', unsafe_allow_html=True)

    pill_model = "custom service" if st.session_state["custom_model"].strip() else st.session_state["model"]
    inject_sidebar_state({
        "analyst": f"{st.session_state['persona'].split()[0]} · {st.session_state['length']}",
        "data": f"{'portfolio+' if st.session_state['holdings_ctx'] else 'stock only'} · {st.session_state['months']}m",
        "prompts": f"{len(QUICK)} ready",
    })

# ----------------------------------------------------------------- canvas
model_label = st.session_state["custom_model"].strip() or st.session_state["model"]
html, css = views.topbar(model_label=model_label, connected=broker_ok, market_open=mkt,
                         source=_snap.get("source", "off"))
render(html, height=92, css=css, script=_MARK_TOP)

if broker_ok:
    html, css, height = views.portfolio_snapshot(records, totals,
                                                 source=_snap.get("source", "off"),
                                                 funds=funds)
    render(html, height=height, css=css, script=_MARK_SNAP)
    live_bridge()
else:
    html, css, height = views.error_card("Angel One data unavailable", broker_err)
    render(html, height=height, css=css)

# ----------------------------------------------------------------- chat
for msg in st.session_state["messages"]:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])


def _render_order_gate():
    """The drafted-order confirmation card: NOTHING reaches Angel One until the
    user ticks the acknowledgement and presses Confirm."""
    ticket = st.session_state.get("order_ticket")
    if not ticket or ticket.get("status") != "awaiting":
        return
    R = views.RUPEE
    html, css, height = views.order_ticket(ticket)
    render(html, height=height, css=css)
    if ticket.get("error"):
        st.error(f"Order NOT placed: {ticket['error']}")
    st.markdown('<div style="font-size:.78rem;color:var(--muted);font-weight:600;'
                'padding:1px 4px 8px;">⚠️ <b style="color:var(--text)">Real money.</b> '
                'Confirming sends this order to Angel One on your live account; '
                'Cancel discards it.</div>', unsafe_allow_html=True)
    ack = st.checkbox("I reviewed this ticket — placing it will move real money",
                      key="order_ack")
    gate = st.columns(2)
    confirmed = gate[0].button(
        f"Confirm · {ticket['side']} {int(ticket['quantity'])} {ticket['symbol']}",
        disabled=not ack, type="primary", use_container_width=True)
    cancelled = gate[1].button("Cancel ticket", use_container_width=True)
    if confirmed:
        if not market_open():
            st.session_state["order_ticket"]["error"] = (
                "NSE cash market is closed (Mon–Fri, 9:15–15:30 IST). "
                "Retry during market hours.")
        else:
            try:
                with st.spinner("Placing order on Angel One…"):
                    oid = get_broker().place_order(
                        ticket["side"], ticket["symbol"], ticket["token"], ticket["quantity"],
                        ticket["order_type"], ticket["price"], ticket["product"])
                oid = str(oid)
                px = (f"LIMIT {R}{float(ticket['price']):,.2f}" if ticket["order_type"] == "LIMIT"
                      else f"MARKET (~{R}{float(ticket['ltp'] or 0):,.2f})")
                st.session_state["messages"].append({
                    "role": "assistant",
                    "content": (f"✅ **Order placed** — {ticket['side']} "
                                f"{int(ticket['quantity'])} {ticket['symbol']} · "
                                f"{ticket['product']} · {px} · Angel One order ID `{oid}`. "
                                "Holdings will refresh in a moment.")})
                st.session_state["order_ticket"] = None
                st.cache_data.clear()
                try:
                    load_holdings()
                except Exception:  # noqa: BLE001 - snapshot refresh is best-effort
                    pass
            except Exception as exc:  # noqa: BLE001 - keep the ticket, show the error
                st.session_state["order_ticket"]["error"] = str(exc)[:300]
        st.rerun()
    if cancelled:
        st.session_state["messages"].append({
            "role": "assistant",
            "content": (f"🚫 Order ticket cancelled — {ticket['side']} "
                        f"{int(ticket['quantity'])} {ticket['symbol']}. Nothing was placed.")})
        st.session_state["order_ticket"] = None
        st.rerun()


_render_order_gate()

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
        lr, lt = ((records, totals) if not broker_ok else
                  feed.merge_live(records, totals, feed.live_snapshot()))
        context_md = build_context(prompt, lr, lt)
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
    # The gate renders here too so a ticket drafted in THIS run shows immediately
    # (the pre-chat-input call above ran before the draft existed).
    _render_order_gate()
