# Databricks notebook source
"""Load and validate MDIF Bronze layer metadata.

Layout:
    bronze/metadata/<source>/_source.json   -> source-level metadata
    bronze/metadata/<source>/<table>.json   -> table-level metadata
"""

# COMMAND ----------
import json
from pathlib import Path

from .logger import get_logger

log = get_logger("mdif.bronze.metadata")

# Minimal-metadata principle: any field the framework can derive or that
# has a built-in default may be OMITTED from the JSON - only values that
# deviate are written down. Names default to their file/folder names;
# blocks with all-default content can be dropped entirely.
REQUIRED_SOURCE_FIELDS = set()  # source_name defaults to the folder name; tables declare their own source_type
REQUIRED_TABLE_FIELDS = {"source"}  # table_name defaults to the file name

DEFAULT_LANDING_VOLUME = "/Volumes/workspace/mdif_bronze/landing"
DEFAULT_RAW_TRUSTED_VOLUME = "/Volumes/workspace/mdif_bronze/raw_trusted"
DEFAULT_RAW_TRUSTED_TARGETS = {"catalog": "workspace", "schema": "mdif_bronze"}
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
    """Sorted table names (file stems); underscore-prefixed files are skipped."""
    folder = source_folder(layer_root, source)
    tables = [p.stem for p in sorted(folder.glob("*.json")) if not p.name.startswith("_")]
    if not tables:
        raise MetadataError(f"No table metadata files in {folder} (expected <table>.json)")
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
    data.setdefault("connection", {})  # only api / path-based sources need it

    data["landing"] = data.get("landing") or {}
    data["landing"].setdefault("volume", DEFAULT_LANDING_VOLUME)

    data["raw_trusted"] = data.get("raw_trusted") or {}
    data["raw_trusted"].setdefault("volume", DEFAULT_RAW_TRUSTED_VOLUME)
    data["raw_trusted"]["target"] = {
        **DEFAULT_RAW_TRUSTED_TARGETS,
        **(data["raw_trusted"].get("target") or {}),
    }

    data["audit"] = data.get("audit") or {}
    data["audit"].setdefault("table", DEFAULT_AUDIT_TABLE)
    data.setdefault("max_concurrency", 4)
    return data
# COMMAND ----------


def load_table(layer_root, source, table) -> dict:
    """Load and validate one table metadata file."""
    data = _read_json(source_folder(layer_root, source) / f"{table}.json")
    missing = REQUIRED_TABLE_FIELDS - set(data)
    if missing:
        raise MetadataError(f"{table}.json missing fields: {sorted(missing)}")
    data.setdefault("table_name", table)  # defaults to the file name
    if data["table_name"] != table:
        raise MetadataError(f"table_name '{data['table_name']}' != file name '{table}'")
    return data
# COMMAND ----------


def load_all(layer_root, source) -> dict:
    src = load_source(layer_root, source)
    tables = {t: load_table(layer_root, source, t) for t in list_tables(layer_root, source)}
    return {"source": src, "tables": tables}


# ---------------------------------------------------------------- paths
# COMMAND ----------


def landing_path(src, tbl) -> str:
    """CSV landing folder for a table: <landing_volume>/<source>/<table>/"""
    vol = src["landing"]["volume"].rstrip("/")
    return f"{vol}/{src['source_name']}/{tbl['table_name']}"
# COMMAND ----------


def raw_trusted_path(src, tbl) -> str:
    """Legacy volume path for raw-trusted Delta (superseded by UC tables)."""
    vol = src["raw_trusted"]["volume"].rstrip("/")
    return f"{vol}/{src['source_name']}/{tbl['table_name']}"
# COMMAND ----------


def raw_trusted_table(src, tbl) -> str:
    """Raw-trusted Unity Catalog table: <catalog>.<schema>.<source>_<table>."""
    t = src["raw_trusted"]["target"]
    return f"{t['catalog']}.{t['schema']}.{src['source_name']}_{tbl['table_name']}"
# COMMAND ----------


def source_data_path(src, tbl) -> str:
    """Resolve the physical source location for a table."""
    spec = tbl["source"]
    if spec.get("format") == "delta":
        return spec["path"]  # a fully-qualified Unity Catalog table
    base = str(src["connection"].get("path", "")).rstrip("/")
    rel = str(spec.get("path", "")).strip()
    return f"{base}/{rel}" if rel else base
