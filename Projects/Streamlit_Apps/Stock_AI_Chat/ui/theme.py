"""Theme + shared plumbing for Stock AI Chat (light modern fintech).

Three layers (same architecture that ships reliably on Databricks Apps):
  1. GLOBAL_CSS   -> injected with st.markdown; restyles native Streamlit widgets.
  2. render()     -> wraps HTML in a self-contained iframe via components.html,
                      sharing BASE_CSS (tokens, keyframes) and BASE_JS (auto-fit,
                      count-up, tilt, ripple) so every surface feels like one system.
  3. inject_parent_fx() -> zero-height component whose JS decorates the parent page
                      (scroll progress, cursor glow, click ripples).

Colour carries meaning: green = gains, red = losses, blue = brand/actions, teal = accent.
Fonts are self-hosted from ./static/fonts (see .streamlit/config.toml).
"""
import json
import os

import streamlit as st
import streamlit.components.v1 as components

from .icons import _P

FONT_FACE = """
@font-face{font-family:'Plus Jakarta Sans';src:url('/app/static/fonts/plus-jakarta-sans-latin-wght-normal.woff2') format('woff2');font-weight:200 800;font-style:normal;font-display:swap}
"""

TOKENS = FONT_FACE + """
:root{
  --bg:#f4f7fb; --surface:#ffffff; --surface2:#f7f9fd; --line:#e4eaf3; --line2:#d3dcee;
  --text:#0d1b33; --muted:#5c6b85;
  --ink:#0f57c2; --ink2:#0b429a; --inkbg:rgba(15,87,194,.08);
  --teal:#0ea891; --teal-ink:#0a8272; --tealbg:rgba(14,168,145,.10);
  --pos:#0c9d6e; --pos-ink:#0a7d57; --posbg:rgba(12,157,110,.10);
  --neg:#e8535e; --neg-ink:#c43440; --negbg:rgba(232,83,94,.10);
  --warm:#f59e0b; --warm-ink:#b47307; --warmbg:rgba(245,158,11,.12);
  --ui:'Plus Jakarta Sans',system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;
  --sh:0 1px 2px rgba(13,27,51,.05), 0 12px 28px -16px rgba(13,27,51,.20);
  --sh2:0 2px 4px rgba(13,27,51,.06), 0 22px 40px -20px rgba(13,27,51,.30);
  --r:16px; --ease:cubic-bezier(.2,.8,.2,1); --spring:cubic-bezier(.34,1.56,.64,1);
}
"""

