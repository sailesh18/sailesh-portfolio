"""Visual knowledge-graph designer canvas for the Designer tab.

Same architecture as the rest of the app's custom UI: one components.html iframe
containing the complete editor (node palette, movable nodes, bezier wires, per-node
config drawer). Edits sync back to Python through a hidden st.text_area on the PARENT
page: the iframe (same-origin) sets the textarea value with the native-setter React
trick, dispatches an input event and programmatically clicks the hidden sync button
to trigger the rerun; a postMessage setComponentValue is a best-effort second channel.
The html payload embeds a frozen snapshot of the graph, so it stays byte-identical
across reruns and the iframe (and the user's in-progress edits) survive.

Graph semantics: every node is a topic in kb['topics']; 'instructions' nodes carry
an extra text that becomes the agent's system prompt. A wire from A to B means
B.parent = A (single parent per node, cycles are broken in Python on apply).
Related links (dashed purple) are a SECOND layer: topic.related entries that widen
the router scope. Dragging from the purple second port (or Alt-drag from the main
port) creates one; the canvas sends the full relates list on every sync and Python
full-replaces topic.related from it.
"""
import json
from collections import defaultdict

import streamlit as st
import streamlit.components.v1 as components

from .icons import icon_svg
from .theme import BASE_CSS, BASE_JS
from .views import topic_color

# ------------------------------------------------------------------------------ canvas CSS
CANVAS_CSS = """
html,body{overflow:hidden}
body{height:100vh;padding:2px}
.fcwrap{display:flex;gap:10px;height:calc(100vh - 10px);padding:8px}
.phead{font-size:11px;font-weight:800;letter-spacing:.05em;text-transform:uppercase;color:var(--muted);padding:2px 4px 6px}
#pal{width:198px;flex:none;display:flex;flex-direction:column;gap:7px;overflow-y:auto;background:var(--surface2);border:1px solid var(--line);border-radius:14px;padding:10px}
.pchip{display:flex;align-items:center;gap:9px;padding:8px 9px;border-radius:11px;background:#fff;border:1px solid var(--line);cursor:grab;user-select:none;transition:transform .2s var(--spring),box-shadow .2s}
.pchip:hover{transform:translateX(2px);box-shadow:var(--sh)}
.pchip .pi{width:28px;height:28px;border-radius:9px;display:flex;align-items:center;justify-content:center;flex:none}
.pchip .pi svg{width:15px;height:15px}
.pchip b{display:block;font-size:12px;line-height:1.25}
.pchip small{display:block;font-size:10.5px;color:var(--muted);font-weight:600;line-height:1.3}
#cv{flex:1;position:relative;overflow:hidden;border-radius:14px;border:1px solid var(--line);background-color:#faf7f0;background-image:radial-gradient(circle,var(--line) 1px,transparent 1px);background-size:26px 26px;cursor:grab}
#cv.panning{cursor:grabbing}
#world{position:absolute;left:0;top:0;transform-origin:0 0}
#zoomctrl{position:fixed;right:14px;bottom:44px;z-index:6;display:flex;align-items:center;gap:5px;background:#fff;border:1px solid var(--line2);border-radius:999px;padding:3px 7px;box-shadow:var(--sh);font-family:var(--ui)}
#zoomctrl button{border:none;background:transparent;border-radius:999px;width:22px;height:22px;font-size:13px;font-weight:800;color:var(--muted);cursor:pointer;line-height:1;padding:0}
#zoomctrl button:hover{color:var(--ink2);background:var(--surface2)}
#zoomval{font-size:10.5px;font-weight:800;color:var(--muted);min-width:34px;text-align:center;font-variant-numeric:tabular-nums}
#inner{position:absolute;left:0;top:0;transform-origin:0 0}
#edges{position:absolute;inset:0;width:100%;height:100%;pointer-events:none;overflow:visible}
#edges path{pointer-events:stroke;cursor:pointer}
.fe{fill:none;stroke:#cfc7b6;stroke-width:2.4}
.fe.sel{stroke:var(--hyb);stroke-width:3;stroke-dasharray:none}
.ftmp{fill:none;stroke:var(--ink2);stroke-width:2;stroke-dasharray:6 4}
.fnode{position:absolute;width:220px;border-radius:14px;background:#fff;border:1.5px solid var(--line2);box-shadow:var(--sh);cursor:grab;user-select:none;touch-action:none;will-change:left,top;animation:pop .3s var(--spring)}
.fnode:hover{border-color:var(--ink2)}
.fnode.sel{border-color:var(--hyb);box-shadow:0 0 0 3px rgba(13,148,136,.16)}
.fnhead{display:flex;align-items:center;gap:7px;padding:8px 10px;border-radius:12px 12px 0 0;color:#fff;font-weight:700;font-size:12.5px}
.fnhead svg{width:14px;height:14px;flex:none}
.fnhead .fntitle{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.badge{margin-left:auto;background:rgba(255,255,255,.25);border-radius:999px;font-size:10.5px;padding:1px 8px;font-weight:800;flex:none}
.fnbody{padding:7px 10px 9px}
.fnbody small{font-size:10.5px;color:var(--muted);font-weight:600;display:block;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}
.port{position:absolute;width:14px;height:14px;border-radius:50%;background:#fff;border:2.5px solid var(--ink);opacity:0;transition:opacity .15s,transform .2s var(--spring);z-index:3;touch-action:none}
.fnode:hover .port,.port.drag{opacity:1}
.port.out{right:-8px;top:calc(50% - 7px);cursor:crosshair}
.port.out:hover{transform:scale(1.35);border-color:var(--hyb)}
/* the purple second dot: drag it onto a node to link RELATED knowledge */
.port.out2{right:-8px;top:calc(50% + 9px);cursor:crosshair;border-color:#8b5cf6}
.port.out2:hover{transform:scale(1.35);border-color:#8b5cf6}
.port.in{left:-8px;top:calc(50% - 7px)}
#drawer{position:fixed;right:12px;top:60px;width:274px;max-height:calc(100vh - 120px);overflow:auto;background:#fff;border:1px solid var(--line2);border-radius:14px;box-shadow:var(--sh2);padding:13px;display:none;z-index:9;animation:pop .25s var(--spring)}
.fdhead{display:flex;gap:9px;align-items:center;margin-bottom:10px}
.fdico{width:32px;height:32px;border-radius:10px;display:flex;align-items:center;justify-content:center;flex:none}
.fdico svg{width:16px;height:16px}
.fdhead b{font-size:13.5px;display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.fdhead small{font-size:10.5px;color:var(--muted);font-weight:600;display:block;margin-top:1px}
.fdrow{margin-bottom:9px}
.fdrow label{font-size:11px;font-weight:700;color:var(--muted);display:block;margin-bottom:3px}
.fdrow input,.fdrow textarea{width:100%;border:1px solid var(--line2);border-radius:9px;padding:6px 9px;font-size:12.5px;font-family:var(--ui);background:var(--surface2);color:var(--text);transition:border-color .2s,box-shadow .2s}
.fdrow input:focus,.fdrow textarea:focus{outline:none;border-color:var(--ink2);box-shadow:0 0 0 3px rgba(46,125,104,.12)}
.fbtn{flex:1;border:1px solid var(--line2);background:#fff;border-radius:999px;padding:7px 10px;font-size:12px;font-weight:700;color:var(--text);cursor:pointer;transition:all .2s}
.fbtn:hover{border-color:var(--ink2);color:var(--ink2);transform:translateY(-1px)}
.fbtn.wide{width:100%;background:var(--ink);color:#fff;border-color:var(--ink)}
.fbtn.wide:hover{background:var(--ink2);color:#fff}
.fbtn.danger{border-color:#f3c1c3;color:#c02a30}
.fbtn.danger:hover{background:#fdeaea}
.fdbtns{display:flex;gap:7px;margin-top:12px}
.doclist{display:flex;flex-wrap:wrap;gap:5px;margin-top:4px}
.docrow{display:inline-flex;align-items:center;gap:5px;font-size:10.5px;font-weight:650;background:var(--surface2);border:1px solid var(--line);border-radius:999px;padding:3px 8px;max-width:100%}
.docrow i{cursor:pointer;font-style:normal;color:#c02a30;font-weight:800;padding:0 2px}
.docrow i:hover{color:#d64550}
.docrow b{cursor:pointer;font-weight:650;max-width:150px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.docrow b:hover{color:var(--ink2);text-decoration:underline}
.fhint{display:none}
.store{display:flex;flex-direction:column;gap:4px;margin-top:2px}
.schip{display:flex;align-items:flex-start;gap:6px;font-size:10px;font-weight:650;line-height:1.35;background:#fff;border:1px dashed var(--line2);border-radius:9px;padding:4px 7px;color:var(--muted)}
.schip b{color:var(--text);font-weight:750}
.sflow{display:flex;align-items:center;flex-wrap:wrap;gap:3px;margin-top:10px}
.sflow .ar{font-size:10px;font-weight:800;color:var(--line2)}
.sflow .stg{opacity:.35;transition:opacity .3s,border-color .3s,box-shadow .3s}
.sflow .stg.on{opacity:1;border-style:solid;border-color:var(--hyb);box-shadow:0 0 0 2px rgba(13,148,136,.10)}
#fctoast{position:fixed;bottom:34px;left:50%;transform:translateX(-50%) translateY(8px);background:var(--ink);color:#fff;padding:6px 14px;border-radius:999px;font-size:12px;font-weight:650;opacity:0;transition:all .25s var(--ease);pointer-events:none;z-index:20}
#fctoast.on{opacity:1;transform:translateX(-50%) translateY(0)}
/* group filter + search dim: everything outside the focus fades into the background */
.fnode.dim{opacity:.13;filter:grayscale(.85) blur(1px)}
.fnode.dim .port{opacity:0!important}
.fe.dim{stroke-opacity:.08}
.fgrp.dim{opacity:.07}
#btnflt{display:none}
#btnflt.on{border-color:#eec3c6;background:#fdf1f1;color:#c02a30}
#sres{position:fixed;z-index:16;background:#fff;border:1px solid var(--line2);border-radius:12px;box-shadow:var(--sh2);display:none;overflow:hidden;min-width:230px}
#sres .sri{display:flex;align-items:center;gap:8px;padding:7px 11px;font-size:12px;font-weight:650;cursor:pointer;white-space:nowrap}
#sres .sri:hover{background:var(--surface2)}
#sres .sri small{color:var(--muted);font-weight:600;margin-left:auto;padding-left:10px}
/* group chips in the node drawer: solid border = member, + to add, x to remove */
.docrow.grp{cursor:pointer}
.docrow.grp.on{border-style:solid;border-color:var(--line2)}
.docrow.grp:not(.on) i{color:var(--hyb)}
/* undo / redo buttons dim when there is nothing in that direction */
#omtools button:disabled{opacity:.35;cursor:default;transform:none}
/* floating group legend: click = jump to the group, double-click = filter on it */
#legend{position:fixed;left:224px;bottom:12px;z-index:6;background:#fff;border:1px solid var(--line2);border-radius:12px;box-shadow:var(--sh);padding:8px 10px;max-width:240px;max-height:42vh;overflow:auto;font-family:var(--ui);display:none}
.lghead{font-size:9.5px;font-weight:800;letter-spacing:.05em;text-transform:uppercase;color:var(--muted);margin-bottom:5px;padding:0 4px}
.lgrow{display:flex;align-items:center;gap:7px;padding:3px 7px;border-radius:8px;font-size:11.5px;font-weight:650;cursor:pointer;white-space:nowrap}
.lgrow:hover{background:var(--surface2)}
.lgrow .dot{width:9px;height:9px;border-radius:50%;flex:none}
.lgrow small{color:var(--muted);font-weight:600;margin-left:auto;padding-left:8px}
.lgrow.lgdim{opacity:.4}
#fitview{position:fixed;right:14px;bottom:12px;z-index:6;border:1px solid var(--line2);background:#fff;border-radius:999px;padding:5px 12px;font-size:11.5px;font-weight:700;color:var(--muted);cursor:pointer;box-shadow:var(--sh);font-family:var(--ui);transition:all .2s}
#fitview:hover{color:var(--ink2);border-color:var(--ink2);transform:translateY(-1px)}
#inner{transform-origin:0 0}
#inner.anim{transition:transform .38s cubic-bezier(.2,.8,.2,1)}
.badge.lv{background:rgba(255,255,255,.18);margin-left:auto;margin-right:4px}
.fe{fill:none;stroke:#cfc7b6;stroke-width:2.4;transition:stroke .15s}
.fe:hover{stroke:var(--ink2)}
.fehit{fill:none;stroke:#000;stroke-opacity:0;stroke-width:16;cursor:pointer}
.fdel{opacity:0;transition:opacity .15s;pointer-events:none;cursor:pointer}
.fdel.on{opacity:1;pointer-events:auto}
.fdel circle{fill:#fff;stroke:var(--line2);stroke-width:1.5}
.fdel text{fill:#c02a30;font-size:12px;font-weight:800;cursor:pointer}
/* ---- expand / fullscreen builder ---- */
#expandbtn{position:fixed;top:12px;right:14px;z-index:7;border:1px solid var(--line2);background:#fff;border-radius:999px;padding:6px 13px;font-size:11.5px;font-weight:800;color:var(--muted);cursor:pointer;box-shadow:var(--sh);font-family:var(--ui);transition:all .2s var(--ease)}
#expandbtn:hover{color:var(--ink2);border-color:var(--ink2);transform:translateY(-1px);box-shadow:var(--sh2)}
body.fs{overflow:hidden}
body.fs .fcwrap{height:100vh;background:var(--bg)}
body.fs #cv{animation:fsin .25s var(--ease);height:100vh !important}
/* in fullscreen the node drawer becomes a full-height right panel (not a floating card) -
   it starts below the toolbar strip so the Exit / Arrange buttons stay clickable */
body.fs #drawer{ top:56px; right:0; bottom:0; width:320px; max-height:none; height:auto; border-radius:0; border:0; border-left:1px solid var(--line2); border-top:1px solid var(--line2); }
@keyframes fsin{from{opacity:0;transform:scale(.99)}to{opacity:1;transform:none}}
/* ---- toolbar: arrange, details, search ---- */
#omtools{position:fixed;top:12px;right:136px;z-index:7;display:flex;align-items:center;gap:4px;background:#fff;border:1px solid var(--line2);border-radius:999px;padding:3px 6px;box-shadow:var(--sh);font-family:var(--ui)}
#omtools button{border:none;background:transparent;border-radius:999px;padding:5px 10px;font-size:11.5px;font-weight:800;color:var(--muted);cursor:pointer;font-family:var(--ui);transition:all .18s var(--ease)}
#omtools button:hover{color:var(--ink2);background:var(--surface2)}
#omtools button.on{color:#fff;background:var(--hyb)}
#omsearch{border:1px solid var(--line);border-radius:999px;padding:5px 11px;font-size:11.5px;font-family:var(--ui);background:var(--surface2);color:var(--text);width:148px;outline:none;transition:border-color .2s,box-shadow .2s,width .25s var(--ease)}
#omsearch:focus{border-color:var(--ink2);box-shadow:0 0 0 3px rgba(46,125,104,.12);width:196px}
/* ---- details mode: full node text ---- */
body.det .fnbody small{white-space:normal;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical}
body.det .fnode{width:244px}
/* ---- micro-animations ---- */
.fnode{transition:transform .18s var(--ease),box-shadow .18s var(--ease),border-color .18s}
.fnode:hover{transform:translateY(-2px);box-shadow:var(--sh2);z-index:2}
.fnode.sel{animation:selpulse 2.4s var(--ease) infinite}
@keyframes selpulse{0%,100%{box-shadow:0 0 0 3px rgba(13,148,136,.16)}50%{box-shadow:0 0 0 7px rgba(13,148,136,.07)}}
.fnode.flash{animation:nodeflash 1.1s var(--ease) 2}
@keyframes nodeflash{0%,100%{box-shadow:var(--sh)}45%{box-shadow:0 0 0 8px rgba(13,148,136,.30)}}
.fnode:hover .port.out{animation:portpulse 1.5s var(--ease) infinite}
@keyframes portpulse{0%,100%{transform:scale(1)}50%{transform:scale(1.35)}}
#edges.boot .fe{stroke-dasharray:4000;animation:wiredraw .65s var(--ease) both}
@keyframes wiredraw{from{stroke-dashoffset:4000;opacity:.15}to{stroke-dashoffset:0;opacity:1}}
.docrow.rel{cursor:default;border-style:dashed;background:#fff}
/* ---- named node groups (visual layer) ---- */
#groups{position:absolute;left:0;top:0;right:0;bottom:0;pointer-events:none}
.fgrp{position:absolute;border-radius:18px;border:1.5px dashed;pointer-events:auto;cursor:grab}.fgrp.grabbing{cursor:grabbing}
.fgrp .glab{position:absolute;top:8px;left:12px;pointer-events:auto;cursor:pointer;background:#fff;border:1.5px solid;border-radius:999px;font-weight:800;font-size:11px;padding:3px 11px;box-shadow:var(--sh);font-family:var(--ui);white-space:nowrap;max-width:420px;overflow:hidden;text-overflow:ellipsis}
.fnode.msel{border-color:#8b5cf6;box-shadow:0 0 0 3px rgba(139,92,246,.20)}
.gswatches{display:flex;gap:6px;flex-wrap:wrap}
.gsw{width:22px;height:22px;border-radius:50%;cursor:pointer;border:2px solid transparent;display:inline-block;transition:transform .15s}
.gsw:hover{transform:scale(1.15)}
.gsw.on{border-color:var(--ink)}
#btngroup{display:none}
/* dashed related-knowledge links (router scope): a second link layer, never parent-child */
.frel{fill:none;stroke:#8b5cf6;stroke-width:1.6;stroke-dasharray:5 5;opacity:.5;pointer-events:none;transition:opacity .15s}
.frel.sel{stroke-width:2.4;opacity:.95}
.frel.dim{opacity:.06}
.frehit{fill:none;stroke:#000;stroke-opacity:0;stroke-width:14;cursor:pointer;pointer-events:stroke}
.ftmp.rel{stroke:#8b5cf6;stroke-dasharray:5 5}
/* ---- doc editor: live char counter + restorable version history ---- */
.dcount{float:right;color:var(--muted);font-weight:650;font-variant-numeric:tabular-nums}
.fbtn:disabled{opacity:.4;cursor:default;transform:none;box-shadow:none}
.fbtn:disabled:hover{border-color:var(--line2);color:var(--text);transform:none}
.vlist{display:flex;flex-direction:column;gap:5px}
.vrow{display:flex;align-items:center;gap:8px;background:var(--surface2);border:1px dashed var(--line2);border-radius:9px;padding:6px 9px;cursor:pointer;transition:all .18s var(--ease);font-size:11px}
.vrow:hover{border-color:var(--ink2);border-style:solid;transform:translateX(2px);background:#fff}
.vrow b{color:var(--ink);flex:none;font-weight:800}
.vrow small{color:var(--muted);font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
"""

