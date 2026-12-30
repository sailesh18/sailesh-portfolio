"""MDIF Console — wizard model, validation and metadata plan builder."""

import json
import re

from config import MDIF_REL, MDIF_WS

from mdif_api import existing_sources


# -------------------------------------------------------------------- state
def default_wiz():
    return {
        "ts": 0, "step": 1, "source_name": "", "layers": ["bronze"],
        "trigger_mode": "manual", "cron": "",
        "tz": "Asia/Kolkata", "paths": "", "wait": 60, "cooldown": 300,
        "paused": False, "commit_message": "", "error": "",
        "tables": [], "models": [], "reports": [],
        "cleans": {},  # per bronze-table clean spec {pk, not_null, derived, drop, regex}
        "kind": "api", "notebook": "", "params": "", "timeout": 600,
        "path": "", "fmt": "csv",
        "freq": "daily", "rtime": "06:00", "rh": 2,
        "wdays": ["MON", "TUE", "WED", "THU", "FRI"],
    }


def default_deploy():
    return {"phase": "idle", "started": 0}


# ------------------------------------------------- wizard model & validation
def _parse_lines(v):
    out = []
    for ln in (v or "").splitlines():
        ln = ln.strip()
        if ln and ":" in ln:
            k, _, vv = ln.partition(":")
            out.append([k.strip(), vv.strip()])
    return out


def _split_csv(v):
    return [x.strip() for x in (v or "").split(",") if x.strip()]


def _parse_params(v):
    if not (v or "").strip():
        return {}
    return json.loads(v)  # raises on bad json -> caught by validate


def build_plan(mz):
    """Wizard model -> ({files, layers, source, msg}, [errors])."""
    errors = []
    src = mz["source_name"]
    files = []

    def add(layer, rel, obj):
        files.append({
            "path": f"{MDIF_WS}/{layer}/metadata/{rel}",
            "rel": f"{MDIF_REL}/{layer}/metadata/{rel}",
            "layer": layer,
            "content": json.dumps(obj, indent=2, ensure_ascii=False) + "\n"})

    layers = mz["layers"]
    existing = existing_sources()
    if "bronze" in layers and src in existing["bronze"]:
        errors.append(f"Source '{src}' already exists in bronze metadata — pick a new name or edit it outside the wizard.")

    # ---- bronze
    if "bronze" in layers:
        so = {"source_name": src}
        trig = None
        mode = mz.get("trigger_mode", "manual")
        if mode in ("cron", "both"):
            trig = {"cron_expression": mz.get("cron", "").strip(), "timezone_id": mz.get("tz", "")}
        if mode in ("file", "both"):
            ft = {"paths": _split_csv(mz.get("paths", ""))}
            if int(mz.get("wait", 60)) != 60:
                ft["wait_after_last_change_seconds"] = int(mz.get("wait", 60))
            if int(mz.get("cooldown", 300)) != 300:
                ft["min_time_between_triggers_seconds"] = int(mz.get("cooldown", 300))
            if mz.get("paused"):
                ft["paused"] = True
            trig = {**(trig or {}), **ft}
        if trig is not None:
            so["trigger"] = trig
        add("bronze", f"{src}/_source.json", so)
        for t in mz.get("tables", []):
            if t.get("kind") == "api":
                sobj = {"source_type": "api",
                        "notebook": {"path": t["notebook"]}}
                if int(t.get("timeout", 600)) != 600:
                    sobj["notebook"]["timeout"] = int(t.get("timeout", 600))
                prm = _parse_params(t.get("params", ""))
                if prm:
                    sobj["notebook"]["parameters"] = prm
            else:
                sobj = {"source_type": t.get("fmt", "csv"), "path": t.get("path", "")}
                opts = {}
                fv = (t.get("fmt") or "csv").strip().lower()
                if fv == "csv":
                    d = (t.get("delim") or "").strip()
                    if d and d != ",":
                        opts["delimiter"] = d
                elif fv in ("excel", "xlsx"):
                    for key in ("header_row", "data_row", "sheet_index"):
                        raw = str(t.get(key, "") or "").strip()
                        if raw != "":
                            opts["sheet" if key == "sheet_index" else key] = int(raw)
                if opts:
                    sobj["options"] = opts
            tab = {"source": sobj}
            if t.get("rt_on", True):
                rt = {}
                wm = (t.get("write_mode") or "scd2")
                if t.get("infer_schema", True):
                    rt["infer_schema"] = True
                if wm in ("scd2", "merge"):
                    pk = _split_csv(t.get("primary_keys", ""))
                    if pk:
                        rt["primary_keys"] = pk
                    if t.get("dedupe", True):
                        rt["dedupe"] = True
                if wm != "scd2":
                    rt["write_mode"] = wm
                if rt:
                    tab["raw_trusted"] = rt
            add("bronze", f"{src}/{t['name']}.json", tab)

    # ---- silver
    if "silver" in layers:
        so = {}
        add("silver", f"{src}/_source.json", so)
        for tn, cl in (mz.get("cleans") or {}).items():
            cobj = {}
            pk = _split_csv(cl.get("pk", ""))
            if pk:
                cobj["primary_keys"] = pk
            der = _parse_lines(cl.get("derived", ""))
            if der:
                cobj["derived_columns"] = {k: v for k, v in der}
            drp = _split_csv(cl.get("drop", ""))
            if drp:
                cobj["drop_columns"] = drp
            dq = {}
            nn = _split_csv(cl.get("not_null", ""))
            if nn:
                dq["not_null"] = nn
            rgx = _parse_lines(cl.get("regex", ""))
            if rgx:
                dq["regex"] = {k: v for k, v in rgx}
            if dq:
                cobj["dq_rules"] = dq
            add("silver", f"{src}/{tn}.json", {"clean": cobj})
        for m in mz.get("models", []):
            mo = {"type": m.get("type", "view")}
            if m.get("description"):
                mo["description"] = m["description"]
            if m.get("distinct_by"):
                mo["distinct_by"] = _split_csv(m["distinct_by"])
            mo["columns"] = [{"name": c[0], "expr": c[1]} for c in m.get("columns", [])]
            if m.get("keys"):
                mo["keys"] = _split_csv(m["keys"])
            add("silver", f"{src}/models/{m['name']}.json", mo)

    # ---- gold
    if "gold" in layers:
        so = {}
        add("gold", f"{src}/_source.json", so)
        for r in mz.get("reports", []):
            name = r.get("name", "")
            if not name.startswith("rpt_"):
                name = "rpt_" + name
            ro = {"query": r.get("query", "")}
            wm = r.get("write_mode", "overwrite")
            ro["write_mode"] = wm
            if wm in ("scd2", "merge"):
                ro["merge_keys"] = _split_csv(r.get("merge_keys", ""))
            add("gold", f"{src}/{name}.json", {"report": ro})

    msg = mz.get("commit_message") or f"MDIF: add source {src} ({', '.join(layers)})"
    return {"files": files, "layers": [L for L in ("bronze", "silver", "gold") if L in layers],
            "source": src, "msg": msg}, errors


