"""Custom application shell for Medallion Architecture Studio.

Replaces the native Streamlit sidebar, native header chips and native buttons
with a single injected HTML/CSS/JS shell (the same technique used by the
canvas and the AI panel): no native Streamlit widget is visible.

Layout
------
#msshell (CSS grid: 60px sidebar | 1fr stage)
|-- #msside   60px icon rail (6 custom buttons, one active)
|-- #msstage  custom topbar + canvas host + footer status strip

Sidebar actions are reported through the hidden shell_sync anchor
(textarea + button, .st-key-shell_sync); app.py polls it on every rerun.
"""
import json

import streamlit as st
from streamlit.components.v1 import components

from ui.icons import icon_svg

SHELL_JS = r"""
(function(){
  /* Sidebar actions are reported to the PARENT document's shell_sync anchor
     using the same native-setter + input + blur + delayed click mechanism as
     the canvas sync (plain value assignment does not reach React state). */
  function report(a){
    /* 1) postMessage first - works even if the iframe is sandboxed;
       theme.py's parent-fx bridge dispatches it into the anchor. */
    try { window.parent.postMessage(JSON.stringify({t:a, n:Date.now(), src:'masshell'}), '*'); } catch(err){}
    /* 2) direct parent-document write (same-origin path) */
    var pd;
    try { pd = window.parent.document; } catch(err){ return; }
    var ta = pd.querySelector('.st-key-shell_sync textarea');
    if(!ta) return;
    var val = JSON.stringify({t:a, n:Date.now()});
    var proto = Object.getPrototypeOf(ta);
    var desc = Object.getOwnPropertyDescriptor(proto, 'value');
    if(desc && desc.set){ desc.set.call(ta, val); } else { ta.value = val; }
    ta.dispatchEvent(new Event('input', {bubbles:true}));
    ta.dispatchEvent(new Event('blur'));
    setTimeout(function(){
      var btn = pd.querySelector('.st-key-shell_sync button');
      if(btn) btn.click();
    }, 80);
  }
  var root = document.getElementById('msshell') || document;
  root.querySelectorAll('#msside .sidebtn').forEach(function(b){
    b.addEventListener('click', function(){ report(b.getAttribute('data-act')); });
  });
})();
"""


def _btn(act, icon, tip, active=False):
    on = ' on' if active else ''
    return (f'<button class="sidebtn{on}" data-act="{act}" title="{tip}">'
            f'{icon_svg(icon, "#46587a")}</button>')


def sidebar_shell(pid: str, project_name: str, saved: bool, active: str) -> str:
    """60px icon rail: new, save, load, run, export, help."""
    dot = 'saved' if saved else 'draft'
    return f"""
<aside id="msside">
  <div class="sidebrand">{icon_svg('gem', '#ffffff')}</div>
  {_btn('new', 'plus', 'New project', active == 'new')}
  {_btn('save', 'save', 'Save to Unity Catalog volume', active == 'save')}
  {_btn('load', 'history', 'Load a saved project', active == 'load')}
  {_btn('run', 'play', 'Run this design (coffee sample)', active == 'run')}
  {_btn('export', 'download', 'Export design JSON', active == 'export')}
  {_btn('help', 'info', 'About this studio', active == 'help')}
  <div class="sidefoot">
    <span class="sidedot {dot}" title="{dot}"></span>
    <span class="sidepid" title="{pid}">{pid[:6]}</span>
  </div>
</aside>"""


def topbar_shell(project_name: str, n_layers: int, n_nodes: int, saved: bool,
                 model: str = "llama-3.3-70b") -> str:
    """Custom topbar: project title, meta chips, model badge."""
    state = 'saved' if saved else 'draft'
    return f"""
<header id="mstop">
  <div class="msid">
    <span class="mslogo">{icon_svg('layers', '#ffffff')}</span>
    <div class="mstitle"><b>{project_name}</b>
      <small>medallion architecture studio</small></div>
  </div>
  <div class="msmeta">
    <span class="chip">{n_layers} layers</span>
    <span class="chip">{n_nodes} nodes</span>
    <span class="chip st {state}">{state}</span>
  </div>
  <span class="chip model" title="Unity Gateway model used by the AI panel">{model}</span>
</header>"""


