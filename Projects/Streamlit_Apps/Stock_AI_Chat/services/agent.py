"""Tool-calling agent loop for Stock AI Chat.

Bridges the Unity Gateway chat models (native OpenAI-style function calling, verified
on gpt-oss-120b and qwen35-122b-a10b) to the Yahoo Finance market-data helpers
(services/yahoo.py). Pure logic only: market data is reached through an injected
executor callable, and UI feedback goes through on_tool_start / on_tool_done callbacks.
"""
import json
import re

MAX_TOOL_ROUNDS = 6

TOOLS = [
    {"type": "function", "function": {
        "name": "search_symbol",
        "description": ("Find NSE trading symbols matching a company name or ticker. "
                        "Works for ANY stock listed on NSE, not just portfolio holdings. "
                        "Call this first when you need the exact symbol of a company."),
        "parameters": {"type": "object",
                       "properties": {"query": {"type": "string",
                                                "description": "Company name or ticker, e.g. 'Tata Consultancy' or 'TCS'"}},
                       "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "get_quote",
        "description": ("Live NSE quote for any stock: last traded price, open, high, low, "
                        "previous close, plus your holding position in it if any."),
        "parameters": {"type": "object",
                       "properties": {"symbol": {"type": "string",
                                                 "description": "Trading symbol such as 'TCS', 'ONGC' or 'RELIANCE'"}},
                       "required": ["symbol"]}}},
    {"type": "function", "function": {
        "name": "get_history",
        "description": ("Daily price history and technicals for any NSE stock: 52-week range, "
                        "1m/3m/6m returns, SMAs 20/50/200, RSI-14, annualised volatility."),
        "parameters": {"type": "object",
                       "properties": {"symbol": {"type": "string", "description": "Trading symbol, e.g. 'INFY'"},
                                      "months": {"type": "integer",
                                                 "description": "Look-back window in months (3-12); default 6"}},
                       "required": ["symbol"]}}},
    {"type": "function", "function": {
        "name": "get_news",
        "description": ("Recent news headlines for any NSE stock, or for the overall Indian "
                        "market (market=true). ALWAYS call this before explaining a price "
                        "move (dip, hike, spike, drop) or giving a buy/sell view - news like "
                        "results, analyst actions, policy changes, block deals or crude/FX "
                        "moves often explains what the price data shows. Call it with the "
                        "same symbol you quoted."),
        "parameters": {"type": "object",
                       "properties": {"symbol": {"type": "string",
                                                 "description": "Trading symbol, e.g. 'ONGC' (omit when market=true)"},
                                      "market": {"type": "boolean",
                                                 "description": "True for overall Indian market news instead of one stock"},
                                      "days": {"type": "integer",
                                               "description": "How far back to look (1-7 days); default 4"}}}}},
    {"type": "function", "function": {
        "name": "draft_order",
        "description": ("Draft a BUY/SELL order ticket for the user to review. This NEVER places "
                        "the order itself - it shows a confirmation card, and only the user's "
                        "Confirm click sends a REAL order to their connected Angel One account "
                        "(it can fill for real money, so draft carefully). Use it whenever the "
                        "user asks you to buy or sell a stock, or accepts a pick you suggested: "
                        "pull the live quote first, then draft with a sensible quantity "
                        "(typically 1-5% of portfolio value unless the user specifies) and price "
                        "(LIMIT near the LTP, or MARKET)."),
        "parameters": {"type": "object",
                       "properties": {
                           "side": {"type": "string", "enum": ["BUY", "SELL"]},
                           "symbol": {"type": "string",
                                      "description": "Trading symbol, e.g. 'ONGC'"},
                           "quantity": {"type": "integer",
                                        "description": "Number of shares to trade"},
                           "order_type": {"type": "string", "enum": ["MARKET", "LIMIT"],
                                          "description": "Default MARKET"},
                           "price": {"type": "number",
                                     "description": "Limit price in INR (0 for MARKET orders)"},
                           "product": {"type": "string", "enum": ["DELIVERY", "INTRADAY"],
                                       "description": "Default DELIVERY"}},
                       "required": ["side", "symbol", "quantity"]}}},
]


def tool_label(name, args):
    """Short human-readable line for the UI while a tool runs."""
    if name == "search_symbol":
        return f"Searching NSE for '{args.get('query', '?')}'"
    if name == "get_quote":
        return f"Fetching live quote for {args.get('symbol', '?')}"
    if name == "get_news":
        if args.get("market"):
            return "Pulling Indian market news"
        return f"Pulling recent news for {args.get('symbol', '?')}"
    if name == "get_history":
        return f"Pulling {args.get('months', 6)}-month history for {args.get('symbol', '?')}"
    if name == "draft_order":
        return f"Drafting {args.get('side', '?')} ticket for {args.get('symbol', '?')}"
    return f"Running {name}"


_NO_TOOLS_NOTE = (
    "TOOL BUDGET EXHAUSTED: you can no longer call tools. Do NOT write any tool-call syntax "
    "(no <tool_call, <function=, <parameter= tags). Using ONLY the data already gathered above, "
    "write the final answer NOW in plain markdown. If data for some candidate is missing, say so "
    "in one line and answer with what you have."
)

# A model that ran out of tool rounds sometimes writes tool calls as plain text; strip it.
_TOOL_BLOCK_RE = re.compile(r"<tool_call.*?(?:</tool_call\s*>?|$)", re.S)
_TOOL_TAG_RE = re.compile(r"</?(?:tool_call|function|parameter)\b[^>]*>?")


def clean_text(text):
    """Tool-call syntax out of a final answer; '' when nothing survives."""
    if not text:
        return ""
    cleaned = _TOOL_TAG_RE.sub("", _TOOL_BLOCK_RE.sub("", text))
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def run_agent(client, messages, executor, on_tool_start=None, on_tool_done=None,
              max_tokens=1500, temperature=0.35, reasoning="low", max_rounds=MAX_TOOL_ROUNDS,
              tools=None):
    """Drive tool-calling rounds until the model produces a final answer.

    Returns (text, messages). `text` is the assistant's final answer, or None when the
    round cap was reached -- the caller should then force one final streamed answer
    from the returned messages WITHOUT tools.
    """
    msgs = list(messages)
    toolset = TOOLS if tools is None else tools
    for _ in range(max_rounds):
        msg = client.complete_message(msgs, tools=toolset, max_tokens=max_tokens,
                                      temperature=temperature, reasoning=reasoning)
        msgs.append(msg)
        calls = msg.get("tool_calls") or []
        if not calls:
            return (clean_text(_text_of(msg))
                    or "(I used up my live-data budget before finishing the answer — "
                       "please ask again, or narrow the question.)"), msgs
        for call in calls:
            fn = call.get("function") or {}
            name = fn.get("name", "")
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except ValueError:
                args = {}
            if on_tool_start:
                on_tool_start(name, args)
            try:
                result = executor(name, args)
            except Exception as exc:  # noqa: BLE001 - surface tool errors to the model
                result = f"ERROR: {exc}"
            if on_tool_done:
                on_tool_done(name, args, result)
            msgs.append({"role": "tool", "tool_call_id": call.get("id", ""),
                         "content": str(result)[:4000]})
    # Round cap hit: tell the next (forced, tool-less) call to answer in plain text.
    msgs.append({"role": "system", "content": _NO_TOOLS_NOTE})
    return None, msgs


def _text_of(msg):
    """Plain text out of an assistant message (content may be a parts list)."""
    content = msg.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(p.get("text", "") for p in content
                       if isinstance(p, dict) and p.get("type") == "text")
    return ""