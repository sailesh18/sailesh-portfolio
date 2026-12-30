"""MDIF Console — Databricks REST helpers, cached metadata discovery and payload builders.

All functions here resolve session state at CALL time via st.*; nothing binds a
session at import, so these are safe to import once per process."""

import base64
import json
import os
import re
import time
import streamlit as st
from databricks.sdk import WorkspaceClient

from config import BRONZE_CUSTOM, COMMITTER_JOB, GENERATOR_NAMES, MDIF_REL, MDIF_WS, METADATA_PAT, TRANSIENT_PAT


w = WorkspaceClient()


def now_ts():
    return time.time()


def iso_ago(ts):
    if not ts:
        return "—"
    d = max(0, int(time.time() - ts / 1000))
    if d < 60:
        return f"{d}s ago"
    if d < 3600:
        return f"{d // 60}m ago"
    if d < 86400:
        return f"{d // 3600}h ago"
    return f"{d // 86400}d ago"


def dur_ms(a, b):
    if not a or not b:
        return "—"
    d = max(0, int((b - a) / 1000))
    return f"{d // 60}m {d % 60:02d}s" if d >= 60 else f"{d}s"


# --------------------------------------------------------------- API helpers
def api_get(path, query=None):
    return w.api_client.do("GET", path, query=query or {})


def api_post(path, body=None, query=None):
    return w.api_client.do("POST", path, body=body or {}, query=query or {})


def ws_mkdirs(path):
    try:
        api_post("/api/2.0/workspace/mkdirs", {"path": path})
        return True
    except Exception:
        return True  # exists already (or equivalent) — writes still verify


def ws_write(path, text):
    """Write a UTF-8 text file via the workspace import API (works on serverless)."""
    ws_mkdirs(os.path.dirname(path))
    api_post("/api/2.0/workspace/import", {
        "path": path, "format": "AUTO", "overwrite": True,
        "content": base64.b64encode(text.encode("utf-8")).decode("ascii")})


def ws_read(path):
    r = api_get("/api/2.0/workspace/export", {"path": path, "format": "AUTO"})
    return base64.b64decode(r["content"]).decode("utf-8")


def ws_listdir(path):
    try:
        r = api_get("/api/2.0/workspace/list", {"path": path})
        return r.get("objects", []) or []
    except Exception:
        return []


def jobs_list_mdif():
    out, token = [], None
    while True:
        q = {"limit": "25", "name_search": "mdif"}
        if token:
            q["page_token"] = token
        r = api_get("/api/2.1/jobs/list", q)
        out.extend(r.get("jobs", []) or [])
        token = r.get("next_page_token")
        if not token or not r.get("has_more"):
            break
    return [j for j in out if (j.get("settings", {}).get("name") or "").startswith("mdif_")]


def run_now(job_id, params=None):
    return api_post("/api/2.1/jobs/run-now",
                    {"job_parameters": params or {}}, query={"job_id": str(job_id)})


def get_run(run_id):
    return api_get("/api/2.1/jobs/runs/get", {"run_id": str(run_id)})


def active_runs():
    r = api_get("/api/2.1/jobs/runs/list", {"active_only": "true"})
    return r.get("runs", []) or []


def last_run_of(job_id):
    r = api_get("/api/2.1/jobs/runs/list", {"job_id": str(job_id), "limit": "1"})
    runs = r.get("runs", []) or []
    return runs[0] if runs else None


def cancel_run(run_id):
    return api_post("/api/2.2/jobs/runs/cancel", {"run_id": int(run_id)})


def run_task_logs(run_id):
    """Concatenated stdout of every task of a run (task-level get-output)."""
    try:
        run = get_run(run_id)
        chunks = []
        for t in run.get("tasks", []) or []:
            tr = t.get("run_id")
            if not tr:
                continue
            try:
                o = api_get("/api/2.1/jobs/runs/get-output", {"run_id": str(tr)})
                chunks.append(o.get("logs") or "")
            except Exception:
                pass
        return "\n".join(chunks)
    except Exception:
        return ""


