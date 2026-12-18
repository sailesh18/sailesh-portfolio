"""
RAG Retrieval Explainer (no DB, no LLM)
Document -> Chunks -> Embeddings -> Retrieve (Keyword / Semantic / Hybrid RRF)

Run:  streamlit run app.py

The retrieval logic lives in rag/. The animated interface lives in ui/ and is rendered with
streamlit.components.v1 (custom HTML + CSS + JS).
"""
from contextlib import contextmanager
from pathlib import Path

import numpy as np
import streamlit as st
from PIL import Image

from rag import HybridSearch, KeywordSearch, SemanticSearch, chunk_text, METHODS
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
            "sent_overlap": 1, "break_pct": 20, "backend": "lsa",
            "mode": "Keyword (BM25)", "top_k": 3, "rrf_k": 60, "query": ""}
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
    "embed": str(sget("backend")).upper(),
    "retr": f"{PILL_MODE.get(str(sget('mode')).split()[0], '')} · {int(sget('top_k'))}",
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
            st.caption("Uses the embedding backend chosen in the Embeddings group. Neural gives the best topic detection.")
        elif chunk_method == "paragraph":
            st.caption("One paragraph per chunk. Paragraphs longer than the max size are split by sentences.")

    with group("embed", "Embeddings", expanded=False):
        backend = st.selectbox(
            "Backend", ["lsa", "tfidf", "neural"], key="backend",
            format_func={"lsa": "LSA (dense, default)",
                         "tfidf": "TF-IDF (sparse, lexical)",
                         "neural": "Neural (sentence-transformers)"}.get,
        )
        model_name = "all-MiniLM-L6-v2"
        if backend == "neural":
            st.caption("Requires `pip install sentence-transformers`.")
            model_name = st.selectbox("Model", ["all-MiniLM-L6-v2", "BAAI/bge-small-en-v1.5", "all-mpnet-base-v2"], key="model")

    with group("retr", "Retrieval"):
        mode = st.radio("Method", ["Keyword (BM25)", "Semantic (cosine)", "Hybrid (RRF)"], key="mode")
        top_k = st.slider("Top-K", 1, 10, key="top_k")
        rrf_k = 60
        if mode.startswith("Hybrid"):
            rrf_k = st.slider("RRF constant k", 1, 100, key="rrf_k", help="Higher k flattens the influence of top ranks.")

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
sidebar_footer("Index ready", f"{len(chunks)} chunks · {semantic.matrix.shape[1]} dims · {str(backend).upper()}")


def overlap_len(i: int) -> int:
    """How many leading characters of chunk i were carried over from chunk i-1 (from the offsets)."""
    if i == 0:
        return 0
    shared = chunks[i - 1]["end"] - chunks[i]["start"]
    return max(0, min(shared, len(chunks[i]["text"])))


views.pipeline(len(text), len(chunks), semantic.matrix.shape[1], semantic.backend_name, mode, top_k)

tab1, tab2, tab3, tab4 = st.tabs(["Chunks", "Embeddings", "Ask & Retrieve", "The Math"])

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

# ------------------------------------------------------------------ tab 3
with tab3:
    query = st.text_input("Ask a question", key="query", placeholder="e.g. Why do we need overlap between chunks?")
    if src == "Sample text":
        cols = st.columns(len(SUGGESTIONS))
        for col, s in zip(cols, SUGGESTIONS):
            col.button(s, key=f"sg_{s}", use_container_width=True, on_click=st.session_state.update, kwargs={"query": s})

    if not query:
        views.ask_prompt()
    else:
        q_tokens = keyword.query_tokens(query)
        res = hybrid.search(query)  # runs keyword + semantic + fusion; we pick what to show
        kw, sem, rrf = res["kw_scores"], res["sem_scores"], res["rrf"]

        family = mode.split()[0]
        main = {"Keyword": kw, "Semantic": sem, "Hybrid": rrf}[family]
        label = {"Keyword": "BM25 score", "Semantic": "Cosine", "Hybrid": "RRF score"}[family]
        order = np.argsort(-main)[:top_k]

        views.results_view(
            mode=mode, label=label, query_tokens=q_tokens, order=order,
            texts_html=[highlight_html(texts[int(i)], q_tokens) for i in order],
            main=main, kw=kw, sem=sem, rrf=rrf,
            kw_rank=res["kw_rank"], sem_rank=res["sem_rank"], rrf_rank=ranks_from_scores(rrf),
            rrf_k=rrf_k, kw_part=res["kw_part"], sem_part=res["sem_part"],
            n_chunks=len(chunks), previews=[t[:90] + "..." for t in texts],
        )

# ------------------------------------------------------------------ tab 4
with tab4:
    if not query:
        st.caption("Ask a question in the Ask & Retrieve tab, then come back to see exactly how every score was computed.")
        views.ask_prompt()
    else:
        st.caption("The real numbers behind the scores for the chunks below. Pick a chunk; drag k1, b or k to see the formula react.")
        cand = [int(i) for i in order]                       # the retrieved chunks first, then the best by RRF
        for i in np.argsort(-rrf):
            if len(cand) >= 12:
                break
            if int(i) not in cand:
                cand.append(int(i))
        math_data = {
            "N": int(keyword.N), "avgdl": float(keyword.avgdl), "k1": float(keyword.k1), "b": float(keyword.b),
            "query": query, "rrf_k": int(rrf_k), "backend": semantic.backend_name, "dims": int(semantic.matrix.shape[1]),
            "c": [{
                "id": i, "preview": texts[i][:160] + ("..." if len(texts[i]) > 160 else ""),
                "bm25": keyword.explain(query, i), "cos": semantic.explain(query, i),
                "kw_rank": int(res["kw_rank"][i]) if kw[i] > 0 else None,
                "sem_rank": int(res["sem_rank"][i]), "rrf": float(rrf[i]),
            } for i in cand],
        }
        views.math_view(math_data)
