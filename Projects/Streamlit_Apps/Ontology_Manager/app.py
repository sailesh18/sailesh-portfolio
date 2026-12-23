"""Ontology Manager - visual knowledge-base designer -> topic-routed business agent.

Four tabs:
  Designer    draw the knowledge graph: topic nodes (knowledge levels) and agent-instruction
              nodes, link them into a hierarchy, attach documents to any node. Everything
              persists in the Unity Catalog volume and is embedded as you build.
  Chat        ask the business agent; the router picks a topic, walks down the graph and
              every doc under it is given to the LLM - shown live next to the answer
  Routing lab type a test question and see which branch the router picks and WHY - the
              blend arithmetic, the runner-ups it beat. No LLM answer, just the decision.
  Health      one-click checkup: broken links, orphan docs, missing descriptions and
              embeddings, near-duplicate documents, oversized branches - reported,
              never auto-fixed.

The knowledge base persists in the Unity Catalog volume workspace.default.ontology_store;
embeddings + chat run through Unity Gateway model services with the app's own identity.
"""
import base64
import time
from contextlib import contextmanager

import requests
import streamlit as st

from ontology.embeddings import DatabricksEmbedder
from ontology.llm import CHAT_MODELS, ChatClient
from ontology.parser import ensure_doc_subtopics, parse_file
from ontology.health import scan_kb
from ontology.router import explain_route, route, same_branch
from ontology.store import KBStore
from ui import views
from ui.designer import build_snapshot, designer_canvas, parse_designer_sync, render_sync_anchor
from ui.theme import inject_global_css, inject_parent_fx, inject_sidebar_state, sidebar_label

st.set_page_config(page_title="Ontology Manager", page_icon="🧠", layout="wide")
inject_global_css()
inject_parent_fx()

DEFAULTS = {"embed_model": "qwen3-embedding", "embed_custom": "",
            "chat_model": "llama-3-3-70b", "chat_custom": "", "min_sim": 0.30,
            "max_docs": 8, "grounded": False}
for _k, _v in DEFAULTS.items():
    st.session_state.setdefault(_k, _v)


def sget(key):
    return st.session_state.get(key, DEFAULTS.get(key))


@contextmanager
def group(key, title, expanded=True):
    """Collapsible sidebar group; the keyed container gives it its own icon + setting pill."""
    try:
        box = st.container(key=f"grp_{key}")
    except TypeError:
        box = st.container()
    with box, st.expander(title, expanded=expanded):
        yield


def sidebar_footer(title, detail, ready=True):
    with st.sidebar:
        try:
            box = st.container(key="sb_footer")
        except TypeError:
            box = st.container()
        with box:
            st.markdown(f'<div class="sb-status {"" if ready else "idle"}"><span class="dot"></span>'
                        f'<div><b>{title}</b><small>{detail}</small></div></div>', unsafe_allow_html=True)
            st.button("Reset chat", key="reset",
                      on_click=lambda: st.session_state.update(chat_history=[]), use_container_width=True)


# ------------------------------------------------------------------ knowledge base plumbing
store = KBStore()
store_error = None
kb = None
try:
    _projects = store.list_projects()
except Exception as e:
    _projects, store_error = [{"id": "main", "name": "Main ontology"}], e
_proj_names = {p["id"]: p["name"] for p in _projects}
if st.session_state.get("ontology_id") not in _proj_names:
    st.session_state.ontology_id = _projects[0]["id"]
_ontology = st.session_state.ontology_id


def _clear_kb_caches():
    """Ontology switched: drop the cached graph, chat and designer state."""
    for _k in ("kb", "chat_history", "designer_canvas_doc", "designer_doc_kbrev",
               "designer_snap", "designer_snap_rev", "designer_sync_last", "designer_from_canvas",
               "lab_trace", "health_report", "health_rev"):
        st.session_state.pop(_k, None)
    st.session_state["kb_rev"] = 0


