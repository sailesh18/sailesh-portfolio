"""The right-hand AI assistant panel - Genie-Code style.

A single components.html iframe: full-height column with a message history
(user bubbles, assistant replies, action cards), a model chip in the header and
an input box pinned to the bottom. Panel events sync back through the same
hidden-textarea mechanism as the canvas:
    {t: 'msg',  text}            user typed a message
    {t: 'apply', mid}            user approved the action card of message `mid`
    {t: 'reject', mid}           user dismissed the action card of message `mid`
The app reacts by rerunning; the canvas reflects applied changes on the next
rebuild because the design document (and only that) drives it.
"""
import json
import streamlit as st
import streamlit.components.v1 as components

from .icons import icon_svg
from .theme import BASE_CSS

VIEW_CSS = """
#apanel{ display:flex; height:100vh; background:var(--bg); overflow:hidden; }
#rail{ flex:none; width:46px; background:var(--ink); display:flex; flex-direction:column; align-items:center;
  padding:10px 0 12px; gap:10px; }
#rail .rbtn{ width:32px; height:32px; border-radius:10px; border:0; background:rgba(255,253,248,.14);
  color:#ffffff; cursor:pointer; display:flex; align-items:center; justify-content:center; transition:all .25s; }
#rail .rbtn:hover{ background:rgba(255,253,248,.3); transform:translateY(-1px); }
#rail .rbtn:active{ transform:scale(.92); }
#rail .rbtn svg{ width:15px; height:15px; }
#rail .rtag{ writing-mode:vertical-rl; transform:rotate(180deg); font-size:9.5px; font-weight:800;
  letter-spacing:.16em; color:rgba(255,253,248,.7); margin:auto 0; user-select:none; }
#apmain{ flex:1; min-width:0; display:flex; flex-direction:column; }
#aphead{ display:flex; align-items:center; gap:8px; padding:10px 12px; border-bottom:1px solid var(--line);
  background:var(--surface); flex:none; }
#aphead .ai{ width:26px; height:26px; border-radius:9px; background:var(--ink); display:flex;
  align-items:center; justify-content:center; flex:none; }
#aphead .ai svg{ width:14px; height:14px; }
#aphead b{ font-size:12.5px; font-weight:800; letter-spacing:-.01em; }
#aphead .mchip{ margin-left:auto; font-size:9.5px; font-weight:750; color:var(--teal-ink); background:var(--teal-bg);
  border:1px solid #bfe3de; padding:2px 8px; border-radius:999px; white-space:nowrap; }
#aplog{ flex:1; overflow-y:auto; padding:12px 11px 6px; display:flex; flex-direction:column; gap:9px;
  scrollbar-width:thin; }
#aplog::-webkit-scrollbar{ width:5px; }
#aplog::-webkit-scrollbar-thumb{ background:var(--line2); border-radius:99px; }
.msg{ max-width:90%; animation:rise .4s var(--ease) both; }
.msg.u{ align-self:flex-end; }
.msg.a{ align-self:flex-start; display:flex; gap:7px; }
.msg .av{ flex:none; width:24px; height:24px; border-radius:8px; background:var(--ink); color:#fff;
  display:flex; align-items:center; justify-content:center; }
.msg .av svg{ width:12px; height:12px; }
.msg .txt{ padding:8px 11px; border-radius:13px; font-size:12px; line-height:1.5; white-space:pre-wrap; }
.msg.u .txt{ background:var(--ink); color:#ffffff; border-bottom-right-radius:4px; }
.msg.a .txt{ background:var(--surface); border:1px solid var(--line); box-shadow:var(--sh);
  border-bottom-left-radius:4px; }
.msg.sys{ align-self:center; font-size:10px; color:var(--muted); font-weight:650;
  background:var(--surface2); border-radius:999px; padding:3px 11px; }
/* action card */
.acard{ align-self:stretch; border:1px solid var(--line2); border-radius:13px; background:var(--surface);
  box-shadow:var(--sh); overflow:hidden; animation:rise .45s var(--ease) both; }
.acard .achead{ display:flex; align-items:center; gap:7px; padding:7px 11px; font-size:10.5px; font-weight:800;
  color:var(--teal-ink); background:var(--teal-bg); border-bottom:1px solid #bfe3de; }
.acard .achead .dot{ width:6px; height:6px; border-radius:50%; background:var(--teal); animation:dotp 1.6s ease-in-out infinite; }
@keyframes dotp{ 50%{ opacity:.35 } }
.acard .aops{ padding:7px 10px; display:flex; flex-direction:column; gap:4px; }
.aop{ display:flex; gap:7px; align-items:flex-start; padding:6px 8px; border-radius:9px;
  background:var(--surface2); border:1px solid var(--line); }
.aop .otag{ flex:none; font-size:9px; font-weight:800; letter-spacing:.03em; padding:2px 6px; border-radius:6px;
  background:var(--ink); color:#ffffff; margin-top:1px; }
.aop .otag.destructive{ background:var(--neg); }
.aop .obody{ font-size:11px; line-height:1.4; color:var(--text); }
.acard .abtns{ display:flex; gap:6px; padding:0 10px 9px; }
.acard .abtns button{ flex:1; height:29px; border-radius:8px; border:1px solid var(--line2); background:#fff;
  font-family:var(--ui); font-size:11px; font-weight:750; cursor:pointer; transition:all .2s; }
.acard .abtns button.apply{ background:var(--teal); border-color:var(--teal); color:#fff; }
.acard .abtns button.apply:hover{ background:var(--teal-ink); transform:translateY(-1px); }
.acard .abtns button.no:hover{ border-color:var(--neg); color:var(--neg); transform:translateY(-1px); }
.acard.applied .abtns{ display:none; }
.acard.applied{ opacity:.75; }
.acard .done{ display:none; padding:6px 11px 9px; font-size:10.5px; font-weight:750; color:var(--teal-ink); }
.acard.applied .done{ display:block; }
/* input */
#apfoot{ border-top:1px solid var(--line); background:var(--surface); padding:9px 10px 7px; flex:none; }
#apin{ display:flex; gap:6px; align-items:flex-end; }
#apin textarea{ flex:1; resize:none; border:1px solid var(--line2); border-radius:12px; background:#fff;
  font-family:var(--ui); font-size:12px; line-height:1.5; padding:8px 10px; min-height:36px; max-height:110px;
  color:var(--text); outline:none; transition:border-color .2s, box-shadow .2s; }
#apin textarea:focus{ border-color:var(--ink2); box-shadow:0 0 0 3px rgba(122,92,62,.12); }
#apsend{ flex:none; width:36px; height:36px; border-radius:12px; border:0; background:var(--ink); color:#fff;
  cursor:pointer; display:flex; align-items:center; justify-content:center;
  transition:transform .25s var(--spring), background .2s; }
#apsend svg{ width:14px; height:14px; }
#apsend:hover{ transform:translateY(-2px) scale(1.04); background:var(--ink2); }
#apsend:active{ transform:scale(.94); }
#aphint{ font-size:9.5px; color:var(--muted); text-align:center; padding:5px 2px 0; font-weight:600; }
"""

