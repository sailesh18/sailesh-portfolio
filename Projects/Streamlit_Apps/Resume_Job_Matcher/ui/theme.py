"""Design system for Resume Job Matcher — RAG_Explainer technique, fresh visual language.

Three layers:
  * GLOBAL_CSS — injected on the Streamlit page: design tokens, native-widget restyle,
    sidebar, tabs, page-wide entrance animations and the drifting colour field.
  * BASE_CSS / BASE_JS — injected inside every components.v1.html iframe created by
    render(): component-scoped styles plus the micro-interaction engine
    (stagger reveal, count-up, 3D tilt, ripple, animated fit rings, growing bars,
    auto-height).
  * inject_parent_fx() — zero-height iframe that adds a scroll-progress bar, cursor
    spotlight and click bursts to the PARENT Streamlit page.
"""
import streamlit as st
import streamlit.components.v1 as components

from .icons import bg_url, mask_url

TOKENS = """
:root{
  --bg:#f2f4f9; --surface:#ffffff; --surface2:#f7f8fc; --line:#e1e5ef; --line2:#cfd5e6;
  --text:#141b34; --muted:#5b6585; --ink:#1d2a6d; --ink2:#2b3a8f;
  --ok:#0c9b8a; --ok-ink:#07766a; --miss:#e5484d; --nice:#e08a00; --nice-ink:#98590a; --pos:#2f7df6;
  --ui:'Plus Jakarta Sans',ui-sans-serif,system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;
  --sh:0 1px 2px rgba(20,27,52,.05),0 12px 28px -16px rgba(20,27,52,.20);
  --sh2:0 2px 4px rgba(20,27,52,.06),0 22px 40px -20px rgba(20,27,52,.30);
  --r:16px; --ease:cubic-bezier(.2,.8,.2,1); --spring:cubic-bezier(.34,1.56,.64,1);
}
"""

