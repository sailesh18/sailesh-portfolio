"""HTML components for Resume Job Matcher.

Every block is plain HTML+CSS+JS injected into an isolated, auto-sizing iframe via
ui.theme.render() — the RAG_Explainer technique with a fresh layout. All dynamic text
goes through esc(); all icons come from ui.icons — no emoji anywhere.
"""
import html
from collections import Counter

from ui import icons


def esc(s):
    return html.escape(str(s)) if s is not None else ""


def topbar(n_jobs, n_companies):
    return f"""
<div class="topbar rev">
  <div class="tb-left">
    <div class="tb-logo">{icons.svg("target", 26)}</div>
    <div>
      <div class="tb-word">Resume <span>Job Matcher</span></div>
      <div class="tb-sub">India-located postings · skill-fit ranking · gap analysis</div>
    </div>
  </div>
  <div class="tb-stats">
    <div class="chip-stat rev"><span class="chip-ico">{icons.svg("briefcase", 17)}</span><span><b data-count="{n_jobs}">0</b><small>postings</small></span></div>
    <div class="chip-stat rev"><span class="chip-ico">{icons.svg("user", 17)}</span><span><b data-count="{n_companies}">0</b><small>companies</small></span></div>
    <div class="chip-stat rev"><span class="chip-ico">{icons.svg("pin", 17)}</span><span><b>IN</b><small>india only</small></span></div>
  </div>
</div>"""


def stats_strip(n_jobs, n_companies, n_locs, n_roles):
    """White stats card: icon chip + big number, groups joined by dashed connectors."""
    items = [("briefcase", n_jobs, "open postings"),
             ("user", n_companies, "hiring companies"),
             ("pin", n_locs, "locations"),
             ("chart", n_roles, "role families")]
    cells = "".join(
        f'<div class="stit rev"><span class="sico">{icons.svg(ic, 20)}</span>'
        f'<span class="sval"><b data-count="{v}">0</b><small>{esc(lab)}</small></span></div>'
        for ic, v, lab in items)
    return f'<div class="strip rev">{cells}</div>'


def hero(n_jobs, note=None):
    chips = "".join(
        f'<span class="hfloat" style="top:{t}%;left:{l}%;animation-delay:{d};--hc:{col}">{c}</span>'
        for c, t, l, d, col in [("SQL", 16, 5, "0s", "#2f7df6"), ("Python", 9, 79, ".8s", "#e08a00"),
                                ("Spark", 64, 90, "1.6s", "#0c9b8a"), ("dbt", 76, 6, "2.2s", "#6a56f0"),
                                ("AWS", 32, 89, "1.1s", "#e5484d")])
    warn = f'<div class="hero-note">{esc(note)}</div>' if note else ""
    return f"""
<div class="hero rev">
  {chips}
  <div class="hero-orb">{icons.svg("target", 42, 1.6)}</div>
  <h2>Start with your resume</h2>
  <p>Upload a PDF (or paste the text) in the <b>Resume</b> panel in the sidebar. We read your
  skills with the same LLM the pipeline uses, then rank the <b>{n_jobs}</b> India-located
  postings by fit — and show exactly which skills to learn next.</p>
  {warn}
  <div class="hero-steps">
    <div class="hstep"><span class="dot">1</span><span class="lab">Upload resume</span><span class="ln"></span></div>
    <div class="hstep"><span class="dot">2</span><span class="lab">We read your skills</span><span class="ln"></span></div>
    <div class="hstep"><span class="dot">3</span><span class="lab">Ranked jobs + skill gap</span></div>
  </div>
</div>"""


def profile_band(profile, resume_text):
    roles = "".join(f'<span class="tag t-role">{esc(r)}</span>' for r in profile["roles"]) \
        or '<span class="note">roles not detected</span>'
    years = profile.get("years")
    if isinstance(years, (int, float)):
        yr_stat = (f'<div class="pb-stat rev"><b data-count="{years:g}">0</b>'
                   f'<small>yrs exp</small></div>')
    else:
        yr_stat = '<div class="pb-stat rev"><b>—</b><small>yrs exp</small></div>'
    n_sk = len(profile["skills"])
    n_ch = len(resume_text)
    stats = (yr_stat
             + f'<div class="pb-stat rev"><b data-count="{n_sk}">0</b><small>skills</small></div>'
             + f'<div class="pb-stat rev"><b data-count="{n_ch}">0</b><small>resume chars</small></div>')
    skills = "".join(f'<span class="pill ok">{esc(s)}</span>' for s in profile["skills"][:26]) \
        or '<span class="note">No skills detected — paste more of the resume.</span>'
    return f"""
<div class="pband">
  <div class="pb-ava">{icons.svg("user", 28)}</div>
  <div class="pb-id">
    <b>your skill profile</b>
    <div class="pbr">{roles}</div>
  </div>
  <div class="pb-kv">{stats}</div>
  <div class="pb-skills rev">{skills}</div>
  <span class="badge">{icons.svg("spark", 13)} {esc(profile["method"])}</span>
</div>"""