HOST = (w.config.host or "").replace("https://", "").replace("http://", "").strip("/")


def seed_wsid():
    """Workspace id for deep links — parsed from any run page url."""
    if st.session_state.get("wsid"):
        return st.session_state["wsid"]
    try:
        r = last_run_of(COMMITTER_JOB)
        if r:
            m = re.search(r"[?&]o=(\d+)", r.get("run_page_url", "") or "")
            if m:
                st.session_state["wsid"] = m.group(1)
    except Exception:
        pass
    return st.session_state.get("wsid")


def job_url(job_id):
    wsid = seed_wsid()
    return f"https://{HOST}/jobs/{job_id}" + (f"?o={wsid}" if wsid else "")


def list_custom_notebooks():
    out = []
    for d in ("", "ingestion", "utils", "api", "factors"):
        for o in ws_listdir(f"{BRONZE_CUSTOM}/{d}" if d else BRONZE_CUSTOM):
            if o.get("object_type") == "NOTEBOOK":
                out.append({"path": o["path"], "name": o["path"].split("/")[-1]})
    return sorted(out, key=lambda x: x["name"])


def existing_sources():
    srcs = {}
    for layer in ("bronze", "silver", "gold"):
        names = set()
        for o in ws_listdir(f"{MDIF_WS}/{layer}/metadata"):
            if o.get("object_type") == "DIRECTORY":
                n = o["path"].split("/")[-1]
                if not n.startswith("_"):
                    names.add(n)
        srcs[layer] = sorted(names)
    return srcs


# ------------------------------------------------------------- bridge action
def job_detail_payload(jid):
    j = api_get("/api/2.1/jobs/get", {"job_id": str(jid)})
    stn = j.get("settings") or {}
    grp, src = classify_job(stn.get("name", ""))
    tasks = []
    for t in (stn.get("tasks") or []):
        ttype = ""
        for k in t.keys():
            if k.endswith("_task"):
                ttype = k[:-5]
                break
        tasks.append({"key": t.get("task_key"), "type": ttype})
    lr = None
    try:
        lr = last_run_of(jid)
    except Exception:
        pass
    runs = []
    try:
        rl = api_get("/api/2.1/jobs/runs/list", {"job_id": str(jid), "limit": 12})
    except Exception:
        rl = {}
    wsid = seed_wsid()
    for run in (rl.get("runs") or []):
        stt = run.get("state") or {}
        rid = run.get("run_id")
        runs.append({
            "run_id": rid,
            "state": stt.get("result_state") or stt.get("life_cycle_state"),
            "start": run.get("start_time"),
            "dur": dur_ms(run.get("start_time"), run.get("end_time")),
            "trigger": str(run.get("trigger") or ""),
            "url": f"https://{HOST}/jobs/{jid}/run/{rid}" + (f"?o={wsid}" if wsid else ""),
        })
    return {
        "id": jid, "name": stn.get("name", ""), "grp": grp, "src": src,
        "schedule": schedule_text(stn), "url": job_url(jid),
        "max_concurrency": stn.get("max_concurrency"),
        "timeout": stn.get("timeout_seconds"),
        "tasks": tasks,
        "last_ago": iso_ago(lr.get("end_time") or lr.get("start_time")) if lr else "",
        "runs": runs,
        "meta": (meta_files(src) if src else []),
    }


# ------------------------------------------------------------ jobs inventory
def classify_job(name):
    for l, n in GENERATOR_NAMES.items():
        if name == n:
            return "generator", l
    if name == "mdif_git_commit":
        return "support", "commit"
    for l in ("bronze", "silver", "gold"):
        if name.startswith(f"mdif_{l}_"):
            return l, name[len(f"mdif_{l}_"):]
    return "other", name[5:] if name.startswith("mdif_") else name


