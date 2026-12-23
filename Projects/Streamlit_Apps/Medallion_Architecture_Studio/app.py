"""Medallion Architecture Studio - a visual designer for data pipelines.

Layers are free-form (Bronze/Silver/Gold is only the default template): draw
them, name them, connect them, then run the flow. An AI assistant on the
right proposes changes from plain language; every change is approved before
the canvas updates.

Layout: custom icon rail (projects / save / load / run / export / help), custom
topbar, designer canvas and the Genie-style AI drawer - no native widgets.
"""
import html
import io
import json
import time

import streamlit as st

import ai as ai_mod
import design as dz
import exec_engine
from store import ProjectStore
from ui import designer, shell, theme

st.set_page_config(page_title="Medallion Architecture Studio", page_icon="\u2699", layout="wide")

DEFAULTS = {
    "design": None, "pid": None, "messages": [], "applied": [],
    "use_ai": True, "model": "llama-3.3-70b",
    "run_states": {}, "run_note": "", "designer_last_sync": None, "panel_last_sync": None,
    "new_project": "", "shell_last_sync": None,
    "app_mode": "design", "rail_action": None, "rail_flash": None, "ai_open": True,
}
for k, v in DEFAULTS.items():
    st.session_state.setdefault(k, v)


def sget(key, default=None):
    return st.session_state.get(key, default)


# rail callbacks run actions directly; the rerun that follows flashes the toast
if sget("rail_flash"):
    st.toast(sget("rail_flash"))
    st.session_state.rail_flash = None


@st.cache_resource
def _store():
    return ProjectStore()


@st.cache_resource
def _client(model):
    return ai_mod.ChatClient(model)


# --------------------------------------------------------------------- design lifecycle

if sget("design") is None:
    st.session_state.design = dz.new_design("Coffee pipeline", "medallion")
design = st.session_state.design


def fresh_design(name, template):
    st.session_state.design = dz.new_design(name, template)
    st.session_state.run_states = {}
    st.session_state.run_note = ""
    st.session_state.designer_last_sync = None


# --------------------------------------------------------------------- sync: canvas -> state

def handle_designer_sync():
    raw = sget("designer_sync_in")
    sync = designer.parse_sync(raw)
    if sync is None or raw == sget("designer_last_sync"):
        return
    st.session_state.designer_last_sync = raw
    warn = dz.sync_from_canvas(st.session_state.design, sync)
    # the canvas already shows this change - do not remount the iframe
    st.session_state.designer_from_canvas = True
    if warn:
        st.session_state.messages.append({"role": "sys", "text": warn, "ts": time.time()})


def handle_shell_sync():
    """Events from the custom shell: sidebar actions + file uploads sent by
    the designer canvas (both write into the .st-key-shell_sync anchor)."""
    raw = sget("shell_sync_in")
    if not raw or raw == sget("shell_last_sync"):
        return
    st.session_state.shell_last_sync = raw
    try:
        evt = json.loads(raw)
    except Exception:
        return
    if not isinstance(evt, dict):
        return
    d = st.session_state.design
    kind = evt.get("t")
    if kind == "upload":
        node = next((n for n in d["nodes"] if n["id"] == evt.get("node")), None)
        if node:
            name = str(evt.get("name") or "file")
            path = _store().save_upload(node["id"], name, str(evt.get("content") or ""))
            if evt.get("step"):
                for s in node.get("steps") or []:
                    if s["id"] == evt.get("step"):
                        s.setdefault("config", {})["file"] = path
                        break
            else:
                node.setdefault("config", {})["sourceName"] = name
                node.setdefault("config", {})["sourceFile"] = path
            d["rev"] = int(d.get("rev") or 0) + 1
            st.session_state.designer_from_canvas = True
            st.session_state.messages.append({"role": "sys", "text": "attached " + name + " to " + node["name"],
                                              "ts": time.time()})
        return
    run_shell_action(kind)


