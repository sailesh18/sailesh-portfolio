"""
RAG Retrieval Explainer (no DB; the Chat tab talks to a Databricks-hosted LLM)
Document -> Chunks -> Embeddings -> Retrieve (Keyword / Semantic / Hybrid RRF) -> Chat

Run:  streamlit run app.py

The retrieval logic lives in rag/. The animated interface lives in ui/ and is rendered with
streamlit.components.v1 (custom HTML + CSS + JS).
"""
from contextlib import contextmanager
from pathlib import Path

import numpy as np
import requests
import streamlit as st
from PIL import Image

from rag import HybridSearch, KeywordSearch, SemanticSearch, chunk_text, METHODS
from rag.embeddings import MODELS
from rag.llm import CHAT_MODELS, ChatClient
from rag.utils import highlight_html, ranks_from_scores, read_pdf
from ui import views
from ui.theme import inject_global_css, inject_parent_fx, inject_sidebar_state

ROOT = Path(__file__).parent
st.set_page_config(page_title="RAG Explainer", page_icon=Image.open(ROOT / "static" / "favicon.png"), layout="wide")
try:  # brand in the sidebar header (and a mark-only icon when the sidebar is collapsed)
    st.logo(str(ROOT / "static" / "logo.png"), icon_image=str(ROOT / "static" / "logo_mark.png"), size="large")
except Exception:  # older Streamlit without st.logo
    pass

SAMPLE = (ROOT / "sample_text.txt").read_text(encoding="utf-8")
SUGGESTIONS = ["Why repeat text between pieces?", "What is BM25?", "How does RRF merge rankings?", "What is HNSW?"]
DEFAULTS = {"src": "Sample text", "chunk_method": "fixed", "chunk_size": 400, "overlap": 80,
            "sent_overlap": 1, "break_pct": 20, "backend": "qwen3-embedding",
            "mode": "Keyword (BM25)", "top_k": 3, "rrf_k": 60,
            "chat_model": "llama-3-3-70b", "chat_custom": "", "ctx_k": 6, "grounded": False}
CHUNK_SHORT = {"fixed": "Fixed", "sentence": "Sent", "paragraph": "Para", "recursive": "Recur", "semantic": "Sem"}
PILL_MODE = {"Keyword": "BM25", "Semantic": "Cosine", "Hybrid": "RRF"}
LOCAL_DEFAULT = ("overlap", "sent_overlap", "break_pct")   # conditional sliders: default comes from value=, not session_state
for _k, _v in DEFAULTS.items():       # defaults live in session_state, so widgets are created without their own default
    if _k not in LOCAL_DEFAULT:
        st.session_state.setdefault(_k, _v)
SRC_SHORT = {"Sample text": "Sample", "Upload PDF/TXT": "Upload", "Paste text": "Pasted"}

inject_global_css()      # restyles native widgets + keyframes
inject_parent_fx()       # cursor spotlight, scroll progress, click bursts (parent page JS)


def reset_settings():
    """Sidebar 'Reset settings' button: put every control back to its default."""
    for k, v in DEFAULTS.items():
        if k in LOCAL_DEFAULT:
            st.session_state.pop(k, None)      # slider falls back to its value= default
        else:
            st.session_state[k] = v


def sget(key):
    return st.session_state.get(key, DEFAULTS.get(key))


@contextmanager
def group(key: str, title: str, expanded: bool = True):
    """A collapsible sidebar group. The keyed container lets CSS give each group its own icon and setting pill."""
    try:
        box = st.container(key=f"grp_{key}")
    except TypeError:  # Streamlit without keyed containers: plain group, no icon
        box = st.container()
    with box, st.expander(title, expanded=expanded):
        yield


def sidebar_footer(title: str, detail: str, ready: bool = True):
    with st.sidebar:
        try:
            box = st.container(key="sb_footer")
        except TypeError:
            box = st.container()
        with box:
            st.markdown(f'<div class="sb-status {"" if ready else "idle"}"><span class="dot"></span>'
                        f'<div><b>{title}</b><small>{detail}</small></div></div>', unsafe_allow_html=True)
            st.button("Reset settings", key="reset", on_click=reset_settings, use_container_width=True)