try:
    kb = st.session_state.get("kb")
    if kb is None:
        kb = store.load(_ontology, root_name=_proj_names.get(_ontology))
        st.session_state.kb = kb
except Exception as e:
    store_error = e


@st.cache_resource(show_spinner=False)
def get_embedder(service):
    return DatabricksEmbedder(service)


@st.cache_resource(show_spinner=False)
def get_chat_client(model_key):
    return ChatClient(model_key)


def emb_service():
    return (sget("embed_custom") or "").strip() or sget("embed_model")


embedder = get_embedder(emb_service())


def next_doc_id(kb_):
    kb_["seq"] = int(kb_.get("seq", 0)) + 1
    return f"d_{kb_['seq']}"


def bump_rev():
    st.session_state["kb_rev"] = int(st.session_state.get("kb_rev", 0)) + 1


# ------------------------------------------------------------------ designer mutations
def delete_node(kb_, tid):
    """Remove any node (the General root included): its docs move to the parent topic, or to the
    first sibling root when there is no parent; if it was the last node its docs are removed too."""
    t = kb_["topics"].get(tid)
    if t is None:
        return
    parent = t.get("parent")
    if parent not in kb_["topics"]:
        parent = None
    fallback = None
    if parent is None:
        _others = [k for k in kb_["topics"] if k != tid]
        fallback = _others[0] if _others else None
    target = parent or fallback
    if target:
        for d in kb_["docs"].values():
            if d.get("topic") == tid:
                d["topic"] = target
    else:
        for did in [k for k, d in kb_["docs"].items() if d.get("topic") == tid]:
            kb_["docs"].pop(did, None)
    for other in kb_["topics"].values():
        if other.get("parent") == tid:
            other["parent"] = parent
    kb_["topics"].pop(tid, None)
    kb_.get("layout", {}).pop(tid, None)
    for _g in kb_.get("groups") or []:
        if tid in (_g.get("members") or []):
            _g["members"] = [m for m in _g["members"] if m != tid]
    kb_["groups"] = [g for g in (kb_.get("groups") or []) if g.get("members")]


def break_cycles(kb_):
    """Walk up from every node; anything that walks back into itself is detached to the root."""
    for tid in list(kb_["topics"]):
        seen, cur = set(), tid
        while cur is not None and cur in kb_["topics"] and cur not in seen:
            seen.add(cur)
            cur = kb_["topics"][cur].get("parent")
        if cur is not None and cur == tid:
            kb_["topics"][tid]["parent"] = None


