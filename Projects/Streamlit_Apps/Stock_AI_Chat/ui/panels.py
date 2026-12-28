"""Interactive panels for the Stock Analysis tab (headlines, fundamentals,
market pulse) - same engine as ui/charts.py: theme.render -> srcdoc iframe with
BASE_CSS + BASE_JS. Data crosses to JS as JSON in a <script type="application/json">
tag. CSS/JS live in plain strings with __PLACEHOLDER__ substitution - NEVER f-strings.
"""
import json

from .theme import _rail_icon, render


def _jsonable(obj):
    """Best-effort conversion so json.dumps never explodes on date/Decimal/etc."""
    if obj is None or isinstance(obj, (bool, int, float, str)):
        return obj
    if hasattr(obj, "isoformat"):
        return str(obj)
    if isinstance(obj, dict):
        return {str(k): _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jsonable(v) for v in obj]
    try:
        return float(obj)
    except (TypeError, ValueError):
        return str(obj)


# ================================================================== headlines

_HL_CSS = """
.hl-card{ padding:14px 16px 12px; }
.hl-head{ display:flex; align-items:center; gap:10px; margin-bottom:10px; }
.hl-chip{ width:34px; height:34px; border-radius:10px; background:#fdf1d8; color:#b45309;
  display:inline-flex; align-items:center; justify-content:center; flex:none; }
.hl-title{ flex:1; min-width:0; }
.hl-title b{ font-size:15px; font-weight:800; letter-spacing:-.01em; color:var(--text); display:block; }
.hl-title small{ font-size:11.5px; color:var(--muted); font-weight:600; display:block;
  white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.hl-filters{ display:flex; gap:6px; margin-bottom:8px; flex-wrap:wrap; }
.hl-f{ border:1px solid var(--line2); background:var(--surface); color:var(--muted);
  font:600 11px var(--ui); padding:4px 10px; border-radius:999px; cursor:pointer;
  transition:all .2s var(--ease); display:inline-flex; align-items:center; gap:5px; }
.hl-f b{ font-weight:800; color:inherit; }
.hl-f:hover{ border-color:var(--ink); color:var(--ink); transform:translateY(-1px); }
.hl-f.on{ background:var(--ink); border-color:var(--ink); color:#fff; }
.hl-list{ max-height:352px; overflow-y:auto; scrollbar-width:thin; }
.hl-it{ display:flex; gap:9px; align-items:flex-start; padding:8px 10px 8px 8px;
  border-radius:10px; border-left:3px solid transparent; cursor:default;
  transition:background .2s, transform .25s var(--spring), border-color .2s;
  animation:hlIn .5s var(--ease) both; }
.hl-it:hover{ background:var(--surface2); transform:translateX(3px); }
.hl-it.pos{ border-left-color:var(--pos); }
.hl-it.neg{ border-left-color:var(--neg); }
.hl-it.neu{ border-left-color:#c3cede; }
.hl-dot{ width:8px; height:8px; border-radius:50%; margin-top:6px; flex:none; }
.hl-tx{ flex:1; min-width:0; }
.hl-tx p{ margin:0; font-size:13px; font-weight:600; line-height:1.45; color:var(--text); }
.hl-meta{ display:flex; gap:6px; margin-top:4px; flex-wrap:wrap; }
.hl-pill{ font:600 10px var(--ui); color:var(--muted); background:var(--surface2);
  border:1px solid var(--line); padding:1.5px 7px; border-radius:999px; }
.hl-empty{ text-align:center; color:var(--muted); font-size:12.5px; font-weight:600; padding:26px 0; }
@keyframes hlIn{ from{ opacity:0; transform:translateX(-10px); } to{ opacity:1; transform:none; } }
.hl-it.hide{ display:none; }
"""

