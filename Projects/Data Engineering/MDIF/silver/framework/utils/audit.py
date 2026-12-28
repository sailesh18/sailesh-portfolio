# Databricks notebook source
"""Ingestion audit trail (shared table across MDIF layers).

Every step of every table appends one row to the audit table named in the
source metadata (default: workspace.mdif_audit.mdif_ingestion_audit) with the
layer column identifying bronze / silver / gold.
"""

# COMMAND ----------
import os
from datetime import datetime, timezone

from pyspark.sql import types as T

from .logger import get_logger
from .writer import ensure_schema

log = get_logger("mdif.silver.audit")

AUDIT_SCHEMA = T.StructType([
    T.StructField("run_ts", T.TimestampType()),
    T.StructField("source", T.StringType()),
    T.StructField("table", T.StringType()),
    T.StructField("layer", T.StringType()),
    T.StructField("step", T.StringType()),
    T.StructField("status", T.StringType()),
    T.StructField("rows_read", T.LongType()),
    T.StructField("rows_written", T.LongType()),
    T.StructField("rows_rejected", T.LongType()),
    T.StructField("error", T.StringType()),
    T.StructField("job_id", T.StringType()),
    T.StructField("run_id", T.StringType()),
    T.StructField("run_as_date", T.StringType()),
])
# COMMAND ----------


def get_run_context(spark=None) -> dict:
    """Best-effort job/run identifiers for the audit row."""
    ctx = {"job_id": "", "run_id": ""}
    for key, env in (("job_id", "DATABRICKS_JOB_ID"), ("run_id", "DATABRICKS_JOB_RUN_ID")):
        ctx[key] = os.environ.get(env, "")
    if spark is not None:
        for key, conf in (
            ("job_id", "spark.databricks.jobId"),
            ("run_id", "spark.databricks.jobRunId"),
        ):
            if not ctx[key]:
                try:
                    ctx[key] = spark.conf.get(conf, "")
                except Exception:
                    pass
    return ctx
# COMMAND ----------


def write_audit(spark, audit_cfg: dict, record: dict) -> None:
    """Append one audit row. Never raises into the pipeline."""
    table = audit_cfg["table"]
    row = {
        "run_ts": datetime.now(timezone.utc),
        "error": "",
        "rows_rejected": 0,
        "step": "",
        "job_id": "",
        "run_id": "",
        "run_as_date": "",
        **record,
    }
    try:
        ensure_schema(spark, table)
        # NOTE: StructType.simpleString() wraps in struct<...> which is not a
        # valid column list - build the DDL from the individual fields.
        ddl = ", ".join(f"{f.name} {f.dataType.simpleString()}" for f in AUDIT_SCHEMA)
        spark.sql(f"CREATE TABLE IF NOT EXISTS {table} ({ddl})")
        try:
            spark.sql(f"ALTER TABLE {table} ADD COLUMN run_as_date STRING")
        except Exception:
            pass  # column already exists on older tables
        (spark.createDataFrame([row], schema=AUDIT_SCHEMA)
         .write.format("delta").mode("append").saveAsTable(table))
        log.info(f"audit: {record.get('source')}.{record.get('table')} "
                 f"{record.get('step') or record.get('layer')} {record.get('status')}")
    except Exception as exc:  # audit must never break ingestion
        log.warning(f"audit write failed ({type(exc).__name__}: {exc})")
