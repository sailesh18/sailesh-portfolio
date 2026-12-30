"""MDIF Console — a single-canvas Streamlit app for the MDIF metadata pipeline.

Architecture (streamlit-app.md skill):
  * one big HTML/CSS/JS canvas rendered via st.components.v1.html + a 3s
    st.fragment canvas for live (deploy progress / jobs); native st.* widgets
    exist ONLY as invisible plumbing for the JS→Python hidden-form bridge.
  * the wizard builds minimal-shape metadata JSONs; a deploy state machine
    writes them into the sailesh-portfolio git folder via REST, runs the git
    committer job, then the layer generator jobs, with live progress and
    the full run-log feed streamed back into the canvas.
  * the jobs tab lists every mdif_* job with schedules, last/active runs,
    trigger and cancel.
"""

import json
import os
import pickle
from concurrent.futures import ThreadPoolExecutor
import streamlit as st
import streamlit.components.v1 as components
from config import COMMITTER_JOB, GENERATOR_JOBS, PERSIST_KEYS, REPO_FS, STATE_FILE
from mdif_api import _meta_counts, _runs_window, active_runs, api_get, api_post, build_silver_promotion, cancel_run, classify_job, diagnose_payload, dur_ms, existing_sources, get_run, iso_ago, job_detail_payload, job_url, jobs_list_mdif, now_ts, run_now, run_task_logs, runs_tasks_payload, schedule_text, ws_read, ws_write
from wizard_plan import build_plan, default_deploy, default_wiz, validate_step5
from ui.views import canvas_doc, canvas_static, push_doc


st.set_page_config(page_title="MDIF Console", page_icon="◈", layout="wide",
                   initial_sidebar_state="collapsed")


if "page" not in st.session_state:
    st.session_state.page = "wizard"
    st.session_state.wiz = default_wiz()
    st.session_state.deploy = default_deploy()
    st.session_state.jobs_snapshot = {"ts": 0, "jobs": []}
    # pickle restore (survives container restarts)
    try:
        if os.path.exists(STATE_FILE):
            with open(STATE_FILE, "rb") as f:
                pk = pickle.load(f)
            for k in PERSIST_KEYS:
                if k in pk:
                    st.session_state[k] = pk[k]
    except Exception:
        pass


def save_state():
    try:
        import pickle
        payload = {k: st.session_state.get(k) for k in PERSIST_KEYS}
        with open(STATE_FILE, "wb") as f:
            pickle.dump(payload, f)
    except Exception:
        pass


ss = st.session_state


def dlog(cls, txt):
    d = ss.deploy
    d.setdefault("logs", []).append({"cls": cls, "txt": txt, "ts": int(now_ts() * 1000)})
    d["logs"] = d["logs"][-400:]
    save_state()


# ------------------------------------------------- hidden-form bridge forms
BRIDGE_LABELS = ["__nav__", "__wiz__", "__deploy__", "__job_action__", "__refresh__"]


bridge_values = {}  # populated by bridge_form() INSIDE the push fragment


def bridge_form():
    """Hidden bridge forms, rendered inside the push fragment ON PURPOSE: a form
    submit reruns ONLY this fragment (Streamlit >=1.37), so button actions never
    re-execute the main script and never re-send the canvas iframe -> no page
    refresh; each section updates in place, isolated from the others."""
    global bridge_values
    bridge_values = {}
    for _lbl in BRIDGE_LABELS:
        with st.form(_lbl, clear_on_submit=True):
            bridge_values[_lbl] = st.text_input(_lbl, key=_lbl + "_v",
                                                label_visibility="collapsed")
            st.form_submit_button(_lbl)


# -------- process bridge payloads (mutate state) -------------------------
NAV = None  # (payload processing lives in process_bridges() below)


WIZA = None


DEPLOYA = None


JOBA = None


REFR = None


def take_toasts():
    out = ss.pop("toasts", [])
    return out or []


