"""Writers for the Bronze layer.

Bronze raw-trusted data lives as Delta FILES inside a Unity Catalog volume
(DeltaTable.forPath), not as managed tables. The audit row, however, is a
managed Unity Catalog table, so this module provides both writers.
"""

from delta.tables import DeltaTable

from .logger import get_logger

log = get_logger("mdif.bronze.writer")


def ensure_schema(spark, full_name: str) -> None:
    """CREATE SCHEMA IF NOT EXISTS for the parent schema of a table name."""
    parts = full_name.split(".")
    if len(parts) < 3:
        raise ValueError(f"Expected catalog.schema.table, got '{full_name}'")
    spark.sql(f"CREATE SCHEMA IF NOT EXISTS {'.'.join(parts[:2])}")


def write_uc_table(spark, full_name: str, df, mode: str = "append") -> int:
    """Write a dataframe to a managed Delta table, creating it on first write."""
    ensure_schema(spark, full_name)
    count = df.count()
    df.write.format("delta").mode(mode).saveAsTable(full_name)
    return count


def delta_path_exists(spark, path: str) -> bool:
    """True when a Delta lake exists at the given volume path.

    On Spark Connect, load()/forPath() are deferred: they only fail when an
    action runs. Force a tiny action (LIMIT 1 count) so a missing lake
    actually raises here instead of inside a later MERGE.
    """
    try:
        spark.read.format("delta").load(path).limit(1).count()
        return True
    except Exception as exc:
        log.debug(f"delta_path_exists({path}) -> {type(exc).__name__}: {exc}")
        return False


def write_delta_path(spark, path: str, df, mode: str = "append") -> int:
    """Write a dataframe as Delta files at a volume path."""
    count = df.count()
    df.write.format("delta").mode(mode).save(path)
    return count


def merge_delta_path(spark, path: str, df, keys) -> int:
    """MERGE a dataframe into the Delta lake at a volume path on the key columns."""
    count = df.count()
    condition = " AND ".join(f"t.{k} = s.{k}" for k in keys)
    target = DeltaTable.forPath(spark, path)
    (
        target.alias("t")
        .merge(df.alias("s"), condition)
        .whenMatchedUpdateAll()
        .whenNotMatchedInsertAll()
        .execute()
    )
    return count
