"""Theme + shared plumbing for the Medallion Architecture Studio UI (warm-paper).

Same proven architecture as the earlier Medallion Studio and Ontology Manager apps:
  1. GLOBAL_CSS   -> injected with st.markdown; restyles every native Streamlit widget.
  2. render()     -> wraps an HTML view in a self-contained iframe via
                     streamlit.components.v1.html, sharing BASE_CSS + BASE_JS.
  3. inject_parent_fx() -> a zero-height component whose JS decorates the parent page
                     (cursor glow, scroll progress, click bursts).

Colour carries meaning: bronze = raw ingest, silver = cleaning, gold = modelled
facts/dims, teal = reporting, warm brown = neutral UI ink. Layer colours come from
the design document itself, so any custom layer keeps the same feel.
"""

import streamlit as st
import streamlit.components.v1 as components

from .icons import mask_url

FONT_FACE = "@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:ital,wght@0,200..800;1,200..800&display=swap');\n"

TOKENS = FONT_FACE + """
:root{
  --bg:#f4f6fa; --surface:#ffffff; --surface2:#f5f7fb; --line:#e4e9f0; --line2:#d3dae4;
  --text:#1c2530; --muted:#66707e; --ink:#313e52; --ink2:#46587a;
  --bronze:#c2884e; --bronze-ink:#96602a; --bronze-bg:#f7ecdf;
  --silver:#8b99b0; --silver-ink:#5f6e86; --silver-bg:#eef0f5;
  --gold:#d9a521;  --gold-ink:#9c7406;  --gold-bg:#faf3dd;
  --teal:#0d9488;  --teal-ink:#0b7a70;  --teal-bg:#e4f2f0;
  --warn:#d97706; --neg:#d64550; --pos:#3a7bd5; --violet:#9d5bd2;
  --ui:'Plus Jakarta Sans',system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;
  --sh:0 1px 2px rgba(28,37,48,.05), 0 12px 28px -16px rgba(28,37,48,.16);
  --sh2:0 2px 4px rgba(28,37,48,.06), 0 22px 40px -20px rgba(28,37,48,.26);
  --r:16px; --ease:cubic-bezier(.2,.8,.2,1); --spring:cubic-bezier(.34,1.56,.64,1);
}
"""