# ------------------------------------------------------------------ global (parent page)
GLOBAL_CSS = (TOKENS + """
html, body{ background:var(--bg); }
.stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"]{ font-family:var(--ui); color:var(--text); background:transparent !important; }
.stApp :where(p,label,li,input,textarea,button,h1,h2,h3,h4,[data-baseweb="select"] div){ font-family:var(--ui); }
h1,h2,h3,h4{ letter-spacing:-.015em !important; color:var(--text); }

/* fine dot-grid backdrop: a calm trading-desk texture, distinct from a flat wash */
.stApp::before{ content:""; position:fixed; inset:0; z-index:-1; pointer-events:none;
  background-image:radial-gradient(rgba(15,87,194,.05) 1px, transparent 1px);
  background-size:26px 26px;
  mask-image:linear-gradient(180deg, rgba(0,0,0,.9), rgba(0,0,0,.25) 55%, rgba(0,0,0,.9));
  -webkit-mask-image:linear-gradient(180deg, rgba(0,0,0,.9), rgba(0,0,0,.25) 55%, rgba(0,0,0,.9)); }
.stApp::after{ content:""; position:fixed; inset:-10%; z-index:-1; pointer-events:none;
  background:
    radial-gradient(640px 420px at 92% -4%, rgba(15,87,194,.10), transparent 62%),
    radial-gradient(680px 500px at -6% 104%, rgba(14,168,145,.09), transparent 62%);
  animation:mktDrift 26s ease-in-out infinite alternate; }
@keyframes mktDrift{ to{ transform:translate3d(22px,-18px,0) scale(1.05) } }

/* the native header strip is zero-height and invisible, but Streamlit mounts the
   sidebar-expand button inside it when the sidebar is collapsed - surface ONLY that
   button, pinned to the viewport as the icon that reopens the sidebar
   (pattern proven against the Streamlit 1.68 bundle, same as Ontology Manager) */
header[data-testid="stHeader"]{ display:block !important; height:0 !important; min-height:0 !important;
  background:transparent !important; box-shadow:none !important; border:0 !important;
  overflow:visible !important; pointer-events:none; z-index:1002 !important; }
header[data-testid="stHeader"] > *{ visibility:hidden; }
[data-testid="stExpandSidebarButton"]{ visibility:visible !important; pointer-events:auto !important;
  position:fixed; top:10px; left:8px; width:40px; height:40px; padding:0 !important; border-radius:12px;
  background:#fff; border:1px solid var(--line); box-shadow:var(--sh); z-index:1001;
  display:inline-flex; align-items:center; justify-content:center;
  transition:transform .3s var(--spring), border-color .25s; }
[data-testid="stExpandSidebarButton"]:hover{ transform:scale(1.06); border-color:var(--ink); }
[data-testid="stExpandSidebarButton"] *{ display:none !important; }
/* icon as a pure-CSS chevron (a mask with an SVG data-URI failed to apply here) */
[data-testid="stExpandSidebarButton"]::before{ content:""; width:11px; height:11px;
  border-top:2.5px solid var(--ink); border-right:2.5px solid var(--ink);
  transform:rotate(45deg); transition:transform .3s var(--spring); }
[data-testid="stExpandSidebarButton"]:hover::before{ transform:rotate(45deg) translateX(2px); }
/* the native chip doubles as the rail's top "open" control - it stays visible and
   carries Streamlit's own click handler (the one interaction guaranteed to work) */
/* zero-height fx/bridge embeds must run but never show (their 'st.iframe' chip leaks onto the page) */
.st-key-pfhost, .st-key-lbhost{ display:none !important; }
/* hidden row-pick buttons behind the Stocks board (clicked from inside the iframe) */
.st-key-tblpicks{ height:0 !important; min-height:0 !important; max-height:0 !important;
  overflow:hidden !important; visibility:hidden !important; flex:0 0 0 !important; margin:0 !important; }
.block-container{ padding:.6rem 2rem 8.5rem !important; max-width:1400px; }
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"]{ gap:.7rem; }

/* entrance on (re)run: opacity-only fade - transforms here are what made every
   rerun feel choppy (the whole page slid/scaled on each click) */
[data-testid="stElementContainer"], [data-testid="stTabs"]{ animation:mktFade .26s ease both; }
@keyframes mktFade{ from{opacity:0} to{opacity:1} }
@keyframes mktIn{ from{opacity:0; transform:translateY(12px) scale(.995)} to{opacity:1; transform:none} }
html{ scroll-behavior:smooth; }

/* ---------------------------------------------------------- sidebar geometry */
[data-testid="stSidebar"]{ background:#fbfcfe; border-right:1px solid var(--line); padding-top:0 !important; position:relative; }
[data-testid="stSidebar"][data-collapsed="false"]{ width:296px !important; min-width:296px !important; max-width:296px !important; }
/* collapse chevron floats top-right OUT of flow - no empty strip above the first item */
[data-testid="stSidebarHeader"]{ position:absolute; top:5px; right:6px; z-index:6;
  padding:0 !important; min-height:0 !important; height:30px; margin-bottom:0; }
[data-testid="stSidebarContent"]{ padding:4px 4px 0 !important; }
[data-testid="stSidebarUserContent"]{ padding:4px 12px 0 !important; }
[data-testid="stSidebarUserContent"] > div > [data-testid="stVerticalBlock"]{ min-height:calc(100vh - 92px); gap:.15rem; }
.sb-brand{ display:flex; align-items:center; gap:10px; padding:6px 2px 14px; }
.sb-brand .sb-logo{ flex:none; width:38px; height:38px; border-radius:12px; background:linear-gradient(135deg,#1e63cf,var(--ink2)); color:#fff; display:inline-flex; align-items:center; justify-content:center; box-shadow:var(--sh); }
.sb-brand b{ display:block; font-size:15px; font-weight:800; letter-spacing:-.01em; line-height:1.2; }
.sb-brand small{ display:block; font-size:11px; color:var(--muted); font-weight:600; }
.sb-label{ font-size:11.5px; font-weight:700; color:var(--muted); padding:8px 10px 8px; letter-spacing:.07em; text-transform:uppercase; }
.sb-updated{ font-size:11px; color:var(--muted); text-align:center; padding:2px 0 6px; opacity:.85; }

/* collapse chevron inside the sidebar header (stSidebarCollapseButton in Streamlit 1.68+) */
[data-testid="stSidebarHeader"] button{
  position:relative; width:30px !important; height:30px !important; min-height:30px !important; padding:0 !important;
  opacity:1 !important; visibility:visible !important;
  border-radius:10px !important; background:#eef2f9 !important; border:1px solid var(--line) !important;
  box-shadow:none !important;
  transition:background .25s, border-color .25s, transform .35s var(--spring); }
[data-testid="stSidebarHeader"] button > *{ display:none !important; }  /* native glyph is NOT always an <svg> - hide everything, keep the CSS chevron */
[data-testid="stSidebarHeader"] button::before{
  content:""; position:absolute; left:50%; top:50%; width:9px; height:9px; margin:-4.5px 0 0 -2.5px;
  border-left:2.4px solid var(--muted); border-bottom:2.4px solid var(--muted);
  transform:rotate(45deg); transition:border-color .25s, transform .4s var(--spring); }
[data-testid="stSidebarHeader"] button:hover{
  background:var(--ink) !important; border-color:var(--ink2) !important; transform:scale(1.07); }
[data-testid="stSidebarHeader"] button:hover::before{ border-color:#fff; transform:rotate(45deg) translateX(-2.5px); }
[data-testid="stSidebarHeader"] button:active{ transform:scale(.9); }

/* minimised sidebar = a 56px icon rail (Streamlit 1.68 keeps the section mounted with
   data-collapsed="true"; there is no aria-expanded in this version). Streamlit hides the
   collapsed section's own content, so the rail's icons are drawn by inject_parent_fx()
   as #mkt-rail on the parent page (same approach as Ontology Manager's #om-rail). */
[data-testid="stSidebar"][data-collapsed="true"]{ display:block !important; position:fixed !important;
  left:0 !important; top:0 !important; bottom:0 !important; width:56px !important;
  min-width:56px !important; max-width:56px !important; transform:none !important;
  visibility:visible !important; z-index:1000 !important; }
[data-testid="stSidebar"][data-collapsed="true"] [data-testid="stSidebarHeader"],
[data-testid="stSidebar"][data-collapsed="true"] [data-testid="stSidebarContent"],
[data-testid="stSidebar"][data-collapsed="true"] [data-testid="stSidebarUserContent"],
[data-testid="stSidebar"][data-collapsed="true"] .sb-label{ display:none !important; }
/* the JS-drawn rail itself (visible only while the sidebar is collapsed) */
#mkt-rail{ position:fixed; left:0; top:0; width:56px; padding:62px 0 14px; display:none;
  flex-direction:column; align-items:center; gap:10px; z-index:1001; }
#mkt-rail .mktr{ width:40px; height:40px; padding:0; border-radius:12px; background:#fff;
  border:1px solid var(--line); box-shadow:var(--sh); color:var(--muted); cursor:pointer;
  display:inline-flex; align-items:center; justify-content:center;
  transition:transform .3s var(--spring), border-color .25s, color .25s; }
#mkt-rail .mktr:hover{ transform:scale(1.06); border-color:var(--ink); color:var(--ink); }
#mkt-rail .mktr:active{ transform:scale(.9); }
#mkt-rail .mktr svg{ display:block; }
#mkt-rail .mktr.open{ color:var(--ink); }
/* the strip is position:fixed (out of normal flow), so push the main content clear while collapsed */
body:has([data-testid="stSidebar"][data-collapsed="true"]) .block-container{ margin-left:56px !important; }

/* collapsible groups: proper grid header - icon | full-width title | chevron,
   with the live value pill on its own row under the title (never squeezes it) */
[data-testid="stSidebar"] [data-testid="stExpander"]{ border:0 !important; background:transparent !important; box-shadow:none !important; margin:0 0 6px; border-radius:12px; }
[data-testid="stSidebar"] [data-testid="stExpander"] details{ border:0 !important; background:transparent !important; }
[data-testid="stSidebar"] [data-testid="stExpander"] summary{
  display:grid !important;
  grid-template-columns:32px minmax(0,1fr) auto;
  grid-template-rows:auto auto;
  column-gap:11px; row-gap:4px; align-items:center;
  padding:10px 8px 10px 9px !important; border-radius:12px; font-weight:650; color:var(--text);
  transition:background .2s; }
[data-testid="stSidebar"] [data-testid="stExpander"] summary:hover{ background:#eef2f9; }
[data-testid="stSidebar"] [data-testid="stExpander"] summary > span:first-of-type{ display:contents; }
[data-testid="stSidebar"] [data-testid="stExpander"] summary > span:first-of-type > div{
  grid-column:2; grid-row:1; min-width:0; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
[data-testid="stSidebar"] [data-testid="stExpander"] summary p{ font-weight:700; font-size:.9rem; margin:0; }
[data-testid="stSidebar"] [data-testid="stExpander"] summary > span:first-of-type > span{
  grid-column:3; grid-row:1 / span 2; align-self:center; display:inline-flex; color:var(--muted); }
[data-testid="stSidebar"] [data-testid="stExpander"] summary > svg{
  grid-column:1; grid-row:1 / span 2; vertical-align:middle;
  width:32px; height:32px; padding:8px; box-sizing:border-box; border-radius:10px;
  background-color:#e8eef8; color:var(--muted);
  transition:background-color .3s, transform .4s var(--spring); }
[data-testid="stSidebar"] [data-testid="stExpander"] summary::after{
  grid-column:2; grid-row:2; justify-self:start; max-width:100%;
  font-size:10.5px; font-weight:700; color:var(--muted); line-height:1;
  background:#eef2f9; padding:4px 9px; border-radius:999px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
[data-testid="stSidebar"] [data-testid="stExpander"] details[open] > summary{ background:#eff3fa; }
[data-testid="stSidebar"] [data-testid="stExpander"] details[open] > summary > svg{ background-color:var(--ink); color:#fff; transform:rotate(-6deg) scale(1.05); }
[data-testid="stSidebar"] [data-testid="stExpander"] details[open] > summary::after{ background:#fff; color:var(--ink); box-shadow:inset 0 0 0 1px var(--line2); }
[data-testid="stSidebar"] [data-testid="stExpanderDetails"]{ margin:6px 0 12px 42px; padding:2px 0 2px 16px; border:0 !important; border-left:2px solid var(--line) !important; animation:mktIn .4s var(--ease) both; }

/* per-group icons are real inline SVGs injected by inject_parent_fx() into each
   summary (CSS masks with SVG data-URIs failed to apply on the deployed browser) */

/* radios -> selectable rows */
[data-testid="stSidebar"] [data-testid="stRadio"] label{
  transition:transform .25s var(--spring), background .25s, box-shadow .25s; border-radius:10px; padding:.32rem .55rem; margin-bottom:1px; }
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover{ transform:translateX(3px); background:#eef2f9; }
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked){ background:var(--inkbg); font-weight:600; }

/* status footer pinned to the bottom of the sidebar */
[data-testid="stSidebarUserContent"] [data-testid="stLayoutWrapper"]:has(> .st-key-sb_footer){ position:sticky; bottom:0; margin-top:auto; z-index:5; background:linear-gradient(180deg, rgba(251,252,254,0), #fbfcfe 18%); }
.st-key-sb_footer{ padding:14px 2px 14px; }
.sb-status{ display:flex; align-items:center; gap:11px; padding:11px 13px; border-radius:13px; background:#fff; border:1px solid var(--line); box-shadow:var(--sh); margin-bottom:9px; }
.sb-status .dot{ flex:none; width:9px; height:9px; border-radius:50%; background:var(--pos); box-shadow:0 0 0 0 rgba(12,157,110,.5); animation:mktDot 2.2s ease-out infinite; }
.sb-status.idle .dot{ background:var(--line2); animation:none; }
.sb-status b{ display:block; font-size:13px; font-weight:700; line-height:1.25; }
.sb-status small{ display:block; font-size:11.5px; color:var(--muted); font-weight:500; margin-top:1px; }
@keyframes mktDot{ 0%{box-shadow:0 0 0 0 rgba(12,157,110,.5)} 70%,100%{box-shadow:0 0 0 9px rgba(12,157,110,0)} }

/* full-width refresh button (inline SVG injected by inject_parent_fx, spins on hover) */
.st-key-sb_refresh button{ width:100%; border-radius:11px; justify-content:center; gap:8px; }
.st-key-sb_refresh button svg{ width:15px; height:15px; transition:transform .5s var(--spring); }
.st-key-sb_refresh button:hover svg{ transform:rotate(-200deg); }

/* segmented view toggle */
[data-testid="stSegmentedControl"]{ background:#fff; border:1px solid var(--line); border-radius:999px; padding:4px; box-shadow:var(--sh); }
[data-testid="stSegmentedControl"] label{ border-radius:999px; transition:background .25s, transform .25s var(--spring); }
[data-testid="stSegmentedControl"] label:hover{ transform:translateY(-1px); }
[data-testid="stSegmentedControl"] label:has(input:checked){ background:linear-gradient(135deg,#1e63cf,var(--ink2)); box-shadow:0 6px 14px -8px rgba(15,87,194,.6); }
[data-testid="stSegmentedControl"] label:has(input:checked) div{ color:#fff !important; }

/* chat input pinned to the viewport (some builds unpin it inside tabs) */
[data-testid="stBottom"]{ position:fixed !important; bottom:0 !important; left:0 !important;
  right:0 !important; z-index:997 !important; background:transparent !important; border:0 !important;
  box-shadow:none !important; padding:0 2rem 14px !important; pointer-events:none !important; }
[data-testid="stBottom"] > *{ pointer-events:auto; }
/* no white band: strip every background inside the pinned layer... */
[data-testid="stBottom"] *{ background:transparent !important; box-shadow:none !important;
  border:0 !important; outline:none !important; }
/* ...then float the input itself as frosted glass (higher specificity, declared after) */
[data-testid="stBottom"] [data-testid="stChatInput"]{
  background:rgba(255,255,255,.55) !important;
  backdrop-filter:blur(18px) saturate(160%); -webkit-backdrop-filter:blur(18px) saturate(160%);
  border:1px solid rgba(255,255,255,.65) !important; border-radius:999px !important;
  box-shadow:0 18px 44px -16px rgba(15,23,42,.35), 0 2px 8px -4px rgba(15,87,194,.18) !important;
  overflow:hidden !important;
  transition:box-shadow .3s, border-color .25s, background .3s; }
[data-testid="stBottom"] [data-testid="stChatInput"]:focus-within{
  background:rgba(255,255,255,.72) !important; border-color:rgba(30,99,207,.55) !important;
  box-shadow:0 20px 48px -16px rgba(15,23,42,.4), 0 0 0 3px rgba(30,99,207,.14) !important; }
/* only the input floats: compact centered pill card, no band behind it */
[data-testid="stBottomBlockContainer"]{ max-width:860px !important; margin:0 auto !important;
  padding:0 !important; background:transparent !important; }
/* quick-prompt chips stick just above the floating input, centered to match */
.st-key-chipbar{ position:sticky; bottom:96px; z-index:996; padding:2px 0 4px; max-width:860px; margin:0 auto; }

/* stocks tab: trim the composer's bottom padding (composer hidden there) */
.mkt-stocks .block-container{ padding:.6rem 2rem 2.5rem !important; }

/* sliders */
[data-testid="stSlider"] [role="slider"]{ transition:transform .25s var(--spring); animation:mktThumb 2.8s ease-out infinite; }
[data-testid="stSlider"] [role="slider"]:hover, [data-testid="stSlider"] [role="slider"]:active{ transform:scale(1.3); }
@keyframes mktThumb{ 0%{box-shadow:0 0 0 0 rgba(15,87,194,.35)} 70%,100%{box-shadow:0 0 0 11px rgba(15,87,194,0)} }

/* inputs / selects / number boxes: one consistent white card - kills the grey->white flash on hover */
[data-testid="stTextInput"] [data-baseweb="input"], [data-testid="stNumberInput"] [data-baseweb="input"],
[data-testid="stTextArea"] [data-baseweb="textarea"], [data-baseweb="select"] > div{
  background:#fff !important; border:1px solid var(--line2) !important; border-radius:12px !important; overflow:hidden;
  transition:border-color .25s, box-shadow .3s; }
[data-testid="stTextInput"] input, [data-testid="stNumberInput"] input, [data-testid="stTextArea"] textarea,
[data-baseweb="base-input"], [data-baseweb="input"] > div{
  background:transparent !important; box-shadow:none !important; }
[data-testid="stTextInput"] input:focus, [data-testid="stNumberInput"] input:focus,
[data-testid="stTextArea"] textarea:focus{ border:0 !important; box-shadow:none !important; outline:none !important; }
[data-testid="stTextInput"] [data-baseweb="input"]:focus-within,
[data-testid="stNumberInput"] [data-baseweb="input"]:focus-within,
[data-testid="stTextArea"] [data-baseweb="textarea"]:focus-within,
[data-baseweb="select"] > div:focus-within{
  border-color:var(--ink) !important; box-shadow:0 0 0 4px rgba(15,87,194,.13) !important; }
[data-testid="stTextInput"] [data-baseweb="input"]:hover, [data-testid="stNumberInput"] [data-baseweb="input"]:hover,
[data-testid="stTextArea"] [data-baseweb="textarea"]:hover, [data-baseweb="base-input"]:hover,
[data-baseweb="select"] > div:hover{ background:#fff !important; border-color:var(--ink) !important; }
[data-testid="stTextInput"] input{ font-size:1.02rem; padding:.85rem 1rem; }
[data-testid="stCheckbox"] label{ padding:.2rem .3rem; border-radius:9px; transition:background .2s; }
[data-testid="stCheckbox"] label:hover{ background:#eef2f9; }

/* buttons: pills that lift */
.stButton > button{
  position:relative; overflow:hidden; border-radius:999px; border:1px solid var(--line2); background:#fff; color:var(--text);
  font-size:.8rem; font-weight:600; padding:.38rem .95rem; box-shadow:0 1px 2px rgba(13,27,51,.05);
  transition:transform .3s var(--spring), border-color .25s, background .25s, box-shadow .3s, color .25s; }
.stButton > button:hover{ transform:translateY(-3px); border-color:var(--ink); color:var(--ink); box-shadow:0 12px 22px -12px rgba(15,87,194,.45); }
.stButton > button:active{ transform:scale(.95); }
.stButton > button p{ white-space:normal !important; overflow:visible !important; text-overflow:clip !important; line-height:1.3; }
.stButton > button{ height:auto; min-height:2.4rem; }

/* primary buttons: solid brand gradient with WHITE text (Streamlit's dark-navy fill + our
   dark text forced by the generic rule above was navy-on-navy and illegible) */
.stButton > button[kind="primary"], .stButton > button[data-testid="stBaseButton-primary"]{
  background:linear-gradient(135deg, #1e63cf, var(--ink2)); border:1px solid var(--ink2); color:#fff !important;
  box-shadow:0 8px 18px -10px rgba(15,87,194,.65); }
.stButton > button[kind="primary"] p{ color:#fff !important; }
.stButton > button[kind="primary"]:hover{
  background:linear-gradient(135deg, var(--ink2), #09356f); border-color:#09356f; color:#fff !important;
  transform:translateY(-3px); box-shadow:0 14px 26px -12px rgba(15,87,194,.6); }
.stButton > button[kind="primary"]:active{ transform:scale(.95); }

[data-testid="stAlert"]{ border-radius:14px; animation:mktIn .5s var(--ease) both; }
[data-testid="stChatMessage"][aria-label="assistant"]{ transition:transform .25s var(--spring), box-shadow .3s, border-color .25s; }
[data-testid="stChatMessage"][aria-label="assistant"]:hover{ transform:translateY(-2px); box-shadow:var(--sh2); border-color:var(--line2); }
[data-testid="stStatus"]{ background:#fff; border:1px solid var(--line); border-radius:14px; box-shadow:var(--sh); transition:box-shadow .3s, border-color .25s; }
[data-testid="stStatus"]:hover{ box-shadow:var(--sh2); border-color:var(--line2); }
[data-testid="stStatus"] summary{ cursor:pointer; }
[data-testid="stStatus"] svg{ animation:mktPulse 1.4s ease-in-out infinite; }
@keyframes mktPulse{ 0%,100%{ opacity:.45; transform:scale(.94) } 50%{ opacity:1; transform:scale(1.06) } }
/* typing indicator (three bouncing dots) */
.mkt-typing{ display:inline-flex; gap:5px; padding:8px 2px; }
.mkt-typing span{ width:7px; height:7px; border-radius:50%; background:var(--ink); opacity:.3; animation:typingB 1.1s infinite; }
.mkt-typing span:nth-child(2){ animation-delay:.18s; }
.mkt-typing span:nth-child(3){ animation-delay:.36s; }
@keyframes typingB{ 0%,100%{ opacity:.25; transform:translateY(0) } 40%{ opacity:1; transform:translateY(-4px) } }
/* chat tables + code get the same card treatment */
[data-testid="stChatMessage"] table{ border-collapse:separate; border-spacing:0; border-radius:10px; overflow:hidden; }
[data-testid="stChatMessage"] th{ background:var(--inkbg); }
[data-testid="stChatMessage"] th, [data-testid="stChatMessage"] td{ border:1px solid var(--line); padding:6px 12px; }
/* colored markdown: marker-highlight bold, prices/tickers as chips, tinted lead-ins */
[data-testid="stChatMessage"] strong{ background:linear-gradient(transparent 62%, rgba(30,99,207,.15) 62%); padding:0 2px; border-radius:2px; }
[data-testid="stChatMessage"] li::marker{ color:var(--ink); }
[data-testid="stChatMessage"] code{ background:rgba(15,23,42,.05); border:1px solid var(--line); border-radius:8px; padding:2px 8px; color:var(--ink); font-weight:700; font-size:.92em; }
[data-testid="stChatMessage"] blockquote{ border-left:3px solid var(--ink); background:var(--inkbg); border-radius:0 12px 12px 0; padding:8px 14px; }
[data-testid="stChatMessage"] hr{ border:0; border-top:1px dashed var(--line); margin:14px 0; }
.vbadge{ display:inline-block; padding:1px 10px; border-radius:999px; font-weight:800; margin:0 2px; }
.vbadge.vbuy{ color:#0c9d6e; background:rgba(12,157,110,.13); }
.vbadge.vhold, .vbadge.vwait{ color:#b45309; background:rgba(245,158,11,.16); }
.vbadge.vavoid{ color:#c03540; background:rgba(232,83,94,.13); }
.mlbl{ font-weight:800; color:var(--ink); }
.mlbl-why{ color:#1e63cf; }
.mlbl-entry{ color:#0c9d6e; }
.mlbl-exit{ color:#b45309; }
.mlbl-risk{ color:#c03540; }
[data-testid="stCaptionContainer"]{ color:var(--muted); }

/* ---------------------------------------------------------- top tab switcher */
/* Streamlit >=1.69 renders tabs with react-aria: [role=tablist]/[role=tab] and
   .react-aria-* classes - there are NO data-baseweb tab attributes anymore. */
[data-testid="stTabs"] [role="tablist"]{ gap:6px; width:fit-content; background:#fff; padding:5px;
  border:1px solid var(--line); border-radius:999px; box-shadow:var(--sh); }
[data-testid="stTabs"] [role="tab"]{ border-radius:999px !important; padding:7px 20px !important; margin:0;
  background:transparent; border:0 !important; font-family:var(--ui);
  transition:transform .3s var(--spring), background .25s, box-shadow .25s; }
[data-testid="stTabs"] [role="tab"] *{ font-size:.92rem; font-weight:700; color:var(--muted) !important; margin:0; }
[data-testid="stTabs"] [role="tab"]:hover{ transform:translateY(-2px); }
[data-testid="stTabs"] [role="tab"]:hover *{ color:var(--ink) !important; }
[data-testid="stTabs"] [role="tab"][aria-selected="true"]{ background:linear-gradient(135deg,#1e63cf,var(--ink2));
  box-shadow:0 8px 18px -10px rgba(15,87,194,.65); }
[data-testid="stTabs"] [role="tab"][aria-selected="true"] *{ color:#fff !important; }
[data-testid="stTabs"] .react-aria-SelectionIndicator{ display:none !important; }
/* the custom iframe tab bar (ui/tabsbar.py) takes over once its JS is alive (it only
   sets body.mkt-tabs-ready AFTER it has found the native [role=tab] buttons);
   if that iframe ever fails, the native tabs above remain the visible fallback */
body.mkt-tabs-ready [data-testid="stTabs"] [role="tablist"]{ display:none !important; }
body.mkt-tabs-ready [data-testid="stTabs"]{ gap:0 !important; }

/* ---------------------------------------------------------- chat canvas */
/* native avatars -> branded gradient tiles (wildcard: the testid has changed upstream before) */
[data-testid="stChatMessage"] [data-testid*="vatar"]{
  width:34px !important; height:34px !important; min-width:34px !important; flex:none !important;
  border-radius:12px !important; border:0 !important;
  background:linear-gradient(135deg,#1e63cf,#0b429a) !important;
  display:inline-flex !important; align-items:center; justify-content:center;
  box-shadow:0 6px 14px -8px rgba(15,87,194,.6); overflow:hidden; }
[data-testid="stChatMessage"] [data-testid*="vatar"] svg,
[data-testid="stChatMessage"] [data-testid*="vatar"] img,
[data-testid="stChatMessage"] [data-testid*="vatar"] span{ display:none !important; }
[data-testid="stChatMessage"] [data-testid*="vatar"]::after{
  content:"\\2726 "; color:#fff; font-size:15px; line-height:1; }
[data-testid="stChatMessage"][aria-label="user"] [data-testid*="vatar"]{
  background:linear-gradient(135deg,#64748b,#334155) !important;
  box-shadow:0 6px 14px -8px rgba(51,65,85,.55); }
[data-testid="stChatMessage"]{ background:#fff; border:1px solid var(--line); border-radius:16px; padding:12px 16px; box-shadow:var(--sh); animation:msgIn .32s var(--ease) both; display:flex; gap:12px; align-items:flex-start; }
@keyframes msgIn{ from{opacity:0; transform:translateY(8px)} to{opacity:1; transform:none} }
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] p{ line-height:1.65; }
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] table{ font-size:.9rem; }

/* hide native avatars (we style the bubbles themselves) */
[data-testid="stChatMessage"] [data-testid="stChatMessageAvatar"],
[data-testid="stChatMessage"] [data-testid="stAvatar"],
[data-testid="stChatMessage"] [data-testid="stAvatarImage"]{ display:none !important; }

/* user: gradient bubble, right-aligned */
[data-testid="stChatMessage"][aria-label="user"]{ background:transparent !important; border:0 !important; box-shadow:none !important; padding:4px 2px; justify-content:flex-end; }
[data-testid="stChatMessage"][aria-label="user"] [data-testid="stMarkdownContainer"]{
  width:fit-content; margin-left:auto; max-width:86%;
  background:linear-gradient(135deg, #2266d4, var(--ink2)); color:#fff;
  padding:.6rem 1rem; border-radius:16px 16px 4px 16px; box-shadow:var(--sh); }
[data-testid="stChatMessage"][aria-label="user"] p{ color:#fff !important; margin:0; font-weight:600; }

/* chat input: floating white bar */
[data-testid="stChatInput"]{ background:#fff; border:1px solid var(--line2); border-radius:16px; box-shadow:var(--sh2); transition:border-color .25s, box-shadow .3s; }
[data-testid="stChatInput"]:focus-within{ border-color:var(--ink); box-shadow:0 0 0 4px rgba(15,87,194,.13); }
[data-testid="stChatInput"] textarea{ font-family:var(--ui); font-size:1rem; color:var(--text); }
[data-testid="stChatInput"] button{ background:linear-gradient(135deg,#1e63cf,var(--ink2)); border-radius:12px; transition:transform .3s var(--spring), background .25s, box-shadow .3s; box-shadow:0 6px 14px -8px rgba(15,87,194,.6); }
[data-testid="stChatInput"] button:hover{ transform:scale(1.1); background:var(--ink2); }
[data-testid="stChatInput"] button[disabled]{ background:var(--line2); transform:none; }

/* parent-page FX (created by inject_parent_fx) */
#mkt-prog{ position:fixed; top:0; left:0; height:3px; width:100%; z-index:99999; transform-origin:0 50%; transform:scaleX(0);
  background:linear-gradient(90deg,var(--ink),var(--teal)); }
#mkt-glow{ position:fixed; left:0; top:0; width:520px; height:520px; margin:-260px 0 0 -260px; pointer-events:none; z-index:-1;
  background:radial-gradient(circle, rgba(15,87,194,.10), rgba(14,168,145,.05) 42%, transparent 68%); }
.mkt-rip{ position:absolute; border-radius:50%; pointer-events:none; background:rgba(15,87,194,.18); transform:scale(0); animation:mktRip .65s ease-out forwards; }
@keyframes mktRip{ to{ transform:scale(4); opacity:0 } }

@media (prefers-reduced-motion: reduce){
  *{ animation-duration:.001ms !important; animation-iteration-count:1 !important; transition-duration:.001ms !important; }
  #mkt-glow{ display:none; }
}
""")

