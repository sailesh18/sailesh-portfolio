# MDIF — Metadata Driven Ingestion Framework

A metadata-first ingestion framework organized as **three self-contained layers** (bronze / silver / gold). Each layer owns its own `framework/` (code) and `metadata/` (configuration), its own generator job, and its own per-source ingestion job. Adding a table or report needs no code — only a JSON metadata file.

## Project layout

```
MDIF/
├── bronze/
│   ├── framework/                <- bronze code (no per-table logic)
│   │   ├── utils/                <- logger, metadata_reader, col_standardization,
│   │   │                            writer (UC table + Delta path merge), audit,
│   │   │                            api_connector (built-in REST provider), xlsx_reader
│   │   ├── ingestion/           <- landing.py, raw_trusted.py
│   │   ├── runner/table_runner.py
│   │   └── orchestrator/         <- discover_tables.py, workflow_generator.py
│   └── metadata/
│       ├── _templates/          <- copy to onboard a new source/table
│       └── <source>/            <- one folder per source
│                                    (_source.json + one JSON per table)
├── silver/                       <- same shape; ingestion/clean.py + model.py,
│                                   runner/model_runner.py, utils/dq_checks.py
├── gold/                         <- same shape; ingestion/report.py
└── README.md
```

## Layers

### Bronze — landing + raw-trusted (two sublayers)

1. **landing** — reads a source in any format (csv / json / parquet / excel, a delta table, or an api endpoint, or a **custom notebook**) and converts it to **CSV** under `/Volumes/workspace/mdif_bronze/landing/<source>/<table>/` (a new file batch every load).
     * **excel** uses pandas/openpyxl when available, else the stdlib `xlsx_reader` (serverless ships no openpyxl).
     * **api** is fetched by `api_connector.py` — the built-in REST provider (currently the Angel One SmartAPI: TOTP login via Unity Catalog secrets, then candle / quote endpoints; credentials are read from the `workspace.angel_one` secret scope and never logged). Any table can opt in with format `api`.
     * **notebook** — a developer-written **custom notebook** handles any API the built-ins don't cover — one notebook per API family, since auth differs per API; `bronze/custom/custom_api_template.ipynb` is the generic starter. The table metadata names the notebook path and its base parameters; the bronze job's table iteration executes it via `dbutils.notebook.run`, passing the metadata parameters plus injected framework arguments: `_mdif_source` / `_mdif_table` / `_mdif_output_path` (the temp folder the notebook writes its raw CSV into, header row included) and — on past-date (`run_as_date`) runs — `_mdif_run_as_date` (YYYY-MM-DD), so a fetch can anchor at that day instead of now. The notebook fetches any API its own way and exits; the framework then stamps, lands and SCD2-loads the CSV like any other source (metadata shape in `bronze/metadata/_templates/notebook_table_template.json`). Swapping providers is just pointing the table JSONs at another notebook.
2. **raw-trusted** — converts landing CSV to **managed Unity Catalog tables** `workspace.mdif_bronze.<source>_<table>` (schema `mdif_bronze`), with **typed columns** (`infer_schema: true` infers types from the data; explicit `column_casts` still override) and **snake_case** column standardization, optional incremental watermark and dedupe on primary keys. Write mode is metadata-driven: `scd2` (default, type-2 history) | `merge` | `append` | `overwrite`. Tracked columns default to **every business column** (all except keys, audit stamps and SCD2 bookkeeping) — override with an explicit `scd2.tracked_columns` list.

Bronze assets live in the dedicated Unity Catalog schema **`workspace.mdif_bronze`** — the `landing` volume for raw CSVs plus one managed table per `<source>_<table>` for raw-trusted — grouped alongside `mdif_silver`, `mdif_gold`, and `mdif_audit`.

### Silver — clean + data modelling (two sublayers)