def apply_shell_action(kind):
    """Mutating core of every shell action. Returns a short status string that
    the rail callbacks surface as a toast. Safe inside on_click callbacks:
    no st.rerun here - the rerun a button click triggers re-renders the result."""
    d = st.session_state.design
    if kind == "new":
        fresh_design("Untitled pipeline", "medallion")
        st.session_state.pid = None
        return "New pipeline created"
    if kind == "save":
        store = _store()
        pid = sget("pid") or store.create_project(d["name"])
        ok = store.save_snapshot(pid, d)
        st.session_state.pid = pid
        st.session_state.messages.append({"role": "sys", "text": "saved" if ok else "saved locally (volume offline)",
                                          "ts": time.time()})
        return "Project saved"
    if kind == "load":
        store = _store()
        names = [n for n in store.list_projects() if n != sget("pid")]
        if not names:
            st.session_state.messages.append({"role": "sys", "text": "no other saved project", "ts": time.time()})
            return "Nothing to load yet - save a project first"
        snap = store.load_snapshot(names[0])
        if snap:
            st.session_state.design = snap
            st.session_state.pid = names[0]
            st.session_state.run_states = {}
            st.session_state.run_note = ""
            st.session_state.designer_last_sync = None
            return "Loaded " + names[0]
        return "Could not load project"
    if kind == "run":
        t0 = time.time()

        def _loader(p):
            try:
                return _store().read_upload(p)
            except Exception:
                return None

        states = exec_engine.run_design(d, loader=_loader)
        done = sum(1 for s in states.values() if s["state"] == "done")
        errs = sum(1 for s in states.values() if s["state"] == "error")
        rej = sum(s.get("rejected", 0) for s in states.values())
        st.session_state.run_note = (str(done) + " nodes done" + (", " + str(errs) + " failed" if errs else "") +
                                     ", " + str(rej) + " rows quarantined" + " \u00b7 " +
                                     "%.1fs" % (time.time() - t0))
        st.session_state.run_states = states
        return "Run finished - " + st.session_state.run_note
    if kind == "export":
        data = json.dumps(dz.snapshot_payload(d, sget("run_states", {})), indent=2)
        path = _store().save_upload("export", (sget("pid") or d["name"]) + ".json", data)
        st.session_state.messages.append({"role": "sys", "text": "exported to " + str(path), "ts": time.time()})
        return "JSON exported"
    if kind == "help":
        st.session_state.messages.append({"role": "sys", "text":
            "draw layers and nodes on the canvas - click a node to go inside it and add sub-steps; "
            "drop files on landing/raw steps; ask the AI panel for changes and approve them", "ts": time.time()})
        return "Help sent to the assistant"
    return ""


def run_shell_action(kind):
    """Dispatch used by the shell anchor (iframe events): apply + rerun."""
    apply_shell_action(kind)
    st.rerun()


def use_mode_panel(d):
    """Use mode: attach the files this pipeline needs, then run the setup."""
    need = [n for n in d["nodes"] if n.get("purpose") in ("landing", "raw", "raw_trusted")]
    st.markdown('<div class="usehead"><b>Use mode</b>'
                '<span>attach the required files, then run the setup</span></div>',
                unsafe_allow_html=True)
    missing = []
    for n in need:
        cfg = n.get("config") or {}
        attached = cfg.get("sourceFile") or cfg.get("file")
        if not attached:
            missing.append(n["name"])
        with st.container(key="usenode_" + n["id"]):
            if attached:
                st.markdown("**" + n["name"] + "**  \nattached: " +
                            str(cfg.get("sourceName") or "file"))
            else:
                st.markdown("**" + n["name"] + "**  \nwaiting for a file")
            up = st.file_uploader("Attach file for " + n["name"],
                                  type=["csv", "json", "txt", "ndjson", "xlsx", "xls"],
                                  key="up_" + n["id"])
            if up is not None and up.name != (cfg.get("sourceName") or ""):
                data = up.getvalue()[:2_000_000]
                if str((cfg.get("source_format") or "csv")).lower() == "excel" or \
                        up.name.lower().endswith((".xlsx", ".xls")):
                    import pandas as pd
                    text = pd.read_excel(io.BytesIO(data)).to_csv(index=False)
                    csv_name = up.name.rsplit(".", 1)[0] + ".csv"
                    path = _store().save_upload(n["id"], csv_name, text)
                    n.setdefault("config", {})["source_format"] = "csv"
                    n["config"]["sourceName"] = csv_name
                else:
                    path = _store().save_upload(n["id"], up.name, data.decode("utf-8", errors="replace"))
                    n.setdefault("config", {})["sourceName"] = up.name
                n["config"]["sourceFile"] = path
                d["rev"] = int(d.get("rev") or 0) + 1
                st.session_state.messages.append({"role": "sys", "text": "attached " + up.name +
                                                  " to " + n["name"], "ts": time.time()})
                st.rerun()
    with st.container(key="userun"):
        if missing:
            st.markdown('<div class="usewarn">still waiting for files: ' +
                        ", ".join(html.escape(m) for m in missing) +
                        " - nodes without a file will be skipped</div>", unsafe_allow_html=True)
        try:
            go = st.button("Run setup", key="use_run", type="primary",
                           icon=":material/play_arrow:", use_container_width=False)
        except TypeError:
            go = st.button("Run setup", key="use_run", type="primary", use_container_width=False)
        if go:
            run_shell_action("run")
    rs = sget("run_states") or {}
    if rs:
        rows = []
        for n in d["nodes"]:
            s = rs.get(n["id"])
            if s:
                rows.append("<tr><td>" + html.escape(str(n["name"])) + "</td><td>" +
                            html.escape(str(s.get("state", ""))) + "</td><td>" +
                            html.escape(str(s.get("rows", "-"))) + "</td><td>" +
                            html.escape(str(s.get("rejected", 0))) + "</td></tr>")
        if rows:
            st.markdown('<div class="useres"><table><tr><th>node</th><th>state</th><th>rows</th>'
                        '<th>quarantined</th></tr>' + "".join(rows) + "</table></div>",
                        unsafe_allow_html=True)


