# Databricks notebook source
"""Bronze raw-trusted step: landing CSV -> typed, snake_case UC table.

The UC ZONE of the bronze layer. Reads the accumulated landing CSV
files back (all columns arrive as strings), then:
    1. standardize_columns -> snake_case column names
    2. trim_strings        -> strip whitespace on string columns
    3. infer_schema (opt.) -> types inferred from the data (CSV
                              inferSchema) instead of all-strings
    4. column_casts        -> enforce / override types per column
                              (explicit casts win over inference)
    5. dedupe (optional)   -> one row per primary_keys, latest
                              _mdif_ingest_ts wins (stamped at landing)
and writes the managed Unity Catalog table
<catalog>.<schema>.<source>_<table> (from _source.json raw_trusted.target)
with write_mode (metadata-driven):
    merge | append | overwrite | scd2 (default)
      - merge:    MERGE upsert on primary_keys
      - append:   add rows every load (raw retention)
      - overwrite: full refresh, replace table contents
      - scd2:     type-2 history; a new version (effective_from /
                  effective_to / is_current) is created when any tracked
                  column changes. Tracked columns default to every business
                  column (all except keys, audit stamps and SCD2
                  bookkeeping); override with scd2.tracked_columns
"""

# COMMAND ----------
from pyspark.sql import Window
from pyspark.sql import functions as F

from ..utils.col_standardization import standardize_columns
from ..utils.logger import get_logger
from ..utils.metadata_reader import landing_path, raw_trusted_table
from ..utils.writer import merge_scd2, merge_uc_table, write_uc_table

log = get_logger("mdif.bronze.raw_trusted")
# COMMAND ----------


def _trim_strings(df):
    for f in df.schema.fields:
        if isinstance(f.dataType, str) or f.dataType.typeName() == "string":
            df = df.withColumn(f.name, F.trim(F.col(f.name)))
    return df
# COMMAND ----------


def run_raw_trusted(spark, src, tbl, ctx=None):
    """Convert one landing table into typed Delta. Returns a result dict for the audit row."""
    cfg = tbl.get("raw_trusted") or {}
    if not cfg.get("enabled", True):
        return {"skipped": True, "rows_read": 0, "rows_written": 0, "rows_rejected": 0}

    source = landing_path(src, tbl)
    reader = spark.read.format("csv").option("header", True)
    if cfg.get("infer_schema", False):
        reader = reader.option("inferSchema", True)  # types from the data
        log.info("infer_schema: column types inferred from landing data")
    df = reader.load(source)
    rows_read = df.count()

    if cfg.get("standardize_columns", True):
        df, mapping = standardize_columns(df)
        log.info(f"standardized columns: {mapping}")

    if cfg.get("trim_strings", True):
        df = _trim_strings(df)

    for column, dtype in (cfg.get("column_casts") or {}).items():
        if column in df.columns:
            df = df.withColumn(column, F.col(column).cast(dtype))
        else:
            log.warning(f"column_casts: column '{column}' not found, skipped")

    if "_mdif_ingest_ts" in df.columns:  # stamped at landing: keep, type it
        df = df.withColumn("_mdif_ingest_ts", F.col("_mdif_ingest_ts").cast("timestamp"))
    else:  # legacy landing files without the stamp
        df = df.withColumn("_mdif_ingest_ts", F.current_timestamp())

    keys = cfg.get("primary_keys") or []
    if cfg.get("dedupe", False) and keys:
        w = Window.partitionBy(*keys).orderBy(F.col("_mdif_ingest_ts").desc())
        before = df.count()
        df = (df.withColumn("_mdif_rn", F.row_number().over(w))
              .filter("_mdif_rn = 1").drop("_mdif_rn"))
        log.info(f"dedupe on {keys}: {before} -> {df.count()} rows")

    out = raw_trusted_table(src, tbl)
    mode = cfg.get("write_mode", "scd2")
    if mode == "merge":
        rows_written = merge_uc_table(spark, out, df, keys)
    elif mode == "scd2":
        if not keys:
            raise ValueError("raw_trusted write_mode 'scd2' requires primary_keys")
        scd = cfg.get("scd2") or {}
        rows_written = merge_scd2(spark, out, df, keys,
                                  tracked_columns=scd.get("tracked_columns"))
    else:
        rows_written = write_uc_table(spark, out, df, mode=mode)

    log.info(f"raw_trusted {out}: {rows_read} rows in, {rows_written} written "
             f"(mode={mode})")
    return {"skipped": False, "target": out, "rows_read": rows_read,
            "rows_written": rows_written, "rows_rejected": 0}