def footer_shell(note: str) -> str:
    return f'<div id="msfoot"><span>{note}</span></div>'


def render_shell(pid, project_name, n_layers, n_nodes, saved, active, note,
                 canvas_host):
    """Inject the custom shell. canvas_host is already-rendered canvas HTML
    (the designer iframe) embedded in the stage column."""
    css = """
<style>
#msshell{ display:grid; grid-template-columns:60px 1fr; gap:0; min-height:640px;
  border:1px solid var(--line2); border-radius:18px; overflow:hidden;
  background:var(--surface); box-shadow:var(--sh2); }
#msside{ background:#2b2620; display:flex; flex-direction:column; align-items:center;
  padding:10px 0; gap:4px; }
.sidebrand{ width:36px; height:36px; border-radius:10px; background:#8a7350;
  display:flex; align-items:center; justify-content:center; margin-bottom:10px; }
.sidebrand svg{ width:18px; height:18px; }
.sidebtn{ width:38px; height:38px; border-radius:10px; border:none; background:transparent;
  color:#c9bfae; cursor:pointer; display:flex; align-items:center; justify-content:center;
  transition:background .2s, color .2s, transform .2s; }
.sidebtn svg{ width:17px; height:17px; }
.sidebtn:hover{ background:rgba(255,255,255,.12); color:#fff; transform:translateY(-1px); }
.sidebtn.on{ background:#8a7350; color:#fff; }
.sidefoot{ margin-top:auto; display:flex; flex-direction:column; align-items:center; gap:4px; }
.sidedot{ width:8px; height:8px; border-radius:50%; }
.sidedot.saved{ background:#7fa870; } .sidedot.draft{ background:#d9a44a; }
.sidepid{ font-size:9px; font-weight:700; color:#9c917f; letter-spacing:.05em; }
#msstage{ display:flex; flex-direction:column; min-width:0; background:#f6f1e8; }
#mstop{ display:flex; align-items:center; gap:14px; padding:12px 18px;
  border-bottom:1px solid var(--line2); background:var(--surface); }
.msid{ display:flex; align-items:center; gap:10px; flex:1; min-width:0; }
.mslogo{ width:32px; height:32px; border-radius:9px; background:#7a5c38;
  display:flex; align-items:center; justify-content:center; flex:none; }
.mslogo svg{ width:16px; height:16px; }
.mstitle{ display:flex; flex-direction:column; min-width:0; }
.mstitle b{ font-size:15px; font-weight:800; letter-spacing:-.02em; white-space:nowrap;
  overflow:hidden; text-overflow:ellipsis; }
.mstitle small{ font-size:10px; font-weight:700; color:#9c917f; letter-spacing:.08em;
  text-transform:uppercase; }
.msmeta{ display:flex; gap:6px; }
.chip{ font-size:11px; font-weight:700; color:#5a4c3a; background:#efe6d6;
  border-radius:999px; padding:4px 11px; white-space:nowrap; }
.chip.st.saved{ background:#e2eed9; color:#4a6b3a; }
.chip.st.draft{ background:#f6e8cd; color:#8a6520; }
.chip.model{ background:#2b2620; color:#e8ddc9; }
#msfoot{ padding:8px 18px; font-size:11px; font-weight:600; color:#9c917f;
  border-top:1px solid var(--line2); background:var(--surface); }
#mscanvas{ flex:1; padding:12px 14px; min-height:0; }
#msshell .st-key-shell_sync{ display:none; }
</style>"""
    side = sidebar_shell(pid, project_name, saved, active)
    top = topbar_shell(project_name, n_layers, n_nodes, saved)
    foot = footer_shell(note)
    doc = ("<!doctype html><html><head><meta charset='utf-8'>"
           f"<style>{css}</style></head><body>"
           f"<div id='msshell'>{side}<div id='msstage'>{top}"
           f"<div id='mscanvas'>{canvas_host}</div>{foot}</div></div>"
           f"<script>try{{{SHELL_JS}}}catch(err){{console.error(err)}}</script>"
           "</body></html>")
    try:
        return st.iframe(doc, height=760, alt="Medallion studio shell")
    except (AttributeError, TypeError):
        try:
            return components.html(doc, height=760, scrolling=False)
        except (AttributeError, RuntimeError, NotImplementedError):
            st.iframe(doc, height=760, alt="Medallion studio shell")
            return None