_HL_JS = """
(function(){
var el = function(id){ return document.getElementById(id); };
var D = JSON.parse(el('hl-data').textContent);
var list = el('hl-list');
if (!D.items.length){ list.innerHTML = '<div class="hl-empty">No scored headlines ingested yet.</div>'; return; }
var sDot = { pos:'#0c9d6e', neg:'#e8535e', neu:'#b9c5d8' };
var counts = { pos:0, neg:0, neu:0 };
D.items.forEach(function(it){ counts[it.s]++; });
var frag = '';
D.items.forEach(function(it, i){
  frag += '<div class="hl-it ' + it.s + '" data-s="' + it.s + '" style="animation-delay:' + (i * 45) + 'ms">'
        + '<span class="hl-dot" style="background:' + sDot[it.s] + '"></span>'
        + '<div class="hl-tx"><p>' + it.t + '</p>'
        + '<div class="hl-meta"><span class="hl-pill">' + it.d + '</span>'
        + '<span class="hl-pill">' + it.p + '</span>'
        + '<span class="hl-pill" style="color:' + sDot[it.s] + ';font-weight:700">' + it.sl + '</span></div></div></div>';
});
list.innerHTML = frag;
var mkChip = function(id, label, n){
  return '<button class="hl-f' + (id === 'all' ? ' on' : '') + '" data-f="' + id + '">'
       + label + ' <b>' + n + '</b></button>';
};
var bar = el('hl-filters');
bar.innerHTML = mkChip('all', 'All', D.items.length)
              + mkChip('pos', 'Positive', counts.pos)
              + mkChip('neg', 'Negative', counts.neg)
              + mkChip('neu', 'Neutral', counts.neu);
bar.addEventListener('click', function(ev){
  var b = ev.target.closest('.hl-f'); if (!b) return;
  bar.querySelectorAll('.hl-f').forEach(function(x){ x.classList.remove('on'); });
  b.classList.add('on');
  var f = b.getAttribute('data-f');
  list.querySelectorAll('.hl-it').forEach(function(row){
    var show = (f === 'all') || (row.getAttribute('data-s') === f);
    row.classList.toggle('hide', !show);
    if (show){ row.style.animation = 'none'; void row.offsetWidth; row.style.animation = ''; }
  });
});
})();
"""


def render_headlines(items: list, symbol: str) -> None:
    """Interactive scored-headlines panel: sentiment filter chips, staggered
    slide-in rows, hover slide, sentiment/publisher/date pills."""
    S = {"positive": ("pos", "Positive"), "negative": ("neg", "Negative"),
         "neutral": ("neu", "Neutral")}
    data = {"items": [{"t": str(it.get("title", "")), "p": str(it.get("publisher", "")),
                       "d": str(it.get("d", "")),
                       "s": S.get(str(it.get("sentiment", "")).lower(), ("neu", "Neutral"))[0],
                       "sl": S.get(str(it.get("sentiment", "")).lower(), ("neu", "Neutral"))[1]}
                      for it in items]}
    body = ('<div class="surf hl-card">'
            '<div class="hl-head"><span class="hl-chip">' + _rail_icon("zap", 17) + '</span>'
            '<div class="hl-title"><b>__SYM__ · scored headlines</b>'
            '<small>tap a filter to slice by sentiment</small></div></div>'
            '<div class="hl-filters" id="hl-filters"></div>'
            '<div class="hl-list" id="hl-list"></div></div>'
            '<script id="hl-data" type="application/json">__DATA__</script>')
    body = body.replace("__SYM__", str(symbol)).replace("__DATA__", json.dumps(_jsonable(data)))
    n = max(len(data["items"]), 1)
    render(body, height=min(560, 170 + 52 * n), css=_HL_CSS, script=_HL_JS)


