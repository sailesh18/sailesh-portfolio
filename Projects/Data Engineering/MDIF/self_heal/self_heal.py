# Databricks notebook source
"""MDIF self-heal agent.

Final task (`self_heal`) of every generated MDIF job (bronze, silver,
gold). It inspects the CURRENT job run for failed or skipped tasks and
acts:

* Transient infrastructure failures - environment startup errors, library
  installation failures, compute / network / egress contention, run-slot
  limits, or a task that died before writing any audit row - are HEALED
  automatically: the agent repairs the run, re-running only the
  unsuccessful tasks (rerun_dependent_tasks=false, one attempt per run,
  and a repair never re-runs this task, so there is no retry loop).
* Failures that need a metadata change - validation errors, unknown table
  or source, schema / column mismatches, bad model expressions - are
  NEVER auto-fixed: the agent prints a SELF-HEAL notification to this
  task's terminal (stdout) describing exactly what failed and which
  metadata folder must be edited.

Every decision is appended to the shared audit table (layer as passed,
table '_self_heal_', step 'self_heal') so healing activity shows up in the
MDIF Run Summary query alongside normal pipeline steps.

Usage (as a job spark_python_task; parameters supplied by the generator):
    python self_heal.py --job-id 123 --run-id 456 --layer bronze \
        --source banking --layer-root .../MDIF/bronze \
        [--audit-table workspace.mdif_audit.mdif_ingestion_audit]
"""

# COMMAND ----------
import argparse
import json
import re

DEFAULT_AUDIT_TABLE = "workspace.mdif_audit.mdif_ingestion_audit"
HEAL_TASK_KEY = "self_heal"
BANNER = "=" * 78

# Failures the agent may heal itself: transient infrastructure only.
INFRA_PATTERNS = [
    r"librar(?:y|ies)",              # library installation failure
    r"\bpip\b",
    r"startup",
    r"environment (?:build|error|fail)",
    r"cloud provider",
    r"instance pool",
    r"cluster",
    r"compute",
    r"serverless",
    r"capacity",
    r"throttl",
    r"rate limit",
    r"too many requests",
    r"timed?[- ]?out",
    r"temporar(?:y|ily)",
    r"unavailable",
    r"connection (?:reset|refused|closed)",
    r"network",
    r"active runs?",
    r"run limit",
    r"concurrent",
    r"driver",
    r"executor",
    r"shut ?down",
    r"terminated unexpectedly",
    r"internal error",
    r"retryable",
]

# Failures that need a metadata (JSON) edit - notified, never healed.
METADATA_PATTERNS = [
    r"metadata",
    r"validat",
    r"\.json",
    r"jsondecode",
    r"schema",
    r"primary_keys",
    r"merge_keys",
    r"derived_columns?",
    r"expression",
    r"syntax ?error",
    r"key ?error",
    r"value ?error",
    r"attribute ?error",
    r"(?:not found|no such file|missing|unknown) .*?(?:source|table|file|field|key)",
    r"unsupported",
    r"column",
]

ROOT_FAILURE_STATES = ("FAILED", "TIMEDOUT")
CANCELED_STATES = ("CANCELED", "UPSTREAM_CANCELED")

# COMMAND ----------


def say(msg=""):
    """Print to the task terminal (stdout) immediately."""
    print(msg, flush=True)


def sql_lit(value, limit=4000):
    """Safe single-quoted SQL literal for the audit insert."""
    text = "" if value is None else str(value)
    text = text.replace("'", "''")[:limit]
    return "'" + text + "'"


def get_spark():
    """The job runtime injects `spark`; fall back to building it."""
    try:
        return spark  # noqa: F821 - injected by the job runtime
    except NameError:
        from pyspark.sql import SparkSession
        return SparkSession.builder.getOrCreate()


# COMMAND ----------


