"""Theme + shared plumbing for the animated UI (light theme).

Three layers:
  1. GLOBAL_CSS   -> injected with st.markdown; restyles native Streamlit widgets.
  2. render()     -> wraps HTML in a self-contained iframe via streamlit.components.v1.html,
                     sharing BASE_CSS (design tokens, keyframes) and BASE_JS (count-up, tilt,
                     ripple, auto-resize) so every component feels like one system.
  3. inject_parent_fx() -> a zero-height component whose JS reaches the parent page to add
                     a cursor spotlight, scroll progress bar and click bursts.

Colour carries meaning everywhere:  amber = keyword (BM25), violet = semantic (cosine),
teal = hybrid (RRF), red = text carried over by chunk overlap. Navy is the neutral UI colour.

Fonts are self-hosted from ./static/fonts (served by Streamlit static serving, see
.streamlit/config.toml) so the look does not depend on Google Fonts being reachable.
"""
import os

import streamlit as st
import streamlit.components.v1 as components

from .icons import bg_url, mask_url

FONT_FACE = """
@font-face{font-family:'Plus Jakarta Sans';src:url('/app/static/fonts/plus-jakarta-sans-latin-wght-normal.woff2') format('woff2');font-weight:200 800;font-style:normal;font-display:swap}
@font-face{font-family:'Source Serif 4';src:url('/app/static/fonts/source-serif-4-latin-wght-normal.woff2') format('woff2');font-weight:200 900;font-style:normal;font-display:swap}
@font-face{font-family:'Source Serif 4';src:url('/app/static/fonts/source-serif-4-latin-wght-italic.woff2') format('woff2');font-weight:200 900;font-style:italic;font-display:swap}
"""

TOKENS = FONT_FACE + """
:root{
  --bg:#f2f4f9; --surface:#ffffff; --surface2:#f7f8fc; --line:#e1e5ef; --line2:#cfd5e6;
  --text:#141b34; --muted:#5b6585; --ink:#1d2a6d; --ink2:#2b3a8f;
  --kw:#e08a00; --kw-ink:#98590a; --sem:#6a56f0; --sem-ink:#4a39c7; --hyb:#0c9b8a; --hyb-ink:#07766a;
  --ov:#e5484d; --ov-ink:#c02a30; --pos:#2f7df6; --neg:#e5484d;
  --ui:'Plus Jakarta Sans',system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;
  --read:'Source Serif 4',Georgia,'Times New Roman',serif;
  --sh:0 1px 2px rgba(20,27,52,.05), 0 12px 28px -16px rgba(20,27,52,.20);
  --sh2:0 2px 4px rgba(20,27,52,.06), 0 22px 40px -20px rgba(20,27,52,.30);
  --r:16px; --ease:cubic-bezier(.2,.8,.2,1); --spring:cubic-bezier(.34,1.56,.64,1);
}
"""