def process_bridges():
    NAV = bridge_values["__nav__"]
    WIZA = bridge_values["__wiz__"]
    DEPLOYA = bridge_values["__deploy__"]
    JOBA = bridge_values["__job_action__"]
    REFR = bridge_values["__refresh__"]
    if NAV:
        if NAV in ("overview", "wizard", "deploy", "jobs", "diagnosis",
                   "versions", "help"):
            ss.page = NAV
        save_state()
    if WIZA:
        try:
            _a = json.loads(WIZA)
        except Exception:
            _a = {}
        act, data = _a.get("action"), _a.get("data") or {}
        if act in ("next", "back", "goto"):
            _dw = default_wiz()
            for k, v in (data or {}).items():
                if (k in ss.wiz or k in _dw) and k not in ("ts", "error", "step"):
                    ss.wiz[k] = v
            ss.wiz["error"] = ""
            ss.wiz["layers"] = ["bronze"]
            cur = ss.wiz["step"]
            if act == "back" and cur > 1:
                ss.wiz["step"] = cur - 1
            elif act == "goto":
                try:
                    ss.wiz["step"] = max(1, min(5, int(data.get("step", cur))))
                except Exception:
                    pass
            elif act == "next":
                _dw2 = default_wiz()
                for k, v in data.items():
                    if (k in ss.wiz or k in _dw2) and k not in ("ts", "error"):
                        ss.wiz[k] = v
                ok, err = validate_step5(cur, ss.wiz)
                ss.wiz["error"] = "" if ok else err
                if ok:
                    ss.wiz["step"] = min(5, cur + 1)
            ss.wiz["ts"] = int(now_ts() * 1000)
            save_state()
    if DEPLOYA:
        if DEPLOYA == "reset":
            ss.deploy = default_deploy()
            ss.wiz = default_wiz()
            ss.page = "wizard"
        else:
            ss.wiz["layers"] = ["bronze"]
            plan, errors = build_plan(ss.wiz)
            if errors:
                ss.wiz["error"] = " · ".join(errors)
                ss.page = "wizard"
            else:
                ss.deploy = {"phase": "write", "started": int(now_ts() * 1000),
                             "files": plan["files"], "written": [],
                             "layers": plan["layers"], "source": plan["source"],
                             "msg": plan["msg"], "commit_run": None, "gen_runs": {},
                             "gen_idx": 0, "logs": [], "summary": {}, "last_state": ""}
                ss.page = "deploy"
        save_state()
    if JOBA:
        parts = [p for p in JOBA.split("|||") if p != ""]
        if len(parts) >= 2 and parts[0] == "run":
            try:
                jid = int(parts[1])
                src = parts[2] if len(parts) > 2 else ""
                r = run_now(jid, {"mdif_source": src} if src else {})
                ss.setdefault("toasts", []).append(
                    {"txt": "Triggered run " + str(r.get("run_id")), "cls": "ok"})
            except Exception as e:
                ss.setdefault("toasts", []).append(
                    {"txt": "Trigger failed: " + str(e)[:120], "cls": "err"})
        elif parts[0] == "detail":
            if len(parts) < 2 or parts[1] == "back":
                ss.job_detail = None
            else:
                try:
                    ss.job_detail = job_detail_payload(int(parts[1]))
                except Exception as e:
                    ss.job_detail = {"error": "could not load job: " + str(e)[:150], "id": parts[1]}
        elif len(parts) == 2 and parts[0] == "cancel":
            try:
                cancel_run(parts[1])
                ss.setdefault("toasts", []).append({"txt": "Cancellation requested", "cls": "ok"})
            except Exception as e:
                ss.setdefault("toasts", []).append(
                    {"txt": "Cancel failed: " + str(e)[:120], "cls": "err"})
        elif parts[0] == "runtasks" and len(parts) == 2:
            try:
                ss.run_tasks = runs_tasks_payload(int(parts[1]))
            except Exception as e:
                ss.run_tasks = {"error": "could not load run: " + str(e)[:150],
                                "run_id": parts[1], "tasks": []}
        elif parts[0] == "diagnose" and len(parts) == 2:
            try:
                ss.diagnosis = {"failed": _failed_last(),
                                "dx": diagnose_payload(int(parts[1]))}
            except Exception as e:
                ss.diagnosis = {"failed": _failed_last(),
                                "dx": {"error": "diagnosis failed: " + str(e)[:150]}}
        elif JOBA == "dxdismiss":
            ss.diagnosis = {"failed": _failed_last()}
        elif parts[0] == "repair" and len(parts) == 2:
            try:
                api_post("/api/2.2/jobs/runs/repair",
                         {"run_id": int(parts[1]), "rerun_all_failed_tasks": True})
                ss.setdefault("toasts", []).append(
                    {"txt": "Repair run " + parts[1] + " triggered", "cls": "ok"})
                ss.setdefault("history", []).append(
                    {"ts": now_ts() * 1000, "repair": int(parts[1])})
            except Exception as e:
                ss.setdefault("toasts", []).append(
                    {"txt": "Repair failed: " + str(e)[:120], "cls": "err"})
        elif parts[0] == "vmeta" and len(parts) == 2:
            try:
                ss.vmeta = {"path": parts[1], "content": ws_read(parts[1])[:6000]}
            except Exception as e:
                ss.vmeta = {"path": parts[1],
                            "error": "could not read: " + str(e)[:150]}
        elif parts[0] == "promote" and len(parts) == 2:
            src = parts[1]
            if src in (existing_sources().get("silver") or []):
                ss.setdefault("toasts", []).append(
                    {"txt": "Source '" + src + "' already has silver metadata", "cls": "err"})
            else:
                try:
                    plan = build_silver_promotion(src)
                    ss.deploy = {"phase": "write", "started": int(now_ts() * 1000),
                                 "files": plan["files"], "written": [],
                                 "layers": ["silver"], "source": src,
                                 "msg": plan["msg"], "commit_run": None,
                                 "gen_runs": {}, "gen_idx": 0, "logs": [],
                                 "summary": {}, "last_state": "", "promo": True}
                    ss.wiz = default_wiz()
                    ss.wiz["source_name"] = src
                    ss.wiz["step"] = 5
                    ss.page = "deploy"
                    dlog("phase", "silver promotion: writing default clean specs")
                    ss.setdefault("toasts", []).append(
                        {"txt": "Promoting '" + src + "' to silver…", "cls": "ok"})
                except Exception as e:
                    ss.setdefault("toasts", []).append(
                        {"txt": "Promotion failed: " + str(e)[:150], "cls": "err"})
        save_state()
    if REFR == "jobs":
        ss.jobs_snapshot = {"ts": 0, "jobs": []}
        save_state()


