# Databricks notebook source
"""Data quality rules for the Silver modelling step."""

# COMMAND ----------
from pyspark.sql import Window
from pyspark.sql import functions as F

from .logger import get_logger

log = get_logger("mdif.silver.dq")
# COMMAND ----------


def apply_dq_rules(df, rules: dict):
    """Split a dataframe into (valid, rejected) using metadata-driven rules.

    Supported rules:
        not_null: [col, ...]      -> col IS NOT NULL
        regex:    {col: pattern}  -> col matches pattern (NULL passes)
    """
    rules = rules or {}
    condition = None

    for col in rules.get("not_null") or []:
        clause = F.col(col).isNotNull()
        condition = clause if condition is None else (condition & clause)

    for col, pattern in (rules.get("regex") or {}).items():
        if col not in df.columns:
            log.warning(f"regex rule column '{col}' not present, skipped")
            continue
        clause = F.col(col).isNull() | F.col(col).rlike(pattern)
        condition = clause if condition is None else (condition & clause)

    if condition is None:
        return df, df.where(F.lit(False))

    valid = df.filter(condition)
    rejected = df.filter(~condition)
    return valid, rejected
# COMMAND ----------


def dedupe(df, keys, order_col=None):
    """Keep one row per key (latest by order_col when given)."""
    if not keys:
        return df
    if order_col and order_col in df.columns:
        w = Window.partitionBy(*keys).orderBy(F.col(order_col).desc())
    else:
        w = Window.partitionBy(*keys)
    return (df.withColumn("_mdif_rn", F.row_number().over(w))
            .filter("_mdif_rn = 1").drop("_mdif_rn"))
