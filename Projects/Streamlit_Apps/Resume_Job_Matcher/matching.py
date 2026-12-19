"""Skill canonicalization, resume-to-job fit scoring, and offline extraction fallbacks.

Mirrors the synonym map used by the Job Market Skill Trends pipeline so the app's skill
names line up exactly with the ones stored in workspace.job_market.jobs_clean.
"""
import re

# canonical skill -> accepted aliases (lower-case)
SYNONYMS = {
    "Power BI": ["power bi", "powerbi", "power-bi"],
    "Excel": ["ms excel", "microsoft excel", "excel"],
    "SQL Server": ["sql server", "mssql", "t-sql"],
    "PostgreSQL": ["postgresql", "postgres"],
    "MySQL": ["mysql"],
    "Python": ["python", "py"],
    "Go": ["golang"],
    "JavaScript": ["javascript", "js"],
    "TypeScript": ["typescript"],
    "Kubernetes": ["kubernetes", "k8s"],
    "Docker": ["docker"],
    "Terraform": ["terraform"],
    "Airflow": ["airflow"],
    "Spark": ["spark", "apache spark"],
    "PySpark": ["pyspark"],
    "Kafka": ["kafka", "apache kafka"],
    "Snowflake": ["snowflake"],
    "Databricks": ["databricks"],
    "dbt": ["dbt"],
    "AWS": ["aws", "amazon web services"],
    "GCP": ["gcp", "google cloud", "google cloud platform"],
    "Azure": ["azure"],
    "ETL": ["etl"],
    "Machine Learning": ["ml", "machine learning"],
    "AI": ["ai", "artificial intelligence"],
    "LLMs": ["llm", "llms", "large language models"],
    "scikit-learn": ["sklearn", "scikit-learn", "scikitlearn"],
    "TensorFlow": ["tensorflow"],
    "PyTorch": ["pytorch"],
    "Tableau": ["tableau"],
    "Looker": ["looker"],
    "Qlik": ["qlik"],
    "CI/CD": ["ci/cd", "cicd"],
    "REST APIs": ["rest api", "rest apis", "rest"],
    "Node.js": ["node", "node.js", "nodejs"],
    "React": ["react"],
    "Scala": ["scala"],
    "Java": ["java"],
    "SQL": ["sql"],
    "NoSQL": ["nosql"],
    "Hadoop": ["hadoop"],
    "Hive": ["hive"],
    "BigQuery": ["bigquery"],
    "Redshift": ["redshift"],
    "Git": ["git", "github"],
    "Linux": ["linux", "unix"],
    "Shell": ["bash", "shell scripting", "shell"],
}

_ALIAS = {alias: canon for canon, aliases in SYNONYMS.items() for alias in aliases}


def canon_skill(skill):
    """Map one skill (any alias/casing) to its canonical spelling."""
    if skill is None:
        return None
    s = str(skill).strip()
    return _ALIAS.get(s.lower(), s) if s else None


def canon_set(skills):
    """Canonicalize a list of skills to a de-duplicated set."""
    out = set()
    for s in skills or []:
        c = canon_skill(s)
        if c:
            out.add(c)
    return out


def score_job(resume_skills, job):
    """Fit of one resume (set of canonical skills) against one job row.

    Must-have skills weigh 1, nice-to-have 0.3; the score is the weighted share covered.
    """
    must = canon_set(job.get("skills_must"))
    nice = canon_set(job.get("skills_nice"))
    matched_must = resume_skills & must
    matched_nice = resume_skills & nice
    denom = len(must) + 0.3 * len(nice)
    score = (len(matched_must) + 0.3 * len(matched_nice)) / denom if denom else 0.0
    return {
        "score": score,
        "matched_must": sorted(matched_must),
        "missing_must": sorted(must - resume_skills),
        "matched_nice": sorted(matched_nice),
    }


# --- offline fallbacks (used only when the LLM call is unavailable) -----------
_FALLBACK = [
    (re.compile(rf"\b{re.escape(alias)}\b", re.I), canon)
    for canon, aliases in SYNONYMS.items()
    for alias in [canon.lower()] + aliases
]


def extract_skills_fallback(text):
    """Dictionary scan of the resume text when the LLM cannot be reached."""
    found = set()
    for pat, canon in _FALLBACK:
        if pat.search(text or ""):
            found.add(canon)
    return found


_ROLE_HINTS = [
    ("data engineer", r"pipeline|airflow|spark|etl|data eng"),
    ("data analyst", r"analyst|dashboards?|power bi|tableau"),
    ("data scientist", r"scientist|statistic|ml models?"),
    ("ml engineer", r"machine learning|mlops|pytorch|tensorflow"),
    ("analytics engineer", r"dbt|analytics engineer"),
    ("software engineer", r"software|developer|backend|frontend|full[- ]?stack"),
    ("devops engineer", r"devops|kubernetes|terraform|ci/cd"),
    ("data architect", r"data architect|data model"),
    ("bi developer", r"bi developer|business intelligence"),
]


def guess_roles(text):
    """Rough role guess for the fallback path."""
    t = (text or "").lower()
    hits = [role for role, pat in _ROLE_HINTS if re.search(pat, t)]
    return hits[:3] if hits else ["other"]