GLOBAL_CSS = TOKENS + """
html,body{background:var(--bg)}
.stApp,[data-testid="stAppViewContainer"],[data-testid="stMain"]{font-family:var(--ui);color:var(--text);background:transparent!important}
h1,h2,h3,h4{letter-spacing:-.015em!important;color:var(--text)}

/* slow drifting colour field behind everything */
.stApp::before{content:"";position:fixed;inset:-10%;z-index:-1;pointer-events:none;
  background:radial-gradient(620px 420px at 88% 0%,rgba(47,125,246,.10),transparent 62%),
             radial-gradient(720px 520px at 0% 100%,rgba(12,155,138,.09),transparent 62%),
             radial-gradient(520px 380px at 55% 60%,rgba(224,138,0,.06),transparent 62%);
  animation:drift 24s ease-in-out infinite alternate}
@keyframes drift{to{transform:translate3d(-24px,18px,0) scale(1.04)}}
header[data-testid="stHeader"]{background:transparent}
.block-container{padding:1.2rem 2rem 3rem!important;max-width:1400px}

/* entrance for every element on (re)run */
[data-testid="stElementContainer"],[data-testid="stTabs"]{animation:fadeIn .55s var(--ease) both}
@keyframes fadeIn{from{opacity:0;transform:translateY(12px) scale(.995)}to{opacity:1;transform:none}}

/* ------------------------------------------------------------------ sidebar */
[data-testid="stSidebar"]{background:#fbfcfe;border-right:1px solid var(--line)}
[data-testid="stSidebar"][aria-expanded="true"]{width:296px!important;min-width:296px!important;max-width:296px!important}
[data-testid="stSidebarHeader"]{padding:20px 14px 14px 20px!important;align-items:center;margin-bottom:0}
[data-testid="stSidebarContent"]{padding-left:0!important;padding-right:0!important}
[data-testid="stSidebarUserContent"]{padding:4px 14px 0!important}
[data-testid="stSidebarUserContent"] > div > [data-testid="stVerticalBlock"]{min-height:calc(100vh - 92px);gap:.15rem}
.sb-label{font-size:11px;font-weight:800;color:var(--muted);padding:6px 10px 10px;text-transform:uppercase;letter-spacing:.08em}
[data-testid="stSidebar"] [data-testid="stExpander"]{border:0!important;background:transparent!important;box-shadow:none!important;margin:0 0 2px;border-radius:12px}
[data-testid="stSidebar"] [data-testid="stExpander"] details{border:0!important;background:transparent!important}
[data-testid="stSidebar"] [data-testid="stExpander"] summary{display:flex;align-items:center;gap:10px;padding:9px 8px 9px 9px!important;border-radius:11px;font-weight:650;color:var(--text);transition:background .2s,transform .25s var(--spring)}
[data-testid="stSidebar"] [data-testid="stExpander"] summary:hover{background:#eef0f7;transform:translateX(2px)}
[data-testid="stSidebar"] [data-testid="stExpander"] summary > span:first-child{display:contents}
[data-testid="stSidebar"] [data-testid="stExpander"] summary > span:first-child > span{order:3;flex:none;display:inline-flex;color:var(--muted);transition:transform .3s var(--ease)}
[data-testid="stSidebar"] [data-testid="stExpander"] summary > span:first-child > div{order:1;flex:1 1 0;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
[data-testid="stSidebar"] [data-testid="stExpander"] summary p{font-weight:650;font-size:.94rem;margin:0}
[data-testid="stSidebar"] [data-testid="stExpander"] summary::before{content:"";flex:none;width:30px;height:30px;border-radius:9px;background-color:#e9ecf6;transition:background-color .3s,transform .4s var(--spring);background-size:16px 16px;background-repeat:no-repeat;background-position:center}
[data-testid="stSidebar"] [data-testid="stExpander"] summary::after{order:2;flex:none;margin-left:2px;font-size:11px;font-weight:650;color:var(--muted);background:#eef0f7;padding:3px 9px;border-radius:999px;white-space:nowrap;max-width:100px;overflow:hidden;text-overflow:ellipsis}
[data-testid="stSidebar"] [data-testid="stExpander"] details[open]>summary{background:#f0f2f9}
[data-testid="stSidebar"] [data-testid="stExpander"] details[open]>summary::before{background-color:var(--ink);transform:rotate(-6deg) scale(1.05)}
[data-testid="stSidebar"] [data-testid="stExpander"] details[open]>summary::after{background:#fff;color:var(--ink);box-shadow:inset 0 0 0 1px var(--line2)}
[data-testid="stSidebar"] [data-testid="stExpander"] [data-testid="stExpanderDetails"]{margin:6px 0 12px 24px;padding:2px 0 2px 16px;border:0!important;border-left:2px solid var(--line)!important;animation:fadeIn .4s var(--ease) both}

/* radios -> selectable rows that slide on hover */
[data-testid="stSidebar"] [data-testid="stRadio"] label{transition:transform .25s var(--spring),background .25s,box-shadow .25s;border-radius:10px;padding:.32rem .55rem;margin-bottom:1px}
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover{transform:translateX(3px);background:#eef0f7}
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked){background:rgba(29,42,109,.08);font-weight:600}

/* status footer pinned to the bottom of the sidebar */
[data-testid="stSidebarUserContent"] [data-testid="stLayoutWrapper"]:has(> .st-key-sb_footer){position:sticky;bottom:0;margin-top:auto;z-index:5;background:linear-gradient(180deg,rgba(251,252,254,0),#fbfcfe 18%)}
.st-key-sb_footer{padding:14px 2px}

/* status footer pinned to the bottom of the sidebar */
.sb-status{display:flex;align-items:center;gap:11px;padding:11px 13px;border-radius:13px;background:#fff;border:1px solid var(--line);box-shadow:var(--sh);margin-top:10px}
.sb-status .dot{flex:none;width:9px;height:9px;border-radius:50%;background:var(--ok);box-shadow:0 0 0 0 rgba(12,155,138,.5);animation:dotPulse 2.2s ease-out infinite}
.sb-status.idle .dot{background:var(--line2);animation:none}
.sb-status b{display:block;font-size:13px;font-weight:700;line-height:1.25}
.sb-status small{display:block;font-size:11.5px;color:var(--muted);font-weight:500;margin-top:1px}
@keyframes dotPulse{0%{box-shadow:0 0 0 0 rgba(12,155,138,.45)}70%{box-shadow:0 0 0 9px rgba(12,155,138,0)}100%{box-shadow:0 0 0 0 rgba(12,155,138,0)}}
/* refresh button in the sidebar footer (its icon mask is injected by inject_sidebar_state) */
.st-key-refresh button{width:100%;border-radius:11px;justify-content:center;gap:8px;font-size:.83rem}
.st-key-refresh button::before{content:"";width:15px;height:15px;background:currentColor;-webkit-mask:var(--ri) center/contain no-repeat;mask:var(--ri) center/contain no-repeat;transition:transform .5s var(--spring)}
.st-key-refresh button:hover::before{transform:rotate(-200deg)}

/* any native buttons -> quiet pill chips with lift + press */
.stButton > button{position:relative;overflow:hidden;border-radius:999px;border:1px solid var(--line2);background:#fff;color:var(--text);font-size:.8rem;font-weight:600;padding:.38rem .95rem;box-shadow:0 1px 2px rgba(20,27,52,.05);transition:transform .3s var(--spring),border-color .25s,background .25s,box-shadow .3s,color .25s}
.stButton > button:hover{transform:translateY(-3px);border-color:var(--ink2);color:var(--ink2);box-shadow:0 12px 22px -12px rgba(29,42,109,.45)}
.stButton > button:active{transform:scale(.95)}
.stButton > button p{white-space:normal!important;overflow:visible!important;text-overflow:clip!important;line-height:1.3}
.stButton > button{height:auto;min-height:2.4rem}

/* ------------------------------------------------ native widgets, quietly restyled */
/* sliders: pulsing thumb that grows on touch */
[data-testid="stSlider"] [role="slider"]{transition:transform .25s var(--spring);animation:thumbPulse 2.8s ease-out infinite}
[data-testid="stSlider"] [role="slider"]:hover,[data-testid="stSlider"] [role="slider"]:active{transform:scale(1.3)}
@keyframes thumbPulse{0%{box-shadow:0 0 0 0 rgba(29,42,109,.35)}70%,100%{box-shadow:0 0 0 11px rgba(29,42,109,0)}}

/* text inputs, text areas and selects */
[data-testid="stTextInput"] input,[data-testid="stTextArea"] textarea,[data-baseweb="select"] > div{background:#fff!important;border:1px solid var(--line2)!important;border-radius:12px!important;transition:border-color .25s,box-shadow .3s,transform .25s var(--spring)}
[data-testid="stTextInput"] input:focus,[data-testid="stTextArea"] textarea:focus{border-color:var(--ink2)!important;box-shadow:0 0 0 4px rgba(43,58,143,.13)!important;transform:translateY(-1px)}
[data-testid="stTextInput"] input{font-size:.95rem;padding:.6rem .8rem}
[data-baseweb="select"] > div:hover{border-color:var(--ink2)!important}

/* checkbox rows slide on hover */
[data-testid="stCheckbox"]{padding:4px 6px;border-radius:10px;transition:background .2s,transform .25s var(--spring)}
[data-testid="stCheckbox"]:hover{background:#eef0f7;transform:translateX(2px)}

/* file-uploader dropzone breathes on hover */
[data-testid="stFileUploaderDropzone"]{border:1.5px dashed var(--line2);border-radius:14px;background:var(--surface2);transition:all .3s var(--ease)}
[data-testid="stFileUploaderDropzone"]:hover{border-color:var(--ink2);background:#fff;transform:scale(1.015)}
[data-testid="stFileUploaderDropzone"] small{font-size:10.5px!important;color:var(--muted)}
[data-testid="stFileUploaderDropzone"] span{font-size:12.5px}

[data-testid="stAlert"]{border-radius:14px;animation:fadeIn .5s var(--ease) both}
[data-testid="stCaptionContainer"]{color:var(--muted)}

/* tabs -> segmented control with icons and a sliding pill (icons via mask_url) */
[role="tablist"]{position:relative;gap:4px!important;padding:4px!important;background:#e6e9f3!important;border-radius:14px!important;width:fit-content!important;border:0!important;box-shadow:none!important}
[data-testid="stTabs"] > div[data-orientation],[data-testid="stTabs"] > div:first-of-type{border-bottom:0!important;box-shadow:none!important}
[role="tab"]{position:relative;isolation:isolate;z-index:1;border-radius:10px!important;padding:.5rem 1.1rem!important;font-weight:600;gap:.5rem!important;display:flex;align-items:center;color:var(--muted)!important;background:transparent!important;cursor:pointer;transition:color .25s,transform .25s var(--spring)}
[role="tab"] p{color:inherit!important;font-weight:600;margin:0}
[role="tab"]::before{content:"";width:16px;height:16px;background:currentColor;flex:none;-webkit-mask:var(--i) center/contain no-repeat;mask:var(--i) center/contain no-repeat;transition:transform .4s var(--spring)}
[role="tab"]:hover{color:var(--text)!important}
[role="tab"]:hover::before{transform:scale(1.2) rotate(-6deg)}
[role="tab"][aria-selected="true"]{color:var(--ink)!important}
[role="tablist"] > [role="tab"]:nth-child(1){--i:__T1__;}
[role="tablist"] > [role="tab"]:nth-child(2){--i:__T2__;}
[role="tablist"] > [role="tab"]:nth-child(3){--i:__T3__;}
.react-aria-SelectionIndicator{position:absolute!important;inset:0!important;width:auto!important;height:auto!important;z-index:-1!important;background:#fff!important;border-radius:10px!important;border:0!important;box-shadow:0 1px 2px rgba(20,27,52,.08),0 6px 14px -6px rgba(20,27,52,.25);animation:tabPop .35s var(--spring)}
[data-baseweb="tab-highlight"]{top:4px!important;bottom:4px!important;height:auto!important;background:#fff!important;border-radius:10px!important;box-shadow:0 1px 2px rgba(20,27,52,.08),0 6px 14px -6px rgba(20,27,52,.25);z-index:0;transition:all .45s var(--ease)!important}
[data-baseweb="tab-border"]{display:none!important}
[data-testid="stTabs"] [data-baseweb="tab-panel"]{animation:tabIn .45s var(--ease)}
@keyframes tabIn{from{opacity:0;transform:translateY(10px)}}
@keyframes tabPop{0%{opacity:0;transform:scale(.4)}70%{transform:scale(1.1)}100%{opacity:1;transform:scale(1)}}

/* tidy vertical rhythm between main-area blocks */
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"]{gap:.7rem}

/* respect the OS motion setting */
@media (prefers-reduced-motion: reduce){
  *{animation-duration:.001ms!important;animation-iteration-count:1!important;transition-duration:.001ms!important}
}


""".replace("__T1__", mask_url("briefcase")).replace("__T2__", mask_url("chart")).replace("__T3__", mask_url("user"))