# ------------------------------------------------------------------ iframe base
BASE_CSS = TOKENS + """
*{ box-sizing:border-box; margin:0; padding:0; }
html,body{ background:transparent; color:var(--text); font-family:var(--ui); font-size:14px; overflow-x:hidden; -webkit-font-smoothing:antialiased; }
body{ padding:2px 3px 8px; }
h1,h2,h3,h4{ font-family:var(--ui); letter-spacing:-.015em; }
.mono{ font-variant-numeric:tabular-nums; }
.surf{ background:var(--surface); border:1px solid var(--line); border-radius:var(--r); box-shadow:var(--sh); }
.tilt{ transition:transform .35s var(--ease), box-shadow .35s, border-color .3s; position:relative; }
.tilt:hover{ transform:translateY(-3px); border-color:var(--line2); box-shadow:var(--sh2); }
@keyframes rise{ from{ opacity:0; transform:translateY(18px) scale(.985) } to{ opacity:1; transform:none } }
@keyframes pop{ 0%{ opacity:0; transform:scale(.4) } 70%{ transform:scale(1.1) } 100%{ opacity:1; transform:scale(1) } }
@keyframes shimmer{ to{ background-position:-200% 0 } }
@keyframes float{ 0%,100%{ transform:translateY(0) } 50%{ transform:translateY(-4px) } }
@keyframes spin{ to{ transform:rotate(360deg) } }
@keyframes fillbar{ from{ transform:scaleX(0) } to{ transform:scaleX(1) } }
.fch{ animation:fch .9s var(--ease); }
@keyframes fch{ 0%{ box-shadow:0 0 0 5px rgba(15,87,194,.22) } 100%{ box-shadow:0 0 0 0 rgba(15,87,194,0) } }
@media (prefers-reduced-motion: reduce){
  *{ animation-duration:.001ms !important; animation-delay:0s !important; transition-duration:.001ms !important; }
}
"""