# ----------------------------------------------------------------------------- global (parent page)
GLOBAL_CSS = TOKENS + """
html, body{ background:var(--bg); }
.stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"]{ font-family:var(--ui); color:var(--text); background:transparent !important; }
.stApp :where(p,label,li,input,textarea,button,h1,h2,h3,h4,[data-baseweb="select"] div){ font-family:var(--ui); }
h1,h2,h3,h4{ letter-spacing:-.015em !important; color:var(--text); }

/* slow drifting colour field behind everything */
.stApp::before{ content:""; position:fixed; inset:-10%; z-index:-1; pointer-events:none;
  background:
    radial-gradient(620px 420px at 88% 0%, rgba(106,86,240,.10), transparent 62%),
    radial-gradient(720px 520px at 0% 100%, rgba(12,155,138,.09), transparent 62%),
    radial-gradient(520px 380px at 55% 60%, rgba(224,138,0,.05), transparent 62%);
  animation:drift 24s ease-in-out infinite alternate; }
@keyframes drift{ to{ transform:translate3d(-24px,18px,0) scale(1.04) } }

header[data-testid="stHeader"]{ background:transparent; }
.block-container{ padding:1.2rem 2rem 3rem !important; max-width:1400px; }
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"]{ gap:.7rem; }

/* entrance for every element on (re)run */
[data-testid="stElementContainer"], [data-testid="stTabs"]{ animation:ragIn .55s var(--ease) both; }
@keyframes ragIn{ from{opacity:0; transform:translateY(12px) scale(.995)} to{opacity:1; transform:none} }

/* ---------------------------------------------------------------- sidebar: app navigation */
[data-testid="stSidebar"]{ background:#fbfcfe; border-right:1px solid var(--line); }
[data-testid="stSidebar"][aria-expanded="true"]{ width:296px !important; min-width:296px !important; max-width:296px !important; }
[data-testid="stSidebarHeader"]{ padding:20px 14px 14px 20px !important; align-items:center; margin-bottom:0; }
[data-testid="stSidebarHeader"] img{ height:34px !important; max-width:210px; object-fit:contain; }
[data-testid="stSidebarContent"]{ padding-left:0 !important; padding-right:0 !important; }
[data-testid="stSidebarUserContent"]{ padding:4px 14px 0 !important; }
[data-testid="stSidebarUserContent"] > div > [data-testid="stVerticalBlock"]{ min-height:calc(100vh - 92px); gap:.15rem; }
.sb-label{ font-size:12px; font-weight:700; color:var(--muted); padding:6px 10px 10px; letter-spacing:0; }

/* each pipeline stage is a collapsible group: icon, title, current-setting pill, chevron */
[data-testid="stSidebar"] [data-testid="stExpander"]{ border:0 !important; background:transparent !important; box-shadow:none !important; margin:0 0 2px; border-radius:12px; }
[data-testid="stSidebar"] [data-testid="stExpander"] details{ border:0 !important; background:transparent !important; }
[data-testid="stSidebar"] [data-testid="stExpander"] summary{
  display:flex; align-items:center; gap:10px; padding:9px 8px 9px 9px !important; border-radius:11px; font-weight:650; color:var(--text);
  transition:background .2s, transform .25s var(--spring); }
[data-testid="stSidebar"] [data-testid="stExpander"] summary:hover{ background:#eef0f7; transform:translateX(2px); }
[data-testid="stSidebar"] [data-testid="stExpander"] summary > span:first-child{ display:contents; }
[data-testid="stSidebar"] [data-testid="stExpander"] summary > span:first-child > span{ order:3; flex:none; display:inline-flex; color:var(--muted); transition:transform .3s var(--ease); }
[data-testid="stSidebar"] [data-testid="stExpander"] summary > span:first-child > div{ order:1; flex:1 1 0; min-width:0; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
[data-testid="stSidebar"] [data-testid="stExpander"] summary p{ font-weight:650; font-size:.94rem; margin:0; }
[data-testid="stSidebar"] [data-testid="stExpander"] summary::before{
  content:""; flex:none; width:30px; height:30px; border-radius:9px; background-color:#e9ecf6; transition:background-color .3s, transform .4s var(--spring);
  background-size:16px 16px; background-repeat:no-repeat; background-position:center; }
[data-testid="stSidebar"] [data-testid="stExpander"] summary::after{
  order:2; flex:none; margin-left:2px; font-size:11px; font-weight:650; color:var(--muted); background:#eef0f7; padding:3px 9px; border-radius:999px; white-space:nowrap; max-width:100px; overflow:hidden; text-overflow:ellipsis; }
[data-testid="stSidebar"] [data-testid="stExpander"] details[open] > summary{ background:#f0f2f9; }
[data-testid="stSidebar"] [data-testid="stExpander"] details[open] > summary::before{ background-color:var(--ink); transform:rotate(-6deg) scale(1.05); }
[data-testid="stSidebar"] [data-testid="stExpander"] details[open] > summary::after{ background:#fff; color:var(--ink); box-shadow:inset 0 0 0 1px var(--line2); }
[data-testid="stSidebar"] [data-testid="stExpanderDetails"]{ margin:6px 0 12px 24px; padding:2px 0 2px 16px; border:0 !important; border-left:2px solid var(--line) !important; animation:ragIn .4s var(--ease) both; }

/* radios -> selectable rows */
[data-testid="stSidebar"] [data-testid="stRadio"] label{
  transition:transform .25s var(--spring), background .25s, box-shadow .25s; border-radius:10px; padding:.32rem .55rem; margin-bottom:1px; }
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover{ transform:translateX(3px); background:#eef0f7; }
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked){ background:rgba(29,42,109,.08); font-weight:600; }
[data-testid="stRadio"] label{ transition:transform .25s var(--spring), background .25s; border-radius:12px; padding:.3rem .6rem; }

/* status footer pinned to the bottom of the sidebar */
[data-testid="stSidebarUserContent"] [data-testid="stLayoutWrapper"]:has(> .st-key-sb_footer){ position:sticky; bottom:0; margin-top:auto; z-index:5; background:linear-gradient(180deg, rgba(251,252,254,0), #fbfcfe 18%); }
.st-key-sb_footer{ padding:14px 2px 14px; }
.sb-status{ display:flex; align-items:center; gap:11px; padding:11px 13px; border-radius:13px; background:#fff; border:1px solid var(--line); box-shadow:var(--sh); margin-bottom:9px; }
.sb-status .dot{ flex:none; width:9px; height:9px; border-radius:50%; background:var(--hyb); box-shadow:0 0 0 0 rgba(12,155,138,.5); animation:dotPulse 2.2s ease-out infinite; }
.sb-status.idle .dot{ background:var(--line2); animation:none; }
.sb-status b{ display:block; font-size:13px; font-weight:700; line-height:1.25; } .sb-status small{ display:block; font-size:11.5px; color:var(--muted); font-weight:500; margin-top:1px; }
@keyframes dotPulse{ 0%{box-shadow:0 0 0 0 rgba(12,155,138,.5)} 70%,100%{box-shadow:0 0 0 9px rgba(12,155,138,0)} }
.st-key-reset button{ width:100%; border-radius:11px; justify-content:center; gap:8px; }
.st-key-reset button::before{ content:""; width:15px; height:15px; background:currentColor; -webkit-mask:var(--ri) center/contain no-repeat; mask:var(--ri) center/contain no-repeat; transition:transform .5s var(--spring); }
.st-key-reset button:hover::before{ transform:rotate(-200deg); }

/* sliders */
[data-testid="stSlider"] [role="slider"]{ transition:transform .25s var(--spring); animation:thumbPulse 2.8s ease-out infinite; }
[data-testid="stSlider"] [role="slider"]:hover, [data-testid="stSlider"] [role="slider"]:active{ transform:scale(1.3); }
@keyframes thumbPulse{ 0%{box-shadow:0 0 0 0 rgba(29,42,109,.35)} 70%,100%{box-shadow:0 0 0 11px rgba(29,42,109,0)} }

/* inputs */
[data-testid="stTextInput"] input, [data-testid="stTextArea"] textarea, [data-baseweb="select"] > div{
  background:#fff !important; border:1px solid var(--line2) !important; border-radius:12px !important;
  transition:border-color .25s, box-shadow .3s, transform .25s var(--spring); }
[data-testid="stTextInput"] input:focus, [data-testid="stTextArea"] textarea:focus{
  border-color:var(--ink2) !important; box-shadow:0 0 0 4px rgba(43,58,143,.13) !important; transform:translateY(-1px); }
[data-testid="stTextInput"] input{ font-size:1.02rem; padding:.85rem 1rem; }
[data-baseweb="select"] > div:hover{ border-color:var(--ink2) !important; }

/* suggestion chips */
.stButton > button{
  position:relative; overflow:hidden; border-radius:999px; border:1px solid var(--line2); background:#fff; color:var(--text);
  font-size:.8rem; font-weight:600; padding:.38rem .95rem; box-shadow:0 1px 2px rgba(20,27,52,.05);
  transition:transform .3s var(--spring), border-color .25s, background .25s, box-shadow .3s, color .25s; }
.stButton > button:hover{ transform:translateY(-3px); border-color:var(--ink2); color:var(--ink2); box-shadow:0 12px 22px -12px rgba(29,42,109,.45); }
.stButton > button:active{ transform:scale(.95); }
.stButton > button p{ white-space:normal !important; overflow:visible !important; text-overflow:clip !important; line-height:1.3; }
.stButton > button{ height:auto; min-height:2.4rem; }

/* tabs -> segmented control with icons and a sliding pill.
   Works with both the react-aria tabs (Streamlit >= 1.5x: div[role=tab] + .react-aria-SelectionIndicator)
   and the older baseweb tabs (button[role=tab] + [data-baseweb=tab-highlight]). */
[role="tablist"]{ position:relative; gap:4px !important; padding:4px !important; background:#e6e9f3 !important; border-radius:14px !important;
  width:fit-content !important; border:0 !important; box-shadow:none !important; }
[data-testid="stTabs"] > div[data-orientation], [data-testid="stTabs"] > div:first-of-type{ border-bottom:0 !important; box-shadow:none !important; }
[role="tab"]{ position:relative; isolation:isolate; z-index:1; border-radius:10px !important; padding:.5rem 1.1rem !important; font-weight:600; gap:.5rem !important;
  display:flex; align-items:center; color:var(--muted) !important; background:transparent !important; cursor:pointer;
  transition:color .25s, transform .25s var(--spring); }
[role="tab"] p{ color:inherit !important; font-weight:600; margin:0; }
[role="tab"]::before{ content:""; width:16px; height:16px; background:currentColor; flex:none;
  -webkit-mask:var(--i) center/contain no-repeat; mask:var(--i) center/contain no-repeat; transition:transform .4s var(--spring); }
[role="tab"]:hover{ color:var(--text) !important; } [role="tab"]:hover::before{ transform:scale(1.2) rotate(-6deg); }
[role="tab"][aria-selected="true"]{ color:var(--ink) !important; }
[role="tablist"] > [role="tab"]:nth-child(1){ --i:__ICON1__; }
[role="tablist"] > [role="tab"]:nth-child(2){ --i:__ICON2__; }
[role="tablist"] > [role="tab"]:nth-child(3){ --i:__ICON3__; }
[role="tablist"] > [role="tab"]:nth-child(4){ --i:__ICON4__; }
[role="tablist"] > [role="tab"]:nth-child(5){ --i:__ICON5__; }
.react-aria-SelectionIndicator{ position:absolute !important; inset:0 !important; width:auto !important; height:auto !important; z-index:-1 !important; background:#fff !important;
  border-radius:10px !important; border:0 !important; box-shadow:0 1px 2px rgba(20,27,52,.08), 0 6px 14px -6px rgba(20,27,52,.25); animation:pop .35s var(--spring); }
[data-baseweb="tab-highlight"]{ top:4px !important; bottom:4px !important; height:auto !important; background:#fff !important; border-radius:10px !important;
  box-shadow:0 1px 2px rgba(20,27,52,.08), 0 6px 14px -6px rgba(20,27,52,.25); z-index:0; transition:all .45s var(--ease) !important; }
[data-baseweb="tab-border"]{ display:none !important; }

/* file uploader */
[data-testid="stFileUploaderDropzone"]{ border:1.5px dashed var(--line2); border-radius:14px; background:var(--surface2); transition:all .3s var(--ease); }
[data-testid="stFileUploaderDropzone"]:hover{ border-color:var(--ink2); background:#fff; transform:scale(1.015); }

[data-testid="stAlert"]{ border-radius:14px; animation:ragIn .5s var(--ease) both; }
[data-testid="stCaptionContainer"]{ color:var(--muted); }

/* chat: messages and input restyled to match the app surfaces */
[data-testid="stChatMessage"]{ background:#fff; border:1px solid var(--line); border-radius:16px; padding:6px 4px; box-shadow:var(--sh); animation:ragIn .5s var(--ease) both; }
[data-testid="stChatMessage"][aria-label="assistant"]{ background:linear-gradient(180deg,#fff, #f7f8fc); }
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] p{ line-height:1.65; }
[data-testid="stChatInput"]{ background:#fff; border:1px solid var(--line2); border-radius:16px; box-shadow:var(--sh); transition:border-color .25s, box-shadow .3s; }
[data-testid="stChatInput"]:focus-within{ border-color:var(--ink2); box-shadow:0 0 0 4px rgba(43,58,143,.13); }
[data-testid="stChatInput"] textarea{ font-family:var(--ui); font-size:1rem; }
[data-testid="stChatInput"] button{ background:var(--ink); border-radius:12px; transition:transform .3s var(--spring), background .25s; }
[data-testid="stChatInput"] button:hover{ transform:scale(1.1); background:var(--ink2); }
[data-testid="stChatInput"] button[disabled]{ background:var(--line2); transform:none; }

/* parent-page FX (created by inject_parent_fx) */
#rag-progress{ position:fixed; top:0; left:0; height:3px; width:100%; z-index:99999; transform-origin:0 50%; transform:scaleX(0);
  background:linear-gradient(90deg,var(--ink2),var(--sem),var(--hyb)); }
#rag-glow{ position:fixed; left:0; top:0; width:560px; height:560px; margin:-280px 0 0 -280px; pointer-events:none; z-index:-1;
  background:radial-gradient(circle, rgba(47,76,200,.10), rgba(12,155,138,.05) 42%, transparent 68%); }
.rag-ripple{ position:absolute; border-radius:50%; pointer-events:none; background:rgba(29,42,109,.18); transform:scale(0); animation:ragRipple .65s ease-out forwards; }
@keyframes ragRipple{ to{ transform:scale(4); opacity:0 } }
.rag-spark{ position:fixed; width:6px; height:6px; border-radius:50%; pointer-events:none; z-index:99998; }

@media (prefers-reduced-motion: reduce){
  *{ animation-duration:.001ms !important; animation-iteration-count:1 !important; transition-duration:.001ms !important; }
  #rag-glow{ display:none; }
}
""".replace("__ICON1__", mask_url("scissors")).replace("__ICON2__", mask_url("network")).replace("__ICON3__", mask_url("scan-search")).replace("__ICON4__", mask_url("bot")).replace("__ICON5__", mask_url("workflow"))

