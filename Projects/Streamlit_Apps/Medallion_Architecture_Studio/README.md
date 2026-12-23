# Medallion Architecture Studio

A visual designer for data pipelines - Bronze/Silver/Gold is only the default template. Draw any number of layers, name them, define what each does, connect the flow, and run it. An AI assistant on the right builds pipelines from plain language; every change is approved before the canvas redraws.

## What it does

* **Visual designer** - layer bands, sub-layers, sources, reports on an infinite canvas with zoom, pan, undo, search, fullscreen, and a lineage mode that traces a node source-to-report. Branch and merge freely (validated DAG).
* **AI assistant panel** (Genie-style, right side) - proposes layer/node/flow changes as ops; names are resolved to ids and every op is validated before apply. Applied changes redraw the canvas live.
* **Templates** - medallion (default), two-layer ELT, or blank. Designs save as reusable projects.
* **Run** - executes the flow in-app over a seeded sample source: landing keeps raw bytes, raw adds audit columns, raw-trusted dedupes and quarantines, cleanse/conform/enrich transform, model builds keys, aggregate rolls up, report computes KPIs. Node badges show rows loaded/rejected; failures are isolated to their downstream.
* **Versions** - restore points before each AI change, one-click rollback.

## Run locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

On Databricks Apps the design documents persist to a Unity Catalog volume (`workspace.default.medallion_arch_store`); without one it degrades gracefully to in-session storage.

## Layout

* `design.py` - the metadata model: layers / nodes / edges, ops, validation, templates, versions
* `ui/designer.py` - the canvas (iframe + hidden-textarea sync back to Python)
* `ui/aipanel.py` - the AI panel (chat + action cards + approval)
* `ai.py` - Unity Gateway client + design-aware prompts + op normalization
* `exec_engine.py` - topological DAG runner over pandas
* `store.py` - project persistence
