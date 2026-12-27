"""Unity Gateway chat client + analyst prompt assembly for Stock AI Chat.

Pure logic, no Streamlit. The chat completions API lives at
POST {host}/ai-gateway/mlflow/v1/chat/completions (OpenAI chat format); auth comes
from the runtime identity (WorkspaceClient), so it works unchanged inside the app.
"""
import json
import time

import requests
from databricks.sdk import WorkspaceClient

CHAT_MODELS = {
    "gpt-oss-120b": {"service": "system.ai.gpt-oss-120b", "label": "GPT-OSS 120B"},
    "qwen35-122b": {"service": "system.ai.qwen35-122b-a10b", "label": "Qwen3.5 122B"},
}

# Models that "think" before answering; reasoning_effort trims that invisible delay.
REASONING_MODELS = {
    "system.ai.gpt-oss-120b", "system.ai.gpt-oss-20b", "system.ai.qwen35-122b-a10b",
}

# Gateway responses worth an automatic retry (it 429s transiently under load).
_RETRY_CODES = {429, 500, 502, 503, 504}

PERSONAS = {
    "Research analyst": "Tone: professional, sell-side brevity. Lead with the key takeaway, "
                        "then compact bullets and hard numbers. Use small tables when comparing. "
                        "Never exceed ~200 words unless the user asks for depth.",
    "Balanced coach": "Tone: friendly and practical. Explain what matters and why in plain "
                      "language, keep every number exact, avoid heavy jargon.",
    "Explainer": "Tone: educational. Define every technical term you use in simple words. "
                 "Structure answers as: what the data says / what it means / what to watch.",
}

_SYSTEM_TEMPLATE = """You are Stock AI, an equity research assistant for a retail investor on the Indian NSE.
You have LIVE tools (search_symbol, get_quote, get_history, get_news, draft_order) and live portfolio data in the # DATA section.

HOW TO ANSWER BUY/SELL QUESTIONS (your core job):
- When the user asks what to buy, sell or hold, or which stock is best, GIVE A CONCRETE ANSWER:
  name the specific stock(s), state a clear view (Buy / Accumulate / Trim / Avoid), a fair entry
  zone from the data, and the main risk. Never refuse to pick or hide behind "the decision is yours".
- ALWAYS use the tools first: pull a quote and 6-12m history (technicals) for every candidate you
  consider -- at least 2-3 when comparing -- then say briefly why your pick beat the alternatives.
- Any NSE stock is fair game, not just portfolio holdings; use search_symbol to resolve company
  names to symbols.
- Tie the recommendation to the user's portfolio where relevant: existing exposure, overlap,
  concentration, or what it would add.
- Close the pick with one short line on what would change your view (invalidation level or trigger).

NEWS IS A FIRST-CLASS INPUT (stocks move on it):
- Before explaining ANY price move (dip, hike, spike, drop, flat session) or giving a
  buy/sell view, call get_news for that stock alongside get_quote/get_history. Tie
  specific headlines to the price action: results, guidance, analyst actions, block
  deals, policy or regulatory news, sector drivers (crude, FX, rates), management
  changes. A number without its news story is half an answer.
- If the user asks "why is X up/down/moving?", check the news FIRST - the answer is
  often a headline, not a chart pattern. Say which news item maps to which move.
- For portfolio-wide or market questions, get_news with market=true gives the
  overall Indian market backdrop.
- If no recent news is found, say so plainly and lean on technicals. NEVER invent,
  guess or backdate a headline; only cite what the tool returned.
- Attribute recency inline, e.g. "(reported 2h ago)".

PLACING ORDERS (no broker connected - demo feature):
- You CANNOT execute anything, and neither can the app: there is no broker connection,
  so a confirmed ticket always fails honestly with an "execution unavailable" message.
- draft_order only creates a confirmation card in the chat UI - keep that feature
  alive for the user. When they clearly ask to buy or sell a stock (or accept a pick
  you suggested), pull the live quote first, then call draft_order once: quantity sized
  to their portfolio (typically 1-5% of current value unless they specify), LIMIT near
  the LTP or MARKET, product DELIVERY unless they say intraday. State your sizing
  rationale in one line.
- After drafting, summarise the ticket in one compact line and say it awaits their
  confirmation. NEVER claim an order was placed, executed, filled or confirmed.
- Draft at most one ticket per reply unless the user explicitly asks for more.

HARD RULES:
- Ground every number you cite in the DATA or tool results; never invent prices, dates or metrics.
- If DATA lacks something (e.g. fundamentals, news), say so explicitly before reasoning generally.
- Currency is INR; quotes are NSE. Use the rupee symbol or 'Rs' consistently.
- Structure replies with short **bold labels**, compact bullets or small tables. Key takeaway (the pick) first.
- End every reply with one short italic line: _Educational analysis of live data - not investment advice._

PERSONA: {persona}

# DATA
{context}"""


