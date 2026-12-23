"""Bronze raw-trusted step: landing CSV -> typed, snake_case Delta.

Reads the landing CSV files back (all columns arrive as strings), then:
    1. standardize_columns -> snake_case column names
    2. trim_strings        -> strip whitespace on string columns
    3. column_casts        -> enforce the configured data types
    4. dedupe (optional)   -> one row per primary_keys
and writes Delta files to <raw_trusted_volume>/<source>/<table>/.
"""

from pyspark.sql import Window
from pyspark.sql import functions as F

from ..utils.col_standardization import standardize_columns
from ..utils.logger import get_logger
from ..utils.metadata_reader import landing_path, raw_trusted_path
from ..utils.writer import delta_path_exists, merge_delta_path, write_delta_path

log = get_logger("mdif.bronze.raw_trusted")


def _trim_strings(df):
    for f in df.schema.fields:
        if isinstance(f.dataType, str) or f.dataType.typeName() == "string":
            df = df.withColumn(f.name, F.trim(F.col(f.name)))
    return df


def run_raw_trusted(spark, src, tbl, ctx=None):
    """Convert one landing table into typed Delta. Returns a result dict for the audit row."""
    cfg = tbl.get("raw_trusted") or {}
    if not cfg.get("enabled", True):
        return {"skipped": True, "rows_read": 0, "rows_written": 0, "rows_rejected": 0}

    source = landing_path(src, tbl)
    df = spark.read.format("csv").option("header", True).load(source)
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

    df = df.withColumn("_mdif_ingest_ts", F.current_timestamp())

    keys = cfg.get("primary_keys") or []
    if cfg.get("dedupe", False) and keys:
        w = Window.partitionBy(*keys).orderBy(F.col("_mdif_ingest_ts").desc())
        before = df.count()
        df = (df.withColumn("_mdif_rn", F.row_number().over(w))
              .filter("_mdif_rn = 1").drop("_mdif_rn"))
        log.info(f"dedupe on {keys}: {before} -> {df.count()} rows")

    out = raw_trusted_path(src, tbl)
    mode = cfg.get("write_mode", "merge")
    if mode == "merge":
        if keys and delta_path_exists(spark, out):
            rows_written = merge_delta_path(spark, out, df, keys)
        else:
            rows_written = write_delta_path(spark, out, df, mode="append")
    else:
        rows_written = write_delta_path(spark, out, df, mode=mode)

    log.info(f"raw_trusted {out}: {rows_read} rows in, {rows_written} written "
             f"(mode={mode})")
    return {"skipped": False, "target": out, "rows_read": rows_read,
            "rows_written": rows_written, "rows_rejected": 0}