def schedule_text(stn):
    sch = stn.get("schedule")
    if sch:
        return (sch.get("quartz_cron_expression", "") + " · " + (sch.get("timezone_id", "") or ""))[:44]
    for t in stn.get("triggers") or []:
        if t.get("file_arrival"):
            n = len(t["file_arrival"].get("paths", []) or [])
            return f"file arrival · {n} path" + ("s" if n != 1 else "")
        if t.get("table_update"):
            return "table update"
    return "manual"


def classify_failure(text):
    t = (text or "").lower()
    if any(p in t for p in TRANSIENT_PAT):
        return "transient"
    if any(p in t for p in METADATA_PAT):
        return "metadata"
    return "unknown"


def runs_tasks_payload(rid):
    run = get_run(rid)
    out = {"run_id": rid, "tasks": [], "error": ""}
    for t in run.get("tasks") or []:
        st = t.get("state") or {}
        out["tasks"].append({
            "key": t.get("task_key") or t.get("run_key") or "",
            "life": st.get("life_cycle_state") or "",
            "result": st.get("result_state") or "",
            "dur": dur_ms(t.get("start_time"), t.get("end_time")),
            "cleanup": bool(t.get("cleanup_task"))})
    for t in run.get("tasks") or []:
        st = t.get("state") or {}
        if st.get("result_state") == "FAILED":
            out["error"] = (st.get("state_message") or "")[:900]
            break
    if not out["error"]:
        out["error"] = (run.get("state") or {}).get("state_message") or ""
    return out


def diagnose_payload(jid):
    j = api_get("/api/2.1/jobs/get", {"job_id": str(jid)})
    stn = j.get("settings") or {}
    grp, src = classify_job(stn.get("name", ""))
    runs = []
    try:
        rl = api_get("/api/2.1/jobs/runs/list", {"job_id": str(jid), "limit": 25}) or {}
        runs = rl.get("runs") or []
    except Exception:
        pass
    out = {"id": jid, "name": stn.get("name", ""), "src": src, "grp": grp,
           "failed_run": None, "last_good": None, "cls": "unknown",
           "root": "", "evidence": "", "fix": ""}
    fr = None
    for r in runs:
        if ((r.get("state") or {}).get("result_state") or "") == "FAILED":
            fr = r
            break
    if not fr:
        out["root"] = "No failed runs in the last 25 runs of this job."
        return out
    rid = fr.get("run_id")
    out["failed_run"] = {"id": rid,
                         "ago": iso_ago(fr.get("end_time") or fr.get("start_time")),
                         "url": fr.get("run_page_url", "")}
    logs = ""
    try:
        logs = run_task_logs(rid) or ""
    except Exception:
        pass
    tail = [l for l in logs.splitlines() if l.strip()][-40:]
    out["evidence"] = "\n".join(tail)[-4000:]
    err = ""
    for t in (fr.get("tasks") or []):
        st = t.get("state") or {}
        if st.get("result_state") == "FAILED":
            err = (st.get("state_message") or "")[:800]
            break
    if not err:
        err = (fr.get("state") or {}).get("state_message") or ""
    out["cls"] = classify_failure(err + "\n" + out["evidence"][-1500:])
    layer = grp if grp in ("bronze", "silver", "gold") else "bronze"
    if out["cls"] == "transient":
        out["root"] = ("Transient infrastructure failure (classified with MDIF self-heal rules): "
                       + (err.splitlines()[0] if err else "no message")[:200])
        out["fix"] = ("No metadata change needed \u2014 repair the run. self_heal already attempts "
                      "this automatically at the end of every job run.")
    elif out["cls"] == "metadata":
        out["root"] = "Metadata validation failure \u2014 a source/table JSON needs a change."
        out["fix"] = ("Edit the metadata for source '" + str(src) + "' under " + MDIF_REL + "/"
                      + layer + "/metadata/" + str(src) + "/ , commit it, then re-run the "
                      + layer + " generator job.")
    else:
        out["root"] = "Unclassified failure \u2014 manual review recommended."
        out["fix"] = "Open the failed run in Databricks, read the failed task log, and classify manually."
    for r in runs:
        if ((r.get("state") or {}).get("result_state") or "") == "SUCCESS":
            out["last_good"] = {"id": r.get("run_id"),
                                "ago": iso_ago(r.get("end_time") or r.get("start_time"))}
            break
    return out