BASE_JS = r"""
const REDUCED = matchMedia('(prefers-reduced-motion: reduce)').matches;
const $ = (s, r=document) => r.querySelector(s), $$ = (s, r=document) => [...r.querySelectorAll(s)];

/* auto-resize the host iframe to its content: measure the body (never scrollHeight,
   which cannot shrink), patch the frame and up to 4 ancestor wrappers, keep watching. */
let _lastH = 0;
function fit(){
  try{
    const h = Math.ceil(document.body.getBoundingClientRect().height);
    if (h > 0 && h !== _lastH){
      _lastH = h; const f = window.frameElement; f.style.height = h + 'px'; f.setAttribute('height', h);
      for (let e = f.parentElement, i = 0; e && i < 4; e = e.parentElement, i++){
        e.style.setProperty('height', h + 'px', 'important'); e.style.setProperty('min-height', h + 'px', 'important');
        e.style.setProperty('flex', '0 0 ' + h + 'px', 'important');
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

/* count-up numbers: <span data-count="1234" data-dec="2" data-pre="" data-suf=""> */
function countUp(root=document){
  $$('[data-count]', root).forEach(el => {
    const to = parseFloat(el.dataset.count), dec = +(el.dataset.dec||0), pre = el.dataset.pre||'', suf = el.dataset.suf||'';
    const fmt = v => pre + v.toLocaleString('en-IN',{minimumFractionDigits:dec,maximumFractionDigits:dec}) + suf;
    if (REDUCED || isNaN(to)) { el.textContent = fmt(to); return; }
    const dur = +(el.dataset.dur||1200), delay = +(el.dataset.delay||0); let t0=null;
    const step = ts => { if(t0===null) t0 = ts+delay; const p = Math.min(Math.max((ts-t0)/dur,0),1);
      const e = p===1 ? 1 : 1-Math.pow(2,-10*p); el.textContent = fmt(to*e); if(p<1) requestAnimationFrame(step); };
    el.textContent = fmt(0); requestAnimationFrame(step);
  });
}

/* material ripple on .ripple hosts */
document.addEventListener('pointerdown', e => {
  const host = e.target.closest('.ripple'); if(!host) return;
  const r = host.getBoundingClientRect(), s = Math.max(r.width, r.height), d = document.createElement('span');
  d.style.cssText = `position:absolute;border-radius:50%;pointer-events:none;background:rgba(15,87,194,.16);transform:scale(0);width:${s}px;height:${s}px;left:${e.clientX-r.left-s/2}px;top:${e.clientY-r.top-s/2}px;animation:mktRip .6s ease-out forwards`;
  host.appendChild(d); setTimeout(() => d.remove(), 650);
});

addEventListener('DOMContentLoaded', () => { countUp(); fit(); });

/* hide the pinned chat composer when a non-chat tab is active (parent page) */
(function(){
  try{
    const D = window.parent.document;
    if (D.__mktTabWatch) return; D.__mktTabWatch = true;
    const apply = () => {
      let stocks = false;
      D.querySelectorAll('[data-testid="stTabs"] button[role="tab"]').forEach(b => {
        if (b.getAttribute('aria-selected') === 'true' && /stock/i.test(b.textContent || '')) stocks = true;
      });
      const bottom = D.querySelector('[data-testid="stBottom"]');
      if (bottom) bottom.style.display = stocks ? 'none' : '';
      D.body.classList.toggle('mkt-stocks', stocks);
    };
    new MutationObserver(apply).observe(D.body, { subtree:true, attributes:true, attributeFilter:['aria-selected'] });
    setInterval(apply, 800);
    apply();
  }catch(e){}
})();
"""


