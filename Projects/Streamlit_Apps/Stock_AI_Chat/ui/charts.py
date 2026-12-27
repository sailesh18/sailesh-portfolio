"""Interactive iframe-rendered components for the Stock Analysis tab.

Built on the app's proven engine (theme.render -> srcdoc iframe with BASE_CSS +
BASE_JS): every chart is real HTML/CSS/JS drawn at runtime - gradient area price
chart with volume, crosshair + tooltip and range chips; colored sentiment bars
with a moving-average line; animated count-up stat cards.

Data crosses the Python->JS boundary as JSON in a <script type="application/json">
tag. CSS/JS live in plain Python strings with __PLACEHOLDER__ substitution - NEVER
f-strings (braces would explode).
"""
import json

from .theme import _rail_icon, render


# ------------------------------------------------------------------ stat cards

_ST_CSS = """
.st-card{ padding:12px 14px; }
.st-grid{ display:grid; grid-template-columns:repeat(5, 1fr); gap:4px; }
@media (max-width:820px){ .st-grid{ grid-template-columns:repeat(3, 1fr); } }
@media (max-width:560px){ .st-grid{ grid-template-columns:repeat(2, 1fr); } }
.st-it{ display:flex; gap:9px; align-items:center; padding:5px 8px; border-radius:12px;
  transition:background .2s, transform .25s var(--spring); animation:rise .6s var(--ease) both; }
.st-it:hover{ background:var(--surface2); transform:translateY(-2px); }
.st-chip{ width:32px; height:32px; flex:none; border-radius:10px; background:#e8eef8; color:var(--ink);
  display:inline-flex; align-items:center; justify-content:center; }
.st-tx{ min-width:0; }
.st-tx small{ display:block; font-size:10px; font-weight:700; letter-spacing:.05em;
  text-transform:uppercase; color:var(--muted); white-space:nowrap; }
.st-v{ display:block; font-size:19px; font-weight:800; letter-spacing:-.01em; color:var(--text);
  font-variant-numeric:tabular-nums; line-height:1.2; }
.st-v.pos{ color:var(--pos-ink); } .st-v.neg{ color:var(--neg-ink); }
.st-v.warm{ color:var(--warm-ink); } .st-v.ink{ color:var(--ink); }
.st-tx i{ display:block; font-style:normal; font-size:10.5px; color:var(--muted); font-weight:600;
  white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
"""


def render_stat_cards(cards):
    """One white surface with animated count-up metric cards.
    cards: list of dicts {label, icon, value(None|float), pre, suf, dec, color, sub}.
    Signed values: pass the ABS value + pre of '+' or the unicode minus.
    """
    items = []
    for i, c in enumerate(cards):
        icon = _rail_icon(c.get("icon") or "activity", 15)
        cls = "st-v " + (c.get("color") or "")
        if c.get("value") is None:
            val = '<b class="' + cls + '">—</b>'
        else:
            attrs = ("data-count=\"" + str(c["value"]) + "\""
                     " data-dec=\"" + str(c.get("dec", 0)) + "\""
                     " data-pre=\"" + str(c.get("pre", "")) + "\""
                     " data-suf=\"" + str(c.get("suf", "")) + "\""
                     " data-dur=\"900\" data-delay=\"" + str(i * 90) + "\"")
            val = ('<b class="' + cls + '"><span ' + attrs + '>' + str(c.get("value"))
                   + '</span></b>')
        sub = str(c.get("sub") or "")
        items.append('<div class="st-it" style="animation-delay:' + str(i * 60) + 'ms">'
                     '<span class="st-chip">' + icon + '</span><div class="st-tx">'
                     '<small>' + str(c["label"]) + '</small>' + val
                     + '<i>' + sub + '</i></div></div>')
    body = '<div class="surf st-card"><div class="st-grid">' + "".join(items) + '</div></div>'
    render(body, height=108, css=_ST_CSS)


# ------------------------------------------------------------------ price chart