# ----------------------------------------------------------------------------- iframe base
BASE_CSS = TOKENS + """
*{ box-sizing:border-box; margin:0; padding:0; }
html,body{ background:transparent; color:var(--text); font-family:var(--ui); font-size:14px; overflow-x:hidden; -webkit-font-smoothing:antialiased; }
body{ padding:2px 3px 8px; }
h1,h2,h3,h4{ font-family:var(--ui); letter-spacing:-.015em; }
.mono{ font-variant-numeric:tabular-nums; }
.ico{ flex:none; display:inline-block; vertical-align:middle; }
.surf{ background:var(--surface); border:1px solid var(--line); border-radius:var(--r); box-shadow:var(--sh); }
.tilt{ transition:transform .35s var(--ease), box-shadow .35s, border-color .3s;
  transform:perspective(1000px) rotateX(var(--rx,0deg)) rotateY(var(--ry,0deg)) translateY(var(--ty,0px)); position:relative; animation-fill-mode:backwards !important; }
.tilt:hover{ --ty:-3px; border-color:var(--line2); box-shadow:var(--sh2); }
.tilt::before{ content:""; position:absolute; inset:0; border-radius:inherit; pointer-events:none; opacity:0; transition:opacity .3s;
  background:radial-gradient(280px circle at var(--mx,50%) var(--my,50%), rgba(47,76,200,.07), transparent 62%); }
.tilt:hover::before{ opacity:1; }
.rip{ position:absolute; border-radius:50%; background:rgba(29,42,109,.18); transform:scale(0); pointer-events:none; animation:rip .6s ease-out forwards; }
.ripple{ position:relative; overflow:hidden; }
@keyframes rip{ to{ transform:scale(4); opacity:0 } }
@keyframes rise{ from{ opacity:0; transform:translateY(18px) scale(.985) } to{ opacity:1; transform:none } }
@keyframes pop{ 0%{ opacity:0; transform:scale(.4) } 70%{ transform:scale(1.1) } 100%{ opacity:1; transform:scale(1) } }
@keyframes shimmer{ to{ background-position:-200% 0 } }
@keyframes float{ 0%,100%{ transform:translateY(0) } 50%{ transform:translateY(-4px) } }
@keyframes spin{ to{ transform:rotate(360deg) } }
@keyframes pulse{ 0%{ box-shadow:0 0 0 0 var(--pc,rgba(29,42,109,.35)) } 70%,100%{ box-shadow:0 0 0 12px transparent } }
@keyframes fillbar{ from{ transform:scaleX(0) } to{ transform:scaleX(1) } }
@keyframes draw{ to{ stroke-dashoffset:0 } }
@media (prefers-reduced-motion: reduce){
  *{ animation-duration:.001ms !important; animation-delay:0s !important; transition-duration:.001ms !important; }
}
"""

