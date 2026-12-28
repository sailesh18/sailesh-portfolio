# Databricks notebook source
"""MDIF Bronze per-table task (one For Each iteration).

Runs landing -> raw_trusted for a single table, driven entirely by the
bronze metadata JSON files. Each step is audited; a failure is audited,
logged and re-raised so the job iteration fails loudly.

Usage (as a job spark_python_task):
    python table_runner.py --source retail_sales --table customers \
        [--steps landing,raw_trusted] [--layer-root /Workspace/.../MDIF/bronze]
"""

# COMMAND ----------
import argparse
import sys
from datetime import datetime

DEFAULT_LAYER_ROOT = (
    "/Workspace/Users/saileshbattlenet@gmail.com/"
    "sailesh-portfolio/Projects/Data Engineering/MDIF/bronze"
)
# COMMAND ----------


def bootstrap(layer_root: str) -> None:
    """Make the bronze framework package importable from the workspace folder."""
    if layer_root not in sys.path:
        sys.path.insert(0, layer_root)
# COMMAND ----------


def main() -> int:
    parser = argparse.ArgumentParser(description="MDIF bronze table runner")
    parser.add_argument("--source", required=True, help="Source folder name under bronze/metadata/")
    parser.add_argument("--table", required=True, help="Table metadata name (file stem)")
    parser.add_argument("--steps", default="landing,raw_trusted",
                        help="Comma-separated bronze steps to run")
    parser.add_argument("--layer-root", default=DEFAULT_LAYER_ROOT)
    parser.add_argument("--run-as-date", default="",
                        help="YYYY-MM-DD: treat this run as of that past date (empty = today)")
    args = parser.parse_args()

    bootstrap(args.layer_root)

    from framework.utils import audit as audit_mod
    from framework.utils.logger import get_logger
    from framework.utils.metadata_reader import MetadataError, load_source, load_table
    from framework.ingestion.landing import run_landing
    from framework.ingestion.raw_trusted import run_raw_trusted

    log = get_logger(f"mdif.bronze.runner.{args.source}.{args.table}")

    try:
        src = load_source(args.layer_root, args.source)
        tbl = load_table(args.layer_root, args.source, args.table)
    except MetadataError as exc:
        raise RuntimeError(f"metadata error for {args.source}.{args.table}: {exc}")

    if not tbl.get("enabled", True):
        log.info(f"table '{args.table}' disabled in metadata, nothing to do")
        return 0

    from pyspark.sql import SparkSession
    spark = SparkSession.builder.getOrCreate()
    ctx = audit_mod.get_run_context(spark)
    if args.run_as_date:
        try:
            datetime.strptime(args.run_as_date, "%Y-%m-%d")
        except ValueError:
            raise ValueError(
                f"run_as_date must be YYYY-MM-DD, got '{args.run_as_date}'")
        ctx["run_as_date"] = args.run_as_date

    step_funcs = {"landing": run_landing, "raw_trusted": run_raw_trusted}
    requested = [s.strip() for s in args.steps.split(",") if s.strip()]

    log.info(f"running bronze {args.source}.{args.table} steps={requested}")
    for step in requested:
        try:
            result = step_funcs[step](spark, src, tbl, ctx)
            status = "skipped" if result.get("skipped") else "success"
            audit_mod.write_audit(spark, src["audit"], {
                "source": args.source, "table": args.table,
                "layer": "bronze", "step": step, "status": status,
                "rows_read": result.get("rows_read", 0),
                "rows_written": result.get("rows_written", 0),
                "rows_rejected": result.get("rows_rejected", 0),
                "error": "", **ctx,
            })
        except Exception as exc:
            log.error(f"bronze step '{step}' failed: {type(exc).__name__}: {exc}")
            audit_mod.write_audit(spark, src["audit"], {
                "source": args.source, "table": args.table,
                "layer": "bronze", "step": step, "status": "failed",
                "rows_read": 0, "rows_written": 0, "rows_rejected": 0,
                "error": f"{type(exc).__name__}: {exc}", **ctx,
            })
            raise

    log.info(f"done: bronze {args.source}.{args.table}")
    return 0


if __name__ == "__main__":
    # NOTE: no sys.exit() - spark python tasks run under IPython, where
    # SystemExit (even 0) is reported as a task failure.
    main()
