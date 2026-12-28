# Databricks notebook source
"""Silver modelling sublayer: cleaned Parquet files -> metadata-defined UC objects.

The UC ZONE of the silver layer. Every model object (dimension or fact)
is defined by a JSON file in silver/metadata/<source>/models/ - NO
modelling logic lives in code:

    model_name          target table name (under targets catalog/schema)
    type                dimension | fact (documentation)
    description         free text
    source.scope        self (default: this source's cleaned tables)
                        | all (every cleaned table in the volume)
    distinct_by         [col, ...] grain columns - distinct applied before
                        deriving columns (e.g. the business key of a dim)
    columns             [{name, expr}] output columns; expr is any Spark SQL
                        expression over the input columns; {{source}} is
                        substituted with the source name
    keys                business / merge keys
    write_mode          scd2 (default) | merge | append | overwrite
                          - scd2:     type-2 history; a new version is
                                      created when any tracked column
                                      changes (default: every business
                                      column except keys, stamps and
                                      bookkeeping; override with
                                      scd2.tracked_columns)
                          - merge:    MERGE upsert on keys
                          - append:   add rows every load (raw retention)
                          - overwrite: full refresh of the object table

The cleaned file zone appends a new snapshot per load, so inputs are
collapsed to one row per key (freshest _mdif_ingest_ts wins) before any
write mode runs. Users add a dimension or fact by dropping a new JSON
into models/; the next run of the silver job builds it. No code changes.
"""

# COMMAND ----------
from pyspark.sql import Window
from pyspark.sql import functions as F

from ..utils.logger import get_logger
from ..utils.metadata_reader import _target, cleaned_path
from ..utils.writer import files_path_exists, merge_scd2, merge_upsert, write_uc_table

log = get_logger("mdif.silver.model")
# COMMAND ----------


def _substitute(expr: str, source: str) -> str:
    """Replace {{source}} in a column expression with the source name."""
    return expr.replace("{{source}}", source)
# COMMAND ----------


def _input_frame(spark, src, tables, scope: str):
    """Union the cleaned Parquet zones a model object reads from (self|all)."""
    if scope == "all":
        from databricks.sdk.runtime import dbutils
        root = src["clean"]["volume"].rstrip("/")
        paths = []
        for entry in dbutils.fs.ls(root):
            name = entry.path.rstrip("/").rsplit("/", 1)[-1]
            if name.startswith("_") or name.endswith("_rejected"):
                continue
            paths.append(f"{root}/{name}")
    else:  # self: only this source's cleaned tables
        paths = [cleaned_path(src, t) for t in tables]

    frames = []
    for path in paths:
        if files_path_exists(spark, path):
            frames.append(spark.read.format("parquet").load(path))
        else:
            log.warning(f"cleaned data missing at {path}, skipped")
    if not frames:
        raise RuntimeError(f"no cleaned tables found for scope '{scope}'")

    df = frames[0]
    for extra in frames[1:]:
        df = df.unionByName(extra)
    return df
# COMMAND ----------


def run_models(spark, src, tables, models, ctx=None):
    """Run every metadata-defined model object for a source.

    Returns {model_name: {"target", "rows_read", "rows_written"}}.
    """
    results = {}
    for spec in models:
        name = spec["model_name"]
        target = _target(src, name)
        scope = (spec.get("source") or {}).get("scope", "self")

        df = _input_frame(spark, src, tables, scope)
        rows_read = df.count()

        dist = spec.get("distinct_by") or []
        if dist:
            df = df.select(*dist).distinct()

        for col in spec.get("columns") or []:
            df = df.withColumn(col["name"],
                               F.expr(_substitute(col["expr"], src["source_name"])))
        out_cols = [c["name"] for c in spec.get("columns") or []]
        if not out_cols:
            raise ValueError(f"model '{name}': columns list is empty")
        df = df.select(*out_cols)

        keys = spec.get("keys") or []
        # the cleaned file zone appends every load: collapse to one row per
        # key (freshest _mdif_ingest_ts wins) so writes see unique keys
        if keys:
            if "_mdif_ingest_ts" in df.columns:
                w = Window.partitionBy(*keys).orderBy(F.col("_mdif_ingest_ts").desc())
                df = (df.withColumn("_mdif_rn", F.row_number().over(w))
                      .filter("_mdif_rn = 1").drop("_mdif_rn"))
            else:
                df = df.dropDuplicates(keys)

        mode = spec.get("write_mode", "scd2")
        if mode == "scd2":
            if not keys:
                raise ValueError(f"model '{name}': write_mode scd2 requires keys")
            scd = spec.get("scd2") or {}
            written = merge_scd2(spark, target, df, keys,
                                 tracked_columns=scd.get("tracked_columns"))
        elif mode == "merge" and keys:
            written = merge_upsert(spark, target, df, keys)
        elif mode in ("append", "overwrite"):
            written = write_uc_table(spark, target, df, mode=mode)
        else:
            raise ValueError(
                f"model '{name}': write_mode '{mode}' not supported "
                f"(scd2 | merge | append | overwrite; scd2/merge need keys)")

        log.info(f"model '{name}' (scope={scope}): {rows_read} rows in, "
                 f"{written} written -> {target} (mode={mode})")
        results[name] = {"target": target, "rows_read": rows_read, "rows_written": written}
    return results