_HLIVE_JS = """
(function(){
var el = function(id){ return document.getElementById(id); };
var D = JSON.parse(el('hl-data').textContent);
var list = el('hl-list');
if (!D.items.length){ list.innerHTML = '<div class="hl-empty">No live headlines found right now.</div>'; return; }
var frag = '';
D.items.forEach(function(it, i){
  frag += '<div class="hl-it neu" style="animation-delay:' + (i * 45) + 'ms">'
        + '<span class="hl-dot" style="background:#0f57c2"></span>'
        + '<div class="hl-tx"><p>' + it.t + '</p>'
        + '<div class="hl-meta"><span class="hl-pill">' + it.a + '</span>'
        + (it.p ? '<span class="hl-pill">' + it.p + '</span>' : '')
        + '</div></div></div>';
});
list.innerHTML = frag;
})();
"""


def render_live_headlines(items: list, symbol: str) -> None:
    """Live headlines (Google News) for one stock: recency + publisher pills,
    staggered slide-in rows. Items: {title, publisher, ago} - no sentiment scoring."""
    data = {"items": [{"t": str(it.get("title", "")),
                        "p": str(it.get("publisher", "")),
                        "a": str(it.get("ago") or "live")} for it in items]}
    body = ('<div class="surf hl-card">'
            '<div class="hl-head"><span class="hl-chip">' + _rail_icon("zap", 17) + '</span>'
            '<div class="hl-title"><b>__SYM__ · live headlines</b>'
            '<small>fetched now from Google News · newest first</small></div></div>'
            '<div class="hl-list" id="hl-list"></div></div>'
            '<script id="hl-data" type="application/json">__DATA__</script>')
    body = body.replace("__SYM__", str(symbol)).replace("__DATA__", json.dumps(_jsonable(data)))
    n = max(len(data["items"]), 1)
    render(body, height=min(560, 170 + 52 * n), css=_HL_CSS, script=_HLIVE_JS)


# ================================================================ fundamentals

_FN_CSS = """
.fn-card{ padding:14px 16px 12px; }
.fn-head{ display:flex; align-items:center; gap:10px; margin-bottom:10px; }
.fn-chip{ width:34px; height:34px; border-radius:10px; background:#e8eef8; color:var(--ink);
  display:inline-flex; align-items:center; justify-content:center; flex:none; }
.fn-title b{ font-size:15px; font-weight:800; letter-spacing:-.01em; color:var(--text); display:block; }
.fn-title small{ font-size:11.5px; color:var(--muted); font-weight:600; }
.fn-range{ margin:2px 0 12px; padding:10px 12px; border-radius:12px; background:var(--surface2);
  border:1px solid var(--line); }
.fn-range .fn-rl{ display:flex; justify-content:space-between; font:600 10.5px var(--ui);
  color:var(--muted); margin-bottom:7px; }
.fn-range .fn-rl b{ color:var(--text); }
.fn-track{ position:relative; height:8px; border-radius:99px;
  background:linear-gradient(90deg,#fde8e8,#f4f7fb 40%,#e2f4ee); }
.fn-fill{ position:absolute; left:0; top:0; height:100%; border-radius:99px;
  background:linear-gradient(90deg,var(--ink),var(--teal)); width:0;
  transition:width 1.1s var(--spring); }
.fn-pin{ position:absolute; top:-4.5px; width:4px; height:17px; border-radius:3px;
  background:var(--text); box-shadow:0 1px 4px rgba(13,27,51,.35); transform:translateX(-2px);
  transition:left 1.1s var(--spring); }
.fn-grid{ display:grid; grid-template-columns:1fr 1fr; gap:7px; }
.fn-it{ padding:9px 11px; border-radius:12px; border:1px solid var(--line);
  background:var(--surface); transition:border-color .2s, box-shadow .2s, transform .25s var(--spring);
  animation:fnIn .5s var(--ease) both; }
.fn-it:hover{ border-color:var(--line2); box-shadow:0 3px 10px rgba(13,27,51,.06); transform:translateY(-2px); }
.fn-it.wide{ grid-column:1 / -1; }
.fn-l{ display:flex; justify-content:space-between; align-items:baseline; gap:8px; }
.fn-l small{ font-size:10px; font-weight:700; letter-spacing:.05em; text-transform:uppercase;
  color:var(--muted); white-space:nowrap; }
.fn-v{ font-size:15px; font-weight:800; color:var(--text); font-variant-numeric:tabular-nums; }
.fn-v.pos{ color:var(--pos-ink); } .fn-v.neg{ color:var(--neg-ink); } .fn-v.warm{ color:var(--warm-ink); }
.fn-bar{ height:5px; border-radius:99px; background:var(--surface2); margin-top:7px; overflow:hidden; }
.fn-bar i{ display:block; height:100%; border-radius:99px; width:0;
  transition:width 1s var(--spring); }
.fn-bar i.g{ background:linear-gradient(90deg,#34d399,var(--pos)); }
.fn-bar i.r{ background:linear-gradient(90deg,#fda4af,var(--neg)); }
.fn-bar i.b{ background:linear-gradient(90deg,#93c5fd,var(--ink)); }
.fn-tag{ display:inline-block; font:700 10.5px var(--ui); padding:3px 10px; border-radius:999px; }
@keyframes fnIn{ from{ opacity:0; transform:translateY(8px); } to{ opacity:1; transform:none; } }
"""