def classify_failure(error_text, has_audit_errors):
    """Classify one root failure.

    Returns (kind, reason) where kind is:
      transient        - healable by re-running the task (infra / startup)
      metadata_change  - needs a metadata JSON edit; never auto-fixed
      unknown          - unrecognized; notified for manual review
    """
    text = (error_text or "").lower()
    for pat in INFRA_PATTERNS:
        if re.search(pat, text):
            return "transient", "transient infra pattern matched: " + pat
    for pat in METADATA_PATTERNS:
        if re.search(pat, text):
            return "metadata_change", "metadata pattern matched: " + pat
    if not has_audit_errors:
        # The task died before writing ANY audit row: pre-audit deaths are
        # serverless startup / compute contention, not data problems.
        return ("transient",
                "task died before writing any audit row "
                "(startup / compute contention)")
    return "unknown", "no known pattern matched"


# COMMAND ----------


def fetch_run(w, run_id):
    """Current run detail (with repair history for the loop guard)."""
    resp = w.api_client.do(
        "GET", "/api/2.1/jobs/runs/get",
        query={"run_id": run_id, "include_history": "true"},
    )
    return resp.get("run", resp) if isinstance(resp, dict) else {}


def fetch_output_error(w, task_run_id):
    """Error + stack trace for one failed task run, best effort."""
    if not task_run_id:
        return ""
    try:
        resp = w.api_client.do(
            "GET", "/api/2.2/jobs/runs/get-output",
            query={"run_id": task_run_id},
        )
    except Exception:
        return ""
    box = resp.get("run", resp) if isinstance(resp, dict) else {}
    if not isinstance(box, dict):
        return ""
    parts = [box.get("error") or "", box.get("error_trace") or ""]
    return "\n".join(p for p in parts if p)


def fetch_job_spec(w, job_id):
    """Current job settings (task keys + name) for the repair set."""
    resp = w.api_client.do("GET", "/api/2.1/jobs/get", query={"job_id": job_id})
    if isinstance(resp, dict) and isinstance(resp.get("settings"), dict):
        return resp["settings"]
    job = resp.get("job", {}) if isinstance(resp, dict) else {}
    return job.get("settings", {}) if isinstance(job, dict) else {}


def collect_unhealthy(w, run, spec):
    """Aggregate non-successful MAIN tasks by top-level task key.

    Returns {top_key: {"states": set, "error": str}}. The self_heal task
    itself and for-each iterations (mapped to their parent task) are folded
    in; only the parent task keys are ever sent to the repair API.
    """
    child_to_parent = {}
    for t in spec.get("tasks") or []:
        fe = t.get("for_each_task") or {}
        nested = (fe.get("task") or {}).get("task_key")
        if nested:
            child_to_parent[nested] = t.get("task_key")

    agg = {}
    for entry in run.get("tasks") or []:
        raw_key = entry.get("task_key")
        key = child_to_parent.get(raw_key, raw_key)
        if key == HEAL_TASK_KEY:
            continue
        state = entry.get("state") or {}
        rs = state.get("result_state")
        if not rs or rs == "SUCCESS":
            continue
        rec = agg.setdefault(key, {"states": set(), "error": ""})
        rec["states"].add(rs)
        msg = state.get("state_message") or ""
        out_err = fetch_output_error(w, entry.get("run_id"))
        rec["error"] = "\n".join(x for x in (rec["error"], msg, out_err) if x)
    return agg


def audit_errors(spark, audit_table, run_id):
    """(has_failures, combined_error_text) from the shared audit table.

    In-pipeline failures are recorded by the runners as audit rows; a task
    that failed WITHOUT any audit row died before the pipeline started
    (startup / compute contention) - a key MDIF heal signal.
    """
    try:
        rid = int(run_id)
    except (TypeError, ValueError):
        return False, ""
    try:
        rows = spark.sql(
            "SELECT error FROM " + audit_table +
            " WHERE run_id = CAST(" + str(rid) + " AS STRING)" +
            " AND status != 'success' AND error IS NOT NULL AND error != ''"
            " ORDER BY run_ts DESC LIMIT 5"
        ).collect()
        return bool(rows), " | ".join(r["error"] for r in rows)
    except Exception as exc:
        say("[self_heal] audit lookup failed (" + type(exc).__name__ +
            ": " + str(exc) + ")")
        return False, ""


# COMMAND ----------


