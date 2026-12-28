"""Custom top tab bar for Stock AI Chat.

Replaces the native stTabs tab strip with a fully custom iframe-rendered bar:
brand block on the left, two pill tab buttons with icons, and a live context
chip on the right that swaps with the active tab.

How it stays safe (same pattern as the sidebar rail): the native stTabs buttons
stay in the parent DOM and remain the real state owner - this bar only proxies
clicks to them and mirrors their aria-selected state on a 300ms poll. The
native strip is hidden via a `body.mkt-tabs-ready` class that ONLY this bar's
JS adds, so if the iframe ever fails to run, the native tabs are still there.
"""
from .theme import _rail_icon, render

_CSS = """
.tb-bar{ display:flex; align-items:center; gap:14px; padding:9px 12px; }
.tb-brand{ display:flex; align-items:center; gap:10px; margin-right:auto; min-width:0; }
.tb-logo{ width:36px; height:36px; flex:none; border-radius:11px; background:var(--ink); color:#fff;
  display:inline-flex; align-items:center; justify-content:center;
  box-shadow:0 6px 14px -6px rgba(15,87,194,.6); }
.tb-tt b{ font-size:14.5px; font-weight:800; letter-spacing:-.01em; color:var(--text); display:block; line-height:1.1; }
.tb-tt small{ font-size:10.5px; color:var(--muted); font-weight:600; white-space:nowrap; }
.tb-tabs{ display:flex; gap:5px; background:#eef2f9; border:1px solid var(--line); border-radius:999px; padding:4px; }
.tb-b{ display:inline-flex; align-items:center; gap:7px; border:0; background:transparent;
  font:700 12.5px/1 var(--ui); color:var(--muted); padding:8px 16px; border-radius:999px;
  cursor:pointer; transition:color .25s, background .25s, box-shadow .3s, transform .25s var(--spring); }
.tb-b:hover{ color:var(--ink); transform:translateY(-1px); }
.tb-b.on{ background:linear-gradient(135deg, var(--ink), var(--ink2)); color:#fff;
  box-shadow:0 6px 16px -7px rgba(15,87,194,.65); }
.tb-b.on svg{ animation:tbIn .5s var(--spring) both; }
@keyframes tbIn{ from{ transform:scale(.4); opacity:0; } }
.tb-side{ display:flex; align-items:center; gap:7px; flex:none; }
.tb-pill{ display:inline-flex; align-items:center; gap:6px; font:700 11px/1 var(--ui); color:var(--teal-ink);
  background:var(--tealbg); border:1px solid rgba(14,168,145,.25); padding:7px 11px; border-radius:999px; }
.tb-pill::before{ content:''; width:6px; height:6px; border-radius:50%; background:var(--teal);
  animation:tbBlink 2.2s ease-in-out infinite; }
@keyframes tbBlink{ 0%,100%{ opacity:1; } 50%{ opacity:.35; } }
@media (max-width:640px){ .tb-tt small, .tb-side{ display:none; } .tb-b{ padding:8px 12px; } .tb-b span{ display:none; } .tb-b{ gap:0; } }
"""

_JS = """
(function(){
var D = window.parent.document;
/* Streamlit 1.69 tabs are react-aria: buttons carry role=tab (NO data-baseweb). */
function nat(){ return D.querySelectorAll('[data-testid="stTabs"] [role="tab"]'); }
var bs = [document.getElementById('tb-chat'), document.getElementById('tb-ana')];
var ctx = document.getElementById('tb-ctx');
var ctxs = ['Live + ingested · one smart chat', 'Your wishlist · performance + weekly screen'];
function setA(i){
  bs.forEach(function(b, j){ if (b) b.classList.toggle('on', i === j); });
  if (ctx && ctxs[i]) ctx.textContent = ctxs[i];
}
function press(t){
  ['pointerdown', 'pointerup'].forEach(function(ev){
    try{ t.dispatchEvent(new PointerEvent(ev, {bubbles: true, cancelable: true})); }
    catch(e){ try{ t.dispatchEvent(new MouseEvent(ev, {bubbles: true, cancelable: true})); }catch(e2){} }
  });
  t.click();
}
bs.forEach(function(b, i){
  if (b) b.addEventListener('click', function(){
    var t = nat();
    if (t && t[i]) press(t[i]);
    setA(i);
  });
});
setInterval(function(){
  var t = nat();
  for (var i = 0; i < t.length && i < 2; i++){
    if (t[i].getAttribute('aria-selected') === 'true'){ setA(i); break; }
  }
}, 300);
setA(0);
/* hide the native strip only AFTER the custom bar is alive AND the native [role=tab]
   buttons were actually found; until then native tabs stay as the visible fallback. */
var tries = 0;
(function wait(){
  if (nat().length >= 2){ D.body.classList.add('mkt-tabs-ready'); return; }
  if (++tries < 40) setTimeout(wait, 250);
})();
})();
"""


def render_tabbar():
    """Draw the custom tab bar above the native (now hidden) stTabs strip."""
    body = ('<div class="surf tb-bar">'
            '<div class="tb-brand"><span class="tb-logo">' + _rail_icon("bot", 19) + '</span>'
            '<div class="tb-tt"><b>Stock AI</b><small>portfolio analyst · NSE</small></div></div>'
            '<div class="tb-tabs">'
            '<button id="tb-chat" class="tb-b on">' + _rail_icon("message", 15) + '<span>AI Chat</span></button>'
            '<button id="tb-ana" class="tb-b">' + _rail_icon("activity", 15) + '<span>Stocks</span></button>'
            '</div>'
            '<div class="tb-side"><span class="tb-pill" id="tb-ctx">Live + ingested · one smart chat</span></div>'
            '</div>')
    render(body, height=62, css=_CSS, script=_JS)