_FN_JS = """
(function(){
var el = function(id){ return document.getElementById(id); };
var D = JSON.parse(el('fn-data').textContent);
requestAnimationFrame(function(){ requestAnimationFrame(function(){
  var fill = el('fn-fill'), pin = el('fn-pin');
  if (fill && D.posPct != null) fill.style.width = Math.max(2, Math.min(100, D.posPct)) + '%';
  if (pin && D.posPct != null) pin.style.left = Math.max(0, Math.min(100, D.posPct)) + '%';
  document.querySelectorAll('.fn-bar i[data-w]').forEach(function(b, i){
    setTimeout(function(){ b.style.width = Math.min(100, parseFloat(b.getAttribute('data-w'))) + '%'; }, 150 + i * 90);
  });
}); });
})();
"""

_RATING_COLOR = {"strong_buy": ("#ecfdf3", "#067a53"), "buy": ("#ecfdf3", "#067a53"),
                 "hold": ("#fff7e6", "#b45309"), "underperform": ("#fdecec", "#c03540"),
                 "sell": ("#fdecec", "#c03540")}


def render_fundamentals(f: dict, symbol: str) -> None:
    """Visual fundamentals: 52-week range gauge + animated metric tiles with bars."""
    def n(k):
        v = f.get(k)
        try:
            return None if v is None else float(v)
        except (TypeError, ValueError):
            return None

    def pct(k):
        v = n(k)
        return None if v is None else round(v * (100 if abs(v) <= 1.5 else 1), 1)

    lo, hi, px = n("fifty_two_week_low"), n("fifty_two_week_high"), n("price")
    pos = None
    if None not in (lo, hi, px) and hi > lo:
        pos = round(max(0.0, min(100.0, (px - lo) / (hi - lo) * 100)), 1)

    def tile(label, value, bar=None, wide=False, delay=0):
        bar_html = ""
        if bar is not None:
            w, tone = bar
            bar_html = ('<div class="fn-bar"><i data-w="' + str(w) + '" class="' + tone
                        + '"></i></div>')
        return ('<div class="fn-it' + (' wide' if wide else '') + '" style="animation-delay:'
                + str(delay) + 'ms"><div class="fn-l"><small>' + label
                + '</small><span class="fn-v">' + str(value) + '</span></div>'
                + bar_html + '</div>')

    def fmt(v, suf="", dec=1, signed=False):
        if v is None:
            return "\u2014"
        s = ("+" if signed and v > 0 else "") + f"{v:.{dec}f}" + suf
        cls = "pos" if (signed and v > 0) else ("neg" if v < 0 else "")
        return f'<span class="{cls}" style="font-size:inherit;font-weight:inherit">{s}</span>' if cls else s

    tiles, d = [], 0
    for lbl, v, suf, dec in [("Trailing P/E", n("trailing_pe"), "x", 1),
                             ("Forward P/E", n("forward_pe"), "x", 1),
                             ("Trailing EPS", n("trailing_eps"), " \u20b9", 2),
                             ("Beta", n("beta"), "", 2),
                             ("Dividend yield", pct("dividend_yield"), "%", 1),
                             ("Debt / equity", n("debt_to_equity"), "", 1)]:
        tiles.append(tile(lbl, fmt(v, suf, dec), delay=d)); d += 60
    for lbl, v, tone in [("Gross margin", pct("gross_margin"), "b"),
                         ("Profit margin", pct("profit_margin"), "b"),
                         ("ROE", pct("roe"), "g")]:
        w = max(2.0, min(100.0, (v or 0)))
        tiles.append(tile(lbl, fmt(v, "%"), bar=(w, tone), delay=d)); d += 60
    for lbl, v in [("Revenue growth", pct("revenue_growth")),
                   ("Earnings growth", pct("earnings_growth"))]:
        w = max(2.0, min(100.0, abs(v or 0)))
        tone = "g" if (v or 0) >= 0 else "r"
        tiles.append(tile(lbl, fmt(v, "%", signed=True), bar=(w, tone), delay=d)); d += 60

    rating = str(f.get("analyst_rating", "") or "").lower()
    rc = _RATING_COLOR.get(rating, ("#eef2f8", "#5c6b85"))
    rtxt = {"strong_buy": "Strong buy", "buy": "Buy", "hold": "Hold",
            "underperform": "Underperform", "sell": "Sell"}.get(rating, str(f.get("analyst_rating", "")))
    tgt = n("analyst_target_price")
    extra = ""
    if tgt and px:
        upside = (tgt / px - 1) * 100
        if abs(upside) < 999:
            extra = f' · {upside:+.1f}%'
    tiles.append(tile("Analyst target",
                      (fmt(tgt, " \u20b9", 1) if tgt else "\u2014")
                      + ' <span class="fn-tag" style="background:' + rc[0] + ';color:' + rc[1]
                      + '">' + rtxt + extra + '</span>', wide=True, delay=d))

    head = ('<div class="fn-head"><span class="fn-chip">' + _rail_icon("pie", 17) + '</span>'
            '<div class="fn-title"><b>__SYM__ · fundamentals</b>'
            '<small>ingested snapshot · hover the tiles</small></div></div>')
    range_html = ""
    if pos is not None:
        range_html = ('<div class="fn-range"><div class="fn-rl"><span>52w low <b>\u20b9'
                      + f"{lo:,.0f}</b></span><span>now <b>\u20b9{px:,.0f}</b></span>"
                      + '<span>52w high <b>\u20b9' + f"{hi:,.0f}</b></span></div>"
                      + '<div class="fn-track"><div class="fn-fill" id="fn-fill"></div>'
                      + '<div class="fn-pin" id="fn-pin"></div></div></div>')
    body = ('<div class="surf fn-card">' + head + range_html
            + '<div class="fn-grid">' + "".join(tiles) + '</div></div>'
            + '<script id="fn-data" type="application/json">__DATA__</script>')
    body = body.replace("__SYM__", str(symbol)).replace(
        "__DATA__", json.dumps(_jsonable({"posPct": pos})))
    render(body, height=600, css=_FN_CSS, script=_FN_JS)