PANEL_JS = r"""
(function(){
  const log = document.getElementById('aplog');
  const ta = document.getElementById('apta');
  const send = document.getElementById('apsend');

  function sync(payload){
    try {
      const P = window.parent, D = P.document;
      const box = D.querySelector('.st-key-ai_sync textarea');
      if (box){
        const set = Object.getOwnPropertyDescriptor(P.HTMLTextAreaElement.prototype, 'value').set;
        box.focus({preventScroll: true});
        set.call(box, JSON.stringify(payload));
        box.dispatchEvent(new Event('input', {bubbles: true}));
        box.blur();
        const btn = D.querySelector('.st-key-ai_sync button');
        if (btn) setTimeout(function(){ btn.click(); }, 80);
      }
    } catch(err){ console.warn('panel sync failed', err); }
  }
  /* drawer open/close - toggles the class on the fixed container in the parent page
     and persists the state so Streamlit reruns keep it */
  document.getElementById('railtoggle').addEventListener('click', function(){
    try {
      const P = window.parent;
      P.__mas_ai_closed = !P.__mas_ai_closed;
      const d = P.document.querySelector('.st-key-ai_drawer');
      if (d) d.classList.toggle('closed', !!P.__mas_ai_closed);
    } catch(err){}
  });
  function sendMsg(){
    const t = ta.value.trim();
    if (!t) return;
    ta.value = ''; ta.style.height = 'auto';
    sync({ t: 'msg', text: t.slice(0, 500) });
  }
  ta.addEventListener('input', function(){
    ta.style.height = 'auto';
    ta.style.height = Math.min(110, ta.scrollHeight) + 'px';
  });
  ta.addEventListener('keydown', function(ev){
    if (ev.key === 'Enter' && !ev.shiftKey){ ev.preventDefault(); sendMsg(); }
  });
  send.addEventListener('click', sendMsg);
  document.querySelectorAll('.acard').forEach(function(card){
    const mid = card.getAttribute('data-mid');
    const ap = card.querySelector('.btn-apply'), no = card.querySelector('.btn-no');
    if (ap) ap.addEventListener('click', function(){ sync({ t: 'apply', mid: mid }); });
    if (no) no.addEventListener('click', function(){ sync({ t: 'reject', mid: mid }); });
  });
  /* keep pinned to the latest message */
  if (log) log.scrollTop = log.scrollHeight;
})();
"""