# ------------------------------------------------------- deploy state machine
def run_life(run):
    return (run.get("state") or {}).get("life_cycle_state", "")


def run_result(run):
    return (run.get("state") or {}).get("result_state", "")


def feed_job_logs(logs, cap=200):
    """Feed a finished run's stdout into the deploy log, mapped by severity."""
    lines = [l for l in (logs or "").splitlines() if l.strip()]
    for ln in lines[-cap:]:
        c = "plain"
        if ln.startswith(("PUSHED", "COMMITTED")):
            c = "ok"
        elif ln.startswith(("ERROR", "PUSH_FAILED")) or "ERROR " in ln[:30]:
            c = "err"
        elif ln.startswith(("WARN", "PUSH_DEFERRED")):
            c = "warn"
        elif ln.startswith(("STEP", "COMMIT_SKIPPED")):
            c = "info"
        dlog(c, ln[:500])


def deploy_tick():
    d = ss.deploy
    ph = d.get("phase", "idle")
    if ph in ("idle", "done", "error"):
        return
    try:
        if ph == "write":
            for f in d["files"]:
                if f["rel"] in d["written"]:
                    continue
                ws_write(f["path"], f["content"])
                try:
                    ok = ws_read(f["path"]) == f["content"]
                except Exception:
                    ok = False
                if ok:
                    d["written"].append(f["rel"])
                    dlog("ok", "wrote " + f["rel"].split("metadata/", 1)[-1])
                else:
                    d.setdefault("write_tries", {})[f["rel"]] = d.get("write_tries", {}).get(f["rel"], 0) + 1
                    if d["write_tries"][f["rel"]] > 8:
                        d["phase"] = "error"
                        dlog("err", "gave up verifying " + f["rel"])
                    else:
                        dlog("warn", "write pending verify: " + f["rel"])
                    return
            d["phase"] = "settle"
            d["settle_until"] = now_ts() + 20
            dlog("phase", "metadata written & verified — letting the workspace FS settle 20s")
        elif ph == "settle":
            if now_ts() >= d.get("settle_until", 0):
                d["phase"] = "commit"
                dlog("phase", "starting git commit job (mdif_git_commit)")
        elif ph == "commit":
            rid = d.get("commit_run")
            if not rid:
                r = run_now(COMMITTER_JOB, {
                    "mdif_message": d["msg"],
                    "mdif_files": ",".join(f["rel"] for f in d["files"]),
                    "mdif_repo": REPO_FS})
                d["commit_run"] = r.get("run_id")
                dlog("info", "committer run " + str(d["commit_run"]) + " started")
                return
            run = get_run(rid)
            lc = run_life(run)
            if lc != d.get("last_state"):
                d["last_state"] = lc
                dlog("info", "committer: " + lc)
            if lc == "TERMINATED":
                logs = run_task_logs(rid)
                feed_job_logs(logs)
                res = run_result(run)
                committed = "COMMITTED" in logs or "COMMIT_SKIPPED" in logs
                d["summary"]["commit"] = {"state": res, "run_id": rid,
                                         "url": run.get("run_page_url", ""),
                                         "committed": committed, "pushed": "PUSHED" in logs}
                if res == "SUCCESS" and committed:
                    d["phase"] = "generate"
                    d["gen_idx"] = 0
                    d["last_state"] = ""
                    dlog("phase", "metadata committed — starting layer generators")
                else:
                    d["phase"] = "error"
                    dlog("err", "commit job failed — deploy stopped (metadata files remain on disk)")
        elif ph == "generate":
            layers = d.get("layers") or []
            i = d.get("gen_idx", 0)
            if i >= len(layers):
                d["phase"] = "done"
                dlog("phase", "deploy finished")
                ss.jobs_snapshot = {"ts": 0, "jobs": []}
                ss.setdefault("history", []).append({
                    "ts": now_ts() * 1000, "source": d.get("source", ""),
                    "layers": layers, "msg": (d.get("msg") or "")[:120],
                    "jobs": {L: ((d.get("summary") or {}).get(L) or {}).get("job_id")
                             for L in layers}})
                save_state()
                return
            L = layers[i]
            rid = (d.get("gen_runs") or {}).get(L)
            if not rid:
                # MDIF rule: max 2 layer jobs at once — run generators sequentially
                r = run_now(GENERATOR_JOBS[L], {"mdif_source": d["source"]})
                d.setdefault("gen_runs", {})[L] = r.get("run_id")
                dlog("phase", L + " generator run " + str(r.get("run_id")) + " started")
                return
            run = get_run(rid)
            lc = run_life(run)
            if lc != d.get("last_state"):
                d["last_state"] = lc
                dlog("info", L + " generator: " + lc)
            if lc == "TERMINATED":
                logs = run_task_logs(rid)
                feed_job_logs(logs, cap=120)
                res = run_result(run)
                gen_job = None
                try:
                    for j in jobs_list_mdif():
                        if (j.get("settings", {}) or {}).get("name") == f"mdif_{L}_{d['source']}":
                            gen_job = j.get("job_id")
                except Exception:
                    pass
                d["summary"][L] = {"state": res, "run_id": rid,
                                  "url": run.get("run_page_url", ""), "job_id": gen_job}
                if res == "SUCCESS":
                    dlog("ok", f"{L} generator ok — job mdif_{L}_{d['source']}"
                        + (f" (id {gen_job})" if gen_job else ""))
                else:
                    dlog("err", L + " generator failed (" + res + ") — continuing with remaining layers")
                d["gen_idx"] = i + 1
                d["last_state"] = ""
    except Exception as e:
        d["phase"] = "error"
        dlog("err", "deploy error: " + str(e)[:300])
    save_state()


