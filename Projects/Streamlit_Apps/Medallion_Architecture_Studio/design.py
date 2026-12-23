"""Metadata model for Medallion Architecture Studio.

A *design* is the single source of truth for one pipeline: an ordered list of
LAYERS (Bronze, Silver, Gold - or anything the user invents), the NODES that live
in them (sources, sub-layers, reports), and the FLOW edges between nodes
(a DAG: any node may fan out to many and merge from many).

Every mutation - from the canvas, the toolbar or the AI assistant - goes through
apply_op / apply_ops, so validation, layer ordering and version history behave
identically no matter who asked for the change.

Templates are just factory functions that return a design; the three-layer
medallion architecture ships as the default, but nothing in the model is tied
to it.
"""
import copy
import json
import re
import uuid

# --------------------------------------------------------------------- catalogue

# what a sub-layer node can DO (the executor keys). Keep the set closed: the AI
# is only ever allowed to emit these, and exec_engine dispatches on them.
PURPOSES = {
    "landing":     {"label": "Landing",       "icon": "download", "hint": "keep data exactly as received"},
    "raw":         {"label": "Raw load",      "icon": "database", "hint": "load all files into tables with audit details"},
    "raw_trusted": {"label": "Raw trusted",   "icon": "shield",   "hint": "apply types, drop duplicates, isolate bad records"},
    "cleanse":     {"label": "Cleanse",       "icon": "wrench",   "hint": "standardise, fix and validate records"},
    "conform":     {"label": "Conform",       "icon": "filter",   "hint": "map to shared schema and business vocabulary"},
    "enrich":      {"label": "Enrich",        "icon": "sparkles", "hint": "join datasets and add derived attributes"},
    "model":       {"label": "Core model",   "icon": "gem",      "hint": "facts, dimensions and surrogate keys"},
    "aggregate":   {"label": "Aggregate",    "icon": "coins",    "hint": "pre-computed rollups and summaries"},
    "mart":       {"label": "Business mart", "icon": "table",     "hint": "business-ready datasets for one team"},
    "custom":      {"label": "Custom logic",  "icon": "zap",      "hint": "user-defined transformation step"},
    "report":      {"label": "Report",        "icon": "bar",      "hint": "charts, KPIs and plain-English summaries"},
}

# node kinds: source = external system, sub = layer member, report = terminal view
KINDS = {"source": "Source", "sub": "Sub-layer", "report": "Report"}

LOAD_TYPES = ["full", "append", "merge", "history"]          # history = SCD2

# ---- metadata-driven form specs -------------------------------------------
# One declarative form per purpose: the drawers render these, exec_engine
# honours them. Field types: select | toggle | text. show_if: {key: [values]}.
# Every option below has ready backend code in exec_engine.py.
FILE_FORMATS = ["csv", "excel", "json", "ndjson", "txt"]
DELIMITERS = [",", ";", "|", "\\t"]