# --------------------------------------------------------------------------- parent page
GLOBAL_CSS = TOKENS + """
html, body{ background:var(--bg); }
.stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"]{ font-family:var(--ui); color:var(--text); background:transparent !important; }
.stApp :where(p,label,li,input,textarea,button,h1,h2,h3,h4,[data-baseweb="select"] div){ font-family:var(--ui); }
h1,h2,h3,h4{ letter-spacing:-.015em !important; color:var(--text); }

/* slow drifting colour field behind everything */
.stApp::before{ content:""; position:fixed; inset:-10%; z-index:-1; pointer-events:none;
  background:
    radial-gradient(620px 420px at 88% 0%, rgba(70,88,122,.08), transparent 62%),
    radial-gradient(720px 520px at 0% 100%, rgba(13,148,136,.09), transparent 62%),
    radial-gradient(520px 380px at 55% 60%, rgba(217,165,33,.06), transparent 62%);
  animation:drift 24s ease-in-out infinite alternate; }
@keyframes drift{ to{ transform:translate3d(-24px,18px,0) scale(1.04) } }

/* header stays mounted for the collapse button, but invisible */
header[data-testid="stHeader"]{ display:block !important; height:0 !important; min-height:0 !important; background:transparent !important; box-shadow:none !important; border:0 !important; overflow:visible !important; pointer-events:none; z-index:1002 !important; }
header[data-testid="stHeader"] > *{ visibility:hidden; }
[data-testid="stExpandSidebarButton"]{ visibility:visible !important; pointer-events:auto !important; position:fixed; top:10px; left:8px; width:40px; height:40px; padding:0 !important; border-radius:12px; background:#fff; border:1px solid var(--line2); box-shadow:var(--sh); display:inline-flex; align-items:center; justify-content:center; transition:transform .3s var(--spring), border-color .25s; z-index:1001; }
[data-testid="stExpandSidebarButton"]:hover{ transform:scale(1.06); border-color:var(--ink2); }
[data-testid="stExpandSidebarButton"] > *{ display:none !important; }
[data-testid="stExpandSidebarButton"]::before{ content:""; width:20px; height:20px; background:var(--ink); -webkit-mask:__ICONPANEL__ center/contain no-repeat; mask:__ICONPANEL__ center/contain no-repeat; }
.block-container{ padding:0 1.6rem 1.1rem !important; max-width:1600px; }
[data-testid="stAppViewContainer"]{ padding-top:0 !important; }
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"]{ gap:.7rem; }

/* entrance for every element on (re)run */
[data-testid="stElementContainer"], [data-testid="stTabs"]{ animation:appIn .55s var(--ease) both; }
@keyframes appIn{ from{opacity:0; transform:translateY(12px) scale(.995)} to{opacity:1; transform:none} }

/* ---------------------------------------------------------------- sidebar geometry */
[data-testid="stSidebar"]{ background:#f8fafc; border-right:1px solid var(--line); padding-top:0 !important; }
[data-testid="stSidebar"][data-collapsed="false"]{ width:300px !important; min-width:300px !important; max-width:300px !important; }
[data-testid="stSidebarHeader"]{ position:relative; height:0; min-height:0 !important; padding:0 8px !important; margin:0 !important; overflow:visible; align-items:flex-start; justify-content:flex-end; z-index:6; }
[data-testid="stSidebarHeader"] > *{ flex:none; }
[data-testid="stSidebarCollapseButton"] button{ width:30px; height:30px; border-radius:10px; background:#fff; border:1px solid var(--line2); display:inline-flex; align-items:center; justify-content:center; padding:0 !important; }
[data-testid="stSidebarCollapseButton"] button > *{ display:none !important; }
[data-testid="stSidebarCollapseButton"] button::before{ content:""; width:16px; height:16px; background:var(--muted); -webkit-mask:__ICONPANEL__ center/contain no-repeat; mask:__ICONPANEL__ center/contain no-repeat; }
[data-testid="stSidebarContent"]{ padding:0 !important; }
[data-testid="stSidebarUserContent"]{ padding:6px 16px 0 !important; }
[data-testid="stSidebarUserContent"] > div > [data-testid="stVerticalBlock"]{ min-height:calc(100vh - 92px); gap:.15rem; }
.sb-label{ font-family:var(--ui); font-size:12px; font-weight:700; color:var(--muted); padding:6px 10px 10px; letter-spacing:0; }

/* the parent-fx host + both sync anchors (canvas + AI panel) never take space */
.st-key-msfx_host, .st-key-designer_sync, .st-key-ai_sync, .st-key-shell_sync{ display:none !important; }

/* ---- collapsible groups: icon chip ::before, value pill ::after ---- */
[data-testid="stSidebar"] [data-testid="stExpander"]{ border:0 !important; background:transparent !important; box-shadow:none !important; margin:0 0 2px; border-radius:12px; }
[data-testid="stSidebar"] [data-testid="stExpander"] details{ border:0 !important; background:transparent !important; }
[data-testid="stSidebar"] [data-testid="stExpander"] summary{
  display:flex; align-items:center; gap:10px; padding:9px 8px 9px 9px !important; border-radius:11px; font-weight:650; color:var(--text);
  transition:background .2s, transform .25s var(--spring); }
[data-testid="stSidebar"] [data-testid="stExpander"] summary:hover{ background:#eef0f7; transform:translateX(2px); }
[data-testid="stSidebar"] [data-testid="stExpander"] summary > span:first-child{ display:contents; }
[data-testid="stSidebar"] [data-testid="stExpander"] summary > span:first-child > span{ order:3; flex:none; display:inline-flex; color:var(--muted); transition:transform .3s var(--ease); }
[data-testid="stSidebar"] [data-testid="stExpander"] summary > span:first-child > div{ order:1; flex:1 1 0; min-width:0; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
[data-testid="stSidebar"] [data-testid="stExpander"] summary p{ font-weight:650; font-size:.92rem; margin:0; }
[data-testid="stSidebar"] [data-testid="stExpander"] summary::before{
  content:""; flex:none; width:30px; height:30px; border-radius:9px; background-color:#e9ecf6; transition:background-color .3s, transform .4s var(--spring);
  background-size:16px 16px; background-repeat:no-repeat; background-position:center; }
[data-testid="stSidebar"] [data-testid="stExpander"] summary::after{
  order:2; flex:none; margin-left:2px; font-size:10.5px; font-weight:650; color:var(--muted); background:#eef0f7; padding:3px 8px; border-radius:999px; white-space:nowrap; max-width:96px; overflow:hidden; text-overflow:ellipsis; }
[data-testid="stSidebar"] [data-testid="stExpander"] details[open] > summary{ background:#f0f2f9; }
[data-testid="stSidebar"] [data-testid="stExpander"] details[open] > summary::before{ background-color:var(--ink); transform:rotate(-6deg) scale(1.05); }
[data-testid="stSidebar"] [data-testid="stExpander"] details[open] > summary::after{ background:#fff; color:var(--ink); box-shadow:inset 0 0 0 1px var(--line2); }
[data-testid="stSidebar"] [data-testid="stExpander"] [data-testid="stExpanderDetails"]{ margin:6px 0 12px 24px; padding:2px 0 2px 16px; border:0 !important; border-left:2px solid var(--line) !important; animation:appIn .4s var(--ease) both; }

/* per-group icons */
.st-key-grp_design  summary::before{ -webkit-mask-image:__GILAYERS__; mask-image:__GILAYERS__; }
.st-key-grp_proj    summary::before{ -webkit-mask-image:__GIPACKAGE__; mask-image:__GIPACKAGE__; }
.st-key-grp_ai      summary::before{ -webkit-mask-image:__GISPARKLES__; mask-image:__GISPARKLES__; }
.st-key-grp_run     summary::before{ -webkit-mask-image:__GIPLAY__; mask-image:__GIPLAY__; }
.st-key-grp_versions summary::before{ -webkit-mask-image:__GICLOCK__; mask-image:__GICLOCK__; }

/* ---- selects / radios -> selectable rows ---- */
[data-testid="stSidebar"] [data-testid="stRadio"] label{
  transition:transform .25s var(--spring), background .25s, box-shadow .25s; border-radius:10px; padding:.32rem .55rem; margin-bottom:1px; }
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover{ transform:translateX(3px); background:#eef0f7; }
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked){ background:rgba(90,70,50,.08); font-weight:600; }

/* ---- inputs / selects / text areas ---- */
[data-testid="stTextInput"] input, [data-testid="stTextArea"] textarea, [data-baseweb="select"] > div{
  background:#fff !important; border:1px solid var(--line2) !important; border-radius:12px !important;
  transition:border-color .25s, box-shadow .3s, transform .25s var(--spring); }
[data-testid="stTextInput"] input:focus, [data-testid="stTextArea"] textarea:focus{
  border-color:var(--ink2) !important; box-shadow:0 0 0 4px rgba(122,92,62,.13) !important; transform:translateY(-1px); }
[data-testid="stTextInput"] input{ font-size:.95rem; padding:.7rem .85rem; }
[data-baseweb="select"] > div:hover{ border-color:var(--ink2) !important; }

/* ---- buttons: pills that lift ---- */
.stButton > button{
  position:relative; overflow:hidden; border-radius:999px; border:1px solid var(--line2); background:#fff; color:var(--text);
  font-size:.8rem; font-weight:600; padding:.38rem .95rem; box-shadow:0 1px 2px rgba(43,38,32,.05);
  transition:transform .3s var(--spring), border-color .25s, background .25s, box-shadow .3s, color .25s; }
.stButton > button:hover{ transform:translateY(-3px); border-color:var(--ink2); color:var(--ink2); box-shadow:0 12px 22px -12px rgba(90,70,50,.45); }
.stButton > button:active{ transform:scale(.95); }
.stButton > button p{ white-space:normal !important; overflow:visible !important; text-overflow:clip !important; line-height:1.3; }
.stButton > button[kind="primary"]{ background:var(--ink); color:#fffdf8; border-color:var(--ink); }
.stButton > button[kind="primary"]:hover{ background:var(--ink2); color:#fff; }

/* ---- alerts / captions ---- */
[data-testid="stAlert"]{ border-radius:14px; animation:appIn .5s var(--ease) both; }
[data-testid="stCaptionContainer"]{ color:var(--muted); }

/* ---- status footer pinned to the bottom ---- */
[data-testid="stSidebarUserContent"] [data-testid="stLayoutWrapper"]:has(> .st-key-sb_footer){ position:sticky; bottom:0; margin-top:auto; z-index:5; background:linear-gradient(180deg, rgba(251,247,240,0), #faf7f0 18%); }
.st-key-sb_footer{ padding:14px 2px 14px; }
.sb-status{ display:flex; align-items:center; gap:11px; padding:11px 13px; border-radius:13px; background:#fff; border:1px solid var(--line); box-shadow:var(--sh); margin-bottom:9px; }
.sb-status .dot{ flex:none; width:9px; height:9px; border-radius:50%; background:var(--teal); box-shadow:0 0 0 0 rgba(13,148,136,.5); animation:dotPulse 2.2s ease-out infinite; }
.sb-status.idle .dot{ background:var(--line2); animation:none; }
.sb-status b{ display:block; font-size:13px; font-weight:700; line-height:1.25; }
.sb-status small{ display:block; font-size:11.5px; color:var(--muted); font-weight:500; margin-top:1px; }
@keyframes dotPulse{ 0%{box-shadow:0 0 0 0 rgba(13,148,136,.5)} 70%,100%{box-shadow:0 0 0 9px rgba(13,148,136,0)} }
.st-key-reset button{ width:100%; border-radius:11px; justify-content:center; gap:8px; }
.st-key-reset button::before{ content:""; width:15px; height:15px; background:currentColor; -webkit-mask:__GIRESET__ center/contain no-repeat; mask:__GIRESET__ center/contain no-repeat; transition:transform .5s var(--spring); }
.st-key-reset button:hover::before{ transform:rotate(-200deg); }

/* ---- parent-page FX (created by inject_parent_fx) ---- */
#app-prog{ position:fixed; top:0; left:0; height:3px; width:100%; z-index:99999; transform-origin:0 50%; transform:scaleX(0);
  background:linear-gradient(90deg,var(--bronze),var(--gold),var(--teal)); }
#app-glow{ position:fixed; left:0; top:0; width:560px; height:560px; margin:-280px 0 0 -280px; pointer-events:none; z-index:-1;
  background:radial-gradient(circle, rgba(194,136,78,.10), rgba(13,148,136,.05) 42%, transparent 68%); }
.app-burst{ position:absolute; border-radius:50%; pointer-events:none; background:rgba(90,70,50,.18); transform:scale(0); animation:appRip .65s ease-out forwards; }
@keyframes appRip{ to{ transform:scale(4); opacity:0 } }

@media (prefers-reduced-motion: reduce){
  *{ animation-duration:.001ms !important; animation-delay:0s !important; transition-duration:.001ms !important; }
  #app-glow{ display:none; }
}



/* ---- zero-native shell: custom rail + topbar replace the st.sidebar widgets ---- */
[data-testid="stSidebar"]{ display:none !important; }
/* assistant-style rail: one persistent container, slides 58px <-> 232px via .msflag */
.st-key-msrail{ position:fixed; left:0; top:0; height:100vh; z-index:998;
  background:#202836; border-right:1px solid rgba(255,255,255,.06); display:flex; flex-direction:column;
  gap:4px; padding:14px 10px; overflow-x:hidden; width:58px; align-items:center;
  transition:width .28s ease; }
body:has(.msflag) .st-key-msrail{ width:232px; align-items:stretch; }
.msflag{ display:none; }
.st-key-msrail [data-testid="stVerticalBlock"]{ gap:4px !important; }
.st-key-msrail button{
  border:none !important; background:transparent !important; box-shadow:none !important;
  color:#dfe5ee !important; font-weight:600 !important; font-size:13px !important;
  min-height:0 !important; padding:9px 0 !important; border-radius:10px !important;
  gap:10px; justify-content:center; white-space:nowrap; overflow:hidden;
  transition:background .15s; width:100%; }
body:has(.msflag) .st-key-msrail button{ justify-content:flex-start; padding:9px 12px !important; }
.st-key-msrail button:hover{ background:rgba(255,255,255,.09) !important; }
.st-key-msrail [data-testid="stIconMaterial"]{ color:#aab4c4 !important; flex:none; }
.st-key-msrail button p{ opacity:0; white-space:nowrap; transition:opacity .2s; }
body:has(.msflag) .st-key-msrail button p{ opacity:1; }
/* brand glyph + panel title */
.rlgo{ width:30px; height:30px; border-radius:9px; background:linear-gradient(135deg,#313e52,#0d9488);
  position:relative; flex:none; margin:0 auto 10px; box-shadow:0 2px 8px rgba(0,0,0,.35); }
.rlgo span{ position:absolute; inset:8px; background:#fff; clip-path:polygon(50% 0,100% 50%,50% 100%,0 50%); opacity:.92; }
body:has(.msflag) .rlgo{ margin:0 0 10px 2px; }
.rltitle{ display:none; }
body:has(.msflag) .rltitle{ display:block; padding:0 2px 8px; border-bottom:1px solid rgba(255,255,255,.08); margin-bottom:4px; }
.rltitle b{ display:block; color:#fff; font-size:13.5px; }
.rltitle span{ font-size:9.5px; letter-spacing:.14em; text-transform:uppercase; color:#8b96a8; }
/* right edge: assistant strip (always visible, mirrors the rail) */
.st-key-ai_strip{ position:fixed; right:0; top:0; height:100vh; width:56px; z-index:999;
  background:#202836; border-left:1px solid rgba(255,255,255,.06); display:flex; flex-direction:column;
  align-items:center; gap:10px; padding:12px 6px; overflow:hidden; }
.st-key-ai_strip [data-testid="stVerticalBlock"]{ gap:10px !important; align-items:center; width:100%; }
.st-key-ai_strip button{
  border:none !important; background:transparent !important; box-shadow:none !important;
  color:#dfe5ee !important; min-height:0 !important; padding:9px 0 !important;
  justify-content:center; width:100%; border-radius:10px !important; }
.st-key-ai_strip button:hover{ background:rgba(255,255,255,.09) !important; }
.st-key-ai_strip button p{ display:none !important; }
.st-key-ai_strip [data-testid="stIconMaterial"]{ color:#aab4c4 !important; }
.st-key-ai_strip [data-testid="stElementContainer"]{ width:100%; display:flex; justify-content:center; }
.aivert{ writing-mode:vertical-rl; font-size:10.5px; letter-spacing:.35em; color:#8b96a8; font-weight:700;
  white-space:nowrap; }
/* native assistant panel: slides over the stage; Enter-to-send docks at its base */
.st-key-ai_panel{ position:fixed; top:0; right:56px; height:100vh; width:392px; z-index:997;
  background:var(--surface); border-left:1px solid var(--line2);
  box-shadow:-18px 0 44px rgba(28,37,48,.12); padding:14px 16px 96px; overflow-y:auto;
  transform:translateX(0); transition:transform .3s ease; }
body:has(.aiclosedflag) .st-key-ai_panel{ transform:translateX(120%); pointer-events:none; }
.aiclosedflag{ display:none; }
.aihead{ display:flex; align-items:center; gap:8px; padding:2px 2px 10px; border-bottom:1px solid var(--line); margin-bottom:8px; }
.aihead_ico{ width:26px; height:26px; border-radius:8px; background:#202836; color:#fff; display:inline-flex;
  align-items:center; justify-content:center; font-size:13px; flex:none; }
.aihead b{ font-size:14.5px; color:var(--text); }
.aihead_chip{ margin-left:auto; background:#202836; color:#dfe5ee; font-size:10.5px; padding:3px 9px; border-radius:999px; }
body:not(:has(.aiclosedflag)) [data-testid="stBottom"]{ left:auto; right:56px; width:392px; }
body:has(.aiclosedflag) [data-testid="stBottom"]{ display:none !important; }
[data-testid="stBottom"]{ transition:right .3s ease, width .3s ease; }
/* the stage steps aside while the assistant is open, so nothing is covered */
body:not(:has(.aiclosedflag)) [data-testid="stMainBlockContainer"],
body:not(:has(.aiclosedflag)) .block-container{ padding-right:460px !important; }
/* chat input + messages reskinned - no stock Streamlit chrome */
[data-testid="stBottom"] > div{ padding:0 0 14px; background:transparent; }
[data-testid="stChatInput"]{ border:1px solid var(--line2) !important; border-radius:14px !important;
  background:var(--surface) !important; box-shadow:0 6px 18px rgba(28,37,48,.08); overflow:hidden; }
[data-testid="stChatInput"] textarea{ font-size:13px !important; color:var(--text) !important; }
[data-testid="stChatInput"] [data-testid="stChatInputSubmitButton"]{ background:#202836 !important;
  border-radius:10px !important; }
[data-testid="stChatInput"] [data-testid="stChatInputSubmitButton"] svg{ stroke:#fff; }
[data-testid="stChatMessage"]{ background:transparent; padding:2px 0; }
[data-testid="stChatMessage"] [data-testid="stAvatar"]{ display:none !important; }
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"]{ background:var(--surface2);
  border:1px solid var(--line); border-radius:14px; padding:10px 14px; font-size:13px; }
/* use mode */
.usehead{ display:flex; align-items:baseline; gap:10px; padding:2px 4px 10px; }
.usehead b{ font-size:16px; font-weight:800; color:var(--text); }
.usehead span{ font-size:12px; color:var(--muted); }
[class*="st-key-usenode"]{ background:var(--surface); border:1px solid var(--line); border-radius:14px;
  padding:8px 14px 10px; margin-bottom:8px; }
.usewarn{ font-size:12px; font-weight:650; color:var(--warn); padding:2px 2px 8px; }
.useres{ margin-top:6px; }
.useres table{ width:100%; border-collapse:collapse; background:var(--surface); border-radius:12px; overflow:hidden; }
.useres th{ font-size:10.5px; letter-spacing:.06em; text-transform:uppercase; color:var(--muted); }
.useres th, .useres td{ border-bottom:1px solid var(--line); padding:7px 12px; text-align:left; font-size:12px; }
.st-key-mstop{ margin:0 0 6px; }
.st-key-mstop iframe{ border-radius:14px; border:1px solid var(--line2); display:block; }
[data-testid="stMainBlockContainer"], .block-container{ padding-left:74px !important; padding-right:64px !important;
  transition:padding-left .28s ease, padding-right .28s ease; }
body:has(.msflag) [data-testid="stMainBlockContainer"],
body:has(.msflag) .block-container{ padding-left:248px !important; }

/* ---- compact sidebar: less info at once ---- */
[data-testid="stSidebar"][data-collapsed="false"]{ width:272px !important; min-width:272px !important; max-width:272px !important; }
[data-testid="stSidebar"] [data-testid="stExpander"] summary{ font-size:12px !important; gap:8px; padding:7px 8px !important; }
[data-testid="stSidebar"] [data-testid="stExpander"] summary::before{ width:22px; height:22px; border-radius:7px;
  background-color:#8d7c69; background-size:13px 13px; }
[data-testid="stSidebar"] [data-testid="stExpanderDetails"]{ padding-top:2px; }
[data-testid="stSidebar"] .sb-label{ margin:10px 2px 2px; }
.st-key-reset button{ background:var(--surface) !important; border:1px solid var(--line2) !important;
  color:var(--muted) !important; font-weight:650; }
.st-key-reset button:hover{ border-color:var(--neg) !important; color:var(--neg) !important; }
"""