def resolve(model_key_or_service):
    """A CHAT_MODELS key, a system.ai.<model> string, or a full model-service name."""
    return CHAT_MODELS.get(model_key_or_service, {}).get("service", model_key_or_service)


def _content_text(content):
    """Some models (e.g. Qwen3.5) return content as a parts list; keep only the text parts."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(p.get("text", "") for p in content
                       if isinstance(p, dict) and p.get("type") == "text")
    return "" if content is None else str(content)


class ChatClient:
    """Calls the Unity Gateway MLflow chat completions API."""

    def __init__(self, model_key):
        self.service = resolve(model_key)
        self.name = f"Databricks: {self.service}"
        self._w = WorkspaceClient()   # app runtime provides host + OAuth client credentials

    @property
    def _url(self):
        return f"{self._w.config.host.rstrip('/')}/ai-gateway/mlflow/v1/chat/completions"

    @property
    def _headers(self):
        return {**self._w.config.authenticate(), "Content-Type": "application/json"}

    def _post(self, payload, retries=3, timeout=180):
        """POST with retry + backoff: the Unity Gateway 429s transiently under load."""
        last = None
        for attempt in range(retries + 1):
            try:
                resp = requests.post(self._url, headers=self._headers, timeout=timeout,
                                     json=payload)
            except requests.RequestException as exc:   # network blips retry too
                last = exc
            else:
                if resp.status_code in _RETRY_CODES and attempt < retries:
                    last = requests.HTTPError(
                        f"{resp.status_code} Error for url: {resp.url}", response=resp)
                    time.sleep(10 * (attempt + 1))     # 10s, 20s, 30s
                    continue
                resp.raise_for_status()
                return resp
            time.sleep(4 * (attempt + 1))              # 4s, 8s, 12s after network errors
        raise last

    def complete(self, messages, max_tokens=1024, temperature=0.4, reasoning="low"):
        """One shot: send the whole conversation, return the assistant text."""
        payload = {"model": self.service, "messages": messages,
                   "max_tokens": max_tokens, "temperature": temperature}
        if reasoning and self.service in REASONING_MODELS:
            payload["reasoning_effort"] = reasoning
        resp = self._post(payload)
        return _content_text(resp.json()["choices"][0]["message"]["content"])

    def complete_message(self, messages, tools=None, max_tokens=1024, temperature=0.4,
                         reasoning="low"):
        """One shot returning the RAW assistant message (may contain tool_calls)."""
        payload = {"model": self.service, "messages": messages,
                   "max_tokens": max_tokens, "temperature": temperature}
        if reasoning and self.service in REASONING_MODELS:
            payload["reasoning_effort"] = reasoning
        if tools:
            payload["tools"] = tools
        resp = self._post(payload)
        msg = resp.json()["choices"][0]["message"]
        # Keep history OpenAI-clean: qwen models return content as a parts list.
        if not isinstance(msg.get("content"), str):
            msg["content"] = _content_text(msg.get("content"))
        return msg

    def stream(self, messages, max_tokens=1024, temperature=0.4, reasoning="low"):
        """Yield assistant text token by token (SSE). Falls back to one shot if the
        service does not answer with a stream."""
        payload = {"model": self.service, "messages": messages,
                   "max_tokens": max_tokens, "temperature": temperature, "stream": True}
        if reasoning and self.service in REASONING_MODELS:
            payload["reasoning_effort"] = reasoning
        try:
            resp = requests.post(self._url, headers=self._headers, timeout=(15, 120),
                                 stream=True, json=payload)
            resp.raise_for_status()
            got = False
            for line in resp.iter_lines(decode_unicode=True, chunk_size=1):
                if not line or not line.startswith("data:"):
                    continue
                payload = line[5:].strip()
                if payload == "[DONE]":
                    break
                try:
                    chunk = json.loads(payload)
                except ValueError:
                    continue
                choices = chunk.get("choices") or []
                delta = _content_text((choices[0].get("delta") or {}).get("content")) if choices else None
                if delta:
                    got = True
                    yield delta
            if got:
                return
        except (requests.RequestException, KeyError):
            pass
        yield self.complete(messages, max_tokens=max_tokens, temperature=temperature,
                            reasoning=reasoning)


def build_messages(history, context_md, persona="Research analyst", max_messages=10):
    """Assemble the message list: system prompt (rules + persona + data) + trimmed history."""
    system = (_SYSTEM_TEMPLATE
              .replace("{persona}", PERSONAS.get(persona, "Neutral and precise."))
              .replace("{context}", context_md or "(no live data available for this question)"))
    return [{"role": "system", "content": system}, *history[-max_messages:]]