FORMS = {
    "landing": {
        "title": "Ingestion",
        "fields": [
            {"k": "source_format", "label": "File type", "t": "select", "opts": FILE_FORMATS,
             "def": "csv", "hint": "format of the files that land here"},
            {"k": "delimiter", "label": "Delimiter", "t": "select", "opts": DELIMITERS,
             "def": ",", "hint": "column separator", "show_if": {"source_format": ["csv", "txt"]}},
            {"k": "has_header", "label": "First row is header", "t": "toggle", "def": True,
             "show_if": {"source_format": ["csv", "txt", "excel"]}},
            {"k": "sheet", "label": "Sheet name", "t": "text", "def": "",
             "hint": "excel sheet (blank = first)", "show_if": {"source_format": ["excel"]}},
            {"k": "encoding", "label": "Encoding", "t": "select", "opts": ["utf-8", "latin-1"],
             "def": "utf-8", "show_if": {"source_format": ["csv", "txt"]}},
            {"k": "load_type", "label": "Load type", "t": "select", "opts": LOAD_TYPES,
             "def": "full", "hint": "full refresh, append, merge on key, or SCD2 history"},
            {"k": "merge_keys", "label": "Business key(s)", "t": "text", "def": "",
             "hint": "comma separated, e.g. order_id", "show_if": {"load_type": ["merge", "history"]}},
            {"k": "track_cols", "label": "SCD2 tracked columns", "t": "text", "def": "",
             "hint": "changes here open a new version", "show_if": {"load_type": ["history"]}},
        ],
    },
    "raw": {
        "title": "Raw load",
        "fields": [
            {"k": "load_type", "label": "Load type", "t": "select", "opts": LOAD_TYPES, "def": "full"},
            {"k": "merge_keys", "label": "Business key(s)", "t": "text", "def": "",
             "show_if": {"load_type": ["merge", "history"]}},
            {"k": "track_cols", "label": "SCD2 tracked columns", "t": "text", "def": "",
             "show_if": {"load_type": ["history"]}},
            {"k": "audit", "label": "Audit columns", "t": "toggle", "def": True,
             "hint": "adds _loaded_at and _source_node"},
        ],
    },
    "raw_trusted": {
        "title": "Raw trusted",
        "fields": [
            {"k": "dedupe_keys", "label": "Dedupe key(s)", "t": "text", "def": "",
             "hint": "blank = whole-row duplicates"},
            {"k": "bad_rules", "label": "Validation rules", "t": "select",
             "opts": ["all", "negative qty", "unknown customer", "blank key"], "def": "all"},
            {"k": "bad_action", "label": "Bad rows", "t": "select",
             "opts": ["quarantine", "drop", "keep"], "def": "quarantine"},
        ],
    },
    "cleanse": {
        "title": "Cleanse",
        "fields": [
            {"k": "standardize_headers", "label": "Standardize headers", "t": "toggle",
             "def": True, "hint": "snake_case, trimmed, unique"},
            {"k": "trim_strings", "label": "Trim & collapse spaces", "t": "toggle", "def": True},
            {"k": "fix_case", "label": "Text case", "t": "select", "opts": ["none", "lower", "title"],
             "def": "none"},
            {"k": "date_cols", "label": "Date columns", "t": "text", "def": "",
             "hint": "comma separated, parsed to dates"},
        ],
    },
    "conform": {
        "title": "Conform",
        "fields": [
            {"k": "snake_case", "label": "snake_case columns", "t": "toggle", "def": True},
            {"k": "lower_values", "label": "Lowercase category values", "t": "toggle", "def": True},
        ],
    },
    "enrich": {
        "title": "Enrich",
        "fields": [
            {"k": "derive", "label": "Derived columns", "t": "select",
             "opts": ["line_total", "order_month", "both", "none"], "def": "both"},
        ],
    },
    "model": {
        "title": "Core model",
        "fields": [
            {"k": "schema", "label": "Schema shape", "t": "select", "opts": ["star", "flat"],
             "def": "star"},
            {"k": "surrogate", "label": "Surrogate keys", "t": "toggle", "def": True},
        ],
    },
    "aggregate": {
        "title": "Aggregate",
        "fields": [
            {"k": "group_by", "label": "Group by", "t": "text", "def": "",
             "hint": "comma separated columns, blank = smart pick"},
            {"k": "measures", "label": "Measures", "t": "text", "def": "",
             "hint": "col:agg pairs, e.g. line_total:sum"},
        ],
    },
    "mart": {
        "title": "Business mart",
        "fields": [
            {"k": "columns", "label": "Columns", "t": "text", "def": "",
             "hint": "comma separated projection, blank = all"},
        ],
    },
    "report": {
        "title": "Report",
        "fields": [
            {"k": "kpis", "label": "KPIs", "t": "select", "opts": ["all", "revenue", "orders", "rows"],
             "def": "all"},
        ],
    },
    "custom": {"title": "Custom logic", "fields": []},
}


