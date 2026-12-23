"""The pipeline designer canvas - the heart of Medallion Architecture Studio.

Architecture (proven in the Ontology Manager app, adapted to pipeline semantics):
  * one components.html iframe holds the whole editor; the design snapshot is
    embedded as `const DATA = __PAYLOAD__;` so iframe state survives reruns;
  * edits sync back through a hidden st.text_area on the PARENT page: the
    same-origin iframe sets the value with the native-setter React trick,
    fires input, blurs to commit, then clicks the hidden sync button;
  * the canvas doc is cached per session and rebuilt only when the design
    changed OUTSIDE the canvas (the app raises designer_from_canvas), so
    applying a canvas sync never remounts the iframe and flickers;
  * camera (zoom + pan) persists on window.parent.__mas_cam across reruns,
    frame height on window.parent.__mas_h.

Canvas semantics (differs from the Ontology Manager graph):
  * LAYERS are ordered swimlane bands (dashed, tinted with the layer colour);
    drag a node into another band to re-home it; the toolbar can add layers;
  * NODES are sources / sub-layers / reports - each carries a PURPOSE from the
    closed design.PURPOSES catalogue and an optional load type;
  * WIRES are flow edges and form a DAG: one node may branch to many and merge
    from many; the canvas refuses self-links, duplicates and cycles;
  * LINEAGE mode dims everything upstream+downstream of the selected node;
  * run states (idle / running / done / error + rows) arrive in the payload and
    paint badges on the nodes.
"""
import json
import streamlit as st
import streamlit.components.v1 as components

from .icons import icon_svg
from .theme import BASE_CSS, BASE_JS