# ================================================================ market pulse

_MP_CSS = """
.mp-card{ padding:14px 16px 12px; }
.mp-head{ display:flex; align-items:center; gap:10px; margin-bottom:10px; }
.mp-chip{ width:34px; height:34px; border-radius:10px; background:#e6f6f2; color:#0a8272;
  display:inline-flex; align-items:center; justify-content:center; flex:none; }
.mp-title{ flex:1; min-width:0; }
.mp-title b{ font-size:15px; font-weight:800; letter-spacing:-.01em; color:var(--text); display:block; }
.mp-title small{ font-size:11.5px; color:var(--muted); font-weight:600; }
.mp-search{ border:1px solid var(--line2); border-radius:999px; background:var(--surface);
  font:600 11.5px var(--ui); color:var(--text); padding:5px 12px; width:160px; outline:none;
  transition:border-color .2s, box-shadow .2s; }
.mp-search:focus{ border-color:var(--ink); box-shadow:0 0 0 3px rgba(15,87,194,.12); }
.mp-filters{ display:flex; gap:6px; margin-bottom:10px; flex-wrap:wrap; align-items:center; }
.mp-f{ border:1px solid var(--line2); background:var(--surface); color:var(--muted);
  font:600 11px var(--ui); padding:4px 10px; border-radius:999px; cursor:pointer;
  transition:all .2s var(--ease); }
.mp-f:hover{ border-color:var(--ink); color:var(--ink); transform:translateY(-1px); }
.mp-f.on{ background:var(--ink); border-color:var(--ink); color:#fff; }
.mp-wrap{ overflow:auto; max-height:640px; scrollbar-width:thin; }
table.mp{ width:100%; border-collapse:separate; border-spacing:0; }
.mp th{ position:sticky; top:0; background:var(--surface2); font:700 10px var(--ui);
  letter-spacing:.05em; text-transform:uppercase; color:var(--muted); text-align:right;
  padding:8px 10px; cursor:pointer; user-select:none; white-space:nowrap;
  border-bottom:1px solid var(--line2); transition:color .2s; z-index:2; }
.mp th:hover{ color:var(--ink); }
.mp th.l, .mp td.l{ text-align:left; }
.mp th .arr{ display:inline-block; width:9px; color:var(--ink); }
.mp td{ padding:7px 10px; font:600 12.5px var(--ui); color:var(--text); text-align:right;
  border-bottom:1px solid var(--line); font-variant-numeric:tabular-nums; white-space:nowrap;
  animation:mpIn .45s var(--ease) both; }
.mp tr.row:hover td{ background:var(--surface2); }
.mp td.l b{ font-weight:800; }
.mp td .sec{ font:600 10.5px var(--ui); color:var(--muted); }
.mp .cellbar{ position:relative; display:inline-block; min-width:66px; }
.mp .cellbar i{ position:absolute; left:0; top:50%; height:4px; margin-top:-2px; border-radius:99px;
  opacity:.28; transition:width .9s var(--spring); }
.mp .pos{ color:var(--pos-ink); } .mp .neg{ color:var(--neg-ink); } .mp .mut{ color:var(--muted); }
.mp .tag{ display:inline-block; font:700 10px var(--ui); padding:2.5px 8px; border-radius:999px; }
@keyframes mpIn{ from{ opacity:0; transform:translateY(6px); } to{ opacity:1; transform:none; } }
.mp-empty{ text-align:center; color:var(--muted); font-size:12.5px; font-weight:600; padding:26px 0; }
"""

