# MDIF — Metadata Driven Ingestion Framework

A metadata-first ingestion framework for the **Bronze / Silver / Gold** medallion layers.
Every pipeline is defined by **JSON metadata files** — no per-table code. Add a new source or table by dropping a metadata file; regenerate the workflow and a Lakeflow Job with a **For Each** task ingests all its tables in parallel.

## Project layout

```
MDIF/
├── metadata/                     <- ALL pipeline configuration lives here
│   ├── _templates/               <- copy these to onboard a new source/table
│   │   ├── _source_template.json
│   │   └── table_template.json
│   └── retail_sales/            <- one folder per source
│       ├── _source.json          <- source connection + targets + concurrency
│       ├── customers.json       <- one file per table
│       └── orders.json
├── framework/                    <- reusable framework code (no per-table logic)
│   ├── utils/                    <- logger, metadata_reader, col_standardization,
│   │                                dq_checks, writer (Delta merge/write), audit
│   ├── ingestion/                <- bronze.py, silver.py, gold.py
│   ├── runner/
│   │   └── table_runner.py       <- per-table task: bronze->silver->gold
│   └── orchestrator/
│       ├── discover_tables.py    <- job task 1: list table metadata as task value
│       └── workflow_generator.py <- creates/updates the job for a source
```

## Metadata model

* **Source** (`metadata/<source>/_source.json`): connection path, target catalog/schemas per layer, audit table, optional schedule, `max_concurrency`.
* **Table** (`metadata/<source>/<table>.json`):
  * `source` — format (csv/json/parquet/delta), path, options, incremental watermark
  * `bronze` — enable + write mode
  * `silver` — primary keys, snake_case standardization, casts, dedupe, DQ rules (not_null / regex), merge
  * `gold`  — dim/fact target name, SCD type 1 or 2, business keys, tracked columns

## How a source flows through MDIF

1. **Author metadata** — copy the templates into `metadata/<new_source>/`, one `_source.json` and one `<table>.json` per table.
2. **Generate the workflow** — run the workflow generator with the source folder name:
   `python framework/orchestrator/workflow_generator.py --source retail_sales`
   It validates every metadata file and creates/updates job `mdif_<source>`:

```
discover_tables ──> ingest_tables (For Each over the source's tables, parallel)
                        └─> run_table: table_runner.py --source <s> --table {{input}}
                              bronze -> silver -> gold (per table metadata)
```

3. **Run the job** (or let its schedule fire). Each table lands in:
   * Bronze: `workspace.mdif_bronze.<source>_<table>` (raw + `_mdif_batch_id`, `_mdif_ingest_ts`, `_mdif_source_file`)
   * Silver: `workspace.mdif_silver.<source>_<table>` (+ `<table>_rejected` for DQ failures)
   * Gold: `workspace.mdif_gold.<dim_or_fact>` (SCD1 merge or SCD2 history)
4. **Audit** — every layer run appends a row to `workspace.mdif_gold.mdif_ingestion_audit` (source, table, layer, status, row counts, error, job/run ids).

Adding a table later needs **no job edit**: drop the new `<table>.json` in the source folder — the discover task picks it up on the next run. Re-run the generator only to apply `_source.json` changes (schedule, concurrency, targets).

## Demo source

`retail_sales` ingests the Retail Snowflake project's `customers.csv` / `orders.csv` (copied to `/Volumes/workspace/default/mdif_demo_files/retail/`) end-to-end: bronze -> silver (standardization, casts, DQ) -> gold (`dim_customers` SCD2, `fact_orders` SCD1).

## Serverless notes

* All jobs run on serverless (`environments: client 2`); no clusters to manage.
* Framework modules import directly from `/Workspace/.../MDIF/framework` via `sys.path` — workspace files are readable by compute.