# the pill on each group shows its current setting; values come from the previous interaction
_cs = int(sget("chunk_size"))
_ov = min(int(sget("overlap")), _cs // 2)
inject_sidebar_state({
    "doc": SRC_SHORT.get(sget("src"), "Sample"),
    "chunk": f"{CHUNK_SHORT.get(str(sget('chunk_method')), 'Fixed')} · {_cs}",
    "embed": MODELS.get(sget("backend"), {}).get("short", "AI"),
    "retr": f"{PILL_MODE.get(str(sget('mode')).split()[0], '')} · {int(sget('top_k'))}",
    "chat": (sget("chat_custom") or "").strip().split(".")[-1][:24] or CHAT_MODELS.get(sget("chat_model"), {}).get("short", "AI"),
})

views.topbar()

# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.markdown('<div class="sb-label">Pipeline settings</div>', unsafe_allow_html=True)

    with group("doc", "Document"):
        src = st.radio("Source", ["Sample text", "Upload PDF/TXT", "Paste text"], key="src", label_visibility="collapsed")
        text = ""
        if src == "Sample text":
            text = SAMPLE
        elif src == "Upload PDF/TXT":
            up = st.file_uploader("File", type=["pdf", "txt", "md"], key="file")
            if up:
                try:
                    text = read_pdf(up) if up.name.lower().endswith(".pdf") else up.read().decode("utf-8", "ignore")
                except Exception as e:  # unreadable / encrypted PDF
                    st.error(f"Could not read this file: {e}")
        else:
            text = st.text_area("Paste text", height=200, key="paste")

    with group("chunk", "Chunking"):
        chunk_method = st.selectbox("Method", list(METHODS), key="chunk_method", format_func=METHODS.get)
        chunk_size = st.slider("Chunk size (chars)" if chunk_method == "fixed" else "Max chunk size (chars)",
                               100, 2000, step=50, key="chunk_size")
        overlap, sent_overlap, break_pct = 0, 0, DEFAULTS["break_pct"]
        if chunk_method in ("fixed", "recursive"):
            _ov_max = max(chunk_size // 2, 1)
            if st.session_state.get("overlap", 0) > _ov_max:           # keep overlap valid when chunks shrink
                st.session_state["overlap"] = _ov_max
            overlap = st.slider("Overlap (chars)", 0, _ov_max, value=min(DEFAULTS["overlap"], _ov_max),
                                step=10, key="overlap")
        elif chunk_method == "sentence":
            sent_overlap = st.slider("Overlap (sentences)", 0, 3, value=DEFAULTS["sent_overlap"], key="sent_overlap")
        elif chunk_method == "semantic":
            break_pct = st.slider("Split at the lowest N% similarities", 5, 50, value=DEFAULTS["break_pct"],
                                  step=5, key="break_pct",
                                  help="Higher = more, smaller chunks. A new chunk starts where two neighbouring "
                                       "sentences are least similar (a topic shift).")
            st.caption("Uses the model chosen in the Embeddings group (served by Databricks AI Gateway).")
        elif chunk_method == "paragraph":
            st.caption("One paragraph per chunk. Paragraphs longer than the max size are split by sentences.")

    with group("embed", "Embeddings", expanded=False):
        backend = st.selectbox(
            "Model", list(MODELS), key="backend",
            format_func=lambda k: f"{MODELS[k]['label']} · {MODELS[k]['service']}",
        )
        model_name = None
        st.caption("Embedding model services are served by Databricks AI Gateway in Unity Catalog.")

    with group("retr", "Retrieval"):
        mode = st.radio("Method", ["Keyword (BM25)", "Semantic (cosine)", "Hybrid (RRF)"], key="mode")
        top_k = st.slider("Top-K", 1, 10, key="top_k")
        rrf_k = 60
        if mode.startswith("Hybrid"):
            rrf_k = st.slider("RRF constant k", 1, 100, key="rrf_k", help="Higher k flattens the influence of top ranks.")

    with group("chat", "Chat", expanded=False):
        chat_model = st.selectbox("Chat model", list(CHAT_MODELS), key="chat_model",
                                  format_func=lambda k: f"{CHAT_MODELS[k]['label']} · {CHAT_MODELS[k]['service']}")
        chat_custom = st.text_input("Custom model service (overrides)", key="chat_custom",
                                    placeholder="workspace.default.databricks-llama-70b",
                                    help="Full Unity Gateway model-service name, e.g. one you served yourself and granted the app access to.")
        ctx_k = st.slider("Context chunks sent to the LLM", 1, 10, key="ctx_k")
        grounded = st.checkbox("Answer only from the document", key="grounded")
        st.caption("Chat runs through Databricks AI Gateway. The top chunks are pasted into every prompt and shown under each reply.")

if not text.strip():
    sidebar_footer("Waiting for a document", "Choose a source above", ready=False)
    st.info("Add a document in the sidebar to begin.")
    st.stop()

# ------------------------------------------------------------------ pipeline
@st.cache_data(show_spinner="Chunking...")
def make_chunks(text, method, size, overlap, sent_overlap, break_pct, backend, model_name):
    return chunk_text(text, size, overlap, method=method, sent_overlap=sent_overlap,
                      break_pct=break_pct, backend=backend, model_name=model_name)


try:
    _sem = chunk_method == "semantic"     # backend only matters for semantic chunking (keeps the cache key small)
    chunks = make_chunks(text, chunk_method, chunk_size, overlap, sent_overlap, break_pct,
                         backend if _sem else None, model_name if _sem else None)
except Exception as e:
    sidebar_footer("Chunking failed", "See the message in the page", ready=False)
    st.error(f"Could not chunk the text with the {chunk_method} method: {e}")
    st.stop()
if not chunks:
    sidebar_footer("No chunks produced", "Try a smaller chunk size", ready=False)
    st.warning("No chunks produced.")
    st.stop()
texts = [c["text"] for c in chunks]


@st.cache_resource(show_spinner="Embedding chunks...")
def build_indexes(texts_tuple, backend, model_name):
    kw = KeywordSearch().fit(list(texts_tuple))
    sem = SemanticSearch(backend, model_name).fit(list(texts_tuple))
    return kw, sem


try:
    keyword, semantic = build_indexes(tuple(texts), backend, model_name)
except Exception as e:  # e.g. neural backend not installed / offline
    sidebar_footer("Index failed", "See the message in the page", ready=False)
    st.error(f"Could not build the {backend} index: {e}. Try another embedding backend or a longer document.")
    st.stop()
hybrid = HybridSearch(keyword, semantic, k=rrf_k)
sidebar_footer("Index ready", f"{len(chunks)} chunks · {semantic.matrix.shape[1]} dims · {MODELS.get(backend, {}).get('service', str(backend))}")


def overlap_len(i: int) -> int:
    """How many leading characters of chunk i were carried over from chunk i-1 (from the offsets)."""
    if i == 0:
        return 0
    shared = chunks[i - 1]["end"] - chunks[i]["start"]
    return max(0, min(shared, len(chunks[i]["text"])))


views.pipeline(len(text), len(chunks), semantic.matrix.shape[1], semantic.backend_name, mode, top_k)

tab_chat, tab1, tab2, tab4 = st.tabs(["Chat", "Chunks", "Embeddings", "The Math"])

# ------------------------------------------------------------------ tab 1
with tab1:
    st.caption(f"Chunking method: {METHODS[chunk_method]}. Pick a chunk to read it. Red text is overlap shared "
               "with a neighbouring chunk. Change the method, size and overlap in the sidebar.")
    total_len = max(chunks[-1]["end"], 1)
    views.chunks_view(chunks, [overlap_len(i) for i in range(len(chunks))], total_len, chunk_size)

# ------------------------------------------------------------------ tab 2
with tab2:
    st.caption("Each chunk becomes one row of numbers. Semantic search is a dot product between the query vector "
               "and every row.")
    views.embeddings_view(semantic.matrix, texts, semantic.backend_name)

# (retrieval explanation now lives inside Chat: every answer carries a "How retrieval happened" toggle)

# ------------------------------------------------------------------ chat (the main tab)
with tab_chat:

    @st.cache_resource(show_spinner=False)
    def get_chat_client(model_key):
        return ChatClient(model_key)

    history = st.session_state.setdefault("chat_history", [])

    if not history:          # empty state: animated prompt + one-tap suggestions (sample document only)
        views.ask_prompt()
        if src == "Sample text":
            cols = st.columns(len(SUGGESTIONS))
            for col, s in zip(cols, SUGGESTIONS):
                col.button(s, key=f"sg_{s}", use_container_width=True,
                           on_click=st.session_state.update, kwargs={"pending_prompt": s})

    for ti, turn in enumerate(history):
        with st.chat_message(turn["role"]):
            st.markdown(turn["content"])
            if turn.get("ctx"):
                views.chat_context(turn["ctx"], turn["model_label"])
                # "How retrieval happened": one smooth, zero-rerun animated component under the answer
                _q = turn.get("q", "")
                if not _q:
                    st.caption("This reply predates the retrieval explainer — ask again to see the full breakdown.")
                else:
                    _key = (_q,) + tuple(str(st.session_state.get(k, DEFAULTS[k])) for k in sorted(DEFAULTS))
                    _cache = st.session_state.setdefault("retr_cache", {})
                    if _key not in _cache:          # computed once per (question, settings) — reruns stay instant
                        _res = hybrid.search(_q)
                        _order = np.argsort(-_res["rrf"])[:ctx_k]     # the same chunks that were pasted into the prompt
                        _tok = keyword.query_tokens(_q)
                        _hit = _res["kw_scores"] > 0
                        _cache[_key] = {
                            "order": _order, "tok": _tok,
                            "kw": _res["kw_scores"], "sem": _res["sem_scores"], "rrf": _res["rrf"],
                            "kw_rank": _res["kw_rank"], "sem_rank": _res["sem_rank"],
                            "kw_part": _res["kw_part"], "sem_part": _res["sem_part"],
                            "kw_top": int(np.argmin(np.where(_hit, _res["kw_rank"], np.inf))) if _hit.any() else None,
                            "sem_top": int(np.argmin(_res["sem_rank"])),
                            "texts_html": [highlight_html(texts[int(i)], _tok) for i in _order],
                            "previews": [t[:90] + "..." for t in texts],
                        }
                    _d = _cache[_key]
                    views.retrieval_reveal(
                        ti=ti, query=_q, ctx_k=ctx_k, kw_top=_d["kw_top"], sem_top=_d["sem_top"],
                        fused_top=int(_d["order"][0]),
                        mode="Hybrid (RRF)", label="RRF score", query_tokens=_d["tok"], order=_d["order"],
                        texts_html=_d["texts_html"], main=_d["rrf"], kw=_d["kw"], sem=_d["sem"], rrf=_d["rrf"],
                        kw_rank=_d["kw_rank"], sem_rank=_d["sem_rank"], rrf_rank=ranks_from_scores(_d["rrf"]),
                        rrf_k=rrf_k, kw_part=_d["kw_part"], sem_part=_d["sem_part"], n_chunks=len(chunks),
                        previews=_d["previews"],
                    )

    prompt = st.chat_input("Chat about the document (or anything)...")
    if st.session_state.get("pending_prompt"):               # a suggestion chip was clicked
        prompt = st.session_state.pop("pending_prompt")
    if prompt:
        with st.chat_message("user"):
            st.markdown(prompt)

        # the chunks that will be pasted into the prompt: top hybrid (RRF) hits, same ranking as Ask & Retrieve
        res_c = hybrid.search(prompt)
        order_c = np.argsort(-res_c["rrf"])[:ctx_k]
        entries = []
        for r, i in enumerate(order_c):
            i = int(i)
            kw_r = int(res_c["kw_rank"][i]) if res_c["kw_scores"][i] > 0 else None
            sem_r = int(res_c["sem_rank"][i])
            score = f"{float(res_c['rrf'][i]):.5f}"
            # tooltip explaining the number: RRF fuses RANKS, so with k=60 the top chunks all sit near 1/61 = 0.016
            tip = (f"RRF score {score} = "
                   + (f"1/({rrf_k} + BM25 rank {kw_r})" if kw_r is not None else "0 (no query word in this chunk)")
                   + f" + 1/({rrf_k} + cosine rank {sem_r})"
                   + ". Hybrid search fuses the two rankings' RANKS, not raw scores, so with k = "
                   + f"{rrf_k} the top chunks all score close to 1/61 = 0.016 — the ordering is the signal, not the value.")
            entries.append({
                "rank": r + 1, "id": i, "score": score, "tip": tip,
                "preview": texts[i][:110] + ("..." if len(texts[i]) > 110 else ""),
                "text": texts[i],
            })
        context_block = "\n\n".join(f"[Chunk {e['id']} | RRF {e['score']}]\n{e['text']}" for e in entries)

        system = ("You are a retrieval-augmented assistant demo. Below are the chunks of the user's document that a "
                  "hybrid BM25 + vector ranking picked for the latest question. If the question relates to them, answer "
                  "from those chunks and cite them like [Chunk 2]. If it is unrelated to the document, just answer normally. "
                  "Keep answers concise.")
        if grounded:
            system += (" Answer ONLY from the chunks; if they do not contain the answer, say you cannot find it in the "
                       "document. Never use outside knowledge.")
        messages = [{"role": "system", "content": system + "\n\n=== DOCUMENT CHUNKS ===\n" + context_block}]
        messages += [{"role": t["role"], "content": t["content"]} for t in history[-6:]]
        messages.append({"role": "user", "content": prompt})

        try:
            client = get_chat_client((chat_custom or "").strip() or chat_model)
            with st.chat_message("assistant"):
                answer = ""
                with st.spinner("Thinking... (large models can take ~30s for the first token)"):
                    box = st.empty()
                    for delta in client.stream(messages, temperature=0.1):  # low temp: grounded answers stay reproducible across retries
                        answer += delta
                        box.markdown(answer + " ▌")
                    box.markdown(answer or "*(the model returned an empty answer — try again or pick another chat model)*")
            if answer:
                history.append({"role": "user", "content": prompt})
                history.append({"role": "assistant", "content": answer, "q": prompt, "ctx": entries, "model_label": client.name})
                st.rerun()
        except requests.HTTPError as e:
            code = getattr(e.response, "status_code", "?")
            if str(code) == "403":
                st.error("The app identity cannot call this model service. Serve your own chat model in Unity Gateway "
                         "(like the embedding model) and grant the app's service principal (app-… rag-explainer) "
                         "EXECUTE on it, then put its full name under 'Custom model service' in the sidebar Chat group.")
            else:
                st.error(f"Chat request failed (HTTP {code}): {e}")
        except Exception as e:
            st.error(f"Chat failed: {e}")

# ------------------------------------------------------------------ the math behind the latest answer
with tab4:
    _last_q = next((t["content"] for t in reversed(st.session_state.get("chat_history", [])) if t["role"] == "user"), "")
    if not _last_q:
        st.caption("Chat with the document first, then come back to see exactly how every score in that retrieval was computed.")
        views.ask_prompt()
    else:
        st.caption("The real numbers behind the answer to the latest chat question. Pick a chunk; drag k1, b or k to see the formula react.")
        _res = hybrid.search(_last_q)
        _kw, _rrf = _res["kw_scores"], _res["rrf"]
        _order = np.argsort(-_rrf)[:ctx_k]
        cand = [int(i) for i in _order]                       # the chunks that fed the answer first, then the best by RRF
        for i in np.argsort(-_rrf):
            if len(cand) >= 12:
                break
            if int(i) not in cand:
                cand.append(int(i))
        math_data = {
            "N": int(keyword.N), "avgdl": float(keyword.avgdl), "k1": float(keyword.k1), "b": float(keyword.b),
            "query": _last_q, "rrf_k": int(rrf_k), "backend": semantic.backend_name, "dims": int(semantic.matrix.shape[1]),
            "c": [{
                "id": i, "preview": texts[i][:160] + ("..." if len(texts[i]) > 160 else ""),
                "bm25": keyword.explain(_last_q, i), "cos": semantic.explain(_last_q, i),
                "kw_rank": int(_res["kw_rank"][i]) if _kw[i] > 0 else None,
                "sem_rank": int(_res["sem_rank"][i]), "rrf": float(_rrf[i]),
            } for i in cand],
        }
        views.math_view(math_data)