_PX_CSS = """
.px-card{ padding:14px 16px 10px; }
.px-head{ display:flex; align-items:center; gap:10px; margin-bottom:10px; }
.px-chip{ width:34px; height:34px; border-radius:10px; background:#e8eef8; color:var(--ink);
  display:inline-flex; align-items:center; justify-content:center; flex:none; }
.px-title{ flex:1; min-width:0; }
.px-title b{ font-size:15px; font-weight:800; letter-spacing:-.01em; color:var(--text); display:block; }
.px-title small{ font-size:11.5px; color:var(--muted); font-weight:600; white-space:nowrap;
  overflow:hidden; text-overflow:ellipsis; display:block; }
.px-ranges{ display:flex; gap:3px; background:#eef2f9; border-radius:999px; padding:3px; flex:none; }
.px-ranges button{ border:0; background:transparent; font:700 11px/1 var(--ui); color:var(--muted);
  padding:6px 11px; border-radius:999px; cursor:pointer; transition:color .25s, background .25s, box-shadow .25s; }
.px-ranges button:hover{ color:var(--ink); }
.px-ranges button.on{ background:var(--ink); color:#fff; box-shadow:0 3px 9px -3px rgba(15,87,194,.55); }
.px-wrap{ position:relative; cursor:crosshair; }
.px-wrap svg{ display:block; }
.px-grid{ stroke:var(--line); stroke-width:1; stroke-dasharray:3 4; }
.px-yt{ font:600 10px var(--ui); fill:var(--muted); }
.px-vol{ fill:rgba(15,87,194,.16); }
.px-area{ animation:pxfade 1s var(--ease) both; }
.px-line{ stroke:var(--ink); stroke-width:2.4; stroke-linecap:round; stroke-linejoin:round;
  stroke-dasharray:1; stroke-dashoffset:1; animation:pxdraw 1.4s var(--ease) .1s forwards;
  filter:drop-shadow(0 3px 6px rgba(15,87,194,.35)); }
@keyframes pxdraw{ to{ stroke-dashoffset:0; } }
@keyframes pxfade{ from{ opacity:0; } }
.px-lo{ fill:var(--neg); } .px-hi{ fill:var(--pos); }
.px-lbl{ font:700 9px var(--ui); text-anchor:middle; }
.px-lbllo{ fill:var(--neg-ink); } .px-lblhi{ fill:var(--pos-ink); }
.px-last{ fill:var(--ink); animation:pxpulse 2.4s ease-out infinite; }
@keyframes pxpulse{ 0%{ opacity:1; } 50%{ opacity:.35; } 100%{ opacity:1; } }
.px-lastt{ font:800 11px var(--ui); fill:var(--ink); }
#px-cross{ display:none; position:absolute; top:6px; width:1.5px; background:rgba(13,27,51,.25);
  pointer-events:none; }
#px-dot{ display:none; position:absolute; width:10px; height:10px; border-radius:50%;
  border:2.5px solid var(--ink); background:#fff; box-shadow:0 1px 4px rgba(13,27,51,.3); pointer-events:none; }
#px-tip{ display:none; position:absolute; top:6px; background:rgba(13,27,51,.93); color:#fff;
  border-radius:10px; padding:7px 10px; font:600 11px/1.5 var(--ui); pointer-events:none; z-index:5;
  min-width:112px; box-shadow:var(--sh2); }
#px-tip b{ display:block; font-size:10.5px; opacity:.75; font-weight:700; }
.px-tc{ display:block; font-size:13px; font-weight:800; }
.px-tv{ display:block; font-size:10.5px; opacity:.7; }
"""