def form_defaults(purpose):
    return {f["k"]: f.get("def") for f in FORMS.get(purpose, {}).get("fields", [])}


def normalize_config(purpose, cfg):
    """Keep only known form keys (plus upload/source keys), applying defaults."""
    known = {f["k"] for f in FORMS.get(purpose, {}).get("fields", [])} | {"sourceName", "sourceFile", "file"}
    out = {k: v for k, v in (cfg or {}).items() if k in known}
    for k, v in form_defaults(purpose).items():
        out.setdefault(k, v)
    return out

LAYER_COLORS = ["#c2884e", "#8b99b0", "#d9a521", "#0d9488", "#9d5bd2", "#3a7bd5", "#d97706", "#d64550"]

_COL_W, _ROW_H = 300, 108                                     # auto-layout grid


def _rid(prefix):
    return prefix + re.sub(r"[^a-z0-9]+", "", uuid.uuid4().hex)[:7]


def _clean_name(name, fallback="New layer"):
    return str(name or "").strip()[:40] or fallback


# --------------------------------------------------------------------- factories

def new_design(name="Untitled pipeline", template="medallion"):
    """Build a fresh design from a template."""
    d = {"id": _rid("d_"), "name": _clean_name(name, "Untitled pipeline"), "rev": 1,
         "layers": [], "nodes": [], "edges": [], "history": []}
    if template == "medallion":
        _template_medallion(d)
    elif template == "elt":
        _template_elt(d)
    # "blank" and anything else: empty canvas
    return d


def _lay(d, name, color, desc=""):
    d["layers"].append({"id": _rid("l_"), "name": name, "color": color, "desc": desc})
    return d["layers"][-1]["id"]


def _nod(d, layer, name, purpose, kind="sub", desc="", x=0, y=0, config=None):
    d["nodes"].append({"id": _rid("n_"), "kind": kind, "layer": layer, "name": _clean_name(name),
                       "purpose": purpose, "desc": str(desc or "")[:160],
                       "x": int(x), "y": int(y), "config": dict(config or {})})
    return d["nodes"][-1]["id"]


def _template_medallion(d):
    """The default template: Sources + the classic three layers + Reports."""
    src = _lay(d, "Sources", "#7c7263", "External systems feeding the pipeline")
    brz = _lay(d, "Bronze", "#c2884e", "Raw ingestion - immutable landing zone")
    slv = _lay(d, "Silver", "#8b99b0", "Clean, conformed, business-ready data")
    gld = _lay(d, "Gold", "#d9a521", "Facts, dimensions and marts")
    rep = _lay(d, "Reports", "#0d9488", "Dashboards and analysis")
    s_pos = _nod(d, src, "Coffee POS", "landing", "source", "messy order files - mixed dates, dirty emails")
    b1 = _nod(d, brz, "Landing", "landing", desc="exact bytes as received, nothing touched")
    b2 = _nod(d, brz, "Raw", "raw", desc="every file loaded with audit details")
    b3 = _nod(d, brz, "Raw Trusted", "raw_trusted", desc="typed, deduped, bad rows isolated")
    s1 = _nod(d, slv, "Cleansed", "cleanse", desc="standardised formats, fixed values")
    s2 = _nod(d, slv, "Conformed", "conform", desc="one shared schema and vocabulary")
    s3 = _nod(d, slv, "Enriched", "enrich", desc="joined with reference data")
    g1 = _nod(d, gld, "Core Model", "model", desc="star schema: facts and dimensions")
    g2 = _nod(d, gld, "Business Marts", "mart", desc="team-ready datasets")
    r1 = _nod(d, rep, "Executive Report", "report", "report", desc="KPIs, charts and an AI summary")
    for a, b in ((s_pos, b1), (b1, b2), (b2, b3), (b3, s1), (s1, s2), (s2, s3),
                 (s3, g1), (g1, g2), (g2, r1)):
        d["edges"].append({"from": a, "to": b})
    auto_layout(d)


