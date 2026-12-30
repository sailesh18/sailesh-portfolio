"""MDIF Console — static configuration constants (paths, job ids, patterns)."""


# ------------------------------------------------------------------ constants
REPO_WS = "/Users/saileshbattlenet@gmail.com/sailesh-portfolio"


REPO_FS = "/Workspace" + REPO_WS


MDIF_REL = "Projects/Data Engineering/MDIF"                 # repo-relative MDIF root


MDIF_WS = f"{REPO_WS}/{MDIF_REL}"                            # workspace path


COMMITTER_JOB = 886236962300726


GENERATOR_JOBS = {"bronze": 1100339815264054, "silver": 485898903645621, "gold": 598721351449069}


GENERATOR_NAMES = {"bronze": "mdif_bronze_generator", "silver": "mdif_silver_generator", "gold": "mdif_gold_generator"}


BRONZE_CUSTOM = f"{MDIF_WS}/bronze/custom"


STATE_FILE = "/tmp/mdif_console_state.pkl"


PERSIST_KEYS = ["page", "wiz", "deploy", "jobs_snapshot", "wsid"]


WIZ_STEPS = ["Source", "Tables", "Silver", "Gold", "Review"]


# =====================================================================
# v3 helpers — Overview / Diagnosis / Versions / run tasks / promotion
# (defined before canvas_doc; called from process_bridges/push_payload)
# =====================================================================
TRANSIENT_PAT = ("library", "pip", "startup", "cluster", "network", "throttle",
                 "timeout", "timed out", "connection", "temporar", "rate limit",
                 "driver", "capacity", "deadline", "unavailable", "RESOURCE")


METADATA_PAT = ("validation", "schema", "key", ".json", "metadata", "not found",
                "required", "column", "parse", "source_name", "table_name")