_PX_JS = """
var J = JSON.parse(document.getElementById('px-data').textContent);
var wrap = document.getElementById('pxwrap'), tip = document.getElementById('px-tip'),
    cross = document.getElementById('px-cross'), dot = document.getElementById('px-dot'),
    sub = document.getElementById('pxsub');
var H = 246, PT = 12, VB = 34, PR = 52, PL = 6;
var R = 0, L = null;
function fmtD(iso){ return new Date(iso + 'T00:00:00').toLocaleDateString('en-IN', {day:'numeric', month:'short', year:'2-digit'}); }
function fmtV(n){ n = +n; if (n >= 1e7) return (n/1e7).toFixed(2) + ' Cr'; if (n >= 1e5) return (n/1e5).toFixed(1) + ' L'; if (n >= 1e3) return (n/1e3).toFixed(1) + ' K'; return String(n); }
function inr(n){ return 'Rs ' + (+n).toLocaleString('en-IN', {minimumFractionDigits:2, maximumFractionDigits:2}); }
function draw(){
  var n = J.c.length; if (!n) return;
  var k = R > 0 ? Math.min(n, R) : n;
  var d = J.d.slice(n - k), c = J.c.slice(n - k), v = J.v.slice(n - k);
  var W = wrap.clientWidth; if (W < 60) return;
  var lo = Math.min.apply(null, c), hi = Math.max.apply(null, c);
  var pad = (hi - lo) * 0.08 || 1; lo -= pad; hi += pad;
  var iw = W - PR - PL, ih = H - PT - VB - 8;
  function X(i){ return PL + iw * (i / (c.length - 1 || 1)); }
  function Y(p){ return PT + ih * (1 - (p - lo) / (hi - lo)); }
  var line = '', vmax = Math.max.apply(null, v) || 1, vols = '';
  var bw = Math.max(1.5, Math.min(6, iw / c.length / 1.4));
  for (var i = 0; i < c.length; i++){
    line += (i ? 'L' : 'M') + X(i).toFixed(1) + ',' + Y(c[i]).toFixed(1);
    var vh = (v[i] / vmax) * (VB - 12);
    vols += '<rect x="' + (X(i) - bw/2).toFixed(1) + '" y="' + (H - 8 - vh).toFixed(1)
         + '" width="' + bw.toFixed(1) + '" height="' + Math.max(1, vh).toFixed(1)
         + '" rx="' + (bw/2).toFixed(1) + '" class="px-vol"/>';
  }
  var area = line + 'L' + X(c.length-1).toFixed(1) + ',' + (PT + ih).toFixed(1)
           + 'L' + X(0).toFixed(1) + ',' + (PT + ih).toFixed(1) + 'Z';
  var grid = '';
  for (var g = 0; g <= 4; g++){
    var yy = PT + ih * g / 4, val = hi - (hi - lo) * g / 4;
    grid += '<line x1="' + PL + '" y1="' + yy.toFixed(1) + '" x2="' + (W - PR) + '" y2="' + yy.toFixed(1) + '" class="px-grid"/>'
         + '<text x="' + (W - PR + 8) + '" y="' + (yy + 3.5).toFixed(1) + '" class="px-yt">' + Math.round(val) + '</text>';
  }
  var mi = 0, ma = 0;
  for (var i2 = 0; i2 < c.length; i2++){ if (c[i2] < c[mi]) mi = i2; if (c[i2] > c[ma]) ma = i2; }
  var svg = '<svg id="pxsvg" width="' + W + '" height="' + H + '" viewBox="0 0 ' + W + ' ' + H + '">'
    + '<defs><linearGradient id="pxg" x1="0" y1="0" x2="0" y2="1">'
    + '<stop offset="0%" stop-color="rgba(15,87,194,.30)"/><stop offset="100%" stop-color="rgba(15,87,194,0)"/>'
    + '</linearGradient></defs>' + grid + vols
    + '<path d="' + area + '" fill="url(#pxg)" class="px-area"/>'
    + '<path d="' + line + '" fill="none" class="px-line" pathLength="1"/>'
    + '<circle cx="' + X(mi).toFixed(1) + '" cy="' + Y(c[mi]).toFixed(1) + '" r="3" class="px-lo"/>'
    + '<text x="' + X(mi).toFixed(1) + '" y="' + (Y(c[mi]) + 13).toFixed(1) + '" class="px-lbl px-lbllo">low</text>'
    + '<circle cx="' + X(ma).toFixed(1) + '" cy="' + Y(c[ma]).toFixed(1) + '" r="3" class="px-hi"/>'
    + '<text x="' + X(ma).toFixed(1) + '" y="' + (Y(c[ma]) - 7).toFixed(1) + '" class="px-lbl px-lblhi">high</text>'
    + '<circle cx="' + X(c.length-1).toFixed(1) + '" cy="' + Y(c[c.length-1]).toFixed(1) + '" r="4.5" class="px-last"/>'
    + '<text x="' + (W - PR - 4) + '" y="' + (Y(c[c.length-1]) + (c[c.length-1] >= (lo + hi)/2 ? -9 : 15)).toFixed(1)
    + '" text-anchor="end" class="px-lastt">' + inr(c[c.length-1]) + '</text>'
    + '</svg>';
  var old = document.getElementById('pxsvg'); if (old) old.remove();
  wrap.insertAdjacentHTML('beforeend', svg);
  L = {d: d, c: c, v: v, X: X, Y: Y, iw: iw, W: W};
  sub.textContent = c.length + ' sessions - ' + fmtD(d[0]) + ' to ' + fmtD(d[d.length-1]) + ' - last ' + inr(c[c.length-1]);
}
wrap.addEventListener('mousemove', function(e){
  if (!L) return;
  var r = wrap.getBoundingClientRect(), px = e.clientX - r.left;
  var i = Math.max(0, Math.min(L.c.length - 1, Math.round((px - PL) / L.iw * (L.c.length - 1))));
  var x = L.X(i), y = L.Y(L.c[i]);
  cross.style.display = 'block'; cross.style.left = x.toFixed(1) + 'px';
  cross.style.height = (H - VB + 6) + 'px';
  dot.style.display = 'block'; dot.style.left = (x - 5).toFixed(1) + 'px'; dot.style.top = (y - 5).toFixed(1) + 'px';
  tip.style.display = 'block';
  tip.innerHTML = '<b>' + fmtD(L.d[i]) + '</b><span class="px-tc">' + inr(L.c[i]) + '</span><span class="px-tv">vol ' + fmtV(L.v[i]) + '</span>';
  var tw = tip.offsetWidth, left = x + 14;
  if (left + tw > L.W - 2) left = x - tw - 14;
  tip.style.left = Math.max(2, left).toFixed(1) + 'px';
});
wrap.addEventListener('mouseleave', function(){
  tip.style.display = 'none'; cross.style.display = 'none'; dot.style.display = 'none';
});
var chips = document.querySelectorAll('.px-ranges button');
chips.forEach(function(b){
  b.addEventListener('click', function(){
    chips.forEach(function(x2){ x2.classList.remove('on'); });
    b.classList.add('on'); R = +b.getAttribute('data-r'); draw();
  });
});
var rt; new ResizeObserver(function(){ clearTimeout(rt); rt = setTimeout(draw, 120); }).observe(wrap);
draw();
"""