# ------------------------------------------------------------------------------ canvas JS
CANVAS_JS = """
(function(){
const DATA = __PAYLOAD__;
const NW = 220, NH = 64;
const pal = document.getElementById('pal');
const inner = document.getElementById('inner');
const cv = document.getElementById('cv');
const eSvg = document.getElementById('edges');
const drawer = document.getElementById('drawer');
const toast = document.getElementById('fctoast');
const world = document.getElementById('world');
/* restore the frame height immediately so a rebuilt canvas never flashes at the default height */
try { const _fe = window.frameElement; if (_fe && window.parent.__om_h) _fe.style.height = window.parent.__om_h + 'px'; } catch(err) {}
const KINDS = {
  topic:        {label: 'Topic node', icon: __I_TOPIC__, color: '#1e5f4e',
                 desc: 'A knowledge level or subject - link it under another node and attach documents'},
  instructions: {label: 'Agent instructions', icon: __I_INSTR__, color: '#d97706',
                 desc: 'Operating instructions fed to the agent as its system prompt'}
};
const state = {nodes: DATA.nodes, edges: DATA.edges, groups: DATA.groups || [], relates: DATA.relates || [], selGrp: null, multi: [], selectMode: false, grpFilter: null,
               sel: null, selEdge: null, selRel: null, tmp: null, zoom: 1, px: 0, py: 0,
               deleted: [], attach: null, delDoc: null, files: null, editDoc: null};
let syncT = null, pendingAttach = null;
const fileInput = document.getElementById('fdfile');
fileInput.addEventListener('change', function(){
  const list = Array.prototype.slice.call(fileInput.files || []);
  if (!list.length || !pendingAttach) return;
  const tooBig = list.filter(function(f){ return f.size > 6 * 1024 * 1024; });
  const ok = list.filter(function(f){ return f.size <= 6 * 1024 * 1024; });
  if (tooBig.length) toastMsg(tooBig.length + ' file(s) skipped - over the 6 MB in-canvas limit');
  if (!ok.length) return;
  let left = ok.length; const files = [];
  function flush(){ showStorageFlow(files.length === 1 ? files[0].name : files.length + ' file(s)'); state.files = files; state.attach = pendingAttach; pendingAttach = null; commit('uploading ' + files.length + ' file(s)...'); }
  ok.forEach(function(f){
    const fr = new FileReader();
    fr.onload = function(){ try { files.push({name: f.name, data: String(fr.result).split(',')[1] || ''}); } catch(err){}
      if (--left === 0 && files.length) flush(); };
    fr.onerror = function(){ if (--left === 0 && files.length) flush(); };
    fr.readAsDataURL(f);
  });
});

function esc(s){ return String(s == null ? '' : s).replace(/[&<>"']/g, function(c){ return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]; }); }
function rid(p){ return p + Math.random().toString(36).slice(2, 7); }
function nodeById(id){ for (var i = 0; i < state.nodes.length; i++){ if (state.nodes[i].id === id) return state.nodes[i]; } return null; }
function edgeKey(e){ return e.from + '>' + e.to; }
function toastMsg(t){ toast.textContent = t; toast.classList.add('on'); clearTimeout(toastMsg._t); toastMsg._t = setTimeout(function(){ toast.classList.remove('on'); }, 1600); }

function headColor(n){ return n.color || (KINDS[n.kind] ? KINDS[n.kind].color : '#1e5f4e'); }
function kindIcon(n){ return KINDS[n.kind] ? KINDS[n.kind].icon : KINDS.topic.icon; }

function preview(n){
  if (n.kind === 'instructions') return (n.text || 'no instructions yet').slice(0, 48);
  if (n.docCount) return n.docCount + ' document' + (n.docCount > 1 ? 's' : '') + ' attached';
  return (n.desc || 'no description').slice(0, 48);
}

function drawTmp(){
  let t = document.getElementById('ftmp');
  if (!state.tmp){ if (t) t.remove(); return; }
  if (!t){ t = document.createElementNS('http://www.w3.org/2000/svg', 'path'); t.id = 'ftmp'; t.style.pointerEvents = 'none'; eSvg.appendChild(t); }
  t.setAttribute('class', state.tmp && state.tmp.rel ? 'ftmp rel' : 'ftmp');
  const f = nodeById(state.tmp.from); if (!f) return;
  const x1 = f.x + NW, y1 = f.y + NH / 2, x2 = state.tmp.x, y2 = state.tmp.y, mx = (x1 + x2) / 2;
  t.setAttribute('d', 'M' + x1 + ',' + y1 + ' C' + mx + ',' + y1 + ' ' + mx + ',' + y2 + ' ' + x2 + ',' + y2);
}

function renderEdges(){
  const gfE = state.groups.filter(function(g){ return g.id === state.grpFilter; })[0];
  while (eSvg.firstChild) eSvg.removeChild(eSvg.firstChild);
  state.edges.forEach(function(e){
    const a = nodeById(e.from), b = nodeById(e.to); if (!a || !b) return;
    const dimE = gfE && !((gfE.members || []).indexOf(e.from) >= 0 && (gfE.members || []).indexOf(e.to) >= 0);
    const x1 = a.x + NW, y1 = a.y + NH / 2, x2 = b.x, y2 = b.y + NH / 2, mx = (x1 + x2) / 2;
    const p = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    p.setAttribute('d', 'M' + x1 + ',' + y1 + ' C' + mx + ',' + y1 + ' ' + mx + ',' + y2 + ' ' + x2 + ',' + y2);
    p.setAttribute('class', 'fe' + (state.selEdge === edgeKey(e) ? ' sel' : '') + (dimE ? ' dim' : ''));
    const eT = document.createElementNS('http://www.w3.org/2000/svg', 'title');
    eT.textContent = (a ? (a.name || 'Untitled') : '?') + ' \u2192 ' + (b ? (b.name || 'Untitled') : '?') + ' - click to remove this link';
    const key = edgeKey(e);
    const pick = function(ev){ state.selEdge = key; state.sel = null; edgeDrawer(e); renderAll(); ev.stopPropagation(); ev.preventDefault(); };
    p.addEventListener('pointerdown', pick);
    /* fat invisible hit area so the thin wire is easy to hover and click */
    const hit = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    hit.setAttribute('d', p.getAttribute('d')); hit.setAttribute('class', 'fehit');
    hit.addEventListener('pointerdown', pick);
    /* floating delete button - follows the hover point along the wire (offset
       perpendicular so the pointer can move onto it); one click breaks the link */
    const g = document.createElementNS('http://www.w3.org/2000/svg', 'g');
    g.setAttribute('class', 'fdel' + (state.selEdge === key ? ' on' : ''));
    g.setAttribute('transform', 'translate(' + mx + ',' + ((y1 + y2) / 2) + ')');
    const c = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
    c.setAttribute('r', 9);
    const xd = document.createElementNS('http://www.w3.org/2000/svg', 'text');
    xd.textContent = '\u2715'; xd.setAttribute('text-anchor', 'middle'); xd.setAttribute('y', 4);
    g.appendChild(c); g.appendChild(xd);
    let gTO = null, gHot = false;
    const show = function(){ clearTimeout(gTO); g.classList.add('on'); };
    const hide = function(){ clearTimeout(gTO); gTO = setTimeout(function(){ if (!gHot && state.selEdge !== key) g.classList.remove('on'); }, 260); };
    /* nearest point on the bezier (found by sampling) + a perpendicular offset,
       so the X tracks the cursor along the wire but stays clickable */
    const gMove = function(ev){
      if (gHot) return;
      const rct = world.getBoundingClientRect();
      const mX = (ev.clientX - rct.left) / state.zoom, mY = (ev.clientY - rct.top) / state.zoom;
      let bt = 0, bd = Infinity, fx = x1, fy = y1;
      for (let i = 0; i <= 16; i++){
        const t = i / 16, u = 1 - t;
        const qx = u * u * u * x1 + 3 * u * u * t * mx + 3 * u * t * t * mx + t * t * t * x2;
        const qy = u * u * u * y1 + 3 * u * u * t * y1 + 3 * u * t * t * y2 + t * t * t * y2;
        const dd = (qx - mX) * (qx - mX) + (qy - mY) * (qy - mY);
        if (dd < bd){ bd = dd; bt = t; fx = qx; fy = qy; }
      }
      const u2 = 1 - bt;
      const vx = 3 * u2 * u2 * (mx - x1) + 3 * bt * bt * (x2 - mx);
      const vy = 6 * u2 * bt * (y2 - y1);
      const vl = Math.sqrt(vx * vx + vy * vy) || 1;
      g.setAttribute('transform', 'translate(' + (fx + vy / vl * 18) + ',' + (fy - vx / vl * 18) + ')');
    };
    hit.addEventListener('mouseenter', function(ev){ show(); gMove(ev); });
    hit.addEventListener('mousemove', gMove);
    hit.addEventListener('mouseleave', hide);
    p.addEventListener('mouseenter', function(ev){ show(); gMove(ev); });
    p.addEventListener('mousemove', gMove);
    p.addEventListener('mouseleave', hide);
    g.addEventListener('mouseenter', function(){ gHot = true; clearTimeout(gTO); });
    g.addEventListener('mouseleave', function(){ gHot = false; hide(); });
    g.addEventListener('pointerdown', function(ev){
      state.edges = state.edges.filter(function(ed){ return !(ed.from === e.from && ed.to === e.to); });
      state.selEdge = null; commit('link removed');
      ev.stopPropagation(); ev.preventDefault();
    });
    eSvg.appendChild(p); eSvg.appendChild(hit); eSvg.appendChild(g);
  });
  /* dashed related-knowledge links: a SECOND link layer (router scope) - drawn from
     state.relates, clickable like parent wires, removable from the drawer or the X */
  state.relates.forEach(function(r){
    const a = nodeById(r.from), b = nodeById(r.to); if (!a || !b || a === b) return;
    const dimR = gfE && !((gfE.members || []).indexOf(r.from) >= 0 && (gfE.members || []).indexOf(r.to) >= 0);
    const rk = r.from + '>' + r.to;
    const x1 = a.x + NW / 2, y1 = a.y + NH / 2, x2 = b.x + NW / 2, y2 = b.y + NH / 2;
    const rp = document.createElementNS('http://www.w3.org/2000/svg', 'line');
    rp.setAttribute('x1', x1); rp.setAttribute('y1', y1);
    rp.setAttribute('x2', x2); rp.setAttribute('y2', y2);
    rp.setAttribute('class', 'frel' + (state.selRel === rk ? ' sel' : '') + (dimR ? ' dim' : ''));
    const rPick = function(ev){ state.selRel = rk; state.sel = null; state.selEdge = null; relDrawer(r); renderAll(); ev.stopPropagation(); ev.preventDefault(); };
    const rHit = document.createElementNS('http://www.w3.org/2000/svg', 'line');
    rHit.setAttribute('x1', x1); rHit.setAttribute('y1', y1);
    rHit.setAttribute('x2', x2); rHit.setAttribute('y2', y2);
    rHit.setAttribute('class', 'frehit');
    rHit.addEventListener('pointerdown', rPick);
    /* floating delete button - follows the hover point, same pattern as the parent wires */
    const rg = document.createElementNS('http://www.w3.org/2000/svg', 'g');
    rg.setAttribute('class', 'fdel' + (state.selRel === rk ? ' on' : ''));
    rg.setAttribute('transform', 'translate(' + ((x1 + x2) / 2) + ',' + ((y1 + y2) / 2) + ')');
    const rc = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
    rc.setAttribute('r', 9);
    const rx = document.createElementNS('http://www.w3.org/2000/svg', 'text');
    rx.textContent = '\u2715'; rx.setAttribute('text-anchor', 'middle'); rx.setAttribute('y', 4);
    rg.appendChild(rc); rg.appendChild(rx);
    let rTO = null, rHot = false;
    const rShow = function(){ clearTimeout(rTO); rg.classList.add('on'); };
    const rHide = function(){ clearTimeout(rTO); rTO = setTimeout(function(){ if (!rHot && state.selRel !== rk) rg.classList.remove('on'); }, 260); };
    /* the delete X tracks the cursor along the line, offset perpendicular so the
       pointer can move onto it - it freezes while hovered, click to remove */
    const rMove = function(ev){
      if (rHot) return;
      const rct = world.getBoundingClientRect();
      const mX = (ev.clientX - rct.left) / state.zoom, mY = (ev.clientY - rct.top) / state.zoom;
      const rdx = x2 - x1, rdy = y2 - y1, rl2 = rdx * rdx + rdy * rdy || 1;
      let rt = ((mX - x1) * rdx + (mY - y1) * rdy) / rl2;
      rt = Math.max(0, Math.min(1, rt));
      const rl = Math.sqrt(rl2);
      rg.setAttribute('transform', 'translate(' + (x1 + rt * rdx + rdy / rl * 18) + ',' + (y1 + rt * rdy - rdx / rl * 18) + ')');
    };
    rHit.addEventListener('mouseenter', function(ev){ rShow(); rMove(ev); });
    rHit.addEventListener('mousemove', rMove);
    rHit.addEventListener('mouseleave', rHide);
    rg.addEventListener('mouseenter', function(){ rHot = true; clearTimeout(rTO); });
    rg.addEventListener('mouseleave', function(){ rHot = false; rHide(); });
    rg.addEventListener('pointerdown', function(ev){
      state.relates = state.relates.filter(function(x){ return !(x.from === r.from && x.to === r.to); });
      state.selRel = null; commit('related link removed');
      ev.stopPropagation(); ev.preventDefault();
    });
    eSvg.appendChild(rp); eSvg.appendChild(rHit); eSvg.appendChild(rg);
  });
  drawTmp();
  renderGroups();
}

function renderNodes(){
  Array.prototype.slice.call(world.querySelectorAll('.fnode')).forEach(function(el){ el.remove(); });
  const gf = state.groups.filter(function(g){ return g.id === state.grpFilter; })[0];
  const gmem = gf ? (gf.members || []) : null;
  state.nodes.forEach(function(n, i){
    const el = document.createElement('div');
    el.className = 'fnode' + (state.sel === n.id ? ' sel' : '') + (state.multi.indexOf(n.id) >= 0 ? ' msel' : '') + (gmem && gmem.indexOf(n.id) < 0 ? ' dim' : '');
    el.style.animationDelay = Math.min(i * 12, 260) + 'ms';
    el.style.left = (n.x | 0) + 'px'; el.style.top = (n.y | 0) + 'px'; el.dataset.id = n.id;
    el.title = (n.name || 'Untitled') + (n.desc ? ' - ' + n.desc : (n.kind === 'instructions' && n.text ? ' - ' + n.text.slice(0, 80) : '')) + ' (click to open, drag to move)';
    el.innerHTML = '<div class="fnhead" style="background:' + headColor(n) + '"><span class="fnico">' + kindIcon(n) +
      '</span><span class="fntitle">' + esc(n.name || 'Untitled') + '</span>' +
      (n.kind === 'topic' ? '<span class="badge lv" title="Level ' + ((n.level || 0) + 1) + ' in the graph - the header colour codes the level">L' + ((n.level || 0) + 1) + '</span>' : '') +
      (n.kind === 'topic' && n.docCount ? '<span class="badge" title="' + n.docCount + ' document(s) attached - open the node to manage them">' + n.docCount + '</span>' : '') +
      (n.kind === 'instructions' && (n.text || '').trim() ? '<span class="badge" title="instructions saved in kb.json - they steer the agent">📝</span>' : '') + '</div>' +
      '<div class="fnbody"><small>' + esc(preview(n)) + '</small></div>' +
      '<div class="port in" title="incoming link: another node connects here"></div>' +
      '<div class="port out" title="drag onto another node to link it underneath - a STRUCTURE link (who is whose child)"></div>' +
    '<div class="port out2" title="drag onto another node to link RELATED knowledge - dashed purple, both branches are routed together"></div>';
    /* double-click = quick rename: opens the drawer with the name pre-selected */
    el.addEventListener('dblclick', function(ev){
      nodeDrawer(n);
      const nm = drawer.querySelector('[data-k="name"]');
      if (nm){ nm.focus(); nm.select(); }
      ev.stopPropagation(); ev.preventDefault();
    });
    world.appendChild(el);
  });
  renderEdges();
        /* keep the camera across re-renders: restoring the exact previous pan/zoom
           (instead of auto-fitting) removes the jump/flicker when a node is added or moved.
           READ IT BEFORE fitCanvas() - applyZoom WRITES __om_cam, so on a fresh mount
           (e.g. coming back from the Chat tab) the default top-left camera used to
           overwrite the saved one first, and "restoring" it pinned the graph off-centre
           (cut off at the top, dead space below). The saved camera is also only trusted
           when the canvas box matches the one it was captured in; otherwise auto-fit.
           HIDDEN-TAB GUARD: a fresh mount can happen while the Designer tab is HIDDEN
           (a Chat rerun rebuilds this iframe) - then cv is a 0x0 box and every fit
           number below is garbage, which left the graph crammed top-left with dead
           space once the tab came back. The camera decision is therefore DEFERRED
           until the canvas box is real (ResizeObserver / resize / timed retries). */
        initCamera();
}

/* restore-or-fit the camera ONCE per canvas mount - and only once the canvas box has
   real dimensions. While the iframe is hidden (the user is on the Chat tab) every
   number below would be garbage, so initCamera parks itself until the box appears. */
var camInitDone = false;
function initCamera(){
  if (camInitDone) return;
  if (cv.clientWidth < 60 || cv.clientHeight < 60){
    if (!initCamera._armed){
      initCamera._armed = true;
      try { new ResizeObserver(function(){ initCamera(); }).observe(cv); } catch(err) {}
      window.addEventListener('resize', initCamera);
      setTimeout(initCamera, 250); setTimeout(initCamera, 800); setTimeout(initCamera, 1600);
    }
    return;
  }
  camInitDone = true;
  var cam = null;
  try { cam = window.parent.__om_cam; } catch(err) {}
  var camBoxOk = cam && Math.abs((cam.w || 0) - cv.clientWidth) < 48 && Math.abs((cam.h || 0) - cv.clientHeight) < 48;
  if (cam && typeof cam.zoom === 'number' && camBoxOk){
    state.zoom = Math.min(MAXZ, Math.max(MINZ, cam.zoom));
    state.px = cam.px; state.py = cam.py;
    applyZoom();
  } else {
    fitCanvas();
    setTimeout(function(){ document.getElementById('fitview').click(); }, 100);
    setTimeout(function(){ document.getElementById('fitview').click(); }, 420);
  }
}

function renderAll(){ renderNodes(); }

/* size the canvas surface to the (zoomed) graph; zoom scales the #world layer */
const MINZ = 0.3, MAXZ = 2.5;
function contentBounds(){
  let maxX = 0, maxY = 0;
  state.nodes.forEach(function(n){ maxX = Math.max(maxX, n.x + NW + 80); maxY = Math.max(maxY, n.y + NH + 80); });
  return {w: maxX || 400, h: maxY || 300};
}
function applyZoom(){
  const b = contentBounds();
  world.style.width = b.w + 'px'; world.style.height = b.h + 'px';
  inner.style.transform = 'translate(' + (state.px | 0) + 'px,' + (state.py | 0) + 'px) scale(' + state.zoom + ')';
  cv.style.backgroundSize = (26 * state.zoom) + 'px ' + (26 * state.zoom) + 'px';
  cv.style.backgroundPosition = (state.px | 0) + 'px ' + (state.py | 0) + 'px';
  const zv = document.getElementById('zoomval');
  if (zv) zv.textContent = Math.round(state.zoom * 100) + '%';
  /* never write the shared camera while the canvas box is 0 (tab hidden) - the next
     mount trusts __om_cam only when its box matches, but a 0x0 entry is pure garbage */
  try { if (cv.clientWidth && cv.clientHeight) window.parent.__om_cam = {zoom: state.zoom, px: state.px, py: state.py, w: cv.clientWidth, h: cv.clientHeight}; } catch(err) {}
}
function fitCanvas(){ applyZoom(); }
window.addEventListener('resize', fitCanvas);

/* zoom in/out around a point (ctrl + scroll on the canvas, or the +/- buttons) */
function zoomAt(px, py, factor){
  const nz = Math.min(MAXZ, Math.max(MINZ, state.zoom * factor));
  if (nz === state.zoom) return;
  const r = cv.getBoundingClientRect();
  const ox = px - r.left, oy = py - r.top;
  const k = nz / state.zoom;
  state.px = ox - (ox - state.px) * k;
  state.py = oy - (oy - state.py) * k;
  state.zoom = nz; applyZoom();
}
cv.addEventListener('wheel', function(ev){
  if (!(ev.ctrlKey || ev.metaKey)) return;
  ev.preventDefault();
  zoomAt(ev.clientX, ev.clientY, ev.deltaY < 0 ? 1.12 : 1 / 1.12);
}, {passive: false});
document.getElementById('zoomin').addEventListener('click', function(){
  const r = cv.getBoundingClientRect(); inner.classList.add('anim'); zoomAt(r.left + r.width / 2, r.top + r.height / 2, 1.2); setTimeout(function(){ inner.classList.remove('anim'); }, 440);
});
document.getElementById('zoomout').addEventListener('click', function(){
  const r = cv.getBoundingClientRect(); inner.classList.add('anim'); zoomAt(r.left + r.width / 2, r.top + r.height / 2, 1 / 1.2); setTimeout(function(){ inner.classList.remove('anim'); }, 440);
});

function commit(msg){
  renderAll();
  clearTimeout(syncT); syncT = setTimeout(push, 380);
  if (msg) toastMsg(msg);
}

function push(){
  const payload = {rev: Date.now(),
    nodes: state.nodes.map(function(n){ return {id: n.id, kind: n.kind, name: n.name, desc: n.desc, text: n.text, x: n.x, y: n.y}; }),
    edges: state.edges.map(function(e){ return {from: e.from, to: e.to}; }),
    relates: state.relates.map(function(r){ return {from: r.from, to: r.to}; }),
    groups: state.groups.map(function(g){ return {id: g.id, name: g.name, color: g.color, members: g.members}; }),
    deleted: state.deleted, attach: state.attach, delDoc: state.delDoc,
    files: state.files, editDoc: state.editDoc};
  histPush();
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
  state.attach = null; state.delDoc = null; state.deleted = [];
  state.files = null; state.editDoc = null;
}

/* ---- node dragging + selection (selection never rebuilds nodes, so the dragged
   element stays live and the move is smooth instead of jumping on release) ---- */
function updateSel(){
  Array.prototype.slice.call(world.querySelectorAll('.fnode')).forEach(function(el){
    el.classList.toggle('sel', el.dataset.id === state.sel);
    el.classList.toggle('msel', state.multi.indexOf(el.dataset.id) >= 0);
  });
  renderEdges();
}
inner.addEventListener('pointerdown', function(ev){
  const port = ev.target.closest ? ev.target.closest('.port') : null;
  const nodeEl = ev.target.closest ? ev.target.closest('.fnode') : null;
  if (!nodeEl || port) return;
  const n = nodeById(nodeEl.dataset.id); if (!n) return;
  if (ev.shiftKey || ev.ctrlKey || ev.metaKey || state.selectMode){
    /* shift/ctrl-click - or a click in select mode - toggles the node in the
       multi-selection for grouping; dragging still works while selecting */
    const mi = state.multi.indexOf(n.id);
    if (mi >= 0) state.multi.splice(mi, 1); else state.multi.push(n.id);
    state.sel = null; state.selEdge = null; drawer.style.display = 'none';
    updateSel(); updateGroupBtn();
  } else {
    if (state.multi.length){ state.multi = []; updateSel(); updateGroupBtn(); }
    if (state.sel !== n.id){ state.sel = n.id; state.selEdge = null; nodeDrawer(n); updateSel(); }
  }
  const r = world.getBoundingClientRect();
  const ox = (ev.clientX - r.left) / state.zoom - n.x, oy = (ev.clientY - r.top) / state.zoom - n.y;
  nodeEl.style.zIndex = 2;
  function move(e){ n.x = Math.round((e.clientX - r.left) / state.zoom - ox); n.y = Math.round((e.clientY - r.top) / state.zoom - oy);
    nodeEl.style.left = n.x + 'px'; nodeEl.style.top = n.y + 'px'; renderEdges(); }
  function up(){ window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up);
    nodeEl.style.zIndex = ''; commit('moved'); }
  window.addEventListener('pointermove', move); window.addEventListener('pointerup', up);
  ev.preventDefault();
});

/* ---- background: drag to pan in any direction; a plain click deselects ---- */
cv.addEventListener('pointerdown', function(ev){
  if (ev.button === 2) return;
  if (ev.target.closest && (ev.target.closest('.fnode') || ev.target.closest('.port') ||
      ev.target.closest('.fgrp') || ev.target.closest('#drawer') || ev.target.closest('#zoomctrl') || ev.target.closest('#fitview'))) return;
  const sx = state.px, sy = state.py, mx = ev.clientX, my = ev.clientY;
  let moved = false;
  function move(e){ const dx = e.clientX - mx, dy = e.clientY - my;
    if (!moved && Math.abs(dx) + Math.abs(dy) > 4){ moved = true; cv.classList.add('panning'); }
    if (moved){ state.px = sx + dx; state.py = sy + dy; applyZoom(); } }
  function up(){ window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up);
    cv.classList.remove('panning');
    if (!moved && (state.sel || state.selEdge)){ state.sel = null; state.selEdge = null; drawer.style.display = 'none'; renderAll(); } }
  window.addEventListener('pointermove', move); window.addEventListener('pointerup', up);
  ev.preventDefault();
});

/* ---- wire dragging: the main dot links a child (A -> B means B.parent = A);
   the purple dot (or Alt-drag) links RELATED knowledge instead ---- */
inner.addEventListener('pointerdown', function(ev){
  const port = ev.target.closest ? (ev.target.closest('.port.out') || ev.target.closest('.port.out2')) : null; if (!port) return;
  const fromEl = port.closest('.fnode'); const from = fromEl.dataset.id;
  const r = world.getBoundingClientRect();
  state.tmp = {from: from, x: (ev.clientX - r.left) / state.zoom, y: (ev.clientY - r.top) / state.zoom,
               rel: !!(ev.altKey || port.classList.contains('out2'))};
  port.classList.add('drag'); drawTmp();
  function move(e){ if (!state.tmp) return; state.tmp.x = (e.clientX - r.left) / state.zoom; state.tmp.y = (e.clientY - r.top) / state.zoom; drawTmp(); }
  function up(e){
    window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up);
    port.classList.remove('drag');
    const wasRel = !!(state.tmp && state.tmp.rel);
    state.tmp = null; drawTmp();
    const under = document.elementFromPoint(e.clientX, e.clientY);
    const target = under && under.closest ? under.closest('.fnode') : null;
    if (!target) return;
    const to = target.dataset.id, tnode = nodeById(to);
    if (to === from || !tnode) return;
    if (wasRel){
      /* alt-drag = related knowledge: a dashed purple link, a second layer that never
         changes parents - both branches are routed together when either is matched */
      if (state.relates.some(function(x){ return x.from === from && x.to === to; })){ toastMsg('these nodes are already related-linked'); return; }
      state.relates.push({from: from, to: to});
      state.selRel = from + '>' + to; state.sel = null; state.selEdge = null;
      commit('related link added - both branches are routed together');
      return;
    }
    if (tnode.root){ toastMsg('the root node cannot be linked under another node'); return; }
    state.edges = state.edges.filter(function(ed){ return ed.to !== to; });
    state.edges.push({from: from, to: to});
    state.sel = to; state.selEdge = null; nodeDrawer(tnode);
    commit('linked - children are matched together with the parent');
  }
  window.addEventListener('pointermove', move); window.addEventListener('pointerup', up);
  ev.preventDefault(); ev.stopPropagation();
});

/* ---- palette: click a node type to add it ---- */
Object.keys(KINDS).forEach(function(t){
  const b = KINDS[t];
  const chip = document.createElement('div');
  chip.className = 'pchip ripple'; chip.dataset.kind = t;
  chip.innerHTML = '<span class="pi" style="background:' + b.color + '">' + b.icon + '</span><div><b>' + b.label + '</b><small>' + b.desc + '</small></div>';
  chip.title = b.desc + ' - click to add one to the canvas';
  pal.appendChild(chip);
});

pal.addEventListener('pointerdown', function(ev){
  const chip = ev.target.closest ? ev.target.closest('.pchip') : null; if (!chip) return;
  const kind = chip.dataset.kind;
  /* place the new node right where the user is looking: the centre of the visible canvas,
     with a little jitter so back-to-back adds do not stack exactly on top of each other */
  const wr = world.getBoundingClientRect(), cr = cv.getBoundingClientRect();
  const nx = Math.round((cr.left + cr.width / 2 - wr.left) / state.zoom - NW / 2 + (Math.random() * 120 - 60));
  const ny = Math.round((cr.top + cr.height * 0.4 - wr.top) / state.zoom - NH / 2 + (Math.random() * 90 - 45));
  const n = {id: rid(kind === 'instructions' ? 'i_' : 't_'), kind: kind,
            name: 'New ' + (kind === 'instructions' ? 'instructions' : 'topic'),
            desc: '', text: '', docs: [], docCount: 0, x: nx, y: ny,
            color: KINDS[kind].color, root: false};
  state.nodes.push(n); state.sel = n.id; state.selEdge = null; nodeDrawer(n);
  commit('added - rename it in the drawer');
});

/* ---- mini storage-flow animation: file -> parsed -> embedded -> kb.json ---- */
function showStorageFlow(label){
  const stages = [['📄', label], ['⚙', 'parsed'], ['✨', 'embedded'], ['💾', 'kb.json']];
  let host = document.getElementById('sflow');
  if (!host){ host = document.createElement('div'); host.id = 'sflow'; host.className = 'sflow'; drawer.appendChild(host); }
  host.innerHTML = stages.map(function(s, i){
    return (i ? '<span class="ar">→</span>' : '') + '<span class="schip stg" id="sfg' + i + '">' + s[0] + ' <span>' + esc(s[1]) + '</span></span>';
  }).join('');
  stages.forEach(function(s, i){
    setTimeout(function(){ const el = document.getElementById('sfg' + i); if (el) el.classList.add('on'); }, 120 + i * 420);
  });
}

/* ---- named node groups: a visual box around a set of nodes (labels + tint only -
   it never changes parents, routing or embeddings; it just makes the canvas readable) ---- */
const GRP_COLORS = ['#8b5cf6', '#0ea5e9', '#f59e0b', '#10b981', '#ef4444', '#64748b'];
function renderGroups(){
  let host = document.getElementById('groups');
  if (!host){ host = document.createElement('div'); host.id = 'groups'; world.insertBefore(host, eSvg); }
  while (host.firstChild) host.removeChild(host.firstChild);
  state.groups.forEach(function(g){
    const mem = (g.members || []).map(nodeById).filter(Boolean);
    if (!mem.length) return;
    let minX = 1e9, minY = 1e9, maxX = -1e9, maxY = -1e9;
    mem.forEach(function(n){ minX = Math.min(minX, n.x); minY = Math.min(minY, n.y);
      maxX = Math.max(maxX, n.x + NW); maxY = Math.max(maxY, n.y + NH); });
    const pad = 26, ptop = 50, col = g.color || '#8b5cf6';
    const el = document.createElement('div'); el.className = 'fgrp' + (state.grpFilter && g.id !== state.grpFilter ? ' dim' : '');
    el.style.left = (minX - pad) + 'px'; el.style.top = (minY - ptop) + 'px';
    el.style.width = (maxX - minX + pad * 2) + 'px'; el.style.height = (maxY - minY + ptop + pad) + 'px';
    el.style.borderColor = col; el.style.background = col + '12';
    el.title = g.name + ' - ' + mem.length + ' node(s) - drag the box background to move the whole group';
    if (state.selGrp === g.id){ el.style.borderStyle = 'solid'; el.style.boxShadow = '0 0 0 3px ' + col + '22'; }
    const lab = document.createElement('span'); lab.className = 'glab';
    lab.style.borderColor = col; lab.style.color = col;
    lab.textContent = '\u29C9 ' + g.name + ' (' + mem.length + ')';
    lab.title = g.name + ' - click to rename, recolour or delete the group';
    lab.addEventListener('pointerdown', function(ev){
      state.selGrp = g.id;
      groupDrawer(state.groups.filter(function(x){ return x.id === g.id; })[0]);
      ev.stopPropagation(); ev.preventDefault();
    });
    /* double-click the label = toggle the group filter (only this group stands out) */
    lab.addEventListener('dblclick', function(ev){
      const on = state.grpFilter === g.id;
      setGrpFilter(on ? null : g.id);
      toastMsg(on ? 'group filter cleared' : 'filtering on ' + g.name + ' - Esc or the red chip clears it');
      ev.stopPropagation(); ev.preventDefault();
    });
    /* drag the box background = move the whole group: every member node follows,
       edges re-render live, and positions sync back into the kb layout on release */
    el.addEventListener('pointerdown', function(ev){
      if (ev.button === 2) return;
      if (ev.target.closest && ev.target.closest('.glab')) return;
      const sx = ev.clientX, sy = ev.clientY;
      const start = mem.map(function(n){ return {n: n, x: n.x, y: n.y}; });
      const bx = parseFloat(el.style.left), by = parseFloat(el.style.top);
      let moved = false;
      el.classList.add('grabbing');
      function mv(e){
        const dx = (e.clientX - sx) / state.zoom, dy = (e.clientY - sy) / state.zoom;
        if (!moved && Math.abs(e.clientX - sx) + Math.abs(e.clientY - sy) > 4) moved = true;
        if (!moved) return;
        start.forEach(function(s){
          s.n.x = Math.round(s.x + dx); s.n.y = Math.round(s.y + dy);
          const nel = world.querySelector('.fnode[data-id="' + s.n.id + '"]');
          if (nel){ nel.style.left = s.n.x + 'px'; nel.style.top = s.n.y + 'px'; }
        });
        el.style.left = (bx + dx) + 'px'; el.style.top = (by + dy) + 'px';
        renderEdges();
      }
      function up(){
        window.removeEventListener('pointermove', mv); window.removeEventListener('pointerup', up);
        el.classList.remove('grabbing');
        if (moved) commit('group moved - every node in it came along');
      }
      window.addEventListener('pointermove', mv); window.addEventListener('pointerup', up);
      ev.preventDefault(); ev.stopPropagation();
    });
    el.appendChild(lab);
    host.appendChild(el);
  });
  renderLegend();
}
function updateGroupBtn(){
  const b = document.getElementById('btngroup');
  if (!b) return;
  /* NOTE: the stylesheet hides #btngroup, so an empty inline display would NOT reveal it -
     the toggle must set an explicit inline value to win over the CSS rule */
  if (state.selectMode || state.multi.length){
    b.style.display = 'inline-block';
    b.innerHTML = '\u29C9 Group' + (state.multi.length ? ' ' + state.multi.length : '');
    b.title = 'Draw a named box around the selected node(s)';
  } else { b.style.display = 'none'; }
}
/* ---- select mode: click nodes one by one to pick them, then hit Group ---- */
document.getElementById('btnselect').addEventListener('click', function(){
  state.selectMode = !state.selectMode;
  this.classList.toggle('on', state.selectMode);
  if (!state.selectMode){
    state.multi = [];
    state.sel = null; state.selEdge = null; drawer.style.display = 'none';
    updateSel();
  }
  updateGroupBtn();
  toastMsg(state.selectMode ? 'select mode: click the nodes to group, then hit Group' : 'select mode off');
});
/* ---- group filter: dim + blur everything that is not in the chosen group ---- */
function setGrpFilter(gid){
  state.grpFilter = gid;
  state.selGrp = gid || null;
  if (gid){ state.multi = []; updateGroupBtn(); }
  drawer.style.display = 'none';
  renderAll(); updateFltBtn();
}
function updateFltBtn(){
  const b = document.getElementById('btnflt');
  if (!b) return;
  const g = state.groups.filter(function(x){ return x.id === state.grpFilter; })[0];
  if (g){
    b.style.display = 'inline-block'; b.classList.add('on');
    b.innerHTML = '\u25C9 ' + esc(g.name) + ' \u2715';
    b.title = 'Group filter is ON - only ' + g.name + ' stands out. Click to clear (Esc also works).';
  } else { b.style.display = 'none'; b.classList.remove('on'); }
}
document.getElementById('btnflt').addEventListener('click', function(){
  setGrpFilter(null); toastMsg('group filter cleared');
});

/* ---- undo / redo: every commit snapshots the graph; Ctrl+Z walks back, Ctrl+Y forward.
   Deleted nodes come back as canvas nodes and re-sync to kb.json on the next commit
   (their attached docs are not resurrected - Python already moved them). ---- */
const HIST = []; let hIdx = -1, restoring = false, skipHist = false, legendOn = true;
function snapGraph(){
  return {list: state.nodes.slice(), pos: state.nodes.map(function(n){ return [n.x, n.y]; }),
          edges: state.edges.map(function(e){ return {from: e.from, to: e.to}; }),
          relates: state.relates.map(function(r){ return {from: r.from, to: r.to}; }),
          groups: JSON.parse(JSON.stringify(state.groups)), deleted: state.deleted.slice()};
}
function restoreGraph(s){
  state.nodes = s.list.slice();
  s.list.forEach(function(n, i){ n.x = s.pos[i][0]; n.y = s.pos[i][1]; });
  state.edges = s.edges.map(function(e){ return {from: e.from, to: e.to}; });
  state.relates = (s.relates || []).map(function(r){ return {from: r.from, to: r.to}; });
  state.groups = JSON.parse(JSON.stringify(s.groups));
  state.deleted = s.deleted.slice();
  state.sel = null; state.selEdge = null; state.selRel = null; state.selGrp = null; state.multi = [];
  drawer.style.display = 'none';
  updateGroupBtn(); updateFltBtn(); renderAll();
}
function updateUndoBtns(){
  const u = document.getElementById('btnundo'), r = document.getElementById('btnredo');
  if (u) u.disabled = hIdx <= 0;
  if (r) r.disabled = hIdx >= HIST.length - 1;
}
function histPush(){
  if (restoring || skipHist) return;
  HIST.splice(hIdx + 1);
  HIST.push(snapGraph());
  if (HIST.length > 60) HIST.shift();
  hIdx = HIST.length - 1;
  updateUndoBtns();
}
function doUndo(){
  if (hIdx <= 0){ toastMsg('nothing to undo'); return; }
  restoring = true; hIdx--; restoreGraph(HIST[hIdx]); restoring = false;
  skipHist = true; commit('undo'); skipHist = false;
  toastMsg('undone');
}
function doRedo(){
  if (hIdx >= HIST.length - 1){ toastMsg('nothing to redo'); return; }
  restoring = true; hIdx++; restoreGraph(HIST[hIdx]); restoring = false;
  skipHist = true; commit('redo'); skipHist = false;
  toastMsg('redone');
}
document.getElementById('btnundo').addEventListener('click', doUndo);
document.getElementById('btnredo').addEventListener('click', doRedo);
document.addEventListener('keydown', function(ev){
  const tag = document.activeElement ? document.activeElement.tagName : '';
  if (tag === 'INPUT' || tag === 'TEXTAREA') return;
  if ((ev.ctrlKey || ev.metaKey) && String(ev.key).toLowerCase() === 'z'){
    ev.preventDefault(); if (ev.shiftKey) doRedo(); else doUndo();
  } else if ((ev.ctrlKey || ev.metaKey) && String(ev.key).toLowerCase() === 'y'){
    ev.preventDefault(); doRedo();
  }
});

/* ---- group legend: one row per group, click = jump, double-click = filter ---- */
function renderLegend(){
  const lg = document.getElementById('legend');
  if (!lg) return;
  const btn = document.getElementById('btnlegend');
  if (!state.groups.length || !legendOn){
    lg.style.display = 'none';
    if (btn){ btn.classList.remove('on'); btn.innerHTML = '\u25A6 Groups'; }
    return;
  }
  if (btn){ btn.classList.add('on'); }
  lg.innerHTML = '<div class="lghead">Groups - click to jump, double-click to filter</div>' +
    state.groups.map(function(g){
      const dimd = state.grpFilter && g.id !== state.grpFilter;
      return '<div class="lgrow' + (dimd ? ' lgdim' : '') + '" data-lg="' + g.id + '" title="click to jump to ' + esc(g.name) + ', double-click to filter on it">' +
        '<span class="dot" style="background:' + (g.color || '#8b5cf6') + '"></span>' + esc(g.name || 'Group') +
        '<small>' + ((g.members || []).length) + '</small></div>';
    }).join('');
  Array.prototype.slice.call(lg.querySelectorAll('[data-lg]')).forEach(function(el){
    const g = state.groups.filter(function(x){ return x.id === el.dataset.lg; })[0]; if (!g) return;
    el.addEventListener('click', function(){ jumpToGroup(g); });
    el.addEventListener('dblclick', function(ev){
      const on = state.grpFilter === g.id;
      setGrpFilter(on ? null : g.id);
      toastMsg(on ? 'group filter cleared' : 'filtering on ' + g.name);
      ev.stopPropagation(); ev.preventDefault();
    });
  });
  lg.style.display = 'block';
}
document.getElementById('btnlegend').addEventListener('click', function(){
  legendOn = !legendOn; renderLegend();
  toastMsg(legendOn ? 'group legend on' : 'group legend hidden');
});
function groupDrawer(g, memberIds){
  drawer.style.display = 'block';
  const isNew = !g;
  g = g || {id: rid('g_'), name: '', color: GRP_COLORS[0], members: (memberIds || []).slice()};
  let curColor = g.color;
  const memNodes = (g.members || []).map(nodeById).filter(Boolean);
  let html = '<div class="fdhead"><span class="fdico" style="background:' + curColor + '">\u29C9</span>' +
    '<div><b>' + (isNew ? 'New group' : 'Edit group') + '</b><small>visual layer only - it does not change the graph</small></div></div>';
  html += '<div class="fdrow"><label>Group name</label><input type="text" id="gname" value="' + esc(g.name) + '" placeholder="e.g. Platform Landscape"/></div>';
  html += '<div class="fdrow"><label>Colour</label><div class="gswatches">' + GRP_COLORS.map(function(c){
    return '<span class="gsw' + (c === curColor ? ' on' : '') + '" data-c="' + c + '" style="background:' + c + '"></span>';
  }).join('') + '</div></div>';
  html += '<div class="fdrow"><label>Nodes in the group (' + memNodes.length + ') - click one to jump to it</label><div class="doclist">' +
    (memNodes.length ? memNodes.map(function(mn){
      return '<span class="docrow"><b data-goto="' + mn.id + '" title="jump to this node on the canvas">' + esc(mn.name || 'Untitled') + '</b><i data-grem="' + mn.id + '" title="remove this node from the group (the node itself stays)">\u2715</i></span>';
    }).join('') : '<small style="color:var(--muted);font-weight:600">none yet</small>') + '</div></div>';
  html += '<div class="fdbtns">' + (isNew ? '' : '<button class="fbtn danger" id="gdel" title="remove the box - the nodes themselves stay">Delete group</button>') +
    '<button class="fbtn wide" id="gsave" title="save the group box onto the canvas">' + (isNew ? 'Create group' : 'Save') + '</button></div>';
  html += (isNew ? '' : '<div class="fdbtns"><button class="fbtn wide" id="gflt" title="dim + blur everything except this group on the canvas">' + (state.grpFilter === g.id ? 'Clear the filter' : 'Filter to this group') + '</button></div>');
  html += '<div class="fdbtns"><button class="fbtn" id="gclose" title="close this panel">Done</button></div>';
  drawer.innerHTML = html;
  Array.prototype.slice.call(drawer.querySelectorAll('.gsw')).forEach(function(el){
    el.addEventListener('pointerdown', function(){
      curColor = el.dataset.c;
      Array.prototype.slice.call(drawer.querySelectorAll('.gsw')).forEach(function(x){ x.classList.toggle('on', x === el); });
    });
  });
  /* member chips: click a name to pan/zoom the canvas to that node and flash it */
  Array.prototype.slice.call(drawer.querySelectorAll('[data-goto]')).forEach(function(el){
    el.addEventListener('click', function(){
      const m = nodeById(el.dataset.goto); if (!m) return;
      const r = cv.getBoundingClientRect();
      inner.classList.add('anim');
      if (state.zoom < 0.8) state.zoom = 0.8;
      state.px = r.width / 2 - (m.x + NW / 2) * state.zoom;
      state.py = r.height / 2 - (m.y + NH / 2) * state.zoom;
      applyZoom();
      setTimeout(function(){ inner.classList.remove('anim'); }, 440);
      const nel = world.querySelector('.fnode[data-id="' + m.id + '"]');
      if (nel){ nel.classList.remove('flash'); void nel.offsetWidth; nel.classList.add('flash'); }
      state.sel = m.id; state.selEdge = null; updateSel();
    });
  });
  /* remove a single node from the group (the node itself stays on the canvas) */
  Array.prototype.slice.call(drawer.querySelectorAll('[data-grem]')).forEach(function(el){
    el.addEventListener('click', function(){
      g.members = (g.members || []).filter(function(m){ return m !== el.dataset.grem; });
      state.groups = state.groups.map(function(x){ return x.id === g.id ? g : x; });
      commit('node removed from the group');
      groupDrawer(g);
    });
  });
  const gnameIn = document.getElementById('gname');
  gnameIn.addEventListener('keydown', function(e){ if (e.key === 'Enter'){ document.getElementById('gsave').click(); } });
  document.getElementById('gsave').addEventListener('click', function(){
    const nm = (document.getElementById('gname').value || '').trim();
    if (!nm){ toastMsg('give the group a name first'); return; }
    if (isNew){
      state.groups.push({id: g.id, name: nm, color: curColor, members: g.members});
      state.multi = []; updateSel(); updateGroupBtn();
      state.selGrp = g.id; commit('group created');
    } else {
      g.name = nm; g.color = curColor;
      state.groups = state.groups.map(function(x){ return x.id === g.id ? g : x; });
      state.selGrp = g.id; commit('group updated'); renderAll();
    }
    const cur = state.groups.filter(function(x){ return x.id === g.id; })[0];
    if (cur) groupDrawer(cur);
  });
  const gd = document.getElementById('gdel');
  if (gd) gd.addEventListener('click', function(){
    state.groups = state.groups.filter(function(x){ return x.id !== g.id; });
    state.selGrp = null; drawer.style.display = 'none'; commit('group deleted');
  });
  const gflt = document.getElementById('gflt');
  if (gflt) gflt.addEventListener('click', function(){
    const on = state.grpFilter === g.id;
    setGrpFilter(on ? null : g.id);
    toastMsg(on ? 'group filter cleared' : 'filtering on ' + g.name + ' - Esc or the red chip clears it');
  });
  document.getElementById('gclose').addEventListener('click', function(){
    state.selGrp = null; drawer.style.display = 'none'; renderAll();
  });
}
document.getElementById('btngroup').addEventListener('click', function(){
  if (!state.multi.length){ toastMsg('shift-click the nodes to group first'); return; }
  groupDrawer(null, state.multi);
});

/* ---- node config drawer ---- */
function nodeDrawer(n){
  drawer.style.display = 'block';
  let html = '<div class="fdhead"><span class="fdico" style="background:' + headColor(n) + '">' + kindIcon(n) + '</span>' +
    '<div><b>' + esc(n.name || 'Untitled') + '</b><small>' + (n.kind === 'instructions' ? 'Agent instructions node' : (n.root ? 'Root topic node \u00b7 Level 1' : 'Topic node \u00b7 Level ' + ((n.level || 0) + 1))) + '</small></div></div>';
  html += '<div class="fdrow"><label>Name</label><input type="text" data-k="name" value="' + esc(n.name) + '"/></div>';
  if (n.kind === 'instructions'){
    html += '<div class="fdrow"><label>Instructions (fed to the agent as its system prompt)</label><textarea data-k="text" rows="7">' + esc(n.text || '') + '</textarea></div>';
  } else {
    html += '<div class="fdrow"><label>Description (helps the router match questions to this node)</label><textarea data-k="desc" rows="3">' + esc(n.desc || '') + '</textarea></div>';
    html += '<div class="fdrow"><button class="fbtn wide" id="fdattach" title="pick file(s) - they are parsed, embedded and attached to this node right here in the canvas">Attach document to this node</button></div>';
    if (n.docs && n.docs.length){
      html += '<div class="fdrow"><label>Attached documents (click a name to view &amp; edit it)</label><div class="doclist">' + n.docs.map(function(d){
        return '<span class="docrow"><b data-edit="' + d.id + '" title="view and edit this document">' + esc(d.title) + '</b><i data-doc="' + d.id + '" title="remove from the knowledge base">✕</i></span>';
      }).join('') + '</div></div>';
    } else {
      html += '<div class="fdrow"><small style="color:var(--muted);font-weight:600">No documents attached yet.</small></div>';
    }
    const _rels = state.relates.filter(function(r){ return r.from === n.id; }).map(function(r){ const b = nodeById(r.to); return b ? {id: b.id, name: b.name || 'Untitled'} : null; }).filter(Boolean);
    if (_rels.length){
      html += '<div class="fdrow"><label>Related knowledge (dashed purple - click x to unlink)</label><div class="doclist">' +
        _rels.map(function(r){ return '<span class="docrow rel" title="questions answered from this node also pull the rules in ' + esc(r.name) + ' - drag the purple dot onto a node to add more">&#128279; ' + esc(r.name) + '<i data-relrem="' + r.id + '" title="remove this related link">✕</i></span>'; }).join('') + '</div></div>';
    }
  }
  if (state.groups.length){
    html += '<div class="fdrow"><label>Groups (click + to add, x to remove)</label><div class="doclist">' +
      state.groups.map(function(g){
        const inG = (g.members || []).indexOf(n.id) >= 0;
        return '<span class="docrow grp' + (inG ? ' on' : '') + '" data-grp="' + g.id + '" title="' + (inG ? 'remove this node from ' : 'add this node to ') + esc(g.name) + '"><span style="width:8px;height:8px;border-radius:50%;background:' + (g.color || '#8b5cf6') + ';flex:none"></span>' + esc(g.name) + '<i>' + (inG ? '\u2715' : '+') + '</i></span>';
      }).join('') + '</div></div>';
  }
  html += '<div class="fdbtns"><button class="fbtn danger" id="fddel" title="delete this node - its documents move to its parent or a sibling root, its children are re-parented">Delete node</button><button class="fbtn" id="fdclose" title="close this panel">Done</button></div>';
  drawer.innerHTML = html;
  Array.prototype.slice.call(drawer.querySelectorAll('[data-k]')).forEach(function(el){
    el.addEventListener('keydown', function(e){ if (e.key === 'Enter' && el.tagName === 'INPUT'){ el.blur(); } });
    el.addEventListener('change', function(){
      n[el.dataset.k] = el.value;
      renderAll(); commit('updated');
    });
  });
  const ab = document.getElementById('fdattach');
  if (ab) ab.addEventListener('click', function(){ pendingAttach = n.id; fileInput.value = ''; fileInput.click(); });
  Array.prototype.slice.call(drawer.querySelectorAll('[data-doc]')).forEach(function(el){
    el.addEventListener('click', function(){ state.delDoc = el.dataset.doc; commit('document removed'); });
  });
  Array.prototype.slice.call(drawer.querySelectorAll('[data-edit]')).forEach(function(el){
    el.addEventListener('click', function(){
      const d = (n.docs || []).filter(function(x){ return x.id === el.dataset.edit; })[0];
      if (d) docEditor(n, d);
    });
  });
  /* related chips: the x unlinks that related link (the nodes themselves stay) */
  Array.prototype.slice.call(drawer.querySelectorAll('[data-relrem]')).forEach(function(el){
    el.addEventListener('click', function(){
      state.relates = state.relates.filter(function(r){ return !(r.from === n.id && r.to === el.dataset.relrem); });
      commit('related link removed');
      nodeDrawer(n); renderAll();
    });
  });
  /* group chips: + adds this node to the group, x removes it (node itself stays) */
  Array.prototype.slice.call(drawer.querySelectorAll('[data-grp]')).forEach(function(el){
    el.addEventListener('click', function(){
      const g = state.groups.filter(function(x){ return x.id === el.dataset.grp; })[0]; if (!g) return;
      const had = (g.members || []).indexOf(n.id) >= 0;
      if (had) g.members = (g.members || []).filter(function(m){ return m !== n.id; });
      else { g.members = g.members || []; g.members.push(n.id); }
      commit(had ? 'node removed from the group' : 'node added to the group');
      nodeDrawer(n); renderAll();
    });
  });
  const del = document.getElementById('fddel');
  if (del) del.addEventListener('click', function(){
    state.nodes = state.nodes.filter(function(x){ return x.id !== n.id; });
    state.edges = state.edges.filter(function(e){ return e.from !== n.id && e.to !== n.id; });
    state.relates = state.relates.filter(function(r){ return r.from !== n.id && r.to !== n.id; });
    state.groups.forEach(function(g){ g.members = (g.members || []).filter(function(m){ return m !== n.id; }); });
    state.deleted.push(n.id);
    state.sel = null; drawer.style.display = 'none'; commit('node deleted');
  });
  document.getElementById('fdclose').addEventListener('click', function(){ state.sel = null; drawer.style.display = 'none'; renderAll(); });
}

/* ---- document viewer / editor (opened by clicking a doc name in the drawer).
   The editor keeps a VERSION HISTORY: every save snapshots the replaced text in
   Python (kb doc 'history'), and a click on a version chip restores it (restores
   are themselves undoable - the replaced text re-enters history). ---- */
function timeAgo(ts){
  const s = Math.max(0, Math.floor(Date.now() / 1000 - (ts || 0)));
  if (s < 60) return 'just now';
  if (s < 3600) return Math.floor(s / 60) + ' min ago';
  if (s < 86400) return Math.floor(s / 3600) + ' h ago';
  return Math.floor(s / 86400) + ' d ago';
}
function docEditor(n, d){
  const hist = d.history || [];
  drawer.innerHTML = '<div class="fdhead"><span class="fdico" style="background:var(--hyb)">' + __I_TOPIC__ + '</span>' +
    '<div><b>' + esc(d.title) + '</b><small>Attached to ' + esc(n.name || 'Untitled') + ' · every save keeps a restore point</small></div></div>' +
    '<div class="fdrow"><label>Title</label><input type="text" id="dtitle" value="' + esc(d.title) + '"/></div>' +
    '<div class="fdrow"><label>Content (fed to the agent; saved and re-embedded)<span id="dcount" class="dcount"></span></label>' +
      '<textarea id="dcontent" rows="12">' + esc(d.content || '') + '</textarea></div>' +
    (hist.length ? '<div class="fdrow"><label>Previous versions · click one to restore it</label><div class="vlist">' +
      hist.map(function(h, i){
        return '<span class="vrow" data-hist="' + i + '" title="restore this version"><b>v' + (hist.length - i) + '</b>' +
          '<small>' + esc(h.title || 'untitled') + ' · ' + timeAgo(h.ts) + ' · ' + (h.content || '').length + ' chars</small></span>';
      }).join('') + '</div></div>' : '') +
    '<div class="fdbtns"><button class="fbtn" id="dback" title="back to the node">Back</button>' +
    '<button class="fbtn wide" id="dsave" title="save the title and content, then re-embed the document">Save</button></div>';
  const ta = document.getElementById('dcontent');
  const upd = function(){
    const cnt = document.getElementById('dcount');
    if (cnt) cnt.textContent = ta.value.length + ' chars';
    const sv = document.getElementById('dsave');
    if (sv) sv.disabled = (ta.value === (d.content || '') &&
      document.getElementById('dtitle').value === (d.title || ''));
  };
  ta.addEventListener('input', upd);
  document.getElementById('dtitle').addEventListener('input', upd);
  upd();
  document.getElementById('dback').addEventListener('click', function(){ nodeDrawer(n); });
  document.getElementById('dsave').addEventListener('click', function(){
    const t = document.getElementById('dtitle').value, c = ta.value;
    state.editDoc = {id: d.id, title: t, content: c};
    d.title = (t || '').trim() || d.title;
    d.content = c;
    if (d.chars !== undefined) d.chars = c.length;
    commit('document updated · the previous text is kept as a restore point');
    nodeDrawer(n);
  });
  Array.prototype.slice.call(drawer.querySelectorAll('[data-hist]')).forEach(function(el){
    el.addEventListener('click', function(){
      const k = +el.dataset.hist, h = hist[k];
      if (!h) return;
      state.editDoc = {id: d.id, title: h.title, content: h.content, restore: true};
      d.title = h.title; d.content = h.content;
      if (d.chars !== undefined) d.chars = (h.content || '').length;
      d.history = hist.filter(function(_, i){ return i !== k; });
      commit('previous version restored');
      nodeDrawer(n);
    });
  });
}

/* ---- wire drawer ---- */
function edgeDrawer(e){
  const a = nodeById(e.from), b = nodeById(e.to);
  drawer.style.display = 'block';
  drawer.innerHTML = '<div class="fdhead"><span class="fdico" style="background:var(--ink)">' + __I_LINK__ + '</span><div><b>Link</b><small>' +
    esc(b ? b.name : '?') + ' is a child of ' + esc(a ? a.name : '?') + '</small></div></div>' +
    '<div class="fdrow"><small style="color:var(--muted);font-weight:600">Questions matched to the parent node include every document under it, down the graph. ' +
    'Each node has one parent - linking it elsewhere moves it.</small></div>' +
    '<div class="fdbtns"><button class="fbtn danger" id="edel" title="break this parent-child link (the nodes themselves stay)">Remove link</button><button class="fbtn" id="eclose" title="close this panel">Done</button></div>';
  document.getElementById('edel').addEventListener('click', function(){
    state.edges = state.edges.filter(function(x){ return !(x.from === e.from && x.to === e.to); });
    state.selEdge = null; drawer.style.display = 'none'; commit('link removed');
  });
  document.getElementById('eclose').addEventListener('click', function(){ state.selEdge = null; drawer.style.display = 'none'; renderAll(); });
}

/* ---- related-link drawer ---- */
function relDrawer(r){
  const a = nodeById(r.from), b = nodeById(r.to);
  drawer.style.display = 'block';
  drawer.innerHTML = '<div class="fdhead"><span class="fdico" style="background:#8b5cf6">' + __I_LINK__ + '</span><div><b>Related knowledge</b><small>' +
    esc(a ? a.name : '?') + ' is related-linked to ' + esc(b ? b.name : '?') + '</small></div></div>' +
    '<div class="fdrow"><small style="color:var(--muted);font-weight:600">A dashed purple link: when questions match either node, the documents of BOTH branches are routed to the agent. It never changes the parent tree.</small></div>' +
    '<div class="fdbtns"><button class="fbtn danger" id="rdel" title="remove this related link (the nodes themselves stay)">Remove link</button><button class="fbtn" id="rclose" title="close this panel">Done</button></div>';
  document.getElementById('rdel').addEventListener('click', function(){
    state.relates = state.relates.filter(function(x){ return !(x.from === r.from && x.to === r.to); });
    state.selRel = null; drawer.style.display = 'none'; commit('related link removed');
  });
  document.getElementById('rclose').addEventListener('click', function(){ state.selRel = null; drawer.style.display = 'none'; renderAll(); });
}

document.getElementById('fitview').addEventListener('click', function(){
  if (!state.nodes.length){ inner.classList.add('anim'); state.zoom = 1; state.px = 40; state.py = 40; applyZoom(); setTimeout(function(){ inner.classList.remove('anim'); }, 440); return; }
  let minX = 1e9, minY = 1e9, maxX = -1e9, maxY = -1e9;
  state.nodes.forEach(function(n){ minX = Math.min(minX, n.x); minY = Math.min(minY, n.y);
    maxX = Math.max(maxX, n.x + NW); maxY = Math.max(maxY, n.y + NH); });
  const pad = 60, bw = maxX - minX + pad * 2, bh = maxY - minY + pad * 2;
  state.zoom = Math.min(1, Math.max(MINZ, Math.min((cv.clientWidth - 12) / bw, (cv.clientHeight - 12) / bh)));
  state.px = cv.clientWidth / 2 - (minX + maxX) / 2 * state.zoom;
  state.py = cv.clientHeight / 2 - (minY + maxY) / 2 * state.zoom;
  inner.classList.add('anim'); applyZoom();
  setTimeout(function(){ inner.classList.remove('anim'); }, 440);
});

/* ---- fullscreen expand: cover the whole screen. Layer 1 = native Fullscreen API (real
   screen, host chrome included, when the browser allows it). Layer 2 = force the Streamlit
   iframe itself over the app page with the sidebar/header hidden - same-origin, always works. ---- */
const expandbtn = document.getElementById('expandbtn');
const FS_CSS = 'position:fixed !important; top:0 !important; left:0 !important; width:100vw !important; height:100vh !important; max-height:100vh !important; min-height:0 !important; z-index:2147483000 !important; background:#f6f2ea; border:0 !important;';
function fsChrome(hide){
  try {
    const doc = window.parent.document;
    ['[data-testid="stSidebar"]', '[data-testid="stHeader"]', '[data-testid="stSidebarCollapsedControl"]'].forEach(function(sel){
      const el = doc.querySelector(sel); if (!el) return;
      if (hide){ if (el.__om_prev_d === undefined) el.__om_prev_d = el.style.display; el.style.setProperty('display', 'none', 'important'); }
      else if (el.__om_prev_d !== undefined){ el.style.display = el.__om_prev_d; }
    });
  } catch(err) {}
}
function fsRefit(){ window.dispatchEvent(new Event('resize')); fitCanvas(); }
function setFs(on){
  document.body.classList.toggle('fs', on);
  /* layer 1: native fullscreen on the canvas document */
  try {
    if (on && !document.fullscreenElement && document.documentElement.requestFullscreen){
      const p = document.documentElement.requestFullscreen();
      if (p && p.catch) p.catch(function(){});
    } else if (!on && document.fullscreenElement && document.exitFullscreen){
      const q = document.exitFullscreen(); if (q && q.catch) q.catch(function(){});
    }
  } catch(err) {}
  /* layer 2: the iframe itself covers the app page (restores its own style on exit) */
  try {
    const fe = window.frameElement;
    if (fe){
      if (on){ if (fe.__om_prev === undefined) fe.__om_prev = fe.getAttribute('style') || ''; fe.setAttribute('style', FS_CSS); }
      else { fe.setAttribute('style', fe.__om_prev || ''); }
    }
  } catch(err) {}
  fsChrome(on);
  expandbtn.innerHTML = on ? '\u2922 Exit full view' : '\u26F6 Full view';
  expandbtn.title = on ? 'Exit fullscreen (Esc)' : 'Open the builder fullscreen';
  setTimeout(fsRefit, 120); setTimeout(fsRefit, 450);
}
expandbtn.addEventListener('click', function(){ setFs(!document.body.classList.contains('fs')); });
document.addEventListener('keydown', function(ev){
  if (ev.key === 'Escape'){
    if (state.grpFilter){ setGrpFilter(null); toastMsg('group filter cleared'); return; }
    if (document.body.classList.contains('fs')) setFs(false);
  }
});
document.addEventListener('fullscreenchange', function(){
  if (!document.fullscreenElement && document.body.classList.contains('fs')) setFs(false);
});

/* ---- arrange toggle: ONE button, two layouts. First click arranges top-down (levels as
   rows, parents centred over their children); the next click arranges into level columns
   (left to right); they keep alternating. Positions sync back into the kb layout either way. ---- */
let arrangeVert = false;
function arrangeKids(){
  const kids = {}, parentOf = {};
  state.edges.forEach(function(e){ (kids[e.from] = kids[e.from] || []).push(e.to); parentOf[e.to] = e.from; });
  const depth = {};
  const q = state.nodes.filter(function(n){ return !parentOf[n.id]; }).map(function(n){ depth[n.id] = 0; return n.id; });
  while (q.length){
    const id = q.shift();
    (kids[id] || []).forEach(function(c){ if (depth[c] === undefined){ depth[c] = depth[id] + 1; q.push(c); } });
  }
  return {kids: kids, depth: depth};
}
function arrangeCols(){
  /* level columns left to right - each column is VERTICALLY CENTRED against the
     tallest one (previously every column started at the top, so short levels
     hugged the top edge while tall ones ran off the bottom) */
  const a = arrangeKids(), cnt = {};
  let maxCnt = 0;
  state.nodes.forEach(function(n){
    const d = a.depth[n.id] === undefined ? 0 : a.depth[n.id];
    cnt[d] = (cnt[d] || 0) + 1;
    if (cnt[d] > maxCnt) maxCnt = cnt[d];
  });
  const row = {}, colH = maxCnt * 104;
  state.nodes.forEach(function(n){
    const d = a.depth[n.id] === undefined ? 0 : a.depth[n.id];
    const i = row[d] = (row[d] || 0) + 1;
    n.x = 70 + d * 290;
    n.y = Math.round(70 + (colH - cnt[d] * 104) / 2 + (i - 1) * 104);
  });
  commit('arranged into level columns');
}
function arrangeTopDown(){
  const a = arrangeKids();
  let leaf = 0; const px = {};
  function place(id){
    const ch = (a.kids[id] || []).filter(function(c){ return a.depth[c] === a.depth[id] + 1; });
    ch.forEach(place);
    if (!ch.length){ px[id] = 70 + (leaf++) * 240; }
    else { let s = 0; ch.forEach(function(c){ s += px[c]; }); px[id] = s / ch.length; }
  }
  state.nodes.forEach(function(n){ if (!state.edges.some(function(e){ return e.to === n.id; })) place(n.id); });
  state.nodes.forEach(function(n){
    const d = a.depth[n.id] === undefined ? 0 : a.depth[n.id];
    n.x = Math.round(px[n.id] === undefined ? 70 + d * 290 : px[n.id]);
    n.y = 70 + d * 140;
  });
  commit('arranged top-down by level');
}
document.getElementById('btnarrange').addEventListener('click', function(){
  if (arrangeVert){
    arrangeCols(); arrangeVert = false;
    this.innerHTML = '\u2195 Arrange';
    this.title = 'Arrange the graph top-down: each level becomes a row';
  } else {
    arrangeTopDown(); arrangeVert = true;
    this.innerHTML = '\u23A1 Arrange';
    this.title = 'Arrange the graph into level columns (left to right)';
  }
  inner.classList.add('anim'); renderAll();
  /* the positions just changed massively - re-centre the view so nothing is off-screen */
  setTimeout(function(){ document.getElementById('fitview').click(); }, 80);
  setTimeout(function(){ inner.classList.remove('anim'); }, 460);
});

/* ---- arrange by groups (horizontal): each group is one cluster that KEEPS its
   internal shape; the clusters are re-spaced side by side with a clear gap and
   vertically centred, so overlapping group boxes get clean separation ---- */
function arrangeGroups(){
  const GAP = 170, assigned = {}, clusters = [];
  state.groups.forEach(function(g){
    const mem = (g.members || []).map(nodeById).filter(Boolean);
    if (!mem.length) return;
    mem.forEach(function(n){ assigned[n.id] = true; });
    clusters.push(mem);
  });
  const loose = state.nodes.filter(function(n){ return !assigned[n.id]; });
  if (loose.length) clusters.push(loose);
  const boxes = clusters.map(function(mem){
    let minX = 1e9, minY = 1e9, maxX = -1e9, maxY = -1e9;
    mem.forEach(function(n){ minX = Math.min(minX, n.x); minY = Math.min(minY, n.y);
      maxX = Math.max(maxX, n.x + NW); maxY = Math.max(maxY, n.y + NH); });
    return {mem: mem, minX: minX, minY: minY, w: maxX - minX, h: maxY - minY};
  });
  if (!boxes.length) return;
  const totalH = Math.max.apply(null, boxes.map(function(b){ return b.h; }));
  let cx = 70;
  const midY = 70 + totalH / 2;
  boxes.forEach(function(b){
    const ox = cx - b.minX, oy = Math.round(midY - (b.minY + b.h / 2));
    b.mem.forEach(function(n){ n.x = Math.round(n.x + ox); n.y = Math.round(n.y + oy); });
    cx += b.w + GAP;
  });
  commit('arranged by groups - spaced out side by side');
}
document.getElementById('btnarrgrp').addEventListener('click', function(){
  arrangeGroups();
  inner.classList.add('anim'); renderAll();
  setTimeout(function(){ document.getElementById('fitview').click(); }, 80);
  setTimeout(function(){ inner.classList.remove('anim'); }, 460);
});

/* ---- details toggle ---- */
document.getElementById('btndet').addEventListener('click', function(){
  document.body.classList.toggle('det');
  this.classList.toggle('on');
  toastMsg(document.body.classList.contains('det') ? 'full node details on' : 'compact nodes');
});

/* ---- search: nodes AND groups. Typing dims non-matches live; matching nodes and
   groups open in a dropdown - Enter or a click jumps to the first/top result. ---- */
const omsearch = document.getElementById('omsearch');
let sresHost = null;
function sresHide(){ if (sresHost){ sresHost.remove(); sresHost = null; } }
function jumpToNode(hit){
  state.sel = hit.id; state.selEdge = null; nodeDrawer(hit); updateSel();
  const r = cv.getBoundingClientRect();
  inner.classList.add('anim');
  if (state.zoom < 0.8) state.zoom = 0.8;
  state.px = r.width / 2 - (hit.x + NW / 2) * state.zoom;
  state.py = r.height / 2 - (hit.y + NH / 2) * state.zoom;
  applyZoom();
  setTimeout(function(){ inner.classList.remove('anim'); }, 440);
  const el = world.querySelector('.fnode[data-id="' + hit.id + '"]');
  if (el){ el.classList.remove('flash'); void el.offsetWidth; el.classList.add('flash'); }
}
function jumpToGroup(g){
  const mem = (g.members || []).map(nodeById).filter(Boolean);
  if (!mem.length){ toastMsg('that group has no nodes yet'); return; }
  let minX = 1e9, minY = 1e9, maxX = -1e9, maxY = -1e9;
  mem.forEach(function(n){ minX = Math.min(minX, n.x); minY = Math.min(minY, n.y); maxX = Math.max(maxX, n.x + NW); maxY = Math.max(maxY, n.y + NH); });
  const pad = 70, bw = maxX - minX + pad * 2, bh = maxY - minY + pad * 2;
  state.zoom = Math.min(1, Math.max(MINZ, Math.min((cv.clientWidth - 12) / bw, (cv.clientHeight - 12) / bh)));
  state.px = cv.clientWidth / 2 - (minX + maxX) / 2 * state.zoom;
  state.py = cv.clientHeight / 2 - (minY + maxY) / 2 * state.zoom;
  state.selGrp = g.id; state.grpFilter = null; updateFltBtn();
  inner.classList.add('anim'); renderAll();
  setTimeout(function(){ inner.classList.remove('anim'); }, 440);
  toastMsg(g.name + ': ' + mem.length + ' nodes - click the label to edit, double-click it to filter');
}
function searchMatches(qv){
  const hits = [];
  state.nodes.forEach(function(n){
    if (((n.name || '') + ' ' + (n.desc || '')).toLowerCase().indexOf(qv) >= 0) hits.push({t: 'node', n: n});
  });
  state.groups.forEach(function(g){
    if ((g.name || '').toLowerCase().indexOf(qv) >= 0) hits.push({t: 'group', g: g});
  });
  return hits;
}
function applySearchDim(qv){
  if (!qv){ renderAll(); return; }
  const hitIds = {};
  state.nodes.forEach(function(n){ if (((n.name || '') + ' ' + (n.desc || '')).toLowerCase().indexOf(qv) >= 0) hitIds[n.id] = 1; });
  Array.prototype.slice.call(world.querySelectorAll('.fnode')).forEach(function(el){
    el.classList.toggle('dim', !hitIds[el.dataset.id]);
  });
  Array.prototype.slice.call(world.querySelectorAll('.fgrp')).forEach(function(el){ el.classList.add('dim'); });
}
omsearch.addEventListener('input', function(){
  const qv = omsearch.value.trim().toLowerCase();
  sresHide();
  if (!qv){ applySearchDim(''); return; }
  applySearchDim(qv);
  const hits = searchMatches(qv).slice(0, 7);
  if (!hits.length) return;
  sresHost = document.createElement('div'); sresHost.id = 'sres';
  hits.forEach(function(h){
    const row = document.createElement('div'); row.className = 'sri';
    if (h.t === 'node'){
      row.innerHTML = '<span>' + esc(h.n.name || 'Untitled') + '</span><small>node</small>';
      row.title = 'jump to this node';
      row.addEventListener('pointerdown', function(ev){ ev.preventDefault(); sresHide(); jumpToNode(h.n); });
    } else {
      row.innerHTML = '<span>\u29C9 ' + esc(h.g.name || 'Group') + '</span><small>group \u00b7 ' + ((h.g.members || []).length) + '</small>';
      row.title = 'jump to this group';
      row.addEventListener('pointerdown', function(ev){ ev.preventDefault(); sresHide(); jumpToGroup(h.g); });
    }
    sresHost.appendChild(row);
  });
  const sr = omsearch.getBoundingClientRect();
  sresHost.style.left = sr.left + 'px'; sresHost.style.top = (sr.bottom + 6) + 'px';
  document.body.appendChild(sresHost);
  sresHost.style.display = 'block';
});
omsearch.addEventListener('keydown', function(ev){
  if (ev.key === 'Enter'){
    const qv = omsearch.value.trim().toLowerCase();
    if (!qv) return;
    const hits = searchMatches(qv);
    if (!hits.length) return;
    sresHide();
    if (hits[0].t === 'group') jumpToGroup(hits[0].g); else jumpToNode(hits[0].n);
  } else if (ev.key === 'Escape'){
    omsearch.value = ''; applySearchDim(''); sresHide(); omsearch.blur();
    ev.stopPropagation();
  }
});
document.addEventListener('pointerdown', function(ev){
  if (sresHost && !sresHost.contains(ev.target) && ev.target !== omsearch) sresHide();
});

/* one-time wire draw-in */
eSvg.classList.add('boot');
setTimeout(function(){ eSvg.classList.remove('boot'); }, 950);

renderAll();
histPush(); updateUndoBtns();
if (state.nodes.length <= 1) toastMsg('click a node type on the left to start building the graph');

/* stretch this iframe to fill the remaining page height (initial + on any resize) */
function fitFrame(){
  if (document.body.classList.contains('fs')) return;
  try {
    const fe = window.frameElement;
    if (fe){
      const r = fe.getBoundingClientRect();
      /* a hidden iframe reports a 0x0 box: r.top = 0 makes avail garbage and would
         stretch the frame to a wrong height - only resize while actually visible */
      if (r.width > 10){
        const avail = window.parent.innerHeight - r.top - 26;
        if (avail > 360){ fe.style.height = Math.floor(avail) + 'px'; try { window.parent.__om_h = Math.floor(avail); } catch(err) {} }
      }
    }
    window.parent.removeEventListener('resize', fitFrame);
    window.parent.addEventListener('resize', fitFrame);
  } catch(err){}
  fitCanvas();
}
window.addEventListener('load', fitFrame);
window.addEventListener('resize', fitFrame);
setTimeout(fitFrame, 50);
})();
"""

