# Databricks notebook source
"""Writers for the Silver layer: UC managed tables + parquet file-zone paths."""

# COMMAND ----------
from delta.tables import DeltaTable
from pyspark.sql import functions as F

from .logger import get_logger

log = get_logger("mdif.silver.writer")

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


def table_exists(spark, full_name: str) -> bool:
    """True when the Unity Catalog table exists.

    On Spark Connect, DeltaTable.forName() is deferred: it only fails when
    an action runs. Force a tiny action (LIMIT 1 count) so a missing table
    actually raises here instead of inside a later MERGE.
    """
    try:
        spark.table(full_name).limit(1).count()
        return True
    except Exception as exc:
        log.debug(f"table_exists({full_name}) -> {type(exc).__name__}: {exc}")
        return False
# COMMAND ----------


def write_uc_table(spark, full_name: str, df, mode: str = "append") -> int:
    """Write a dataframe to a managed Delta table, creating it on first write."""
    ensure_schema(spark, full_name)
    count = df.count()
    df.write.format("delta").mode(mode).saveAsTable(full_name)
    return count
# COMMAND ----------


def merge_upsert(spark, full_name: str, df, keys) -> int:
    """MERGE by key columns; falls back to append when the table doesn't exist yet."""
    count = df.count()
    ensure_schema(spark, full_name)
    condition = " AND ".join(f"t.`{k}` = s.`{k}`" for k in keys)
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
    """SCD type 2 upsert into a Unity Catalog table.

    Adds effective_from / effective_to / is_current columns. Business keys
    that are new, or whose tracked columns changed, get a fresh current
    version; the previous version is closed (is_current=false,
    effective_to=now). Unchanged rows are a no-op. Returns the number of
    new versions written (0 when everything was already current).
    """
    if not keys:
        raise ValueError("write_mode 'scd2' requires primary keys")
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


# ------------------------------------------------- cleaned-volume paths
# COMMAND ----------


def delta_path_exists(spark, path: str) -> bool:
    """True when a Delta lake exists at the given volume path (Spark Connect safe)."""
    try:
        spark.read.format("delta").load(path).limit(1).count()
        return True
    except Exception as exc:
        log.debug(f"delta_path_exists({path}) -> {type(exc).__name__}: {exc}")
        return False
# COMMAND ----------


def write_delta_path(spark, path: str, df, mode: str = "append") -> int:
    """Write a dataframe as Delta files at a volume path."""
    count = df.count()
    df.write.format("delta").mode(mode).save(path)
    return count
# COMMAND ----------


def merge_delta_path(spark, path: str, df, keys) -> int:
    """MERGE a dataframe into the Delta lake at a volume path on the key columns."""
    count = df.count()
    condition = " AND ".join(f"t.`{k}` = s.`{k}`" for k in keys)
    target = DeltaTable.forPath(spark, path)
    (
        target.alias("t")
        .merge(df.alias("s"), condition)
        .whenMatchedUpdateAll()
        .whenNotMatchedInsertAll()
        .execute()
    )
    return count


# ------------------------------------------------- parquet file zone
# COMMAND ----------


def files_path_exists(spark, path: str, fmt: str = "parquet") -> bool:
    """True when files in the given format exist at a volume path (Spark Connect safe)."""
    try:
        spark.read.format(fmt).load(path).limit(1).count()
        return True
    except Exception as exc:
        log.debug(f"files_path_exists({path}) -> {type(exc).__name__}: {exc}")
        return False
# COMMAND ----------


def write_files(spark, path: str, df, mode: str = "append", fmt: str = "parquet") -> int:
    """Write a dataframe as files at a volume path (append = new files per load)."""
    count = df.count()
    df.write.format(fmt).mode(mode).save(path)
    return count