1. **clean** — reads the bronze raw-trusted UC table, applies `derived_columns` (Spark SQL expressions), `drop_columns`, dedupe on `primary_keys`, then **data quality rules** (`not_null`, `regex`); rejected rows are quarantined under `<table>_rejected/`. Valid rows are written as **Parquet files** to `/Volumes/workspace/mdif_silver/cleaned/<source>_<table>/` — a new file batch every load (file-zone semantics) — stamped with `_mdif_source` and `_mdif_ingest_ts`. Write mode: `append` (default) | `overwrite`. When the bronze table is SCD2, only its current rows are read and the SCD2 bookkeeping columns are dropped — history lives in the UC zones, not the file zones.
2. **models** — builds every **model object** (dimension or fact) defined by a JSON in `silver/metadata/<source>/models/`; the runner is fully generic — no modelling logic in code:
   * `model_name` — target table `workspace.mdif_silver.<model_name>`
   * `type` — `dimension` | `fact` (documentation)
   * `source.scope` — `self` (this source's cleaned tables, default) or `all` (every cleaned table in the volume)
   * `distinct_by` — grain columns; distinct applied before deriving (e.g. a dim's business key)
   * `columns` — output columns as `{name, expr}`; `expr` is any Spark SQL expression over the input columns; `{{source}}` substitutes the source name
   * `keys` — business / merge keys
   * `write_mode` — `scd2` (default: type-2 history; a new version is created when any tracked column changes — tracked columns default to every business column except keys, audit stamps and SCD2 bookkeeping, override with `scd2.tracked_columns`; unchanged rows are a no-op, so re-runs are idempotent) | `merge` | `append` | `overwrite`.

A full star schema is just a handful of such JSONs — one per dimension and fact, sharing `{{source}}` — with no modelling logic in code. Adding a dimension or fact is just another JSON in `models/`.

### Gold — reporting

Runs a metadata-defined SQL `query` and writes the result to `workspace.mdif_gold.<report_name>` with write_mode `scd2` (default, type-2 history on `merge_keys`; tracked columns default to every business column except keys and stamps) | `overwrite` | `append` | `merge`.

## Metadata model

**Minimal-metadata principle (Dec 29 2026):** only write down what deviates. Any field the framework can derive or that has a built-in default may be omitted from the JSON — the layer's metadata reader fills it in, and validators still check any value you do write:

* `source_name` / `table_name` / `model_name` default to their file or folder names
* all layer wiring has defaults: landing volume `/Volumes/workspace/mdif_bronze/landing`, raw-trusted targets `workspace.mdif_bronze`, bronze-from schema `workspace.mdif_bronze`, cleaned volume `/Volumes/workspace/mdif_silver/cleaned`, silver/gold targets `workspace.mdif_silver` / `workspace.mdif_gold`, audit table `workspace.mdif_audit.mdif_ingestion_audit`, `max_concurrency` 4
* bronze `connection` is optional — only `api` / path-based sources need it (the deployed sources are all custom-notebook sources and carry none)
* block-level defaults: bronze `landing` (enabled, append) and `raw_trusted` (enabled, standardize_columns, trim_strings, write_mode `scd2`), silver `clean` (dedupe, write_mode `append`), silver models (`source.scope: self`, `write_mode: scd2`), and `enabled: true` everywhere

So the deployed metadata is exactly its business content: bronze banking `_source.json` is `{"source_name": "banking", "trigger": {...}, "max_concurrency": 1}`; silver/gold `_source.json`s are `{}` or `{"max_concurrency": n}`. Each bronze table JSON declares its own `source.source_type` — the semantic kind of the source (`api`, `csv`, …); an `api` table names its fetch `notebook` (path, timeout, parameters) next to the label. The `_templates/` folders show the minimal starting shapes.

* **Source** (`<layer>/metadata/<source>/_source.json`) — source identity + config: `source_name` (defaults to the folder name; validated when present), an optional `connection` block, non-default layer targets / audit table, `max_concurrency` (default 4), and an optional **`trigger`** block that drives the job's scheduling / triggering:
  * `"trigger": {"cron_expression": "0 0 6 * * ?", "timezone_id": "Asia/Kolkata"}` — Quartz cron schedule
  * `"trigger": {"paths": ["/Volumes/<catalog>/<schema>/<volume>/dir/"], "wait_after_last_change_seconds": 60, "min_time_between_triggers_seconds": 300}` — **file-arrival triggers**, one per path (any arrival starts a run; paths must be a UC volume root or subpath; debounce waits for a batch to finish landing, cooldown caps run frequency)
  * cron and paths can be combined (either fires a run); `"paused": true` parks the job; omit the block or leave it `null` for a manual job. The generator translates the block into the job's `schedule` (cron-only) or `triggers` (file arrival) settings — re-run the layer generator to apply trigger changes.
* **Table / report** (one JSON per table or report):
  * bronze: `source` (`source_type` — the semantic kind: `csv` / `json` / `parquet` / `excel` / `delta` / `api` / `notebook` — plus a path for files, an `api` block (endpoint, symbol, symboltoken, exchange, interval, days) for the built-in connector, or a `notebook` block (path, timeout, parameters) for a custom fetch; **an `api` table with a `notebook` block is fetched by that notebook** — the label says what it is, the block says how), `landing` (enabled, write_mode: append = new files per load), `raw_trusted` (infer_schema, optional column_casts overrides, standardization, primary_keys, dedupe, write_mode: scd2 | merge | append | overwrite)
  * silver: `clean` (primary_keys, dedupe, derived_columns, drop_columns, dq_rules, write_mode: append = new parquet files per load | overwrite) — the pre-modelling cleaning spec
  * silver model object (`silver/metadata/<source>/models/<model>.json`): `model_name`, `type`, `source.scope`, `distinct_by`, `columns` ({name, expr} with `{{source}}` substitution), `keys`, `write_mode` (scd2 | merge | append | overwrite), `scd2.tracked_columns` (optional — default: every business column except keys, stamps and bookkeeping)
  * gold: `report` (query, write_mode: scd2 | overwrite | append | merge, merge_keys, scd2.tracked_columns)

## Jobs — one per layer per source

Each layer has a **generator job** (`mdif_bronze_generator`, `mdif_silver_generator`, `mdif_gold_generator`) that reads that layer's metadata and creates/updates the layer job:

```
mdif_<layer>_generator  (param mdif_source)
  └─ generate: <layer>/framework/orchestrator/workflow_generator.py --source <source>
       └─ creates/updates job mdif_<layer>_<source>:
            discover_tables -> ingest_tables  | clean_tables     | build_reports
                                 (For Each over tables, max_concurrency)
                                    └─ table_runner.py --table {{input}} --layer-root ...
            silver only: build_models (runner/model_runner.py) after clean_tables —
               runs every metadata-defined model object (models/*.json)
```

The layer jobs (`mdif_<layer>_<source>`) run and can be scheduled independently. Every layer job takes two parameters: `mdif_source` (its source) and `mdif_table` — empty (default) processes **all** of the source's tables; set to a single table name to process just that one (useful for re-ingesting one table). Re-run a generator to apply `_source.json` changes (trigger / schedule, concurrency); new table JSONs are picked up by the discover task on the next run.

Every generated job also takes a universal **`run_as_date`** parameter (YYYY-MM-DD, empty = normal run) — re-run the pipeline **as of a past date**. The generator bakes it into every task (`--run-as-date {{job.parameters.run_as_date}}`), the runners validate the format and stamp it on every audit row, and it reaches custom notebooks as `_mdif_run_as_date` so a fetch can anchor at that day instead of now — a re-fetch of an unchanged past record SCD2-merges as a no-op.

> **Run layer jobs sequentially.** The workspace caps concurrent job runs (5), and API providers may reject parallel logins/fetches — firing many layer jobs at once leaves runs failed mid-iteration. One bronze/silver/gold job at a time completes in ~1 minute.

## Current deployment — live market data

The framework is deployed on live NSE market data: 17 stocks across 8 sector sources (a bronze / silver / gold job per sector) plus market, news and fundamentals factor sources, feeding gold reports (`rpt_market_pulse`, `rpt_news_recent`) and an AI daily brief (job `mdif_gold_ai_brief`, 09:00 IST — a serving-endpoint LLM reads the gold tables and writes a markdown brief into `workspace.mdif_gold.market_brief`). Bronze jobs are scheduled through the morning (cron triggers in each source's `_source.json`); silver and gold run manually ahead of the brief (`"trigger": null`). All deployed metadata follows the minimal-metadata principle above — every default-valued field is omitted and filled in by the framework.

Every step of every run appends a row to `workspace.mdif_audit.mdif_ingestion_audit` — the saved query **MDIF Run Summary** shows the last 24h of it, the one-glance view of what every run did.

All deployment specifics — every job, notebook and schedule ID, provider details (Yahoo Finance symbol mapping, RSS news keys, quoteSummary metrics) and gotchas — live in the **`stocks`** user skill (`.assistant/skills/stocks`).

## Framework files as notebooks

Every framework `.py` carries `# %%` cell markers (percent format): open the folder in **VS Code** and each file renders cell-by-cell like a notebook — markers are plain comments, so imports and jobs are unaffected. Each file also has a generated `.ipynb` **twin** next to it (read-only source views for browsing inside Databricks; edit the `.py`, not the twin).

> **AI-assisted work on this project:** the `stocks` user skill (`.assistant/skills/stocks`) carries this README's operating knowledge — layer mechanics, metadata shapes, common tasks (add a stock / series / report), run and generator commands, and every gotcha and job ID — so an assistant loads it and works on MDIF correctly from the first message.

## Serverless notes

* Jobs run serverless (`environments: client "2"`); no clusters to manage.
* Framework modules import directly from `/Workspace/.../MDIF/<layer>/framework` via `sys.path`.
* `spark_python_task` runs under IPython: entrypoints use `main()` with `if __name__ == "__main__":` and no `sys.exit()`.
* On Spark Connect, `spark.read.load` / `DeltaTable.forName` are deferred — the framework's existence checks (`delta_path_exists`, `table_exists`) force a tiny action (LIMIT 1 count) before choosing MERGE vs append.