CANVAS_BODY = """
<div class="fcwrap surf">
  <div id="pal"><div class="phead">Nodes</div></div>
  <div id="cv">
    <div id="inner"><div id="world"><svg id="edges"></svg></div></div>
    <div id="drawer"></div>
    <div id="fctoast"></div>
  </div>
</div>
<input type="file" id="fdfile" multiple style="display:none">
<div id="omtools"><button id="btnarrange" title="Arrange the graph top-down: each level becomes a row, parents centred over their children">&#8597; Arrange</button><button id="btnarrgrp" title="Arrange horizontally by group: each group keeps its internal shape, the groups are spaced out side by side with a clear gap">&#8646; Space groups</button><button id="btnundo" title="Undo (Ctrl+Z)">&#8630;</button><button id="btnredo" title="Redo (Ctrl+Y)">&#8631;</button><button id="btnselect" title="Select mode: click the nodes you want, then hit Group">&#9744; Select</button><button id="btngroup" title="Draw a named box around the selected nodes">&#10697; Group</button><button id="btndet" title="Toggle full node details">&#9776; Details</button><button id="btnlegend" title="Show or hide the group legend">&#9638; Groups</button><button id="btnflt" title="Clear the group filter"></button><input id="omsearch" placeholder="Find a node or group&hellip;" title="Type a node or group name - results open below, click one to jump to it"></div>
<button id="expandbtn" title="Open the builder fullscreen (Esc to close)">&#9974; Full view</button>
<div id="zoomctrl" title="Zoom in / out (or ctrl + scroll on the canvas)"><button id="zoomout" title="Zoom out">&#8722;</button><span id="zoomval">100%</span><button id="zoomin" title="Zoom in">+</button></div>
<div id="legend" title="Groups: click to jump, double-click to filter"></div>
<button id="fitview" title="Zoom to fit and center the graph">\u2922 Fit view</button>
"""