_MP_JS = """
(function(){
var el = function(id){ return document.getElementById(id); };
var D = JSON.parse(el('mp-data').textContent);
var wrap = el('mp-wrap');
if (!D.rows.length){ wrap.innerHTML = '<div class="mp-empty">No pulse rows ingested yet.</div>'; return; }
var RT = { strong_buy:'Strong buy', buy:'Buy', hold:'Hold', underperform:'Underperform', sell:'Sell' };
var RC = { strong_buy:['#ecfdf3','#067a53'], buy:['#ecfdf3','#067a53'], hold:['#fff7e6','#b45309'],
           underperform:['#fdecec','#c03540'], sell:['#fdecec','#c03540'] };
var fmtN = function(v, dec, suf){
  if (v === null || v === undefined || isNaN(v)) return '<span class="mut">&mdash;</span>';
  return (dec === 0 ? Math.round(v).toLocaleString('en-IN') : v.toFixed(dec)) + (suf || '');
};
var pctCell = function(v, dec, maxAbs){
  if (v === null || v === undefined || isNaN(v)) return '<span class="mut">&mdash;</span>';
  var cls = v > 0 ? 'pos' : (v < 0 ? 'neg' : 'mut');
  var w = Math.min(100, Math.abs(v) / (maxAbs || 1) * 100);
  var col = v > 0 ? 'var(--pos)' : 'var(--neg)';
  return '<span class="cellbar ' + cls + '"><i style="width:0;background:' + col + ';'
       + (v < 0 ? 'right:0;left:auto;' : '') + '" data-w="' + w + '"></i>'
       + (v > 0 ? '+' : '') + v.toFixed(dec) + '%</span>';
};
var thead = '<tr><th class="l" data-k="s">Stock <span class="arr"></span></th>'
  + '<th class="l" data-k="sec">Sector <span class="arr"></span></th>'
  + '<th data-k="c">Close \u20b9 <span class="arr"></span></th>'
  + '<th data-k="d">Day % <span class="arr"></span></th>'
  + '<th data-k="b">vs Bench % <span class="arr"></span></th>'
  + '<th data-k="h">vs 52w high % <span class="arr"></span></th>'
  + '<th data-k="pe">P/E <span class="arr"></span></th>'
  + '<th data-k="n">News 3d <span class="arr"></span></th>'
  + '<th data-k="sn">Sentiment <span class="arr"></span></th>'
  + '<th data-k="r">Analyst <span class="arr"></span></th></tr>';
var state = { view:'all', sortK:'d', sortDir:-1, q:'' };
function rowHtml(r, i){
  var rc = RC[r.r] || ['#eef2f8', '#5c6b85'];
  var snc = r.sn === null ? 'mut' : (r.sn > 0.05 ? 'pos' : (r.sn < -0.05 ? 'neg' : 'mut'));
  var snbg = r.sn === null ? '#eef2f8' : (r.sn > 0.05 ? '#ecfdf3' : (r.sn < -0.05 ? '#fdecec' : '#eef2f8'));
  return '<tr class="row" data-sym="' + r.s + '" style="animation-delay:' + (i * 28) + 'ms">'
    + '<td class="l"><b>' + r.s + '</b>' + (r.held ? ' <span title="held" style="color:var(--warm)">\u2605</span>' : '')
    + '<br><span class="sec">' + r.sec + '</span></td>'
    + '<td class="l"><span class="sec">' + r.sec + '</span></td>'
    + '<td>' + fmtN(r.c, 2) + '</td>'
    + '<td>' + pctCell(r.d, 2, 4) + '</td>'
    + '<td>' + pctCell(r.b, 2, 4) + '</td>'
    + '<td>' + pctCell(r.h, 1, 30) + '</td>'
    + '<td>' + fmtN(r.pe, 1, 'x') + '</td>'
    + '<td>' + fmtN(r.n, 0) + '</td>'
    + '<td><span class="tag ' + snc + '" style="background:' + snbg + '">' + (r.sn === null ? '\u2014' : (r.sn > 0 ? '+' : '') + r.sn.toFixed(2)) + '</span></td>'
    + '<td><span class="tag" style="background:' + rc[0] + ';color:' + rc[1] + '">' + (RT[r.r] || r.r) + '</span></td></tr>';
}
function data(){
  var rows = D.rows.slice();
  if (state.view === 'mov') rows = rows.filter(function(r){ return r.d !== null && Math.abs(r.d) >= 1; });
  if (state.view === 'sen') rows = rows.filter(function(r){ return r.sn !== null && r.sn >= 0.05; });
  if (state.view === 'buy') rows = rows.filter(function(r){ return r.r === 'strong_buy' || r.r === 'buy'; });
  if (state.q) rows = rows.filter(function(r){
    return (r.s + ' ' + r.sec).toLowerCase().indexOf(state.q) >= 0; });
  rows.sort(function(a, b){
    var va = a[state.sortK], vb = b[state.sortK];
    if (state.sortK === 's' || state.sortK === 'sec' || state.sortK === 'r'){
      va = String(va || ''); vb = String(vb || '');
      return va < vb ? -state.sortDir : (va > vb ? state.sortDir : 0); }
    va = (va === null || va === undefined) ? -Infinity : va;
    vb = (vb === null || vb === undefined) ? -Infinity : vb;
    return (va - vb) * (state.sortDir < 0 ? 1 : -1);
  });
  return rows;
}
function draw(){
  var rows = data();
  wrap.innerHTML = '<table class="mp"><thead>' + thead + '</thead><tbody>'
    + (rows.length ? rows.map(rowHtml).join('')
       : '<tr><td colspan="10"><div class="mp-empty">No stocks match this view.</div></td></tr>')
    + '</tbody></table>';
  requestAnimationFrame(function(){ requestAnimationFrame(function(){
    wrap.querySelectorAll('.cellbar i[data-w]').forEach(function(b){
      b.style.width = b.getAttribute('data-w') + '%'; });
  }); });
  wrap.querySelectorAll('th').forEach(function(th){
    var arr = th.querySelector('.arr');
    arr.textContent = th.getAttribute('data-k') === state.sortK ? (state.sortDir < 0 ? '\u25bc' : '\u25b2') : '';
  });
}
var bar = el('mp-filters');
var views = [['all', 'All 17'], ['mov', 'Movers \u22651%'], ['sen', 'Positive news'], ['buy', 'Buy rated']];
bar.innerHTML = views.map(function(v, i){
  return '<button class="mp-f' + (i === 0 ? ' on' : '') + '" data-v="' + v[0] + '">' + v[1] + '</button>';
}).join('') + '<input class="mp-search" id="mp-q" placeholder="Filter stock or sector\u2026">';
bar.addEventListener('click', function(ev){
  var b = ev.target.closest('.mp-f'); if (!b) return;
  bar.querySelectorAll('.mp-f').forEach(function(x){ x.classList.remove('on'); });
  b.classList.add('on'); state.view = b.getAttribute('data-v'); draw();
});
bar.addEventListener('input', function(ev){
  if (ev.target.id === 'mp-q'){ state.q = ev.target.value.trim().toLowerCase(); draw(); }
});
wrap.addEventListener('click', function(ev){
  var th = ev.target.closest('th'); if (!th) return;
  var k = th.getAttribute('data-k');
  if (state.sortK === k) state.sortDir *= -1; else { state.sortK = k; state.sortDir = -1; }
  draw();
});
draw();
})();
"""


