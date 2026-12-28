# Databricks notebook source
"""MDIF Silver discover task (first task of every generated silver job).

Lists the table metadata files for a source, validates each one loads, and
publishes the table list as the task value 'tables' that the For Each task
iterates over. Adding a new table JSON to the source folder needs no job edit.

Usage (as a job spark_python_task):
    python discover_tables.py --source retail_sales [--table t] [--layer-root .../MDIF/silver]
"""

# COMMAND ----------
import argparse
import json
import sys

DEFAULT_LAYER_ROOT = (
    "/Workspace/Users/saileshbattlenet@gmail.com/"
    "sailesh-portfolio/Projects/Data Engineering/MDIF/silver"
)
# COMMAND ----------


def main() -> int:
    parser = argparse.ArgumentParser(description="MDIF silver table discovery")
    parser.add_argument("--source", required=True)
    parser.add_argument("--table", default="",
                        help="Optional single table to run (default: all tables)")
    parser.add_argument("--layer-root", default=DEFAULT_LAYER_ROOT)
    parser.add_argument("--run-as-date", default="",
                        help="YYYY-MM-DD past-date run (threaded by the generator; discovery itself is date-independent)")
    args = parser.parse_args()

    if args.layer_root not in sys.path:
        sys.path.insert(0, args.layer_root)

    from framework.utils.logger import get_logger
    from framework.utils.metadata_reader import list_tables, load_table

    log = get_logger(f"mdif.silver.discover.{args.source}")
    tables = list_tables(args.layer_root, args.source)

    # optional single-table override: empty mdif_table = run all tables
    if args.table:
        if args.table not in tables:
            raise ValueError(
                f"table '{args.table}' not found in source '{args.source}'; "
                f"valid tables: {sorted(tables)}"
            )
        tables = [args.table]
        log.info(f"mdif_table override: running only '{args.table}'")

    # fail loudly before any table task starts if a metadata file is broken
    for t in tables:
        load_table(args.layer_root, args.source, t)

    from databricks.sdk.runtime import dbutils
    dbutils.jobs.taskValues.set(key="tables", value=tables)

    log.info(f"discovered {len(tables)} tables: {tables}")
    print(json.dumps({"layer": "silver", "source": args.source, "tables": tables}))
    return 0


if __name__ == "__main__":
    # NOTE: no sys.exit() - spark python tasks run under IPython, where
    # SystemExit (even 0) is reported as a task failure.
    main()