CANVAS_CSS = r"""
html,body{ background:#faf7f0; overflow:hidden; }
body{ font-family:var(--ui); }
#cv{ position:absolute; inset:0; overflow:hidden; cursor:grab;
  background:radial-gradient(circle, rgba(90,70,50,.14) 1.1px, transparent 1.3px);
  background-size:26px 26px; }
#cv.panning{ cursor:grabbing; }
#cv.wiring{ cursor:crosshair; }
#inner{ position:absolute; left:0; top:0; transform-origin:0 0; }
#inner.anim{ transition:transform .42s cubic-bezier(.2,.8,.2,1); }
#world{ position:relative; }
#groups{ position:absolute; inset:0; }
#edges{ position:absolute; inset:0; width:100%; height:100%; overflow:visible; pointer-events:none; }
#edges .fehit{ pointer-events:stroke; }

/* ---- layer bands ---- */
.lband{ position:absolute; border-radius:18px; border:1.6px dashed; transition:box-shadow .3s, border-color .3s; pointer-events:none; }
.lband .lbhead{ position:absolute; top:-30px; left:18px; display:flex; align-items:center; gap:8px;
  padding:4px 12px 4px 8px; border-radius:999px; background:var(--surface); border:1px solid var(--line);
  box-shadow:var(--sh); cursor:pointer; white-space:nowrap; z-index:3; pointer-events:auto; }
.lband .lbhead b{ font-size:12.5px; font-weight:750; letter-spacing:-.01em; }
.lband .lbhead small{ font-size:11px; color:var(--muted); font-weight:600; }
.lband .lbhead .lbchip{ width:14px; height:14px; border-radius:5px; flex:none; }
.lband .lbhead:hover{ transform:translateX(2px); }
.lband.sel{ border-color:currentColor; box-shadow:0 18px 40px -18px rgba(43,38,32,.35); }
.lband .lbempty{ position:absolute; inset:52px 26px 22px; border-radius:12px; border:1.5px dashed var(--line2);
  display:flex; align-items:center; justify-content:center; color:var(--muted); font-size:12px; font-weight:600;
  pointer-events:none; }

/* ---- nodes ---- */
.fnode{ position:absolute; width:220px; background:var(--surface); border:1px solid var(--line2);
  border-radius:14px; box-shadow:var(--sh); cursor:grab; transition:box-shadow .3s, border-color .3s, transform .3s var(--spring); }
.fnode:hover{ transform:translateY(-2px); box-shadow:var(--sh2); }
.fnode.pop{ animation:popIn .5s var(--spring) both; }
.fnode.flash{ animation:nodeflash 1.1s var(--ease) both; }
@keyframes nodeflash{ 0%,60%{ box-shadow:0 0 0 6px rgba(13,148,136,.25), var(--sh2) } 100%{ box-shadow:var(--sh) } }
.fnhead{ display:flex; align-items:center; gap:8px; padding:8px 10px; border-radius:13px 13px 0 0; color:#fff; }
.fnhead .fi{ width:22px; height:22px; flex:none; background:rgba(255,255,255,.2); border-radius:7px;
  display:flex; align-items:center; justify-content:center; }
.fnhead .fi svg{ width:13px; height:13px; display:block; }
.fnhead b{ font-size:12.8px; font-weight:750; letter-spacing:-.01em; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; flex:1; }
.fnbody{ padding:7px 10px 8px; }
.fnbody .fdesc{ font-size:11px; color:var(--muted); line-height:1.45; max-height:32px; overflow:hidden; }
.fnbody .fmeta{ display:flex; flex-wrap:wrap; gap:4px; margin-top:6px; }
.fchip{ font-size:10px; font-weight:700; padding:2px 8px; border-radius:999px; background:var(--surface2);
  border:1px solid var(--line); color:var(--ink2); }
.fchip.st-done{ background:#e4f2f0; color:var(--teal-ink); border-color:#bfe3de; }
.fchip.st-running{ background:#faf3dd; color:#9c7406; border-color:#ecd9a0; animation:stpulse 1.2s ease-in-out infinite; }
.fchip.st-error{ background:#fbe4e5; color:#a12b35; border-color:#f2c4c7; }
@keyframes stpulse{ 50%{ opacity:.55 } }
.frows{ font-variant-numeric:tabular-nums; }
/* ports */
.port{ position:absolute; width:13px; height:13px; border-radius:50%; border:2.5px solid #fff;
  box-shadow:0 0 0 1.5px rgba(43,38,32,.18); cursor:crosshair; transition:transform .25s var(--spring), background .2s; }
.port.in{ left:-7px; top:50%; margin-top:-7px; background:var(--silver); }
.port.out{ right:-7px; top:50%; margin-top:-7px; background:var(--ink); }
.port:hover, .port.drag{ transform:scale(1.6); background:var(--teal); }
/* selection + dimming */
.fnode.sel{ border-color:var(--ink); box-shadow:0 0 0 4px rgba(90,70,50,.16), var(--sh2); }
.fnode.dim{ opacity:.18; filter:saturate(.4); }
.lband.dim{ opacity:.22; }
#edges.dim .fe, #edges.dim .fehit{ opacity:.14; }

/* details mode widens nodes */
body.det .fnode{ width:320px; }
body.det .fnbody .fdesc{ max-height:none; white-space:normal; }

/* ---- edges ---- */
.fe{ fill:none; stroke:#cfc7b6; stroke-width:2.4; transition:stroke .25s; }
.fe.hot{ stroke:var(--teal); stroke-width:3.2; }
.fe.lineage{ stroke:var(--teal); stroke-width:3.4; }
#edges line, #edges path.tmp{ stroke:var(--teal); stroke-width:2.4; stroke-dasharray:7 5; }
.fdel{ position:absolute; width:19px; height:19px; border-radius:50%; background:#fff; border:1.5px solid var(--line2);
  color:var(--neg); font-size:11px; font-weight:800; line-height:16px; text-align:center; cursor:pointer;
  box-shadow:var(--sh); display:none; z-index:5; }
.fdel:hover{ background:var(--neg); color:#fff; border-color:var(--neg); transform:scale(1.15); }

/* ---- palette ---- */
#pal{ position:absolute; left:14px; top:14px; bottom:14px; width:198px; background:var(--surface);
  border:1px solid var(--line); border-radius:16px; box-shadow:var(--sh2); padding:12px 10px; z-index:20;
  overflow-y:auto; transition:transform .35s var(--ease), opacity .25s; }
#pal.hidden{ transform:translateX(-130%); opacity:0; pointer-events:none; }

/* ---- breadcrumb (layer focus mode) ---- */
#bread{ position:absolute; left:14px; top:14px; z-index:24; display:none; align-items:center; gap:10px;
  background:var(--surface); border:1px solid var(--line2); border-radius:13px; box-shadow:var(--sh2); padding:7px 12px; }
#bread button{ border:0; background:var(--ink); color:#fffdf8; border-radius:9px; height:28px; padding:0 12px;
  font-family:var(--ui); font-size:11px; font-weight:750; cursor:pointer; transition:transform .25s var(--spring), background .2s; }
#bread button:hover{ transform:translateY(-1px); background:var(--ink2); }
#bread .btitle{ font-size:13px; font-weight:800; letter-spacing:-.01em; }
#bread .bsub{ font-size:10.5px; color:var(--muted); font-weight:650; max-width:360px;
  white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.lband.focusmode{ border-width:2px; border-style:solid; box-shadow:var(--sh2); }
.lbdrill, .lbgear{ display:inline-flex; align-items:center; justify-content:center; width:21px; height:21px;
  border-radius:7px; border:1px solid rgba(0,0,0,.14); background:rgba(255,255,255,.78); cursor:pointer;
  font-size:11px; line-height:1; color:#2b2620; transition:transform .25s var(--spring), background .2s; flex:none; }
.lbdrill:hover, .lbgear:hover{ transform:scale(1.14); background:#fff; }

/* ---- sub-step cards (node focus) ---- */
.scard{ position:absolute; width:300px; background:var(--surface); border:1px solid var(--line2);
  border-radius:14px; box-shadow:var(--sh); z-index:5; cursor:pointer; transition:transform .25s var(--ease), box-shadow .25s; }
.scard:hover{ transform:translateY(-3px); box-shadow:var(--sh2); border-color:var(--ink2); }
.scard.sel{ border-color:var(--ink2); box-shadow:0 0 0 3px rgba(122,92,62,.16), var(--sh2); }
.scard.pop{ animation:popIn .4s var(--spring) both; }
.scard.sghost{ border-style:dashed; border-color:var(--line2); background:var(--surface2); color:var(--muted); }
.scard.sghost:hover{ border-color:var(--ink2); color:var(--ink2); }
.scard.sghost svg{ width:20px; height:20px; }
.schead{ display:flex; align-items:center; gap:8px; padding:9px 12px; border-radius:13px 13px 0 0; }
.schead b{ color:#fff; font-size:12.5px; font-weight:750; letter-spacing:-.01em; flex:1;
  white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.si{ flex:none; width:18px; height:18px; border-radius:6px; background:rgba(255,255,255,.24); color:#fff;
  font-size:10px; font-weight:800; display:inline-flex; align-items:center; justify-content:center; }
.scbody{ padding:10px 12px 12px; }
/* ADF-style activity picker (step drawer) */
#drawer .fdrow button#dpick{ width:100%; text-align:left; font-family:var(--ui); font-size:12.5px; font-weight:650;
  color:var(--text); background:var(--surface2); border:1px solid var(--line2); border-radius:10px;
  padding:9px 11px; cursor:pointer; transition:border-color .2s; }
#drawer .fdrow button#dpick:hover{ border-color:var(--ink2); }
#dpick .dchev{ float:right; color:var(--muted); font-size:10px; }
#apick{ margin:-2px 0 10px; border:1px solid var(--line2); border-radius:12px; background:var(--surface);
  max-height:290px; overflow:auto; box-shadow:var(--sh); }
.apg{ font-size:10px; font-weight:800; letter-spacing:.08em; text-transform:uppercase; color:var(--muted); padding:9px 11px 3px; }
.api{ padding:7px 11px; cursor:pointer; border-left:2px solid transparent; transition:background .15s, border-color .15s; }
.api:hover{ background:var(--surface2); border-left-color:var(--ink2); }
.api b{ display:block; font-size:12px; font-weight:700; color:var(--text); }
.api small{ display:block; font-size:10.5px; color:var(--muted); margin-top:1px; line-height:1.35; }
/* node header gear + step count */
.ngear{ flex:none; width:20px; height:20px; border-radius:6px; background:rgba(255,255,255,.22); cursor:pointer;
  display:inline-flex; align-items:center; justify-content:center; transition:transform .25s var(--spring), background .2s; }
.ngear:hover{ transform:scale(1.15); background:rgba(255,255,255,.4); }
.ngear svg{ width:11px; height:11px; }
.nsteps{ flex:none; min-width:16px; height:16px; padding:0 4px; border-radius:999px; background:rgba(255,255,255,.28);
  color:#fff; font-size:9.5px; font-weight:800; display:inline-flex; align-items:center; justify-content:center; }
/* upload dropzone */
.dz{ margin:10px 0 4px; border:1.5px dashed var(--line2); border-radius:12px; padding:14px 12px; text-align:center;
  cursor:pointer; transition:border-color .2s, background .2s; background:var(--surface2); }
.dz:hover, .dz.over{ border-color:var(--ink2); background:#f4ecdf; }
.dz b{ display:block; font-size:12.5px; font-weight:750; }
.dz small{ display:block; font-size:10.5px; color:var(--muted); margin-top:3px; font-weight:600; }
.dzfile{ margin-top:8px; display:inline-block; font-size:11px; font-weight:700; color:var(--ink2);
  background:#fff; border:1px solid var(--line2); border-radius:999px; padding:3px 10px; }
#pal .phead{ font-size:11px; font-weight:800; color:var(--muted); letter-spacing:.08em; padding:2px 6px 10px; }
.pchip{ display:flex; gap:10px; align-items:center; padding:9px 8px; border-radius:12px; cursor:grab;
  border:1px solid transparent; transition:background .2s, transform .25s var(--spring), border-color .2s; }
.pchip:hover{ background:var(--surface2); transform:translateX(3px); border-color:var(--line); }
.pchip:active{ transform:scale(.96); }
.pchip .pi{ width:34px; height:34px; border-radius:10px; flex:none; display:flex; align-items:center; justify-content:center; }
.pchip .pi svg{ width:17px; height:17px; }
.pchip b{ display:block; font-size:12.5px; font-weight:700; }
.pchip small{ display:block; font-size:10.5px; color:var(--muted); line-height:1.35; margin-top:1px; }

/* ---- toolbar ---- */
#mstools{ position:absolute; top:14px; right:14px; display:flex; gap:6px; z-index:22; flex-wrap:wrap; justify-content:flex-end; }
#mstools button, #expandbtn, #fitview{ display:inline-flex; align-items:center; gap:6px; }
.tbi{ display:inline-flex; flex:none; }
.tbi svg{ width:13px; height:13px; display:block; }
#mstools button, #zoomctrl button, #fitview, #expandbtn{
  height:34px; padding:0 12px; border-radius:11px; border:1px solid var(--line2); background:var(--surface);
  color:var(--ink); font-family:var(--ui); font-size:12px; font-weight:700; cursor:pointer;
  box-shadow:var(--sh); transition:transform .25s var(--spring), background .2s, border-color .2s, color .2s; }
#mstools button:hover, #zoomctrl button:hover, #fitview:hover, #expandbtn:hover{
  transform:translateY(-2px); border-color:var(--ink2); color:var(--ink2); background:#fff; }
#mstools button.on{ background:var(--ink); color:#fffdf8; border-color:var(--ink); }
#mstools input{ height:34px; border-radius:11px; border:1px solid var(--line2); background:var(--surface);
  font-family:var(--ui); font-size:12.5px; padding:0 10px; width:170px; color:var(--text); outline:none;
  box-shadow:var(--sh); transition:border-color .2s, width .3s var(--ease); }
#mstools input:focus{ border-color:var(--ink2); width:200px; }
#sres{ position:absolute; top:52px; right:14px; width:230px; background:var(--surface); border:1px solid var(--line2);
  border-radius:12px; box-shadow:var(--sh2); display:none; z-index:30; overflow:hidden; }
#sres .sr{ padding:9px 12px; font-size:12px; cursor:pointer; display:flex; gap:8px; align-items:center; }
#sres .sr b{ font-weight:700; }
#sres .sr small{ color:var(--muted); font-size:10.5px; }
#sres .sr:hover{ background:var(--surface2); }

/* ---- zoom + fit ---- */
#zoomctrl{ position:absolute; right:14px; bottom:14px; display:flex; gap:5px; align-items:center;
  background:var(--surface); border:1px solid var(--line2); border-radius:999px; padding:4px 6px;
  box-shadow:var(--sh2); z-index:22; }
#zoomctrl span{ font-size:11.5px; font-weight:750; color:var(--ink2); min-width:40px; text-align:center;
  font-variant-numeric:tabular-nums; }
#zoomctrl button{ height:28px; width:28px; padding:0; border:0; background:transparent; box-shadow:none; border-radius:8px; }
#fitview{ position:absolute; right:76px; bottom:14px; z-index:22; }

/* ---- drawer ---- */
#drawer{ position:absolute; top:14px; right:14px; bottom:14px; width:274px; background:var(--surface);
  border:1px solid var(--line2); border-radius:16px; box-shadow:var(--sh2); padding:14px; z-index:26;
  display:none; overflow-y:auto; animation:rise .35s var(--ease) both; }
body.fs #drawer{ width:320px; }
#drawer h4{ font-size:13px; font-weight:800; display:flex; align-items:center; gap:8px; margin-bottom:4px; }
#drawer h4 .dhc{ width:24px; height:24px; border-radius:8px; display:flex; align-items:center; justify-content:center; flex:none; }
#drawer h4 .dhc svg{ width:14px; height:14px; }
#drawer .dsub{ font-size:11px; color:var(--muted); margin-bottom:10px; }
.fdrow{ margin-bottom:9px; }
.fdrow label{ display:block; font-size:10.5px; font-weight:800; color:var(--muted); letter-spacing:.04em; margin-bottom:4px; }
.fdrow input[type=text], .fdrow select, .fdrow textarea{
  width:100%; border:1px solid var(--line2); border-radius:10px; background:#fff; font-family:var(--ui);
  font-size:12.5px; padding:8px 10px; color:var(--text); outline:none; transition:border-color .2s, box-shadow .2s; }
.fdrow input:focus, .fdrow select:focus, .fdrow textarea:focus{ border-color:var(--ink2); box-shadow:0 0 0 3px rgba(122,92,62,.12); }
.fdrow textarea{ resize:vertical; min-height:56px; line-height:1.5; }
.dbtns{ display:flex; gap:6px; flex-wrap:wrap; margin-top:4px; }
.dbtns button{ flex:1; min-width:70px; height:32px; border-radius:10px; border:1px solid var(--line2); background:#fff;
  font-family:var(--ui); font-size:11.5px; font-weight:700; color:var(--ink); cursor:pointer; transition:all .2s; }
.dbtns button:hover{ border-color:var(--ink2); transform:translateY(-1px); }
.dbtns button.danger{ color:var(--neg); border-color:#f2c4c7; }
.dbtns button.danger:hover{ background:var(--neg); color:#fff; border-color:var(--neg); }
.dbtns button.primary{ background:var(--ink); color:#fffdf8; border-color:var(--ink); }
.dbtns button.primary:hover{ background:var(--ink2); }
.dimp{ margin-top:10px; padding:9px 10px; border-radius:10px; background:var(--surface2); border:1px solid var(--line);
  font-size:11px; color:var(--ink2); display:none; }
.dimp b{ display:block; margin-bottom:4px; }
.dimp .ichips{ display:flex; flex-wrap:wrap; gap:4px; }
.dimp .ichips span{ background:#fff; border:1px solid var(--line2); border-radius:999px; padding:2px 8px; font-size:10px; font-weight:700; }
.crow{ display:flex; gap:5px; flex-wrap:wrap; }
.crow i{ width:26px; height:26px; border-radius:9px; cursor:pointer; border:2px solid transparent; transition:transform .2s var(--spring), border-color .2s; }
.crow i:hover{ transform:scale(1.15); }
.crow i.on{ border-color:var(--ink); }

/* ---- toast + fullscreen ---- */
#fctoast{ position:absolute; left:50%; bottom:56px; transform:translateX(-50%) translateY(14px); background:var(--ink);
  color:#fffdf8; font-size:12px; font-weight:700; padding:9px 16px; border-radius:999px; box-shadow:var(--sh2);
  opacity:0; pointer-events:none; transition:all .35s var(--ease); z-index:40; max-width:70%; white-space:nowrap;
  overflow:hidden; text-overflow:ellipsis; }
#fctoast.show{ opacity:1; transform:translateX(-50%) translateY(0); }
#expandbtn{ position:absolute; top:60px; right:14px; z-index:22; }
body.fs{ position:fixed !important; inset:0 !important; z-index:400; }
body.fs #pal{ top:64px; }
body.fs #mstools{ top:64px; }
@media (prefers-reduced-motion: reduce){ *{ animation:none !important; transition:none !important; } }
/* ---- metadata config form ---- */
.fsect{ font-size:10px; font-weight:800; letter-spacing:.09em; text-transform:uppercase; color:#66707e;
  margin:14px 0 4px; padding-bottom:6px; border-bottom:1px solid rgba(102,112,126,.18); }
.ffld{ margin:9px 0 2px; }
.ffld label{ display:block; font-size:11px; font-weight:700; color:#313e52; margin-bottom:4px; }
.fbtn{ width:100%; display:flex; align-items:center; justify-content:space-between; gap:8px;
  background:#fff; border:1px solid #d3dae4; border-radius:10px; padding:8px 11px;
  font-size:12px; font-weight:650; color:#1c2530; cursor:pointer; transition:border-color .15s; }
.fbtn:hover{ border-color:#46587a; }
.fchev{ font-size:10px; color:#66707e; }
.fopts{ margin-top:4px; background:#fff; border:1px solid #e4e9f0; border-radius:10px;
  box-shadow:0 10px 24px rgba(28,37,48,.12); overflow:hidden; max-height:190px; overflow-y:auto; position:relative; z-index:12; }
.fopt{ padding:8px 12px; font-size:12px; color:#313e52; cursor:pointer; }
.fopt:hover{ background:#eef2f8; }
.fopt.on{ background:#e6f4f2; color:#0d9488; font-weight:700; }
.fsw{ width:36px; height:20px; border-radius:999px; border:none; background:#d3dae4; position:relative;
  cursor:pointer; padding:0; transition:background .2s; flex:none; }
.fsw i{ position:absolute; top:2px; left:2px; width:16px; height:16px; border-radius:50%; background:#fff;
  box-shadow:0 1px 3px rgba(28,37,48,.25); transition:left .2s; }
.fsw.on{ background:#0d9488; }
.fsw.on i{ left:18px; }
input.ftxt, .ffld input[type="text"]{ width:100%; border:1px solid #d3dae4; border-radius:10px;
  padding:8px 11px; font-size:12px; color:#1c2530; background:#fff; }
.ffld small{ display:block; font-size:10px; color:#66707e; margin-top:3px; }
"""