def apply_designer_sync(payload):
    """Apply one canvas sync to the KB. Returns an attach request (node id) when sent."""
    if kb is None:
        return None
    reembed = []
    for nid in payload.get("deleted") or []:
        delete_node(kb, nid)
    for n in payload.get("nodes") or []:
        name = (n.get("name") or "").strip() or "Untitled"
        node = kb["topics"].get(n["id"])
        if node is None:
            node = {"id": n["id"], "name": name, "parent": None,
                    "desc": (n.get("desc") or "")[:500], "embedding": None}
            kb["topics"][n["id"]] = node
        if node.get("name") != name:
            node["name"] = name
            if node.get("kind") != "instructions":
                node["embedding"] = None
        desc = (n.get("desc") or "")[:500]
        if node.get("kind") != "instructions" and desc != (node.get("desc") or ""):
            node["desc"] = desc
            node["embedding"] = None
        if n.get("kind") == "instructions":
            node["kind"] = "instructions"
            node["text"] = (n.get("text") or "")[:6000]
            node["embedding"] = None
        if node.get("embedding") is None and node.get("kind") != "instructions":
            reembed.append(n["id"])
        kb.setdefault("layout", {})[n["id"]] = {"x": n.get("x", 0), "y": n.get("y", 0)}
    for e in payload.get("edges") or []:
        child = kb["topics"].get(e.get("to"))
        if (child is not None and child.get("id") != "t_general"
                and e.get("from") in kb["topics"] and e.get("from") != e.get("to")):
            child["parent"] = e["from"]
    # the canvas sends the FULL edge list: a topic it no longer links loses its parent -
    # this is what makes breaking a link from the canvas stick (otherwise the wire
    # reappears on the next snapshot rebuild)
    _linked = {e.get("to") for e in (payload.get("edges") or [])}
    for n in payload.get("nodes") or []:
        _node = kb["topics"].get(n.get("id"))
        if _node is not None and n.get("id") != "t_general" and n.get("id") not in _linked:
            _node["parent"] = None
    for t in kb["topics"].values():
        p = t.get("parent")
        if p is not None and p not in kb["topics"]:
            t["parent"] = None
    break_cycles(kb)
    # named groups are a visual layer: stored in kb["groups"], never touching parents
    groups = payload.get("groups")
    if isinstance(groups, list):
        _clean = []
        for g in groups:
            if not isinstance(g, dict):
                continue
            _gid = str(g.get("id") or "").strip()[:40]
            _gname = str(g.get("name") or "").strip()[:80]
            if not _gid or not _gname:
                continue
            _mem = [m for m in dict.fromkeys(str(m) for m in (g.get("members") or []))
                    if m in kb["topics"]]
            _clean.append({"id": _gid, "name": _gname,
                           "color": str(g.get("color") or "#8b5cf6")[:24], "members": _mem})
        kb["groups"] = _clean
    elif kb.get("groups") is None:
        kb["groups"] = []
    # related-knowledge links are a SECOND link layer, never parent edges: the canvas
    # sends the FULL relates list, so a topic missing from it loses its related entries
    relates = payload.get("relates")
    if isinstance(relates, list):
        _rel = {}
        for r in relates:
            if not isinstance(r, dict):
                continue
            _rf, _rt = str(r.get("from") or ""), str(r.get("to") or "")
            if _rf in kb["topics"] and _rt in kb["topics"] and _rf != _rt:
                _list = _rel.setdefault(_rf, [])
                if _rt not in _list:
                    _list.append(_rt)
        for tid, t in kb["topics"].items():
            t["related"] = _rel.get(tid, [])
    reembed = [i for i in dict.fromkeys(reembed)
               if kb["topics"].get(i, {}).get("embedding") is None
               and kb["topics"].get(i, {}).get("kind") != "instructions"]
    if reembed:
        try:
            texts = [f"{kb['topics'][i]['name']}\n{kb['topics'][i].get('desc') or ''}" for i in reembed]
            embs = embedder.fit_transform(texts)
            for i, e in zip(reembed, embs):
                kb["topics"][i]["embedding"] = e.tolist()
        except Exception as err:
            st.toast(f"Could not embed the changed nodes: {err}")
    if payload.get("delDoc"):
        kb["docs"].pop(payload["delDoc"], None)
    ed = payload.get("editDoc")
    if isinstance(ed, dict) and ed.get("id") in kb["docs"]:
        doc = kb["docs"][ed["id"]]
        new_title = (ed.get("title") or "").strip()
        new_content = (ed.get("content") or "")[:60000]
        old_title, old_content = doc.get("title") or "", (doc.get("content") or "")[:60000]
        if ed.get("restore"):
            # version restore: bring the snapshot back, drop it from history, and keep
            # the text it replaces so even a restore can be undone
            hist = [h for h in (doc.get("history") or [])
                    if (h.get("content") or "")[:60000] != new_content]
            if old_content.strip() and old_content != new_content:
                hist.insert(0, {"title": old_title, "content": old_content, "ts": time.time()})
            doc["history"] = hist[:10]
            doc["title"], doc["content"] = new_title or old_title, new_content
        elif new_title != old_title or (new_content.strip() and new_content != old_content):
            # an edit snapshots the replaced text as a restorable version
            if old_content.strip() or old_title:
                hist = doc.setdefault("history", [])
                hist.insert(0, {"title": old_title, "content": old_content, "ts": time.time()})
                del hist[10:]
            if new_title:
                doc["title"] = new_title
            if new_content.strip():
                doc["content"] = new_content
        if doc.get("title") != old_title or doc.get("content") != old_content:
            doc["chars"] = len(doc.get("content") or "")
            try:
                embs = embedder.fit_transform([f"{doc['title']}\n{doc['content'][:4000]}"])
                doc["embedding"] = embs[0].tolist()
            except Exception as err:
                st.toast(f"Could not re-embed the document: {err}")
    for f in payload.get("files") or []:
        _fname = f.get("name") or "upload.bin"
        try:
            _data = base64.b64decode(f.get("data") or "")
            try:
                store.save_raw(_fname, _data, _ontology)
            except Exception:
                pass
            _entries = [e for e in parse_file(_fname, _data, None) if (e["content"] or "").strip()]
            if not _entries:
                st.toast(f"Could not extract any text from '{_fname}'")
                continue
            _tid = payload.get("attach")
            if _tid not in kb["topics"]:
                _tid = next(iter(kb["topics"]), None)
                if _tid is None:
                    _tid = "t_general"
                    kb["topics"][_tid] = {"id": _tid, "name": "General", "parent": None,
                                          "desc": "Default root for attached documents", "embedding": None}
            _doc_ids, _doc_texts = [], []
            for e in _entries:
                did = next_doc_id(kb)
                kb["docs"][did] = {"id": did, "title": e["title"], "topic": _tid,
                                   "content": e["content"], "links": e["links"], "source": e["source"],
                                   "chars": len(e["content"]), "embedding": None}
                _doc_ids.append(did)
                _doc_texts.append(f"{e['title']}\n{e['content'][:4000]}")
            _embs = embedder.fit_transform(_doc_texts)
            for i, did in enumerate(_doc_ids):
                kb["docs"][did]["embedding"] = _embs[i].tolist()
            st.toast(f"Attached {len(_doc_ids)} document(s) to '{kb['topics'][_tid]['name']}'")
        except Exception as err:
            st.error(f"Could not index '{_fname}': {err}. If this mentions permissions, grant the app service "
                     "principal access to workspace.default.ontology_store and the embedding model service.")
    # auto-split: a node holding more than 2 documents gets one sub-node per document,
    # so the router walks down to EXACTLY the doc a query needs instead of pasting every
    # sibling into the prompt (and the graph stays readable in both Designer and Chat)
    try:
        _created = ensure_doc_subtopics(kb)
        if _created:
            _texts = [f"{kb['topics'][i]['name']}\n{kb['topics'][i].get('desc') or ''}" for i in _created]
            _embs = embedder.fit_transform(_texts)
            for i, e in zip(_created, _embs):
                kb["topics"][i]["embedding"] = e.tolist()
            st.toast(f"Created {len(_created)} sub-node(s) so each query gets only the doc it needs")
    except Exception as err:
        st.toast(f"Auto-split skipped: {err}")
    try:
        store.save(kb, _ontology)
        bump_rev()
    except Exception as err:
        st.error(f"Could not save the knowledge graph: {err}")
    return None