# --------------------------------------------------------------------------- iframe base
BASE_CSS = TOKENS + """
*{ box-sizing:border-box; margin:0; padding:0; }
html,body{ background:transparent; color:var(--text); font-family:var(--ui); font-size:14px; overflow-x:hidden; -webkit-font-smoothing:antialiased; }
body{ padding:2px 3px 8px; }
h1,h2,h3,h4{ font-family:var(--ui); letter-spacing:-.015em; }
.mono{ font-variant-numeric:tabular-nums; }
.surf{ background:var(--surface); border:1px solid var(--line); border-radius:var(--r); box-shadow:var(--sh); }
.tilt{ transition:transform .35s var(--ease), box-shadow .35s, border-color .3s; position:relative; }
.tilt:hover{ transform:translateY(-3px); border-color:var(--line2); box-shadow:var(--sh2); }
.chip{ display:inline-flex; align-items:center; gap:6px; border-radius:999px; padding:3px 10px; font-size:11.5px; font-weight:650; border:1px solid var(--line); background:var(--surface2); color:var(--muted); }
.chip .ci{ width:13px; height:13px; background:currentColor; flex:none;
  -webkit-mask:var(--ic) center/contain no-repeat; mask:var(--ic) center/contain no-repeat; }
.icard{ display:flex; gap:12px; align-items:flex-start; }
.ichip{ flex:none; width:38px; height:38px; border-radius:11px; display:flex; align-items:center; justify-content:center; }
.ichip svg{ width:19px; height:19px; }
@keyframes rise{ from{ opacity:0; transform:translateY(18px) scale(.985) } to{ opacity:1; transform:none } }
@keyframes float{ 0%,100%{ transform:translateY(0) } 50%{ transform:translateY(-4px) } }
@keyframes shimmer{ to{ background-position:-200% 0 } }
@keyframes fillbar{ from{ transform:scaleX(0) } to{ transform:scaleX(1) } }
@keyframes drawline{ to{ stroke-dashoffset:0 } }
@keyframes popIn{ 0%{ opacity:0; transform:scale(.4) } 70%{ transform:scale(1.1) } 100%{ opacity:1; transform:scale(1) } }
.rise{ animation:rise .55s var(--ease) both; }
@media (prefers-reduced-motion: reduce){ *{ animation-duration:.001ms !important; transition-duration:.001ms !important; } }
"""