def meta_files(source):
    out = []
    for layer in ("bronze", "silver", "gold"):
        base = MDIF_WS + "/" + layer + "/metadata/" + source
        try:
            entries = ws_listdir(base) or []
        except Exception:
            continue
        for e in entries:
            p = e.get("path", "")
            nm = p.rsplit("/", 1)[-1]
            if p.endswith(".json") and not nm.startswith("_"):
                out.append({"layer": layer, "path": p, "name": nm})
        try:
            for e in ws_listdir(base + "/models") or []:
                p = e.get("path", "")
                if p.endswith(".json"):
                    out.append({"layer": "silver", "path": p,
                                "name": "models/" + p.rsplit("/", 1)[-1]})
        except Exception:
            pass
    return out


def _meta_counts(layer):
    srcs = []
    try:
        srcs = sorted(existing_sources().get(layer) or [])
    except Exception:
        pass
    out = {}
    for s in srcs:
        base = MDIF_WS + "/" + layer + "/metadata/" + s
        n, models, files = 0, 0, []
        try:
            for e in ws_listdir(base) or []:
                p = e.get("path", "")
                nm = p.rsplit("/", 1)[-1]
                if p.endswith(".json") and not nm.startswith("_"):
                    n += 1
                    files.append({"layer": layer, "path": p, "name": nm})
        except Exception:
            pass
        try:
            for e in ws_listdir(base + "/models") or []:
                p = e.get("path", "")
                if p.endswith(".json"):
                    models += 1
                    files.append({"layer": "silver", "path": p,
                                  "name": "models/" + p.rsplit("/", 1)[-1]})
        except Exception:
            pass
        out[s] = {"tables": n, "models": models, "files": files}
    return out


def _runs_window(jid):
    try:
        rl = api_get("/api/2.1/jobs/runs/list",
                     {"job_id": str(jid), "limit": 60,
                      "created_after": str(int((now_ts() - 30 * 86400) * 1000))}) or {}
        return rl.get("runs") or []
    except Exception:
        return []


def build_silver_promotion(source):
    """Default silver clean specs mirroring the source's bronze tables."""
    files = []
    bronze_tables = []
    try:
        entries = ws_listdir(MDIF_WS + "/bronze/metadata/" + source) or []
    except Exception:
        entries = []
    for e in entries:
        p = e.get("path", "")
        nm = p.rsplit("/", 1)[-1]
        if p.endswith(".json") and not nm.startswith("_"):
            bronze_tables.append(nm[:-5])
    if not bronze_tables:
        raise Exception("no bronze table metadata found for source '" + source + "'")
    files.append({"path": MDIF_WS + "/silver/metadata/" + source + "/_source.json",
                  "rel": MDIF_REL + "/silver/metadata/" + source + "/_source.json",
                  "layer": "silver", "content": "{}\n"})
    for t in bronze_tables:
        pk = []
        try:
            tj = json.loads(ws_read(MDIF_WS + "/bronze/metadata/" + source + "/" + t + ".json"))
            pk = ((tj.get("raw_trusted") or {}).get("primary_keys")) or []
        except Exception:
            pass
        cobj = {"primary_keys": pk} if pk else {}
        body = {"clean": cobj} if cobj else {}
        files.append({"path": MDIF_WS + "/silver/metadata/" + source + "/" + t + ".json",
                      "rel": MDIF_REL + "/silver/metadata/" + source + "/" + t + ".json",
                      "layer": "silver",
                      "content": (json.dumps(body, indent=2, ensure_ascii=False) + "\n") if body else "{}\n"})
    return {"files": files,
            "msg": "MDIF: promote source " + source + " to silver (clean specs)"}
