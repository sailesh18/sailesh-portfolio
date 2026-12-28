"""Stocks tab - Portfolio / Wishlist toggle, animated price chart, plain verdicts.

Everything is LIVE: portfolio from the Angel One session, wishlist stocks priced on
Yahoo, regime from NIFTY candles, news from Google News. No ingested dataset.
Wishlist entries are stored by the app's own service principal in
/Volumes/workspace/stock_ai_chat/data/portfolio.json (a tiny JSON list).
The chart is a custom SVG line (animated draw-in, hover tooltip, range buttons) -
no candles, no jargon.
"""
import datetime as _dt
import html as _html
import json
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from services import broker as broker_svc
from services import feed, flows, news
from ui.theme import render as _render_html
from services.yahoo import _files_api
from services.yahoo import candles as yahoo_candles
from services.yahoo import (display_symbol, norm_symbol, quote as yahoo_quote,
                            search as yahoo_search, technicals as yahoo_technicals)

_RS = "\u20b9"   # rupee sign hoisted out of f-strings (py3.11 forbids backslashes there)

_REGIME_STYLE = {
    "positive": ("#ecfdf3", "#067a53", "Market backdrop: supportive"),
    "mixed": ("#fff7e6", "#b45309", "Market backdrop: mixed"),
    "negative": ("#fdecec", "#c03540", "Market backdrop: hostile"),
}
_EMOJI = {"buy now": "\U0001F7E2", "wait": "\U0001F7E0", "avoid": "\U0001F534"}
_WORDS = {"buy now": "Buy now", "wait": "Wait - not yet", "avoid": "Avoid for now"}
_COLOR = {"buy now": "#067a53", "wait": "#b45309", "avoid": "#c03540"}


def _esc(v) -> str:
    return _html.escape(str(v), quote=True)


# ------------------------------------------------------------------ live inputs
@st.cache_data(ttl=900, show_spinner=False)
def _regime() -> dict:
    try:
        return flows.nifty_regime(yahoo_candles)
    except Exception:  # noqa: BLE001 - regime is context, never fatal
        return {"regime": "mixed", "regime_why": ["market regime unavailable"]}


@st.cache_data(ttl=300, show_spinner=False)
def _candles(sym, asym, token, days=210):
    """Daily prices for one stock: Angel One first, Yahoo fallback."""
    if asym and token:
        try:
            df = broker_svc.get_broker().candles(asym, token, days=days)
            if df is not None and not df.empty:
                return df
        except Exception:  # noqa: BLE001
            pass
    return yahoo_candles(norm_symbol(sym), days=days)


def _metrics(df) -> dict:
    """Simple trend numbers from the daily prices."""
    t = dict(yahoo_technicals(df, 9))
    c = df["close"].dropna()
    if len(c) > 5:
        t["close"] = round(float(c.iloc[-1]), 2)
        t["low20"] = round(float(df["low"].tail(20).min()), 2)
        t["ret_1w"] = round((float(c.iloc[-1]) / float(c.iloc[-6]) - 1) * 100, 1)
    return t


@st.cache_data(ttl=300, show_spinner=False)
def _row(sym, asym, token) -> dict:
    try:
        return _metrics(_candles(sym, asym, token))
    except Exception:  # noqa: BLE001 - one dead scrip must not kill the tab
        return {}


def _rows_parallel(records) -> list:
    def one(r):
        try:
            return _row(str(r.get("tradingsymbol") or ""), str(r.get("asym") or ""),
                        str(r.get("symboltoken") or ""))
        except Exception:  # noqa: BLE001
            return {}
    with ThreadPoolExecutor(max_workers=3) as ex:
        return list(ex.map(one, records))


