"""Bronze landing step: convert any source format to CSV files.

Reads whatever the table metadata points at (csv / json / parquet files, or a
delta table) and writes it as CSV files into
<landing_volume>/<source>/<table>/ inside the landing volume.

Optional incremental load: when source.incremental is enabled with a
watermark column, only rows above the max watermark present in the
raw-trusted Delta are landed (the watermark is tracked there, where the
column is already typed).
"""

from pyspark.sql import functions as F

from ..utils.logger import get_logger
from ..utils.metadata_reader import landing_path, raw_trusted_path, source_data_path
from ..utils.writer import delta_path_exists

log = get_logger("mdif.bronze.landing")


def _read_source(spark, src, tbl):
    spec = tbl["source"]
    fmt = spec.get("format") or src["source_type"]
    opts = {**(src["connection"].get("options") or {}), **(spec.get("options") or {})}

    if fmt == "delta":
        return spark.read.options(**opts).table(spec["path"])

    path = source_data_path(src, tbl)
    return spark.read.format(fmt).options(**opts).load(path)


def _apply_incremental(spark, src, tbl, df):
    inc = tbl["source"].get("incremental") or {}
    column = inc.get("watermark_column")
    if not (inc.get("enabled") and column):
        return df
    if column not in df.columns:
        raise ValueError(
            f"incremental.watermark_column '{column}' not present in source data"
        )
    path = raw_trusted_path(src, tbl)
    if not delta_path_exists(spark, path):
        return df  # first run: take everything
    last = (spark.read.format("delta").load(path)
            .agg(F.max(F.col(column).cast("timestamp")).alias("wm"))
            .collect()[0]["wm"])
    if last is None:
        return df
    log.info(f"incremental landing: {column} > {last}")
    return df.filter(F.col(column).cast("timestamp") > F.lit(last))


def run_landing(spark, src, tbl, ctx=None):
    """Land one table as CSV. Returns a result dict for the audit row."""
    cfg = tbl.get("landing") or {}
    if not cfg.get("enabled", True):
        return {"skipped": True, "rows_read": 0, "rows_written": 0, "rows_rejected": 0}

    df = _read_source(spark, src, tbl)
    df = _apply_incremental(spark, src, tbl, df)
    rows_read = df.count()

    out = landing_path(src, tbl)
    mode = cfg.get("write_mode", "append")  # append adds files; overwrite replaces
    (df.write
     .mode(mode)
     .option("header", True)
     .option("delimiter", ",")
     .csv(out))

    log.info(f"landing {out}: {rows_read} rows converted to CSV (mode={mode})")
    return {"skipped": False, "target": out, "rows_read": rows_read,
            "rows_written": rows_read, "rows_rejected": 0}
