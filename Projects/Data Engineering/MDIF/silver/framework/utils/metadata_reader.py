"""Load and validate MDIF Silver layer metadata.

Layout:
    silver/metadata/<source>/_source.json   -> source-level metadata
    silver/metadata/<source>/<table>.json   -> table-level (model) metadata
"""

import json
from pathlib import Path

from .logger import get_logger

log = get_logger("mdif.silver.metadata")

REQUIRED_SOURCE_FIELDS = {"source_name"}
REQUIRED_TABLE_FIELDS = {"table_name", "model"}

DEFAULT_RAW_TRUSTED_VOLUME = "/Volumes/workspace/default/mdif_bronze_raw_trusted"
DEFAULT_AUDIT_TABLE = "workspace.mdif_audit.mdif_ingestion_audit"
DEFAULT_TARGETS = {"catalog": "workspace", "schema": "mdif_silver"}


class MetadataError(Exception):
    """Raised when a metadata file is missing, invalid or inconsistent."""


def _read_json(path: Path) -> dict:
    if not path.is_file():
        raise MetadataError(f"Metadata file not found: {path}")
    try:
        return json.loads(path.read_text())
    except json.JSONDecodeError as exc:
        raise MetadataError(f"Invalid JSON in {path}: {exc}") from exc


def metadata_root(layer_root) -> Path:
    return Path(layer_root) / "metadata"


def source_folder(layer_root, source) -> Path:
    folder = metadata_root(layer_root) / source
    if not folder.is_dir():
        raise MetadataError(f"Source metadata folder not found: {folder}")
    return folder


def list_tables(layer_root, source) -> list:
    """Sorted table names (file stems); underscore-prefixed files are skipped."""
    folder = source_folder(layer_root, source)
    tables = [p.stem for p in sorted(folder.glob("*.json")) if not p.name.startswith("_")]
    if not tables:
        raise MetadataError(f"No table metadata files in {folder} (expected <table>.json)")
    return tables


def load_source(layer_root, source) -> dict:
    """Load and validate _source.json, filling in defaults."""
    data = _read_json(source_folder(layer_root, source) / "_source.json")
    missing = REQUIRED_SOURCE_FIELDS - set(data)
    if missing:
        raise MetadataError(f"_source.json for '{source}' missing fields: {sorted(missing)}")
    if data["source_name"] != source:
        raise MetadataError(
            f"_source.json source_name '{data['source_name']}' != folder name '{source}'"
        )

    # where silver reads bronze's raw-trusted Delta from
    data["bronze"] = data.get("bronze") or {}
    data["bronze"].setdefault("raw_trusted_volume", DEFAULT_RAW_TRUSTED_VOLUME)

    data["targets"] = {**DEFAULT_TARGETS, **(data.get("targets") or {})}
    data["audit"] = data.get("audit") or {}
    data["audit"].setdefault("table", DEFAULT_AUDIT_TABLE)
    data.setdefault("max_concurrency", 4)
    return data


def load_table(layer_root, source, table) -> dict:
    """Load and validate one table metadata file."""
    data = _read_json(source_folder(layer_root, source) / f"{table}.json")
    missing = REQUIRED_TABLE_FIELDS - set(data)
    if missing:
        raise MetadataError(f"{table}.json missing fields: {sorted(missing)}")
    if data["table_name"] != table:
        raise MetadataError(f"table_name '{data['table_name']}' != file name '{table}'")
    return data


def load_all(layer_root, source) -> dict:
    src = load_source(layer_root, source)
    tables = {t: load_table(layer_root, source, t) for t in list_tables(layer_root, source)}
    return {"source": src, "tables": tables}


# ---------------------------------------------------------------- paths


def raw_trusted_path(src, tbl) -> str:
    """Bronze raw-trusted Delta folder: <raw_trusted_volume>/<source>/<table>/"""
    vol = src["bronze"]["raw_trusted_volume"].rstrip("/")
    return f"{vol}/{src['source_name']}/{tbl['table_name']}"


def _target(src, name: str) -> str:
    t = src["targets"]
    return f"{t['catalog']}.{t['schema']}.{name}"


def silver_table(src, tbl) -> str:
    """Curated silver table: <catalog>.<schema>.<source>_<table>."""
    return _target(src, f"{src['source_name']}_{tbl['table_name']}")


def silver_rejected_table(src, tbl) -> str:
    """Quarantine table for rows failing DQ rules."""
    return f"{silver_table(src, tbl)}_rejected"
