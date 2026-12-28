"""Tool-calling agent for the Stock Analysis tab chatbot.

Same loop as services/agent.py (run_agent is shared), but every tool is
MDIF-warehouse-grounded: the ingested 17-stock NSE dataset - daily candles,
scored news, fundamentals and the gold market-pulse table. The tool executor
itself lives in ui/analysis.py next to the cached loaders; this module only
carries the tool schemas, the UI labels and the system prompt.
"""
from .agent import run_agent

STOCKS_NOTE = ("One of the 17 ingested NSE symbols, in short form (TCS, INFY, ONGC, "
               "RELIANCE, HDFC Bank, ICICI Bank, Axis Bank, Kotak Bank, SBI, Bajaj "
               "Finance is NOT ingested; always resolve via list_stocks when unsure).")

MDIF_TOOLS = [
    {"type": "function", "function": {
        "name": "list_stocks",
        "description": ("The 17 NSE stocks ingested in the warehouse, with sector. "
                        "Call this first when unsure whether a stock is covered, or "
                        "when resolving a company name to its ingested symbol."),
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "get_stock_pulse",
        "description": ("Latest daily market-pulse row for one ingested stock: last close, "
                        "day change %, vs-benchmark %, distance from 52-week high, VIX/USD-INR "
                        "context, PE, analyst target and rating, news sentiment, latest "
                        "headline. The fastest single-call overview of a stock."),
        "parameters": {"type": "object",
                       "properties": {"symbol": {"type": "string",
                                                 "description": "Short symbol, e.g. 'TCS' or 'HDFC Bank'"}},
                       "required": ["symbol"]}}},
    {"type": "function", "function": {
        "name": "get_price_history",
        "description": ("Daily close history for one ingested stock: period return %, high/low, "
                        "first/last close and date, average volume, and 5-day vs prior-5-day "
                        "trend. Use for 'how has X done over the last N days'."),
        "parameters": {"type": "object",
                       "properties": {"symbol": {"type": "string",
                                                 "description": "Short symbol, e.g. 'INFY'"},
                                       "days": {"type": "integer",
                                                "description": "Look-back window in sessions (5-270); default 90"}},
                       "required": ["symbol"]}}},
    {"type": "function", "function": {
        "name": "get_news_sentiment",
        "description": ("Scored news headlines and daily sentiment for one ingested stock "
                        "(or, with no symbol, the whole ingested market). Sentiment scores are "
                        "per-headline and daily, in [-1, 1]. ALWAYS call this before "
                        "explaining a price move or giving a view on a stock."),
        "parameters": {"type": "object",
                       "properties": {"symbol": {"type": "string",
                                                 "description": "Short symbol, e.g. 'ONGC'; omit for market-wide"},
                                       "days": {"type": "integer",
                                                "description": "How far back to look (1-30 days); default 7"}}}}},
    {"type": "function", "function": {
        "name": "get_fundamentals",
        "description": ("Snapshot fundamentals for one ingested stock: price, trailing/forward "
                        "PE and EPS, dividend, beta, 52-week range, analyst target and rating, "
                        "margins, growth, ROE, debt-to-equity."),
        "parameters": {"type": "object",
                       "properties": {"symbol": {"type": "string",
                                                 "description": "Short symbol, e.g. 'TCS'"}},
                       "required": ["symbol"]}}},
    {"type": "function", "function": {
        "name": "compare_stocks",
        "description": ("Side-by-side pulse comparison of 2-5 ingested stocks: close, day "
                        "change, vs benchmark, 52-week distance, PE, sentiment, rating. "
                        "Use for 'compare X and Y' or 'which of these is stronger'."),
        "parameters": {"type": "object",
                       "properties": {"symbols": {"type": "array",
                                                   "items": {"type": "string"},
                                                   "description": "2-5 short symbols"}},
                       "required": ["symbols"]}}},
    {"type": "function", "function": {
        "name": "market_overview",
        "description": ("Whole-market snapshot from the pulse table: top and bottom movers, "
                        "best and worst news sentiment, strongest vs-benchmark, sector "
                        "averages, latest headline, batch date. Use for 'how does the market "
                        "look today', 'which sector is strongest', 'best/worst stock today'."),
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "get_market_brief",
        "description": ("The pre-generated AI daily market brief (markdown) written from the "
                        "whole pulse table. Use for 'give me today's brief' or as an input "
                        "to a broader summary."),
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "get_live_news",
        "description": ("LIVE headlines fetched right now from Google News for one ingested "
                        "stock (or the whole market with no symbol). The freshest source for "
                        "'what is happening', buy/sell timing and explaining today's move - "
                        "prefer it over the ingested scored news, which is a daily batch."),
        "parameters": {"type": "object",
                       "properties": {"symbol": {"type": "string",
                                                  "description": "Short symbol, e.g. 'HDFC Bank'; omit for market-wide"},
                                      "days": {"type": "integer",
                                               "description": "Look-back window in days (1-14); default 4"}}}}},
    {"type": "function", "function": {
        "name": "get_technicals",
        "description": ("Deterministic trend indicators for one ingested stock, from its daily "
                        "candles: 50/200-DMA position, golden-cross state, RSI(14), volume vs its "
                        "20-day average (spike detection), 5-day momentum, 20-session low. Use for "
                        "'is X in an uptrend', 'is it overbought', 'unusual volume'."),
        "parameters": {"type": "object",
                       "properties": {"symbol": {"type": "string",
                                                 "description": "Short symbol, e.g. 'TCS'"}},
                       "required": ["symbol"]}}},
    {"type": "function", "function": {
        "name": "get_watchlist_screen",
        "description": ("The deterministic screen over all 17 stocks: market regime first, then a "
                        "verdict per stock (buy candidate / watch / avoid) with score, the reasons, "
                        "an exit level and a position-size cap. Weak companies (high debt, falling "
                        "profits, thin margins) are filtered out first. Use for 'is X a buy', "
                        "'screen the watchlist', 'what looks worth watching'. Explain the output; "
                        "never second-guess the rules or add price predictions."),
        "parameters": {"type": "object", "properties": {}}}},
]


