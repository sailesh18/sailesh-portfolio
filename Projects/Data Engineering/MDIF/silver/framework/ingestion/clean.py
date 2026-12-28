# Databricks notebook source
"""Silver clean sublayer: bronze raw-trusted UC table -> cleaned Parquet files.

The FILE ZONE of the silver layer: every load writes NEW Parquet files
into <cleaned_volume>/<source>_<table>/ (append semantics), exactly like
bronze landing does with CSV. Steps, driven by the 'clean' block:

    derived_columns : {new_col: spark SQL expression}
    drop_columns    : [col, ...] to remove
    primary_keys    : identity keys (dedupe grain)
    dedupe          : keep one row per key (latest _mdif_ingest_ts)
    dq_rules        : not_null / regex; failures -> <table>_rejected/
    write_mode      : append (default, new files every load) | overwrite

When the bronze UC table is SCD2, only its CURRENT rows are read and the
SCD2 bookkeeping columns (effective_from / effective_to / is_current)
are dropped - history belongs to the UC zones, not the file zones. Every
row is stamped _mdif_source so 'scope: all' model objects can read it.
"""

# COMMAND ----------
from pyspark.sql import functions as F

from ..utils.dq_checks import apply_dq_rules, dedupe
from ..utils.logger import get_logger
from ..utils.metadata_reader import bronze_table, cleaned_path, cleaned_rejected_path
from ..utils.writer import write_files

log = get_logger("mdif.silver.clean")

_SCD2_BOOKKEEPING = ("effective_from", "effective_to", "is_current")
# COMMAND ----------


def run_clean(spark, src, tbl, ctx=None):
    """Clean one bronze table. Returns a result dict for the audit row."""
    cfg = tbl.get("clean") or {}

    source = bronze_table(src, tbl["table_name"])
    df = spark.table(source)
    if "is_current" in df.columns:  # bronze raw-trusted is SCD2: current rows only
        df = df.where(F.col("is_current"))
    rows_read = df.count()

    for col in _SCD2_BOOKKEEPING:
        if col in df.columns:
            df = df.drop(col)

    # ---- cleaning ------------------------------------------------------
    for name, expr in (cfg.get("derived_columns") or {}).items():
        df = df.withColumn(name, F.expr(expr))
        log.info(f"derived column {name} <- {expr}")

    for col in (cfg.get("drop_columns") or []):
        if col in df.columns:
            df = df.drop(col)

    keys = cfg.get("primary_keys") or []
    if cfg.get("dedupe", True) and keys:
        before = df.count()
        df = dedupe(df, keys, order_col="_mdif_ingest_ts")
        log.info(f"dedupe on {keys}: {before} -> {df.count()} rows")

    # ---- data quality ---------------------------------------------------
    valid, rejected = apply_dq_rules(df, cfg.get("dq_rules"))
    rows_rejected = rejected.count()
    if rows_rejected:
        target_rej = cleaned_rejected_path(src, tbl["table_name"])
        write_files(spark, target_rej, rejected, mode="append", fmt="parquet")
        log.warning(f"{rows_rejected} rows quarantined in {target_rej}")

    valid = valid.withColumn("_mdif_source", F.lit(src["source_name"]))

    # ---- write cleaned Parquet files ------------------------------------
    out = cleaned_path(src, tbl["table_name"])
    mode = cfg.get("write_mode", "append")
    if mode not in ("append", "overwrite"):
        raise ValueError(
            f"clean write_mode '{mode}' not supported for the parquet file zone "
            f"(append = new files per load | overwrite)")
    rows_written = write_files(spark, out, valid, mode=mode, fmt="parquet")

    log.info(f"clean {source} -> {out}: {rows_read} read, "
             f"{rows_written} written (mode={mode}), {rows_rejected} rejected")
    return {"skipped": False, "source": source, "target": out, "rows_read": rows_read,
            "rows_written": rows_written, "rows_rejected": rows_rejected}
