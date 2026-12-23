"""Silver modelling step: bronze raw-trusted Delta -> curated silver table.

For each table, driven by the 'model' block of its silver metadata:
    derived_columns : {new_col: spark SQL expression}
    drop_columns   : [col, ...] to remove
    primary_keys   : identity keys (dedupe + merge condition)
    dedupe         : keep one row per key (latest _mdif_ingest_ts)
    dq_rules       : not_null / regex; failures go to <table>_rejected
    write_mode     : merge (default) or append

Types and snake_case names are already enforced in bronze raw-trusted.
"""

from pyspark.sql import functions as F

from ..utils.dq_checks import apply_dq_rules, dedupe
from ..utils.logger import get_logger
from ..utils.metadata_reader import raw_trusted_path, silver_rejected_table, silver_table
from ..utils.writer import merge_upsert, write_uc_table

log = get_logger("mdif.silver.model")


def run_model(spark, src, tbl, ctx=None):
    """Model one table. Returns a result dict for the audit row."""
    cfg = tbl.get("model") or {}

    source = raw_trusted_path(src, tbl)
    df = spark.read.format("delta").load(source)
    rows_read = df.count()

    # ---- data modelling -------------------------------------------------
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
        target_rej = silver_rejected_table(src, tbl)
        write_uc_table(spark, target_rej, rejected, mode="append")
        log.warning(f"{rows_rejected} rows quarantined in {target_rej}")

    # ---- write ----------------------------------------------------------
    mode = cfg.get("write_mode", "merge")
    target = silver_table(src, tbl)
    if mode == "merge" and keys:
        rows_written = merge_upsert(spark, target, valid, keys)
    else:
        rows_written = write_uc_table(spark, target, valid, mode="append")

    log.info(f"model {source} -> {target}: {rows_read} read, "
             f"{rows_written} written, {rows_rejected} rejected (mode={mode})")
    return {"skipped": False, "target": target, "rows_read": rows_read,
            "rows_written": rows_written, "rows_rejected": rows_rejected}