BASE_JS = r"""
const REDUCED = matchMedia('(prefers-reduced-motion: reduce)').matches;
const $ = (s, r=document) => r.querySelector(s), $$ = (s, r=document) => [...r.querySelectorAll(s)];

/* auto-resize the host iframe to its content. Measures the body itself (not scrollHeight, which can never shrink
   below the current frame height) and re-measures on resize, font load and a light poll as a safety net. */
let _lastH = 0;
function fit(){
  try{
    const h = Math.ceil(document.body.getBoundingClientRect().height);
    if (h > 0 && h !== _lastH){
      _lastH = h; const f = window.frameElement; f.style.height = h + 'px'; f.setAttribute('height', h);
      /* Streamlit wraps the frame in an element container with a fixed height: resize it too, otherwise a taller
         component spills over the next element and a shorter one leaves a gap. */
      for (let e = f.parentElement, i = 0; e && i < 4; e = e.parentElement, i++){
        e.style.setProperty('height', h + 'px', 'important'); e.style.setProperty('min-height', h + 'px', 'important'); e.style.setProperty('flex', '0 0 ' + h + 'px', 'important');
        if (e.getAttribute('data-testid') === 'stElementContainer') break;
      }
    }
  }catch(e){}
}
new ResizeObserver(fit).observe(document.body);
addEventListener('resize', fit);
addEventListener('load', () => { fit(); setTimeout(fit, 300); });
(document.fonts && document.fonts.ready ? document.fonts.ready : Promise.resolve()).then(() => { fit(); setTimeout(fit, 250); });
{ let n = 0; const iv = setInterval(() => { fit(); if (++n > 24){ clearInterval(iv); setInterval(fit, 1200); } }, 250); }

/* count-up numbers: <span data-count="1234" data-dec="2" data-pre="" data-suf="" data-delay="200"> */
function countUp(root=document){
  $$('[data-count]', root).forEach(el => {
    const to = parseFloat(el.dataset.count), dec = +(el.dataset.dec||0), pre = el.dataset.pre||'', suf = el.dataset.suf||'';
    const fmt = v => pre + v.toLocaleString(undefined,{minimumFractionDigits:dec,maximumFractionDigits:dec}) + suf;
    if (REDUCED || isNaN(to)) { el.textContent = fmt(to); return; }
    const dur = +(el.dataset.dur||1300), delay = +(el.dataset.delay||0); let t0=null;
    const step = ts => { if(t0===null) t0 = ts+delay; const p = Math.min(Math.max((ts-t0)/dur,0),1);
      const e = p===1 ? 1 : 1-Math.pow(2,-10*p); el.textContent = fmt(to*e); if(p<1) requestAnimationFrame(step); };
    el.textContent = fmt(0); requestAnimationFrame(step);
  });
}

/* gentle 3D tilt + spotlight following the pointer */
function bindTilt(root=document){
  $$('.tilt', root).forEach(el => {
    if (el._tilt) return; el._tilt = true;
    el.addEventListener('pointermove', e => {
      const r = el.getBoundingClientRect(), px = (e.clientX-r.left)/r.width, py = (e.clientY-r.top)/r.height;
      el.style.setProperty('--ry', ((px-.5)*4).toFixed(2)+'deg'); el.style.setProperty('--rx', ((.5-py)*4).toFixed(2)+'deg');
      el.style.setProperty('--mx', (px*100)+'%'); el.style.setProperty('--my', (py*100)+'%');
    });
    el.addEventListener('pointerleave', () => { el.style.setProperty('--rx','0deg'); el.style.setProperty('--ry','0deg'); });
  });
}

/* material ripple */
document.addEventListener('pointerdown', e => {
  const host = e.target.closest('.ripple'); if(!host) return;
  const r = host.getBoundingClientRect(), s = Math.max(r.width, r.height), d = document.createElement('span');
  d.className = 'rip'; d.style.cssText = `width:${s}px;height:${s}px;left:${e.clientX-r.left-s/2}px;top:${e.clientY-r.top-s/2}px`;
  host.appendChild(d); setTimeout(() => d.remove(), 650);
});

addEventListener('DOMContentLoaded', () => { countUp(); bindTilt(); fit(); });
"""


