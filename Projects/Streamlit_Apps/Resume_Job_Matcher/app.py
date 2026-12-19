"""
Resume Job Matcher — India
Resume -> skill profile (Databricks LLM via Unity Gateway, dictionary fallback) ->
ranked matches against the India-located postings collected by the
'Job Market Skill Trends' pipeline into workspace.job_market.*.

Run:  streamlit run app.py
"""
import html
import json
import os
import re
from contextlib import contextmanager

import requests
import streamlit as st
from databricks.sdk import WorkspaceClient

import matching
from ui import views
from ui.theme import inject_global_css, inject_parent_fx, inject_sidebar_state, render

st.set_page_config(page_title="Resume Job Matcher", page_icon=None, layout="wide")
inject_global_css()
inject_parent_fx()

LLM_SERVICE = "system.ai.meta-llama-3-3-70b-instruct"

RESUME_PROMPT = (
    "You analyze a resume. Return ONLY one valid JSON object - no markdown fences, no commentary.\n"
    'Keys: "skills": 5-20 technical skills/tools the person demonstrably has; '
    '"roles": 1-3 best-matching roles among ["data engineer","data analyst","data scientist",'
    '"ml engineer","analytics engineer","software engineer","devops engineer","bi developer",'
    '"data architect","other"]; "experience_years": total years of experience, a number or null.\n'
    "RESUME:\n"
)

JOBS_SQL = """
SELECT r.job_id, r.title, r.company, r.location, r.posted_date, r.url,
       c.normalized_role, c.skills_must, c.skills_nice, c.experience_min_years
FROM workspace.job_market.raw_jobs r
JOIN workspace.job_market.jobs_clean c USING (job_id)
"""


# ------------------------------------------------------------ databricks plumbing
def read_pdf(file):
    from pypdf import PdfReader
    return "\n".join((p.extract_text() or "") for p in PdfReader(file).pages)


@st.cache_resource
def wc():
    return WorkspaceClient()   # Apps runtime provides host + OAuth client credentials


@st.cache_resource
def warehouse_id():
    env = os.environ.get("DATABRICKS_WAREHOUSE_ID")
    if env:
        return env
    try:
        for wh in wc().warehouses.list():
            return wh.id
    except Exception:
        pass
    return None


def sql_rows(statement):
    """One SQL statement -> list of row dicts (cells JSON-decoded, arrays included)."""
    r = wc().statement_execution.execute_statement(
        statement=statement, warehouse_id=warehouse_id(), wait_timeout="50s")
    if r.status.error:
        raise RuntimeError(r.status.error.message)
    cols = [c.name for c in r.manifest.schema.columns]
    rows = []
    for arr in (r.result.data_array or []):
        vals = []
        for v in arr:
            if v is None:
                vals.append(None)
                continue
            try:
                vals.append(json.loads(v))
            except (json.JSONDecodeError, TypeError, ValueError):
                vals.append(v)
        rows.append(dict(zip(cols, vals)))
    return rows


@st.cache_data(ttl=600, show_spinner="Loading India job postings…")
def load_jobs():
    rows = sql_rows(JOBS_SQL)
    for j in rows:
        j["skills_must"] = sorted(matching.canon_set(j.get("skills_must")))
        j["skills_nice"] = sorted(matching.canon_set(j.get("skills_nice")))
    return rows


def llm_json(prompt):
    """One chat-completions call through Unity Gateway (same pattern as the RAG_Explainer app)."""
    w = wc()
    url = f"{w.config.host.rstrip('/')}/ai-gateway/mlflow/v1/chat/completions"
    headers = {**w.config.authenticate(), "Content-Type": "application/json"}
    resp = requests.post(url, headers=headers, timeout=30, json={
        "model": LLM_SERVICE,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 700, "temperature": 0.2,
    })
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