def verdict(t: dict, regime: dict):
    """(direction, action, factors, exit_level, size_pct) from live prices.

    Plain-language factors: trend vs its average, 3-month rise, overheating,
    distance from the 1-year high. Exit = max(20-day low x 0.99, close x 0.88),
    size cap 8/5/3% of portfolio in a supportive/mixed/hostile market.
    """
    close, sma50, sma200 = t.get("close"), t.get("sma50"), t.get("sma200")
    rsi, ret3, off_hi = t.get("rsi14"), t.get("ret_3m"), t.get("pct_off_high")
    if not close or not sma50:
        return "n/a", "wait", [], None, 0
    ret1 = t.get("ret_1m")
    factors = [("Trading above its average price", close > sma50)]
    if sma200:
        factors.append(("Long-term trend still rising", sma50 > sma200))
    if ret3 is not None:
        factors.append(("Went up over the last 3 months", ret3 > 0))
    if ret1 is not None:
        factors.append(("Went up over the last month too", ret1 > 0))
    if rsi is not None:
        # two-sided: overheated (>=70) AND weak (<40) both count against a buy
        factors.append(("Momentum is healthy (not too hot, not too cold)", 40 <= rsi <= 70))
    if off_hi is not None:
        factors.append(("Still near its 1-year high", off_hi > -15))
    score = sum(1 for _, ok in factors if ok)
    n = len(factors)
    if close < sma50 and (not sma200 or sma50 < sma200) and score <= n - 2:
        direction = "likely down"
    elif score >= n - 1:
        direction = "likely up"
    else:
        direction = "mixed"
    lbl = (regime or {}).get("regime", "mixed")
    overext = (rsi is not None and rsi >= 70) or (t.get("sma20") and close > t["sma20"] * 1.06)
    short_ok = ret1 is None or ret1 > 0
    if direction == "likely down":
        action = "avoid"
    elif direction == "likely up" and not overext and short_ok and lbl != "negative":
        action = "buy now"
    else:
        action = "wait"
    low20 = t.get("low20") or close
    exit_level = round(round(max(low20 * 0.99, close * 0.88) / 0.05) * 0.05, 2)
    size_pct = {"positive": 8, "mixed": 5, "negative": 3}.get(lbl, 5)
    return direction, action, factors, exit_level, size_pct


# ------------------------------------------------------------------ watchlist
def _watchlist() -> list:
    """The user's wishlist entries (any NSE stock), stored in the app's UC volume."""
    try:
        resp = _files_api("GET")
        rows = json.loads(resp.content) if resp is not None else []
    except Exception:  # noqa: BLE001 - a broken store must not kill the tab
        return []
    return rows if isinstance(rows, list) else []


def _watchlist_save(rows) -> None:
    _files_api("PUT", data=json.dumps(rows, indent=2).encode("utf-8"))


@st.cache_data(ttl=120, show_spinner=False)
def _watch_quote(sym) -> dict:
    try:
        return yahoo_quote(norm_symbol(sym))
    except Exception:  # noqa: BLE001
        return {}


def _watch_record(row) -> dict:
    """Shape a wishlist entry like a portfolio row (live Yahoo prices)."""
    q = _watch_quote(str(row.get("symbol") or ""))
    disp = display_symbol(str(row.get("symbol") or ""))
    ltp = float(q.get("ltp") or 0.0)
    prev = float(q.get("prev_close") or ltp)
    qty = float(row.get("qty") or 0.0)
    cost = float(row.get("cost") or 0.0)
    pnl = (ltp - cost) * qty if cost and ltp else 0.0
    return {"tradingsymbol": disp, "asym": "", "symboltoken": "",
            "quantity": qty, "averageprice": cost, "ltp": ltp, "close": prev,
            "current": qty * ltp, "invested": qty * cost, "pnl": pnl,
            "pnl_pct": (pnl / (cost * qty) * 100) if cost and qty and ltp else 0.0,
            "day_pct": ((ltp / prev) - 1) * 100 if prev else 0.0,
            "name": row.get("name") or disp}


@st.dialog("Add a stock to your wishlist", width="small")
def _add_dialog(existing) -> None:
    query = st.text_input("Search any NSE stock by name or ticker",
                          placeholder="e.g. Tata Consultancy or TCS")
    if not query:
        st.caption("Type a few letters and pick from the live NSE matches.")
        return
    with st.spinner("Searching NSE (live)..."):
        hits = yahoo_search(query, limit=8)
    if not hits:
        st.caption("No NSE matches found - try the ticker or a shorter name.")
        return
    held = {str(r.get("tradingsymbol") or "").upper() for r in existing}
    options = [f"{h['symbol']} - {h['name']}" for h in hits]
    choice = st.selectbox("Matches", options)
    sel = hits[options.index(choice)]
    already = sel["symbol"].upper() in held
    if st.button("Add to wishlist", type="primary", disabled=already, use_container_width=True):
        rows = _watchlist()
        rows.append({"symbol": norm_symbol(sel["symbol"]), "name": sel["name"],
                     "qty": 0, "cost": 0.0,
                     "added_ts": _dt.datetime.now(_dt.timezone.utc).isoformat()})
        _watchlist_save(rows)
        st.toast(f"{sel['symbol']} added to your wishlist.")
        st.rerun()
    if already:
        st.caption("That one is already in your portfolio.")