handle_designer_sync()
handle_shell_sync()
design = st.session_state.design

# --------------------------------------------------------------------- chrome

theme.inject_global_css()
theme.inject_parent_fx()
issues = dz.validate(design)

# zero-native shell: custom icon rail + custom topbar (no Streamlit sidebar,
# no native chip header). Sidebar actions arrive via handle_shell_sync().
shell.render_rail(sget("pid") or "", design["name"], bool(sget("pid")),
                  sget("app_mode", "design"), act=apply_shell_action)
shell.render_topbar(design["name"], len(design["layers"]), len(design["nodes"]),
                    bool(sget("pid")), (sget("model") if sget("use_ai") else "ai off"))

# hidden anchor the rail buttons + designer uploads report into
shell.shell_anchor()

# --------------------------------------------------------------------- main: canvas + AI drawer

if sget("app_mode", "design") == "use":
    use_mode_panel(design)
else:
    designer.designer_canvas(dz.snapshot_payload(st.session_state.design, sget("run_states", {})),
                             height=680, rev=design["rev"])
    designer.render_sync_anchor()
if not sget("messages"):
    st.session_state.messages = [{"role": "assistant", "text":
        "Hi! Describe the pipeline you want and I will propose layers, sub-layers and flows - "
        "you approve, the canvas redraws. Try \u201cadd a Finance layer after Gold with a revenue mart\u201d.",
        "ts": time.time()}]

# right edge strip - collapsed assistant, mirrors the left rail
with st.container(key="ai_strip"):

    def _ai_toggle():
        st.session_state.ai_open = not bool(st.session_state.get("ai_open", True))

    try:
        st.button("assistant", icon=":material/smart_toy:", key="ai_strip_btn",
                  use_container_width=True, on_click=_ai_toggle)
    except TypeError:
        st.button("assistant", key="ai_strip_btn", use_container_width=True, on_click=_ai_toggle)
    st.markdown('<div class="aivert">ASSISTANT</div>', unsafe_allow_html=True)
if not sget("ai_open", True):
    st.markdown('<div class="aiclosedflag"></div>', unsafe_allow_html=True)

# native assistant panel: real st.chat widgets - Enter-to-send is core Streamlit
with st.container(key="ai_panel"):
    st.markdown('<div class="aihead"><span class="aihead_ico">\u2726</span><b>Assistant</b>'
                '<span class="aihead_chip">' + html.escape(str(sget("model") if sget("use_ai") else "ai off")) +
                '</span></div>', unsafe_allow_html=True)
    for m in sget("messages", []):
        if m.get("role") == "user":
            with st.chat_message("user"):
                st.markdown(m.get("text", ""))
        elif m.get("role") == "assistant":
            with st.chat_message("assistant"):
                st.markdown(m.get("text", ""))
                if m.get("actions") and m.get("mid") and m["mid"] not in sget("applied", []):
                    b1, b2 = st.columns(2)
                    if b1.button("Apply changes", key="ap_" + m["mid"], type="primary"):
                        d2 = st.session_state.design
                        dz.add_version(d2, "AI: " + m.get("text", "")[:40])
                        oks, errs = dz.apply_ops(d2, m["actions"])
                        st.session_state.applied.append(m["mid"])
                        st.session_state.messages.append(
                            {"role": "sys", "text": "applied " + str(len(oks)) + " change(s) - canvas updated" +
                             (("; " + "; ".join(errs[:2])) if errs else ""), "ts": time.time()})
                        dz.auto_layout(d2)
                        st.rerun()
                    if b2.button("Discard", key="rj_" + m["mid"]):
                        m["actions"] = None
                        st.session_state.messages.append({"role": "sys", "text": "changes dismissed",
                                                          "ts": time.time()})
                        st.rerun()
        else:
            st.caption(m.get("text", ""))
    prompt = st.chat_input("Describe the pipeline you want...")
    if prompt:
        st.session_state.messages.append({"role": "user", "text": str(prompt)[:500], "ts": time.time()})
        if sget("use_ai"):
            say, actions, err = ai_mod.ask_design(_client(sget("model")), st.session_state.design,
                                                  prompt, dz.PURPOSES)
            st.session_state.messages.append({"role": "assistant", "text": say, "actions": actions,
                                               "mid": "m" + str(int(time.time() * 1000))[-8:], "ts": time.time()})
            if err:
                st.session_state.messages.append({"role": "sys", "text": err, "ts": time.time()})
        else:
            st.session_state.messages.append({"role": "sys", "text": "assistant disabled", "ts": time.time()})
        st.rerun()