# (uploads now arrive in-canvas through the designer sync payload - see apply_designer_sync)


# ------------------------------------------------------------------------- sidebar
n_docs = len(kb["docs"]) if kb else 0
n_topics = len(kb["topics"]) if kb else 0
n_links = sum(len(d.get("links") or []) for d in (kb["docs"].values() if kb else []))

_chat_svc = (sget("chat_custom") or "").strip() or CHAT_MODELS.get(sget("chat_model"), {}).get("label", "AI")


def _pill(svc):
    """Short service name for the sidebar setting pill (keeps the group title readable)."""
    s = (svc or "").split(".")[-1]
    if s.startswith("databricks-"):
        s = s[len("databricks-"):]
    return s[:16]


inject_sidebar_state({"embed": _pill(emb_service()), "chat": _pill(_chat_svc)})

with st.sidebar:
    sidebar_label("Ontologies", "layers")
    _pick = st.selectbox("Ontology", list(_proj_names),
                         index=list(_proj_names).index(_ontology),
                         format_func=lambda k: _proj_names[k], key="ontology_pick",
                         label_visibility="collapsed")
    if _pick != _ontology:
        st.session_state.ontology_id = _pick
        _clear_kb_caches()
        st.rerun()
    with group("new", "New ontology", expanded=False):
        _new_name = st.text_input("Ontology name", key="new_ontology_name",
                                  placeholder="e.g. HR Onboarding")
        if st.button("Create ontology", key="create_ontology_btn", use_container_width=True):
            if (_new_name or "").strip():
                try:
                    _p = store.create_project(_new_name.strip())
                    st.session_state.ontology_id = _p["id"]
                    _clear_kb_caches()
                    st.rerun()
                except Exception as err:
                    st.error(f"Could not create the ontology: {err}")
            else:
                st.warning("Give the ontology a name first.")
    st.caption("One agent, many ontologies - it routes only inside the selected graph.")
    sidebar_label("Agent setup", "workflow")

    with group("embed", "Embeddings", expanded=False):
        st.text_input("Custom embedding service (overrides)", key="embed_custom",
                      placeholder="workspace.default.databricks-qwen3-embedding-0-6b")
        st.caption("Routed by Unity Gateway. The app identity needs EXECUTE on the service.")

    with group("chat", "Agent chat", expanded=False):
        st.selectbox("Chat model", list(CHAT_MODELS), key="chat_model",
                     format_func=lambda k: f"{CHAT_MODELS[k]['label']} · {CHAT_MODELS[k]['service']}")
        st.text_input("Custom model service (overrides)", key="chat_custom",
                      placeholder="workspace.default.databricks-llama-70b")
        st.slider("Min topic similarity", 0.10, 0.90, step=0.05, key="min_sim",
                  help="Below this the router falls back to semantic top-k docs.")
        st.slider("Max docs per answer", 1, 15, key="max_docs")
        st.checkbox("Answer only from routed docs", key="grounded")
        st.caption("Queries are matched to a topic; every doc under it in the graph is fed to the agent.")