def write_audit(spark, audit_table, source, layer, status, error, job_id, run_id):
    """Append one self_heal audit row. Never raises into the task."""
    try:
        spark.sql(
            "INSERT INTO " + audit_table + " VALUES (" +
            "current_timestamp(), " + sql_lit(source) + ", '_self_heal_', " +
            sql_lit(layer) + ", 'self_heal', " + sql_lit(status) +
            ", NULL, NULL, NULL, " + sql_lit(error) + ", " +
            sql_lit(job_id) + ", " + sql_lit(run_id) + ", '')"
        )
    except Exception as exc:
        say("[self_heal] audit write failed (" + type(exc).__name__ + ": " +
            str(exc) + ")")


def notify_banner(title, job_name, layer, source, run_page, task, reason,
                  error, action):
    say(BANNER)
    say(" SELF-HEAL | " + title)
    say(BANNER)
    say(" job    : " + str(job_name) + " (layer " + str(layer) +
        ", source " + str(source) + ")")
    if task:
        say(" task   : " + str(task))
    if reason:
        say(" reason : " + str(reason))
    if error:
        say(" error  : " + str(error)[:600])
    if action:
        say(" action : " + action)
    if run_page:
        say(" run    : " + str(run_page))
    say(BANNER)


# COMMAND ----------