# ------------------------------------------------------------------ engine
def _embed(doc: str, height: int, scrolling: bool = False):
    """components.v1.html while it exists; fall back to st.iframe if removed upstream."""
    if not os.environ.get("STOCKAI_USE_ST_IFRAME"):
        try:
            components.html(doc, height=height, scrolling=scrolling)
            return
        except (AttributeError, RuntimeError, NotImplementedError):
            pass
    st.iframe(doc, height="content" if height else 1)


def render(body: str, height: int = 300, css: str = "", script: str = "", scrolling: bool = False):
    """Render an animated HTML component. `height` is the first-paint guess; the iframe
    resizes itself to its content via BASE_JS."""
    doc = (
        "<!doctype html><html><head><meta charset='utf-8'>"
        f"<style>{BASE_CSS}{css}</style></head><body>{body}"
        f"<script>try{{{BASE_JS}\n{script}}}catch(err){{console.error(err)}}</script></body></html>"
    )
    _embed(doc, height, scrolling)


_LIVE_BRIDGE_JS = r"""
(function(){
  try{
    var data = __PAYLOAD__;
    var D = window.parent.document;
    var frames = [D.querySelector('iframe[data-live-snap]'), D.querySelector('iframe[data-live-top]'),
                  D.querySelector('iframe[data-live-table]')];
    for (var i = 0; i < frames.length; i++){
      var root = frames[i] && frames[i].contentDocument;
      if (!root) continue;
      for (var k in data){
        var el = root.querySelector('[data-p="' + k + '"]');
        if (!el) continue;
        var v = data[k];
        if (v.t && el.textContent !== v.t){
          el.textContent = v.t;
          el.classList.remove('fch'); void el.offsetWidth; el.classList.add('fch');
        }
        if (v.c && el.className !== v.c) el.className = v.c;
      }
    }
  }catch(e){}
})();
"""


