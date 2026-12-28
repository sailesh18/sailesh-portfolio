# Databricks notebook source
"""Column standardization for the Bronze raw-trusted layer."""

# COMMAND ----------
import re
# COMMAND ----------


def to_snake_case(name: str) -> str:
    """Convert any column name to a clean snake_case identifier.

    Handles spaces, hyphens, camelCase, PascalCase, special characters and
    duplicated underscores. Always returns a valid identifier ('col' when
    everything is stripped away).
    """
    s = str(name).strip()
    s = re.sub(r"[^\w\s]", "", s)  # drop non-word/space characters
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", s)  # camelCase -> camel_case
    s = re.sub(r"[\s\-]+", "_", s)  # spaces/hyphens -> underscore
    s = re.sub(r"_+", "_", s).strip("_").lower()
    return s or "col"
# COMMAND ----------


def standardize_columns(df):
    """Rename every column to snake_case, de-duplicating collisions.

    Returns (dataframe, mapping) where mapping is {original: new}.
    """
    mapping, seen = {}, {}
    for c in df.columns:
        new = to_snake_case(c)
        n = seen.get(new, 0)
        seen[new] = n + 1
        if n:  # collision: customer_id -> customer_id_2
            new = f"{new}_{n + 1}"
        mapping[c] = new
    return df.toDF(*[mapping[c] for c in df.columns]), mapping