BASE_JS = r"""
/* iframe auto-fit: measure body, resize frameElement + up to 4 ancestors */
let _lastH = 0;
function fit(){
  try{
    const h = Math.ceil(document.body.getBoundingClientRect().height);
    if (h > 0 && h !== _lastH){
      _lastH = h; const f = window.frameElement; f.style.height = h + 'px'; f.setAttribute('height', h);
      for (let e = f.parentElement, i = 0; e && i < 4; e = e.parentElement, i++){
        e.style.setProperty('height', h + 'px', 'important');
        e.style.setProperty('min-height', h + 'px', 'important');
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

/* count-up numbers: <span class="cu" data-v="1234" data-dec="0" data-suf=""> */
(function(){
  const els = document.querySelectorAll('.cu');
  els.forEach((el, idx) => {
    const v = parseFloat(el.getAttribute('data-v') || '0');
    const dec = parseInt(el.getAttribute('data-dec') || '0', 10);
    const suf = el.getAttribute('data-suf') || '';
    if (!isFinite(v) || v === 0){ el.textContent = v.toFixed(dec) + suf; return; }
    const t0 = performance.now() + idx * 90; const dur = 900;
    function tick(t){
      const p = Math.min(1, Math.max(0, (t - t0) / dur));
      const e = 1 - Math.pow(1 - p, 3);
      el.textContent = (v * e).toFixed(dec) + suf;
      if (p < 1) requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
  });
})();
"""