def _embed(doc: str, height: int, scrolling: bool = False):
    """components.v1.html is deprecated upstream. Use it (as requested) while it exists; if a Streamlit release
    removes it, fall back to st.iframe, whose height="content" sizes itself natively. Set RAG_UI_USE_ST_IFRAME=1
    to force the fallback path."""
    if not os.environ.get("RAG_UI_USE_ST_IFRAME"):
        try:
            components.html(doc, height=height, scrolling=scrolling)
            return
        except (AttributeError, RuntimeError, NotImplementedError):
            pass
    st.iframe(doc, height="content" if height else 1)


def render(body: str, height: int = 300, css: str = "", script: str = "", scrolling: bool = False):
    """Render an animated HTML component. `height` is only the first-paint guess; the iframe
    resizes itself to its content via BASE_JS."""
    doc = (
        "<!doctype html><html><head><meta charset='utf-8'>"
        f"<style>{BASE_CSS}{css}</style></head><body>{body}"
        f"<script>try{{{BASE_JS}\n{script}}}catch(err){{console.error(err)}}</script></body></html>"
    )
    _embed(doc, height, scrolling)


def inject_global_css():
    st.markdown(f"<style>{GLOBAL_CSS}</style>", unsafe_allow_html=True)


_PARENT_FX = r"""
try{
  const P = window.parent, D = P.document;
  if (P.__ragfx) P.__ragfx.cleanup();           // re-run safe: remove old listeners first
  const mk = (id) => { let e = D.getElementById(id); if(!e){ e = D.createElement('div'); e.id = id; D.body.appendChild(e);} return e; };
  const bar = mk('rag-progress'), glow = mk('rag-glow');
  const reduced = P.matchMedia('(prefers-reduced-motion: reduce)').matches;
  let tx=P.innerWidth/2, ty=P.innerHeight/3, gx=tx, gy=ty, raf;

  const onMove = e => { tx = e.clientX; ty = e.clientY; };
  const loop = () => { gx += (tx-gx)*.09; gy += (ty-gy)*.09; glow.style.transform = `translate(${gx}px,${gy}px)`; raf = requestAnimationFrame(loop); };
  if(!reduced){ D.addEventListener('pointermove', onMove); loop(); }

  const onScroll = e => {
    const t = e.target; if(!t || t.nodeType !== 1) return;
    const max = t.scrollHeight - t.clientHeight; if(max < 40) return;
    bar.style.transform = `scaleX(${Math.min(1, t.scrollTop/max)})`;
  };
  D.addEventListener('scroll', onScroll, true);

  const COLORS = ['#0c9b8a','#6a56f0','#e08a00','#e5484d','#2f7df6'];
  const onClick = e => {
    const b = e.target.closest && e.target.closest('button'); if(!b || reduced) return;
    const r = b.getBoundingClientRect(), s = Math.max(r.width, r.height), d = D.createElement('span');
    d.className = 'rag-ripple'; d.style.cssText = `width:${s}px;height:${s}px;left:${e.clientX-r.left-s/2}px;top:${e.clientY-r.top-s/2}px`;
    b.style.position = b.style.position || 'relative'; b.style.overflow = 'hidden'; b.appendChild(d); setTimeout(()=>d.remove(), 700);
    if (b.closest('[data-testid="stSidebar"]') || b.getAttribute('role') === 'tab') return;
    for(let i=0;i<10;i++){                           // spark burst from the click point
      const sp = D.createElement('i'); sp.className='rag-spark'; sp.style.background = COLORS[i%COLORS.length];
      sp.style.left = e.clientX+'px'; sp.style.top = e.clientY+'px'; D.body.appendChild(sp);
      const a = Math.PI*2*i/10 + Math.random()*.5, dist = 40 + Math.random()*50;
      sp.animate([{transform:'translate(0,0) scale(1)',opacity:1},{transform:`translate(${Math.cos(a)*dist}px,${Math.sin(a)*dist}px) scale(0)`,opacity:0}],
        {duration:600+Math.random()*300, easing:'cubic-bezier(.2,.8,.2,1)'}).onfinish = () => sp.remove();
    }
  };
  D.addEventListener('click', onClick, true);

  P.__ragfx = { cleanup(){ cancelAnimationFrame(raf); D.removeEventListener('pointermove', onMove);
    D.removeEventListener('scroll', onScroll, true); D.removeEventListener('click', onClick, true); } };
}catch(err){ console.warn('rag fx unavailable', err); }
"""


def inject_parent_fx():
    _embed(f"<script>{_PARENT_FX}</script>", 0)


_GROUP_ICONS = {"doc": "file-text", "chunk": "scissors", "embed": "network", "retr": "scan-search", "chat": "bot"}
_ICON_CSS = "".join(
    f'.st-key-grp_{k} [data-testid="stExpander"] summary::before{{background-image:{bg_url(v, "#5b6585")};}}'
    f'.st-key-grp_{k} [data-testid="stExpander"] details[open] > summary::before{{background-image:{bg_url(v, "#ffffff")};}}'
    for k, v in _GROUP_ICONS.items()
) + f'.st-key-reset{{--ri:{mask_url("rotate-ccw")};}}'


def _cssq(t: str) -> str:
    return str(t).replace("\\", "").replace('"', "").replace("\n", " ")[:28]


def inject_sidebar_state(summaries: dict):
    """Icons for the sidebar groups plus the live 'current setting' pill on each (read from session_state)."""
    pills = "".join(f'.st-key-grp_{k} [data-testid="stExpander"] summary::after{{content:"{_cssq(v)}"}}' for k, v in summaries.items())
    st.markdown(f"<style>{_ICON_CSS}{pills}</style>", unsafe_allow_html=True)