CANVAS_BODY = """
<div id="pal" class="hidden"><div class="phead">ADD TO CANVAS</div></div>
<div id="cv">
  <div id="inner"><div id="world"><div id="groups"></div><svg id="edges"></svg></div></div>
  <div id="drawer"></div>
  <div id="fctoast"></div>
  <div id="bread" style="display:none"></div>
</div>
<div id="mstools">
  <button id="btnadd" title="Show or hide the add-elements palette"><span class="tbi">__I_PLUS__</span>Add</button>
  <button id="btnlayer" title="Add a new layer band after the last one"><span class="tbi">__I_LAYERS__</span>Layer</button>
  <button id="btnarrange" title="Arrange nodes into a clean grid: one column per layer, nodes stacked in flow order"><span class="tbi">__I_ARRANGE__</span>Arrange</button>
  <button id="btnundo" title="Undo (Ctrl+Z)"><span class="tbi">__I_UNDO__</span></button>
  <button id="btnredo" title="Redo (Ctrl+Y)"><span class="tbi">__I_REDO__</span></button>
  <button id="btnlin" title="Lineage mode: select a node to dim everything except its upstream and downstream path"><span class="tbi">__I_LINEAGE__</span>Lineage</button>
  <button id="btnflt" title="Clear lineage highlight" style="display:none"></button>
  <button id="btndet" title="Toggle full node details"><span class="tbi">__I_DETAILS__</span>Details</button>
  <input id="omsearch" placeholder="Find a node or layer&hellip;" title="Type a node or layer name - results open below, click one to jump to it">
</div>
<div id="sres"></div>
<button id="expandbtn" title="Open the designer fullscreen (Esc to close)"><span class="tbi">__I_EXPAND__</span>Full view</button>
<div id="zoomctrl" title="Zoom in / out (or ctrl + scroll on the canvas)"><button id="zoomout" title="Zoom out">&#8722;</button><span id="zoomval">100%</span><button id="zoomin" title="Zoom in">+</button></div>
<button id="fitview" title="Zoom to fit and center the design"><span class="tbi">__I_FIT__</span>Fit view</button>
"""


def _safe_js(value: str) -> str:
    """JSON-quote a string for JS embedding and defuse any closing-tag sequence."""
    return json.dumps(value).replace("</", "<\\/")


# icon substitutions for CANVAS_JS (JS-string quoted) and CANVAS_BODY (raw HTML)
_JS_ICONS = {"__I_SRC__": ("plug", "#ffffff"), "__I_SUB__": ("layers", "#ffffff"),
             "__I_REP__": ("bar", "#ffffff"), "__I_INFO__": ("info", "#ffffff"),
             "__I_PLUS__": ("plus", "#5a4632"), "__I_GEAR__": ("gear", "#ffffff"),
             "__I_GEAR_D__": ("gear", "#2b2620"), "__I_ARR_D__": ("arrow", "#2b2620")}
_BODY_ICONS = {"__I_PLUS__": ("plus", "#5a4632"), "__I_LAYERS__": ("layers", "#5a4632"),
               "__I_ARRANGE__": ("sliders", "#5a4632"), "__I_UNDO__": ("undo2", "#5a4632"),
               "__I_REDO__": ("redo2", "#5a4632"), "__I_LINEAGE__": ("branch", "#5a4632"),
               "__I_DETAILS__": ("eye", "#5a4632"), "__I_EXPAND__": ("expand", "#5a4632"),
               "__I_FIT__": ("fit", "#5a4632")}


def build_canvas_js(payload: dict) -> str:
    """CANVAS_JS with the payload and every icon placeholder substituted."""
    try:
        from design import FORMS as _FORMS
    except Exception:                                     # designer used standalone
        _FORMS = {}
    payload = dict(payload)
    payload.setdefault("forms", _FORMS)
    js = CANVAS_JS.replace("__PAYLOAD__", json.dumps(payload).replace("</", "<\\/"))
    for ph, (name, color) in _JS_ICONS.items():
        js = js.replace(ph, _safe_js(icon_svg(name, color)))
    return js


def build_canvas_body() -> str:
    """CANVAS_BODY with toolbar icon placeholders substituted (raw inline SVG)."""
    body = CANVAS_BODY
    for ph, (name, color) in _BODY_ICONS.items():
        body = body.replace(ph, icon_svg(name, color))
    return body


def designer_canvas(payload: dict, height: int = 680, rev=None):
    """Render the interactive designer. The generated HTML is CACHED per session and
    rebuilt only when the design changed OUTSIDE the canvas - app.py raises the
    designer_from_canvas flag while applying a canvas sync, and the canvas on
    screen already shows that change, so rebuilding would remount the iframe and
    flicker. A fresh page load rebuilds from the design, so nothing is lost."""
    from_canvas = st.session_state.pop("designer_from_canvas", False)
    doc = st.session_state.get("designer_canvas_doc")
    cached_rev = st.session_state.get("designer_doc_rev")
    if doc is None or (rev is not None and rev != cached_rev and not from_canvas):
        doc = ("<!doctype html><html><head><meta charset='utf-8'>"
               f"<style>{BASE_CSS}{CANVAS_CSS}</style></head><body>{build_canvas_body()}"
               f"<script>try{{{BASE_JS}\n{build_canvas_js(payload)}}}catch(err){{console.error(err)}}</script></body></html>")
        st.session_state.designer_canvas_doc = doc
    if rev is not None:
        st.session_state.designer_doc_rev = rev
    try:
        return st.iframe(doc, height=height, alt="Pipeline designer canvas")
    except (AttributeError, TypeError):
        try:
            return components.html(doc, height=height, scrolling=False)
        except (AttributeError, RuntimeError, NotImplementedError):
            st.iframe(doc, height=height, alt="Pipeline designer canvas")
            return None


def render_sync_anchor():
    """Hidden textarea + button the canvas writes into (keyed: .st-key-designer_sync)."""
    try:
        box = st.container(key="designer_sync")
    except TypeError:
        box = st.container()
    with box:
        st.text_area("designer sync", key="designer_sync_in", height=68, label_visibility="collapsed")
        st.button("designer sync", key="designer_sync_btn")


def parse_sync(raw):
    """Parse the textarea payload -> sync dict or None."""
    try:
        data = json.loads(raw or "")
        if (isinstance(data, dict) and isinstance(data.get("nodes"), list)
                and isinstance(data.get("edges"), list)
                and isinstance(data.get("layers"), list)):
            return data
    except Exception:
        pass
    return None