def render_price(df, symbol: str) -> None:
    """Daily-close gradient area chart + volume bars, crosshair tooltip, range chips."""
    data = {
        "d": [d.strftime("%Y-%m-%d") for d in df.index],
        "c": [round(float(x), 2) for x in df["close"]],
        "v": [int(x or 0) for x in df["volume"]],
    }
    body = ('<div class="surf px-card">'
            '<div class="px-head"><span class="px-chip">' + _rail_icon("activity", 17) + '</span>'
            '<div class="px-title"><b>__SYM__ · daily close</b><small id="pxsub"></small></div>'
            '<div class="px-ranges"><button data-r="21">1M</button><button data-r="63">3M</button>'
            '<button data-r="126">6M</button><button data-r="0" class="on">All</button></div></div>'
            '<div class="px-wrap" id="pxwrap"><div id="px-cross"></div><div id="px-dot"></div>'
            '<div id="px-tip"></div></div></div>'
            '<script id="px-data" type="application/json">__DATA__</script>')
    body = body.replace("__SYM__", str(symbol)).replace("__DATA__", json.dumps(data))
    render(body, height=352, css=_PX_CSS, script=_PX_JS)


# ------------------------------------------------------------------ sentiment chart

_SN_CSS = """
.sn-card{ padding:14px 16px 10px; }
.sn-head{ display:flex; align-items:center; gap:10px; margin-bottom:10px; }
.sn-chip{ width:34px; height:34px; border-radius:10px; background:var(--tealbg); color:var(--teal-ink);
  display:inline-flex; align-items:center; justify-content:center; flex:none; }
.sn-title{ flex:1; min-width:0; }
.sn-title b{ font-size:15px; font-weight:800; letter-spacing:-.01em; color:var(--text); display:block; }
.sn-title small{ font-size:11.5px; color:var(--muted); font-weight:600; display:block;
  white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.sn-wrap{ position:relative; cursor:crosshair; }
.sn-wrap svg{ display:block; }
.sn-grid{ stroke:var(--line); stroke-width:1; stroke-dasharray:3 4; }
.sn-zero{ stroke:var(--line2); stroke-width:1.4; }
.sn-yt{ font:600 10px var(--ui); fill:var(--muted); }
.sn-pos{ fill:var(--pos); animation:snPop .5s var(--spring) both; }
.sn-neg{ fill:var(--neg); animation:snPop .5s var(--spring) both; }
.sn-mut{ fill:#c3cede; animation:snPop .5s var(--spring) both; }
@keyframes snPop{ from{ opacity:0; } }
.sn-ma{ stroke:var(--teal); stroke-width:2; fill:none; stroke-linecap:round;
  stroke-dasharray:1; stroke-dashoffset:1; animation:snDraw 1.4s var(--ease) .2s forwards;
  filter:drop-shadow(0 2px 4px rgba(14,168,145,.35)); }
@keyframes snDraw{ to{ stroke-dashoffset:0; } }
#sn-cross{ display:none; position:absolute; top:6px; width:1.5px; background:rgba(13,27,51,.25);
  pointer-events:none; }
#sn-dot{ display:none; position:absolute; width:10px; height:10px; border-radius:50%;
  border:2.5px solid var(--teal); background:#fff; box-shadow:0 1px 4px rgba(13,27,51,.3); pointer-events:none; }
#sn-tip{ display:none; position:absolute; top:6px; background:rgba(13,27,51,.93); color:#fff;
  border-radius:10px; padding:7px 10px; font:600 11px/1.5 var(--ui); pointer-events:none; z-index:5;
  min-width:120px; box-shadow:var(--sh2); }
#sn-tip b{ display:block; font-size:10.5px; opacity:.75; font-weight:700; }
.sn-tc{ display:block; font-size:13px; font-weight:800; }
.sn-tv{ display:block; font-size:10.5px; opacity:.7; }
"""