def tool_label(name, args):
    """Short human-readable line for the UI while a tool runs."""
    if name == "list_stocks":
        return "Listing ingested stocks"
    if name == "get_stock_pulse":
        return f"Pulling pulse for {args.get('symbol', '?')}"
    if name == "get_price_history":
        return f"Pulling {args.get('days', 90)}-day history for {args.get('symbol', '?')}"
    if name == "get_news_sentiment":
        if args.get("symbol"):
            return f"Pulling news + sentiment for {args.get('symbol', '?')}"
        return "Pulling market-wide news sentiment"
    if name == "get_fundamentals":
        return f"Pulling fundamentals for {args.get('symbol', '?')}"
    if name == "compare_stocks":
        syms = args.get("symbols") or []
        return "Comparing " + (", ".join(syms) if syms else "stocks")
    if name == "market_overview":
        return "Scanning the whole market pulse"
    if name == "get_live_news":
        return f"Fetching live news for {args.get('symbol', 'the market')}"
    if name == "get_market_brief":
        return "Pulling today's AI market brief"
    if name == "get_technicals":
        return f"Computing technicals for {args.get('symbol', '?')}"
    if name == "get_watchlist_screen":
        return "Scoring the watchlist screen"
    return f"Running {name}"


MDIF_SYSTEM = """You are Stock AI Analysis, the research assistant embedded in the Stock Analysis tab.
Your answers come from two sources: the Stock analysis project's INGESTED dataset (17 NSE large-caps with daily
close/volume candles, scored news headlines, per-stock fundamentals and a daily market-pulse table - a DAILY
BATCH, latest ingested trade date in # DATA) and LIVE news headlines fetched on demand from Google News.

TOOLS (use them; do not rely on memory):
- list_stocks when unsure what is covered; resolve names to symbols with it.
- get_stock_pulse is the fastest one-call overview; prefer it over re-fetching everything.
- get_price_history for returns/trend questions ('how has X done this month').
- get_live_news BEFORE explaining any move or giving a view on a stock - live headlines are the freshest
  source; say which headline maps to what. Each live fetch takes 1-2s.
- get_news_sentiment for the INGESTED sentiment history (scored in [-1,1], daily batch - can be days old).
- get_fundamentals for valuation/quality questions (PE, margins, ROE, debt).
- compare_stocks for head-to-heads; market_overview for 'best/worst/strongest sector' questions.
- get_market_brief when the user asks for today's brief or a market summary.
- get_technicals for trend questions: 50/200-DMA position, RSI, volume spikes, golden-cross state.
- get_watchlist_screen for 'is X a buy', 'screen my watchlist', 'what should I watch' - deterministic
  verdicts (buy candidate / watch / avoid) with score, exit level and size cap; explain, don't
  second-guess the rules, and never add a price prediction on top.

HARD RULES:
- Ground EVERY number in tool results or # DATA. Never invent prices, dates or metrics.
- If a stock is not one of the 17, say so plainly and answer with the closest covered names.
- Currency is INR, exchange NSE. Attribute the batch date when citing prices.
- Structure replies with short **bold labels**, compact bullets or small tables; lead with the takeaway.
- End every reply with one short italic line: _Educational analysis of the ingested dataset and live news - not investment advice._

PERSONA: {persona}

# DATA
{context}"""


def build_mdif_messages(history, context_md, persona="Balanced coach", max_messages=10):
    """Assemble the message list: system prompt with DATA, then trimmed history."""
    system = MDIF_SYSTEM.replace("{persona}", persona).replace("{context}", context_md or "(none)")
    msgs = [{"role": "system", "content": system}]
    for m in (history or [])[-max_messages:]:
        if m.get("role") in ("user", "assistant") and m.get("content"):
            msgs.append({"role": m["role"], "content": m["content"]})
    return msgs


def run_mdif_agent(client, messages, executor, on_tool_start=None, on_tool_done=None,
                   max_tokens=1400):
    """Drive tool rounds against the MDIF warehouse until a final answer."""
    return run_agent(client, messages, executor, on_tool_start=on_tool_start,
                     on_tool_done=on_tool_done, max_tokens=max_tokens,
                     temperature=0.35, reasoning="low", tools=MDIF_TOOLS)