def _view_toggle() -> str:
    try:
        return st.segmented_control("View", ("Portfolio", "Wishlist"),
                                    default="Portfolio", key="wl_view_sel") or "Portfolio"
    except AttributeError:  # older Streamlit without segmented_control
        return st.radio("View", ("Portfolio", "Wishlist"), horizontal=True, key="wl_view_rad")


# ------------------------------------------------------------------ pieces


_CHART_TPL = """<!doctype html><html><head><meta charset="utf-8"><style>
 *{box-sizing:border-box;margin:0}
 body{font-family:ui-sans-serif,system-ui,'Segoe UI',Roboto,sans-serif;background:transparent}
 .top{display:flex;justify-content:space-between;align-items:center;margin:2px 2px 8px;gap:8px;flex-wrap:wrap}
 .px{font-size:19px;font-weight:800;color:#22314f}
 .px small{font-size:12px;font-weight:600;margin-left:8px}
 .up{color:#0c9d6e}.dn{color:#c03540}
 .btns button{border:1px solid #dfe7f2;background:#f4f7fc;color:#4a5872;font-size:11px;font-weight:700;
   padding:4px 12px;border-radius:999px;cursor:pointer;margin-left:6px;transition:all .15s}
 .btns button:hover{background:#e8eff9}
 .btns button.on{background:#dbe7fb;border-color:#b9cff5;color:#1d4ed8}
 .rel{position:relative}
 svg{display:block;width:100%;height:300px;cursor:crosshair}
 #tip{position:absolute;pointer-events:none;display:none;background:#22314f;color:#fff;font-size:11px;
   font-weight:600;padding:5px 9px;border-radius:8px;white-space:nowrap;transform:translate(-50%,-130%);z-index:2}
 .path{fill:none;stroke-width:2.6;stroke-linejoin:round;stroke-linecap:round}
 .area{transition:opacity .9s ease}
</style></head><body>
<div class="top"><div class="px" id="px"></div><div class="btns" id="btns"></div></div>
<div class="rel"><svg id="ch"></svg><div id="tip"></div></div>
<script>
const D = __DATA__;
const SVG = document.getElementById('ch'), TIP = document.getElementById('tip'),
      PX = document.getElementById('px'), BTN = document.getElementById('btns');
const RS = '\u20b9';
const RANGES = [["1M",30],["3M",90],["6M",180],["1Y",365],["All",99999]];
let cur = 90;
function fmt(n){return RS + n.toLocaleString('en-IN',{minimumFractionDigits:2,maximumFractionDigits:2});}
function draw(days, animate){
  cur = days;
  const pts = D.pts.filter(function(p){
    if(days >= 99999) return true;
    return (Date.now() - new Date(p[0]).getTime())/86400000 <= days;
  });
  if(pts.length < 2) return;
  const W = SVG.clientWidth || 900, H = 300, P = 10;
  SVG.setAttribute('viewBox','0 0 '+W+' '+H);
  SVG.innerHTML = '';
  const ys = pts.map(function(p){return p[1];});
  let lo = Math.min.apply(null, ys), hi = Math.max.apply(null, ys);
  if(D.exit){ lo = Math.min(lo, D.exit); hi = Math.max(hi, D.exit); }
  const pad = (hi - lo) * 0.09 || 1; lo -= pad; hi += pad;
  const X = function(i){ return P + i*(W-2*P)/(pts.length-1); };
  const Y = function(v){ return H-P - (v-lo)*(H-2*P)/(hi-lo); };
  const up = ys[ys.length-1] >= ys[0];
  const col = up ? '#0c9d6e' : '#c03540';
  const ns = 'http://www.w3.org/2000/svg';
  [0.25,0.5,0.75].forEach(function(f){
    const g = document.createElementNS(ns,'line');
    g.setAttribute('x1',0); g.setAttribute('x2',W);
    g.setAttribute('y1',P+(H-2*P)*f); g.setAttribute('y2',P+(H-2*P)*f);
    g.setAttribute('stroke','#eef2f8'); SVG.appendChild(g);
  });
  let d = '';
  pts.forEach(function(p,i){ d += (i?'L':'M') + X(i).toFixed(1) + ' ' + Y(p[1]).toFixed(1) + ' '; });
  const a = document.createElementNS(ns,'path');
  a.setAttribute('d', d + 'L' + X(pts.length-1).toFixed(1) + ' ' + (H-P) + 'L' + X(0).toFixed(1) + ' ' + (H-P) + 'Z');
  a.setAttribute('fill', col); a.setAttribute('class','area'); a.setAttribute('opacity','0.10');
  SVG.appendChild(a);
  const line = document.createElementNS(ns,'path');
  line.setAttribute('d', d); line.setAttribute('class','path'); line.setAttribute('stroke', col);
  SVG.appendChild(line);
  if(animate){
    const len = line.getTotalLength();
    line.style.strokeDasharray = len; line.style.strokeDashoffset = len;
    line.getBoundingClientRect();
    line.style.transition = 'stroke-dashoffset 1.1s ease';
    line.style.strokeDashoffset = '0';
    setTimeout(function(){ a.style.opacity = '1'; }, 400);
  }
  if(D.exit){
    const e = document.createElementNS(ns,'line');
    e.setAttribute('x1',0); e.setAttribute('x2',W);
    e.setAttribute('y1',Y(D.exit)); e.setAttribute('y2',Y(D.exit));
    e.setAttribute('stroke','#c03540'); e.setAttribute('stroke-dasharray','7 6');
    e.setAttribute('stroke-width',1.4); SVG.appendChild(e);
    const t = document.createElementNS(ns,'text');
    t.setAttribute('x',6); t.setAttribute('y',Y(D.exit)-6);
    t.setAttribute('fill','#c03540'); t.setAttribute('font-size','10'); t.setAttribute('font-weight','700');
    t.textContent = 'sell alert ' + fmt(D.exit); SVG.appendChild(t);
  }
  const dot = document.createElementNS(ns,'circle');
  dot.setAttribute('cx', X(pts.length-1)); dot.setAttribute('cy', Y(ys[ys.length-1]));
  dot.setAttribute('r', 4); dot.setAttribute('fill', col); SVG.appendChild(dot);
  SVG.onmousemove = function(ev){
    const r = SVG.getBoundingClientRect(), x = ev.clientX - r.left;
    let best = 0, bd = 1e9;
    for(let i=0;i<pts.length;i++){ const dx = Math.abs(X(i)-x); if(dx < bd){ bd = dx; best = i; } }
    const p = pts[best];
    TIP.style.display = 'block';
    TIP.style.left = X(best) + 'px'; TIP.style.top = Y(p[1]) + 'px';
    TIP.textContent = p[0].slice(0,10) + ' - ' + fmt(p[1]);
    const old = document.getElementById('hov'); if(old) old.remove();
    const h = document.createElementNS(ns,'circle');
    h.setAttribute('cx', X(best)); h.setAttribute('cy', Y(p[1])); h.setAttribute('r', 4.5);
    h.setAttribute('fill','#fff'); h.setAttribute('stroke', col);
    h.setAttribute('stroke-width', 2.5); h.id = 'hov'; SVG.appendChild(h);
  };
  SVG.onmouseleave = function(){
    TIP.style.display = 'none';
    const old = document.getElementById('hov'); if(old) old.remove();
  };
  const chg = (ys[ys.length-1]/ys[0]-1)*100, sign = chg >= 0 ? '+' : '';
  const span = cur >= 99999 ? 'the whole period' : 'the last ' + cur + ' days';
  PX.innerHTML = fmt(ys[ys.length-1]) +
    ' <small class="' + (up ? 'up' : 'dn') + '">' + sign + chg.toFixed(1) + '% over ' + span + '</small>';
}
RANGES.forEach(function(rr){
  const b = document.createElement('button');
  b.textContent = rr[0]; if(rr[1] === cur) b.className = 'on';
  b.onclick = function(){
    document.querySelectorAll('.btns button').forEach(function(x){ x.className = ''; });
    b.className = 'on'; draw(rr[1], true);
  };
  BTN.appendChild(b);
});
draw(cur, true);
</script></body></html>"""