def render_bridge(payload: dict) -> None:
    """Zero-height component: patch live values into the marked iframes' DOM.

    Called from an st.fragment every few seconds; patches text/class of [data-p]
    elements inside the snapshot/topbar iframes (no re-render, no animation replay).
    """
    doc = ("<!doctype html><html><head><meta charset='utf-8'></head><body><script>"
           + _LIVE_BRIDGE_JS.replace("__PAYLOAD__", json.dumps(payload))
           + "</script></body></html>")
    with st.container(key="lbhost"):  # hidden via .st-key-lbhost (runs, but chip stays off-page)
        components.html(doc, height=0)


def inject_global_css():
    st.markdown(f"<style>{GLOBAL_CSS}</style>", unsafe_allow_html=True)


_PARENT_FX_JS = r"""
(function(){
  var P = window.parent, D = P.document;
  if (!D.getElementById('mkt-fx-style')){
    var s = D.createElement('style'); s.id = 'mkt-fx-style';
    s.textContent = '#mkt-glow{position:fixed;left:0;top:0;width:520px;height:520px;margin:-260px 0 0 -260px;pointer-events:none;z-index:-1;background:radial-gradient(circle, rgba(15,87,194,.10), rgba(14,168,145,.05) 42%, transparent 68%)}';
    D.head.appendChild(s);
  }
  if (!D.getElementById('mkt-prog')){
    var bar = D.createElement('div'); bar.id = 'mkt-prog'; D.body.appendChild(bar);
    var glow = D.createElement('div'); glow.id = 'mkt-glow'; D.body.appendChild(glow);
    var reduced = P.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (!reduced){
      var tx = P.innerWidth/2, ty = P.innerHeight/3, gx = tx, gy = ty;
      D.addEventListener('pointermove', function(e){ tx = e.clientX; ty = e.clientY; });
      (function loop(){ gx += (tx-gx)*.09; gy += (ty-gy)*.09; glow.style.transform = 'translate(' + gx + 'px,' + gy + 'px)'; P.requestAnimationFrame(loop); })();
    }
    D.addEventListener('scroll', function(e){
      var t = e.target; if(!t || t.nodeType !== 1) return;
      var max = t.scrollHeight - t.clientHeight; if (max < 40) return;
      bar.style.transform = 'scaleX(' + Math.min(1, t.scrollTop/max) + ')';
    }, true);
    D.addEventListener('pointerdown', function(e){
      var b = e.target.closest && e.target.closest('button'); if(!b || reduced) return;
      var r = b.getBoundingClientRect(), s2 = Math.max(r.width, r.height), d = D.createElement('span');
      d.className = 'mkt-rip';
      d.style.cssText = 'width:' + s2 + 'px;height:' + s2 + 'px;left:' + (e.clientX-r.left-s2/2) + 'px;top:' + (e.clientY-r.top-s2/2) + 'px';
      b.style.position = b.style.position || 'relative'; b.style.overflow = 'hidden'; b.appendChild(d);
      setTimeout(function(){ d.remove(); }, 700);
    });
  }
  /* --- minimised-sidebar icon rail, drawn on the parent page (Streamlit hides the
         collapsed section's own content). EXACT Ontology Manager behaviour: a bare
         .click() on the native expand button re-opens the panel (button stays visible
         and Streamlit-wired), then the clicked group's <summary> is clicked 600ms
         later so that group opens too. No synthetic pointer-event sequences - they
         break Streamlit's button handler. --- */
  var openGroup = function(key){
    var btn = D.querySelector('[data-testid="stExpandSidebarButton"]');
    if (btn) btn.click();
    setTimeout(function(){
      var det = D.querySelector('.st-key-' + key + ' details');
      if (det && !det.open){ var s = D.querySelector('.st-key-' + key + ' summary'); if (s) s.click(); }
    }, 600);
  };
  var rail = D.getElementById('mkt-rail');
  if (!rail){
    rail = D.createElement('div'); rail.id = 'mkt-rail'; D.body.appendChild(rail);
    __ICONS_JSON__.forEach(function(item){
      var b = D.createElement('button'); b.type = 'button'; b.className = 'mktr'; b.title = item.t;
      b.dataset.k = item.k;
      b.innerHTML = item.svg;
      rail.appendChild(b);
    });
    rail.addEventListener('click', function(e){
      var b = e.target.closest('.mktr'); if (b) openGroup(b.dataset.k);
    });
  }
  function sbCollapsed(){
    var sb = D.querySelector('[data-testid="stSidebar"]');
    return !!(sb && sb.getAttribute('data-collapsed') === 'true');
  }
  /* periodic sync: rail state across Streamlit re-renders + re-inject inline SVG
     icons React may drop when it rebuilds a subtree */
  setInterval(function(){
    var hide = !sbCollapsed();
    rail.style.display = hide ? 'none' : 'flex';
    __INJECT_JSON__.forEach(function(g){
      var host = D.querySelector(g.sel);
      if (host && !host.querySelector('svg')) host.insertAdjacentHTML('afterbegin', g.svg);
    });
  }, 400);
})();
"""