@st.cache_data(show_spinner=False)
def extract_profile(resume_text):
    """Skills/roles/experience from the resume; graceful dictionary fallback when the
    model service is unreachable for this app's identity."""
    try:
        raw = (llm_json(RESUME_PROMPT + resume_text[:6000] + "\nJSON:") or "").strip()
        if raw.startswith("```"):
            raw = raw.strip("`").lstrip("json").strip()
        m = re.search(r"\{.*\}", raw, re.S)
        p = json.loads(m.group(0) if m else raw)
        return {
            "skills": sorted(matching.canon_set(p.get("skills"))),
            "roles": [str(r).strip().lower() for r in (p.get("roles") or []) if str(r).strip()],
            "years": p.get("experience_years"),
            "method": "AI · Llama 3.3 70B via Unity Gateway",
        }
    except Exception:
        return {
            "skills": sorted(matching.extract_skills_fallback(resume_text)),
            "roles": matching.guess_roles(resume_text),
            "years": None,
            "method": "Dictionary fallback (LLM unreachable)",
        }


# --------------------------------------------------------------------- data + settings
jobs, data_error = [], None
try:
    jobs = load_jobs()
except Exception as e:
    data_error = str(e)
n_co = len({j.get("company") for j in jobs})

DEFAULTS = {"src": "Upload PDF / TXT", "role_q": "", "only_detected": False,
            "loc_sel": [], "min_fit": 15, "top_n": 15}
for _k, _v in DEFAULTS.items():          # defaults live in session_state; widgets carry none of their own
    st.session_state.setdefault(_k, _v)
SRC_SHORT = {"Upload PDF / TXT": "Upload", "Paste text": "Pasted"}


def sget(key):
    return st.session_state.get(key, DEFAULTS.get(key))


@contextmanager
def group(key, title, expanded=True):
    """Collapsible sidebar group (RAG_Explainer pattern): keyed container -> themed expander."""
    try:
        box = st.container(key=f"grp_{key}")
    except TypeError:                    # Streamlit without keyed containers
        box = st.container()
    with box, st.expander(title, expanded=expanded):
        yield


def sidebar_footer(title, detail, ready=True):
    with st.sidebar:
        try:
            box = st.container(key="sb_footer")
        except TypeError:
            box = st.container()
        with box:
            st.markdown(f'<div class="sb-status {"" if ready else "idle"}"><span class="dot"></span>'
                        f'<div><b>{title}</b><small>{html.escape(detail)}</small></div></div>',
                        unsafe_allow_html=True)
            if st.button("Refresh job data", key="refresh", disabled=not jobs,
                         use_container_width=True):
                st.cache_data.clear()
                st.rerun()


# ------------------------------------------------------------------ sidebar: resume input
resume_text = ""
with st.sidebar:
    st.markdown('<div class="sb-label">Resume</div>', unsafe_allow_html=True)
    with group("resume", "Resume source"):
        src = st.radio("Resume source", ["Upload PDF / TXT", "Paste text"], key="src",
                       label_visibility="collapsed")
        if src == "Upload PDF / TXT":
            up = st.file_uploader("Resume file", type=["pdf", "txt", "md"], key="file",
                                  label_visibility="collapsed")
            if up is not None:
                try:
                    resume_text = read_pdf(up) if up.name.lower().endswith(".pdf") \
                        else up.read().decode("utf-8", "ignore")
                except Exception as e:
                    st.error(f"Could not read this file: {e}")
        else:
            resume_text = st.text_area("Resume text", key="paste", height=200,
                                       placeholder="Paste the full resume text here…")

# ------------------------------------------------------------------ resume -> skill profile
profile = None
short_text = bool(resume_text.strip()) and len(resume_text.strip()) < 40
if resume_text and not short_text:
    with st.spinner("Reading your resume…"):
        profile = extract_profile(resume_text)
    _sig = (tuple(profile["skills"]), tuple(profile["roles"]), profile.get("years"))
    if st.session_state.get("_profile_sig") != _sig:      # new resume -> sensible defaults
        st.session_state["_profile_sig"] = _sig
        st.session_state["only_detected"] = bool(profile["roles"])