def results_html(top):
    cards = []
    for rank, (job, fit) in enumerate(top, 1):
        pct = int(round(fit["score"] * 100))
        tier = "hot" if pct >= 70 else ("warm" if pct >= 40 else "cool")
        ring_c = {"hot": "#0c9b8a", "warm": "#e08a00", "cool": "#5b6585"}[tier]
        must = "".join(f'<span class="pill ok">{esc(s)}</span>' for s in fit["matched_must"]) \
             + "".join(f'<span class="pill miss">{esc(s)}</span>' for s in fit["missing_must"])
        nice = "".join(f'<span class="pill nice">{esc(s)}</span>' for s in fit["matched_nice"])
        meta = (f'<span class="tag t-role">{icons.svg("briefcase", 13)} {esc(job.get("normalized_role"))}</span>'
                f'<span class="tag t-loc">{icons.svg("pin", 13)} {esc(job.get("location"))}</span>')
        posted = job.get("posted_date") or ""
        if posted:
            meta += f'<span class="tag">{icons.svg("calendar", 13)} {esc(posted)}</span>'
        exp = job.get("experience_min_years")
        if exp is not None:
            meta += f'<span class="tag t-exp">{icons.svg("clock", 13)} {exp}+ yrs</span>'
        nice_row = f'<div class="jrow"><span class="lbl">nice</span>{nice}</div>' if nice else ""
        url = esc(job.get("url"))
        title = esc(job.get("title"))
        company = esc(job.get("company"))
        cards.append(f"""
<div class="jcard tilt {tier} rev">
  <div class="jrank">{rank}</div>
  <div class="jmain">
    <div class="jtitle">{title}<span class="jco">{company}</span></div>
    <div class="jmeta">{meta}</div>
    <div class="jrow"><span class="lbl">must</span>{must or '<span class="none">—</span>'}</div>
    {nice_row}
  </div>
  <div class="jside">
    <div class="jring{' hot-ring' if pct >= 70 else ''}" data-pct="{pct}" style="--ring-c:{ring_c}">
      <div class="jring-in"><div><b data-count="{pct}">0</b><small>% fit</small></div></div>
    </div>
    <a class="btn-apply" href="{url}" target="_blank" rel="noreferrer">Apply {icons.svg("arrow", 12)}</a>
  </div>
</div>""")
    return "\n".join(cards)


def gap_html(pool, resume_skills):
    if not pool:
        return empty_card("No postings match the current filters — loosen the role or "
                          "location settings in the sidebar.")
    demand = Counter()
    for j in pool:
        for s in set(j.get("skills_must") or []) | set(j.get("skills_nice") or []):
            demand[s] += 1
    top = demand.most_common(20)
    n = len(pool)
    rows = []
    for skill, cnt in top:
        share = int(round(100 * cnt / n))
        have = skill in resume_skills
        cls = "have" if have else "lack"
        ic = icons.svg("check", 11) if have else icons.svg("x", 11)
        label = "you have" if have else "to learn"
        rows.append(
            f'<div class="grow2 rev"><div class="gskill"><span>{esc(skill)}</span>'
            f'<span class="gtag {cls}">{ic} {label}</span></div>'
            f'<div class="gbar"><div class="gfill {cls}" data-w="{share}"></div></div>'
            f'<div class="gn" data-count="{share}" data-suffix="%">0%</div></div>')
    have_top = sum(1 for s, _ in top if s in resume_skills)
    head = (f'<div class="ghead rev">'
            f'<span class="gnum">{icons.svg("chart", 13)} you hold <b>{have_top}</b> of '
            f'<b>{len(top)}</b> most-demanded skills</span>'
            f'<span class="gnum">{icons.svg("briefcase", 13)} across <b>{n}</b> matching postings</span>'
            f'<span class="gnote">Bars show the share of postings mentioning each skill — '
            f'teal = you have it, red = to learn.</span></div>')
    return head + "".join(rows)


def profile_html(profile, resume_text):
    n_sk = len(profile["skills"])
    roles = "".join(f'<span class="tag t-role">{esc(r)}</span>' for r in profile["roles"]) \
        or '<span class="note">—</span>'
    years = f"{profile['years']} years" if profile.get("years") is not None else "not detected"
    pills = "".join(f'<span class="pill ok">{esc(s)}</span>' for s in profile["skills"]) \
        or '<span class="note">No skills detected — paste more of the resume.</span>'
    return f"""
<div class="pcard">
  <span class="badge">{icons.svg("spark", 13)} {esc(profile["method"])}</span>
  <div class="psec"><h4>{icons.svg("user", 13)} detected roles</h4><div class="ppills">{roles}</div></div>
  <div class="psec"><h4>{icons.svg("clock", 13)} experience</h4><div style="font-weight:700">{esc(years)}</div></div>
  <div class="psec"><h4>{icons.svg("check", 13)} skills ({n_sk})</h4><div class="ppills rev">{pills}</div></div>
  <div class="psec note">Resume length: {len(resume_text):,} characters.</div>
</div>"""


def empty_card(msg):
    return (f'<div class="msgcard rev">{icons.svg("target", 30, 1.6)}'
            f'<p>{esc(msg)}</p></div>')


def error_card(err):
    return (f'<div class="msgcard rev">{icons.svg("x", 30, 1.6)}'
            f'<p><b>Job data is unavailable right now.</b></p>'
            f'<p class="note">{esc(str(err)[:220])}</p>'
            f'<p class="note">The app service principal needs SELECT on workspace.job_market.'
            f'raw_jobs / jobs_clean and CAN USE on the SQL warehouse.</p></div>')
