# Databricks notebook source
"""Gold reporting step: materialize a SQL SELECT into a reporting table.

Each report's metadata defines:
    query      : SQL SELECT (usually over the curated silver tables)
    write_mode : overwrite (default, full refresh) | append | merge | scd2
    merge_keys : keys for merge / scd2 modes
    scd2       : {tracked_columns: [...]} optional override for scd2 mode
                 (default: every business column except keys and stamps)

The target is <catalog>.<schema>.<report_name> in the gold targets.
"""

# COMMAND ----------
from ..utils.logger import get_logger
from ..utils.metadata_reader import gold_table
from ..utils.writer import merge_scd2, merge_upsert, write_uc_table

log = get_logger("mdif.gold.report")
# COMMAND ----------


def run_report(spark, src, tbl, ctx=None):
    """Build one reporting table. Returns a result dict for the audit row."""
    cfg = tbl["report"]
    query = cfg["query"]

    df = spark.sql(query)
    rows_read = df.count()

    target = gold_table(src, tbl)
    mode = cfg.get("write_mode", "overwrite")
    if mode in ("merge", "scd2") and not cfg.get("merge_keys"):
        raise ValueError(f"report '{target}': write_mode '{mode}' requires merge_keys")
    if mode == "merge":
        rows_written = merge_upsert(spark, target, df, cfg["merge_keys"])
    elif mode == "scd2":
        scd = cfg.get("scd2") or {}
        rows_written = merge_scd2(spark, target, df, cfg["merge_keys"],
                                  tracked_columns=scd.get("tracked_columns"))
    else:
        rows_written = write_uc_table(spark, target, df, mode=mode)

    log.info(f"report {target}: {rows_read} rows materialized (mode={mode})")
    return {"skipped": False, "target": target, "rows_read": rows_read,
            "rows_written": rows_written, "rows_rejected": 0}