if store_error:
    sidebar_footer("Knowledge store unreachable", "Grant the app access to the volume", ready=False)
elif n_docs:
    sidebar_footer("Knowledge base ready", f"{n_docs} docs · {n_topics} nodes")
else:
    sidebar_footer("Knowledge base empty", "Build the graph in the Designer tab", ready=False)

views.topbar(n_docs, n_topics, n_links, emb_service().split(".")[-1][:20] or "AI")


def build_messages(kb_, res, history, prompt, grounded):
    parts = []
    for e in res["docs"]:
        d = kb_["docs"].get(e["id"])
        if not d:
            continue
        parts.append(f"[Doc {e['rank']} | {d['title']} | topic: {e['path']}]\n{(d.get('content') or '')[:4000]}")
    instr = [t.get("text") for t in kb_["topics"].values()
             if t.get("kind") == "instructions" and (t.get("text") or "").strip()]
    system = ("You are the business agent for this company. The knowledge documents below were selected by the "
              "company ontology for the user's request; treat them as your operating instructions and company "
              "know-how. Answer using them and cite sources like [Doc 2]. If the documents do not cover the "
              "request, say what is missing instead of inventing policy.")
    if instr:
        system = ("=== AGENT INSTRUCTIONS (designed in the knowledge graph) ===\n\n"
                  + "\n\n---\n\n".join(i.strip()[:6000] for i in instr) + "\n\n" + system)
    if grounded:
        system += (" Answer ONLY from the documents above; if they do not contain the answer, say you cannot "
                   "find it in the knowledge base.")
    messages = [{"role": "system", "content": system + "\n\n=== KNOWLEDGE DOCUMENTS (routed) ===\n\n" + "\n\n".join(parts)}]
    messages += [{"role": t["role"], "content": t["content"]} for t in (history or [])[-6:]]
    messages.append({"role": "user", "content": prompt})
    return messages