def _template_elt(d):
    """A two-layer extract-load template to show layers are free-form."""
    src = _lay(d, "Extract", "#7c7263", "Source systems")
    tgt = _lay(d, "Load", "#0d9488", "Straight into the serving layer")
    a = _nod(d, src, "Orders feed", "landing", "source", "order events")
    b = _nod(d, tgt, "Serving table", "raw", desc="loaded 1:1 for BI")
    d["edges"].append({"from": a, "to": b})
    auto_layout(d)


TEMPLATES = {"medallion": "Sources to Bronze to Silver to Gold to Reports",
             "elt": "Two layers: extract then load",
             "blank": "Empty canvas"}


# --------------------------------------------------------------------- helpers

def _ref_layer(d, ref):
    """Layer lookup by id or (case-insensitive) name."""
    for l in d["layers"]:
        if l["id"] == ref or l["name"].lower() == str(ref).strip().lower():
            return l
    return None


def _ref_node(d, ref):
    """Node lookup by id or (case-insensitive) name."""
    for n in d["nodes"]:
        if n["id"] == ref or n["name"].lower() == str(ref).strip().lower():
            return n
    return None


def node(d, nid):
    for n in d["nodes"]:
        if n["id"] == nid:
            return n
    return None


def layer(d, lid):
    for l in d["layers"]:
        if l["id"] == lid:
            return l
    return None


def layer_index(d, lid):
    for i, l in enumerate(d["layers"]):
        if l["id"] == lid:
            return i
    return -1


def auto_layout(d):
    """Grid positions: each layer is a column, nodes stack inside it."""
    for i, l in enumerate(d["layers"]):
        col_x = 40 + i * _COL_W
        y = 40
        for n in d["nodes"]:
            if n["layer"] == l["id"]:
                n["x"], n["y"] = col_x, y
                y += _ROW_H


def _has_cycle(d):
    """DFS cycle check over the flow edges."""
    out = {}
    for e in d["edges"]:
        out.setdefault(e["from"], []).append(e["to"])
    state = {}
    def visit(nid):
        if state.get(nid) == 1:
            return True
        if state.get(nid) == 2:
            return False
        state[nid] = 1
        for t in out.get(nid, []):
            if visit(t):
                return True
        state[nid] = 2
        return False
    return any(visit(n["id"]) for n in d["nodes"])


def downstream(d, nid):
    """Impact set: every node reachable from nid (used before changes/removals)."""
    out = {}
    for e in d["edges"]:
        out.setdefault(e["from"], []).append(e["to"])
    seen, stack = set(), [nid]
    while stack:
        cur = stack.pop()
        for t in out.get(cur, []):
            if t not in seen:
                seen.add(t)
                stack.append(t)
    return seen


def validate(d):
    """Return a list of structural problems (empty list = healthy design)."""
    issues = []
    nids = {n["id"] for n in d["nodes"]}
    lids = {l["id"] for l in d["layers"]}
    for n in d["nodes"]:
        if n["layer"] not in lids:
            issues.append("node " + n["name"] + " is not attached to any layer")
        if n["purpose"] not in PURPOSES and n["kind"] != "source":
            issues.append("node " + n["name"] + " has an unknown purpose")
    for e in d["edges"]:
        if e["from"] not in nids or e["to"] not in nids:
            issues.append("an edge points at a node that no longer exists")
        elif e["from"] == e["to"]:
            issues.append("an edge loops back to its own node")
    if _has_cycle(d):
        issues.append("the flow contains a cycle - layers must run in one direction")
    for l in d["layers"]:
        if not any(n["layer"] == l["id"] for n in d["nodes"]):
            issues.append("layer " + l["name"] + " is empty (harmless, but runnable layers should have nodes)")
    return issues