CANVAS_JS = r"""
/* ---------------- state ---------------- */
const DATA = __PAYLOAD__;
const state = { layers: JSON.parse(JSON.stringify(DATA.layers || [])),
  nodes: JSON.parse(JSON.stringify(DATA.nodes || [])),
  edges: JSON.parse(JSON.stringify(DATA.edges || [])),
  purposes: DATA.purposes || {}, loadTypes: DATA.loadTypes || ['full','append','merge','history'],
  zoom: 1, px: 40, py: 40, sel: null, selLayer: null, drawerFor: null, focus: null,
  details: false, lineage: false, HIST: [], hIdx: -1, tmp: null };

const cv = document.getElementById('cv');
const inner = document.getElementById('inner');
const world = document.getElementById('world');
const groups = document.getElementById('groups');
const edges = document.getElementById('edges');
const pal = document.getElementById('pal');
const drawer = document.getElementById('drawer');
const toastEl = document.getElementById('fctoast');
const MINZ = 0.3, MAXZ = 2.5;

const KINDS = {
  source: { label: 'Source', icon: __I_SRC__, color: '#7c7263', hint: 'external system feeding the pipeline' },
  sub:    { label: 'Sub-layer', icon: __I_SUB__, color: null, hint: 'one step inside a layer' },
  report: { label: 'Report', icon: __I_REP__, color: '#0d9488', hint: 'charts and dashboards' }
};
const LAYER_PAL = ['#c2884e','#8b99b0','#d9a521','#0d9488','#9d5bd2','#3a7bd5','#d97706','#d64550','#7c7263'];

function nodeById(id){ return state.nodes.find(function(n){ return n.id === id; }) || null; }
function layerById(id){ return state.layers.find(function(l){ return l.id === id; }) || null; }
function esc(s){ return String(s == null ? '' : s).replace(/[&<>"']/g, function(c){
  return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]; }); }

/* ---------------- camera ---------------- */
function getNW(){ return state.details ? 300 : 204; }
function getNH(n){ return n && n._h ? n._h : 64; }
function applyZoom(){
  inner.style.transform = 'translate(' + state.px + 'px,' + state.py + 'px) scale(' + state.zoom + ')';
  try { window.parent.__mas_cam = { zoom: state.zoom, px: state.px, py: state.py,
    w: cv.getBoundingClientRect().width, h: cv.getBoundingClientRect().height }; } catch(err){}
  const z = Math.round(state.zoom * 100);
  const zv = document.getElementById('zoomval'); if (zv) zv.textContent = z + '%';
}
function zoomAt(cx, cy, factor){
  const r = cv.getBoundingClientRect();
  const nx = Math.max(MINZ, Math.min(MAXZ, state.zoom * factor));
  const k = nx / state.zoom;
  state.px = cx - r.left - (cx - r.left - state.px) * k;
  state.py = cy - r.top - (cy - r.top - state.py) * k;
  state.zoom = nx; applyZoom();
}
function contentBBox(){
  if (state.focus && state.focus.type === 'node'){
    const fn = nodeById(state.focus.id);
    if (fn){
      const steps = fn.steps || [];
      const y1 = 40 + Math.max(0, steps.length - 1) * 128 + 100;
      return { x: 100, y: 0, w: 420, h: Math.max(300, y1 + 60) };
    }
  }
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  state.layers.forEach(function(l){ if (l._bb){ x0 = Math.min(x0, l._bb.x); y0 = Math.min(y0, l._bb.y);
    x1 = Math.max(x1, l._bb.x + l._bb.w); y1 = Math.max(y1, l._bb.y + l._bb.h); } });
  if (x0 === Infinity){ x0 = 0; y0 = 0; x1 = 400; y1 = 300; }
  return { x: x0, y: y0, w: x1 - x0, h: y1 - y0 };
}
function fitview(){
  const b = contentBBox(); const r = cv.getBoundingClientRect();
  if (!r.width) return;
  const z = Math.max(MINZ, Math.min(1.1, Math.min((r.width - 60) / b.w, (r.height - 80) / b.h)));
  state.zoom = z; state.px = (r.width - b.w * z) / 2 - b.x * z; state.py = (r.height - b.h * z) / 2 - b.y * z;
  applyZoom();
}
function initCamera(){
  try {
    const cam = window.parent.__mas_cam; const r = cv.getBoundingClientRect();
    if (cam && Math.abs(cam.w - r.width) < 48 && Math.abs(cam.h - r.height) < 48 && r.width > 10){
      state.zoom = cam.zoom; state.px = cam.px; state.py = cam.py; applyZoom(); return; }
  } catch(err){}
  fitview();
  setTimeout(fitview, 250); setTimeout(fitview, 800); setTimeout(fitview, 1600);
}

/* ---------------- bands ---------------- */
function computeBands(){
  const NW = getNW();
  state.layers.forEach(function(l){
    const mem = state.nodes.filter(function(n){ return n.layer === l.id; });
    if (mem.length){
      let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
      mem.forEach(function(n){ x0 = Math.min(x0, n.x); y0 = Math.min(y0, n.y);
        x1 = Math.max(x1, n.x + NW); y1 = Math.max(y1, n.y + getNH(n)); });
      l._bb = { x: x0 - 26, y: y0 - 50, w: (x1 - x0) + 52, h: (y1 - y0) + 72, anchor: x0 - 26 };
    } else {
      const anchor = 40 + state.layers.indexOf(l) * 300;
      l._bb = { x: anchor, y: 40, w: NW + 52, h: 160, anchor: anchor, empty: true };
    }
  });
  /* keep layer order = band x order (reorder ops move anchors) - only outside focus mode */
  if (!state.focus) state.layers.sort(function(a, b){ return a._bb.anchor - b._bb.anchor; });
}

/* ---------------- render ---------------- */
function renderAll(){
  computeBands();
  /* bands */
  groups.innerHTML = '';
  state.layers.forEach(function(l){
    if (state.focus && (state.focus.type !== 'layer' || l.id !== state.focus.id)) return;
    const d = document.createElement('div');
    d.className = 'lband' + (state.focus && state.focus.type === 'layer' && state.focus.id === l.id ? ' focusmode' : '') + (state.selLayer === l.id ? ' sel' : '');
    d.dataset.id = l.id;
    d.style.cssText = 'left:' + l._bb.x + 'px;top:' + l._bb.y + 'px;width:' + l._bb.w + 'px;height:' +
      l._bb.h + 'px;background:' + l.color + '10;border-color:' + l.color + '77;color:' + l.color +
      (isDim(l.id, null) ? ';opacity:.22' : '');
    const mem = state.nodes.filter(function(n){ return n.layer === l.id; }).length;
    d.innerHTML = '<div class="lbhead" data-id="' + l.id + '"><span class="lbchip" style="background:' +
      l.color + '"></span><b>' + esc(l.name) + '</b><small>' + mem + (mem === 1 ? ' node' : ' nodes') + '</small>' +
      '<span class="lbgear" title="Layer settings">' + __I_GEAR_D__ + '</span>' +
      '<span class="lbdrill" title="Open this layer">' + __I_ARR_D__ + '</span></div>' +
      (l._bb.empty ? '<div class="lbempty">empty layer - drop a node here or use the drawer</div>' : '');
    groups.appendChild(d);
  });
  /* nodes - hidden entirely in node focus: only that node's sub-steps show */
  world.querySelectorAll('.fnode').forEach(function(e){ e.remove(); });
  const __shown = state.focus && state.focus.type === 'node' ? [] :
    (focusLayerId() ? focusNodes() : state.nodes);
  __shown.forEach(function(n, idx){
    const k = KINDS[n.kind] || KINDS.sub;
    const col = n.kind === 'sub' ? (layerById(n.layer) || {}).color || '#7c7263' : k.color;
    const pur = state.purposes[n.purpose] || {};
    const el = document.createElement('div');
    el.className = 'fnode' + (state.sel === n.id ? ' sel' : '') + (isDim(n.layer, n.id) ? ' dim' : '') +
      (n._new ? ' pop' : '');
    el.dataset.id = n.id;
    el.style.left = n.x + 'px'; el.style.top = n.y + 'px';
    const icon = (KINDS[n.kind] || KINDS.sub).icon || '';
    let meta = '<span class="fchip" style="color:' + col + '">' + esc(pur.label || n.purpose) + '</span>';
    if (n.config && n.config.load) meta += '<span class="fchip">' + esc(n.config.load) + ' load</span>';
    if (n.config && n.config.sourceName) meta += '<span class="fchip">' + esc(n.config.sourceName) + '</span>';
    if (n.steps && n.steps.length) meta += '<span class="fchip">' + n.steps.length + (n.steps.length === 1 ? ' step' : ' steps') + '</span>';
    if (n.status === 'done') meta += '<span class="fchip st-done">\u2713 done</span>';
    if (n.status === 'running') meta += '<span class="fchip st-running">running</span>';
    if (n.status === 'error') meta += '<span class="fchip st-error">error</span>';
    if (n.rows != null && (n.status === 'done' || n.status === 'error'))
      meta += '<span class="fchip frows">' + n.rows.toLocaleString() + ' rows</span>';
    el.innerHTML = '<div class="fnhead" style="background:' + col + '"><span class="fi">' + icon +
      '</span><b title="' + esc(n.name) + '">' + esc(n.name) + '</b>' +
      ((n.steps && n.steps.length) ? '<span class="nsteps">' + n.steps.length + '</span>' : '') +
      '<span class="ngear" title="Node settings">' + __I_GEAR__ + '</span></div><div class="fnbody">' +
      (n.desc ? '<div class="fdesc">' + esc(n.desc) + '</div>' : '') +
      '<div class="fmeta">' + meta + '</div></div>' +
      '<span class="port in" title="data flows in here"></span>' +
      '<span class="port out" title="drag to another node to connect the flow"></span>';
    world.appendChild(el);
    setTimeout(function(){ n._h = el.offsetHeight || 64; }, 0);
    n._new = false;
  });
  /* sub-steps (node focus): ADF-style activities inside the focused node */
  world.querySelectorAll('.scard').forEach(function(e){ e.remove(); });
  if (state.focus && state.focus.type === 'node'){
    const fn = nodeById(state.focus.id);
    if (fn){
      (fn.steps = fn.steps || []).forEach(function(s, i){
        s._x = 150; s._y = 40 + i * 128;
        const scol = (state.purposes[s.purpose] || {}).color || '#5a4632';
        const sp = state.purposes[s.purpose] || {};
        const el = document.createElement('div');
        el.className = 'scard' + (state.sel === s.id ? ' sel' : '') + (s._new ? ' pop' : '');
        el.dataset.id = s.id;
        el.style.left = s._x + 'px'; el.style.top = s._y + 'px';
        el.innerHTML = '<div class="schead" style="background:' + scol + '"><span class="si">' + (i + 1) +
          '</span><b>' + esc(s.name) + '</b></div><div class="scbody">' +
          (s.desc ? '<div class="fdesc">' + esc(s.desc) + '</div>' : '') +
          '<div class="fmeta"><span class="fchip" style="color:' + scol + '">' + esc(sp.label || s.purpose) + '</span>' +
          (s.config && s.config.file ? '<span class="fchip">' + esc(s.config.file) + '</span>' : '') + '</div></div>';
        el.addEventListener('pointerdown', function(ev){
          ev.stopPropagation();
          state.sel = s.id; s._new = false;
          stepDrawer(fn, s);
        });
        world.appendChild(el);
        s._new = false;
      });
      const ghost = document.createElement('div');
      ghost.className = 'scard sghost';
      ghost.style.left = '150px'; ghost.style.top = (40 + fn.steps.length * 128) + 'px';
      ghost.innerHTML = '<div class="scbody" style="text-align:center;padding:20px 0">' + __I_PLUS__ +
        '<div style="font-size:12.5px;font-weight:750;margin-top:6px">Add step</div>' +
        '<div style="font-size:10.5px;color:var(--muted);margin-top:2px">define what happens inside this node</div></div>';
      ghost.addEventListener('pointerdown', function(ev){ ev.stopPropagation(); addStep(fn); });
      world.appendChild(ghost);
    }
  }
  renderEdges();
  /* world size (for panning bounds) */
  const b = contentBBox();
  world.style.width = (b.w + 200) + 'px'; world.style.height = (b.h + 200) + 'px';
}

function isDim(layerId, nodeId){
  if (state._search && nodeId != null) return !matchSearch(nodeById(nodeId));
  if (state.lineage && state.sel && nodeId != null) return !state._linSet || state._linSet.indexOf(nodeId) < 0;
  return false;
}
function matchSearch(n){
  const q = (state._search || '').toLowerCase();
  if (!q) return true;
  if (('' + n.name).toLowerCase().indexOf(q) >= 0) return true;
  const l = layerById(n.layer); if (l && ('' + l.name).toLowerCase().indexOf(q) >= 0) return true;
  return false;
}

function renderEdges(){
  edges.innerHTML = '';
  const NW = getNW();
  if (state.focus && state.focus.type === 'node') return;
  state.edges.forEach(function(e){
    const a = nodeById(e.from), b = nodeById(e.to);
    if (!a || !b) return;
    const fid = focusLayerId();
    if (fid && (a.layer !== fid || b.layer !== fid)) return;
    const x1 = a.x + NW, y1 = a.y + getNH(a) / 2;
    const x2 = b.x, y2 = b.y + getNH(b) / 2;
    const mx = (x1 + x2) / 2;
    const dPath = 'M ' + x1 + ',' + y1 + ' C ' + mx + ',' + y1 + ' ' + mx + ',' + y2 + ' ' + x2 + ',' + y2;
    const inLin = state.lineage && state.sel && state._linEdges && state._linEdges.indexOf(e.from + '>' + e.to) >= 0;
    const dimAll = state._search || (state.lineage && state.sel);
    const cls = 'fe' + (inLin ? ' lineage' : '');
    const g = document.createElementNS('http://www.w3.org/2000/svg', 'g');
    g.innerHTML = '<path class="' + cls + '" d="' + dPath + '"' + (dimAll && !inLin ? ' opacity=".14"' : '') +
      '></path><path class="fehit" d="' + dPath + '" stroke="transparent" stroke-width="16" fill="none"></path>';
    edges.appendChild(g);
    const hit = g.querySelector('.fehit');
    hit.addEventListener('pointerdown', function(ev){ ev.stopPropagation(); edgeDrawer(e); });
  });
  if (state.tmp){
    const a = nodeById(state.tmp.from);
    if (a){
      const x1 = a.x + NW, y1 = a.y + getNH(a) / 2;
      const p = document.createElementNS('http://www.w3.org/2000/svg', 'path');
      p.setAttribute('class', 'tmp');
      p.setAttribute('d', 'M ' + x1 + ',' + y1 + ' L ' + state.tmp.x + ',' + state.tmp.y);
      edges.appendChild(p);
    }
  }
}

/* ---------------- history ---------------- */
function snapGraph(){
  const snap = JSON.stringify({ layers: state.layers, nodes: state.nodes, edges: state.edges });
  if (state.HIST[state.hIdx] === snap) return;
  state.HIST = state.HIST.slice(0, state.hIdx + 1);
  state.HIST.push(snap);
  if (state.HIST.length > 40) state.HIST.shift();
  state.hIdx = state.HIST.length - 1;
}
function restoreGraph(){
  const snap = JSON.parse(state.HIST[state.hIdx]);
  state.layers = snap.layers; state.nodes = snap.nodes; state.edges = snap.edges;
  state.nodes.forEach(function(n){ n._new = false; });
  renderAll();
}
function undo(){ if (state.hIdx > 0){ state.hIdx--; restoreGraph(); push(); toast('undone'); } }
function redo(){ if (state.hIdx < state.HIST.length - 1){ state.hIdx++; restoreGraph(); push(); toast('redone'); } }

/* ---------------- toast + commit ---------------- */
let toastT, syncT;
function toast(msg){
  toastEl.textContent = msg; toastEl.classList.add('show');
  clearTimeout(toastT); toastT = setTimeout(function(){ toastEl.classList.remove('show'); }, 2400);
}
function commit(msg){
  renderAll(); clearTimeout(syncT); syncT = setTimeout(push, 380);
  if (msg) toast(msg);
}
/* ---- shell action channel: sidebar + uploads + node steps reach python here ---- */
var shellQ = [];
function sendShell(evt){ shellQ.push(evt); flushShell(); }
function flushShell(){
  if (!shellQ.length) return;
  const body = JSON.stringify({ rev: Date.now(), events: shellQ }); shellQ = [];
  try {
    const P = window.parent, D = P.document;
    const ta = D.querySelector('.st-key-shell_sync textarea');
    if (ta){
      const set = Object.getOwnPropertyDescriptor(P.HTMLTextAreaElement.prototype, 'value').set;
      ta.focus({ preventScroll: true });
      set.call(ta, body);
      ta.dispatchEvent(new Event('input', { bubbles: true }));
      ta.blur();
      const btn = D.querySelector('.st-key-shell_sync button');
      if (btn) setTimeout(function(){ btn.click(); }, 80);
    }
  } catch(err){ console.warn('shell sync failed', err); }
}

function push(){
  const payload = { rev: Date.now(),
    layers: state.layers.map(function(l){ return { id: l.id, name: l.name, color: l.color, desc: l.desc || '',
      x: (l._bb ? l._bb.anchor : 0) }; }),
    nodes: state.nodes.map(function(n){ return { id: n.id, kind: n.kind, layer: n.layer, name: n.name,
      purpose: n.purpose, desc: n.desc || '', config: n.config || {}, x: n.x, y: n.y,
      steps: (n.steps || []).map(function(s){ return { id: s.id, name: s.name, purpose: s.purpose,
        desc: s.desc || '', config: s.config || {} }; }) }; }),
    edges: state.edges.map(function(e){ return { from: e.from, to: e.to }; }) };
  const body = JSON.stringify(payload);
  try {
    const P = window.parent, D = P.document;
    const ta = D.querySelector('.st-key-designer_sync textarea');
    if (ta){
      const set = Object.getOwnPropertyDescriptor(P.HTMLTextAreaElement.prototype, 'value').set;
      /* st.text_area is a deferred-commit widget: the value only reaches the backend
         on BLUR. Set it with the native setter, fire input so React picks it up,
         then blur to commit - and only afterwards click the sync button. */
      ta.focus({preventScroll: true});
      set.call(ta, body);
      ta.dispatchEvent(new Event('input', {bubbles: true}));
      ta.blur();
      const btn = D.querySelector('.st-key-designer_sync button');
      if (btn) setTimeout(function(){ btn.click(); }, 80);
    }
  } catch(err){ console.warn('designer sync via textarea failed', err); }
  try {
    window.parent.postMessage({isStreamlitMessage: true, type: 'streamlit:setComponentValue',
      value: body, dataType: 'json', format: 'json'}, '*');
  } catch(err){}
}

/* ---------------- DAG helpers ---------------- */
function wouldCycle(from, to){
  const out = {};
  state.edges.forEach(function(e){ (out[e.from] = out[e.from] || []).push(e.to); });
  if (to === from) return true;
  const stack = [to], seen = {};
  while (stack.length){
    const c = stack.pop();
    if (c === from) return true;
    if (seen[c]) continue; seen[c] = true;
    (out[c] || []).forEach(function(t){ stack.push(t); });
  }
  return false;
}
function reach(fromId, reverse){
  const m = {};
  state.edges.forEach(function(e){
    if (reverse){ (m[e.to] = m[e.to] || []).push(e.from); } else { (m[e.from] = m[e.from] || []).push(e.to); }
  });
  const seen = {}, stack = [fromId], order = [];
  while (stack.length){
    const c = stack.pop();
    (m[c] || []).forEach(function(t){ if (!seen[t]){ seen[t] = 1; stack.push(t); order.push(t); } });
  }
  return order;
}
function refreshLineage(){
  if (!state.lineage || !state.sel){ state._linSet = null; state._linEdges = null; renderAll(); return; }
  const down = reach(state.sel, false), up = reach(state.sel, true);
  const set = [state.sel].concat(down, up);
  const es = {};
  state.edges.forEach(function(e){ if (set.indexOf(e.from) >= 0 && set.indexOf(e.to) >= 0) es[e.from + '>' + e.to] = 1; });
  state._linSet = set; state._linEdges = Object.keys(es);
  renderAll();
}

/* ---------------- drawers ---------------- */
function closeDrawer(){ drawer.style.display = 'none'; state.drawerFor = null; }
function fld(label, k, val, ph){
  return '<div class="fdrow"><label>' + label + '</label><input type="text" data-k="' + k +
    '" value="' + esc(val) + '" placeholder="' + esc(ph || '') + '"></div>';
}
function farea(label, k, val){
  return '<div class="fdrow"><label>' + label + '</label><textarea data-k="' + k + '">' + esc(val) + '</textarea></div>';
}
function fsel(label, k, val, opts){
  let h = '<div class="fdrow"><label>' + label + '</label><select data-k="' + k + '">';
  opts.forEach(function(o){
    const v = typeof o === 'string' ? o : o.v, t = typeof o === 'string' ? o : o.t;
    h += '<option value="' + esc(v) + '"' + (v === val ? ' selected' : '') + '>' + esc(t) + '</option>';
  });
  return h + '</select></div>';
}

/* ---- metadata-driven config form (FORMS spec from design.py) ---- */
function fdef(purpose){ return (DATA.forms || {})[purpose] || { fields: [] }; }
function fdflt(purpose, k){
  const fs = fdef(purpose).fields;
  for (let i = 0; i < fs.length; i++) if (fs[i].k === k) return String(fs[i].def === undefined ? '' : fs[i].def);
  return '';
}
function fshow(f, purpose, cfg){
  if (!f.show_if) return true;
  return Object.keys(f.show_if).every(function(k){
    const v = (cfg[k] !== undefined && cfg[k] !== null) ? String(cfg[k]) : fdflt(purpose, k);
    return (f.show_if[k] || []).indexOf(v) >= 0;
  });
}
function formHtml(scope, purpose, cfg){
  const F = fdef(purpose);
  if (!F.fields.length) return '';
  let h = '<div class="fsect">' + esc(F.title || 'Settings') + ' settings</div>';
  F.fields.forEach(function(f){
    if (!fshow(f, purpose, cfg)) return;
    const v = (cfg[f.k] !== undefined && cfg[f.k] !== null) ? cfg[f.k] : f.def;
    h += '<div class="ffld"><label>' + esc(f.label) + '</label>';
    if (f.t === 'select'){
      h += '<button type="button" class="fbtn" data-fpick="' + scope + '|' + esc(f.k) + '">' + esc(String(v)) +
        '<span class="fchev">&#9662;</span></button><div class="fopts" data-fmenu="' + scope + '|' + esc(f.k) + '" style="display:none">' +
        (f.opts || []).map(function(o){
          return '<div class="fopt' + (String(o) === String(v) ? ' on' : '') + '" data-fo="' + esc(o) + '">' + esc(o) + '</div>';
        }).join('') + '</div>';
    } else if (f.t === 'toggle'){
      h += '<button type="button" class="fsw' + (v ? ' on' : '') + '" data-fsw="' + scope + '|' + esc(f.k) + '" aria-label="' + esc(f.label) + '"><i></i></button>';
    } else {
      h += '<input type="text" class="ftxt" data-ftxt="' + scope + '|' + esc(f.k) + '" value="' + esc(String(v === null || v === undefined ? '' : v)) + '">';
    }
    if (f.hint) h += '<small>' + esc(f.hint) + '</small>';
    h += '</div>';
  });
  return h;
}
function bindForm(scope, purpose, cfg, rerender){
  const F = fdef(purpose);
  F.fields.forEach(function(f){
    const key = scope + '|' + f.k;
    if (f.t === 'select'){
      const btn = drawer.querySelector('[data-fpick="' + key + '"]');
      const menu = drawer.querySelector('[data-fmenu="' + key + '"]');
      if (btn && menu){
        btn.addEventListener('click', function(ev){
          ev.stopPropagation();
          const wasOpen = menu.style.display !== 'none';
          drawer.querySelectorAll('.fopts').forEach(function(el){ el.style.display = 'none'; });
          menu.style.display = wasOpen ? 'none' : 'block';
        });
        menu.querySelectorAll('.fopt').forEach(function(opt){
          opt.addEventListener('click', function(ev){
            ev.stopPropagation();
            cfg[f.k] = opt.getAttribute('data-fo');
            commit('config: ' + f.label + ' = ' + cfg[f.k]);
            rerender();
          });
        });
      }
    } else if (f.t === 'toggle'){
      const sw = drawer.querySelector('[data-fsw="' + key + '"]');
      if (sw) sw.addEventListener('click', function(ev){
        ev.stopPropagation();
        cfg[f.k] = !cfg[f.k];
        commit('config: ' + f.label + ' = ' + (cfg[f.k] ? 'on' : 'off'));
        rerender();
      });
    } else {
      const inp = drawer.querySelector('[data-ftxt="' + key + '"]');
      if (inp){
        inp.addEventListener('input', function(){ cfg[f.k] = inp.value; });
        inp.addEventListener('change', function(){ commit('config: ' + f.label + ' updated'); });
      }
    }
  });
}
function renderNodeForm(n){
  const host = drawer.querySelector('#nform');
  if (!host) return;
  n.config = n.config || {};
  host.innerHTML = formHtml('n', n.purpose, n.config);
  bindForm('n', n.purpose, n.config, function(){ renderAll(); renderNodeForm(n); });
}
function renderStepForm(n, s){
  const host = drawer.querySelector('#sform');
  if (!host) return;
  s.config = s.config || {};
  host.innerHTML = formHtml('s', s.purpose, s.config);
  bindForm('s', s.purpose, s.config, function(){
    if (state.focus && state.focus.type === 'node') renderAll();
    renderStepForm(n, s);
  });
}

function nodeDrawer(n){
  state.drawerFor = { type: 'node', id: n.id }; state.selLayer = null;
  const k = KINDS[n.kind];
  const col = n.kind === 'sub' ? (layerById(n.layer) || {}).color || '#7c7263' : k.color;
  let h = '<h4><span class="dhc" style="background:' + col + '">' + (k.icon || '') + '</span>' +
    esc(k.label) + '</h4><div class="dsub">' + esc(n.name) + '</div>';
  h += fld('Name', 'name', n.name, 'e.g. Raw Trusted');
  h += fsel('Layer', 'layer', n.layer, state.layers.map(function(l){ return { v: l.id, t: l.name }; }));
  if (n.kind !== 'source')
    h += fsel('Purpose', 'purpose', n.purpose, Object.keys(state.purposes).map(function(p){
      return { v: p, t: state.purposes[p].label + ' \u2014 ' + state.purposes[p].hint }; }));
  h += farea('What it does', 'desc', n.desc || '');
  h += '<div id="nform"></div>';
  if (n.kind === 'source' || ['landing', 'raw', 'raw_trusted'].indexOf(n.purpose) >= 0)
    h += uploadZoneHtml(n, null);
  h += '<div class="dbtns"><button class="primary" id="dbtn_impact">Impact</button>' +
    '<button class="danger" id="dbtn_del">Delete</button><button id="dbtn_x">Close</button></div>';
  h += '<div class="dimp" id="dimp"></div>';
  drawer.innerHTML = h; drawer.style.display = 'block';
  renderNodeForm(n);
  bindUpload(drawer, n, null);
  drawer.querySelectorAll('[data-k]').forEach(function(inp){
    inp.addEventListener('change', function(){
      const key = inp.getAttribute('data-k');
      if (key in n){ n[key] = inp.value; }
      if (key === 'layer'){ autoGrid(); }
      if (key === 'purpose'){ renderNodeForm(n); }
      commit(key === 'name' ? 'renamed' : 'node updated');
    });
  });
  drawer.querySelector('#dbtn_x').addEventListener('click', closeDrawer);
  drawer.querySelector('#dbtn_del').addEventListener('click', function(){
    snapGraph();
    state.nodes = state.nodes.filter(function(x){ return x.id !== n.id; });
    state.edges = state.edges.filter(function(e){ return e.from !== n.id && e.to !== n.id; });
    closeDrawer(); state.sel = null;
    commit('node deleted - its wires were removed');
  });
  drawer.querySelector('#dbtn_impact').addEventListener('click', function(){
    const down = reach(n.id, false);
    const box = drawer.querySelector('#dimp');
    const names = down.map(function(id){ const t = nodeById(id); return t ? t.name : id; });
    box.style.display = 'block';
    box.innerHTML = '<b>\u26A0 Downstream impact (' + down.length + ')</b>' +
      (names.length ? '<div class="ichips">' + names.map(function(x){ return '<span>' + esc(x) + '</span>'; }).join('') + '</div>' :
        '<div>Nothing depends on this node.</div>');
  });
}

/* ---- sub-step drawer + upload dropzone ---- */
function uploadZoneHtml(n, s){
  const cur = s ? ((s.config || {}).file || '') : ((n.config || {}).sourceName || '');
  return '<div class="dz" id="dz"><input type="file" id="dzin" accept=".csv,.json,.txt,.ndjson" style="display:none">' +
    '<div class="dzin"><b>Upload data file</b><small>CSV or JSON \u00b7 up to 1 MB \u00b7 stored in the workspace volume</small></div>' +
    (cur ? '<div class="dzfile">' + esc(cur) + '</div>' : '') + '</div>';
}
function bindUpload(root, n, s){
  const dz = root.querySelector('#dz'); if (!dz) return;
  const zin = root.querySelector('#dzin');
  dz.addEventListener('click', function(){ zin.click(); });
  dz.addEventListener('dragover', function(ev){ ev.preventDefault(); dz.classList.add('over'); });
  dz.addEventListener('dragleave', function(){ dz.classList.remove('over'); });
  dz.addEventListener('drop', function(ev){ ev.preventDefault(); dz.classList.remove('over');
    if (ev.dataTransfer.files && ev.dataTransfer.files[0]) readUp(ev.dataTransfer.files[0]); });
  zin.addEventListener('change', function(){ if (zin.files && zin.files[0]) readUp(zin.files[0]); });
  function readUp(f){
    if (f.size > 1024 * 1024){ toast('file too large - 1 MB max'); return; }
    const r = new FileReader();
    r.onload = function(){
      sendShell({ t: 'upload', node: n.id, step: s ? s.id : null, name: f.name, content: String(r.result) });
      toast('uploading ' + f.name + ' \u2026');
    };
    r.readAsText(f);
  }
}
function addStep(n){
  if (!n) return;
  snapGraph();
  const s = { id: 's' + Date.now().toString(36).slice(-6), name: 'New step', purpose: 'custom', desc: '', config: {}, _new: true };
  (n.steps = n.steps || []).push(s);
  state.sel = s.id;
  commit('step added - pick an activity');
  renderAll();
  stepDrawer(n, s, true);
}
function addStepFromKind(n, kind){
  if (!n) return;
  snapGraph();
  const purpose = kind === 'source' ? 'landing' : kind === 'report' ? 'report' : 'custom';
  const s = { id: 's' + Date.now().toString(36).slice(-6), name: 'New ' + (KINDS[kind] || KINDS.sub).label,
    purpose: purpose, desc: '', config: {}, _new: true };
  (n.steps = n.steps || []).push(s);
  state.sel = s.id;
  commit('step added');
  renderAll();
  stepDrawer(n, s);
}
/* ADF-style activity catalog: pick what a step does, get name/desc/purpose preset */
const ACTIVITIES = [
  { g: 'Ingest', items: [
    { n: 'Land files as received', p: 'landing', d: 'Copy files byte-for-byte into the landing zone - no transformations.' },
    { n: 'Bulk load to tables', p: 'raw', d: 'Load every landing file into raw tables with audit columns (file, load time, row number).' },
    { n: 'Typed raw load', p: 'raw_trusted', d: 'Cast types, drop exact duplicates, quarantine bad records.' } ]},
  { g: 'Standardize', items: [
    { n: 'Standardize headers', p: 'cleanse', d: 'Rename columns to snake_case, trim whitespace, dedupe header names.' },
    { n: 'Parse dates & timestamps', p: 'cleanse', d: 'Parse mixed date/time formats into one timezone-aware type.' },
    { n: 'Clean strings', p: 'cleanse', d: 'Trim, collapse spaces, fix encodings, normalise case for text columns.' },
    { n: 'Deduplicate rows', p: 'cleanse', d: 'Drop duplicate records on the business key, keep the latest.' },
    { n: 'Validate & quarantine', p: 'cleanse', d: 'Apply rules (nulls, ranges, regex); failing rows go to quarantine.' } ]},
  { g: 'Model & enrich', items: [
    { n: 'Map to shared schema', p: 'conform', d: 'Rename and retype columns to the shared business vocabulary.' },
    { n: 'Join reference data', p: 'enrich', d: 'Join dimension/reference tables and pull in descriptive attributes.' },
    { n: 'Derive columns', p: 'enrich', d: 'Add computed columns - flags, categories, net amounts.' },
    { n: 'Build star schema', p: 'model', d: 'Create fact and dimension tables with surrogate keys.' },
    { n: 'Aggregate rollups', p: 'aggregate', d: 'Pre-compute grouped summaries for fast dashboards.' },
    { n: 'Publish business mart', p: 'mart', d: 'Assemble the final business-ready dataset for one team.' },
    { n: 'Build KPI report', p: 'report', d: 'Compute KPIs, charts and a plain-English summary.' } ]},
  { g: 'Custom', items: [
    { n: 'Custom logic', p: 'custom', d: 'User-defined transformation step - describe what it does below.' } ]}
];
function stepDrawer(n, s, openPicker){
  state.drawerFor = { type: 'step', node: n.id, id: s.id };
  const sp = state.purposes[s.purpose] || {};
  const col = sp.color || '#5a4632';
  let h = '<h4><span class="dhc" style="background:' + col + '"><span style="color:#fff;font-size:12px;font-weight:800">' +
    esc((s.name || 'S').slice(0, 1).toUpperCase()) + '</span></span>Step</h4>' +
    '<div class="dsub">inside ' + esc(n.name) + '</div>';
  h += fld('Name', 'name', s.name, 'e.g. Parse timestamps');
  const spNow = state.purposes[s.purpose] || {};
  h += '<div class="fdrow"><label>Activity</label><button id="dpick" type="button">' +
    esc(s.name && s.name !== 'New step' ? s.name : (spNow.label || s.purpose)) +
    '<span class="dchev">&#9662;</span></button></div>' +
    '<div id="apick"' + (openPicker ? '' : ' style="display:none"') + '></div>';
  h += farea('What happens here', 'desc', s.desc || '');
  if (['landing', 'raw', 'raw_trusted'].indexOf(s.purpose) >= 0) h += uploadZoneHtml(n, s);
  h += '<div id="sform"></div>';
  h += '<div class="dbtns"><button class="danger" id="dbtdel">Delete</button><button id="dbtx">Close</button></div>';
  drawer.innerHTML = h; drawer.style.display = 'block';
  renderStepForm(n, s);
  /* ADF-style activity picker: grouped catalog -> sets purpose + name + desc */
  const apick = drawer.querySelector('#apick');
  if (apick){
    let ah = '';
    ACTIVITIES.forEach(function(g, gi){
      ah += '<div class="apg">' + esc(g.g) + '</div>';
      g.items.forEach(function(a, ai){
        ah += '<div class="api" data-gi="' + gi + '|' + ai + '"><div><b>' + esc(a.n) + '</b><small>' + esc(a.d) + '</small></div></div>';
      });
    });
    apick.innerHTML = ah;
    apick.querySelectorAll('.api').forEach(function(el){
      el.addEventListener('click', function(){
        const parts = el.getAttribute('data-gi').split('|');
        const a = ACTIVITIES[+parts[0]].items[+parts[1]];
        snapGraph();
        s.purpose = a.p;
        if (!s.name || s.name === 'New step') s.name = a.n;
        s.desc = a.d;
        commit(a.n);
        renderAll();
        stepDrawer(n, s, false);
      });
    });
    drawer.querySelector('#dpick').addEventListener('click', function(){
      apick.style.display = apick.style.display === 'none' ? 'block' : 'none';
    });
  }
  drawer.querySelectorAll('[data-k]').forEach(function(inp){
    inp.addEventListener('change', function(){
      const key = inp.getAttribute('data-k');
      if (key === 'purpose') s.purpose = inp.value;
      else s[key] = inp.value;
      commit('step updated');
      if (state.focus && state.focus.type === 'node') renderAll();
    });
  });
  bindUpload(drawer, n, s);
  drawer.querySelector('#dbtx').addEventListener('click', closeDrawer);
  drawer.querySelector('#dbtdel').addEventListener('click', function(){
    snapGraph();
    n.steps = (n.steps || []).filter(function(x){ return x.id !== s.id; });
    closeDrawer();
    commit('step removed');
    renderAll();
  });
}

function layerDrawer(l){
  state.drawerFor = { type: 'layer', id: l.id }; state.sel = null; state.selLayer = l.id;
  let h = '<h4><span class="dhc" style="background:' + l.color + '"><span style="color:#fff;font-size:12px;font-weight:800">' +
    esc((l.name || 'L').slice(0, 1).toUpperCase()) + '</span></span>Layer</h4><div class="dsub">' + esc(l.name) + '</div>';
  h += fld('Name', 'name', l.name, 'e.g. Bronze');
  h += farea('Purpose of this layer', 'desc', l.desc || '');
  h += '<div class="fdrow"><label>Colour</label><div class="crow">' + LAYER_PAL.map(function(c){
    return '<i data-c="' + c + '" class="' + (c === l.color ? 'on' : '') + '" style="background:' + c + '"></i>'; }).join('') + '</div></div>';
  h += '<div class="dbtns"><button id="dbtn_mvL">\u2190 Move left</button><button id="dbtn_mvR">Move right \u2192</button></div>';
  h += '<div class="dbtns"><button class="danger" id="dbtn_del">Delete layer</button><button id="dbtn_x">Close</button></div>';
  h += '<div class="dimp" id="dimp"></div>';
  drawer.innerHTML = h; drawer.style.display = 'block';
  drawer.querySelectorAll('.fdrow input[data-k]').forEach(function(inp){
    inp.addEventListener('change', function(){ l[inp.getAttribute('data-k')] = inp.value; commit('layer updated'); });
  });
  drawer.querySelector('textarea[data-k]').addEventListener('change', function(){ l.desc = this.value; commit('layer updated'); });
  drawer.querySelectorAll('.crow i').forEach(function(i){
    i.addEventListener('click', function(){ l.color = i.getAttribute('data-c');
      drawer.querySelectorAll('.crow i').forEach(function(x){ x.classList.remove('on'); });
      i.classList.add('on'); commit('colour updated'); });
  });
  drawer.querySelector('#dbtn_x').addEventListener('click', closeDrawer);
  drawer.querySelector('#dbtn_mvL').addEventListener('click', function(){ moveLayer(l.id, -1); });
  drawer.querySelector('#dbtn_mvR').addEventListener('click', function(){ moveLayer(l.id, 1); });
  drawer.querySelector('#dbtn_del').addEventListener('click', function(){
    const mem = state.nodes.filter(function(n){ return n.layer === l.id; });
    const box = drawer.querySelector('#dimp');
    if (!mem.length){
      snapGraph(); state.layers = state.layers.filter(function(x){ return x.id !== l.id; });
      closeDrawer(); commit('empty layer deleted'); return;
    }
    const down = {};
    mem.forEach(function(n){ reach(n.id, false).forEach(function(id){ down[id] = 1; }); });
    const downNames = Object.keys(down).map(function(id){ const t = nodeById(id); return t ? t.name : id; });
    box.style.display = 'block';
    box.innerHTML = '<b>\u26A0 Deleting \u201c' + esc(l.name) + '\u201d removes ' + mem.length + ' node(s)</b>' +
      (downNames.length ? '<div class="ichips">' + downNames.map(function(x){ return '<span>' + esc(x) + '</span>'; }).join('') + '</div>' :
        '<div>Nothing else depends on them.</div>') +
      '<div class="dbtns" style="margin-top:8px"><button class="danger" id="dbtn_del2">Yes, delete all</button></div>';
    box.querySelector('#dbtn_del2').addEventListener('click', function(){
      snapGraph();
      const ids = {}; mem.forEach(function(n){ ids[n.id] = 1; });
      state.nodes = state.nodes.filter(function(n){ return !ids[n.id]; });
      state.edges = state.edges.filter(function(e){ return !ids[e.from] && !ids[e.to]; });
      state.layers = state.layers.filter(function(x){ return x.id !== l.id; });
      closeDrawer(); commit('layer and its nodes deleted');
    });
  });
}

function moveLayer(id, dir){
  const i = state.layers.findIndex(function(l){ return l.id === id; });
  const j = i + dir;
  if (j < 0 || j >= state.layers.length) return;
  snapGraph();
  state.layers.splice(j, 0, state.layers.splice(i, 1)[0]);
  autoGrid(); commit('layer moved'); layerDrawer(state.layers[j] || state.layers[i]);
}

function edgeDrawer(e){
  const a = nodeById(e.from), b = nodeById(e.to);
  state.drawerFor = { type: 'edge', from: e.from, to: e.to }; state.sel = null; state.selLayer = null;
  drawer.innerHTML = '<h4><span class="dhc" style="background:var(--teal)">' + __I_INFO__ + '</span>Flow</h4>' +
    '<div class="dsub">' + esc(a ? a.name : '?') + ' \u2192 ' + esc(b ? b.name : '?') + '</div>' +
    '<div style="font-size:11.5px;color:var(--muted);line-height:1.5;margin-bottom:10px">Data leaving <b>' +
    esc(a ? a.name : '') + '</b> feeds <b>' + esc(b ? b.name : '') + '</b>. A node may branch to many and merge from many - the flow must stay acyclic.</div>' +
    '<div class="dbtns"><button class="danger" id="dbtn_unwire">Remove flow</button><button id="dbtn_x">Close</button></div>';
  drawer.style.display = 'block';
  drawer.querySelector('#dbtn_x').addEventListener('click', closeDrawer);
  drawer.querySelector('#dbtn_unwire').addEventListener('click', function(){
    snapGraph();
    state.edges = state.edges.filter(function(x){ return !(x.from === e.from && x.to === e.to); });
    closeDrawer(); commit('flow removed');
  });
}

/* ---------------- arrange ---------------- */
function autoGrid(){
  const ys = {};
  state.layers.forEach(function(l){ ys[l.id] = 60; });
  state.nodes.forEach(function(n){
    const li = state.layers.findIndex(function(l){ return l.id === n.layer; });
    n.x = 66 + Math.max(0, li) * 300;
    n.y = ys[n.layer] || 60;
    ys[n.layer] = (ys[n.layer] || 60) + 108;
  });
}

/* ---------------- pointer interactions ---------------- */
inner.addEventListener('pointerdown', function(ev){
  const port = ev.target.closest ? ev.target.closest('.port.out') : null;
  const nodeEl = ev.target.closest ? ev.target.closest('.fnode') : null;
  if (port && nodeEl){
    /* wire dragging: connect flows */
    ev.preventDefault(); ev.stopPropagation();
    const from = nodeEl.dataset.id;
    const r = world.getBoundingClientRect();
    state.tmp = { from: from, x: (ev.clientX - r.left) / state.zoom, y: (ev.clientY - r.top) / state.zoom };
    cv.classList.add('wiring'); renderEdges();
    function mv(e){ if (!state.tmp) return;
      state.tmp.x = (e.clientX - r.left) / state.zoom; state.tmp.y = (e.clientY - r.top) / state.zoom; renderEdges(); }
    function up(e){
      window.removeEventListener('pointermove', mv); window.removeEventListener('pointerup', up);
      cv.classList.remove('wiring');
      const wasFrom = state.tmp ? state.tmp.from : null;
      state.tmp = null; renderEdges();
      const under = document.elementFromPoint(e.clientX, e.clientY);
      const target = under && under.closest ? under.closest('.fnode') : null;
      if (!target || !wasFrom) return;
      const to = target.dataset.id;
      if (to === wasFrom){ toast('a node cannot flow into itself'); return; }
      if (state.edges.some(function(x){ return x.from === wasFrom && x.to === to; })){ toast('already connected'); return; }
      if (wouldCycle(wasFrom, to)){ toast('that flow would create a cycle'); return; }
      snapGraph();
      state.edges.push({ from: wasFrom, to: to });
      commit('flow connected');
    }
    window.addEventListener('pointermove', mv); window.addEventListener('pointerup', up);
    return;
  }
  if (!nodeEl) return;
  const n = nodeById(nodeEl.dataset.id); if (!n) return;
    if (state.sel !== n.id){ state.sel = n.id; state.selLayer = null; renderAll(); }
  if (state.lineage) refreshLineage();
  const dnx = ev.clientX, dny = ev.clientY;
  if (ev.target.closest && ev.target.closest('.ngear')){ nodeDrawer(n); return; }
  const r = world.getBoundingClientRect();
  const ox = (ev.clientX - r.left) / state.zoom - n.x, oy = (ev.clientY - r.top) / state.zoom - n.y;
  nodeEl.style.zIndex = 6;
  function move(e){
    n.x = Math.round((e.clientX - r.left) / state.zoom - ox);
    n.y = Math.round((e.clientY - r.top) / state.zoom - oy);
    nodeEl.style.left = n.x + 'px'; nodeEl.style.top = n.y + 'px'; renderEdges();
  }
  function up(e){
    window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up);
    nodeEl.style.zIndex = '';
    /* a clean click (no drag) goes INSIDE the node, ADF-style */
    if (e && Math.abs(e.clientX - dnx) + Math.abs(e.clientY - dny) < 5){ enterNode(n.id); return; }
    /* band re-assignment: which band does the node centre sit in now? */
    const cx = n.x + getNW() / 2;
    let best = null;
    state.layers.forEach(function(l){
      if (l._bb && cx >= l._bb.x && cx <= l._bb.x + l._bb.w){
        if (!best || Math.abs((l._bb.x + l._bb.w / 2) - cx) < Math.abs((best._bb.x + best._bb.w / 2) - cx)) best = l;
      }
    });
    if (best && best.id !== n.layer){ n.layer = best.id; toast('moved to ' + best.name + ' - press Arrange to tidy'); autoGrid(); }
    commit('moved');
  }
  window.addEventListener('pointermove', move); window.addEventListener('pointerup', up);
  ev.preventDefault();
});

/* ---------------- focus: layers and nodes (ADF-style drill-down) ---------------- */
function focusLayerId(){ return state.focus && state.focus.type === 'layer' ? state.focus.id : null; }
function focusNodes(){ const fid = focusLayerId(); return fid ? state.nodes.filter(function(n){ return n.layer === fid; }) : []; }
function focusAutoGrid(){
  const mem = focusNodes();
  mem.sort(function(a, b){ return a.y - b.y || a.x - b.x; });
  mem.forEach(function(n, i){ n.x = 130; n.y = 46 + i * 130; });
}
function setBread(parts){
  const br = document.getElementById('bread');
  if (!parts || !parts.length){ br.style.display = 'none'; return; }
  br.style.display = 'flex';
  let h = '<button id="bback">&#8592; ' + esc(parts[0].label) + '</button>';
  for (let i = 1; i < parts.length; i++)
    h += '<div><div class="btitle">' + esc(parts[i].label) + '</div>' +
         (parts[i].sub ? '<div class="bsub">' + esc(parts[i].sub) + '</div>' : '') + '</div>';
  br.innerHTML = h;
  document.getElementById('bback').addEventListener('click', exitFocus);
}
function enterLayer(lid){
  const fl = layerById(lid); if (!fl) return;
  snapGraph();
  state.focus = { type: 'layer', id: lid }; state.sel = null; state.selLayer = null; state.lineage = false; state._search = null;
  document.getElementById('btnflt').style.display = 'none';
  document.getElementById('btnlin').classList.remove('on');
  focusAutoGrid();
  const mem = focusNodes().length;
  setBread([{ label: 'All layers' },
            { label: fl.name, sub: (fl.desc || 'click a node to go inside it') + ' \u00b7 ' + mem + (mem === 1 ? ' node' : ' nodes') }]);
  commit('inside ' + fl.name + ' - click a node to go inside it');
  inner.classList.add('anim'); fitview(); setTimeout(function(){ inner.classList.remove('anim'); }, 440);
}
function enterNode(nid){
  const n = nodeById(nid); if (!n) return;
  snapGraph();
  state.focus = { type: 'node', id: nid }; state.sel = null; state.lineage = false; state._search = null;
  document.getElementById('btnflt').style.display = 'none';
  document.getElementById('btnlin').classList.remove('on');
  n.steps = n.steps || [];
  const fl = layerById(n.layer) || {};
  const sp = state.purposes[n.purpose] || {};
  setBread([{ label: 'All layers' },
            { label: fl.name || 'Layer' },
            { label: n.name, sub: (sp.label ? sp.label + ' \u00b7 ' : '') + n.steps.length +
              (n.steps.length === 1 ? ' step \u00b7 ' : ' steps \u00b7 ') + 'click a step, or add one' }]);
  commit('inside ' + n.name + ' - define its steps');
  inner.classList.add('anim'); fitview(); setTimeout(function(){ inner.classList.remove('anim'); }, 440);
}
function exitFocus(){
  if (!state.focus) return;
  if (state.focus.type === 'node'){
    const n = nodeById(state.focus.id);
    enterLayer(n ? n.layer : null);
    return;
  }
  state.focus = null;
  closeDrawer();
  autoGrid();
  commit('back to all layers');
  inner.classList.add('anim'); fitview(); setTimeout(function(){ inner.classList.remove('anim'); }, 440);
}

/* band header: click = drill in, gear = layer settings */
groups.addEventListener('pointerdown', function(ev){
  const head = ev.target.closest ? ev.target.closest('.lbhead') : null;
  if (!head) return;
  const l = layerById(head.dataset.id); if (!l) return;
  ev.preventDefault(); ev.stopPropagation();
  if (ev.target.closest && ev.target.closest('.lbgear')){
    state.sel = null; state.selLayer = null; layerDrawer(l); return;
  }
  if (state.nodes.some(function(n){ return n.layer === l.id; })) enterLayer(l.id);
  else { state.sel = null; state.selLayer = null; layerDrawer(l); toast('empty layer - add a node first, or describe it here'); }
});

/* background: pan + deselect */
cv.addEventListener('pointerdown', function(ev){
  if (ev.button === 2) return;
  if (ev.target.closest && (ev.target.closest('.fnode') || ev.target.closest('.port') ||
      ev.target.closest('.lband') || ev.target.closest('.scard') || ev.target.closest('#bread') ||
      ev.target.closest('#drawer') || ev.target.closest('#pal') ||
      ev.target.closest('#mstools') || ev.target.closest('#zoomctrl') || ev.target.closest('#fitview') ||
      ev.target.closest('#expandbtn'))) return;
  const sx = state.px, sy = state.py, mx = ev.clientX, my = ev.clientY;
  let moved = false;
  function move(e){
    const dx = e.clientX - mx, dy = e.clientY - my;
    if (!moved && Math.abs(dx) + Math.abs(dy) > 4){ moved = true; cv.classList.add('panning'); }
    if (moved){ state.px = sx + dx; state.py = sy + dy; applyZoom(); }
  }
  function up(){
    window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up);
    cv.classList.remove('panning');
    if (!moved && (state.sel || state.selLayer || drawer.style.display === 'block')){
      state.sel = null; state.selLayer = null; closeDrawer(); renderAll();
      if (state.lineage) refreshLineage();
    }
  }
  window.addEventListener('pointermove', move); window.addEventListener('pointerup', up);
  ev.preventDefault();
});

/* ctrl+wheel = zoom at cursor; plain wheel/shift = pan */
cv.addEventListener('wheel', function(ev){
  if (ev.ctrlKey || ev.metaKey){ ev.preventDefault(); zoomAt(ev.clientX, ev.clientY, ev.deltaY < 0 ? 1.12 : 1 / 1.12); }
  else { state.px -= ev.deltaX; state.py -= ev.deltaY; applyZoom(); }
}, {passive: false});

document.getElementById('zoomin').addEventListener('click', function(){
  const r = cv.getBoundingClientRect(); inner.classList.add('anim');
  zoomAt(r.left + r.width / 2, r.top + r.height / 2, 1.2);
  setTimeout(function(){ inner.classList.remove('anim'); }, 440);
});
document.getElementById('zoomout').addEventListener('click', function(){
  const r = cv.getBoundingClientRect(); inner.classList.add('anim');
  zoomAt(r.left + r.width / 2, r.top + r.height / 2, 1 / 1.2);
  setTimeout(function(){ inner.classList.remove('anim'); }, 440);
});
document.getElementById('fitview').addEventListener('click', function(){
  inner.classList.add('anim'); fitview(); setTimeout(function(){ inner.classList.remove('anim'); }, 440);
});

/* ---------------- palette ---------------- */
function addLayerLayer(){
  if (state.focus && state.focus.type === 'node'){ addStep(nodeById(state.focus.id)); return; }
  if (state.focus){
    /* inside a layer, + Layer adds a node to the focused layer */
    snapGraph();
    const l = layerById(focusLayerId());
    const n = { id: 'n' + Date.now().toString(36).slice(-6), kind: 'sub', layer: l.id,
      name: 'New step', purpose: 'custom', desc: '', config: {},
      x: 130, y: 46 + focusNodes().length * 130, _new: true };
    state.nodes.push(n); state.sel = n.id;
    commit('step added to ' + l.name + ' - click it to define it');
    nodeDrawer(n);
    return;
  }
  snapGraph();
  const l = { id: 'l' + Date.now().toString(36).slice(-6), name: 'Layer ' + (state.layers.length + 1),
    color: LAYER_PAL[state.layers.length % LAYER_PAL.length], desc: '', _new: true };
  state.layers.push(l); autoGrid(); commit('layer added - click its name badge to describe it');
  layerDrawer(l);
}
function paletteTargetLayer(kind){
  if (focusLayerId()) return layerById(focusLayerId());
  if (kind === 'source') return state.layers[0] || null;
  if (kind === 'report') return state.layers[state.layers.length - 1] || null;
  /* sub-layer: nearest band to viewport centre */
  const r = cv.getBoundingClientRect();
  const cx = (r.width / 2 - state.px) / state.zoom;
  let best = state.layers[0] || null;
  state.layers.forEach(function(l){ if (l._bb && Math.abs(l._bb.anchor + 110 - cx) < Math.abs((best._bb ? best._bb.anchor + 110 : 0) - cx)) best = l; });
  return best;
}
Object.keys(KINDS).forEach(function(t){
  const k = KINDS[t];
  const chip = document.createElement('div');
  chip.className = 'pchip'; chip.dataset.kind = t;
  chip.innerHTML = '<span class="pi" style="background:' + (k.color || '#8b99b0') + '">' +
    (k.icon || '') + '</span><div><b>' + k.label + '</b><small>' + k.hint + '</small></div>';
  chip.title = k.hint + ' - click to add one to the canvas';
  pal.appendChild(chip);
});
(function(){
  const b = document.createElement('div');
  b.className = 'pchip';
  b.innerHTML = '<span class="pi" style="background:#5a4632">' + __I_SUB__ +
    '</span><div><b>Add layer</b><small>a whole new band after the last</small></div>';
  b.title = 'Add a new layer band';
  b.addEventListener('click', addLayerLayer);
  pal.appendChild(b);
})();
pal.addEventListener('pointerdown', function(ev){
  const chip = ev.target.closest ? ev.target.closest('.pchip') : null;
  if (!chip) return;
  const kind = chip.dataset.kind;
  if (!kind) return;
  if (state.focus && state.focus.type === 'node'){ addStepFromKind(nodeById(state.focus.id), kind); return; }
  const l = paletteTargetLayer(kind);
  if (!l){ toast('add a layer first'); return; }
  snapGraph();
  pal.classList.add('hidden');
  const ab = document.getElementById('btnadd'); if (ab) ab.classList.remove('on');
  const purpose = kind === 'source' ? 'landing' : kind === 'report' ? 'report' : 'custom';
  const n = { id: 'n' + Date.now().toString(36).slice(-6), kind: kind, layer: l.id,
    name: 'New ' + KINDS[kind].label, purpose: purpose, desc: '', config: {},
    x: (state.focus ? 130 : (l._bb ? l._bb.x + 40 : 60)),
    y: (state.focus ? 46 + focusNodes().length * 130 : 60 + state.nodes.filter(function(x){ return x.layer === l.id; }).length * 108),
    _new: true };
  state.nodes.push(n); state.sel = n.id;
  commit(KINDS[kind].label + ' added to ' + l.name + ' - double-click it to define');
  nodeDrawer(n);
  ev.preventDefault();
});

/* ---------------- toolbar ---------------- */
document.getElementById('btnlayer').addEventListener('click', addLayerLayer);
document.getElementById('btnadd').addEventListener('click', function(){
  pal.classList.toggle('hidden');
  this.classList.toggle('on', !pal.classList.contains('hidden'));
});
document.getElementById('btnarrange').addEventListener('click', function(){
  snapGraph(); autoGrid(); commit('arranged into a grid');
});
document.getElementById('btnundo').addEventListener('click', undo);
document.getElementById('btnredo').addEventListener('click', redo);
document.getElementById('btndet').addEventListener('click', function(){
  state.details = !state.details; document.body.classList.toggle('det', state.details);
  this.classList.toggle('on', state.details); renderAll();
});
document.getElementById('btnlin').addEventListener('click', function(){
  state.lineage = !state.lineage; this.classList.toggle('on', state.lineage);
  const flt = document.getElementById('btnflt');
  if (state.lineage){
    flt.style.display = 'inline-block'; flt.textContent = '\u2715 Clear';
    toast('lineage on - select a node to trace it source to report');
    refreshLineage();
  } else { flt.style.display = 'none'; state._linSet = null; state._linEdges = null; renderAll(); }
});
document.getElementById('btnflt').addEventListener('click', function(){
  state.sel = null; refreshLineage();
});
document.addEventListener('keydown', function(ev){
  if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === 'z'){ ev.preventDefault(); ev.shiftKey ? redo() : undo(); }
  if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === 'y'){ ev.preventDefault(); redo(); }
  if (ev.key === 'Escape'){
    if (document.body.classList.contains('fs')){ document.body.classList.remove('fs'); }
    else { closeDrawer(); state.sel = null; renderAll(); }
  }
  if (ev.key === 'Delete' && state.sel){
    const n = nodeById(state.sel); if (!n) return;
    snapGraph();
    state.nodes = state.nodes.filter(function(x){ return x.id !== n.id; });
    state.edges = state.edges.filter(function(e){ return e.from !== n.id && e.to !== n.id; });
    state.sel = null; commit('node deleted');
  }
});
document.getElementById('expandbtn').addEventListener('click', function(){
  document.body.classList.toggle('fs'); fitview();
});

/* ---------------- search ---------------- */
const sres = document.getElementById('sres');
const sinput = document.getElementById('omsearch');
let sT;
sinput.addEventListener('input', function(){
  clearTimeout(sT);
  const q = sinput.value.trim();
  state._search = q; renderAll();
  sT = setTimeout(function(){
    if (!q){ sres.style.display = 'none'; return; }
    const ql = q.toLowerCase();
    const hits = [];
    state.nodes.forEach(function(n){ if (('' + n.name).toLowerCase().indexOf(ql) >= 0) hits.push({ t: 'node', n: n }); });
    state.layers.forEach(function(l){ if (('' + l.name).toLowerCase().indexOf(ql) >= 0) hits.push({ t: 'layer', l: l }); });
    if (!hits.length){ sres.innerHTML = '<div class="sr"><small>no matches</small></div>'; sres.style.display = 'block'; return; }
    sres.innerHTML = '';
    hits.slice(0, 8).forEach(function(h){
      const r = document.createElement('div'); r.className = 'sr';
      if (h.t === 'node'){
        const l = layerById(h.n.layer);
        r.innerHTML = '<b>' + esc(h.n.name) + '</b><small>' + esc(l ? l.name : '') + ' \u00b7 node</small>';
        r.addEventListener('click', function(){ jumpTo(h.n.x, h.n.y); state.sel = h.n.id; renderAll(); sres.style.display = 'none'; });
      } else {
        r.innerHTML = '<b>' + esc(h.l.name) + '</b><small>layer \u00b7 ' +
          state.nodes.filter(function(n){ return n.layer === h.l.id; }).length + ' nodes</small>';
        r.addEventListener('click', function(){ jumpTo(h.l._bb.x, h.l._bb.y); layerDrawer(h.l); sres.style.display = 'none'; });
      }
      sres.appendChild(r);
    });
    sres.style.display = 'block';
  }, 160);
});
sinput.addEventListener('keydown', function(ev){
  if (ev.key !== 'Enter') return;
  const first = sres.querySelector('.sr');
  if (first) first.click();
});
document.addEventListener('pointerdown', function(ev){
  if (sres.style.display === 'block' && !ev.target.closest('#sres') && !ev.target.closest('#omsearch'))
    sres.style.display = 'none';
});
function jumpTo(x, y){
  inner.classList.add('anim');
  const r = cv.getBoundingClientRect();
  state.zoom = Math.max(state.zoom, 0.85);
  state.px = r.width / 2 - (x + 110) * state.zoom;
  state.py = r.height / 2 - (y + 32) * state.zoom;
  applyZoom();
  setTimeout(function(){ inner.classList.remove('anim'); }, 460);
  const n = nodeById(state.sel);
  if (n){ const el = world.querySelector('.fnode[data-id="' + n.id + '"]');
    if (el){ el.classList.add('flash'); setTimeout(function(){ el.classList.remove('flash'); }, 1200); } }
}

/* ---------------- frame fit ---------------- */
(function(){
  function fitFrame(){
    try {
      const fe = window.frameElement; if (!fe) return;
      const r = fe.getBoundingClientRect();
      /* a hidden iframe reports a 0x0 box: only resize while actually visible */
      if (r.width > 10){
        const avail = window.parent.innerHeight - r.top - 26;
        if (avail > 360){ fe.style.height = Math.floor(avail) + 'px'; try { window.parent.__mas_h = Math.floor(avail); } catch(err){} }
      }
    } catch(err){}
    window.parent.removeEventListener('resize', fitFrame);
    window.parent.addEventListener('resize', fitFrame);
  }
  window.addEventListener('load', fitFrame);
  window.addEventListener('resize', fitFrame);
  setTimeout(fitFrame, 50);
  setTimeout(fitFrame, 400);
})();

/* ---------------- boot ---------------- */
snapGraph();
renderAll();
initCamera();
state.nodes.forEach(function(n, i){
  const el = world.querySelector('.fnode[data-id="' + n.id + '"]');
  if (el){ el.style.animationDelay = (i * 28) + 'ms'; }
});
(function(){
  const paths = edges.querySelectorAll('.fe');
  paths.forEach(function(p, i){
    const len = p.getTotalLength ? p.getTotalLength() : 400;
    p.style.strokeDasharray = len; p.style.strokeDashoffset = len;
    p.style.transition = 'stroke-dashoffset .65s ease ' + (0.15 + i * 0.03) + 's';
    requestAnimationFrame(function(){ p.style.strokeDashoffset = 0; });
  });
})();
"""
