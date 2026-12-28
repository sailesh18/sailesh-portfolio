# Databricks notebook source
"""MDIF Silver workflow generator.

Given the name of a source folder under silver/metadata/, validates all its
metadata files and creates (or idempotently updates) a Lakeflow Job
`mdif_silver_<source>` with two sublayers:

    discover_tables -> publishes the source's table list as a task value
    clean_tables    -> For Each task running one clean iteration per table
                       (bronze UC table -> cleaned Delta in the volume)
    build_models    -> single task running every metadata-defined model
                       object (silver/metadata/<source>/models/*.json)
    self_heal       -> final agent task (runs whatever the outcome): repairs
                       transient startup / library / compute failures, and
                       prints a terminal notification when the failure needs
                       a metadata change instead.

The generated job accepts an optional 'mdif_table' parameter: when set,
only that table is cleaned; when empty, all tables run. build_models
always considers every model object of the source.

Usage (as a job spark_python_task):
    python workflow_generator.py --source banking \
        [--concurrency N] [--dry-run] [--layer-root .../MDIF/silver]
"""

# COMMAND ----------
import argparse
import json
import os
import sys

DEFAULT_LAYER_ROOT = (
    "/Workspace/Users/saileshbattlenet@gmail.com/"
    "sailesh-portfolio/Projects/Data Engineering/MDIF/silver"
)
# COMMAND ----------


def build_job_settings(layer_root, source, src, tables, concurrency):
    """Assemble the Jobs API 2.1 settings payload for the silver job."""
    discover = {
        "task_key": "discover_tables",
        "environment_key": "default",
        "spark_python_task": {
            "python_file": f"{layer_root}/framework/orchestrator/discover_tables.py",
            "parameters": [
                "--source", "{{job.parameters.mdif_source}}",
                "--table", "{{job.parameters.mdif_table}}",
                "--layer-root", layer_root,
                "--run-as-date", "{{job.parameters.run_as_date}}",
            ],
        },
    }
    clean = {
        "task_key": "clean_tables",
        "depends_on": [{"task_key": "discover_tables"}],
        "for_each_task": {
            "inputs": "{{tasks.discover_tables.values.tables}}",
            "concurrency": concurrency,
            "task": {
                "task_key": "run_table",
                "environment_key": "default",
                "spark_python_task": {
                    "python_file": f"{layer_root}/framework/runner/table_runner.py",
                    "parameters": [
                        "--source", "{{job.parameters.mdif_source}}",
                        "--table", "{{input}}",
                        "--layer-root", layer_root,
                        "--run-as-date", "{{job.parameters.run_as_date}}",
                    ],
                },
            },
        },
    }
    models = {
        "task_key": "build_models",
        "depends_on": [{"task_key": "clean_tables"}],
        "environment_key": "default",
        "spark_python_task": {
            "python_file": f"{layer_root}/framework/runner/model_runner.py",
            "parameters": [
                "--source", "{{job.parameters.mdif_source}}",
                "--layer-root", layer_root,
                "--run-as-date", "{{job.parameters.run_as_date}}",
            ],
        },
    }
    heal = {
        "task_key": "self_heal",
        "depends_on": [
            {"task_key": models["task_key"]},
        ],
        "run_if": "ALL_DONE",
        "environment_key": "default",
        "spark_python_task": {
            "python_file": f"{os.path.dirname(layer_root)}/self_heal/self_heal.py",
            "parameters": [
                "--job-id", "{{job.id}}",
                "--run-id", "{{job.run_id}}",
                "--layer", "silver",
                "--source", "{{job.parameters.mdif_source}}",
                "--layer-root", layer_root,
                "--audit-table",
                (src.get("audit") or {}).get(
                    "table", "workspace.mdif_audit.mdif_ingestion_audit"),
            ],
        },
    }
    settings = {
        "name": f"mdif_silver_{source}",
        "description": (
            f"MDIF silver job for source '{source}' ({len(tables)} tables): "
            f"clean bronze raw-trusted UC tables into the cleaned volume, then "
            f"build every metadata-defined model object (dimensions / facts). "
            f"Regenerate after metadata changes. Ends with a self_heal agent "
            f"task: auto-repairs transient failures, notifies on metadata "
            f"issues."
        ),
        "max_concurrent_runs": 1,
        "parameters": [
            {"name": "mdif_source", "default": source},
            {"name": "mdif_table", "default": ""},
            {"name": "run_as_date", "default": ""},
        ],
        "tasks": [discover, clean, models, heal],
        "environments": [{"environment_key": "default", "spec": {"client": "2"}}],
    }
    schedule = src.get("schedule")
    if schedule:
        settings["schedule"] = {
            "quartz_cron_expression": schedule["quartz_cron_expression"],
            "timezone_id": schedule.get("timezone_id", "UTC"),
            "pause_status": "UNPAUSED",
        }
    return settings
# COMMAND ----------


def upsert_job(w, settings):
    """Create the job, or reset it in place when a job with that name exists."""
    existing = w.api_client.do(
        "GET", "/api/2.1/jobs/list", query={"name": settings["name"]}
    )
    jobs = (existing or {}).get("jobs", [])
    if jobs:
        job_id = jobs[0]["job_id"]
        w.api_client.do(
            "POST", "/api/2.1/jobs/reset",
            body={"job_id": job_id, "new_settings": settings},
        )
        return job_id, "updated"
    created = w.api_client.do("POST", "/api/2.1/jobs/create", body=settings)
    return created["job_id"], "created"
# COMMAND ----------


def main() -> int:
    parser = argparse.ArgumentParser(description="MDIF silver workflow generator")
    parser.add_argument("--source", required=True,
                        help="Source folder name under silver/metadata/ (e.g. banking)")
    parser.add_argument("--concurrency", type=int, default=None,
                        help="Override max parallel tables (default: _source.json max_concurrency)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Print the generated job settings without creating the job")
    parser.add_argument("--layer-root", default=DEFAULT_LAYER_ROOT)
    args = parser.parse_args()

    if args.layer_root not in sys.path:
        sys.path.insert(0, args.layer_root)

    from framework.utils.logger import get_logger
    from framework.utils.metadata_reader import load_all

    log = get_logger(f"mdif.silver.generator.{args.source}")

    bundle = load_all(args.layer_root, args.source)  # validates everything
    src, tables = bundle["source"], bundle["tables"]
    concurrency = args.concurrency or src.get("max_concurrency", 4)
    log.info(f"source '{args.source}': {len(tables)} tables, "
             f"{len(bundle.get('models') or {})} model objects, concurrency {concurrency}")

    settings = build_job_settings(args.layer_root, args.source, src, tables, concurrency)

    if args.dry_run:
        print(json.dumps(settings, indent=2))
        return 0

    from databricks.sdk import WorkspaceClient
    w = WorkspaceClient()
    job_id, action = upsert_job(w, settings)
    url = f"{w.config.host.rstrip('/')}/jobs/{job_id}"
    log.info(f"job '{settings['name']}' {action}: {url}")
    print(json.dumps({"job": settings["name"], "job_id": job_id,
                      "action": action, "url": url,
                      "tables": sorted(tables)}))
    return 0


if __name__ == "__main__":
    # NOTE: no sys.exit() - spark python tasks run under IPython, where
    # SystemExit (even 0) is reported as a task failure.
    main()
