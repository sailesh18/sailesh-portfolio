# Databricks notebook source
"""Minimal .xlsx reader using only the standard library (zipfile + XML).

Serverless compute ships pandas but not openpyxl; this module ingests
simple worksheets: one sheet (default the first), shared or inline strings,
numbers and booleans, and ISO dates stored as text. Style-based date
serials, formulas and charts are not evaluated - convert complex
workbooks with pandas/openpyxl on a full runtime instead.
"""

# COMMAND ----------
import io
import re
import xml.etree.ElementTree as ET
import zipfile

_M = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_CELL_RE = re.compile(r"([A-Z]+)(\d+)$")
# COMMAND ----------


def _col_index(letters: str) -> int:
    n = 0
    for ch in letters:
        n = n * 26 + (ord(ch) - 64)
    return n - 1
# COMMAND ----------


def _sheet_paths(zf):
    """Ordered (name, archive_path) for every worksheet in the workbook."""
    rels = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
    rid_target = {rel.get("Id"): rel.get("Target") for rel in rels}
    wb = ET.fromstring(zf.read("xl/workbook.xml"))
    out = []
    for sh in wb.iter(f"{{{_M}}}sheet"):
        target = rid_target.get(sh.get(f"{{{_R}}}id"), "")
        if target.startswith("/"):
            target = target.lstrip("/")
        elif not target.startswith("xl/"):
            target = "xl/" + target
        out.append((sh.get("name"), target))
    return out
# COMMAND ----------


def _cell_value(cell, shared):
    t = cell.get("t")
    if t == "inlineStr":
        is_el = cell.find(f"{{{_M}}}is")
        if is_el is None:
            return None
        return "".join(x.text or "" for x in is_el.iter(f"{{{_M}}}t"))
    v = cell.find(f"{{{_M}}}v")
    if v is None or v.text is None:
        return None
    val = v.text
    if t == "s":  # shared string index
        return shared[int(val)]
    if t == "b":
        return val == "1"
    if t in ("str", "inlineStr"):
        return val
    try:  # plain number
        f = float(val)
        return int(f) if f.is_integer() else f
    except ValueError:
        return val
# COMMAND ----------


def read_xlsx(path_or_file, sheet=0, header=True):
    """Return a pandas DataFrame for one sheet of an .xlsx file.

    `path_or_file` may be a filesystem path, bytes, or a binary file-like
    object (Spark Connect cannot read volumes as local paths on every
    compute, so bytes are piped through by callers when needed).
    """
    import pandas as pd  # available on serverless; openpyxl is not

    if isinstance(path_or_file, bytes):
        zf = zipfile.ZipFile(io.BytesIO(path_or_file))
    elif isinstance(path_or_file, str) or hasattr(path_or_file, "__fspath__"):
        zf = zipfile.ZipFile(path_or_file)
    else:
        zf = zipfile.ZipFile(io.BytesIO(path_or_file.read()))

    with zf:
        shared = []
        if "xl/sharedStrings.xml" in zf.namelist():
            root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in root.findall(f"{{{_M}}}si"):
                shared.append("".join(t.text or "" for t in si.iter(f"{{{_M}}}t")))
        sheets = _sheet_paths(zf)
        if isinstance(sheet, int):
            _, target = sheets[sheet]
        else:
            _, target = next((s for s in sheets if s[0] == sheet), sheets[0])
        ws = ET.fromstring(zf.read(target))
        rows = []
        for row in ws.iter(f"{{{_M}}}row"):
            cells = {}
            for c in row.findall(f"{{{_M}}}c"):
                m = _CELL_RE.match(c.get("r") or "")
                idx = _col_index(m.group(1)) if m else len(cells)
                cells[idx] = _cell_value(c, shared)
            rows.append(cells)

    if not rows:
        return pd.DataFrame()
    width = max((max(r) for r in rows if r), default=-1) + 1
    matrix = [[r.get(i) for i in range(width)] for r in rows]
    if header:
        cols = [str(c) if c is not None else f"col{i}" for i, c in enumerate(matrix[0])]
        data = matrix[1:]
    else:
        cols = [f"col{i}" for i in range(width)]
        data = matrix
    return pd.DataFrame(data, columns=cols)