def _safe_js(value: str) -> str:
    """JSON-quote a string for JS embedding and defuse any closing-tag sequence."""
    return json.dumps(value).replace("</", "<\\/")


def designer_canvas(snapshot: dict, height: int = 680, kb_rev=None):
    """Render the interactive designer. The generated HTML is CACHED per session and rebuilt
    only when the knowledge base changed OUTSIDE the canvas - app.py raises the
    designer_from_canvas flag while applying a canvas sync, and the canvas on screen already
    shows that change, so rebuilding there would only remount the iframe and flicker (the
    cache is just marked current). A fresh page load rebuilds from kb, so nothing is lost."""
    from_canvas = st.session_state.pop("designer_from_canvas", False)
    doc = st.session_state.get("designer_canvas_doc")
    rev = st.session_state.get("designer_doc_kbrev")
    if doc is None or (kb_rev is not None and kb_rev != rev and not from_canvas):
        payload = json.dumps(snapshot).replace("</", "<\\/")
        js = (CANVAS_JS.replace("__PAYLOAD__", payload)
                        .replace("__I_TOPIC__", _safe_js(icon_svg("folder-tree", "#ffffff")))
                        .replace("__I_INSTR__", _safe_js(icon_svg("book-open", "#ffffff")))
                        .replace("__I_LINK__", _safe_js(icon_svg("link", "#ffffff"))))
        doc = ("<!doctype html><html><head><meta charset='utf-8'>"
               f"<style>{BASE_CSS}{CANVAS_CSS}</style></head><body>{CANVAS_BODY}"
               f"<script>try{{{BASE_JS}\n{js}}}catch(err){{console.error(err)}}</script></body></html>")
        st.session_state.designer_canvas_doc = doc
    if kb_rev is not None:
        st.session_state.designer_doc_kbrev = kb_rev
    try:
        return st.iframe(doc, height=height, alt="Knowledge graph canvas")
    except (AttributeError, TypeError):
        try:
            return components.html(doc, height=height, scrolling=False)
        except (AttributeError, RuntimeError, NotImplementedError):
            st.iframe(doc, height=height, alt="Knowledge graph canvas")
            return None