# ------------------------------------------------------------------ sidebar: filters
with st.sidebar:
    st.markdown('<div class="sb-label">Filters</div>', unsafe_allow_html=True)
    with group("filters", "Match filters", expanded=profile is not None):
        role_q = st.text_input("Role", key="role_q",
                               placeholder="e.g. data engineer (blank = all)")
        only_detected = st.checkbox("Only roles found in my resume", key="only_detected",
                                    disabled=not (profile and profile["roles"]),
                                    help="Restricts results to the roles detected from your resume.")
        loc_options = sorted({j["location"] for j in jobs if j.get("location")})
        loc_sel = st.multiselect("Location(s)", loc_options, key="loc_sel")
        min_fit = st.slider("Minimum fit %", 0, 100, key="min_fit", step=5)
        top_n = st.slider("Show top", 5, 50, key="top_n")

# live pills on the sidebar groups (RAG_Explainer technique)
inject_sidebar_state({
    "resume": (f"{SRC_SHORT.get(sget('src'), 'Upload')} · {len(profile['skills'])} skills"
               if profile else SRC_SHORT.get(sget("src"), "Upload")),
    "filters": f"fit ≥ {int(sget('min_fit'))}% · top {int(sget('top_n'))}",
})

# ------------------------------------------------------------------ sidebar: status footer
if data_error:
    sidebar_footer("Job data unavailable",
                   data_error[:48] + ("…" if len(data_error) > 48 else ""), ready=False)
elif profile is not None:
    sidebar_footer(f"{len(jobs)} postings ready", profile["method"])
elif short_text:
    sidebar_footer("Resume too short", "paste more of the resume text", ready=False)
else:
    sidebar_footer("Waiting for a resume", "choose a source above", ready=False)

# ------------------------------------------------------------------------ main canvas
n_locs = len({j.get("location") for j in jobs if j.get("location")})
n_roles = len({(j.get("normalized_role") or "other") for j in jobs})
render(views.topbar(len(jobs), n_co), height=120)
render(views.stats_strip(len(jobs), n_co, n_locs, n_roles), height=100)

if data_error:
    render(views.error_card(data_error), height=250)
    st.stop()

if profile is None:
    note = ("That text is too short to read a profile from — upload or paste more of the resume."
            if short_text else None)
    render(views.hero(len(jobs), note), height=460)
    st.stop()

# ------------------------------------------------------------------------ matching
resume_skills = set(profile["skills"])
render(views.profile_band(profile, resume_text), height=260)

detected = profile["roles"]


def keep(j):
    if role_q:
        ql = role_q.lower()
        if ql not in (j["title"] or "").lower() and ql not in (j["normalized_role"] or "").lower():
            return False
    if only_detected and detected and (j["normalized_role"] or "other") not in detected:
        return False
    if loc_sel and not any(l in (j["location"] or "") for l in loc_sel):
        return False
    return True


pool = [j for j in jobs if keep(j)]
scored = []
for j in pool:
    fit = matching.score_job(resume_skills, j)
    if fit["score"] * 100 >= min_fit:
        scored.append((j, fit))
scored.sort(key=lambda t: (-t[1]["score"], t[0]["title"] or ""))
top = scored[:top_n]

tab_matches, tab_gap, tab_profile = st.tabs(["Top matches", "Skill gap", "My profile"])
with tab_matches:
    if not top:
        render(views.empty_card(
            "No postings pass the current filters — loosen the role, location or fit settings in the sidebar."),
            height=230)
    else:
        st.caption(f"{len(pool)} postings match the filters · showing {len(top)} best fits")
        render(views.results_html(top), height=150 + len(top) * 178)
with tab_gap:
    render(views.gap_html(pool, resume_skills), height=980)
with tab_profile:
    render(views.profile_html(profile, resume_text), height=680)