def _chart(sym, asym, token, exit_level) -> None:
    """The simple animated price line (custom HTML/CSS/JS, zoomable via buttons)."""
    try:
        df = _candles(sym, asym, token, days=210)
    except Exception:  # noqa: BLE001 - chart is best-effort, verdict still shows
        return
    if df is None or df.empty:
        return
    pts = [[ts.strftime("%Y-%m-%d"), round(float(c), 2)]
           for ts, c in zip(df["ts"], df["close"]) if pd.notna(c)]
    if len(pts) < 2:
        return
    payload = json.dumps({"pts": pts, "exit": float(exit_level) if exit_level else None})
    components.html(_CHART_TPL.replace("__DATA__", payload), height=352)


def _head(sym, day, direction, action) -> None:
    emo = _EMOJI.get(action, "\u26aa")
    colour = _COLOR.get(action, "#4a5872")
    st.markdown(
        '<div style="display:flex;align-items:baseline;gap:14px;flex-wrap:wrap;'
        'background:var(--surface);border:1px solid var(--line);border-radius:14px;'
        'padding:14px 18px;margin:10px 0 8px">'
        f'<span style="font-size:1.22rem;font-weight:800;letter-spacing:-.01em;color:{colour}">'
        f'{emo} {_esc(sym)} - {_esc(_WORDS.get(action, action))}</span>'
        f'<span style="font:650 12.5px var(--ui);color:var(--muted)">{_esc(direction)}'
        f' &middot; {day:+.2f}% today</span></div>',
        unsafe_allow_html=True)