# ------------------------------------------------------------------------- tabs
tab_design, tab_chat, tab_lab, tab_health = st.tabs(["Designer", "Chat", "Routing lab", "Health"])

if store_error:
    _err = ("Grant the ontology-manager app service principal READ/WRITE VOLUME on "
            f"workspace.default.ontology_store, then reload. ({store_error})")
    for t in (tab_design, tab_chat, tab_lab, tab_health):
        with t:
            views.error_card("Knowledge store unreachable", _err)
    st.stop()

with tab_design:
    # keep the canvas<->python sync widgets invisible (they are functional, not decorative)
    st.markdown('<style>div.st-key-designer_sync{position:fixed;left:-99999px;top:0;width:1px;height:1px;'
                'overflow:hidden;opacity:0;pointer-events:none}</style>', unsafe_allow_html=True)
    # apply canvas syncs before rendering the canvas again
    _raw = st.session_state.get("designer_sync_in") or ""
    if _raw and _raw != st.session_state.get("designer_sync_last"):
        _payload = parse_designer_sync(_raw)
        st.session_state["designer_sync_last"] = _raw
        if _payload:
            try:
                apply_designer_sync(_payload)
                # the change came from the live canvas (already visible on screen) - tell
                # designer_canvas to keep the cached document (a rebuild would remount + flicker)
                st.session_state["designer_from_canvas"] = True
            except Exception as e:
                st.error(f"Could not apply the canvas change: {e}")

    _snap = st.session_state.get("designer_snap")
    if _snap is None or st.session_state.get("designer_snap_rev") != st.session_state.get("kb_rev", 0):
        _snap = build_snapshot(kb if kb else {"topics": {}, "docs": {}, "layout": {}})
        st.session_state["designer_snap"] = _snap
        st.session_state["designer_snap_rev"] = st.session_state.get("kb_rev", 0)
    designer_canvas(_snap, height=680, kb_rev=st.session_state.get("kb_rev", 0))
    render_sync_anchor()

with tab_chat:
    history = st.session_state.setdefault("chat_history", [])
    if not n_docs:
        views.empty_card("The agent has no knowledge yet",
                         "Build the graph and attach documents to nodes in the Designer tab - the chat routes them "
                         "to the agent per query.",
                         icon="bot", col="#0d9488")
    else:
        for turn in history:
            with st.chat_message(turn["role"]):
                st.markdown(turn["content"])
                if turn.get("route"):
                    views.routing_view(turn["route"], kb)

        if prompt := st.chat_input("Ask the business agent how anything works..."):
            with st.chat_message("user"):
                st.markdown(prompt)
            try:
                q_emb = embedder.transform_query(prompt)
            except requests.HTTPError as e:
                code = getattr(e.response, "status_code", "?")
                st.error(f"Embedding the query failed (HTTP {code}). Grant the app identity EXECUTE on the embedding "
                         "model service, or set a custom one in the sidebar Embeddings group.")
                st.stop()
            res = route(kb, q_emb, float(sget("min_sim")), int(sget("max_docs")),
                        q_text=prompt)
            # keep the landscape context alive across the turns of ONE ongoing request:
            # short follow-ups ("my username is X", "the workspace is edu") score far
            # below any useful similarity floor, so the landscape docs routed on the
            # first turn would silently drop out. While the conversation stays on the
            # same topic branch, the previous turn's routed docs ride along (deduped,
            # tagged, capped at max_docs) - a genuinely new branch starts clean.
            _prev = None
            for _t in reversed(history):
                if _t.get("route") and _t["route"].get("docs"):
                    _prev = _t["route"]
                    break
            if _prev and same_branch(kb, _prev.get("topic"), res.get("topic")):
                _cap = int(sget("max_docs"))
                _have = {d["id"] for d in res["docs"]}
                for _d in _prev["docs"]:
                    if len(res["docs"]) >= _cap or _d["id"] in _have:
                        continue
                    _c = dict(_d)
                    _c["carried"] = True
                    res["docs"].append(_c)
                    _have.add(_d["id"])
                for _i, _d in enumerate(res["docs"]):
                    _d["rank"] = _i + 1
            views.routing_view(res, kb)
            messages = build_messages(kb, res, history, prompt, sget("grounded"))
            try:
                client = get_chat_client((sget("chat_custom") or "").strip() or sget("chat_model"))
                with st.chat_message("assistant"):
                    answer = ""
                    box = st.empty()
                    with st.spinner("Thinking... (the first token can take ~30s)"):
                        for delta in client.stream(messages):
                            answer += delta
                            box.markdown(answer + " ▌")
                    box.markdown(answer or "*(the model returned an empty answer — try again or pick another chat model)*")
                if answer:
                    history.append({"role": "user", "content": prompt})
                    history.append({"role": "assistant", "content": answer, "route": res, "model_label": client.name})
                    st.rerun()
            except requests.HTTPError as e:
                code = getattr(e.response, "status_code", "?")
                if str(code) == "403":
                    st.error("The app identity cannot call this chat model. Serve your own chat model in Unity Gateway "
                             "(like the embedding model) and grant the 'ontology-manager' app service principal EXECUTE "
                             "on it, then put its full name under 'Custom model service' in the sidebar.")
                else:
                    st.error(f"Chat request failed (HTTP {code}): {e}")