def render_pulse(rows: list, batch_date, held: set) -> None:
    """Interactive market-pulse table: sortable headers, preset view chips,
    search, in-cell bars for Day%/vs-52w, sentiment + rating tags."""
    out = []
    for r in rows:
        out.append({"s": r.get("short"), "sec": r.get("sector"), "held": r.get("held", False),
                    "c": r.get("close"), "d": r.get("day_change_pct"),
                    "b": r.get("rel_to_benchmark_pct"), "h": r.get("pct_below_52w_high"),
                    "pe": r.get("trailing_pe"), "n": r.get("news_count_3d"),
                    "sn": r.get("news_sentiment_avg"),
                    "r": str(r.get("analyst_rating", "") or "").lower()})
    body = ('<div class="surf mp-card">'
            '<div class="mp-head"><span class="mp-chip">' + _rail_icon("activity", 17) + '</span>'
            '<div class="mp-title"><b>Market pulse</b>'
            '<small>batch ' + str(batch_date) + ' · ingested daily, not live · click headers to sort</small></div></div>'
            '<div class="mp-filters" id="mp-filters"></div>'
            '<div class="mp-wrap" id="mp-wrap"></div></div>'
            '<script id="mp-data" type="application/json">__DATA__</script>')
    body = body.replace("__DATA__", json.dumps(_jsonable({"rows": out})))
    render(body, height=760, css=_MP_CSS, script=_MP_JS)