PARENT_FX_JS = r"""
(function(){
  if (document.getElementById('ms-app-fx')) return;                 // rerun guard
  const d = window.parent.document;
  const mk = (id, css) => { const s = d.createElement('style'); s.id = id; s.textContent = css; d.head.appendChild(s); };
  mk('ms-app-fx', '#app-glow{transition:transform .18s ease-out}');
  const prog = d.createElement('div'); prog.id = 'app-prog'; d.body.appendChild(prog);
  d.addEventListener('scroll', () => {
    const h = d.documentElement;
    prog.style.transform = 'scaleX(' + (h.scrollTop / (h.scrollHeight - h.clientHeight || 1)) + ')';
  });
  const glow = d.createElement('div'); glow.id = 'app-glow'; d.body.appendChild(glow);
  d.addEventListener('pointermove', (ev) => {
    glow.style.transform = 'translate(' + ev.clientX + 'px,' + ev.clientY + 'px)';
  });
  d.addEventListener('pointerdown', (ev) => {
    const b = d.createElement('div'); b.className = 'app-burst';
    const s = Math.max(14, 26); b.style.width = s + 'px'; b.style.height = s + 'px';
    b.style.left = (ev.clientX - s / 2) + 'px'; b.style.top = (ev.clientY - s / 2) + 'px';
    d.body.appendChild(b); setTimeout(() => b.remove(), 700);
  });
  /* shell action fallback channel: rail / shell iframes postMessage here;
     this script provably has parent-document access, so it dispatches the
     action into the shell sync anchor on the parent page itself. */
  const P0 = window.parent;
  if (!P0.__mas_shell_bound){
    P0.__mas_shell_bound = true;
    P0.addEventListener('message', function(ev){
      try {
        const msg = typeof ev.data === 'string' ? JSON.parse(ev.data) : ev.data;
        if (!msg || msg.src !== 'masshell' || !msg.t) return;
        const ta = P0.document.querySelector('.st-key-shell_sync textarea');
        if (!ta) return;
        const desc = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(ta), 'value');
        const val = JSON.stringify({ t: msg.t, n: msg.n });
        if (desc && desc.set) desc.set.call(ta, val); else ta.value = val;
        ta.dispatchEvent(new Event('input', { bubbles: true }));
        ta.dispatchEvent(new Event('blur'));
        setTimeout(function(){
          const b = P0.document.querySelector('.st-key-shell_sync button');
          if (b) b.click();
        }, 60);
      } catch (err) {}
    });
  }
})();
"""


