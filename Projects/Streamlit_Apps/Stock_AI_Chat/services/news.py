"""Recent stock & market news for Stock AI Chat.

Source: Google News RSS (no API key, no quota). Every function returns [] / "" on ANY
failure - news is enrichment on top of the price data, so it must never break a page
or an answer. Tracker-page noise ("XYZ Share Price" listings, quote pages, price-
today tickers) is filtered out so only actual headlines reach the agent.
"""
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import requests

RSS_URL = "https://news.google.com/rss/search"
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}
TIMEOUT = 8

# '(NSEI:TCS)' style ticker footers from stock quote pages
_TICKER_PARENS = re.compile(r"\((?:NSEI?|BSE):[A-Z0-9._&-]+\)$")


def _ago(when):
    """'2h ago' / '3d ago' style age for an aware datetime."""
    try:
        mins = int((datetime.now(timezone.utc) - when).total_seconds() / 60)
    except Exception:  # noqa: BLE001
        return ""
    if mins < 1:
        return "just now"
    if mins < 60:
        return f"{mins}m ago"
    if mins < 24 * 60:
        return f"{mins // 60}h ago"
    return f"{mins // (24 * 60)}d ago"


def _split_publisher(title):
    """Google News titles end with ' - Publisher'; peel it off."""
    if " - " in title:
        text, pub = title.rsplit(" - ", 1)
        if 2 <= len(pub) <= 40 and "\n" not in pub:
            return text.strip(), pub.strip()
    return title.strip(), ""


def _search(query, limit=8):
    """RSS search -> [{title, publisher, link, published, ago}]; [] on any failure."""
    try:
        r = requests.get(RSS_URL, params={"q": query, "hl": "en-IN", "gl": "IN", "ceid": "IN:en"},
                         headers=HEADERS, timeout=TIMEOUT)
        r.raise_for_status()
        root = ET.fromstring(r.content)
        out = []
        for item in root.iter("item"):
            title = (item.findtext("title") or "").strip()
            if not title:
                continue
            text, pub = _split_publisher(title)
            low = text.lower()
            if (low.endswith("share price") or "stock price, news" in low
                    or "quote & history" in low or low.endswith("share price target")
                    or "share price, stock price" in low or "stock price today" in low
                    or low.endswith("stock analysis") or low.endswith("- live quote")
                    or _TICKER_PARENS.search(text)):
                continue                      # tracker/quote pages, not news
            try:
                when = parsedate_to_datetime((item.findtext("pubDate") or "").strip())
            except Exception:  # noqa: BLE001
                when = None
            out.append({"title": text, "publisher": pub,
                        "link": (item.findtext("link") or "").strip(),
                        "published": when.isoformat() if when else "",
                        "ago": _ago(when) if when else ""})
            if len(out) >= limit:
                break
        return out
    except Exception:  # noqa: BLE001 - news must never raise
        return []


def news_for(symbol, name=None, days=4, limit=6):
    """Recent headlines about one NSE stock (falls back to [] silently)."""
    sym = str(symbol or "").strip()
    if not sym:
        return []
    label = f'"{name}"' if name else sym
    return _search(f"{label} {sym} stock NSE when:{days}d", limit)


def market_news(days=2, limit=6):
    """Recent Indian market headlines (Nifty/Sensex/macro drivers)."""
    return _search(f"Indian stock market Nifty Sensex when:{days}d", limit)


def digest(symbol, name=None, limit=4, days=4):
    """Compact '### Recent news' block for the agent's context; '' when none."""
    items = news_for(symbol, name=name, days=days, limit=limit)
    if not items:
        return ""
    lines = [f"### Recent news on {symbol} (last {days} days)"]
    for it in items:
        when = f" ({it['ago']})" if it["ago"] else ""
        lines.append(f"- {it['title']}{when}")
    return "\n".join(lines)