def render_sync_anchor():
    """Hidden textarea + button the canvas writes into (keyed container: .st-key-designer_sync)."""
    try:
        box = st.container(key="designer_sync")
    except TypeError:
        box = st.container()
    with box:
        st.text_area("designer sync", key="designer_sync_in", height=68, label_visibility="collapsed")
        st.button("designer sync", key="designer_sync_btn")


def parse_designer_sync(raw):
    """Parse the textarea payload -> sync dict or None."""
    try:
        data = json.loads(raw or "")
        if isinstance(data, dict) and isinstance(data.get("nodes"), list) and isinstance(data.get("edges"), list):
            return data
    except Exception:
        pass
    return None


def _depth(kb, tid, cache):
    if tid in cache:
        return cache[tid]
    t = kb.get("topics", {}).get(tid) or {}
    d = 0 if t.get("parent") is None else (_depth(kb, t.get("parent"), cache) + 1)
    cache[tid] = d
    return d


def build_snapshot(kb):
    """kb -> canvas payload {nodes, edges, groups, relates}. Positions come from kb['layout']; nodes without
    a stored position get a depth-column auto-layout so the first view is readable."""
    kb = kb or {}
    layout = kb.get("layout") or {}
    cache, cols = {}, defaultdict(int)
    nodes, edges = [], []
    for tid, t in (kb.get("topics") or {}).items():
        kind = "instructions" if t.get("kind") == "instructions" else "topic"
        pos = layout.get(tid)
        if not pos:
            d = _depth(kb, tid, cache)
            pos = {"x": 70 + d * 290, "y": 70 + cols[d] * 104}
            cols[d] += 1
        docs = [{"id": d["id"], "title": d["title"], "content": (d.get("content") or "")[:6000],
                 "source": (d.get("source") or ""), "chars": len(d.get("content") or ""),
                 "history": [{"title": (h.get("title") or "")[:160],
                              "content": (h.get("content") or "")[:60000],
                              "ts": h.get("ts")}
                             for h in (d.get("history") or [])[:5]]}
                for d in (kb.get("docs") or {}).values()
                if (d.get("topic") or "t_general") == tid]
        nodes.append({"id": tid, "kind": kind, "name": t.get("name") or "Untitled",
                      "desc": t.get("desc") or "", "text": t.get("text") or "",
                      "docs": docs[:14], "docCount": len(docs),
                      "x": int(pos.get("x", 70)), "y": int(pos.get("y", 70)),
                      "level": _depth(kb, tid, cache),
                      "color": "#d97706" if kind == "instructions" else topic_color(kb, tid),
                      "root": tid == "t_general"})
        if t.get("parent"):
            edges.append({"from": t["parent"], "to": tid})
    relates = [{"from": t["id"], "to": r}
               for t in (kb.get("topics") or {}).values()
               for r in (t.get("related") or []) if r in (kb.get("topics") or {})]
    return {"nodes": nodes, "edges": edges, "groups": (kb.get("groups") or []), "relates": relates}
