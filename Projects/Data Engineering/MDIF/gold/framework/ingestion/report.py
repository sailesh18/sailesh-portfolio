"""Gold reporting step: materialize a SQL SELECT into a reporting table.

Each report's metadata defines:
    query      : SQL SELECT (usually over the curated silver tables)
    write_mode : overwrite (default, full refresh) | append | merge
    merge_keys : keys for merge mode

The target is <catalog>.<schema>.<report_name> in the gold targets.
"""

from ..utils.logger import get_logger
from ..utils.metadata_reader import gold_table
from ..utils.writer import merge_upsert, write_uc_table

log = get_logger("mdif.gold.report")


def run_report(spark, src, tbl, ctx=None):
    """Build one reporting table. Returns a result dict for the audit row."""
    cfg = tbl["report"]
    query = cfg["query"]

    df = spark.sql(query)
    rows_read = df.count()

    target = gold_table(src, tbl)
    mode = cfg.get("write_mode", "overwrite")
    if mode == "merge" and cfg.get("merge_keys"):
        rows_written = merge_upsert(spark, target, df, cfg["merge_keys"])
    else:
        rows_written = write_uc_table(spark, target, df, mode=mode)

    log.info(f"report {target}: {rows_read} rows materialized (mode={mode})")
    return {"skipped": False, "target": target, "rows_read": rows_read,
            "rows_written": rows_written, "rows_rejected": 0}
