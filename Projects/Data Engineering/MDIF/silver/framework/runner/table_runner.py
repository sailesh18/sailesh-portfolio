"""MDIF Silver per-table task (one For Each iteration).

Runs the modelling step for a single table, driven entirely by the silver
metadata JSON files. The step is audited; a failure is audited, logged and
re-raised so the job iteration fails loudly.

Usage (as a job spark_python_task):
    python table_runner.py --source retail_sales --table customers \
        [--layer-root /Workspace/.../MDIF/silver]
"""

import argparse
import sys

DEFAULT_LAYER_ROOT = (
    "/Workspace/Users/saileshbattlenet@gmail.com/"
    "sailesh-portfolio/Projects/Data Engineering/MDIF/silver"
)


def bootstrap(layer_root: str) -> None:
    """Make the silver framework package importable from the workspace folder."""
    if layer_root not in sys.path:
        sys.path.insert(0, layer_root)


def main() -> int:
    parser = argparse.ArgumentParser(description="MDIF silver table runner")
    parser.add_argument("--source", required=True, help="Source folder name under silver/metadata/")
    parser.add_argument("--table", required=True, help="Table metadata name (file stem)")
    parser.add_argument("--layer-root", default=DEFAULT_LAYER_ROOT)
    args = parser.parse_args()

    bootstrap(args.layer_root)

    from framework.utils import audit as audit_mod
    from framework.utils.logger import get_logger
    from framework.utils.metadata_reader import MetadataError, load_source, load_table
    from framework.ingestion.model import run_model

    log = get_logger(f"mdif.silver.runner.{args.source}.{args.table}")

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

    log.info(f"running silver model for {args.source}.{args.table}")
    try:
        result = run_model(spark, src, tbl, ctx)
        audit_mod.write_audit(spark, src["audit"], {
            "source": args.source, "table": args.table,
            "layer": "silver", "step": "model", "status": "success",
            "rows_read": result.get("rows_read", 0),
            "rows_written": result.get("rows_written", 0),
            "rows_rejected": result.get("rows_rejected", 0),
            "error": "", **ctx,
        })
    except Exception as exc:
        log.error(f"silver model failed: {type(exc).__name__}: {exc}")
        audit_mod.write_audit(spark, src["audit"], {
            "source": args.source, "table": args.table,
            "layer": "silver", "step": "model", "status": "failed",
            "rows_read": 0, "rows_written": 0, "rows_rejected": 0,
            "error": f"{type(exc).__name__}: {exc}", **ctx,
        })
        raise

    log.info(f"done: silver {args.source}.{args.table}")
    return 0


if __name__ == "__main__":
    # NOTE: no sys.exit() - spark python tasks run under IPython, where
    # SystemExit (even 0) is reported as a task failure.
    main()