def fetch_jobs(force=False):
    snap = ss.jobs_snapshot or {"ts": 0, "jobs": []}
    age = now_ts() * 1000 - (snap.get("ts") or 0)
    if not force and snap.get("jobs") and age < 20000:
        return snap
    try:
        raw = jobs_list_mdif()
    except Exception as e:
        snap["error"] = str(e)[:200]
        return snap

    def one(j):
        jid = j["job_id"]
        stn = j.get("settings") or {}
        runs = []
        try:
            rl = api_get("/api/2.1/jobs/runs/list", {"job_id": str(jid), "limit": "5"})
            runs = rl.get("runs", []) or []
        except Exception:
            pass
        lr = runs[0] if runs else None
        grp, src = classify_job(stn.get("name", ""))
        row = {"id": jid, "name": stn.get("name", ""), "grp": grp, "src": src,
               "schedule": schedule_text(stn), "url": job_url(jid)}
        if lr:
            row["last"] = {"id": lr.get("run_id"),
                            "state": (lr.get("state") or {}).get("result_state")
                                or (lr.get("state") or {}).get("life_cycle_state"),
                            "ago": iso_ago(lr.get("end_time") or lr.get("start_time")),
                            "dur": dur_ms(lr.get("start_time"), lr.get("end_time")),
                            "url": lr.get("run_page_url", "")}
        for x in runs:
            if ((x.get("state") or {}).get("result_state") or "") == "FAILED":
                row["rfail"] = {"ago": iso_ago(x.get("end_time") or x.get("start_time"))}
                break
        return row

    try:
        with ThreadPoolExecutor(max_workers=8) as ex:
            rows = list(ex.map(one, raw))
    except Exception:
        rows = [one(j) for j in raw]
    order = {"generator": 0, "support": 1, "bronze": 2, "silver": 3, "gold": 4, "other": 5}
    rows.sort(key=lambda r: (order.get(r["grp"], 9), r["name"]))
    ss.jobs_snapshot = {"ts": now_ts() * 1000, "jobs": rows, "error": None}
    save_state()
    return ss.jobs_snapshot