def validate_step5(step, mz):
    """Server-side validation for the 5-step wizard (Source/Target/Schedule/Review/Deploy)."""
    if step == 1:
        if not re.fullmatch(r"[a-z][a-z0-9_]*", mz.get("source_name", "")):
            return False, "Source name must be a lowercase slug (letters, digits, underscore)."
    if step == 2:
        tables = mz.get("tables") or []
        names = [t.get("name") for t in tables]
        if not names:
            return False, "Define at least one bronze table."
        if len(set(names)) != len(names):
            return False, "Table names must be unique."
        for t in tables:
            n = t.get("name")
            if not re.fullmatch(r"[a-z][a-z0-9_]*", n or ""):
                return False, "Invalid table name: " + str(n)
            if (t.get("kind") or "api") == "api":
                if not t.get("notebook"):
                    return False, "Table " + str(n) + ": pick a notebook."
                try:
                    _parse_params(t.get("params", ""))
                except Exception:
                    return False, "Table " + str(n) + ": parameters must be valid JSON."
            elif not (t.get("path") or "").strip():
                return False, "Table " + str(n) + ": file path required."
            fv = (t.get("fmt") or "csv").strip().lower()
            if fv == "csv" and len((t.get("delim") or "").strip()) > 1:
                return False, "Table " + str(n) + ": delimiter must be a single character."
            if fv in ("excel", "xlsx"):
                for lbl, fld2 in (("Header row", "header_row"), ("Data row", "data_row"), ("Sheet index", "sheet_index")):
                    raw = str(t.get(fld2, "") or "").strip()
                    if raw != "" and not raw.isdigit():
                        return False, "Table " + str(n) + ": " + lbl + " must be a whole number (or empty)."
    if step == 3:
        cr = (mz.get("cron", "") or "").strip()
        cflds = cr.split() if cr else []
        if mz.get("trigger_mode") in ("cron", "both") and (
                not 6 <= len(cflds) <= 7 or any(not re.fullmatch(r"[0-9A-Za-z*/,?\-]+", f) for f in cflds)):
            return False, "Cron expression looks invalid (6-7 space-separated fields, quartz '?' allowed)."
        if mz.get("trigger_mode") in ("file", "both") and not mz.get("paths", "").strip():
            return False, "File-arrival trigger needs at least one path."
    if step == 4:
        _, errs = build_plan(mz)
        if errs:
            return False, " · ".join(errs)
    return True, ""
