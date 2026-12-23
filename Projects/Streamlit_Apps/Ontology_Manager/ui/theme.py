"""Theme + shared plumbing for the animated UI (light theme).

Three layers:
  1. GLOBAL_CSS   -> injected with st.markdown; restyles native Streamlit widgets.
  2. render()     -> wraps HTML in a self-contained iframe via streamlit.components.v1.html,
                     sharing BASE_CSS (design tokens, keyframes) and BASE_JS (count-up, tilt,
                     ripple, auto-resize) so every component feels like one system.
  3. inject_parent_fx() -> a zero-height component whose JS reaches into the parent page to add
                     a cursor spotlight, scroll progress bar and click bursts.

Colour carries meaning: navy = root topics, violet = sub-topics / semantic fallback,
teal = routed context / topic routing, amber = deep topics, red = links. Navy is the
neutral UI colour. The UI font is Plus Jakarta Sans (loaded from Google Fonts by the
BROWSER, so the app server never depends on it; falls back to the system stack offline).
"""

import streamlit as st
import streamlit.components.v1 as components

from .icons import bg_url, icon_svg, mask_url

FONT_FACE = "@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:ital,wght@0,200..800;1,200..800&display=swap');\n"

TOKENS = FONT_FACE + """
:root{
  --bg:#f6f2ea; --surface:#fffdf8; --surface2:#f3efe6; --line:#e7e1d3; --line2:#d5cbbb;
  --text:#2b2620; --muted:#7c7263; --ink:#1e5f4e; --ink2:#2e7d68;
  --sem:#9d5bd2; --sem-ink:#7b3fae; --hyb:#0d9488; --hyb-ink:#0b7a70;
  --warn:#d97706; --neg:#d64550; --pos:#3a7bd5;
  --ui:'Plus Jakarta Sans',system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;
  --sh:0 1px 2px rgba(43,38,32,.05), 0 12px 28px -16px rgba(43,38,32,.18);
  --sh2:0 2px 4px rgba(43,38,32,.06), 0 22px 40px -20px rgba(43,38,32,.28);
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
    radial-gradient(620px 420px at 88% 0%, rgba(157,91,210,.10), transparent 62%),
    radial-gradient(720px 520px at 0% 100%, rgba(13,148,136,.09), transparent 62%),
    radial-gradient(520px 380px at 55% 60%, rgba(217,119,6,.05), transparent 62%);
  animation:drift 24s ease-in-out infinite alternate; }
@keyframes drift{ to{ transform:translate3d(-24px,18px,0) scale(1.04) } }

/* the app header is stripped, but Streamlit renders the expand-sidebar button inside it
   when the sidebar is collapsed - keep the header a zero-height invisible strip and
   surface only that button: it becomes the icon at the top of the minimised rail */
header[data-testid="stHeader"]{ display:block !important; height:0 !important; min-height:0 !important; background:transparent !important; box-shadow:none !important; border:0 !important; overflow:visible !important; pointer-events:none; z-index:1002 !important; }
header[data-testid="stHeader"] > *{ visibility:hidden; }
[data-testid="stExpandSidebarButton"]{ visibility:visible !important; pointer-events:auto !important; position:fixed; top:10px; left:8px; width:40px; height:40px; padding:0 !important; border-radius:12px; background:#fff; border:1px solid var(--line2); box-shadow:var(--sh); display:inline-flex; align-items:center; justify-content:center; transition:transform .3s var(--spring), border-color .25s; z-index:1001; }
[data-testid="stExpandSidebarButton"]:hover{ transform:scale(1.06); border-color:var(--ink2); }
[data-testid="stExpandSidebarButton"] > *{ display:none !important; }
[data-testid="stExpandSidebarButton"]::before{ content:""; width:20px; height:20px; background:var(--ink); -webkit-mask:__ICONPANEL__ center/contain no-repeat; mask:__ICONPANEL__ center/contain no-repeat; }
.block-container{ padding:0 2rem 0.9rem !important; max-width:1400px; }
[data-testid="stAppViewContainer"]{ padding-top:0 !important; }
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"]{ gap:.7rem; }

/* entrance for every element on (re)run */
[data-testid="stElementContainer"], [data-testid="stTabs"]{ animation:appIn .55s var(--ease) both; }
@keyframes appIn{ from{opacity:0; transform:translateY(12px) scale(.995)} to{opacity:1; transform:none} }

/* ---------------------------------------------------------------- sidebar geometry */
[data-testid="stSidebar"]{ background:#faf7f0; border-right:1px solid var(--line); padding-top:0 !important; }
[data-testid="stSidebar"][data-collapsed="false"]{ width:296px !important; min-width:296px !important; max-width:296px !important; }
/* the header row still holds the collapse chevron, so it keeps its ~36px intrinsic height
   even with padding zeroed - collapse it to zero height and let the chevron float over the top-right */
[data-testid="stSidebarHeader"]{ position:relative; height:0; min-height:0 !important; padding:0 8px !important; margin:0 !important; overflow:visible; align-items:flex-start; justify-content:flex-end; z-index:6; }
[data-testid="stSidebarHeader"] > *{ flex:none; }
/* the collapse chevron becomes a panel icon chip (custom panel-left glyph, no material arrow) */
[data-testid="stSidebarCollapseButton"] button{ width:30px; height:30px; border-radius:10px; background:#fff; border:1px solid var(--line2); display:inline-flex; align-items:center; justify-content:center; padding:0 !important; }
[data-testid="stSidebarCollapseButton"] button > *{ display:none !important; }
[data-testid="stSidebarCollapseButton"] button::before{ content:""; width:16px; height:16px; background:var(--muted); -webkit-mask:__ICONPANEL__ center/contain no-repeat; mask:__ICONPANEL__ center/contain no-repeat; }
[data-testid="stSidebarContent"]{ padding:0 !important; }
[data-testid="stSidebarUserContent"]{ padding:4px 14px 0 !important; }

/* minimised = a 56px icon rail: Streamlit keeps the section mounted with data-collapsed="true"
   (no aria-expanded in 1.68), so pin it as a fixed strip and hide ALL of its content - the two
   option buttons (Embeddings / Agent chat) are drawn by inject_parent_fx as #om-rail, so no
   sidebar text leaks into the strip and the icons render exactly as designed */
[data-testid="stSidebar"][data-collapsed="true"]{ display:block !important; position:fixed !important; left:0 !important; top:0 !important; bottom:0 !important; width:56px !important; min-width:56px !important; max-width:56px !important; transform:none !important; visibility:visible !important; z-index:1000 !important; }
[data-testid="stSidebar"][data-collapsed="true"] [data-testid="stSidebarContent"] > *{ display:none !important; }
[data-testid="stSidebar"][data-collapsed="true"] [data-testid="stSidebarUserContent"]{ display:none !important; }
/* the strip is position:fixed (out of normal flow), so Streamlit no longer reserves its
   width and the main content slides underneath it - push the content clear while collapsed
   (56px strip + its own 2rem padding gives a clean 32px gap; :has is supported in all
   current browsers) */
body:has([data-testid="stSidebar"][data-collapsed="true"]) .block-container{ margin-left:56px !important; }
#om-rail{ position:fixed; left:0; top:62px; width:56px; display:none; flex-direction:column; align-items:center; gap:10px; z-index:1001; }
#om-rail .omr{ width:40px; height:40px; border-radius:12px; background-color:#fff; background-repeat:no-repeat; background-position:center; background-size:20px 20px; border:1px solid var(--line2); box-shadow:var(--sh); cursor:pointer; padding:0; transition:transform .3s var(--spring), border-color .25s; }
#om-rail .omr:hover{ transform:scale(1.06); border-color:var(--ink2); }
/* the parent-page fx must execute but its embed (components.html at height 0, or the
   st.iframe fallback with its visible "st.iframe" chip) must never show on the page */
.st-key-omfx_host{ display:none !important; }
/* the designer sync textarea + button must stay in the DOM and focusable (the canvas
   writes into them), but contribute ZERO page height - otherwise ~130px of hidden widget
   sits below the builder and forces the page to scroll. Absolute + offscreen + clipped. */
.st-key-designer_sync{ position:absolute !important; left:-9999px !important; top:0 !important; width:260px !important; height:48px !important; overflow:hidden !important; margin:0 !important; padding:0 !important; opacity:0 !important; pointer-events:none !important; }
[data-testid="stSidebarUserContent"] > div > [data-testid="stVerticalBlock"]{ min-height:calc(100vh - 92px); gap:.15rem; }
.sb-label{ font-family:var(--ui); font-size:12px; font-weight:700; color:var(--muted); padding:8px 10px 10px; margin-top:6px; letter-spacing:.02em; display:flex; align-items:center; gap:7px; }
.sb-label svg{ width:14px; height:14px; flex:none; opacity:.85; }
/* sidebar font + breathing room: Streamlit resets fonts on its own widget blocks, which
   made section labels render in the native font - force the app font on EVERY sidebar
   element (labels, buttons, inputs, pills), and give the top real air below the collapse chip.
   Icon spans are EXCLUDED - forcing the text font on a font-ligature icon span renders its
   icon NAME ("keyboard_arrow_down") as literal text. Excluded by POSITION (any span inside
   an expander summary - the title itself lives in a <p>, which still gets the app font)
   and by Material class/testid; no font-family is forced back on them, so those spans keep
   Streamlit's own icon-font rule untouched */
[data-testid="stSidebar"], [data-testid="stSidebar"] *:not(svg):not(svg *):not(path):not([data-testid="stExpander"] summary span):not([data-testid="stIconMaterial"]):not([class^="material-"]):not([class*=" material-"]){ font-family:var(--ui) !important; }
[data-testid="stSidebarUserContent"]{ padding-top:18px !important; }
.st-key-sb_footer{ margin-top:14px; }

/* each group is a collapsible expander: icon, title, current-setting pill, chevron */
[data-testid="stSidebar"] [data-testid="stExpander"]{ border:0 !important; background:transparent !important; box-shadow:none !important; margin:0 0 2px; border-radius:12px; }
[data-testid="stSidebar"] [data-testid="stExpander"] details{ border:0 !important; background:transparent !important; }
[data-testid="stSidebar"] [data-testid="stExpander"] summary{
  display:flex; align-items:center; gap:10px; padding:9px 8px 9px 9px !important; border-radius:11px; font-weight:650; color:var(--text);
  transition:background .2s, transform .25s var(--spring); }
[data-testid="stSidebar"] [data-testid="stExpander"] summary:hover{ background:#f0ecdf; transform:translateX(2px); }
[data-testid="stSidebar"] [data-testid="stExpander"] summary > span:first-child{ display:contents; }
[data-testid="stSidebar"] [data-testid="stExpander"] summary > span:first-child > span{ order:3; flex:none; display:inline-flex; color:var(--muted); transition:transform .3s var(--ease); }
[data-testid="stSidebar"] [data-testid="stExpander"] summary > span:first-child > div{ order:1; flex:1 1 0; min-width:0; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
[data-testid="stSidebar"] [data-testid="stExpander"] summary p{ font-weight:650; font-size:.94rem; margin:0; min-width:0; flex:1 1 auto; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
[data-testid="stSidebar"] [data-testid="stExpander"] summary::before{
  content:""; flex:none; width:30px; height:30px; border-radius:9px; background-color:#eae4d7; transition:background-color .3s, transform .4s var(--spring);
  background-size:16px 16px; background-repeat:no-repeat; background-position:center; }
[data-testid="stSidebar"] [data-testid="stExpander"] summary::after{
  order:2; flex:0 1 auto; min-width:0; margin-left:2px; font-size:10px; font-weight:650; color:var(--muted); background:#f0ecdf; padding:2px 7px; border-radius:999px; white-space:nowrap; max-width:78px; overflow:hidden; text-overflow:ellipsis; }
[data-testid="stSidebar"] [data-testid="stExpander"] details[open] > summary{ background:#f2eee4; }
[data-testid="stSidebar"] [data-testid="stExpander"] details[open] > summary::before{ background-color:var(--ink); transform:rotate(-6deg) scale(1.05); }
[data-testid="stSidebar"] [data-testid="stExpander"] details[open] > summary::after{ background:#fff; color:var(--ink); box-shadow:inset 0 0 0 1px var(--line2); }
[data-testid="stSidebar"] [data-testid="stExpanderDetails"]{ margin:6px 0 12px 24px; padding:2px 0 2px 16px; border:0 !important; border-left:2px solid var(--line) !important; animation:appIn .4s var(--ease) both; }

/* radios -> selectable rows */
[data-testid="stSidebar"] [data-testid="stRadio"] label{
  transition:transform .25s var(--spring), background .25s, box-shadow .25s; border-radius:10px; padding:.32rem .55rem; margin-bottom:1px; }
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover{ transform:translateX(3px); background:#f0ecdf; }
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked){ background:rgba(30,95,78,.08); font-weight:600; }

/* status footer pinned to the bottom of the sidebar */
[data-testid="stSidebarUserContent"] [data-testid="stLayoutWrapper"]:has(> .st-key-sb_footer){ position:sticky; bottom:0; margin-top:auto; z-index:5; background:linear-gradient(180deg, rgba(250,247,240,0), #faf7f0 18%); }
.st-key-sb_footer{ padding:14px 2px 14px; }
.sb-status{ display:flex; align-items:center; gap:11px; padding:11px 13px; border-radius:13px; background:#fff; border:1px solid var(--line); box-shadow:var(--sh); margin-bottom:9px; }
.sb-status .dot{ flex:none; width:9px; height:9px; border-radius:50%; background:var(--hyb); box-shadow:0 0 0 0 rgba(13,148,136,.5); animation:dotPulse 2.2s ease-out infinite; }
.sb-status.idle .dot{ background:var(--line2); animation:none; }
.sb-status b{ display:block; font-size:13px; font-weight:700; line-height:1.25; } .sb-status small{ display:block; font-size:11.5px; color:var(--muted); font-weight:500; margin-top:1px; }
@keyframes dotPulse{ 0%{box-shadow:0 0 0 0 rgba(13,148,136,.5)} 70%,100%{box-shadow:0 0 0 9px rgba(13,148,136,0)} }

/* footer icon button (spins its mask icon on hover) */
.st-key-reset button{ width:100%; border-radius:11px; justify-content:center; gap:8px; }
.st-key-reset button::before{ content:""; width:15px; height:15px; background:currentColor; -webkit-mask:var(--ri) center/contain no-repeat; mask:var(--ri) center/contain no-repeat; transition:transform .5s var(--spring); }
.st-key-reset button:hover::before{ transform:rotate(-200deg); }

/* sliders */
[data-testid="stSlider"] [role="slider"]{ transition:transform .25s var(--spring); animation:thumbPulse 2.8s ease-out infinite; }
[data-testid="stSlider"] [role="slider"]:hover, [data-testid="stSlider"] [role="slider"]:active{ transform:scale(1.3); }
@keyframes thumbPulse{ 0%{box-shadow:0 0 0 0 rgba(30,95,78,.35)} 70%,100%{box-shadow:0 0 0 11px rgba(30,95,78,0)} }

/* inputs */
[data-testid="stTextInput"] input, [data-testid="stTextArea"] textarea, [data-baseweb="select"] > div{
  background:#fff !important; border:1px solid var(--line2) !important; border-radius:12px !important;
  transition:border-color .25s, box-shadow .3s, transform .25s var(--spring); }
[data-testid="stTextInput"] input:focus, [data-testid="stTextArea"] textarea:focus{
  border-color:var(--ink2) !important; box-shadow:0 0 0 4px rgba(46,125,104,.13) !important; transform:translateY(-1px); }
[data-testid="stTextInput"] input{ font-size:1.02rem; padding:.85rem 1rem; }
[data-baseweb="select"] > div:hover{ border-color:var(--ink2) !important; }

/* buttons: pills that lift */
.stButton > button{
  position:relative; overflow:hidden; border-radius:999px; border:1px solid var(--line2); background:#fff; color:var(--text);
  font-size:.8rem; font-weight:600; padding:.38rem .95rem; box-shadow:0 1px 2px rgba(43,38,32,.05);
  transition:transform .3s var(--spring), border-color .25s, background .25s, box-shadow .3s, color .25s; }
.stButton > button:hover{ transform:translateY(-3px); border-color:var(--ink2); color:var(--ink2); box-shadow:0 12px 22px -12px rgba(30,95,78,.45); }
.stButton > button:active{ transform:scale(.95); }
.stButton > button p{ white-space:normal !important; overflow:visible !important; text-overflow:clip !important; line-height:1.3; }
.stButton > button{ height:auto; min-height:2.4rem; }

/* tabs -> segmented control with icons and a sliding pill (both Streamlit tab variants) */
[role="tablist"]{ position:relative; gap:4px !important; padding:4px !important; background:#e9e3d6 !important; border-radius:14px !important;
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
  border-radius:10px !important; border:0 !important; box-shadow:0 1px 2px rgba(43,38,32,.08), 0 6px 14px -6px rgba(43,38,32,.25); animation:pop .35s var(--spring); }
[data-baseweb="tab-highlight"]{ top:4px !important; bottom:4px !important; height:auto !important; background:#fff !important; border-radius:10px !important;
  box-shadow:0 1px 2px rgba(43,38,32,.08), 0 6px 14px -6px rgba(43,38,32,.25); z-index:0; transition:all .45s var(--ease) !important; }
[data-baseweb="tab-border"]{ display:none !important; }

/* file uploader / alerts / captions */
[data-testid="stFileUploaderDropzone"]{ border:1.5px dashed var(--line2); border-radius:14px; background:var(--surface2); transition:all .3s var(--ease); }
[data-testid="stFileUploaderDropzone"]:hover{ border-color:var(--ink2); background:#fff; transform:scale(1.015); }
[data-testid="stAlert"]{ border-radius:14px; animation:appIn .5s var(--ease) both; }
[data-testid="stCaptionContainer"]{ color:var(--muted); }

@keyframes chatIn{ from{ opacity:0; transform:translateY(18px) scale(.97) } to{ opacity:1; transform:none } }
@keyframes msgIn{ from{ opacity:0; transform:translateY(8px) } to{ opacity:1; transform:none } }
/* chat: messages and input restyled to match the app surfaces */
[data-testid="stChatMessage"]{ background:#fff; border:1px solid var(--line); border-radius:16px; padding:6px 4px; box-shadow:var(--sh); animation:chatIn .55s cubic-bezier(.2,.8,.2,1) both; }
[data-testid="stChatMessage"][aria-label="assistant"]{ background:linear-gradient(180deg,#fff, #f3efe6); }
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] p{ line-height:1.65; }
/* streamed answer blocks fade+rise as they appear (streaming edits create new nodes) */
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] > *{ animation:msgIn .45s var(--ease) both; }
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] > *:nth-child(2){ animation-delay:.06s }
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] > *:nth-child(3){ animation-delay:.12s }
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] > *:nth-child(4){ animation-delay:.18s }
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] > *:nth-child(n+5){ animation-delay:.24s }
[data-testid="stChatInput"]{ background:#fff; border:1px solid var(--line2); border-radius:16px; box-shadow:var(--sh); transition:border-color .25s, box-shadow .3s; animation:chatIn .6s .08s cubic-bezier(.2,.8,.2,1) both; }
[data-testid="stChatInput"]:focus-within{ border-color:var(--ink2); box-shadow:0 0 0 4px rgba(46,125,104,.13); }
[data-testid="stChatInput"] textarea{ font-family:var(--ui); font-size:1rem; }
[data-testid="stChatInput"] button{ background:var(--ink); border-radius:12px; transition:transform .3s var(--spring), background .25s; }
[data-testid="stChatInput"] button:hover{ transform:scale(1.1); background:var(--ink2); }
[data-testid="stChatInput"] button[disabled]{ background:var(--line2); transform:none; }

/* hidden canvas->Python sync anchor (the designer canvas writes its JSON into the text_area inside) */

/* parent-page FX (created by inject_parent_fx) */
#app-progress{ position:fixed; top:0; left:0; height:3px; width:100%; z-index:99999; transform-origin:0 50%; transform:scaleX(0);
  background:linear-gradient(90deg,var(--ink2),var(--sem),var(--hyb)); }
#app-glow{ position:fixed; left:0; top:0; width:560px; height:560px; margin:-280px 0 0 -280px; pointer-events:none; z-index:-1;
  background:radial-gradient(circle, rgba(30,95,78,.10), rgba(13,148,136,.05) 42%, transparent 68%); }
.app-ripple{ position:absolute; border-radius:50%; pointer-events:none; background:rgba(30,95,78,.18); transform:scale(0); animation:appRip .65s ease-out forwards; }
@keyframes appRip{ to{ transform:scale(4); opacity:0 } }
.app-spark{ position:fixed; width:6px; height:6px; border-radius:50%; pointer-events:none; z-index:99998; }

@media (prefers-reduced-motion: reduce){
  *{ animation-duration:.001ms !important; animation-iteration-count:1 !important; transition-duration:.001ms !important; }
  #app-glow{ display:none; }
}
""".replace("__ICON1__", mask_url("share-2")).replace("__ICON2__", mask_url("message-circle")).replace("__ICON3__", mask_url("route")).replace("__ICON4__", mask_url("activity")).replace("__ICON5__", mask_url("workflow")).replace("__ICONPANEL__", mask_url("panel-left"))

