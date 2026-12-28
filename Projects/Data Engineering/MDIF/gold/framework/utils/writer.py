# Databricks notebook source
"""Writers for the Gold layer: Unity Catalog managed reporting tables."""

# COMMAND ----------
from delta.tables import DeltaTable
from pyspark.sql import functions as F

from .logger import get_logger

log = get_logger("mdif.gold.writer")

# never tracked by SCD2: audit/stamp columns + the SCD2 bookkeeping itself
_SCD2_NEVER_TRACKED = ("_mdif_ingest_ts", "mdif_ingest_ts", "_mdif_source",
                       "mdif_source", "_mdif_table", "mdif_table",
                       "effective_from", "effective_to", "is_current")
# COMMAND ----------


def _derive_tracked(df, keys):
    """Default tracked columns for SCD2: every business column except the
    keys, the audit/stamp columns and the SCD2 bookkeeping. Used when
    scd2.tracked_columns is not configured (an explicit list overrides)."""
    cols = [c for c in df.columns if c not in keys and c not in _SCD2_NEVER_TRACKED]
    log.info(f"scd2: tracked columns derived: {cols}")
    return cols
# COMMAND ----------


def ensure_schema(spark, full_name: str) -> None:
    """CREATE SCHEMA IF NOT EXISTS for the parent schema of a table name."""
    parts = full_name.split(".")
    if len(parts) < 3:
        raise ValueError(f"Expected catalog.schema.table, got '{full_name}'")
    spark.sql(f"CREATE SCHEMA IF NOT EXISTS {'.'.join(parts[:2])}")
# COMMAND ----------


def write_uc_table(spark, full_name: str, df, mode: str = "overwrite") -> int:
    """Write a dataframe to a managed Delta table, creating it on first write."""
    ensure_schema(spark, full_name)
    count = df.count()
    df.write.format("delta").mode(mode).saveAsTable(full_name)
    return count
# COMMAND ----------


def table_exists(spark, full_name: str) -> bool:
    """True when the Unity Catalog table exists.

    On Spark Connect, DeltaTable.forName() is deferred: it only fails when an
    action runs. Force a tiny action (LIMIT 1 count) so a missing table
    actually raises here instead of inside a later MERGE.
    """
    try:
        spark.table(full_name).limit(1).count()
        return True
    except Exception as exc:
        log.debug(f"table_exists({full_name}) -> {type(exc).__name__}: {exc}")
        return False
# COMMAND ----------


def merge_upsert(spark, full_name: str, df, keys) -> int:
    """MERGE by key columns; falls back to append when the table doesn't exist yet."""
    count = df.count()
    ensure_schema(spark, full_name)
    condition = " AND ".join(f"t.{k} = s.{k}" for k in keys)
    if table_exists(spark, full_name):
        target = DeltaTable.forName(spark, full_name)
        (target.alias("t")
         .merge(df.alias("s"), condition)
         .whenMatchedUpdateAll()
         .whenNotMatchedInsertAll()
         .execute())
    else:
        log.info(f"'{full_name}' does not exist yet; creating via append")
        df.write.format("delta").mode("append").saveAsTable(full_name)
    return count
# COMMAND ----------


def merge_scd2(spark, full_name: str, df, keys, tracked_columns=None) -> int:
    """SCD type 2 upsert into a Unity Catalog reporting table.

    Adds effective_from / effective_to / is_current columns. Keys that are
    new, or whose tracked columns changed, get a fresh current version;
    the previous version is closed. Unchanged rows are a no-op. Returns
    the number of new versions written.
    """
    if not keys:
        raise ValueError("write_mode 'scd2' requires merge_keys")
    ensure_schema(spark, full_name)
    tracked = list(tracked_columns or _derive_tracked(df, keys))

    if not table_exists(spark, full_name):
        out = (df
               .withColumn("effective_from", F.current_timestamp())
               .withColumn("effective_to", F.lit(None).cast("timestamp"))
               .withColumn("is_current", F.lit(True)))
        count = out.count()
        out.write.format("delta").mode("append").saveAsTable(full_name)
        log.info(f"scd2: initial load of '{full_name}' with {count} versions")
        return count

    current = (spark.table(full_name)
               .where(F.col("is_current"))
               .select(*[F.col(k) for k in keys], *[F.col(c) for c in tracked]))

    joined = df.alias("s").join(current.alias("t"), on=keys, how="left")
    is_new = F.col(f"t.`{keys[0]}`").isNull()
    unchanged = F.lit(True)
    for c in tracked:
        unchanged = unchanged & F.col(f"s.`{c}`").eqNullSafe(F.col(f"t.`{c}`"))
    to_version = joined.where(is_new | ~unchanged).select("s.*")
    count = to_version.count()
    if count == 0:
        log.info(f"scd2: '{full_name}' already current - no new versions")
        return 0

    now = F.current_timestamp()
    close_keys = to_version.select(*[F.col(k) for k in keys])
    target = DeltaTable.forName(spark, full_name)
    cond = " AND ".join(f"t.`{k}` = s.`{k}`" for k in keys) + " AND t.`is_current` = true"
    (target.alias("t")
     .merge(close_keys.alias("s"), cond)
     .whenMatchedUpdate(set={"is_current": F.lit(False), "effective_to": now})
     .execute())

    out = (to_version
           .withColumn("effective_from", now)
           .withColumn("effective_to", F.lit(None).cast("timestamp"))
           .withColumn("is_current", F.lit(True)))
    out.write.format("delta").mode("append").saveAsTable(full_name)
    log.info(f"scd2: {count} new versions appended to '{full_name}'")
    return count