# --------------------------------------------------------------------- ops

# every mutation funnels through here. Ops come from the canvas sync, the
# toolbar, or the AI assistant (after normalize_ops has vetted them).
def apply_op(d, op):
    """Apply one op dict. Returns (ok, message)."""
    kind = op.get("op")
    d["rev"] = int(d.get("rev", 1)) + 1

    if kind == "add_layer":
        color = op.get("color") or LAYER_COLORS[len(d["layers"]) % len(LAYER_COLORS)]
        lid = _rid("l_")
        d["layers"].append({"id": lid, "name": _clean_name(op.get("name")), "color": color,
                             "desc": str(op.get("desc") or "")[:160]})
        anchor = _ref_layer(d, op.get("insert_after")) if op.get("insert_after") else None
        if anchor:
            i = layer_index(d, anchor["id"]) + 1
            d["layers"].insert(i, d["layers"].pop())
        return True, "layer added"

    if kind == "rename_layer":
        l = _ref_layer(d, op.get("layer"))
        if not l:
            return False, "layer not found"
        l["name"] = _clean_name(op.get("name"), l["name"])
        if op.get("desc") is not None:
            l["desc"] = str(op["desc"])[:160]
        return True, "layer updated"

    if kind == "remove_layer":
        l = _ref_layer(d, op.get("layer"))
        if not l:
            return False, "layer not found"
        victims = {n["id"] for n in d["nodes"] if n["layer"] == l["id"]}
        d["nodes"] = [n for n in d["nodes"] if n["layer"] != l["id"]]
        d["edges"] = [e for e in d["edges"]
                       if e["from"] not in victims and e["to"] not in victims]
        d["layers"] = [x for x in d["layers"] if x["id"] != l["id"]]
        return True, "layer " + l["name"] + " and its " + str(len(victims)) + " node(s) removed"

    if kind == "add_node":
        l = _ref_layer(d, op.get("layer")) or (d["layers"][-1] if d["layers"] else None)
        if not l:
            return False, "add a layer first"
        nk = op.get("kind") if op.get("kind") in KINDS else "sub"
        purpose = op.get("purpose") if op.get("purpose") in PURPOSES else (
            "landing" if nk == "source" else "report" if nk == "report" else "custom")
        nid = _rid("n_")
        cfg = op.get("config") if isinstance(op.get("config"), dict) else {}
        if cfg.get("load") not in LOAD_TYPES:
            cfg.pop("load", None)
        d["nodes"].append({"id": nid, "kind": nk, "layer": l["id"],
                            "name": _clean_name(op.get("name"), "New " + KINDS[nk]),
                            "purpose": purpose, "desc": str(op.get("desc") or "")[:160],
                            "x": int(op.get("x") or 0), "y": int(op.get("y") or 0), "config": cfg})
        if not d["nodes"][-1]["x"]:
            auto_layout(d)
        return True, "node added"

    if kind in ("rename_node", "configure_node"):
        n = _ref__ref_node(d, op.get("node"))
        if not n:
            return False, "node not found"
        if kind == "rename_node":
            if op.get("name"):
                n["name"] = _clean_name(op["name"], n["name"])
            if op.get("desc") is not None:
                n["desc"] = str(op["desc"])[:160]
        if kind == "configure_node":
            if op.get("purpose") in PURPOSES and n["kind"] != "source":
                n["purpose"] = op["purpose"]
            if isinstance(op.get("config"), dict):
                cfg = {k: v for k, v in op["config"].items()
                       if k != "load" or v in LOAD_TYPES}
                n["config"].update(cfg)
            if op.get("desc") is not None:
                n["desc"] = str(op["desc"])[:160]
        return True, "node updated"

    if kind == "remove_node":
        n = _ref__ref_node(d, op.get("node"))
        if not n:
            return False, "node not found"
        d["nodes"] = [x for x in d["nodes"] if x["id"] != n["id"]]
        d["edges"] = [e for e in d["edges"] if e["from"] != n["id"] and e["to"] != n["id"]]
        return True, "node removed"

    if kind == "move_node":
        n = _ref__ref_node(d, op.get("node"))
        l = _ref_layer(d, op.get("layer"))
        if not n or not l:
            return False, "node or layer not found"
        n["layer"] = l["id"]
        return True, n["name"] + " moved to " + l["name"]

    if kind == "connect":
        a, b = _ref_node(d, op.get("from")), _ref_node(d, op.get("to"))
        if not a or not b:
            return False, "node not found"
        if a["id"] == b["id"]:
            return False, "a node cannot flow into itself"
        if any(e["from"] == a["id"] and e["to"] == b["id"] for e in d["edges"]):
            return False, "those nodes are already connected"
        d["edges"].append({"from": a["id"], "to": b["id"]})
        if _has_cycle(d):
            d["edges"].pop()
            return False, "that connection would create a cycle"
        return True, a["name"] + " now flows into " + b["name"]

    if kind == "disconnect":
        a, b = op.get("from"), op.get("to")
        before = len(d["edges"])
        d["edges"] = [e for e in d["edges"] if not (e["from"] == a and e["to"] == b)]
        if len(d["edges"]) == before:
            return False, "no such connection"
        return True, "connection removed"

    if kind == "reorder_layer":
        i = layer_index(d, op.get("layer"))
        if i < 0:
            return False, "layer not found"
        try:
            j = max(0, min(len(d["layers"]) - 1, int(op.get("index", i))))
        except (TypeError, ValueError):
            j = i
        d["layers"].insert(j, d["layers"].pop(i))
        return True, "layer reordered"

    if kind == "add_step":
        n = node(d, op.get("node"))
        if not n:
            return False, "node not found"
        steps = n.setdefault("steps", [])
        steps.append({"id": _rid("s_"), "name": _clean_name(op.get("name"), "Step"),
                      "purpose": op.get("purpose") if op.get("purpose") in PURPOSES else "custom",
                      "desc": str(op.get("desc") or "")[:400], "config": {}})
        return True, "step added to " + n["name"]

    if kind == "configure_step":
        n = node(d, op.get("node"))
        if not n:
            return False, "node not found"
        for s in n.get("steps") or []:
            if s["id"] == op.get("step") or _clean_name(s["name"]).lower() == _clean_name(op.get("step")).lower():
                if op.get("name"):
                    s["name"] = _clean_name(op["name"], s["name"])
                if op.get("purpose") in PURPOSES:
                    s["purpose"] = op["purpose"]
                if op.get("desc") is not None:
                    s["desc"] = str(op["desc"])[:400]
                return True, "step updated"
        return False, "step not found"

    if kind == "remove_step":
        n = node(d, op.get("node"))
        if not n:
            return False, "node not found"
        before = len(n.get("steps") or [])
        n["steps"] = [s for s in (n.get("steps") or [])
                      if s["id"] != op.get("step") and _clean_name(s["name"]).lower() != _clean_name(op.get("step")).lower()]
        if len(n.get("steps") or []) == before:
            return False, "step not found"
        return True, "step removed"

    d["rev"] -= 1
    return False, "unknown op"


