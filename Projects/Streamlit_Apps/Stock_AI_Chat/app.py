"""Stock AI Chat - a live-data LLM analyst over your real Angel One portfolio.

Flow only: plumbing -> data -> sidebar widgets -> canvas (render iframes + chat).
All visuals live in ui/ (rendered iframes + restyled native widgets); market data in
services/broker.py (Angel One, Yahoo as fallback); all LLM access in services/llm.py.
"""
import datetime as dt
import html as _html
import json
import re
import zoneinfo
from contextlib import contextmanager

import streamlit as st

from services import broker as broker_svc
from services import feed
from services import news
from services import yahoo as market
from services.agent import TOOLS, run_agent, tool_label
from services.yahoo import DataUnavailable
from services.llm import CHAT_MODELS, ChatClient, build_messages
from ui import views
from ui import wishlist
from ui import tabsbar
from ui.theme import (inject_global_css, inject_parent_fx, inject_sidebar_state,
                      render, render_bridge, _rail_icon)
from ui.icons import bg_url

st.set_page_config(page_title="Stock AI - Portfolio Analyst", page_icon=bg_url("trend-up", "#0f57c2"), layout="wide", initial_sidebar_state="expanded")

WELCOME = (
    "**Hi, I'm your portfolio analyst.** I read **live quotes, daily candles and the "
    "latest headlines** straight from your **real Angel One account** (holdings and cash "
    "included), with Yahoo Finance as fallback - everything is live, nothing is batched.\n\n"
    "Try: *\"What should I buy today?\"* · *\"Why has LALITHAA fallen?\"* · "
    "*\"Deep dive on ONGC\"* · *\"Is ITC overbought?\"* · *\"Which holding should I trim?\"* · "
    "*\"Draft an order: buy 5 ONGC under \u20b9240\"* - Confirm the ticket and it places a "
    "**real order** through Angel One."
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

QUICK_CHAT = None  # filled in after QUICK: the 4 prompts shown as chips above the chat input

QUICK = [
    {"label": ":material/lightbulb:  What should I buy?",
     "prompt": "Suggest stocks worth buying now: shortlist 3 NSE candidates (my holdings or the wider market), "
               "pull live quotes and history for each with your tools, compare them, and pick ONE with a clear "
               "view, entry zone and key risks."},
    {"label": ":material/query_stats:  Analyse my portfolio",
     "prompt": "Analyse my overall portfolio: allocation, winners, losers and concentration risk."},
    {"label": ":material/search:  Weakest holding?",
     "prompt": "Which of my holdings looks the weakest right now, and why?"},
    {"label": ":material/balance:  Rank by risk",
     "prompt": "Rank my holdings by risk (volatility, distance from 52-week high) and explain each briefly."},
    {"label": ":material/manage_search:  ONGC deep dive",
     "prompt": "Give me a deep dive on ONGC: trend, technicals, my position and what to watch."},
    {"label": ":material/newspaper:  What's moving my stocks?",
     "prompt": "Check the latest news for each of my holdings and the overall Indian market, "
                "then tell me what is driving each stock right now."},
    {"label": ":material/checklist:  Review my holdings",
     "prompt": "Run a live review of each of my holdings with your tools - quote, history and "
               "fresh news for every one - then tell me which to keep, which to trim, and the "
               "single best add-on candidate today, with a clear verdict on each."},
    {"label": ":material/receipt_long:  Draft a buy order",
     "prompt": "I want to act on your analysis: pick the single best stock to buy today from my "
               "holdings or the wider NSE market, size it sensibly (1-5% of my current portfolio "
               "value), and draft the order ticket for my confirmation."},
]

QUICK_CHAT = QUICK[:4]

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


@st.cache_data(ttl=300, show_spinner=False)
def load_holdings():
    """Real holdings from Angel One; the saved Yahoo list as fallback."""
    try:
        rows, totals = broker_svc.get_broker().holdings()
        for r in rows:
            raw = str(r.get("tradingsymbol") or "")
            r["asym"] = raw
            r["symboltoken"] = str(r.get("symboltoken") or "")
            r["tradingsymbol"] = raw.replace("-EQ", "").replace("-BE", "").replace("-SM", "")
        return rows, totals, "angel"
    except Exception as exc:  # noqa: BLE001 - broker unreachable, fall back
        print(f"[portfolio] Angel One unavailable, Yahoo fallback: "
              f"{exc.__class__.__name__}: {str(exc)[:160]}")
        rows, totals = market.holdings()
        for r in rows:
            r.setdefault("asym", str(r.get("symbol") or ""))
            r.setdefault("symboltoken", "")
        return rows, totals, "yahoo"


@st.cache_data(ttl=120, show_spinner=False)
def load_funds():
    """Cash available to trade (the Angel One purse); None when the broker is down."""
    try:
        return float(broker_svc.get_broker().funds().get("available_cash") or 0.0)
    except Exception:  # noqa: BLE001 - purse read is best-effort
        return None


@st.cache_data(ttl=600, show_spinner=False)
def load_symbol_context(symbol, months, detailed, held_qty, held_avg, name=None):
    pair = _broker_pair(symbol)
    if pair:
        blocks = [broker_svc.get_broker().context_for(
            pair[0], pair[1], months=months, detailed=detailed,
            held_qty=held_qty, held_avg=held_avg)]
    else:
        blocks = [market.context_for(symbol, months=months, detailed=detailed,
                                     held_qty=held_qty, held_avg=held_avg)]
    # Recent headlines (best-effort): news often explains what the numbers show.
    try:
        head = news.digest(symbol, name=name)
        if head:
            blocks.append(head)
    except Exception:  # noqa: BLE001
        pass
    return "\n\n".join(blocks)


@st.cache_data(ttl=600, show_spinner=False)
def resolve_symbol_cached(query):
    hit = market.search_best(query)
    return {"symbol": hit.get("symbol")} if hit else None


def _resolve_symbol(raw):
    """Yahoo symbol for a model-supplied token like 'TCS', 'TCS-EQ' or 'ONGC.NS'."""
    q = str(raw).upper().strip()
    base = q.split("-")[0]
    if base.endswith(".NS"):
        base = base[:-3]
    for r in records:
        if r["tradingsymbol"].upper() in (q, base):
            return r.get("symbol") or market.norm_symbol(r["tradingsymbol"])
    hit = resolve_symbol_cached(base)
    if hit:
        return market.norm_symbol(hit["symbol"])
    raise ValueError(f"No NSE symbol found for '{raw}'. Try search_symbol first.")


def _held(sym):
    return next((r for r in records if r["tradingsymbol"] == sym), None)


def _broker_pair(sym):
    """(angel_symbol, token) for a display symbol, or None if unresolvable."""
    held = _held(sym)
    if held and held.get("symboltoken"):
        return held.get("asym") or held["tradingsymbol"], str(held["symboltoken"])
    try:
        return broker_svc.get_broker().resolve_token(sym)
    except Exception:  # noqa: BLE001 - broker down or unknown scrip
        return None


def _quote_any(sym):
    """Live quote: Angel One first, Yahoo fallback."""
    pair = _broker_pair(sym)
    if pair:
        try:
            q = broker_svc.get_broker().quote(pair[0], pair[1]) or {}
            if q.get("ltp"):
                return {"ltp": float(q.get("ltp") or 0), "open": float(q.get("open") or 0),
                        "high": float(q.get("high") or 0), "low": float(q.get("low") or 0),
                        "prev_close": float(q.get("close") or 0)}
        except Exception:  # noqa: BLE001
            pass
    return market.quote(_resolve_symbol(sym))


def run_tool(name, args):
    """Execute one model tool call against Yahoo Finance; returns compact text for the model."""
    if name == "search_symbol":
        hits = market.search(str(args.get("query", ""))[:30])
        rows = [{"symbol": h.get("symbol"), "name": h.get("name") or ""}
                for h in (hits or [])[:5]]
        return json.dumps(rows) if rows else f"No NSE match for '{args.get('query')}'."
    if name == "get_quote":
        ysym = _resolve_symbol(args.get("symbol", ""))
        sym = market.display_symbol(ysym)
        q = _quote_any(sym)
        held = _held(sym)
        pos = (f" | your position: {int(float(held['quantity']))} sh @ avg {float(held['averageprice']):.2f}"
               if held else " | not in your portfolio")
        return (f"{sym}: LTP {float(q.get('ltp', 0)):,.2f} | open {float(q.get('open', 0)):,.2f} | "
                f"high {float(q.get('high', 0)):,.2f} | low {float(q.get('low', 0)):,.2f} | "
                f"prev close {float(q.get('prev_close', 0)):,.2f} (INR){pos}")
    if name == "get_history":
        ysym = _resolve_symbol(args.get("symbol", ""))
        sym = market.display_symbol(ysym)
        months = max(3, min(12, int(args.get("months") or st.session_state["months"])))
        pair = _broker_pair(sym)
        if pair:
            try:
                b = broker_svc.get_broker()
                df = b.candles(pair[0], pair[1], days=months * 30 + 40)
                if not df.empty:
                    t = b.technicals(df, months)
                    lines = [f"{sym} | window {months}m (INR, NSE, live broker data):",
                             ", ".join(f"{k}: {v}" for k, v in t.items())]
                    held = _held(sym)
                    if held:
                        lines.append(f"your position: {int(float(held['quantity']))} sh @ avg "
                                     f"{float(held['averageprice']):,.2f}, P&L {float(held['pnl']):,.0f}")
                    return "\n".join(lines)
            except Exception:  # noqa: BLE001 - fall through to Yahoo
                pass
        df = market.candles(ysym, days=months * 30 + 40)
        if df.empty:
            return f"No candle data for {sym}."
        t = market.technicals(df, months)
        lines = [f"{sym} | window {months}m (INR, NSE):",
                 ", ".join(f"{k}: {v}" for k, v in t.items())]
        held = _held(sym)
        if held:
            lines.append(f"your position: {int(float(held['quantity']))} sh @ avg "
                         f"{float(held['averageprice']):,.2f}, P&L {float(held['pnl']):,.0f}")
        return "\n".join(lines)
    if name == "get_news":
        days = max(1, min(7, int(args.get("days") or 4)))
        if args.get("market"):
            items = news.market_news(days=min(days, 2), limit=6)
            head = f"Indian market - recent headlines (last {min(days, 2)} days):"
        else:
            ysym = _resolve_symbol(args.get("symbol", ""))
            sym = market.display_symbol(ysym)
            held = _held(sym)
            items = news.news_for(sym, name=(held or {}).get("name"), days=days, limit=6)
            head = f"{sym} - recent headlines (last {days} days):"
        if not items:
            return "No recent news found - say so and analyse the price data alone."
        lines = [head]
        for it in items:
            when = f" ({it['ago']})" if it.get("ago") else ""
            lines.append(f"- {it['title']}{when}")
        return "\n".join(lines)
    if name == "draft_order":
        ysym = _resolve_symbol(args.get("symbol", ""))
        sym = market.display_symbol(ysym)
        side = str(args.get("side") or "BUY").upper()
        if side not in ("BUY", "SELL"):
            raise ValueError("side must be BUY or SELL")
        qty = int(float(args.get("quantity") or 0))
        if qty <= 0:
            raise ValueError("quantity must be a positive number of shares")
        otype = "LIMIT" if str(args.get("order_type") or "").upper() == "LIMIT" else "MARKET"
        product = "INTRADAY" if str(args.get("product") or "").upper() == "INTRADAY" else "DELIVERY"
        q = _quote_any(sym)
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
        # Store the ticket for the UI confirmation gate. NOTHING is placed here -
        # only the user's Confirm click on the card sends it to Angel One.
        pair = _broker_pair(sym)
        st.session_state["order_ticket"] = {
            "side": side, "symbol": sym, "quantity": qty,
            "order_type": otype, "price": round(price, 2), "product": product,
            "ltp": ltp, "status": "awaiting",
            "asym": pair[0] if pair else "", "token": pair[1] if pair else "",
        }
        st.session_state["order_ack"] = False   # fresh ticket, fresh review
        return json.dumps({
            "drafted": True, "symbol": sym, "side": side, "quantity": qty,
            "order_type": otype, "price": round(price, 2), "product": product, "ltp": ltp,
            "note": ("Ticket card created for the user. NOTHING is placed until they hit "
                     "Confirm on the card - then it goes to Angel One as a REAL order."),
        })
    raise ValueError(f"Unknown tool '{name}'.")


# --- the unified agent: LIVE market tools only (chat never touches any ingested dataset)
ALL_TOOLS = TOOLS
_run_tool = run_tool
_tool_label = tool_label


def detect_symbol(prompt, records):
    """Display symbol for a stock mentioned in the prompt, else None.
    Holdings first (longest names first), then Yahoo symbol search."""
    words = set(re.findall(r"[A-Za-z]{2,}", prompt.upper()))
    held = {r["tradingsymbol"] for r in records}
    for sym in sorted(held, key=len, reverse=True):
        if sym in words:
            return sym
    # Only hit the Yahoo search API for ticker-like tokens typed in ALL CAPS
    # (e.g. ONGC, TCS); plain questions resolve to None instantly.
    caps = set(re.findall(r"\b[A-Z][A-Z0-9&.\-]{1,14}\b", prompt))
    for word in sorted(caps - STOPWORDS, key=len, reverse=True)[:2]:
        try:
            hit = market.search_best(word)
        except Exception:  # noqa: BLE001 - search is best-effort
            hit = None
        if hit:
            return hit["symbol"]
    return None


def portfolio_context(records, totals):
    """Markdown table of the live portfolio for the system prompt."""
    if not records:
        return ("# Your portfolio\nNo holdings yet - the user tracks stocks manually; "
                "they can add any NSE stock from the sidebar picker.")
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
        held = next((r for r in records if r["tradingsymbol"] == sym), None)
        held_qty = float(held["quantity"]) if held else None
        held_avg = float(held["averageprice"]) if held else None
        held_name = held.get("name") if held else None
        try:
            blocks.append(load_symbol_context(
                sym, int(st.session_state["months"]),
                st.session_state["length"] == "Detailed", held_qty, held_avg,
                held_name))
        except Exception as exc:  # noqa: BLE001
            blocks.append(f"(live data for {sym} unavailable: {exc})")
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
    if "429" in text or "too many requests" in text.lower():
        return ("The AI model is rate-limited right now. I already retried automatically "
                "several times over about a minute — please try again in a little while.")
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
    if lr:
        label, badge_cls = views.src_label(src)
    else:
        label, badge_cls = "No holdings tracked yet", "idle"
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
    for sym, tk in ((snap or {}).get("ticks") or {}).items():
        v = float(tk.get("ltp") or 0.0)
        if v > 0 and sym:
            out[f"tprice|{sym}"] = {"t": R + views._inr(v, 2)}
    if src == "poll":
        mkt_txt = "NSE · Live"
    else:
        mkt_txt = "NSE · " + ("Open" if market_open() else "Closed")
    dot = "pos" if src == "poll" else ("pos" if market_open() else "mut")
    out["mkt"] = {"t": mkt_txt}
    out["mktdot"] = {"c": f"dot {dot}"}
    return out


@st.fragment(run_every=3)
def live_bridge():
    """Every 5s: patch streamed LTPs into the already-rendered iframes (zero-height)."""
    if not data_ok:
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
data_ok = True
data_err = ""
port_src = "yahoo"
try:
    records, totals, port_src = load_holdings()
except DataUnavailable as exc:
    data_ok, data_err = False, str(exc)
except Exception as exc:  # noqa: BLE001
    data_ok, data_err = False, f"Unexpected error while loading the portfolio: {exc}"

# live price poller for every holding (Angel One LTP, Yahoo fallback)
_snap = {"source": "off", "ticks": {}, "last_tick": 0.0}
if data_ok and records:
    try:
        feed.ensure_feed(records)
        _snap = feed.live_snapshot()
        records, totals = feed.merge_live(records, totals, _snap)
    except Exception:  # noqa: BLE001 - the feed must never break the page
        pass

# the purse: cash available to trade (Angel One only; None hides the card)
cash = load_funds() if (data_ok and port_src == "angel") else None

# ----------------------------------------------------------------- sidebar
with st.sidebar:
    st.markdown('<div class="sb-brand"><span class="sb-logo">' + _rail_icon("trend-up", 20) +
                '</span><div><b>Stock AI</b><small>live portfolio analyst</small></div></div>',
                unsafe_allow_html=True)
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
                with st.spinner("Refreshing live prices from Angel One…"):
                    st.cache_data.clear()
                    load_holdings()   # force a fresh broker fetch right now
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
tabsbar.render_tabbar()
_V_CLS = {"buy now": "vbuy", "buy": "vbuy", "hold": "vhold", "trim": "vhold",
          "wait": "vwait", "avoid": "vavoid", "sell": "vavoid"}


def format_reply(text):
    """Make model answers scannable: color the verdict, tint the Why/Entry/
    Risk/Exit lead-ins. The model's own HTML is neutralised by escaping first,
    so the only tags in the output are the spans we inject."""
    t = _html.escape(text or "")

    def _verdict(m):
        cls = _V_CLS.get(m.group(2).lower())
        if not cls:
            return m.group(0)
        return m.group(1) + '<span class="vbadge ' + cls + '">' + m.group(2) + "</span>"
    t = re.sub(r"(Verdict\s*[-\u2013\u2014:]?\s*)\b(Buy now|Buy|Hold|Trim|Avoid|Sell|Wait)\b",
               _verdict, t, count=1, flags=re.I)

    def _label(m):
        lead = m.group(1)
        low = lead.lower()
        if "risk" in low:
            cls = "mlbl-risk"
        elif "exit" in low or "stop" in low:
            cls = "mlbl-exit"
        elif "entry" in low:
            cls = "mlbl-entry"
        else:
            cls = "mlbl-why"
        return '<span class="mlbl ' + cls + '">' + lead + ":</span>"
    t = re.sub(r"\*\*((?:Why|Entry|Exit/stop level|Exit|Main risk|Risk)[^*\n:]{0,32}):\*\*", _label, t)
    return t


# top-level so Streamlit pins it to the viewport bottom (in-tab chat_input renders inline)
prompt = st.chat_input("Ask about any NSE stock or your portfolio…")

tab_chat, tab_stocks = st.tabs(["AI Chat", "Stocks"])

with tab_chat:
    html, css = views.topbar(model_label=model_label, connected=data_ok, market_open=mkt,
                             source=_snap.get("source", "off"),
                             broker=("Angel One" if port_src == "angel" else "Yahoo Finance"))
    render(html, height=92, css=css, script=_MARK_TOP)

    if data_ok:
        html, css, height = views.portfolio_snapshot(records, totals,
                                                     source=_snap.get("source", "off"),
                                                     cash=cash)
        render(html, height=height, css=css, script=_MARK_SNAP)
        live_bridge()
    else:
        html, css, height = views.error_card("Market data unavailable", data_err)
        render(html, height=height, css=css)

    # ----------------------------------------------------------------- chat
    for msg in st.session_state["messages"]:
        with st.chat_message(msg["role"]):
            if msg["role"] == "assistant":
                st.markdown(format_reply(msg["content"]), unsafe_allow_html=True)
            else:
                st.markdown(msg["content"])


    _gate_rendered = False   # reset on every script run; the gate renders at most once

    def _render_order_gate(only_if_new=False):
        """The drafted-order confirmation card. Confirm places a REAL order on
        Angel One through the user's account - money moves when it fills.

        Renders at most once per script run: rendering it twice (an older ticket
        still awaiting plus a new draft in the same run) would reuse the
        order_ack widget key and crash the whole page.
        """
        global _gate_rendered
        ticket = st.session_state.get("order_ticket")
        if not ticket or ticket.get("status") != "awaiting":
            return
        if only_if_new and _gate_rendered:
            return
        html, css, height = views.order_ticket(ticket)
        render(html, height=height, css=css)
        if ticket.get("error"):
            st.error(f"Order NOT placed: {ticket['error']}")
        st.markdown('<div style="font-size:.78rem;color:var(--muted);font-weight:600;'
                    'padding:1px 4px 8px;"><b style="color:var(--text)">Real order.</b> '
                    'Confirm sends this to Angel One through your account - it can fill '
                    'for real money. Cancel discards it.</div>', unsafe_allow_html=True)
        ack = st.checkbox("I reviewed this ticket - Confirm places a REAL order",
                          key="order_ack")
        gate = st.columns(2)
        confirmed = gate[0].button(
            f"Confirm · {ticket['side']} {int(ticket['quantity'])} {ticket['symbol']}",
            disabled=not ack, type="primary", use_container_width=True)
        def _cancel_ticket():
            # runs as a callback BEFORE widgets instantiate on the next run, so
            # resetting the order_ack checkbox key here is legal (post-instantiation
            # writes raise StreamlitWidgetAlreadyInstantiatedError)
            st.session_state["messages"].append({
                "role": "assistant",
                "content": (f"Order ticket cancelled - {ticket['side']} "
                            f"{int(ticket['quantity'])} {ticket['symbol']}. Nothing was placed.")})
            st.session_state["order_ticket"] = None
            st.session_state["order_ack"] = False
        cancelled = gate[1].button("Cancel ticket", on_click=_cancel_ticket,
                                   use_container_width=True)
        if confirmed:
            try:
                with st.spinner("Placing the order on Angel One…"):
                    oid = broker_svc.get_broker().place_order(
                        ticket["side"], ticket.get("asym") or ticket["symbol"],
                        ticket.get("token") or "", int(ticket["quantity"]),
                        order_type=ticket["order_type"], price=float(ticket["price"] or 0),
                        product=ticket["product"])
                st.session_state["order_ticket"] = {**ticket, "status": "placed",
                                                    "order_id": oid}
                st.session_state["messages"].append({
                    "role": "assistant",
                    "content": (f"Order placed on Angel One - {ticket['side']} "
                                f"{int(ticket['quantity'])} {ticket['symbol']} "
                                f"({ticket['order_type']}), order id {oid}.")})
                st.cache_data.clear()   # holdings change after a fill
            except broker_svc.BrokerUnavailable as exc:
                st.session_state["order_ticket"]["error"] = str(exc)
            except Exception as exc:  # noqa: BLE001
                st.session_state["order_ticket"]["error"] = f"unexpected: {exc}"
            st.rerun()
        _gate_rendered = True

    _render_order_gate()

    with st.container(key="chipbar"):
        chiprow = st.columns(len(QUICK_CHAT), gap="small")
        for _c, _q in zip(chiprow, QUICK_CHAT):
            if _c.button(_q["label"], key="chip_" + _q["label"].split("/")[1].split(":")[0],
                         use_container_width=True):
                st.session_state["pending"] = _q["prompt"]
                st.rerun()

    if not prompt:
        prompt = st.session_state.pop("pending", None)
    else:
        st.session_state.pop("pending", None)

    if prompt:
        st.session_state["messages"].append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.spinner("Reading live data from your broker…"):
            lr, lt = ((records, totals) if not data_ok else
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
                    st.write(f"{_tool_label(name, args)}…")

                def _on_done(name, args, result):
                    brief = " ".join(str(result).split())[:120]
                    st.write(f"{_tool_label(name, args)} → {brief}…")

                try:
                    text, msgs = run_agent(client, messages, _run_tool,
                                           on_tool_start=_on_start, on_tool_done=_on_done,
                                           max_tokens=max_tokens, temperature=0.35,
                                           reasoning=reasoning, tools=ALL_TOOLS)
                except Exception as exc:  # noqa: BLE001
                    text, msgs = llm_error(exc), messages
                n_tools = sum(1 for m in msgs if m.get("role") == "tool")
                status.update(label=(f"Used {n_tools} live data lookup"
                                     f"{'s' if n_tools != 1 else ''}") if n_tools else "Answered from portfolio data",
                              state="complete", expanded=False)

            if text is not None:
                reply = text
                st.markdown(format_reply(reply), unsafe_allow_html=True)
            else:
                # Tool-round cap hit: force one final streamed answer without tools.
                think = st.empty()
                think.markdown('<div class="mkt-typing"><span></span><span></span>'
                               '<span></span></div>', unsafe_allow_html=True)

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

                _ph = st.empty()
                try:
                    _buf = ""
                    for _chunk in _final():
                        _buf += _chunk
                        _ph.markdown(_buf + " \u258c")
                    reply = _buf
                except Exception as exc:  # noqa: BLE001
                    reply = llm_error(exc)
                _ph.markdown(format_reply(reply), unsafe_allow_html=True)
        if not reply:
            reply = ("I could not finish that answer just now - the model stopped early. "
                     "Please ask again, or narrow the question (one stock at a time works best).")
        st.session_state["messages"].append({"role": "assistant", "content": reply})
        # A ticket drafted in THIS run shows immediately: the pre-chat-input call
        # above ran before the draft existed. only_if_new guards the reverse case
        # (an older ticket still awaiting) so the gate never renders twice per run.
        _render_order_gate(only_if_new=True)

with tab_stocks:
    wishlist.render(records, totals)
