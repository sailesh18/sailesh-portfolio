# Databricks notebook source
"""Load and validate MDIF Gold layer metadata.

Layout:
    gold/metadata/<source>/_source.json        -> source-level metadata
    gold/metadata/<source>/<report>.json       -> reporting table metadata
"""

# COMMAND ----------
import json
from pathlib import Path

from .logger import get_logger

log = get_logger("mdif.gold.metadata")

# Minimal-metadata principle: any field the framework can derive or that
# has a built-in default may be OMITTED from the JSON - only values that
# deviate are written down. Names default to their file/folder names.
REQUIRED_SOURCE_FIELDS = set()  # everything has a default
REQUIRED_TABLE_FIELDS = {"report"}  # table_name defaults to the file name

DEFAULT_TARGETS = {"catalog": "workspace", "schema": "mdif_gold"}
DEFAULT_AUDIT_TABLE = "workspace.mdif_audit.mdif_ingestion_audit"
# COMMAND ----------


class MetadataError(Exception):
    """Raised when a metadata file is missing, invalid or inconsistent."""
# COMMAND ----------


def _read_json(path: Path) -> dict:
    if not path.is_file():
        raise MetadataError(f"Metadata file not found: {path}")
    try:
        return json.loads(path.read_text())
    except json.JSONDecodeError as exc:
        raise MetadataError(f"Invalid JSON in {path}: {exc}") from exc
# COMMAND ----------


def metadata_root(layer_root) -> Path:
    return Path(layer_root) / "metadata"
# COMMAND ----------


def source_folder(layer_root, source) -> Path:
    folder = metadata_root(layer_root) / source
    if not folder.is_dir():
        raise MetadataError(f"Source metadata folder not found: {folder}")
    return folder
# COMMAND ----------


def list_tables(layer_root, source) -> list:
    """Sorted report names (file stems); underscore-prefixed files are skipped."""
    folder = source_folder(layer_root, source)
    tables = [p.stem for p in sorted(folder.glob("*.json")) if not p.name.startswith("_")]
    if not tables:
        raise MetadataError(f"No report metadata files in {folder} (expected <report>.json)")
    return tables
# COMMAND ----------


def load_source(layer_root, source) -> dict:
    """Load and validate _source.json, filling in defaults."""
    data = _read_json(source_folder(layer_root, source) / "_source.json")
    missing = REQUIRED_SOURCE_FIELDS - set(data)
    if missing:
        raise MetadataError(f"_source.json for '{source}' missing fields: {sorted(missing)}")
    data.setdefault("source_name", source)  # defaults to the folder name
    if data["source_name"] != source:
        raise MetadataError(
            f"_source.json source_name '{data['source_name']}' != folder name '{source}'"
        )

    data["targets"] = {**DEFAULT_TARGETS, **(data.get("targets") or {})}
    data["audit"] = data.get("audit") or {}
    data["audit"].setdefault("table", DEFAULT_AUDIT_TABLE)
    data.setdefault("max_concurrency", 4)
    return data
# COMMAND ----------


def load_table(layer_root, source, table) -> dict:
    """Load and validate one report metadata file."""
    data = _read_json(source_folder(layer_root, source) / f"{table}.json")
    missing = REQUIRED_TABLE_FIELDS - set(data)
    if missing:
        raise MetadataError(f"{table}.json missing fields: {sorted(missing)}")
    data.setdefault("table_name", table)  # defaults to the file name
    if data["table_name"] != table:
        raise MetadataError(f"table_name '{data['table_name']}' != file name '{table}'")
    if not data["report"].get("query"):
        raise MetadataError(f"{table}.json: report.query is required")
    return data
# COMMAND ----------


def load_all(layer_root, source) -> dict:
    src = load_source(layer_root, source)
    tables = {t: load_table(layer_root, source, t) for t in list_tables(layer_root, source)}
    return {"source": src, "tables": tables}


# ---------------------------------------------------------------- paths
# COMMAND ----------


def gold_table(src, tbl) -> str:
    """Reporting table: <catalog>.<schema>.<report_name>."""
    t = src["targets"]
    return f"{t['catalog']}.{t['schema']}.{tbl['table_name']}"