def _factors(factors) -> None:
    chips = "".join(
        f'<span style="font:650 12px var(--ui);padding:5px 11px;border-radius:999px;'
        f'background:{"#ecfdf3" if ok else "#fdecec"};color:{"#067a53" if ok else "#c03540"}">'
        f'{"&#10003;" if ok else "&#10007;"} {_esc(txt)}</span>'
        for txt, ok in factors)
    st.markdown('<div style="display:flex;gap:8px;flex-wrap:wrap;margin:2px 0 10px">' + chips + "</div>",
                unsafe_allow_html=True)


def _stats(pick, t, exit_level, size_pct, regime_lbl) -> None:
    qty = float(pick.get("quantity") or 0.0)
    avg = float(pick.get("averageprice") or 0.0)
    pnl = float(pick.get("pnl") or 0.0)
    pnl_pct = float(pick.get("pnl_pct") or 0.0)
    cur = float(pick.get("current") or 0.0)
    sign = "+" if pnl >= 0 else ""
    pos = (f"{int(qty)} sh @ {_RS}{avg:,.2f} - value {_RS}{cur:,.0f} - P&L "
           f"{sign}{_RS}{pnl:,.0f} ({pnl_pct:+.1f}%)") if qty else "Watching - no shares owned"
    rsi = t.get("rsi14")
    mood = ("Overheated" if rsi is not None and rsi >= 70
            else "Calm" if rsi is not None and rsi < 45 else "Healthy")
    rsi_s = f"{mood} (score {rsi:.0f})" if rsi is not None else "n/a"
    hi, lo = t.get("hi_52w"), t.get("lo_52w")
    cols = st.columns(4)
    cards = (
        ("Your position", pos, None),
        ("Momentum", rsi_s, None),
        ("1-year range", (f"{_RS}{lo:,.0f} - {_RS}{hi:,.0f}" if hi and lo else "n/a"), None),
        ("Sell alert below", (f"{_RS}{exit_level:,.2f}" if exit_level else "n/a"),
         f"keep it under {size_pct}% of portfolio - market is {regime_lbl}"),
    )
    for col, (lbl, val, sub) in zip(cols, cards):
        sub_html = (f'<div style="font:600 11px var(--ui);color:var(--muted)">{_esc(sub)}</div>'
                    if sub else "")
        col.markdown(
            '<div style="background:var(--surface2);border:1px solid var(--line);'
            'border-radius:12px;padding:10px 14px">'
            '<div style="font:700 10px var(--ui);letter-spacing:.06em;text-transform:uppercase;'
            'color:var(--muted)">' + _esc(lbl) + '</div>'
            '<div style="font:800 14.5px var(--ui);margin-top:2px">' + _esc(val) + '</div>'
            + sub_html + "</div>", unsafe_allow_html=True)


@st.cache_data(ttl=120, show_spinner=False)
def _news_rows(sym, name) -> list:
    try:
        return news.news_for(sym, name=name, days=4, limit=5) or []
    except Exception:  # noqa: BLE001 - news is context, never fatal
        return []


def _news(sym, pick) -> None:
    items = _news_rows(sym, pick.get("name"))
    st.markdown("**Fresh headlines** (last few days)")
    if items:
        for it in items:
            when = f" ({it['ago']})" if it.get("ago") else ""
            st.markdown(f"- {it['title']}{when}")
    else:
        st.caption("No recent headlines found - the verdict above is from live prices alone.")


