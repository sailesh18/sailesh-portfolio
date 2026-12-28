# Databricks notebook source
"""MDIF Gold per-table task (one For Each iteration).

Materializes a single reporting table, driven entirely by the gold metadata
JSON files. The step is audited; a failure is audited, logged and re-raised
so the job iteration fails loudly.

Usage (as a job spark_python_task):
    python table_runner.py --source retail_sales --table rpt_customer_orders \
        [--layer-root /Workspace/.../MDIF/gold]
"""

# COMMAND ----------
import argparse
import sys
from datetime import datetime

DEFAULT_LAYER_ROOT = (
    "/Workspace/Users/saileshbattlenet@gmail.com/"
    "sailesh-portfolio/Projects/Data Engineering/MDIF/gold"
)
# COMMAND ----------


def bootstrap(layer_root: str) -> None:
    """Make the gold framework package importable from the workspace folder."""
    if layer_root not in sys.path:
        sys.path.insert(0, layer_root)
# COMMAND ----------


def main() -> int:
    parser = argparse.ArgumentParser(description="MDIF gold report runner")
    parser.add_argument("--source", required=True, help="Source folder name under gold/metadata/")
    parser.add_argument("--table", required=True, help="Report metadata name (file stem)")
    parser.add_argument("--layer-root", default=DEFAULT_LAYER_ROOT)
    parser.add_argument("--run-as-date", default="",
                        help="YYYY-MM-DD: treat this run as of that past date (empty = today)")
    args = parser.parse_args()

    bootstrap(args.layer_root)

    from framework.utils import audit as audit_mod
    from framework.utils.logger import get_logger
    from framework.utils.metadata_reader import MetadataError, load_source, load_table
    from framework.ingestion.report import run_report

    log = get_logger(f"mdif.gold.runner.{args.source}.{args.table}")

    try:
        src = load_source(args.layer_root, args.source)
        tbl = load_table(args.layer_root, args.source, args.table)
    except MetadataError as exc:
        raise RuntimeError(f"metadata error for {args.source}.{args.table}: {exc}")

    if not tbl.get("enabled", True):
        log.info(f"report '{args.table}' disabled in metadata, nothing to do")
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

    log.info(f"running gold report for {args.source}.{args.table}")
    try:
        result = run_report(spark, src, tbl, ctx)
        audit_mod.write_audit(spark, src["audit"], {
            "source": args.source, "table": args.table,
            "layer": "gold", "step": "report", "status": "success",
            "rows_read": result.get("rows_read", 0),
            "rows_written": result.get("rows_written", 0),
            "rows_rejected": result.get("rows_rejected", 0),
            "error": "", **ctx,
        })
    except Exception as exc:
        log.error(f"gold report failed: {type(exc).__name__}: {exc}")
        audit_mod.write_audit(spark, src["audit"], {
            "source": args.source, "table": args.table,
            "layer": "gold", "step": "report", "status": "failed",
            "rows_read": 0, "rows_written": 0, "rows_rejected": 0,
            "error": f"{type(exc).__name__}: {exc}", **ctx,
        })
        raise

    log.info(f"done: gold {args.source}.{args.table}")
    return 0


if __name__ == "__main__":
    # NOTE: no sys.exit() - spark python tasks run under IPython, where
    # SystemExit (even 0) is reported as a task failure.
    main()