def main():
    parser = argparse.ArgumentParser(description="MDIF self-heal agent")
    parser.add_argument("--job-id", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--layer", required=True,
                        help="bronze | silver | gold (for audit + notification)")
    parser.add_argument("--source", required=True)
    parser.add_argument("--layer-root", default="",
                        help="absolute layer folder (for notification paths)")
    parser.add_argument("--audit-table", default=DEFAULT_AUDIT_TABLE)
    args = parser.parse_args()

    spark = get_spark()
    from databricks.sdk import WorkspaceClient
    w = WorkspaceClient()

    run = fetch_run(w, args.run_id)
    spec = fetch_job_spec(w, args.job_id)
    job_name = spec.get("name") or ("job " + str(args.job_id))
    run_page = run.get("run_page_url") or ""
    agg = collect_unhealthy(w, run, spec)
    has_audit_errors, audit_text = audit_errors(
        spark, args.audit_table, args.run_id)

    meta_dir = (args.layer_root.rstrip("/") + "/metadata/" + args.source
                if args.layer_root else "<MDIF>/" + args.layer +
                "/metadata/" + args.source)

    say("[self_heal] agent awake: job=" + str(job_name) + " run=" +
        str(args.run_id) + " layer=" + args.layer + " source=" + args.source)

    if not agg:
        say("[self_heal] run healthy - all tasks succeeded; nothing to do.")
        write_audit(spark, args.audit_table, args.source, args.layer,
                    "success",
                    "self_heal: run healthy (no failed or skipped tasks)",
                    args.job_id, args.run_id)
        return 0

    # Loop guard flag: a run is repaired at most once (manually, by
    # serverless auto-retry, or by a previous agent pass). It only blocks
    # the auto-repair below - notifications are always printed.
    already_repaired = bool(run.get("repair_history"))

    # Classify every root failure (FAILED / TIMEDOUT tasks).
    root_keys = [k for k, rec in agg.items()
                 if rec["states"] & set(ROOT_FAILURE_STATES)]
    transient_roots, other_roots = [], []
    for key in root_keys:
        text = agg[key]["error"] + "\n" + audit_text
        kind, reason = classify_failure(text, has_audit_errors)
        entry = {"task": key, "kind": kind, "reason": reason,
                 "error": agg[key]["error"]}
        if kind == "transient":
            transient_roots.append(entry)
        else:
            other_roots.append(entry)

    if not root_keys:
        # No task hard-failed: cancellations / skips only.
        notify_banner(
            "RUN CANCELED OR SKIPPED - NOT AUTO-HEALING", job_name, args.layer,
            args.source, run_page, "",
            "tasks ended in canceled / skipped states without a failure",
            "", "Cancellations are treated as human intent; nothing was "
            "re-run automatically.")
        write_audit(spark, args.audit_table, args.source, args.layer,
                    "failed", "self_heal: run canceled/skipped without a "
                    "failed root task", args.job_id, args.run_id)
        return 0

    # Build the repair set: transient root failures plus every non-success
    # task downstream of them. Never re-run canceled tasks (human intent)
    # or tasks whose root failure is a metadata problem (doomed to fail).
    doomed = [e["task"] for e in other_roots]
    rerun = []
    for key, rec in agg.items():
        if rec["states"] <= set(CANCELED_STATES):
            continue
        if key in doomed:
            continue
        if key not in rerun:
            rerun.append(key)

    repaired_ok = False
    repair_error = ""
    if transient_roots and rerun and already_repaired:
        notify_banner(
            "TRANSIENT FAILURE - AUTO-REPAIR SKIPPED (ALREADY REPAIRED)",
            job_name, args.layer, args.source, run_page, "",
            "run already has a repair entry (auto-retry or manual repair)",
            "", "One repair per run is allowed; re-running again was "
            "deliberately skipped. Re-run the tasks manually if they are "
            "still failing.")
        repair_error = "skipped: run already repaired once (one repair per run)"
    elif transient_roots and rerun:
        try:
            w.api_client.do(
                "POST", "/api/2.2/jobs/runs/repair",
                body={"run_id": int(args.run_id), "rerun_tasks": rerun,
                      "rerun_dependent_tasks": False},
            )
            repaired_ok = True
        except Exception as exc:
            repair_error = type(exc).__name__ + ": " + str(exc)

    if repaired_ok:
        say(BANNER)
        say(" SELF-HEAL | TRANSIENT FAILURE - RUN REPAIRED")
        say(BANNER)
        say(" job    : " + str(job_name) + " (layer " + args.layer +
            ", source " + args.source + ")")
        say(" repair : re-running tasks " + ", ".join(rerun))
        for e in transient_roots:
            say(" cause  : " + str(e["task"]) + " - " + str(e["reason"]))
        say(" note   : one automatic repair per run; if it fails again the "
            "run stays failed for manual review.")
        if run_page:
            say(" run    : " + str(run_page))
        say(BANNER)
    elif transient_roots:
        notify_banner(
            "TRANSIENT FAILURE - REPAIR REJECTED", job_name, args.layer,
            args.source, run_page, "", "repair API call failed",
            repair_error,
            "Re-run the failed tasks manually: Jobs UI > this run > Repair "
            "run, or POST /api/2.2/jobs/runs/repair with rerun_tasks=" +
            json.dumps(rerun) + ".")

    if other_roots:
        for e in other_roots:
            if e["kind"] == "metadata_change":
                title = "METADATA CHANGE REQUIRED - NOT AUTO-FIXED"
                action = ("Edit the metadata JSON under " + meta_dir +
                          " , then re-run the " + args.layer +
                          " generator so the change takes effect. "
                          "No rerun was attempted.")
            else:
                title = "UNRECOGNIZED FAILURE - MANUAL REVIEW NEEDED"
                action = ("Review the task error and the run page; the agent "
                          "does not know how to fix this class of failure "
                          "and did not re-run anything for it.")
            notify_banner(title, job_name, args.layer, args.source, run_page,
                          e["task"], e["reason"], e["error"], action)

    # Audit summary row for the whole healing decision.
    parts = []
    for e in transient_roots:
        parts.append("transient: " + str(e["task"]) + " (" + str(e["reason"]) + ")")
    for e in other_roots:
        parts.append(str(e["kind"]) + ": " + str(e["task"]) + " (" +
                     str(e["reason"]) + ")")
    if repair_error:
        parts.append("repair not completed: " + repair_error)
    summary = "self_heal: " + ("; ".join(parts) if parts else "no actions")
    status = "success" if (repaired_ok and not other_roots) else "failed"
    write_audit(spark, args.audit_table, args.source, args.layer, status,
                summary, args.job_id, args.run_id)
    return 0


if __name__ == "__main__":
    # NOTE: no sys.exit() - spark python tasks run under IPython, where
    # SystemExit (even 0) is reported as a task failure.
    main()