# ------------------------------------------------------------------ tab
def _pick_rows(records, view):
    """The rows behind the active toggle: portfolio holdings or wishlist stocks."""
    if view == "Wishlist":
        with st.spinner("Fetching live prices for your wishlist..."):
            rows = [_watch_record(w) for w in _watchlist()]
        if not rows:
            st.info("Your wishlist is empty - search and add a stock above.")
            return None
        return rows
    if not records:
        st.info("No shares in your Angel One portfolio right now - switch to Wishlist.")
        return None
    return records


_TBL_CSS = """
.mktb{background:var(--surface);border:1px solid var(--line);border-radius:16px;box-shadow:var(--sh);overflow:hidden}
.mktb-top{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:13px 18px;
  border-bottom:1px solid var(--line);background:linear-gradient(180deg,#fbfdff,#f6f9fd)}
.mktb-title{font:800 14.5px var(--ui);color:var(--text);letter-spacing:-.01em}
.mktb-n{font:700 11px var(--ui);color:var(--muted);background:var(--surface2);border:1px solid var(--line);
  padding:3px 9px;border-radius:999px;margin-left:8px;vertical-align:1px}
.mktb-reg{font:700 11px var(--ui);padding:4px 11px;border-radius:999px;white-space:nowrap}
.mhead,.mrow{display:grid;grid-template-columns:minmax(150px,1.5fr) 96px 84px 72px 72px 72px minmax(130px,1fr);
  gap:8px;align-items:center;padding:9px 18px}
.mhead{padding:8px 18px;font:700 10px var(--ui);color:var(--muted);text-transform:uppercase;
  letter-spacing:.08em;border-bottom:1px solid var(--line);background:#fbfcfe}
.mhead .r{text-align:right}
.mrow .r{text-align:right}
.mrow{border-bottom:1px solid #eef2f8;cursor:pointer;transition:background .2s,transform .22s var(--spring);
  animation:rowIn .42s var(--ease) both}
.mrow:last-child{border-bottom:0}
@keyframes rowIn{from{opacity:0;transform:translateX(-16px)}to{opacity:1;transform:none}}
.mrow:hover{background:#f2f7fe;transform:translateX(4px)}
.mrow:hover .spark polyline{stroke-width:2.6}
.mrow:active{transform:translateX(4px) scale(.995)}
.mrow.sel{background:linear-gradient(90deg,#eaf2fe,#f5f9ff);box-shadow:inset 3px 0 0 var(--ink)}
.mrow.sel:hover{background:#e4eefc}
.s-name{font:750 13.5px var(--ui);color:var(--text);line-height:1.25;display:flex;align-items:center;gap:10px}
.s-sub{display:block;font:600 10.5px var(--ui);color:var(--muted)}
.spark{width:74px;height:24px;flex:none}
.spark polyline{transition:stroke-width .2s}
.c-price{font:750 13.5px var(--ui);color:var(--text);text-align:right;font-variant-numeric:tabular-nums}
.c-price.fch{animation:cellPulse .9s ease;border-radius:8px}
.chip{display:inline-block;font:700 11.5px var(--ui);padding:3px 8px;border-radius:8px;text-align:right;
  font-variant-numeric:tabular-nums;min-width:56px}
.chip.pos{color:#0a7d57;background:rgba(12,157,110,.10)}
.chip.neg{color:#c03540;background:rgba(232,83,94,.10)}
.chip.na{color:var(--muted);background:var(--surface2)}
.chip.fch{animation:cellPulse .9s ease}
@keyframes cellPulse{0%{background:rgba(15,87,194,.16)}100%{background:rgba(15,87,194,0)}}
.chip.pos.fch{animation:cellPulsePos .9s ease}
@keyframes cellPulsePos{0%{background:rgba(12,157,110,.28)}100%{background:rgba(12,157,110,.10)}}
.chip.neg.fch{animation:cellPulseNeg .9s ease}
@keyframes cellPulseNeg{0%{background:rgba(232,83,94,.30)}100%{background:rgba(232,83,94,.10)}}
.c-verdict{display:flex;justify-content:flex-end}
.vpill{display:inline-flex;align-items:center;gap:7px;font:700 11.5px var(--ui);padding:5px 11px;
  border-radius:999px;white-space:nowrap}
.vdot{width:7px;height:7px;border-radius:50%;flex:none}
.mrow:hover .vpill{transform:scale(1.05)}
.vpill{transition:transform .2s var(--spring)}
"""