def _failed_last():
    try:
        rows = (fetch_jobs() or {}).get("jobs") or []
        return [{"id": r["id"], "name": r["name"], "last": r.get("last") or {}}
                for r in rows if (r.get("last") or {}).get("state") == "FAILED"]
    except Exception:
        return []


def versions_payload():
    bronze = _meta_counts("bronze")
    silver = _meta_counts("silver")
    gold = _meta_counts("gold")
    rows = []
    for s in sorted(bronze):
        sv = silver.get(s) or {}
        gd = gold.get(s) or {}
        rows.append({"source": s,
                     "bronze": {"tables": bronze[s]["tables"]},
                     "silver": {"on": s in silver, "cleans": sv.get("tables", 0),
                                "models": sv.get("models", 0)},
                     "gold": {"on": s in gold, "reports": gd.get("tables", 0)},
                     "files": bronze[s].get("files", [])})
    return {"rows": rows, "history": (ss.get("history") or [])[-30:],
            "detail": ss.get("vmeta") or None}


def overview_payload():
    snap = fetch_jobs()
    allj = snap.get("jobs") or []
    jobs = [j for j in allj if j.get("grp") in ("bronze", "silver", "gold")]

    def withruns(j):
        j = dict(j)
        j["_runs"] = _runs_window(j["id"])
        return j
    try:
        with ThreadPoolExecutor(max_workers=8) as ex:
            jobs = list(ex.map(withruns, jobs))
    except Exception:
        jobs = [withruns(j) for j in jobs]
    now_ms = now_ts() * 1000

    def stats(ms):
        ok = fail = 0
        for j in jobs:
            for r in j["_runs"]:
                res = (r.get("state") or {}).get("result_state") or ""
                if res not in ("SUCCESS", "FAILED"):
                    continue
                if (r.get("start_time") or 0) >= now_ms - ms:
                    if res == "SUCCESS":
                        ok += 1
                    else:
                        fail += 1
        tot = ok + fail
        return {"ok": ok, "fail": fail,
                "pct": round(100.0 * ok / tot, 1) if tot else None}
    health = []
    for j in jobs:
        days = [None] * 7
        for r in j["_runs"]:
            b = int((now_ms - (r.get("start_time") or 0)) // 86400000)
            res = (r.get("state") or {}).get("result_state") or ""
            if 0 <= b <= 6:
                if res == "FAILED":
                    days[b] = "fail"
                elif res == "SUCCESS" and days[b] is None:
                    days[b] = "ok"
        health.append({"name": j["name"], "grp": j["grp"], "days": days})
    act = ss.get("_active_map") or {}
    active = len([j for j in jobs if str(j["id"]) in act])
    attention = []
    for j in allj:
        lr = j.get("last") or {}
        if lr.get("state") == "FAILED":
            attention.append({"name": j["name"],
                              "issue": "Failed last run · " + (lr.get("ago") or "?") + " ago"})
    for j in allj:
        if not j.get("last") and j.get("schedule") not in ("manual",) \
                and j.get("grp") in ("bronze", "silver", "gold"):
            attention.append({"name": j["name"], "issue": "Never run · scheduled"})
    try:
        br, sv, gd = _meta_counts("bronze"), _meta_counts("silver"), _meta_counts("gold")
        layers = {"bronze": {"sources": len(br), "tables": sum(v["tables"] for v in br.values())},
                  "silver": {"sources": len(sv),
                             "tables": sum(v["tables"] for v in sv.values()),
                             "models": sum(v["models"] for v in sv.values())},
                  "gold": {"sources": len(gd), "reports": sum(v["tables"] for v in gd.values())}}
    except Exception:
        layers = {}
    return {"stats": {"d1": stats(86400000), "d7": stats(7 * 86400000),
                      "d30": stats(30 * 86400000)},
            "health": health, "attention": attention[:8], "layers": layers,
            "active": active}


def render_canvas():
    components.html(canvas_doc(canvas_static()), height=820, scrolling=False)


def push_payload():
    d = {"page": ss.page, "toasts": take_toasts()}
    try:
        d["wiz"] = dict(ss.wiz or {})
    except Exception:
        d["wiz"] = {}
    try:
        if (ss.wiz or {}).get("step") in (4, 5):
            plan, errs = build_plan(ss.wiz)
            d["plan"] = {"source": plan.get("source", ""),
                         "msg": (plan.get("msg") or "")[:120],
                         "errors": errs,
                         "files": [{"short": f["rel"].split("metadata/", 1)[-1],
                                    "layer": f["layer"], "content": f["content"]}
                                   for f in plan.get("files", [])]}
    except Exception as e:
        d["plan"] = {"errors": ["plan failed: " + str(e)[:160]], "files": []}
    dep = ss.deploy or {}
    try:
        if dep.get("phase", "idle") == "idle":
            d["deploy_idle"] = True
        else:
            d["deploy"] = {"phase": dep.get("phase"), "layers": dep.get("layers") or [],
                           "source": dep.get("source", ""), "msg": (dep.get("msg") or "")[:90],
                           "nfiles": len(dep.get("files") or []), "gen_idx": dep.get("gen_idx", 0),
                           "logs": (dep.get("logs") or [])[-140:],
                           "summary": dep.get("summary") or {}}
    except Exception:
        d["deploy_idle"] = True
    snap = ss.jobs_snapshot or {}
    if snap.get("jobs") or snap.get("error"):
        d["jobs"] = {"ts": snap.get("ts") or 0, "error": snap.get("error"),
                     "rows": snap.get("jobs") or [], "active": ss.get("_active_map") or {}}
    jd = ss.get("job_detail")
    if jd:
        d["job_detail"] = jd
    if ss.get("run_tasks"):
        d["run_tasks"] = ss.run_tasks
    if ss.get("diagnosis"):
        d["diagnosis"] = ss.diagnosis
    if ss.page == "versions":
        try:
            d["versions"] = versions_payload()
        except Exception as e:
            d["versions"] = {"rows": [], "error": str(e)[:160]}
    if ss.page == "overview":
        try:
            d["overview"] = overview_payload()
        except Exception as e:
            d["overview"] = {"error": str(e)[:160]}
    if ss.get("vmeta"):
        d["vmeta"] = ss.vmeta
    return d


def push_canvas():
    # the bridge form lives INSIDE this fragment: submitting it reruns only this
    # fragment, never the full app (a full rerun re-sends the canvas iframe =
    # the visible page-refresh). Sections stay isolated from each other.
    try:
        bridge_form()
        process_bridges()
    except Exception:
        pass
    try:
        deploy_tick()
    except Exception:
        pass
    if ss.page in ("jobs", "overview", "diagnosis"):
        try:
            fetch_jobs()
            if now_ts() - (ss.get("_act_ts") or 0) >= 10:
                ss["_act_ts"] = now_ts()
                m = {}
                for r in active_runs():
                    jid = r.get("job_id")
                    if jid:
                        m[str(jid)] = r.get("run_id")
                ss["_active_map"] = m
        except Exception:
            pass
    components.html(push_doc(push_payload()), height=1, scrolling=False)


st.markdown("""<style>
#MainMenu,header[data-testid="stHeader"],footer,.stDeployButton,div[data-testid="stToolbar"],div[data-testid="stStatusWidget"]{visibility:hidden!important;height:0!important;display:none!important}
.block-container{padding:0!important;max-width:100%!important;margin:0!important}
[data-testid="stAppViewContainer"]{padding:0!important}
[data-testid="stVerticalBlock"]{gap:0!important}
[data-testid="stDecoration"]{display:none!important}
.stApp > div{opacity:1!important;filter:none!important;transition:none!important}
iframe{opacity:1!important;filter:none!important;transition:none!important}
section[data-testid="stSidebarContainer"],aside[data-testid="stSidebar"]{display:none!important;width:0!important}
[data-testid="stForm"]{position:fixed!important;left:-4000px!important;top:0!important;opacity:0!important;height:1px!important;width:1px!important;overflow:hidden!important;pointer-events:none!important}
div[data-testid="stAppViewContainer"],.stApp{background:#ffffff!important}
iframe{border:none!important}
div[data-testid="stElementContainer"],div[data-testid="stIFrame"]{opacity:1!important;filter:none!important;backdrop-filter:none!important;transition:none!important;animation:none!important}
</style>""", unsafe_allow_html=True)


# process_bridges() moved INTO the push fragment (the bridge forms live there now):
# button actions rerun only the fragment, so the canvas iframe is never re-sent
# and clicking a button no longer refreshes the whole page.
render_canvas()


push_canvas()


save_state()
