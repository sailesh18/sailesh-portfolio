# Databricks notebook source
"""Load and validate MDIF Silver layer metadata.

Layout:
    silver/metadata/<source>/_source.json        -> source-level metadata
    silver/metadata/<source>/<table>.json        -> table-level (clean) metadata
    silver/metadata/<source>/models/<model>.json -> model object metadata
                                                     (dimensions / facts)
"""

# COMMAND ----------
import json
from pathlib import Path

from .logger import get_logger

log = get_logger("mdif.silver.metadata")

# Minimal-metadata principle: any field the framework can derive or that
# has a built-in default may be OMITTED from the JSON - only values that
# deviate are written down. Names default to their file/folder names;
# blocks with all-default content can be dropped entirely.
REQUIRED_SOURCE_FIELDS = set()  # everything has a default
REQUIRED_TABLE_FIELDS = set()  # table_name defaults to file name, clean to {}
REQUIRED_MODEL_FIELDS = {"columns", "keys"}  # model_name defaults to file name

# bronze raw-trusted is MANAGED Unity Catalog tables
DEFAULT_BRONZE = {"catalog": "workspace", "schema": "mdif_bronze"}
# cleaned sublayer output: Delta files in a volume
DEFAULT_CLEANED_VOLUME = "/Volumes/workspace/mdif_silver/cleaned"
DEFAULT_AUDIT_TABLE = "workspace.mdif_audit.mdif_ingestion_audit"
DEFAULT_TARGETS = {"catalog": "workspace", "schema": "mdif_silver"}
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

    # where silver reads bronze's raw-trusted Unity Catalog tables from
    data["bronze"] = {**DEFAULT_BRONZE, **(data.get("bronze") or {})}

    # cleaned sublayer target: Delta files in a volume
    data["clean"] = data.get("clean") or {}
    data["clean"].setdefault("volume", DEFAULT_CLEANED_VOLUME)

    data["targets"] = {**DEFAULT_TARGETS, **(data.get("targets") or {})}
    data["audit"] = data.get("audit") or {}
    data["audit"].setdefault("table", DEFAULT_AUDIT_TABLE)
    data.setdefault("max_concurrency", 4)
    return data
# COMMAND ----------


def load_table(layer_root, source, table) -> dict:
    """Load and validate one table (clean) metadata file."""
    data = _read_json(source_folder(layer_root, source) / f"{table}.json")
    missing = REQUIRED_TABLE_FIELDS - set(data)
    if missing:
        raise MetadataError(f"{table}.json missing fields: {sorted(missing)}")
    data.setdefault("table_name", table)  # defaults to the file name
    if data["table_name"] != table:
        raise MetadataError(f"table_name '{data['table_name']}' != file name '{table}'")
    data.setdefault("clean", {})  # no cleaning rules = all defaults
    return data
# COMMAND ----------


def models_folder(layer_root, source) -> Path:
    """Folder holding the source's model object specs (may not exist)."""
    return source_folder(layer_root, source) / "models"
# COMMAND ----------


def list_models(layer_root, source) -> list:
    """Sorted model object names; empty when no models/ folder exists."""
    folder = models_folder(layer_root, source)
    if not folder.is_dir():
        return []
    return sorted(p.stem for p in folder.glob("*.json"))
# COMMAND ----------


def load_model(layer_root, source, model) -> dict:
    """Load and validate one model object (dimension / fact) metadata file."""
    data = _read_json(models_folder(layer_root, source) / f"{model}.json")
    missing = REQUIRED_MODEL_FIELDS - set(data)
    if missing:
        raise MetadataError(f"model '{model}' missing fields: {sorted(missing)}")
    data.setdefault("model_name", model)  # defaults to the file name
    if data["model_name"] != model:
        raise MetadataError(f"model_name '{data['model_name']}' != file name '{model}'")
    return data
# COMMAND ----------


def load_all(layer_root, source) -> dict:
    src = load_source(layer_root, source)
    tables = {t: load_table(layer_root, source, t) for t in list_tables(layer_root, source)}
    models = {m: load_model(layer_root, source, m) for m in list_models(layer_root, source)}
    return {"source": src, "tables": tables, "models": models}


# ---------------------------------------------------------------- paths
# COMMAND ----------


def bronze_table(src, table_name: str) -> str:
    """Bronze raw-trusted Unity Catalog table: <catalog>.<schema>.<source>_<table>."""
    b = src["bronze"]
    return f"{b['catalog']}.{b['schema']}.{src['source_name']}_{table_name}"
# COMMAND ----------


def cleaned_path(src, table_name: str) -> str:
    """Cleaned Delta folder: <cleaned_volume>/<source>_<table>/"""
    vol = src["clean"]["volume"].rstrip("/")
    return f"{vol}/{src['source_name']}_{table_name}"
# COMMAND ----------


def cleaned_rejected_path(src, table_name: str) -> str:
    """Quarantine folder for rows failing DQ rules in the clean sublayer."""
    return f"{cleaned_path(src, table_name)}_rejected"
# COMMAND ----------


def _target(src, name: str) -> str:
    t = src["targets"]
    return f"{t['catalog']}.{t['schema']}.{name}"
