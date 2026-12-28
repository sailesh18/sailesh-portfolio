# Databricks notebook source
"""MDIF Silver model task (single task after clean_tables).

Runs every metadata-defined model object (dimensions / facts) for a
source: silver/metadata/<source>/models/<model>.json. Each object gets
its own audit row; a failure is audited and re-raised.

Usage (as a job spark_python_task):
    python model_runner.py --source banking [--layer-root /Workspace/.../MDIF/silver]
"""

# COMMAND ----------
import argparse
import sys
from datetime import datetime

DEFAULT_LAYER_ROOT = (
    "/Workspace/Users/saileshbattlenet@gmail.com/"
    "sailesh-portfolio/Projects/Data Engineering/MDIF/silver"
)
# COMMAND ----------


def bootstrap(layer_root: str) -> None:
    """Make the silver framework package importable from the workspace folder."""
    if layer_root not in sys.path:
        sys.path.insert(0, layer_root)
# COMMAND ----------


def main() -> int:
    parser = argparse.ArgumentParser(description="MDIF silver model runner")
    parser.add_argument("--source", required=True, help="Source folder name under silver/metadata/")
    parser.add_argument("--layer-root", default=DEFAULT_LAYER_ROOT)
    parser.add_argument("--run-as-date", default="",
                        help="YYYY-MM-DD: treat this run as of that past date (empty = today)")
    args = parser.parse_args()

    bootstrap(args.layer_root)

    from framework.utils import audit as audit_mod
    from framework.utils.logger import get_logger
    from framework.utils.metadata_reader import (
        MetadataError, list_models, list_tables, load_model, load_source)
    from framework.ingestion.model import run_models

    log = get_logger(f"mdif.silver.model_runner.{args.source}")

    try:
        src = load_source(args.layer_root, args.source)
        tables = list_tables(args.layer_root, args.source)
        model_names = list_models(args.layer_root, args.source)
        models = [load_model(args.layer_root, args.source, m) for m in model_names]
    except MetadataError as exc:
        raise RuntimeError(f"metadata error for source '{args.source}': {exc}")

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

    if not models:
        log.warning(f"no model objects defined for '{args.source}' "
                    f"(silver/metadata/{args.source}/models/) - nothing to model")

    log.info(f"running {len(models)} model objects for '{args.source}' "
             f"over {len(tables)} cleaned tables")
    try:
        results = run_models(spark, src, tables, models, ctx)
        for name, r in results.items():
            audit_mod.write_audit(spark, src["audit"], {
                "source": args.source, "table": name,
                "layer": "silver", "step": "model", "status": "success",
                "rows_read": r.get("rows_read", 0),
                "rows_written": r.get("rows_written", 0),
                "rows_rejected": 0, "error": "", **ctx,
            })
    except Exception as exc:
        log.error(f"modelling failed: {type(exc).__name__}: {exc}")
        audit_mod.write_audit(spark, src["audit"], {
            "source": args.source, "table": "model_objects",
            "layer": "silver", "step": "model", "status": "failed",
            "rows_read": 0, "rows_written": 0, "rows_rejected": 0,
            "error": f"{type(exc).__name__}: {exc}", **ctx,
        })
        raise

    log.info(f"done: models for '{args.source}'")
    return 0


if __name__ == "__main__":
    # NOTE: no sys.exit() - spark python tasks run under IPython, where
    # SystemExit (even 0) is reported as a task failure.
    main()
