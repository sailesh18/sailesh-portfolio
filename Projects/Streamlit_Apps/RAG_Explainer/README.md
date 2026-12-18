# RAG Explainer

An interactive Streamlit app that shows how the **retrieval half of RAG** works, with no database. The **Chat** tab additionally talks to a real LLM through Databricks AI Gateway.

**Document → Chunks → Embeddings → Retrieve (Keyword / Semantic / Hybrid-RRF) → Chat**

You pick a document, choose how it is chunked and embedded, ask a question, and the app shows which chunks were retrieved and exactly why: scores, ranks, a worked RRF example and a rank-journey chart.

This README is written so that you can change or extend the app **without reading the whole codebase**. Start with [Section 2 (cheat sheet)](#2-cheat-sheet-i-want-to-change-x-which-files-do-i-edit) and jump to the matching recipe in [Section 8](#8-recipes-step-by-step-how-to-add-or-change-things).

---

## Contents

1. [Quick start](#1-quick-start)
2. [Cheat sheet: "I want to change X, which files do I edit?"](#2-cheat-sheet-i-want-to-change-x-which-files-do-i-edit)
3. [Project layout](#3-project-layout)
4. [How the app runs (execution flow)](#4-how-the-app-runs-execution-flow)
5. [The retrieval layer (`rag/`)](#5-the-retrieval-layer-rag)
6. [The app script (`app.py`)](#6-the-app-script-apppy)
7. [The UI layer (`ui/`)](#7-the-ui-layer-ui)
8. [Recipes: step by step how to add or change things](#8-recipes-step-by-step-how-to-add-or-change-things)
9. [Design system](#9-design-system)
10. [Rules and gotchas (read before editing)](#10-rules-and-gotchas-read-before-editing)
11. [Streamlit-version-sensitive selectors](#11-streamlit-version-sensitive-selectors)
12. [Testing checklist](#12-testing-checklist)
13. [Troubleshooting](#13-troubleshooting)
14. [Credits and licences](#14-credits-and-licences)

---

## 1. Quick start

**Requirements:** Python 3.9+ (developed and tested on 3.12), Streamlit 1.5x or newer recommended (developed on 1.68).

```bash
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py              # run from inside this folder
```

Opens at http://localhost:8501.

> **Run it from inside the project folder.** The self-hosted fonts are served from `./static` through Streamlit static serving, which is switched on by `.streamlit/config.toml`. Run from elsewhere and the fonts fall back to system fonts (everything else still works).

Embeddings call **model services in Unity Catalog via Databricks AI Gateway** (see `rag/embeddings.py`, `MODELS`); the Chat tab calls a chat model service the same way (see `rag/llm.py`, `CHAT_MODELS`). The identity running the app needs EXECUTE on those services.

---

## 2. Cheat sheet: "I want to change X, which files do I edit?"

Find your task, then follow the linked recipe.

| I want to… | Files to edit | Recipe |
|---|---|---|
| Add a new **embedding backend** (e.g. OpenAI, Cohere, another local model) | `rag/embeddings.py`, `app.py` | [8.1](#81-add-a-new-embedding-backend) |
| Add a new **retrieval method** (e.g. MMR, weighted hybrid, reranker) | new `rag/<name>.py`, `rag/__init__.py`, `app.py`, `ui/views.py`, `ui/theme.py` | [8.2](#82-add-a-new-retrieval-method) |
| Change **how text is chunked** (sentences, paragraphs, tokens) | `rag/chunking.py` (+ `app.py` only if the return shape changes) | [8.3](#83-change-the-chunking-strategy) |
| Add a **sidebar control** (slider, checkbox, select) | `app.py` (+ `ui/theme.py` only if you want a pill) | [8.4](#84-add-a-sidebar-control) |
| Add a whole new **sidebar group** | `app.py`, `ui/theme.py`, `ui/icons.py` | [8.5](#85-add-a-new-sidebar-group) |
| Add a new **tab** | `app.py`, `ui/views.py`, `ui/theme.py` (tab icon) | [8.6](#86-add-a-new-tab) |
| Build a new **animated component** | `ui/views.py` (+ `app.py` to call it) | [8.7](#87-build-a-new-animated-component) |
| Add a **column / metric** to the scoring table | `ui/views.py` (`results_view`) | [8.8](#88-add-a-column-to-the-scoring-table) |
| Add an **icon** | `ui/icons.py` | [8.9](#89-add-an-icon) |
| Change **colours, fonts or spacing** | `ui/theme.py` (+ `.streamlit/config.toml`, a few hard-coded spots) | [8.10](#810-change-the-theme-colours-fonts) |
| Change the **brand name / logo** | `static/logo.png`, `static/logo_mark.png`, `static/favicon.png`, `ui/views.py` (`topbar`) | [8.11](#811-change-the-brand-name-or-logo) |
| Support another **upload file type** (docx, html…) | `app.py`, `rag/utils.py` | [8.12](#812-support-another-upload-file-type) |
| Change the **sample document** or the suggestion chips | `sample_text.txt`, `app.py` (`SUGGESTIONS`) | [8.13](#813-change-the-sample-document-or-suggestion-chips) |
| Change **defaults** (chunk size, top-k, backend…) | `app.py` (`DEFAULTS`) | [8.4](#84-add-a-sidebar-control) |
| Change the **chat LLM** or add one | `rag/llm.py` (`CHAT_MODELS`), `app.py` (Chat tab + sidebar group) | — |
| Add **export / download** of results | `app.py` (Ask & Retrieve tab) | [8.14](#814-add-a-download-button-for-results) |
| Tune **BM25** (`k1`, `b`) or the **stop-word list** | `rag/keyword_search.py`, `rag/utils.py` | [5.3](#53-keyword_searchpy-bm25) |
| Change **animations** (speed, easing, on/off) | `ui/theme.py` (keyframes in `BASE_CSS`, `GLOBAL_CSS`) and per-component CSS in `ui/views.py` | [9.4](#94-animation-conventions) |
| Fix a **layout/height problem** in a component | `ui/theme.py` (`BASE_JS` → `fit()`) | [10.1](#101-component-sizing-the-most-fragile-part) |
| Look/behaviour broke after a **Streamlit upgrade** | `ui/theme.py` (`GLOBAL_CSS`) | [11](#11-streamlit-version-sensitive-selectors) |

---

## 3. Project layout

```
rag_explainer/
├── app.py                     Streamlit entry point: sidebar, pipeline, tabs (orchestration only)
├── sample_text.txt            Demo document
├── requirements.txt
├── README.md                  (this file)
│
├── rag/                       PURE retrieval logic. No Streamlit imports. Unit-testable on its own.
│   ├── __init__.py            Exports chunk_text, KeywordSearch, SemanticSearch, HybridSearch
│   ├── chunking.py            Step 1: sliding-window chunker
│   ├── embeddings.py          Step 2: text -> vectors via Databricks AI Gateway model services + get_embedder()
│   ├── llm.py                 Chat: Unity Gateway chat completions (CHAT_MODELS + ChatClient)
│   ├── keyword_search.py      BM25 written from scratch
│   ├── semantic_search.py     Cosine similarity over the embedding matrix
│   ├── hybrid_search.py       Reciprocal Rank Fusion of keyword + semantic
│   └── utils.py               tokenizer, ranks_from_scores, highlight helpers, PDF reader
│
├── ui/                        PRESENTATION layer. Builds HTML/CSS/JS and renders it with components.v1
│   ├── theme.py               Design tokens, global CSS, shared iframe CSS/JS, render(), page-level JS
│   ├── views.py               One function per animated component (topbar, pipeline, chunks, …)
│   └── icons.py               Inline SVG icons (Lucide) + helpers
│
├── static/                    Served at /app/static/ (static serving is enabled in config.toml)
│   ├── fonts/                 Plus Jakarta Sans + Source Serif 4 (variable woff2)
│   ├── favicon.png            Page icon
│   ├── logo.png               Sidebar wordmark (used by st.logo)
│   ├── logo_mark.png          Mark-only icon (shown when the sidebar is collapsed)
│   └── LICENSES.txt
│
└── .streamlit/config.toml     Light theme colours + enableStaticServing
```

**The one rule that keeps this maintainable:** `rag/` knows nothing about Streamlit or HTML; `ui/` knows nothing about how retrieval works (it only receives arrays and lists); `app.py` is the glue between them.

---

## 4. How the app runs (execution flow)

Streamlit **re-runs `app.py` from top to bottom on every interaction** (moving a slider, typing a query, clicking a tab). Understanding the order of that script is the key to editing it.

```
app.py (top to bottom, every rerun)
│
├─ 1. page config, st.logo, constants (SAMPLE, SUGGESTIONS, DEFAULTS, PILL_MODE, SRC_SHORT)
├─ 2. defaults copied into st.session_state (setdefault)
├─ 3. inject_global_css()      -> <style> for native widgets (sidebar, tabs, buttons…)
├─ 4. inject_parent_fx()       -> zero-height iframe whose JS adds cursor glow, scroll bar, click sparks to the PAGE
├─ 5. helpers: reset_settings(), sget(), group(), sidebar_footer()
├─ 6. inject_sidebar_state({…}) -> the little "400 / 80" pills + group icons (CSS generated from session_state)
├─ 7. views.topbar()           -> animated header
├─ 8. with st.sidebar: five collapsible groups of widgets
│        └─ early exits (no text / no chunks / index error) draw sidebar_footer() then st.stop()
├─ 9. chunks = chunk_text(text, chunk_size, overlap)
├─10. keyword, semantic = build_indexes(...)        <- @st.cache_resource (rebuilt only when text/backend change)
│     hybrid = HybridSearch(keyword, semantic, k=rrf_k)
├─11. sidebar_footer("Index ready", …)
├─12. views.pipeline(...)      -> the Document → Chunks → Embeddings → Retrieve strip
└─13. st.tabs: Chunks | Embeddings | Ask & Retrieve | Chat | The Math
          ├─ Chunks:   views.chunks_view(...)
          ├─ Embeddings: views.embeddings_view(...)
          ├─ Ask & Retrieve: text_input + suggestion buttons
          │      └─ if query: hybrid.search(query) -> views.results_view(...)   else views.ask_prompt()
          └─ Chat: st.chat_input; on send: hybrid.search(prompt) top-k -> context block
                 -> ChatClient.stream(...) (rag/llm.py) -> views.chat_context(...) shows the chunks fed to the LLM
```

### Data flow in one picture

```
 raw text ──chunk_text──▶ chunks[ {id,start,end,text} ]
                              │
              ┌───────────────┴────────────────┐
              ▼                                ▼
   KeywordSearch.fit(texts)         SemanticSearch.fit(texts)
   (BM25 statistics)                (embedding matrix, shape n_chunks × dims)
              │                                │
              └────────────┬───────────────────┘
                           ▼
        HybridSearch.search(query) ─▶ dict of arrays (one value per chunk):
            kw_scores, sem_scores, rrf, kw_rank, sem_rank, kw_part, sem_part
                           │
                           ▼
        app.py picks `main` (the array for the chosen method) ─▶ order = argsort(-main)[:top_k]
                           │
                           ▼
        views.results_view(...)  ─▶ cards, bars, RRF formula, rank journey, sortable table
```

### Where state lives

| State | Where | Notes |
|---|---|---|
| Widget values (chunk size, mode, …) | `st.session_state[key]` | Keys listed in [6.2](#62-session-state-keys-and-widget-keys) |
| Built indexes (BM25 + embedding matrix) | `@st.cache_resource build_indexes` | Cache key = tuple of chunk texts + backend + model |
| Everything inside a component (selected chunk, sort order, hover) | JavaScript inside that component's iframe | **Never** reaches Python (see [10.2](#102-components-are-one-way-python--browser)) |

---

## 5. The retrieval layer (`rag/`)

Pure Python + NumPy + scikit-learn. You can use it without Streamlit:

```python
from rag import chunk_text, KeywordSearch, SemanticSearch, HybridSearch

chunks = chunk_text(open("sample_text.txt").read(), size=400, overlap=80)
texts  = [c["text"] for c in chunks]
kw  = KeywordSearch().fit(texts)
sem = SemanticSearch("lsa").fit(texts)
res = HybridSearch(kw, sem, k=60).search("why repeat text between pieces?")
print(res["rrf"].argmax())        # index of the best chunk
```

### 5.1 `chunking.py`

`chunk_text(text, size, overlap) -> list[dict]`

Sliding window over **characters**, snapped to word boundaries.

1. Collapses runs of spaces/tabs (newlines are kept) and strips the text.
2. Takes `size` characters, then backs up to the last space (but not further back than 60% of `size`) so words aren't cut.
3. The next chunk starts `overlap` characters before the previous end, moved forward to the next space.

Returns a list of `{"id": int, "start": int, "end": int, "text": str}`.

**Contract other code relies on:**
- `id` is the position in the list (0, 1, 2…).
- `start`/`end` are offsets into the *normalised* text (not the raw upload), so `chunks[-1]["end"]` is slightly different from `len(raw_text)`. The header strip shows `len(raw text)`, the timeline uses `chunks[-1]["end"]`.
- Chunks may overlap (`start` of chunk *i* < `end` of chunk *i-1*).

### 5.2 `embeddings.py`

Turns text into **L2-normalised** vectors, so cosine similarity is just a dot product.

| Class | Backend key | What it does |
|---|---|---|
| `LsaEmbedder` | `"lsa"` (default) | TF-IDF → TruncatedSVD. Dimensions = `min(100, n_chunks-1, vocab-1)`, so a 4-chunk document gives only 3 dimensions. |
| `TfidfEmbedder` | `"tfidf"` | Sparse TF-IDF (1–2-grams), converted to dense. Purely lexical. |
| `SentenceTransformerEmbedder` | `"neural"` | Real pretrained embeddings (needs `sentence-transformers`). Models cached in `_MODEL_CACHE`. |

Every embedder implements the same tiny interface:

```python
class MyEmbedder:
    name = "Human readable name"            # shown in the UI (str attribute or @property)
    def fit_transform(self, texts): ...     # -> np.ndarray (n_chunks, dims), rows L2-normalised
    def transform_query(self, query): ...   # -> np.ndarray (dims,), L2-normalised
```

`get_embedder(backend, model_name)` is the factory. If `"neural"` fails to import/download it **silently falls back to LSA** and prints a message to the terminal (the UI then shows "LSA…" as the backend name, which is how you can tell).

### 5.3 `keyword_search.py` (BM25)

`KeywordSearch(k1=1.5, b=0.75)` with `.fit(texts)`, `.query_tokens(query)`, `.scores(query) -> np.ndarray`.

- IDF: `log(1 + (N - n + 0.5) / (n + 0.5))`
- Per query term: `idf * f * (k1 + 1) / (f + k1 * (1 - b + b * dl / avgdl))`
- A chunk with **no matching term scores exactly 0**. The UI relies on that (`kw > 0` means "matched"): a BM25 *rank* is only meaningful for matched chunks, which is why the rank chart has a "no match" lane.
- Tokenisation and the stop-word list live in `rag/utils.py` (`TOKEN_RE`, `STOPWORDS`, `tokenize`).

### 5.4 `semantic_search.py`

`SemanticSearch(backend, model_name)` with `.fit(texts)` (builds `.matrix`), `.scores(query)` (matrix @ query vector, range −1…1) and `.backend_name`. `app.py` reads `semantic.matrix` for the Embeddings tab and the dimension count.

### 5.5 `hybrid_search.py` (Reciprocal Rank Fusion)

```
RRF(chunk) = 1/(k + rank_keyword) + 1/(k + rank_semantic)        # ranks are 1-based
```

- Scores from BM25 and cosine are on different scales, so only the **ranks** are fused.
- A chunk with BM25 score 0 gets **no keyword contribution** (`kw_part = 0`).
- `k` (default 60) flattens the gap between rank 1 and rank 2; it comes from the sidebar slider.

`HybridSearch.search(query)` returns the dict that the whole results UI is built from:

| Key | Shape | Meaning |
|---|---|---|
| `kw_scores` | `(n_chunks,)` | BM25 score per chunk |
| `sem_scores` | `(n_chunks,)` | cosine per chunk |
| `rrf` | `(n_chunks,)` | fused score |
| `kw_rank`, `sem_rank` | `(n_chunks,)` ints | 1 = best |
| `kw_part`, `sem_part` | `(n_chunks,)` | the two terms of the RRF sum |

### 5.6 `utils.py`

| Function | Used by | Purpose |
|---|---|---|
| `tokenize(text, remove_stop=True)` | BM25 | lowercase `[a-z0-9]+` tokens minus stop-words |
| `ranks_from_scores(scores)` | hybrid, `app.py` | rank 1 = highest score |
| `highlight_html(text, terms)` | `app.py` → results cards | **HTML-escapes** the text and wraps query-term hits in `<mark>` |
| `highlight(text, terms)` | (legacy) | Streamlit-markdown orange highlight; no longer used by the UI |
| `read_pdf(file)` | `app.py` upload | text-based PDFs only (no OCR) |

---

## 6. The app script (`app.py`)

### 6.1 Sections, in order

| Block | What it does |
|---|---|
| Top constants | `SAMPLE`, `SUGGESTIONS` (query chips), `DEFAULTS`, `PILL_MODE` (mode → pill text), `SRC_SHORT` (source → pill text) |
| `reset_settings()` | Callback for the sidebar *Reset settings* button; writes every `DEFAULTS` value back into `session_state` |
| `sget(key)` | Reads `session_state` with a fallback to `DEFAULTS` (used to build pills before widgets exist) |
| `group(key, title, expanded)` | Context manager: a keyed `st.container` wrapping an `st.expander`. The key (`grp_<key>`) is what lets CSS give each group its own icon and pill |
| `sidebar_footer(title, detail, ready)` | The pinned status card + Reset button. Called on **every exit path** (success and each `st.stop()`) |
| `inject_sidebar_state({...})` | Writes the per-group pill text (`doc`, `chunk`, `embed`, `retr`) |
| Sidebar groups | `doc`, `chunk`, `embed` (collapsed by default), `retr` |
| `build_indexes(...)` | `@st.cache_resource`; builds BM25 + embedding matrix |
| `overlap_len(i)` | How many leading characters of chunk *i* repeat the end of chunk *i-1* (found by text matching, up to `overlap + 40`) |
| Three tabs | See below |

### 6.2 Session-state keys and widget keys

| Key | Widget | Default |
|---|---|---|
| `src` | radio: Sample text / Upload PDF/TXT / Paste text | `"Sample text"` |
| `file` | file uploader | – |
| `paste` | text area | – |
| `chunk_size` | slider 100–2000, step 50 | 400 |
| `overlap` | slider 0 … `chunk_size/2`, step 10 | 80 |
| `backend` | selectbox: `lsa` / `tfidf` / `neural` | `"lsa"` |
| `model` | selectbox (only when backend is `neural`) | `all-MiniLM-L6-v2` |
| `mode` | radio: `"Keyword (BM25)"` / `"Semantic (cosine)"` / `"Hybrid (RRF)"` | `"Keyword (BM25)"` |
| `top_k` | slider 1–10 | 3 |
| `rrf_k` | slider 1–100 (only in Hybrid mode) | 60 |
| `query` | text input in the Ask tab (also set by suggestion chips) | `""` |
| `reset` | button | – |
| `sg_<text>` | suggestion buttons | – |

`mode.split()[0]` (`"Keyword"`, `"Semantic"`, `"Hybrid"`) is used as a **dictionary key in several places** (`MODE` in `views.py`, `PILL_MODE`, `main`/`label` in `app.py`). Keep the first word of each mode label unique and in sync.

### 6.3 What `app.py` hands to the views

| Call | Arguments |
|---|---|
| `views.topbar()` | none |
| `views.pipeline(chars, n_chunks, dims, backend_name, mode, top_k)` | numbers + the mode string (colours the "Retrieve" step) |
| `views.chunks_view(chunks, overlaps, total_len, chunk_size)` | `overlaps[i]` = leading overlap characters of chunk *i* |
| `views.embeddings_view(matrix, texts, backend_name)` | the NumPy embedding matrix |
| `views.results_view(**many)` | `mode, label, query_tokens, order, texts_html, main, kw, sem, rrf, kw_rank, sem_rank, rrf_rank, rrf_k, kw_part, sem_part, n_chunks, previews` |
| `views.ask_prompt()` | none (empty state) |

### 6.4 Early exits

`st.stop()` ends the script. Anything after it does not render, so the **sidebar footer is drawn before each stop** (no document, no chunks, index build failed). If you add a new early exit, call `sidebar_footer(...)` first.

---

## 7. The UI layer (`ui/`)

### 7.1 How a component works

Each visual component is a Python function in `views.py` that builds three strings and calls `render()`:

```
body (HTML string)  +  css (string)  +  script (string)   ──▶  render(...)
                                                               │
        wraps them in <html> with BASE_CSS + BASE_JS            ▼
        and shows it with streamlit.components.v1.html  (an isolated iframe)
```

- **Data goes in as HTML or as JSON** embedded in the script (`_json(data)` escapes `</script>`).
- The iframe **cannot call Python** and Python cannot read it back ([10.2](#102-components-are-one-way-python--browser)).
- `BASE_JS` gives every component these helpers: `$`, `$$`, `REDUCED` (prefers-reduced-motion), `fit()` (resize the frame), `countUp()`, `bindTilt()`, and the ripple effect.

### 7.2 `ui/theme.py`

| Name | What it is |
|---|---|
| `FONT_FACE` | `@font-face` rules pointing at `/app/static/fonts/…` |
| `TOKENS` | CSS variables (`--ink`, `--kw`, `--sem`, `--hyb`, `--ov`, `--ui`, `--read`, shadows, easings) shared by page and components |
| `GLOBAL_CSS` | Injected into the **page** with `st.markdown`. Restyles native Streamlit: background, sidebar navigation, radios, sliders, inputs, buttons, tabs (segmented control), uploader, alerts, page-level FX elements |
| `BASE_CSS` | Injected into **every component iframe**: reset, `.surf` card, `.tilt`, keyframes (`rise`, `pop`, `shimmer`, `float`, `spin`, `pulse`, `fillbar`, `draw`), reduced-motion override |
| `BASE_JS` | Injected into every component: `fit()` auto-height, count-up, tilt, ripple |
| `_embed(doc, height)` | Calls `components.html`; falls back to `st.iframe(height="content")` if it is removed. `RAG_UI_USE_ST_IFRAME=1` forces the fallback |
| `render(body, height, css, script)` | The one function every view uses |
| `inject_global_css()` | Writes `GLOBAL_CSS` |
| `inject_parent_fx()` | Zero-height iframe whose script reaches `window.parent` to add: cursor spotlight (`#rag-glow`), scroll progress bar (`#rag-progress`), button ripple and spark bursts. Idempotent: it cleans up its previous listeners on each rerun |
| `inject_sidebar_state(summaries)` | Emits the group icon CSS (`_ICON_CSS`) and the live pill text (`summary::after{content:"…"}`) |
| `_GROUP_ICONS` | Maps sidebar group key → icon name |

### 7.3 `ui/views.py`

| Function | Renders | Key internals |
|---|---|---|
| `topbar()` | Header: logo mark, animated title, typewriter line, network canvas, method legend | `items` list drives the three legend chips; `phrases` array is the typewriter text |
| `pipeline(...)` | Four-step strip with animated data packets | `steps` list; "Retrieve" takes its colour from `MODE[family]`; units have long/short forms (`.ul` / `.us`) for narrow widths |
| `chunks_view(...)` | Filter box, timeline strip, **chunk list + reader pane** | Data passed as JSON (`D.c[i] = {id,s,e,t,p,x}`: `p` = chars shared with previous chunk, `x` = chars shared with next). Reader pane is built in JS (`select(i)`) |
| `embeddings_view(...)` | Shape summary, PCA scatter on `<canvas>`, vector heat-strip, nearest neighbours | PCA (via SVD) and top-3 cosine neighbours are computed **in Python**; JS only draws |
| `results_view(...)` | Query tokens, ranked cards, sticky explainer + rank-journey chart, sortable table | Explainer text depends on `fam` (Keyword / Semantic / Hybrid). Table sorting uses FLIP animation |
| `ask_prompt()` | Empty state with a radar animation | |
| `chunk_color(i, n)` | Stable per-chunk hue used by timeline, map and rank chart | **Duplicated in JS** (`col`) inside `chunks_view` and `embeddings_view`; keep the formula identical |
| `MODE` | `{"Keyword": (colour, ink, icon), …}` | One place that defines each method's colour and icon |

### 7.4 `ui/icons.py`

- `_PATHS`: dict `icon-name -> inner SVG markup` (Lucide icons, 24×24, stroke-based).
- `icon(name, size=18, cls="", stroke=2)`: inline `<svg>` that inherits `currentColor`. Use inside HTML strings.
- `mask_url(name)`: CSS `url(data:…)` for use with `mask`, so CSS can paint the icon in any colour (used for tab icons and the reset button).
- `bg_url(name, color)`: coloured SVG as a CSS **background image** (used for sidebar group icons, which sit on a separate tinted square).

---

## 8. Recipes: step by step how to add or change things

### 8.1 Add a new embedding backend

**Files:** `rag/embeddings.py`, `app.py`

1. In `rag/embeddings.py` add a class that follows the [embedder interface](#52-embeddingspy) (`name`, `fit_transform`, `transform_query`, rows L2-normalised via `_norm`).
2. Register it in `get_embedder()`:
   ```python
   if backend == "openai":
       return OpenAIEmbedder(model_name)
   ```
3. In `app.py`, inside `group("embed", …)`:
   - add `"openai"` to the `st.selectbox("Backend", [...])` list;
   - add a label to its `format_func` dict;
   - if it needs a model picker, extend the `if backend == "neural":` block (or add one like it).
4. Nothing in `ui/` changes: the pill shows `str(backend).upper()` and the Embeddings tab reads `semantic.matrix` and `semantic.backend_name`.

> `build_indexes` is cached on `(texts, backend, model_name)`. If your backend depends on another setting (e.g. an API key or a dimension count), **add it to that function's arguments** or the cache will return stale vectors.

### 8.2 Add a new retrieval method

Example: "MMR" or a weighted hybrid. This one touches the most files because every method has its own colour, icon, explainer and score bar.

**Files:** new `rag/<name>.py`, `rag/__init__.py`, `app.py`, `ui/views.py`, `ui/theme.py` (and `ui/icons.py` if you want a new icon)

1. **Logic.** Create `rag/my_search.py`:
   ```python
   import numpy as np
   class MySearch:
       def __init__(self, keyword, semantic, **opts): ...
       def scores(self, query: str) -> np.ndarray:    # one score per chunk, higher = better
           ...
   ```
   Export it in `rag/__init__.py`.
2. **App wiring (`app.py`):**
   - add the label to the `st.radio("Method", [...], key="mode")` list, e.g. `"Weighted (alpha)"`. **The first word must be unique** (`"Weighted"`);
   - add it to `PILL_MODE` (`"Weighted": "Wtd"`) so the sidebar pill reads well;
   - add it to the two dictionaries in the Ask tab: `main = {...}` and `label = {...}`;
   - instantiate it next to `hybrid = HybridSearch(...)` and compute its scores for the query.
3. **Colour and icon (`ui/views.py`):** add an entry to `MODE`:
   ```python
   "Weighted": ("var(--wt)", "var(--wt-ink)", "sliders-horizontal"),
   ```
   (`MODE` feeds the pipeline strip, the results header and card accents.)
4. **Colour tokens (`ui/theme.py`):** add `--wt` and `--wt-ink` to `TOKENS`.
5. **Results page (`ui/views.py → results_view`):**
   - the explainer: add an `elif fam == "Weighted":` branch that builds the `explain` HTML;
   - `results_view` currently receives `kw`, `sem`, `rrf` explicitly. To show a fourth bar, pass your array in, add it to `mx`, to the `bars` list and (optionally) to the rank chips, the rank-journey `cols`/`pos_x`, and the table;
   - `main` (what the cards rank by) is already generic.
6. **Header legend (optional):** add a chip to `items` in `topbar()`.
7. Icons: if you need a new one, see [8.9](#89-add-an-icon).

### 8.3 Change the chunking strategy

**Files:** `rag/chunking.py` (and nothing else if you keep the contract)

Keep returning `[{"id", "start", "end", "text"}, …]`:
- `id` = list index;
- `start`/`end` = offsets into **the same string you chunked** (they position blocks on the timeline; `app.py` uses `chunks[-1]["end"]` as the document length).

Other places that assume things about chunks:
- `app.py → overlap_len(i)` finds the repeated part by matching the **end of chunk *i-1*** with the **start of chunk *i***. If your strategy has no overlap it simply returns 0; if you add a different notion of overlap (e.g. overlapping sentences), this function is where to adapt.
- The Chunk size slider is passed as `size` and also used for the length bars in the chunk list.
- If you add a new parameter (e.g. "split on: sentence / paragraph"), follow [8.4](#84-add-a-sidebar-control) and pass it to `chunk_text(...)` in `app.py`.

### 8.4 Add a sidebar control

**Files:** `app.py` (optionally `ui/theme.py` for a pill, which usually isn't needed)

1. Add a default to `DEFAULTS` (this also makes **Reset settings** restore it):
   ```python
   DEFAULTS = {..., "min_len": 0}
   ```
2. Create the widget inside the right `group(...)` block with a **key equal to the DEFAULTS key**, and **without** a `value=`/`index=` argument. Defaults come from `session_state`; passing both makes Streamlit log a warning:
   ```python
   with group("chunk", "Chunking"):
       ...
       min_len = st.slider("Minimum chunk length", 0, 300, step=10, key="min_len")
   ```
3. Use the value later in the script (e.g. pass it to `chunk_text`).
4. If its allowed range depends on another widget (like overlap depends on chunk size), clamp the stored value **before** creating the widget, as the overlap slider does:
   ```python
   if st.session_state.get("overlap", 0) > chunk_size // 2:
       st.session_state["overlap"] = chunk_size // 2
   ```

To change a default value only, edit `DEFAULTS`.

### 8.5 Add a new sidebar group

**Files:** `app.py`, `ui/theme.py`, `ui/icons.py`

1. `app.py`: add `with group("filters", "Filters"):` and put widgets inside.
2. `app.py`: add its pill text to the dict passed to `inject_sidebar_state({... "filters": "3 on"})`.
3. `ui/theme.py`: add `"filters": "<icon-name>"` to `_GROUP_ICONS`.
4. `ui/icons.py`: make sure that icon exists in `_PATHS` ([8.9](#89-add-an-icon)).

(`group()` creates a keyed container named `grp_<key>`; the CSS in `_ICON_CSS` targets `.st-key-grp_<key>`.)

### 8.6 Add a new tab

**Files:** `app.py`, `ui/views.py`, `ui/theme.py`

1. `app.py`: extend `st.tabs([...])` with a fourth label and add `with tab4:` that calls your new view.
2. `ui/views.py`: write the view ([8.7](#87-build-a-new-animated-component)).
3. `ui/theme.py → GLOBAL_CSS`: tab icons are assigned by position. Add one more rule next to the others:
   ```css
   [role="tablist"] > [role="tab"]:nth-child(4){ --i:__ICON4__; }
   ```
   and add the matching `.replace("__ICON4__", mask_url("your-icon"))` at the end of the `GLOBAL_CSS` definition.

### 8.7 Build a new animated component

**Files:** `ui/views.py` (+ one call in `app.py`)

Template:

```python
def my_view(items):
    css = """
    .box{ padding:18px; animation:rise .6s var(--ease) backwards; }
    .big{ font-size:28px; font-weight:800; color:var(--ink); }
    """
    body = f"""
    <div class="box surf tilt">
      <div class="big mono"><span data-count="{len(items)}">0</span></div>
      <div id="out"></div>
    </div>"""
    js = r"""
    const D = __DATA__;
    D.items.forEach((t, i) => {
      const el = document.createElement('div'); el.textContent = t;      // textContent = safe for user text
      el.style.animation = 'pop .4s var(--spring) backwards'; el.style.animationDelay = i*60 + 'ms';
      $('#out').appendChild(el);
    });
    fit();                                                               // re-measure after changing the DOM
    """.replace("__DATA__", _json({"items": items}))
    render(body, height=160, css=css, script=js)
```

Rules that matter:
- Use `.replace("__DATA__", …)` for data, **not** an f-string or `%` formatting, because JS/CSS are full of `{}` and `%`.
- Put CSS in a normal string, JS in a raw string (`r"""`).
- Available for free: classes `.surf` (card), `.tilt` (hover lift + tilt), `.mono` (tabular numbers), `.ripple`; attributes `data-count="123" data-dec="2" data-delay="200"` for count-up numbers; keyframes listed in [9.4](#94-animation-conventions); the JS helpers listed in [7.1](#71-how-a-component-works).
- `height=` is only a first-paint guess; the component resizes itself ([10.1](#101-component-sizing-the-most-fragile-part)). Call `fit()` yourself after you add or remove content in JS.
- **Escape user text.** In Python use `html.escape(...)` (`H.escape` in `views.py`); in JS use `textContent`, not `innerHTML`.
- Don't use `vh` units or fixed heights inside components (the frame's height follows the content, so `vh` would feed back on itself).
- Respect reduced motion: wrap JS-driven animation in `if (!REDUCED)`.

### 8.8 Add a column to the scoring table

**Files:** `ui/views.py` (`results_view`)

Three places, kept in the same order:
1. `cols_def`: the header labels list.
2. The `trs.append(...)` row builder: add a `<td data-v="<sortable number>">…</td>` in the same position. `data-v` is what sorting reads.
3. In the JS at the bottom: `asc = (sortCol === c) ? !asc : (c === 2 || c === 4 || c === 0)` decides which columns sort **ascending first** (rank columns and the chunk id). Add your column index if it should too.

If the new value is not yet passed in, add a parameter to `results_view` and a matching argument at the call in `app.py`.

### 8.9 Add an icon

**Files:** `ui/icons.py`

1. Open the icon on https://lucide.dev/icons (e.g. `sliders-horizontal`), click **Copy SVG**.
2. Paste **only the inner elements** (the `<path …/>`, `<circle …/>` etc., not the `<svg>` wrapper) as a new entry in `_PATHS`:
   ```python
   "bookmark": '<path d="m19 21-7-4-7 4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v16z"/>',
   ```
3. Use it: `icon("bookmark", 18)` in HTML, `mask_url("bookmark")` / `bg_url("bookmark", "#fff")` in CSS.

### 8.10 Change the theme (colours, fonts)

**Files:** `ui/theme.py`, `.streamlit/config.toml`, plus a few hard-coded spots

- **Main palette:** `TOKENS` in `ui/theme.py` (`--bg`, `--ink`, `--line`, `--text`, `--muted`, and the semantic colours `--kw`, `--sem`, `--hyb`, `--ov` with their `*-ink` text variants). Both the page and every component read these.
- **Streamlit's own widget colours** (slider fill, focus rings): `.streamlit/config.toml` → `[theme]` (`primaryColor` should match `--ink`).
- **Fonts:** swap the files in `static/fonts/`, update the `@font-face` rules in `FONT_FACE`, and update `--ui` / `--read` in `TOKENS`.
- **Colours that are written out literally** (search for these when re-theming): the sidebar background `#fbfcfe` and hover tints in `GLOBAL_CSS`; the network colours (`COL` array) in `topbar()`'s script; the spark colours (`COLORS`) in `_PARENT_FX`; canvas colours in `embeddings_view`'s script; the per-chunk hue formula in `chunk_color()` and its two JS copies.

### 8.11 Change the brand name or logo

**Files:** `static/logo.png`, `static/logo_mark.png`, `static/favicon.png`, `ui/views.py`, `app.py`

- Header title: the `words = ["RAG", "Explainer"]` list in `topbar()`.
- Browser tab title: `st.set_page_config(page_title=…)` in `app.py`.
- Sidebar logo is a **PNG** (`st.logo`). Regenerate it after renaming. Example with Playwright (`pip install playwright && playwright install chromium`), run from the project root so `ui.icons` imports:
  ```python
  import asyncio, base64
  from playwright.async_api import async_playwright
  from ui.icons import icon

  font = base64.b64encode(open("static/fonts/plus-jakarta-sans-latin-wght-normal.woff2","rb").read()).decode()
  html = f"""<style>@font-face{{font-family:J;src:url(data:font/woff2;base64,{font});font-weight:200 800}}
  body{{margin:0;background:transparent;font-family:J}}</style>
  <div style="display:inline-flex;align-items:center;gap:12px;padding:4px">
    <div style="width:44px;height:44px;border-radius:13px;background:#1d2a6d;display:grid;place-items:center;color:#fff">{icon('scan-search',23,stroke=1.9)}</div>
    <div style="font-weight:800;font-size:27px;letter-spacing:-.035em;color:#141b34">YOUR NAME</div></div>"""
  async def main():
      async with async_playwright() as p:
          b = await p.chromium.launch(); pg = await b.new_page(device_scale_factor=3)
          await pg.set_content(html); await pg.wait_for_timeout(300)
          await (await pg.query_selector("div")).screenshot(path="static/logo.png", omit_background=True)
          await b.close()
  asyncio.run(main())
  ```
  Do the same (mark only) for `logo_mark.png` and `favicon.png`.

### 8.12 Support another upload file type

**Files:** `app.py`, `rag/utils.py`

1. `app.py`: add the extension to `st.file_uploader("File", type=[...])`.
2. `app.py`: in the `if up:` block, route it to a reader (the existing code chooses `read_pdf` for `.pdf` and decodes everything else as UTF-8).
3. `rag/utils.py`: add `read_docx(file) -> str` (or similar) returning plain text. Keep the `try/except` around it in `app.py`, because unreadable files should show a message, not a stack trace.

### 8.13 Change the sample document or suggestion chips

- Document: replace `sample_text.txt` (plain text, any length).
- Chips: edit `SUGGESTIONS` in `app.py`. They only appear when the source is "Sample text"; choose questions that suit the new text.

### 8.14 Add a download button for results

**Files:** `app.py` (Ask & Retrieve tab, right after `views.results_view(...)`)

```python
import pandas as pd
df = pd.DataFrame({
    "chunk": range(len(chunks)), "bm25": kw, "bm25_rank": res["kw_rank"],
    "cosine": sem, "semantic_rank": res["sem_rank"], "rrf": rrf, "text": texts,
}).sort_values("rrf", ascending=False)
st.download_button("Download scores (CSV)", df.to_csv(index=False), "scores.csv", "text/csv")
```

Style it by adding a keyed rule in `GLOBAL_CSS` if you want it to match the chips (`.stButton` rules cover `st.button` only).

---

## 9. Design system

### 9.1 Colour carries meaning

| Colour | Variable | Meaning (use it only for this) |
|---|---|---|
| Amber | `--kw` / `--kw-ink` | Keyword search (BM25) |
| Violet | `--sem` / `--sem-ink` | Semantic search (cosine) |
| Teal | `--hyb` / `--hyb-ink` | Hybrid (RRF) |
| Red | `--ov` / `--ov-ink` | Text repeated by chunk overlap |
| Navy | `--ink` | Neutral UI (buttons, active states, ranks) |
| Per-chunk hue | `chunk_color(i, n)` | Identity of a chunk across timeline, map and rank chart |

`*-ink` variants are darker versions for **text** on white (contrast).

### 9.2 Typography

- **UI:** Plus Jakarta Sans (`--ui`), weights 500–800.
- **Document text** (anything that is *the user's content*: chunk text, results, previews): Source Serif 4 (`--read`). The rule: sans = interface, serif = document.
- Numbers use `.mono` (tabular figures) so count-ups don't jitter.

### 9.3 Layout principles

- Designed for about **800 px of content width** (a laptop with the sidebar open) and up. Check any new component at that width.
- Responsive rules are CSS `@media` queries **inside each component**, based on the *iframe's* width, not the window's.
- Vertical rhythm in the main column is `gap: .7rem` (set in `GLOBAL_CSS`).

### 9.4 Animation conventions

Keyframes in `BASE_CSS` (available in every component): `rise` (enter), `pop` (spring in), `shimmer`, `float`, `spin`, `pulse` (attention ring), `fillbar` (bars grow), `draw` (SVG stroke draw), `rip` (ripple).

- Easings: `var(--ease)` for smooth moves, `var(--spring)` for overshoot.
- **Staggering:** set `animation-delay` per item (`i * 60ms`). Cap the index (`min(i, 14)`) so long lists don't wait seconds.
- Elements with `.tilt` use `transform` for the hover effect, so their entrance animation must use `animation-fill-mode: backwards` (not `both`), otherwise the finished animation freezes the transform and the tilt stops working. `BASE_CSS` enforces this for `.tilt`.
- `prefers-reduced-motion` is honoured by CSS (animations/transitions shortened to ~0) and by JS (`REDUCED`).
- Page-level effects (cursor glow, progress bar, click sparks) live in `_PARENT_FX` in `ui/theme.py`.

---

## 10. Rules and gotchas (read before editing)

### 10.1 Component sizing (the most fragile part)

Streamlit gives each iframe component a **fixed-height wrapper** (`flex: 0 0 <height>px`). Components therefore resize themselves (`fit()` in `BASE_JS`):

1. measure `document.body.getBoundingClientRect().height` (not `scrollHeight`, which can never shrink);
2. set the iframe's height **and** its Streamlit wrapper's `height`, `min-height` and `flex` with `!important`;
3. repeat on `ResizeObserver`, window resize, font load, and a light poll as a safety net.

Consequences for you:
- Don't use `vh`/`100%` heights inside a component and don't make `body` taller than its content.
- If you change `fit()`, test: load wide → shrink the window → widen again, and confirm there are neither gaps nor overlaps.
- If a future Streamlit removes `components.v1.html`, `_embed()` switches to `st.iframe(height="content")`, which sizes itself natively.

### 10.2 Components are one-way (Python → browser)

Clicking a chunk in the reader, sorting the table, hovering the map: all of that is JavaScript inside the iframe. **Python does not know it happened.** If you need a click to change Python state (e.g. "use this chunk as the query"), use one of:
- a native Streamlit widget next to the component (simplest);
- a bidirectional custom component (`streamlit.components.v1.declare_component`), which is a larger piece of work.

### 10.3 Widgets with keys

- Set defaults in `DEFAULTS` (copied to `session_state` at the top); do **not** also pass `value=`/`index=`.
- When a widget's range depends on another widget, clamp its stored value first ([8.4](#84-add-a-sidebar-control)).
- Callbacks (`on_click=`) run *before* the next rerun, which is why `reset_settings()` and the suggestion chips work by writing to `session_state`.

### 10.4 Escaping and safety

User text (document, query) ends up in HTML. It must always go through `html.escape` (Python) or `textContent` (JS). `highlight_html()` already escapes. `_json()` escapes `</` so data can't close a `<script>` tag. Never `unsafe_allow_html` with raw user text.

### 10.5 Caching

`build_indexes` uses `st.cache_resource`, keyed on the chunk texts + backend + model. Changing chunk size/overlap changes the texts, so it rebuilds; changing only the mode or top-k does not. Anything new that affects the vectors must become an argument of this function.

### 10.6 Known limits (inherited from the retrieval design)

- LSA needs at least 2 distinct terms and 2 chunks; a document with one repeated word can't be embedded. The app shows a readable error instead of crashing.
- LSA dimension count is bounded by the number of chunks, so tiny documents give 2–3 dimensions.
- BM25 rank is meaningless for chunks with score 0 (shown as "–" and drawn in the "no match" lane).
- PDF upload is text-only (no OCR).
- Embeddings tab: the PCA map needs at least 3 chunks.
- The scoring table renders the top 60 rows (`show_rows` in `results_view`).

### 10.7 Version notes

- `st.logo` needs Streamlit ≥ 1.35; keyed containers (`st.container(key=…)`) ≥ 1.39. Without them the app still runs (no sidebar logo / group icons / pills).
- `requirements.txt` says `streamlit>=1.33`. For production consider pinning an upper bound (for example `streamlit>=1.40,<2`) because the CSS in [Section 11](#11-streamlit-version-sensitive-selectors) targets Streamlit's internal markup.
- Python 3.9+ (3.12 used in development).

---

## 11. Streamlit-version-sensitive selectors

Everything under `ui/views.py` lives in isolated iframes and is **immune** to Streamlit upgrades. The only fragile code is the CSS in `GLOBAL_CSS` (in `ui/theme.py`) that restyles Streamlit's own widgets. If an upgrade changes how the sidebar, tabs or buttons look, check these selectors first:

| Feature | Selectors it depends on |
|---|---|
| Sidebar width, padding, scrolling | `[data-testid="stSidebar"]`, `stSidebarContent`, `stSidebarUserContent`, `stSidebarHeader` |
| Sidebar groups (icon / title / pill / chevron row) | `[data-testid="stExpander"] summary`, `summary > span:first-child` (flattened with `display:contents`), `stExpanderDetails` |
| Group icons and pills | keyed container class `.st-key-grp_<key>` |
| Pinned footer | `[data-testid="stLayoutWrapper"]:has(> .st-key-sb_footer)` (sticky) |
| Reset button | `.st-key-reset` |
| Segmented tabs | `[role="tablist"]`, `[role="tab"]`, `.react-aria-SelectionIndicator` (Streamlit ≥ ~1.5x); `[data-baseweb="tab-highlight"]` is kept for older versions |
| Chip buttons | `.stButton > button` and its inner `p` |
| Main column spacing | `[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"]` |
| Background layering | `.stApp`, `stAppViewContainer`, `stMain` (made transparent) and `.stApp::before` (`z-index:-1`) |

**Do not** set `position` on `stAppViewContainer`/`stApp`: overriding it broke Streamlit's viewport sizing once (the sidebar stopped scrolling). To inspect the current markup: open the page, right-click the element → Inspect, and look for the `data-testid` attributes.

---

## 12. Testing checklist

**Quick logic test without a browser** (Streamlit's `AppTest`):

```python
from streamlit.testing.v1 import AppTest

at = AppTest.from_file("app.py", default_timeout=60).run()
at.radio(key="mode").set_value("Hybrid (RRF)").run()
at.text_input(key="query").set_value("Why repeat text between pieces?").run()
assert not at.exception, [e.value for e in at.exception]

at.slider(key="chunk_size").set_value(100).run()     # overlap must clamp, not crash
at.button(key="reset").click().run()                 # defaults restored
```

(`AppTest` runs the Python but not the browser, so it cannot see CSS or the JavaScript inside components.)

**Before shipping a UI change, check by eye:**

- [ ] Normal window (~1280 px) **and** a narrow one (~1000 px) **and** a wide one: no overlapping or clipped components, no gaps
- [ ] Resize the window wider after loading: components shrink back (no leftover blank space)
- [ ] All three modes: Keyword, Semantic, Hybrid
- [ ] Sidebar: groups open/close, pills update, footer pinned at the bottom, *Reset settings* works
- [ ] Tiny document (1 chunk), document with a single repeated word, a query with only stop-words, a query with zero matches
- [ ] Text containing `<script>`, `&` and quotes (should display as text)
- [ ] Browser console is free of errors (fonts are self-hosted, so even offline there should be none)
- [ ] OS "reduce motion" setting on: animations are minimal

For automated visual checks, Playwright works well: start `streamlit run app.py --server.headless true`, open the page, then reach inside components with `frame = await iframe_element.content_frame()` and query their DOM (`frame.locator(".row")`, `frame.fill("#q", "bm25")`, …).

---

## 13. Troubleshooting

| Symptom | Likely cause and fix |
|---|---|
| Fonts look like Arial / Times | App not started from the project folder, or `enableStaticServing` not applied. Run `streamlit run app.py` from inside `rag_explainer/` and check `curl localhost:8501/app/static/fonts/plus-jakarta-sans-latin-wght-normal.woff2` returns 200 |
| A component is cut off, or two components overlap | The sizing mechanism ([10.1](#101-component-sizing-the-most-fragile-part)) isn't running: look for JS errors in the browser console, or an edit to `fit()` |
| Big blank gap under a component | Same mechanism, shrink direction; or you set a fixed/`vh` height inside the component |
| Sidebar icons/pills/footer missing | Streamlit older than 1.39 (no keyed containers), or the selectors in [Section 11](#11-streamlit-version-sensitive-selectors) changed |
| Tabs look like plain underlined tabs | Tab markup changed; update the `[role="tab"]` rules ([Section 11](#11-streamlit-version-sensitive-selectors)) |
| "Neural" backend shows LSA | `sentence-transformers` missing or offline; check the terminal for `[embeddings] neural backend unavailable` |
| "Could not build the … index" error | Document too small/uniform for LSA (see [10.6](#106-known-limits-inherited-from-the-retrieval-design)); use a longer document or the TF-IDF backend |
| Scanned PDF gives no text | `pypdf` can't OCR; use a text-based PDF |
| Yellow Streamlit warning about "default value … Session State API" | A keyed widget was given both `value=` and a `session_state` value ([10.3](#103-widgets-with-keys)) |
| Console warning: `components.v1.html` is deprecated | Expected. The app falls back to `st.iframe` automatically if it is removed; set `RAG_UI_USE_ST_IFRAME=1` to test that path |
| A new JS feature does nothing | Open DevTools → select the component's iframe in the console context dropdown, then check for errors. Remember `BASE_JS` + your script run inside one `try/catch` that logs to the console |

---

## 14. Credits and licences

- Icons: [Lucide](https://lucide.dev), ISC licence.
- Fonts: Plus Jakarta Sans and Source Serif 4, SIL Open Font Licence 1.1, via [Fontsource](https://fontsource.org). See `static/LICENSES.txt`.
- Built with [Streamlit](https://streamlit.io), NumPy, pandas, scikit-learn, pypdf.