_TBL_JS = """
(function(){
  var rows = [].slice.call(document.querySelectorAll('.mrow'));
  function pick(i){
    rows.forEach(function(x){ x.classList.remove('sel'); });
    if (rows[i]) rows[i].classList.add('sel');
    try{
      var b = window.parent.document.querySelector('.st-key-tblpick' + i + ' button');
      if (b) b.click();
    }catch(e){}
  }
  rows.forEach(function(r){
    var i = +r.getAttribute('data-i');
    r.setAttribute('tabindex', '0');
    r.setAttribute('role', 'button');
    r.addEventListener('click', function(){ pick(i); });
    r.addEventListener('keydown', function(e){
      if (e.key === 'Enter' || e.key === ' '){ e.preventDefault(); pick(i); }
    });
  });
})();
"""

_TBL_MARK = "window.frameElement&&window.frameElement.setAttribute('data-live-table','1');"

_VBG = {"buy now": "rgba(12,157,110,.12)", "wait": "rgba(245,158,11,.15)", "avoid": "rgba(232,83,94,.12)"}


def _chip(v, dec=1) -> str:
    if v is None:
        return "<span class='chip na'>-</span>"
    cls = "pos" if v >= 0 else "neg"
    return f"<span class='chip {cls}'>{v:+.{dec}f}%</span>"


def _spark(sym, asym, token) -> str:
    """Tiny 45-day sparkline SVG for a board row (best-effort)."""
    try:
        df = _candles(sym, asym, token, days=45)
        cs = [float(c) for c in df["close"].tolist()[-40:] if pd.notna(c)]
    except Exception:  # noqa: BLE001 - sparkline is decoration
        cs = []
    if len(cs) < 3:
        return ""
    lo, hi = min(cs), max(cs)
    rng = (hi - lo) or 1.0
    pts = " ".join(f"{4 + i * (66 / (len(cs) - 1)):.1f},{20 - (v - lo) * 16 / rng:.1f}"
                   for i, v in enumerate(cs))
    col = "#0c9d6e" if cs[-1] >= cs[0] else "#c03540"
    return (f"<svg class='spark' viewBox='0 0 74 24' aria-hidden='true'>"
            f"<polyline points='{pts}' fill='none' stroke='{col}' stroke-width='1.8' "
            f"stroke-linecap='round' stroke-linejoin='round'/></svg>")


def _board(regime, rows, tlist, view) -> None:
    """The animated stock board: custom HTML rows with hover lift, sparklines,
    staggered entrance, click-to-select (via hidden pick buttons) and live price
    cells patched by the 3s bridge - no full-page rerender on tick."""
    sel = int(st.session_state.get("wl_sel_idx") or 0)
    if sel >= len(rows):
        sel = 0
    lbl = (regime or {}).get("regime", "mixed")
    rbg, rfg, rtxt = _REGIME_STYLE.get(lbl, _REGIME_STYLE["mixed"])
    n = len(rows)
    head = ("<div class='mhead'><div>Stock</div><div class='r'>Price</div><div class='r'>Today</div>"
            "<div class='r'>1W</div><div class='r'>1M</div><div class='r'>3M</div>"
            "<div class='r'>Verdict</div></div>")
    parts = []
    for i, (r, t) in enumerate(zip(rows, tlist)):
        sym = str(r.get("tradingsymbol") or "")
        ltp = float(r.get("ltp") or 0.0)
        dpc = float(r.get("day_pct") or 0.0)
        qty, avg = r.get("quantity"), r.get("averageprice")
        if view == "Portfolio" and qty:
            sub = f"{int(float(qty)):,} sh @ {_RS}{float(avg or 0):,.2f}"
        else:
            sub = _esc(str(r.get("name") or "on your wishlist"))[:42]
        if t:
            _, act, _, _, _ = verdict(t, regime)
            vcol, vbg = _COLOR.get(act, "#4a5872"), _VBG.get(act, "#eef2f8")
            vpill = (f"<span class='vpill' style='color:{vcol};background:{vbg}'>"
                     f"<i class='vdot' style='background:{vcol}'></i>{_esc(_WORDS.get(act, act))}</span>")
            w1, m1, m3 = _chip(t.get("ret_1w")), _chip(t.get("ret_1m")), _chip(t.get("ret_3m"))
        else:
            vpill = ("<span class='vpill' style='color:#5c6b85;background:#eef2f8'>"
                     "<i class='vdot' style='background:#b7c3d6'></i>no data</span>")
            w1 = m1 = m3 = "<span class='chip na'>-</span>"
        dcls = "pos" if dpc >= 0 else "neg"
        parts.append(
            f"<div class='mrow{' sel' if i == sel else ''}' data-i='{i}' "
            f"style='animation-delay:{i * 40}ms'>"
            f"<div class='s-name'>{_esc(sym)}{_spark(sym, str(r.get('asym') or ''), str(r.get('symboltoken') or ''))}"
            f"<span class='s-sub'>{sub}</span></div>"
            f"<div class='c-price' data-p='tprice|{sym}'>{_RS}{ltp:,.2f}</div>"
            f"<div class='r'><span class='chip {dcls}' data-p='tdpc|{sym}'>{dpc:+.2f}%</span></div>"
            f"<div class='r'>{w1}</div><div class='r'>{m1}</div><div class='r'>{m3}</div>"
            f"<div class='c-verdict'>{vpill}</div></div>")
    top = (f"<div class='mktb-top'><div class='mktb-title'>{'Portfolio' if view == 'Portfolio' else 'Wishlist'}"
           f"<span class='mktb-n'>{n} stock{'s' if n != 1 else ''}</span></div>"
           f"<span class='mktb-reg' style='color:{rfg};background:{rbg}'>{_esc(rtxt)}</span></div>")
    body = f"<div class='mktb'>{top}{head}{''.join(parts)}</div>"
    _render_html(body, height=140 + 52 * n, css=_TBL_CSS, script=_TBL_JS + _TBL_MARK)


