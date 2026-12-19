# Resume Job Matcher

Streamlit app that reads a resume (PDF/TXT upload or pasted text), extracts its skills with a
Databricks-hosted Llama 3.3 70B through Unity Gateway, and ranks India-located job postings
by skill fit.

* **Top matches** — ranked job cards with a fit ring, matched (teal) and missing (red) skills
* **Skill gap** — the most-demanded skills for your search vs. what you already have
* **My profile** — the skills, roles and experience extracted from the resume

Job postings come from `workspace.job_market.raw_jobs` + `jobs_clean`, collected by the
`Job Market Skill Trends` notebook in this folder (public Greenhouse and Lever career
boards, India locations only). If the LLM is unreachable for the app identity, skill
extraction falls back to a built-in dictionary.

Deployed as Databricks App `resume-job-matcher`; SQL runs on the warehouse set in `app.yaml`.