FONT_IMPORT = ("@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');")


def inject_global_css():
    st.markdown(f"<style>{FONT_IMPORT}{GLOBAL_CSS}</style>", unsafe_allow_html=True)


_GROUP_ICONS = {"resume": "file-text", "filters": "sliders"}
_ICON_CSS = "".join(
    f'.st-key-grp_{k} [data-testid="stExpander"] summary::before{{background-image:{bg_url(v, "#5b6585")};}}'
    f'.st-key-grp_{k} [data-testid="stExpander"] details[open] > summary::before{{background-image:{bg_url(v, "#ffffff")};}}'
    for k, v in _GROUP_ICONS.items()
) + f'.st-key-refresh{{--ri:{mask_url("rotate-ccw")};}}'


def _cssq(t: str) -> str:
    return str(t).replace("\\", "").replace('"', "").replace("\n", " ")[:28]


def inject_sidebar_state(summaries: dict):
    """Icons for the sidebar groups plus the live 'current setting' pill on each."""
    pills = "".join(f'.st-key-grp_{k} [data-testid="stExpander"] summary::after{{content:"{_cssq(v)}"}}'
                    for k, v in summaries.items())
    st.markdown(f"<style>{_ICON_CSS}{pills}</style>", unsafe_allow_html=True)


# ================================================================ iframe component kit ====
BASE_CSS = r"""
:root{
  --bg:#f2f4f9; --surface:#ffffff; --surface2:#f7f8fc; --line:#e1e5ef; --line2:#cfd5e6;
  --text:#141b34; --muted:#5b6585; --ink:#1d2a6d; --ink2:#2b3a8f;
  --ok:#0c9b8a; --ok-ink:#07766a; --miss:#e5484d; --nice:#e08a00; --nice-ink:#98590a; --pos:#2f7df6;
  --ui:'Plus Jakarta Sans',ui-sans-serif,system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;
  --sh:0 1px 2px rgba(20,27,52,.05),0 12px 28px -16px rgba(20,27,52,.20);
  --sh2:0 2px 4px rgba(20,27,52,.06),0 22px 40px -20px rgba(20,27,52,.30);
  --r:16px; --ease:cubic-bezier(.2,.8,.2,1); --spring:cubic-bezier(.34,1.56,.64,1);
}
*,*::before,*::after{box-sizing:border-box}
html,body{margin:0;padding:0;background:transparent;font-family:var(--ui);color:var(--text);-webkit-font-smoothing:antialiased}
.rjm{padding:2px}
.ic{flex:none;vertical-align:-2px}

/* staggered reveal (only when JS is live, so no-JS users still see everything) */
.rjm.js .rev{opacity:0;transform:translateY(16px);transition:opacity .6s var(--ease),transform .6s var(--ease)}
.rjm.js .rev.in{opacity:1;transform:none}

/* ------------------------------------------------------------------ topbar */
.topbar{display:flex;align-items:center;justify-content:space-between;gap:18px;flex-wrap:wrap;
  padding:20px 26px;border-radius:20px;color:var(--text);position:relative;overflow:hidden;
  background:#fff;border:1px solid var(--line);
  box-shadow:var(--sh)}
.topbar::before{content:"";position:absolute;inset:0;pointer-events:none;
  background:radial-gradient(420px 180px at 85% -10%,rgba(47,125,246,.09),transparent 65%),
             radial-gradient(380px 180px at 8% 130%,rgba(12,155,138,.08),transparent 65%)}
.tb-left{display:flex;align-items:center;gap:15px;position:relative}
.tb-logo{width:48px;height:48px;border-radius:14px;display:grid;place-items:center;color:#fff;flex:none;
  background:linear-gradient(140deg,var(--ink),var(--pos));box-shadow:0 10px 22px -10px rgba(29,42,109,.55)}
.tb-word{font-size:25px;font-weight:800;letter-spacing:-.02em;line-height:1.15}
.tb-word span{background:linear-gradient(90deg,var(--pos),var(--ok));-webkit-background-clip:text;background-clip:text;color:transparent}
.tb-sub{font-size:13px;color:var(--muted);margin-top:3px;font-weight:500}
.tb-stats{display:flex;gap:10px;position:relative;flex-wrap:wrap}
.chip-stat{display:flex;align-items:center;gap:11px;min-width:104px;padding:9px 16px 9px 10px;border-radius:14px;position:relative;overflow:hidden;
  background:var(--surface2);border:1px solid var(--line);transition:transform .25s var(--spring),border-color .25s,box-shadow .3s}
.chip-stat:hover{transform:translateY(-2px);border-color:var(--line2);box-shadow:var(--sh)}
.chip-ico{width:34px;height:34px;border-radius:11px;display:grid;place-items:center;flex:none;
  background:#fff;border:1px solid var(--line);color:var(--ink)}
.chip-stat b{display:block;font-size:19px;font-weight:800;line-height:1.1;color:var(--text);font-variant-numeric:tabular-nums}
.chip-stat small{display:block;font-size:10.5px;font-weight:650;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);margin-top:2px}
.chip-stat::after{content:"";position:absolute;top:0;left:-80%;width:60%;height:100%;transform:skewX(-18deg);
  background:linear-gradient(90deg,transparent,rgba(47,125,246,.08),transparent);transition:left .7s var(--ease)}
.chip-stat:hover::after{left:130%}

/* ------------------------------------------- stats strip: dashed-connector card */
.strip{display:flex;align-items:stretch;padding:16px 26px;border-radius:20px;background:#fff;
  border:1px solid var(--line);box-shadow:var(--sh);margin-top:12px;overflow-x:auto}
.stit{display:flex;align-items:center;gap:12px;padding:4px 26px;position:relative;flex:none}
.stit:first-child{padding-left:0}
.stit .sico{width:40px;height:40px;border-radius:12px;display:grid;place-items:center;flex:none;
  background:linear-gradient(160deg,#eef2ff,#e6f7f4);border:1px solid var(--line);color:var(--ink);
  transition:transform .3s var(--spring)}
.stit:hover .sico{transform:rotate(-6deg) scale(1.08)}
.stit .sval b{display:block;font-size:21px;font-weight:800;line-height:1.15;font-variant-numeric:tabular-nums}
.stit .sval small{font-size:10.5px;font-weight:650;letter-spacing:.07em;text-transform:uppercase;color:var(--muted)}
.stit+.stit::before{content:"";position:absolute;left:0;top:22%;bottom:22%;border-left:2px dashed var(--line2)}
.stit+.stit::after{content:"";position:absolute;left:-3px;top:50%;width:7px;height:7px;border-radius:50%;
  background:var(--pos);transform:translateY(-50%);box-shadow:0 0 0 3px rgba(47,125,246,.14)}

/* -------------------------------------------------------------------- hero */
.hero{position:relative;text-align:center;padding:48px 28px 44px;border-radius:22px;background:#fff;
  border:1px solid var(--line);box-shadow:var(--sh);max-width:820px;margin:26px auto;overflow:hidden}
.hero-orb{width:76px;height:76px;margin:0 auto 16px;border-radius:22px;display:grid;place-items:center;color:var(--ink);
  background:linear-gradient(160deg,#eef2ff,#e6f7f4);border:1px solid var(--line);position:relative}
.hero-orb svg{position:relative;z-index:2}
.hero-orb::before,.hero-orb::after{content:"";position:absolute;inset:0;border-radius:22px;border:1.5px solid rgba(29,42,109,.35);animation:orbPulse 2.6s var(--ease) infinite}
.hero-orb::after{animation-delay:1.3s}
@keyframes orbPulse{from{transform:scale(1);opacity:.7}to{transform:scale(1.85);opacity:0}}
.hero h2{font-size:27px;font-weight:800;letter-spacing:-.02em;margin:0 0 10px}
.hero p{color:var(--muted);font-size:15px;line-height:1.7;margin:0 auto;max-width:600px}
.hero-note{display:inline-flex;align-items:center;gap:7px;margin:16px auto 0;max-width:520px;font-size:12.5px;font-weight:650;color:var(--nice-ink);background:rgba(224,138,0,.10);border:1px solid rgba(224,138,0,.25);padding:8px 14px;border-radius:999px}
.hero-steps{display:flex;justify-content:center;margin-top:26px;flex-wrap:wrap}
.hstep{display:flex;align-items:center}
.hstep .dot{width:26px;height:26px;border-radius:50%;background:var(--ink);color:#fff;font-size:12px;font-weight:750;display:grid;place-items:center;box-shadow:0 4px 10px -3px rgba(29,42,109,.5);flex:none}
.hstep .lab{font-size:12.5px;font-weight:650;color:var(--text);padding:0 14px;white-space:nowrap}
.hstep .ln{width:34px;height:2px;border-radius:2px;background:linear-gradient(90deg,var(--line2),var(--pos));margin-right:14px}
.hstep:last-child .ln{display:none}
.hfloat{position:absolute;display:inline-flex;align-items:center;gap:7px;font-size:11.5px;font-weight:700;color:var(--ink);background:#fff;border:1px solid var(--line);
  padding:6px 13px;border-radius:999px;box-shadow:var(--sh);animation:floatY 5s ease-in-out infinite}
.hfloat::before{content:"";width:8px;height:8px;border-radius:50%;background:var(--hc,var(--pos));box-shadow:0 0 0 3px rgba(47,125,246,.14)}
@keyframes floatY{0%,100%{transform:translateY(0)}50%{transform:translateY(-9px)}}

/* ------------------------------------------------------------ profile band */
.pband{display:flex;align-items:center;gap:18px;flex-wrap:wrap;padding:20px 24px;border-radius:18px;background:#fff;
  border:1px solid var(--line);box-shadow:var(--sh);margin:0 0 16px;position:relative;overflow:hidden}
.pband::before{content:"";position:absolute;left:0;top:0;bottom:0;width:4px;background:linear-gradient(180deg,var(--pos),var(--ok))}
.pb-ava{width:56px;height:56px;border-radius:16px;display:grid;place-items:center;color:#fff;flex:none;
  background:linear-gradient(140deg,var(--ink),var(--pos));box-shadow:0 10px 22px -10px rgba(29,42,109,.55)}
.pb-id b{display:block;font-size:17px;font-weight:750}
.pb-id .pbr{display:flex;gap:6px;flex-wrap:wrap;margin-top:6px}
.pb-kv{display:flex;margin-left:auto}
.pb-stat{padding:2px 20px;text-align:center;border-left:1px solid var(--line)}
.pb-stat b{display:block;font-size:20px;font-weight:800;color:var(--ink);font-variant-numeric:tabular-nums}
.pb-stat small{font-size:10.5px;font-weight:650;text-transform:uppercase;letter-spacing:.07em;color:var(--muted)}
.pb-skills{flex-basis:100%;display:flex;flex-wrap:wrap;gap:6px;padding-top:14px;border-top:1px dashed var(--line);align-items:center}

/* --------------------------------------------------------------- job cards */
.jcard{position:relative;display:flex;gap:18px;align-items:center;padding:18px 22px;margin:0 0 14px;border-radius:18px;
  background:#fff;border:1px solid var(--line);box-shadow:var(--sh);transition:box-shadow .35s var(--ease);will-change:transform}
.jcard::before{content:"";position:absolute;left:0;top:14px;bottom:14px;width:4px;border-radius:4px;background:var(--tier,#cfd5e6)}
.jcard.hot{--tier:var(--ok)}
.jcard.warm{--tier:var(--nice)}
.jcard.cool{--tier:var(--line2)}
.jcard:hover{box-shadow:var(--sh2)}
.rip{position:absolute;border-radius:50%;pointer-events:none;z-index:5;transform:scale(0);
  background:radial-gradient(circle,rgba(47,125,246,.25),rgba(47,125,246,.12) 55%,transparent 70%);
  animation:rip .7s var(--ease) forwards}
@keyframes rip{to{transform:scale(1);opacity:0}}
.jrank{flex:none;width:36px;height:36px;border-radius:12px;background:#eef0f7;color:var(--ink);font-weight:800;font-size:14px;display:grid;place-items:center}
.jmain{flex:1 1 0;min-width:0}
.jtitle{font-size:17px;font-weight:750;color:var(--text);line-height:1.3}
.jco{font-size:13.5px;font-weight:650;color:var(--muted);margin-left:9px}
.jmeta{display:flex;gap:8px;flex-wrap:wrap;margin:8px 0 10px}
.tag{display:inline-flex;align-items:center;gap:5px;font-size:11.5px;font-weight:650;padding:3.5px 10px;border-radius:999px;background:#eef0f7;color:var(--muted)}
.tag.t-role{background:rgba(29,42,109,.09);color:var(--ink)}
.tag.t-loc{background:rgba(12,155,138,.10);color:var(--ok-ink)}
.tag.t-exp{background:rgba(224,138,0,.12);color:var(--nice-ink)}
.jrow{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:4px 0}
.jrow .lbl{font-size:10px;font-weight:750;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);width:40px;flex:none}
.jrow .none{font-size:12px;color:var(--muted)}
.pill{font-size:12px;font-weight:650;padding:3px 10px;border-radius:999px;transition:transform .2s var(--spring)}
.pill:hover{transform:translateY(-1px) scale(1.05)}
.pill.ok{background:rgba(12,155,138,.11);color:var(--ok-ink)}
.pill.miss{background:rgba(229,72,77,.10);color:#c02a30;text-decoration:line-through;text-decoration-thickness:1px}
.pill.nice{background:rgba(224,138,0,.13);color:var(--nice-ink)}
.jside{flex:none;display:flex;flex-direction:column;align-items:center;gap:10px}
@property --pct{syntax:"<number>";inherits:false;initial-value:0}
.jring{--pct:0;width:80px;height:80px;border-radius:50%;display:grid;place-items:center;
  background:conic-gradient(var(--ring-c,#2f7df6) calc(var(--pct)*1%),#e9ecf5 0);transition:--pct 1.3s var(--ease)}
.jring-in{width:60px;height:60px;border-radius:50%;background:#fff;display:grid;place-items:center;text-align:center;box-shadow:var(--sh)}
.jring-in b{font-size:15.5px;line-height:1;color:var(--text);font-variant-numeric:tabular-nums;display:block}
.jring-in small{font-size:8.5px;font-weight:700;letter-spacing:.1em;text-transform:uppercase;color:var(--muted);display:block;margin-top:1px}
.btn-apply{display:inline-flex;align-items:center;gap:6px;font-size:12.5px;font-weight:750;color:var(--ink);background:#eef0f7;
  border:1px solid var(--line2);padding:8px 15px;border-radius:11px;text-decoration:none;position:relative;overflow:hidden;transition:all .25s}
.btn-apply:hover{background:var(--ink);color:#fff;transform:translateY(-1px);box-shadow:0 8px 18px -8px rgba(29,42,109,.55)}

/* ------------------------------------------------------------------- gap */
.ghead{font-size:15px;margin:6px 0 18px;display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.gnum{display:inline-flex;align-items:center;gap:7px;padding:6px 14px;border-radius:999px;background:#fff;border:1px solid var(--line);box-shadow:var(--sh);font-weight:650;font-size:13px;color:var(--muted)}
.gnum b{color:var(--ink);font-weight:800}
.gnote{flex-basis:100%;font-size:12.5px;color:var(--muted);font-weight:500}
.grow2{display:flex;align-items:center;gap:12px;margin:0 0 10px}
.gskill{flex:0 0 300px;display:flex;align-items:center;gap:8px;justify-content:space-between;font-size:13.5px;font-weight:650}
.gtag{display:inline-flex;align-items:center;gap:4px;font-size:10px;font-weight:750;text-transform:uppercase;letter-spacing:.05em;padding:2.5px 8px;border-radius:999px}
.gtag.have{color:var(--ok-ink);background:rgba(12,155,138,.12)}
.gtag.lack{color:#c02a30;background:rgba(229,72,77,.10)}
.gbar{flex:1 1 0;height:12px;border-radius:999px;background:#e9ecf5;overflow:hidden}
.gfill{height:100%;border-radius:999px;width:0;transition:width 1.1s var(--ease)}
.gfill.have{background:linear-gradient(90deg,var(--ok),#3cc2b2)}
.gfill.lack{background:linear-gradient(90deg,#f2a3a6,var(--miss))}
.gn{flex:none;width:46px;text-align:right;font-size:12.5px;font-weight:750;color:var(--muted);font-variant-numeric:tabular-nums}

/* -------------------------------------------------------------- misc cards */
.msgcard{text-align:center;padding:40px 26px;border-radius:18px;background:#fff;border:1px dashed var(--line2);max-width:720px;margin:24px auto;color:var(--muted);font-size:14.5px;line-height:1.6}
.msgcard .ic{color:var(--pos)}
.pcard{padding:24px 28px;border-radius:18px;background:#fff;border:1px solid var(--line);box-shadow:var(--sh)}
.psec{margin-top:16px}
.psec h4{display:flex;align-items:center;gap:7px;font-size:12px;text-transform:uppercase;letter-spacing:.07em;color:var(--muted);margin:0 0 9px}
.ppills{display:flex;flex-wrap:wrap;gap:7px;align-items:center}
.badge{display:inline-flex;align-items:center;gap:6px;font-size:12px;font-weight:700;color:var(--ink);background:rgba(29,42,109,.08);padding:5px 12px;border-radius:999px}
.note{color:var(--muted);font-size:12.5px}

@media (max-width:900px){.gskill{flex-basis:170px}.pb-kv{margin-left:0}.chip-stat{min-width:84px}}

/* ------------------------------------------------- extra micro-interactions */
.jcard{overflow:hidden}
.jcard::after{content:"";position:absolute;top:0;left:-70%;width:45%;height:100%;transform:skewX(-18deg);pointer-events:none;
  background:linear-gradient(90deg,transparent,rgba(47,125,246,.07),transparent);transition:left .8s var(--ease)}
.jcard:hover::after{left:135%}
.jcard.hot{animation:hotGlow 2.6s ease-in-out infinite}
@keyframes hotGlow{0%,100%{box-shadow:var(--sh)}50%{box-shadow:0 0 0 1px rgba(12,155,138,.22),0 18px 42px -18px rgba(12,155,138,.45)}}
.jrank{transition:transform .35s var(--spring)}
.jcard:hover .jrank{transform:rotate(-7deg) scale(1.12)}
.btn-apply .ic{transition:transform .3s var(--spring)}
.btn-apply:hover .ic{transform:translate(2px,-2px)}
.btn-apply:active{transform:scale(.94)!important}
.jring.hot-ring{animation:ringGlow 2.6s ease-in-out infinite}
@keyframes ringGlow{0%,100%{box-shadow:0 0 0 0 rgba(12,155,138,0)}50%{box-shadow:0 0 0 7px rgba(12,155,138,.14)}}
.gnum,.pb-stat,.chip-stat,.hfloat{transition:transform .25s var(--spring)}
.gnum:hover,.pb-stat:hover,.chip-stat:hover{transform:translateY(-2px)}
.hfloat:hover{transform:scale(1.12)}
.pill:hover{box-shadow:0 4px 10px -4px rgba(20,27,52,.35)}
.gfill{position:relative;overflow:hidden}
.gfill::after{content:"";position:absolute;top:0;left:-60%;width:40%;height:100%;
  background:linear-gradient(90deg,transparent,rgba(255,255,255,.5),transparent);animation:barShine 2.8s var(--ease) infinite}
@keyframes barShine{to{left:130%}}
.tb-logo{animation:logoTilt 6s ease-in-out infinite}
@keyframes logoTilt{0%,86%,100%{transform:rotate(0)}90%{transform:rotate(-7deg)}94%{transform:rotate(5deg)}}
"""