def _esc(s):
    return (str(s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;").replace("'", "&#39;"))


def _op_tag(op):
    """Short tag + one-line human description for an action card row."""
    k = op.get("op", "?")
    name = op.get("name") or op.get("node") or op.get("layer") or ""
    destructive = k.startswith("remove")
    label = {"add_layer": "layer+", "remove_layer": "layer\u2212", "rename_layer": "layer",
             "add_node": "node+", "remove_node": "node\u2212", "rename_node": "node",
             "configure_node": "config", "move_node": "move", "connect": "wire",
             "disconnect": "unwire", "reorder_layer": "order"}.get(k, k)
    body = {"add_layer": "Add layer " + _esc(name),
            "remove_layer": "Delete layer " + _esc(name) + " and everything in it",
            "add_node": "Add " + _esc(op.get("kind", "sub")) + " \u201c" + _esc(name) + "\u201d",
            "remove_node": "Delete \u201c" + _esc(name) + "\u201d and its wires",
            "connect": "Connect \u201c" + _esc(op.get("from")) + "\u201d \u2192 \u201c" + _esc(op.get("to")) + "\u201d",
            "configure_node": "Re-purpose \u201c" + _esc(name) + "\u201d to " + _esc(op.get("purpose", ""))
            }.get(k, _esc(json.dumps(op)[:90]))
    return label, body, destructive


def _messages_html(messages, applied):
    h = []
    for m in messages:
        if m.get("role") == "user":
            h.append('<div class="msg u"><div class="txt">' + _esc(m.get("text", "")) + "</div></div>")
        elif m.get("role") == "sys":
            h.append('<div class="msg sys">' + _esc(m.get("text", "")) + "</div>")
        else:
            h.append('<div class="msg a"><span class="av">' + icon_svg("bot", "#ffffff") +
                     '</span><div class="txt">' + _esc(m.get("text", "")) + "</div></div>")
        acts = m.get("actions")
        if acts:
            mid = m.get("mid") or m.get("ts")
            rows = ""
            for op in acts:
                tag, body, destructive = _op_tag(op)
                rows += ('<div class="aop"><span class="otag' + (" destructive" if destructive else "") +
                         '">' + _esc(tag) + '</span><div class="obody">' + body + "</div></div>")
            done = mid in applied
            h.append('<div class="acard' + (" applied" if done else "") + '" data-mid="' + _esc(mid) + '">' +
                     '<div class="achead"><span class="dot"></span>Proposed changes \u00b7 approve to draw them on the canvas</div>' +
                     '<div class="aops">' + rows + "</div>" +
                     '<div class="abtns"><button class="apply">\u2713 Apply</button><button class="no">\u2715 No</button></div>' +
                     '<div class="done">\u2713 Applied \u2014 the canvas updated.</div></div>')
    return "".join(h)


def ai_panel(messages, applied_ids, model_label, height=680, busy=False):
    """Render the chat panel; cached per session and rebuilt when messages change."""
    sig = (len(messages), messages[-1].get("mid") if messages else "",
           tuple(sorted(applied_ids)), model_label, bool(busy))
    doc = st.session_state.get("ai_panel_doc")
    if doc is None or st.session_state.get("ai_panel_sig") != sig:
        head = ('<div id="aphead"><span class="ai">' + icon_svg("sparkles", "#ffffff") +
                '</span><b>Assistant</b><span class="mchip">' + _esc(model_label) + "</span></div>")
        body_log = '<div id="aplog">' + _messages_html(messages, applied_ids)
        if busy:
            body_log += ('<div class="msg a"><span class="av">' + icon_svg("bot", "#ffffff") +
                         '</span><div class="txt">thinking\u2026</div></div>')
        body_log += "</div>"
        foot = ('<div id="apfoot"><div id="apin"><textarea id="apta" rows="1" ' +
                'placeholder="Describe the pipeline you want\u2026"></textarea>' +
                '<button id="apsend" title="Send">' + icon_svg("send", "#ffffff") + "</button></div>" +
                '<div id="aphint">Enter to send \u00b7 every change needs your approval</div></div>')
        rail = ('<div id="rail"><button class="rbtn" id="railtoggle" title="Show or hide the assistant">' +
                icon_svg("bot", "#ffffff") + '</button>' +
                '<div class="rtag">ASSISTANT</div></div>')
        doc = ("<!doctype html><html><head><meta charset='utf-8'><style>" + BASE_CSS + VIEW_CSS +
               "</style></head><body><div id=\"apanel\">" + rail +
               '<div id="apmain">' + head + body_log + foot + "</div></div>" +
               "<script>" + PANEL_JS + "</script></body></html>")
        st.session_state.ai_panel_doc = doc
        st.session_state.ai_panel_sig = sig
    try:
        return st.iframe(doc, height=height, alt="AI assistant panel")
    except (AttributeError, TypeError):
        try:
            return components.html(doc, height=height, scrolling=False)
        except (AttributeError, RuntimeError, NotImplementedError):
            st.iframe(doc, height=height, alt="AI assistant panel")
            return None


def render_sync_anchor():
    """Hidden textarea + button the panel writes into (keyed: .st-key-ai_sync)."""
    try:
        box = st.container(key="ai_sync")
    except TypeError:
        box = st.container()
    with box:
        st.text_area("ai panel sync", key="ai_sync_in", height=68, label_visibility="collapsed")
        st.button("ai panel sync", key="ai_sync_btn")


def parse_sync(raw):
    """Parse the panel payload -> dict with t / text / mid, or None."""
    try:
        data = json.loads(raw or "")
        if isinstance(data, dict) and data.get("t") in ("msg", "apply", "reject"):
            return data
    except Exception:
        pass
    return None