def apply_ops(d, ops):
    """Apply a batch; returns (ok_msgs, error_msgs) without stopping at the first failure."""
    oks, errs = [], []
    for op in ops or []:
        if not isinstance(op, dict):
            errs.append("skipped a malformed op")
            continue
        ok, msg = apply_op(d, op)
        (oks if ok else errs).append(msg)
    return oks, errs


# --------------------------------------------------------------------- versions

def add_version(d, label):
    """Snapshot the CURRENT design BEFORE a change is applied (call this first).
    Each entry is a 'before' state, so rollback(n) restores the design as it was
    prior to the last n change-groups."""
    d.setdefault("history", []).append({"rev": d["rev"], "label": str(label or "")[:60],
                                         "design": copy.deepcopy({k: v for k, v in d.items() if k != "history"})})
    if len(d["history"]) > 25:
        d["history"] = d["history"][-25:]


def rollback(d, steps=1):
    """Restore the design as it was before the last `steps` change-groups."""
    h = d.get("history") or []
    if not h:
        return None
    n = max(1, steps)
    idx = max(0, len(h) - n)
    snap = copy.deepcopy(h[idx]["design"])
    snap["history"] = h[:idx]
    snap["rev"] = d.get("rev", 1) + 1
    return snap


# --------------------------------------------------------------------- canvas + AI