def _rail_icon(name: str, px: int = 20) -> str:
    """Inline SVG (stroke=currentColor) - CSS masks with SVG data-URIs failed to apply
    on the deployed browser, so every icon ships as real markup instead."""
    return (f"<svg xmlns='http://www.w3.org/2000/svg' width='{px}' height='{px}' viewBox='0 0 24 24' "
            f"fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' "
            f"stroke-linejoin='round'>{_P[name]}</svg>")


def inject_parent_fx() -> None:
    st.markdown("<style>#mkt-prog{position:fixed;top:0;left:0;height:3px;width:100%;z-index:99999;"
                "transform-origin:0 50%;transform:scaleX(0);"
                "background:linear-gradient(90deg,var(--ink),var(--teal))}</style>", unsafe_allow_html=True)
    rail = json.dumps([
        {"k": "grp_analyst", "t": "Analyst settings", "svg": _rail_icon("bot")},
        {"k": "grp_data", "t": "Data & context", "svg": _rail_icon("sliders")},
        {"k": "grp_prompts", "t": "Prompt library", "svg": _rail_icon("zap")},
    ])
    inject = json.dumps([
        {"sel": ".st-key-grp_analyst summary", "svg": _rail_icon("bot", 16)},
        {"sel": ".st-key-grp_portfolio summary", "svg": _rail_icon("wallet", 16)},
        {"sel": ".st-key-grp_data summary", "svg": _rail_icon("sliders", 16)},
        {"sel": ".st-key-grp_prompts summary", "svg": _rail_icon("zap", 16)},
        {"sel": ".st-key-sb_refresh button", "svg": _rail_icon("refresh", 15)},
    ])
    js = _PARENT_FX_JS.replace("__ICONS_JSON__", rail).replace("__INJECT_JSON__", inject)
    with st.container(key="pfhost"):  # hidden via .st-key-pfhost (runs, but chip stays off-page)
        components.html("<!doctype html><body><script>" + js + "</script></body>", height=0)


def _cssq(v: str, n: int = 28) -> str:
    """Make a string safe for CSS content:"..."."""
    return (str(v).replace("\\", "").replace('"', "").replace("'", "")
            .replace("\n", " ").strip()[:n])


def inject_sidebar_state(summaries: dict) -> None:
    """Live value pills on each collapsed sidebar group (expander summary::after)."""
    css = "".join(
        f'.st-key-grp_{k} [data-testid="stExpander"] summary::after{{content:"{_cssq(v)}"}}'
        for k, v in summaries.items())
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)