def _panel(regime, rows, tlist, view) -> None:
    """Chart + verdict + news for the selected stock (refreshes on click/refresh)."""
    idx = int(st.session_state.get("wl_sel_idx") or 0)
    if idx >= len(rows):
        idx = 0
    pick, t = rows[idx], tlist[idx]
    sym = str(pick.get("tradingsymbol") or "")
    if not t:
        st.info(f"Live price history for {sym} is unavailable right now - refresh and try again.")
        return
    direction, action, factors, exit_level, size_pct = verdict(t, regime)
    _chart(sym, str(pick.get("asym") or ""), str(pick.get("symboltoken") or ""), exit_level)
    _head(sym, float(pick.get("day_pct") or 0.0), direction, action)
    _factors(factors)
    st.caption("These rules weigh price trends only; the AI analyst in chat also reads the news, "
               "so its verdict can differ - ask it for the full picture.")
    _stats(pick, t, exit_level, size_pct, (regime or {}).get("regime", "mixed"))
    _news(sym, pick)
    st.caption("Verdicts follow fixed, transparent rules on live prices - educational, not investment advice.")
    b1, b2 = st.columns([2, 1])
    if b1.button(f"Ask the AI analyst about {sym}", type="primary", use_container_width=True):
        st.session_state["pending"] = (
            f"Should I buy, hold or trim {sym} right now? Pull its live quote, history and the "
            "latest news, then give me a clear verdict with an exit level and the main risk.")
        st.toast(f"Queued - the AI Chat tab is answering for {sym} now.")
        st.rerun()
    if view == "Wishlist" and b2.button("Remove from wishlist", use_container_width=True):
        keep = [w for w in _watchlist()
                if display_symbol(str(w.get("symbol") or "")).upper() != sym.upper()]
        _watchlist_save(keep)
        st.toast(f"{sym} removed from your wishlist.")
        st.rerun()


def render(records, totals) -> None:
    """Portfolio / Wishlist toggle -> live table -> chart + verdict + news."""
    regime = _regime()
    if not records and not _watchlist():
        st.info("Nothing to show yet - add a stock with the Add stock button.")
        return

    c0, c1 = st.columns([4, 1])
    with c0:
        view = _view_toggle()
    with c1:
        if st.button("Add stock", type="primary", use_container_width=True):
            _add_dialog(records)

    rows = _pick_rows(records, view)
    if not rows:
        return
    with st.spinner("Pulling live prices..."):
        tlist = _rows_parallel(rows)

    feed.ensure_feed(rows)   # wishlist symbols join the live poller (union merge)

    # hidden per-row buttons: the board's JS clicks these to change the selection
    with st.container(key="tblpicks"):
        for i in range(len(rows)):
            if st.button("pick", key=f"tblpick{i}"):
                st.session_state["wl_sel_idx"] = i

    _board(regime, rows, tlist, view)
    _panel(regime, rows, tlist, view)