def _cssq(v, n=28):
    """Make a string safe to use inside CSS content:"..."."""
    return (str(v).replace("\\", "").replace('"', "").replace("'", "")
            .replace("\n", " ").strip()[:n])


def inject_global_css():
    mu = lambda n: 'url("' + mask_url(n) + '")'
    css = (GLOBAL_CSS
           .replace("__ICONPANEL__", mu("panel"))
           .replace("__GILAYERS__", mu("layers"))
           .replace("__GIPACKAGE__", mu("package"))
           .replace("__GISPARKLES__", mu("sparkles"))
           .replace("__GIPLAY__", mu("play"))
           .replace("__GICLOCK__", mu("clock"))
           .replace("__GIRESET__", mu("refresh")))
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def inject_parent_fx():
    """Zero-height iframe whose JS decorates the parent page (progress, glow, bursts)."""
    try:
        box = st.container(key="msfx_host")
    except TypeError:
        box = st.container()
    with box:
        components.html("<!doctype html><body><script>" + PARENT_FX_JS + "</script></body>", height=0)


def inject_sidebar_state(summaries: dict):
    """Fill each collapsed sidebar group's value pill from Python state."""
    css = "".join(
        f'.st-key-grp_{k} [data-testid="stExpander"] summary::after{{content:"{_cssq(v)}"}}'
        for k, v in summaries.items())
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def sidebar_label(text):
    st.markdown(f'<div class="sb-label">{text}</div>', unsafe_allow_html=True)


def render(html_str: str, height: int) -> None:
    """Wrap a view in a full HTML doc and ship it as a self-sizing iframe.
    The AI panel supplies the extra view CSS; fall back to the base when absent."""
    try:
        from .aipanel import VIEW_CSS
    except Exception:
        VIEW_CSS = ""
    doc = ("<!doctype html><html><head><style>" + BASE_CSS + VIEW_CSS +
           "</style></head><body>" + html_str + "<script>" + BASE_JS + "</script></body></html>")
    components.html(doc, height=height, scrolling=False)
