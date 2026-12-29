# Databricks notebook source
"""Bronze landing step: convert any source format to CSV files.

This is the FILE ZONE of the bronze layer: every load writes NEW CSV
files into <landing_volume>/<source>/<table>/ (append semantics).

Supported source formats:
    csv / json / parquet / excel : files read straight from the path
    delta                        : a Delta table read by name
    api                          : fetched by the built-in api_connector
                                   (currently the Angel One SmartAPI)
    notebook                     : a CUSTOM notebook written by a
                                   developer. The table metadata names
                                   the notebook path plus its base
                                   parameters; the notebook is executed
                                   with dbutils.notebook.run during the
                                   job's table iteration, receiving the
                                   metadata parameters plus injected
                                   framework arguments, and must write
                                   its raw result as CSV (header) into
                                   _mdif_output_path. The framework then
                                   lands and types that data like any
                                   other source.

Optional incremental load: when source.incremental is enabled with a
watermark column, only rows above the max watermark present in the
raw-trusted table are landed.

Rows are stamped with _mdif_ingest_ts at fetch time so that raw-trusted
dedupe across accumulated landing files is deterministic: the latest
load always wins for the same key.
"""

# COMMAND ----------

from pyspark.sql import functions as F

from ..utils.logger import get_logger
from ..utils.metadata_reader import landing_path, raw_trusted_path, source_data_path
from ..utils.writer import delta_path_exists

log = get_logger("mdif.bronze.landing")

# COMMAND ----------


def _read_source(spark, src, tbl, run_as_date=""):
    spec = tbl["source"]
    # source kind: declared on the table (source_type | legacy format key),
    # falling back to a source-level default
    fmt = str(spec.get("source_type") or spec.get("format") or src.get("source_type") or "").lower()
    opts = {**(src["connection"].get("options") or {}), **(spec.get("options") or {})}

    # a notebook block routes to the custom-notebook fetch whatever the
    # source_type label says (semantic "api" sources implemented by a
    # custom fetch notebook)
    if "notebook" in spec or fmt in ("notebook", "custom"):
        return _read_custom_notebook(spark, src, tbl, run_as_date)

    if fmt == "api":
        from ..utils.api_connector import fetch_api_dataframe
        return fetch_api_dataframe(spark, src, tbl)

    if fmt in ("excel", "xlsx"):
        return _read_excel(spark, src, tbl, opts)

    if fmt == "delta":
        return spark.read.options(**opts).table(spec["path"])

    path = source_data_path(src, tbl)
    return spark.read.format(fmt).options(**opts).load(path)

# COMMAND ----------


def _read_custom_notebook(spark, src, tbl, run_as_date=""):
    """Execute a custom API notebook and read back the raw CSV it produced.

    The developer's notebook receives:
      * every key of notebook.parameters (from the table metadata), and
      * framework arguments: _mdif_source, _mdif_table, _mdif_output_path.
    It must write the fetched data as CSV files (with header) into
    _mdif_output_path and exit. Everything downstream (stamping, the
    landing file zone, raw-trusted SCD2, audit) stays uniform.
    """
    from databricks.sdk.runtime import dbutils
    import time

    spec = tbl["source"]["notebook"]
    nb_path = spec["path"]
    if nb_path.endswith(".ipynb"):
        nb_path = nb_path[:-len(".ipynb")]
    timeout = int(spec.get("timeout", 0) or 0)

    out_path = f"{landing_path(src, tbl).rstrip('/')}_tmp_{int(time.time() * 1000)}"
    dbutils.fs.mkdirs(out_path)

    args = {k: str(v) for k, v in (spec.get("parameters") or {}).items()}
    args.update({
        "_mdif_source": src["source_name"],
        "_mdif_table": tbl["table_name"],
        "_mdif_output_path": out_path,
    })
    if run_as_date:
        args["_mdif_run_as_date"] = run_as_date
    log.info(f"custom notebook {nb_path} (timeout={timeout}s, args={sorted(args)})")
    dbutils.notebook.run(nb_path, timeout, args)
    df = spark.read.format("csv").option("header", True).load(out_path)
    log.info(f"custom notebook returned {df.count()} raw rows from {out_path}")
    return df