# ------------------------------------------------------------------------- routing lab
with tab_lab:
    if not n_docs:
        views.empty_card("Nothing to route yet",
                         "Attach documents to topics in the Designer tab first - the lab shows exactly how a "
                         "question walks the graph to its documents.", icon="route", col="#0d9488")
    else:
        _lq = st.text_input("Test question", key="lab_q",
                            placeholder="Ask exactly what a user would ask - no answer is generated, only the routing decision.")
        if st.button("Trace the routing", key="lab_go", use_container_width=True):
            if (_lq or "").strip():
                try:
                    _qemb = embedder.transform_query(_lq.strip())
                    st.session_state["lab_trace"] = {
                        "q": _lq.strip(), "rev": st.session_state.get("kb_rev", 0),
                        "expl": explain_route(kb, _qemb, float(sget("min_sim")), int(sget("max_docs")),
                                              q_text=_lq.strip())}
                except requests.HTTPError as e:
                    _code = getattr(e.response, "status_code", "?")
                    st.error(f"Embedding the test question failed (HTTP {_code}). Grant the app identity EXECUTE "
                             "on the embedding model service, or set a custom one in the sidebar.")
                except Exception as e:
                    st.error(f"The routing trace failed: {e}")
        _trace = st.session_state.get("lab_trace")
        if _trace:
            if _trace.get("rev") != st.session_state.get("kb_rev", 0):
                st.info("The knowledge base changed since this trace - run it again for fresh routing.")
            views.lab_view(_trace["q"], _trace["expl"], kb)
            views.routing_view(_trace["expl"]["result"], kb)
        else:
            views.empty_card("Routing lab",
                             "Type a question and trace it: the winning branch, the blend arithmetic behind "
                             "the choice and the runner-ups it beat - without calling the chat model.",
                             icon="route", col="#0d9488")


# ------------------------------------------------------------------------- health checkup
with tab_health:
    if st.button("Run the checkup", key="health_go", use_container_width=True):
        try:
            st.session_state["health_report"] = scan_kb(kb)
            st.session_state["health_rev"] = st.session_state.get("kb_rev", 0)
        except Exception as e:
            st.error(f"The checkup failed: {e}")
    _rep = st.session_state.get("health_report")
    if _rep is None:
        views.empty_card("Knowledge base checkup",
                         "One click scans for broken links, orphan documents, missing descriptions and "
                         "embeddings, near-duplicate documents and oversized branches - reported, never "
                         "auto-fixed.", icon="activity", col="#0d9488")
    else:
        if st.session_state.get("health_rev") != st.session_state.get("kb_rev", 0):
            st.info("The knowledge base changed since the last checkup - run it again for fresh results.")
        views.health_view(_rep)
