"""Writers for the Gold layer: Unity Catalog managed reporting tables."""

from delta.tables import DeltaTable

from .logger import get_logger

log = get_logger("mdif.gold.writer")


def ensure_schema(spark, full_name: str) -> None:
    """CREATE SCHEMA IF NOT EXISTS for the parent schema of a table name."""
    parts = full_name.split(".")
    if len(parts) < 3:
        raise ValueError(f"Expected catalog.schema.table, got '{full_name}'")
    spark.sql(f"CREATE SCHEMA IF NOT EXISTS {'.'.join(parts[:2])}")


def write_uc_table(spark, full_name: str, df, mode: str = "overwrite") -> int:
    """Write a dataframe to a managed Delta table, creating it on first write."""
    ensure_schema(spark, full_name)
    count = df.count()
    df.write.format("delta").mode(mode).saveAsTable(full_name)
    return count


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