# ----------------------------------------------------------------------------- iframe base
BASE_CSS = TOKENS + """
*{ box-sizing:border-box; margin:0; padding:0; }
html,body{ background:transparent; color:var(--text); font-family:var(--ui); font-size:14px; overflow-x:hidden; -webkit-font-smoothing:antialiased; }
body{ padding:2px 3px 8px; }
h1,h2,h3,h4{ font-family:var(--ui); letter-spacing:-.015em; }
.mono{ font-variant-numeric:tabular-nums; }
.surf{ background:var(--surface); border:1px solid var(--line); border-radius:var(--r); box-shadow:var(--sh); animation:rise .55s var(--ease) both; }
.tilt{ transition:transform .35s var(--ease), box-shadow .35s, border-color .3s;
  transform:perspective(1000px) rotateX(var(--rx,0deg)) rotateY(var(--ry,0deg)) translateY(var(--ty,0px)); position:relative; animation-fill-mode:backwards !important; }
.tilt:hover{ --ty:-3px; border-color:var(--line2); box-shadow:var(--sh2); }
.tilt::before{ content:""; position:absolute; inset:0; border-radius:inherit; pointer-events:none; opacity:0; transition:opacity .3s;
  background:radial-gradient(280px circle at var(--mx,50%) var(--my,50%), rgba(30,95,78,.07), transparent 62%); }
.tilt:hover::before{ opacity:1; }
.rip{ position:absolute; border-radius:50%; background:rgba(30,95,78,.18); transform:scale(0); pointer-events:none; animation:rip .6s ease-out forwards; }
.ripple{ position:relative; overflow:hidden; }
@keyframes rip{ to{ transform:scale(4); opacity:0 } }
@keyframes rise{ from{ opacity:0; transform:translateY(18px) scale(.985) } to{ opacity:1; transform:none } }
@keyframes pop{ 0%{ opacity:0; transform:scale(.4) } 70%{ transform:scale(1.1) } 100%{ opacity:1; transform:scale(1) } }
@keyframes shimmer{ to{ background-position:-200% 0 } }
@keyframes float{ 0%,100%{ transform:translateY(0) } 50%{ transform:translateY(-4px) } }
@keyframes spin{ to{ transform:rotate(360deg) } }
@keyframes pulse{ 0%{ box-shadow:0 0 0 0 var(--pc,rgba(30,95,78,.35)) } 70%,100%{ box-shadow:0 0 0 12px transparent } }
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


def _embed(doc: str, height: int, scrolling: bool = False, alt: str = "Ontology Manager view"):
    """st.iframe is the real renderer on the Databricks Apps runtime (components.v1.html is
    deprecated and does not run there). `alt` becomes the frame's title - the browser paints
    the title as fallback text before/while the frame renders, so it must never be left as
    the default 'st.iframe' chip. components.html stays as a fallback for old runtimes."""
    h = height if height else "content"
    try:
        return st.iframe(doc, height=h, alt=alt)
    except (AttributeError, TypeError):
        try:
            return components.html(doc, height=height, scrolling=scrolling)
        except (AttributeError, RuntimeError, NotImplementedError):
            return st.iframe(doc, height=h, alt=alt)


def render(body: str, height: int = 300, css: str = "", script: str = "", scrolling: bool = False,
           alt: str = "Ontology Manager view"):
    """Render an animated HTML component. `height` is only the first-paint guess; the iframe
    resizes itself to its content via BASE_JS."""
    doc = (
        "<!doctype html><html><head><meta charset='utf-8'>"
        f"<style>{BASE_CSS}{css}</style></head><body>{body}"
        f"<script>try{{{BASE_JS}\n{script}}}catch(err){{console.error(err)}}</script></body></html>"
    )
    _embed(doc, height, scrolling, alt=alt)


def inject_global_css():
    st.markdown(f"<style>{GLOBAL_CSS}</style>", unsafe_allow_html=True)


_PARENT_FX = r"""
try{
  const P = window.parent, D = P.document;
  if (P.__omfx) P.__omfx.cleanup();           // re-run safe: remove old listeners first
  const mk = (id) => { let e = D.getElementById(id); if(!e){ e = D.createElement('div'); e.id = id; D.body.appendChild(e);} return e; };
  const bar = mk('app-progress'), glow = mk('app-glow');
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

  const COLORS = ['#0d9488','#9d5bd2','#d97706','#d64550','#3a7bd5'];
  const onClick = e => {
    const b = e.target.closest && e.target.closest('button'); if(!b || reduced) return;
    const r = b.getBoundingClientRect(), s = Math.max(r.width, r.height), d = D.createElement('span');
    d.className = 'app-ripple'; d.style.cssText = `width:${s}px;height:${s}px;left:${e.clientX-r.left-s/2}px;top:${e.clientY-r.top-s/2}px`;
    b.style.position = b.style.position || 'relative'; b.style.overflow = 'hidden'; b.appendChild(d); setTimeout(()=>d.remove(), 700);
    if (b.closest('[data-testid="stSidebar"]') || b.getAttribute('role') === 'tab') return;
    for(let i=0;i<10;i++){                           // spark burst from the click point
      const sp = D.createElement('i'); sp.className='app-spark'; sp.style.background = COLORS[i%COLORS.length];
      sp.style.left = e.clientX+'px'; sp.style.top = e.clientY+'px'; D.body.appendChild(sp);
      const a = Math.PI*2*i/10 + Math.random()*.5, dist = 40 + Math.random()*50;
      sp.animate([{transform:'translate(0,0) scale(1)',opacity:1},{transform:`translate(${Math.cos(a)*dist}px,${Math.sin(a)*dist}px) scale(0)`,opacity:0}],
        {duration:600+Math.random()*300, easing:'cubic-bezier(.2,.8,.2,1)'}).onfinish = () => sp.remove();
    }
  };
  D.addEventListener('click', onClick, true);

  /* minimised sidebar rail: custom option buttons (Embeddings / Agent chat) on the collapsed
     strip - clicking one re-opens the panel and opens that settings group. The rail lives on
     document.body (React never manages it) and shows only while the sidebar is collapsed. */
  const rail = D.createElement('div'); rail.id = 'om-rail';
  rail.innerHTML = '<button class="omr" data-key="embed" title="Embeddings settings"></button>' +
                   '<button class="omr" data-key="chat" title="Agent chat settings"></button>';
  /* backgrounds go through the style property: a url("...") inside an HTML style="..."
     attribute would end the attribute early and leave the chips blank */
  const omr = rail.querySelectorAll('.omr');
  omr[0].style.backgroundImage = '__RAIL_NET__';
  omr[1].style.backgroundImage = '__RAIL_BOT__';
  D.body.appendChild(rail);
  const openGroup = key => {
    const btn = D.querySelector('[data-testid="stExpandSidebarButton"]');
    if (btn) btn.click();
    setTimeout(() => {
      const det = D.querySelector('.st-key-grp_' + key + ' details');
      if (det && !det.open){ const s = D.querySelector('.st-key-grp_' + key + ' summary'); if (s) s.click(); }
    }, 600);
  };
  rail.addEventListener('click', e => { const b = e.target.closest('.omr'); if (b) openGroup(b.dataset.key); });
  const syncRail = () => { rail.style.display = D.querySelector('[data-testid="stExpandSidebarButton"]') ? 'flex' : 'none'; };
  const railMo = new MutationObserver(syncRail);
  railMo.observe(D.body, {childList:true, subtree:true, attributes:true, attributeFilter:['style','class','data-collapsed']});
  syncRail();

  P.__omfx = { cleanup(){ cancelAnimationFrame(raf); D.removeEventListener('pointermove', onMove);
    D.removeEventListener('scroll', onScroll, true); D.removeEventListener('click', onClick, true); railMo.disconnect(); rail.remove(); } };
}catch(err){ console.warn('om fx unavailable', err); }
""".replace("__RAIL_NET__", bg_url("network", "#1e5f4e")).replace("__RAIL_BOT__", bg_url("bot", "#d97706"))


def inject_parent_fx():
    # hidden host: scripts in a display:none container still execute, but the embed never
    # renders visibly (kills the stray "st.iframe" chip on the page)
    try:
        _host = st.container(key="omfx_host")
    except TypeError:
        _host = st.container()
    with _host:
        _embed(f"<script>{_PARENT_FX}</script>", 0)


_GROUP_ICONS = {"kb": "database", "embed": "network", "chat": "bot", "new": "plus"}
_ICON_CSS = "".join(
    f'.st-key-grp_{k} [data-testid="stExpander"] summary::before{{background-image:{bg_url(v, "#7c7263")};}}'
    f'.st-key-grp_{k} [data-testid="stExpander"] details[open] > summary::before{{background-image:{bg_url(v, "#ffffff")};}}'
    for k, v in _GROUP_ICONS.items()
) + f'.st-key-reset{{--ri:{mask_url("rotate-ccw")};}}'


def _cssq(t: str) -> str:
    return str(t).replace("\\", "").replace('"', "").replace("\n", " ")[:28]


def inject_sidebar_state(summaries: dict):
    """Icons for the sidebar groups plus the live 'current setting' pill on each."""
    pills = "".join(f'.st-key-grp_{k} [data-testid="stExpander"] summary::after{{content:"{_cssq(v)}"}}' for k, v in summaries.items())
    st.markdown(f"<style>{_ICON_CSS}{pills}</style>", unsafe_allow_html=True)


def sidebar_label(text, icon=None):
    """Sidebar section label with an inline lucide icon (keeps one wording per section)."""
    svg = icon_svg(icon, "#7c7263", 2) if icon else ""
    st.markdown(f'<div class="sb-label">{svg}{text}</div>', unsafe_allow_html=True)