BASE_JS = r"""
(function(){
  var root=document.querySelector(".rjm"); if(root) root.classList.add("js");
  var _lastH=0;
  function fit(){try{
    if(!window.frameElement)return;                 /* srcdoc iframes are same-origin, so this works */
    var h=Math.ceil(document.body.getBoundingClientRect().height);
    if(!h||Math.abs(h-_lastH)<2)return;             /* scrollHeight can never shrink; the rect can */
    _lastH=h;
    var f=window.frameElement;
    f.style.setProperty("height",h+"px","important"); f.setAttribute("height",h);
    var n=f,up=0;
    while(n&&up<4){n=n.parentElement;if(!n)break;
      if(n.getAttribute&&n.getAttribute("data-testid")==="stElementContainer")break;
      n.style.setProperty("height",h+"px","important");
      n.style.setProperty("min-height",h+"px","important");
      n.style.setProperty("flex","0 0 "+h+"px","important");up++;}
  }catch(e){}}
  function cnt(el){var v=parseFloat(el.getAttribute("data-count"))||0,suf=el.getAttribute("data-suffix")||"";
    var d=1100,t0=null;
    function step(t){if(t0===null)t0=t;var p=Math.min((t-t0)/d,1),e=1-Math.pow(1-p,3);
      el.textContent=Math.round(v*e)+suf; if(p<1)requestAnimationFrame(step);}
    requestAnimationFrame(step);}
  var revs=[].slice.call(document.querySelectorAll(".rev"));
  revs.forEach(function(el,i){el.style.transitionDelay=Math.min(i*55,650)+"ms";});
  if("IntersectionObserver" in window){
    var io=new IntersectionObserver(function(es){es.forEach(function(en){
      if(en.isIntersecting){en.target.classList.add("in");io.unobserve(en.target);}})},{threshold:.1});
    revs.forEach(function(el){io.observe(el);});
    var io2=new IntersectionObserver(function(es){es.forEach(function(en){
      if(!en.isIntersecting)return; var el=en.target; io2.unobserve(el);
      el.querySelectorAll("[data-count]").forEach(cnt);
      el.querySelectorAll(".jring").forEach(function(r){
        requestAnimationFrame(function(){r.style.setProperty("--pct",r.getAttribute("data-pct")||0);});});
      el.querySelectorAll(".gfill").forEach(function(b){b.style.width=(b.getAttribute("data-w")||0)+"%";});
    })},{threshold:.15});
    document.querySelectorAll(".topbar,.strip,.pband,.jcard,.grow2,.msgcard,.pcard,.ghead").forEach(function(el){io2.observe(el);});
  } else {
    document.querySelectorAll(".rev").forEach(function(el){el.classList.add("in");});
    document.querySelectorAll("[data-count]").forEach(cnt);
    document.querySelectorAll(".jring").forEach(function(r){r.style.setProperty("--pct",r.getAttribute("data-pct")||0);});
    document.querySelectorAll(".gfill").forEach(function(b){b.style.width=(b.getAttribute("data-w")||0)+"%";});
  }
  if(window.matchMedia&&matchMedia("(pointer:fine)").matches){
    document.querySelectorAll(".tilt").forEach(function(card){
      card.addEventListener("mousemove",function(e){var r=card.getBoundingClientRect();
        var x=(e.clientX-r.left)/r.width-.5,y=(e.clientY-r.top)/r.height-.5;
        card.style.transform="perspective(950px) rotateX("+(-y*3.5).toFixed(2)+"deg) rotateY("+(x*4.5).toFixed(2)+"deg) translateY(-3px)";});
      card.addEventListener("mouseleave",function(){card.style.transform="";});
    });
  }
  document.addEventListener("click",function(e){
    var t=e.target.closest?e.target.closest(".jcard,.btn-apply,.chip-stat"):null; if(!t)return;
    var r=t.getBoundingClientRect(),dm=Math.max(r.width,r.height)*1.9,s=document.createElement("span");
    s.className="rip"; s.style.left=(e.clientX-r.left-dm/2)+"px"; s.style.top=(e.clientY-r.top-dm/2)+"px";
    s.style.width=dm+"px"; s.style.height=dm+"px"; t.appendChild(s);
    setTimeout(function(){s.remove();},700);
  });
  document.addEventListener("click",function(e){
    var a=e.target.closest?e.target.closest("a[href]"):null; if(a) a.target="_blank";
  },true);
  document.querySelectorAll(".btn-apply").forEach(function(b){
    b.addEventListener("mousemove",function(e){var r=b.getBoundingClientRect();
      b.style.transform="translate("+((e.clientX-r.left-r.width/2)*.14).toFixed(1)+"px,"+((e.clientY-r.top-r.height/2)*.22-1).toFixed(1)+"px)";});
    b.addEventListener("mouseleave",function(){b.style.transform="";});
  });
  fit();
  if("ResizeObserver" in window){new ResizeObserver(fit).observe(document.body);}
  window.addEventListener("resize",fit);window.addEventListener("load",fit);
  if(document.fonts&&document.fonts.ready){document.fonts.ready.then(fit);}
  var _p=0,_pi=setInterval(function(){fit();if(++_p>24){clearInterval(_pi);setInterval(fit,1200);}},250);
})();
"""