def snapshot_payload(d, run_states=None):
    """design -> canvas payload {layers, nodes, edges, purposes, loadTypes}."""
    run_states = run_states or {}
    nodes = []
    for n in d["nodes"]:
        l = layer(d, n["layer"]) or {}
        st = run_states.get(n["id"])
        nodes.append({"id": n["id"], "kind": n["kind"], "layer": n["layer"],
                      "layerName": l.get("name", ""), "layerColor": l.get("color", "#7c7263"),
                      "name": n["name"], "purpose": n["purpose"], "desc": n["desc"],
                      "config": n["config"], "x": n["x"], "y": n["y"],
                      "steps": n.get("steps") or [],
                      "status": (st or {}).get("state", "") if isinstance(st, dict) else (st or ""),
                      "rows": (st or {}).get("rows") if isinstance(st, dict) else None})
    return {"layers": d["layers"], "nodes": nodes,
            "edges": [{"from": e["from"], "to": e["to"]} for e in d["edges"]],
            "purposes": PURPOSES, "loadTypes": LOAD_TYPES}


def sync_from_canvas(d, sync):
    """Apply the canvas sync payload: positions always; names/descs/configs when
    present; membership moves when the node sits in another band; added/removed
    nodes and wires when the user drew them; layer list changes (add / rename /
    colour / remove / reorder by band x). The canvas is truth for layout."""
    if not isinstance(sync, dict) or not isinstance(sync.get("nodes"), list):
        return None
    # ---- layers: merge by id, then order by the x of the band the canvas reported
    if isinstance(sync.get("layers"), list):
        incoming = {l.get("id"): l for l in sync["layers"] if isinstance(l, dict) and l.get("id")}
        for lid, l in incoming.items():
            cur = layer(d, lid)
            if cur is None:
                d["layers"].append({"id": lid, "name": _clean_name(l.get("name"), "Layer"),
                                     "color": l.get("color") or LAYER_COLORS[len(d["layers"]) % len(LAYER_COLORS)],
                                     "desc": str(l.get("desc") or "")[:160]})
                cur = d["layers"][-1]
            if l.get("name"):
                cur["name"] = _clean_name(l["name"], cur["name"])
            if l.get("color"):
                cur["color"] = str(l["color"])[:9]
            if l.get("desc") is not None:
                cur["desc"] = str(l["desc"])[:160]
        d["layers"] = [l for l in d["layers"] if l["id"] in incoming]
        order = {l.get("id"): (l.get("x") if isinstance(l.get("x"), (int, float)) else 0)
                 for l in sync["layers"] if isinstance(l, dict)}
        d["layers"].sort(key=lambda l: order.get(l["id"], 0))
    known = {n["id"] for n in sync["nodes"]}
    d["nodes"] = [n for n in d["nodes"] if n["id"] in known]
    d["edges"] = [e for e in d["edges"] if e["from"] in known and e["to"] in known]

    def _merge_steps(n, cn):
        """Sync a node's sub-steps (ADF-style activities) from the canvas payload."""
        if "steps" not in cn:
            return
        cur = {s["id"]: s for s in (n.get("steps") or [])}
        merged = []
        for cs in (cn.get("steps") or [])[:60]:
            if not isinstance(cs, dict) or not cs.get("id"):
                continue
            sid = str(cs["id"])[:24]
            s = cur.get(sid) or {"id": sid}
            s["name"] = str(cs.get("name") or s.get("name") or "Step")[:40]
            s["purpose"] = cs.get("purpose") if cs.get("purpose") in PURPOSES else s.get("purpose", "custom")
            s["desc"] = str(cs.get("desc") or "")[:400]
            if isinstance(cs.get("config"), dict):
                cfg = dict(s.get("config") or {})
                cfg.update(cs["config"])
                s["config"] = cfg
            merged.append(s)
        if merged:
            n["steps"] = merged
        else:
            n.pop("steps", None)
    by_id = {n["id"]: n for n in d["nodes"]}
    for cn in sync["nodes"]:
        n = by_id.get(cn.get("id"))
        if not n:
            # node created on the canvas - adopt it into the design so Run/AI see it
            cid = str(cn.get("id") or "")[:24]
            if not cid or cid in by_id:
                continue
            tgt0 = layer(d, cn.get("layer")) or (d["layers"][0] if d["layers"] else None)
            if tgt0 is None:
                continue
            n = {"id": cid, "kind": cn.get("kind") if cn.get("kind") in KINDS else "sub",
                 "layer": tgt0["id"], "name": _clean_name(cn.get("name"), "New node"),
                 "purpose": cn.get("purpose") if cn.get("purpose") in PURPOSES else "custom",
                 "desc": str(cn.get("desc") or "")[:160],
                 "config": dict(cn.get("config")) if isinstance(cn.get("config"), dict) else {},
                 "x": int(cn.get("x") or 0), "y": int(cn.get("y") or 0)}
            d["nodes"].append(n)
            by_id[cid] = n
        n["x"], n["y"] = int(cn.get("x") or 0), int(cn.get("y") or 0)
        _merge_steps(n, cn)
        if cn.get("name"):
            n["name"] = str(cn["name"])[:40]
        if cn.get("desc") is not None:
            n["desc"] = str(cn["desc"])[:160]
        if isinstance(cn.get("config"), dict):
            n["config"].update({k: v for k, v in cn["config"].items()
                                 if k != "load" or v in LOAD_TYPES})
        if cn.get("purpose") in PURPOSES and n["kind"] != "source":
            n["purpose"] = cn["purpose"]
        tgt = layer(d, cn.get("layer"))
        if tgt and tgt["id"] != n["layer"]:
            n["layer"] = tgt["id"]
    incoming = set()
    for e in sync.get("edges") or []:
        f, t = e.get("from"), e.get("to")
        if f in by_id and t in by_id and f != t:
            incoming.add((f, t))
    d["edges"] = [{"from": f, "to": t} for (f, t) in incoming]
    warn = None
    if _has_cycle(d):
        warn = "the drawn flow has a cycle - fix it on the canvas before running"
    # nodes whose layer vanished entirely were dropped with the band above
    lids = {l["id"] for l in d["layers"]}
    d["nodes"] = [n for n in d["nodes"] if n["layer"] in lids]
    d["rev"] = int(d.get("rev", 1)) + 1
    return warn


def to_ai_context(d):
    """Compact JSON of the design for the assistant's system prompt."""
    slim = {"name": d["name"],
            "layers": [{"id": l["id"], "name": l["name"], "order": i}
                       for i, l in enumerate(d["layers"])],
            "nodes": [{"id": n["id"], "layer": n["layer"], "name": n["name"],
                       "kind": n["kind"], "purpose": n["purpose"], "desc": n["desc"][:80],
                       "steps": [{"name": s.get("name", ""), "purpose": s.get("purpose", ""),
                                  "desc": (s.get("desc") or "")[:60]}
                                 for s in (n.get("steps") or [])[:8]]}
                      for n in d["nodes"]],
            "edges": d["edges"]}
    return json.dumps(slim, separators=(",", ":"))