# COMMAND ----------


def _cleanup_notebook_tmp(spark, src, tbl):
    """Remove the per-run temp folders of custom-notebook fetches."""
    from databricks.sdk.runtime import dbutils
    path = landing_path(src, tbl).rstrip("/")
    parent = path[:path.rfind("/")] + "/"
    prefix = f"{tbl['table_name']}_tmp_"
    for e in dbutils.fs.ls(parent):
        if e.name.startswith(prefix):
            dbutils.fs.rm(e.path, True)
            log.info(f"removed temp folder {e.path}")

# COMMAND ----------


def _read_excel(spark, src, tbl, opts):
    """Excel (.xlsx) source -> Spark DataFrame.

    Prefers pandas+openpyxl (full fidelity); falls back to the stdlib
    xlsx_reader so serverless (no openpyxl) still ingests simple sheets.

    Options (all optional — empty/absent = normal default):
      sheet        zero-based sheet index (default 0)
      header       legacy "true"/"false" switch (default true)
      header_row   zero-based row that holds the column names (default 0)
      data_row     zero-based first data row; rows between the header and
                   it are skipped (default: right after header_row)
    """
    import pandas as pd  # available on serverless compute

    path = source_data_path(src, tbl)
    sheet = opts.get("sheet", 0)

    def _num(key):
        v = opts.get(key)
        if v is None or str(v).strip() == "":
            return None
        return int(v)

    header_row = _num("header_row")
    data_row = _num("data_row")
    if header_row is None:
        legacy = str(opts.get("header", "true")).lower() != "false"
        header_row = 0 if legacy else None

    try:
        if header_row is None:
            pdf = pd.read_excel(path, sheet_name=sheet, header=None,
                                engine="openpyxl")
        elif data_row is not None and data_row > header_row + 1:
            # skip the filler rows between the header and the first data row
            pdf = pd.read_excel(path, sheet_name=sheet, header=header_row,
                                skiprows=list(range(header_row + 1, data_row)),
                                engine="openpyxl")
        else:
            pdf = pd.read_excel(path, sheet_name=sheet, header=header_row,
                                engine="openpyxl")
    except ImportError:
        log.info("openpyxl unavailable - using stdlib xlsx_reader")
        from ..utils.xlsx_reader import read_xlsx
        pdf = read_xlsx(path, sheet=sheet, header=header_row is not None)
    log.info(f"excel read {path}: {len(pdf)} rows "
             f"(sheet={sheet}, header_row={header_row}, data_row={data_row})")
    return spark.createDataFrame(pdf)

# COMMAND ----------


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

# COMMAND ----------


def run_landing(spark, src, tbl, ctx=None):
    """Land one table as CSV. Returns a result dict for the audit row."""
    cfg = tbl.get("landing") or {}
    if not cfg.get("enabled", True):
        return {"skipped": True, "rows_read": 0, "rows_written": 0, "rows_rejected": 0}

    df = _read_source(spark, src, tbl, run_as_date=(ctx or {}).get("run_as_date", ""))
    df = _apply_incremental(spark, src, tbl, df)
    rows_read = df.count()

    # stamp the load time: downstream raw-trusted dedupe across the
    # accumulated landing files is deterministic (latest load wins)
    df = df.withColumn("_mdif_ingest_ts", F.current_timestamp())

    out = landing_path(src, tbl)
    mode = cfg.get("write_mode", "append")  # append = new files every load
    (df.write
     .mode(mode)
     .option("header", True)
     .option("delimiter", ",")
     .csv(out))

    _cleanup_notebook_tmp(spark, src, tbl)  # temp fetch folders are not needed

    log.info(f"landing {out}: {rows_read} rows converted to CSV (mode={mode})")
    return {"skipped": False, "target": out, "rows_read": rows_read,
            "rows_written": rows_read, "rows_rejected": 0}