PARENT_FX = r"""
(function(){
 try{
  var d=window.parent.document; if(d.getElementById("rjm-fx"))return;
  var s=d.createElement("style"); s.id="rjm-fx";
  s.textContent="#rjm-prog{position:fixed;top:0;left:0;height:3px;width:0;z-index:999999;border-radius:0 3px 3px 0;"
   +"background:linear-gradient(90deg,#2b3a8f,#2f7df6,#0c9b8a);transition:width .12s linear;pointer-events:none}"
   +"#rjm-glow{position:fixed;width:560px;height:560px;border-radius:50%;z-index:0;pointer-events:none;opacity:.6;"
   +"transform:translate(-50%,-50%);transition:left .3s ease-out,top .3s ease-out;"
   +"background:radial-gradient(circle,rgba(47,125,246,.07),rgba(12,155,138,.04) 45%,transparent 70%)}"
   +".rjm-burst{position:fixed;z-index:999998;pointer-events:none;border-radius:50%;width:7px;height:7px}";
  d.head.appendChild(s);
  var prog=d.createElement("div"); prog.id="rjm-prog"; d.body.appendChild(prog);
  var glow=d.createElement("div"); glow.id="rjm-glow"; d.body.appendChild(glow);
  function onScroll(){var h=d.documentElement;
    var p=h.scrollTop/((h.scrollHeight-h.clientHeight)||1); prog.style.width=(p*100)+"%";}
  d.addEventListener("scroll",onScroll,{passive:true}); onScroll();
  d.addEventListener("mousemove",function(e){glow.style.left=e.clientX+"px";glow.style.top=e.clientY+"px";},{passive:true});
  var cols=["#2f7df6","#0c9b8a","#e08a00","#2b3a8f"];
  d.addEventListener("click",function(e){
    for(var i=0;i<7;i++){var b=d.createElement("div"); b.className="rjm-burst";
      var a=(Math.PI*2*i)/7,dist=26+Math.random()*26;
      b.style.left=e.clientX+"px"; b.style.top=e.clientY+"px"; b.style.background=cols[i%4];
      b.style.transition="transform .55s cubic-bezier(.2,.8,.2,1),opacity .55s";
      d.body.appendChild(b);
      (function(el,dx,dy){requestAnimationFrame(function(){
        el.style.transform="translate("+dx+"px,"+dy+"px) scale(0)"; el.style.opacity="0";});
        setTimeout(function(){el.remove();},600);})(b,Math.cos(a)*dist,Math.sin(a)*dist);
    }},{passive:true});
 }catch(err){}
})();
"""


FONT_LINK = ('<link rel="preconnect" href="https://fonts.googleapis.com">'
             '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
             '<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet">')


def render(html_body, height=None):
    """Render one self-contained HTML component in an auto-sizing iframe."""
    body = (FONT_LINK + f'<style>{BASE_CSS}</style><div class="rjm">{html_body}</div>'
            f'<script>{BASE_JS}</script>')
    components.html(body, height=height or 420, scrolling=False)


def inject_parent_fx():
    """One-time parent-page effects: scroll progress, cursor spotlight, click bursts."""
    components.html(f"<script>{PARENT_FX}</script>", height=0)