RAIL_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:ital,wght@0,200..800;1,200..800&display=swap');
html,body{ margin:0; padding:0; height:100%; background:#ffffff; overflow:hidden; }
#msside{ height:100%; display:flex; flex-direction:column; align-items:center; padding:10px 0; gap:4px;
  border-right:1px solid #e4e9f0; font-family:'Plus Jakarta Sans',system-ui,sans-serif; }
.sidebrand{ width:36px; height:36px; border-radius:10px; background:linear-gradient(135deg,#313e52,#0d9488);
  display:flex; align-items:center; justify-content:center; margin-bottom:10px; flex:none; }
.sidebrand svg{ width:18px; height:18px; }
.sidebtn{ width:38px; height:38px; border-radius:10px; border:none; background:transparent;
  color:#46587a; cursor:pointer; display:flex; align-items:center; justify-content:center;
  transition:background .2s, transform .2s; }
.sidebtn svg{ width:17px; height:17px; }
.sidebtn:hover{ background:#eef2f8; transform:translateY(-1px); }
.sidebtn:hover svg{ stroke:#1c2530; }
.sidebtn.on{ background:#313e52; }
.sidebtn.on svg{ stroke:#fff; }
.sidefoot{ margin-top:auto; display:flex; flex-direction:column; align-items:center; gap:4px; }
.sidedot{ width:8px; height:8px; border-radius:50%; }
.sidedot.saved{ background:#7fa870; } .sidedot.draft{ background:#d9a44a; }
.sidepid{ font-size:9px; font-weight:700; color:#8a93a3; letter-spacing:.05em; }
"""

TOP_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:ital,wght@0,200..800;1,200..800&display=swap');
html,body{ margin:0; padding:0; background:#ffffff; overflow:hidden; }
#mstop{ display:flex; align-items:center; gap:14px; padding:12px 18px;
  font-family:'Plus Jakarta Sans',system-ui,sans-serif; background:#ffffff; }
.msid{ display:flex; align-items:center; gap:10px; flex:1; min-width:0; }
.mslogo{ width:32px; height:32px; border-radius:9px; background:linear-gradient(135deg,#313e52,#46587a 55%,#0d9488);
  display:flex; align-items:center; justify-content:center; flex:none; }
.mslogo svg{ width:16px; height:16px; }
.mstitle{ display:flex; flex-direction:column; min-width:0; }
.mstitle b{ font-size:15.5px; font-weight:800; letter-spacing:-.02em; white-space:nowrap;
  overflow:hidden; text-overflow:ellipsis; color:#1c2530; }
.mstitle small{ font-size:9.5px; font-weight:700; color:#8a93a3; letter-spacing:.08em;
  text-transform:uppercase; }
.msmeta{ display:flex; gap:6px; }
.chip{ font-size:11.5px; font-weight:700; color:#46587a; background:#f1f4f8;
  border-radius:999px; padding:5px 12px; white-space:nowrap; }
.chip.st.saved{ background:#e3f2e7; color:#2e7d43; }
.chip.st.draft{ background:#fdf0dc; color:#a06a12; }
.chip.model{ background:#313e52; color:#e8edf4; }
"""


def _inject(doc: str, height: int, alt: str):
    """Render an iframe doc with the app-wide fallback chain."""
    try:
        return st.iframe(doc, height=height, alt=alt)
    except (AttributeError, TypeError):
        try:
            return components.html(doc, height=height, scrolling=False)
        except (AttributeError, RuntimeError, NotImplementedError):
            st.iframe(doc, height=height, alt=alt)
            return None


RAIL_ACTIONS = [
    ("new", "New pipeline", "add"),
    ("save", "Save project", "save"),
    ("load", "Load project", "history"),
    ("run", "Run pipeline", "play_arrow"),
    ("export", "Export JSON", "download"),
    ("help", "Help", "info"),
]


def _rail_logo():
    st.markdown('<div class="rlgo"><span></span></div>', unsafe_allow_html=True)


def _rail_button(label, icon, key, on_click):
    try:
        return st.button(label, icon=":material/" + icon + ":", key=key,
                         use_container_width=True, on_click=on_click)
    except TypeError:                      # older Streamlit without material icons
        return st.button(label, key=key, use_container_width=True, on_click=on_click)


def render_rail(pid="", project_name="", saved=False, mode="design", act=None):
    """Assistant-style rail. Buttons run their action DIRECTLY inside the
    on_click callback (callbacks fire before the rerun), and the action's
    status surfaces as a toast - a click can never look dead. One persistent
    container + a .msflag marker let theme.css slide 58px -> 232px smoothly."""
    st.session_state.setdefault("rail_open", False)
    open_ = bool(st.session_state.rail_open)

    def _toggle():
        st.session_state.rail_open = not bool(st.session_state.get("rail_open"))

    def _mode():
        st.session_state.app_mode = "use" if st.session_state.get("app_mode", "design") == "design" else "design"

    def _act(a):
        def go():
            st.session_state.rail_flash = act(a) if act else ""
        return go

    with st.container(key="msrail"):
        _rail_logo()
        _rail_button("Expand" if not open_ else "Collapse",
                     "chevron_right" if not open_ else "chevron_left", "rail_toggle", _toggle)
        if open_:
            st.markdown('<div class="msflag"></div>', unsafe_allow_html=True)
            st.markdown('<div class="rltitle"><b>Medallion Studio</b><span>workspace actions</span></div>',
                        unsafe_allow_html=True)
        for a, label, icon in RAIL_ACTIONS:
            _rail_button(label, icon, "rail_" + a, _act(a))
        _rail_button("Use mode" if mode == "design" else "Design mode",
                     "upload_file" if mode == "design" else "edit", "rail_mode", _mode)


def render_topbar(project_name, n_layers, n_nodes, saved, model="llama-3.3-70b"):
    """Custom topbar strip (replaces the native st.markdown chips header)."""
    doc = ("<!doctype html><html><head><meta charset='utf-8'>"
           f"<style>{TOP_CSS}</style></head><body>"
           f"{topbar_shell(project_name, n_layers, n_nodes, saved, model)}"
           "</body></html>")
    try:
        with st.container(key="mstop"):
            _inject(doc, 68, "studio topbar")
    except TypeError:
        _inject(doc, 68, "studio topbar")


def shell_anchor() -> None:
    """Hidden textarea + button the shell writes into (keyed: .st-key-shell_sync)."""
    try:
        box = st.container(key="shell_sync")
    except TypeError:
        box = st.container()
    with box:
        st.text_area("shell sync", key="shell_sync_in", height=68, label_visibility="collapsed")
        st.button("shell sync", key="shell_sync_btn")


def parse_shell_action(raw: str):
    """Parse the shell anchor payload -> action string or None."""
    try:
        data = json.loads(raw or "")
        if isinstance(data, dict) and isinstance(data.get("t"), str):
            return data["t"]
    except Exception:
        pass
    return None