_SN_JS = """
var J = JSON.parse(document.getElementById('sn-data').textContent);
var wrap = document.getElementById('snwrap'), tip = document.getElementById('sn-tip'),
    cross = document.getElementById('sn-cross'), dot = document.getElementById('sn-dot'),
    sub = document.getElementById('snsub');
var H = 244, PT = 10, PR = 42, PL = 6, PB = 16, L = null;
function fmtD(iso){ return new Date(iso + 'T00:00:00').toLocaleDateString('en-IN', {day:'numeric', month:'short', year:'2-digit'}); }
function sTxt(s){ return (s > 0 ? '+' : '') + s.toFixed(2); }
function draw(){
  var n = J.s.length; if (!n) return;
  var W = wrap.clientWidth; if (W < 60) return;
  var iw = W - PR - PL, ih = H - PT - PB;
  function Y(s){ return PT + ih * (1 - (s + 1) / 2); }
  function X(i){ return PL + iw * ((i + 0.5) / n); }
  var grid = '';
  [-1, -0.5, 0, 0.5, 1].forEach(function(s2){
    grid += '<line x1="' + PL + '" y1="' + Y(s2).toFixed(1) + '" x2="' + (W - PR) + '" y2="' + Y(s2).toFixed(1)
         + '" class="' + (s2 === 0 ? 'sn-zero' : 'sn-grid') + '"/>'
         + '<text x="' + (W - PR + 7) + '" y="' + (Y(s2) + 3.5).toFixed(1) + '" class="sn-yt">'
         + (s2 > 0 ? '+' + s2 : s2) + '</text>';
  });
  var bw = Math.max(2, Math.min(14, iw / n / 1.7)), bars = '';
  var ma = '', run = 0, cnt = 0, win = Math.min(7, n);
  for (var i = 0; i < n; i++){
    var y0 = Y(0), y1 = Y(J.s[i]);
    var cls = J.s[i] > 0.05 ? 'sn-pos' : (J.s[i] < -0.05 ? 'sn-neg' : 'sn-mut');
    bars += '<rect x="' + (X(i) - bw/2).toFixed(1) + '" y="' + Math.min(y0, y1).toFixed(1)
         + '" width="' + bw.toFixed(1) + '" height="' + Math.max(1.5, Math.abs(y1 - y0)).toFixed(1)
         + '" rx="' + Math.min(3, bw/2).toFixed(1) + '" class="' + cls + '" style="animation-delay:' + (i * 16) + 'ms"/>';
    run += J.s[i]; cnt++;
    if (cnt >= win){ ma += (ma ? 'L' : 'M') + X(i - Math.floor((win - 1) / 2)).toFixed(1) + ',' + Y(run / cnt).toFixed(1); }
  }
  var svg = '<svg id="snsvg" width="' + W + '" height="' + H + '" viewBox="0 0 ' + W + ' ' + H + '">'
    + grid + bars + '<path d="' + ma + '" class="sn-ma" pathLength="1"/></svg>';
  var old = document.getElementById('snsvg'); if (old) old.remove();
  wrap.insertAdjacentHTML('beforeend', svg);
  L = {n: n, iw: iw, X: X, Y: Y, W: W};
  var tot = 0; for (var t = 0; t < n; t++) tot += J.s[t];
  var hn = 0; for (var h = 0; h < n; h++) hn += J.n[h];
  sub.textContent = n + ' news days - avg ' + sTxt(tot / n) + ' - ' + hn + ' headlines';
}
wrap.addEventListener('mousemove', function(e){
  if (!L) return;
  var r = wrap.getBoundingClientRect(), px = e.clientX - r.left;
  var i = Math.max(0, Math.min(L.n - 1, Math.floor((px - PL) / L.iw * L.n)));
  var x = L.X(i), y = L.Y(J.s[i]);
  cross.style.display = 'block'; cross.style.left = x.toFixed(1) + 'px'; cross.style.height = (H - PB + 4) + 'px';
  dot.style.display = 'block'; dot.style.left = (x - 5).toFixed(1) + 'px'; dot.style.top = (y - 5).toFixed(1) + 'px';
  tip.style.display = 'block';
  tip.innerHTML = '<b>' + fmtD(J.d[i]) + '</b><span class="sn-tc">' + sTxt(J.s[i]) + '</span>'
    + '<span class="sn-tv">' + J.n[i] + ' headline' + (J.n[i] === 1 ? '' : 's') + '</span>';
  var tw = tip.offsetWidth, left = x + 14;
  if (left + tw > L.W - 2) left = x - tw - 14;
  tip.style.left = Math.max(2, left).toFixed(1) + 'px';
});
wrap.addEventListener('mouseleave', function(){
  tip.style.display = 'none'; cross.style.display = 'none'; dot.style.display = 'none';
});
var rt; new ResizeObserver(function(){ clearTimeout(rt); rt = setTimeout(draw, 120); }).observe(wrap);
draw();
"""


def render_sentiment(df, symbol: str) -> None:
    """Daily news-sentiment bars in [-1, 1] (green up / red down) + 7-day moving average."""
    data = {
        "d": [d.strftime("%Y-%m-%d") for d in df.index],
        "s": [round(float(x), 3) for x in df["score"]],
        "n": [int(x or 0) for x in df["n"]],
    }
    body = ('<div class="surf sn-card">'
            '<div class="sn-head"><span class="sn-chip">' + _rail_icon("message", 17) + '</span>'
            '<div class="sn-title"><b>__SYM__ · news sentiment per day</b>'
            '<small id="snsub"></small></div></div>'
            '<div class="sn-wrap" id="snwrap"><div id="sn-cross"></div><div id="sn-dot"></div>'
            '<div id="sn-tip"></div></div></div>'
            '<script id="sn-data" type="application/json">__DATA__</script>')
    body = body.replace("__SYM__", str(symbol)).replace("__DATA__", json.dumps(data))
    render(body, height=350, css=_SN_CSS, script=_SN_JS)
