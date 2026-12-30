"""MDIF Console — view layer: HTML templates and pure doc-assembly functions (skill: ui/views.py)."""
import json

from mdif_api import existing_sources, list_custom_notebooks
from ui.icons import icons_json
from ui.theme import A_JS, DS_CSS, FONT_LINK, PUSH_JS, SIDE_CSS


N_TMPL = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>MDIF app</title>
__FONT__
<style>__CSS__</style>
</head>
<body>
<div id="cloak"><div class="cloin"><span class="skl-ring" style="border-color:#263452;border-top-color:#5b8cff"></span><span>Loading MDIF app</span><span class="dots"><i>.</i><i>.</i><i>.</i></span></div></div>
<script>try{if(window.parent.__mdifBooted3){document.getElementById('cloak').style.display='none';}}catch(e){}</script>
<div id="app">
  <aside id="side">
    <div class="logo">MDIF app</div>
    <button class="nav-btn" data-nav="overview" data-ic="home">__IC__<span>Overview</span></button>
    <button class="nav-btn" data-nav="wizard" data-ic="plus">__IC__<span>New ingestion</span></button>
    <button class="nav-btn" data-nav="jobs" data-ic="briefcase">__IC__<span>Jobs</span></button>
    <button class="nav-btn" data-nav="diagnosis" data-ic="bolt">__IC__<span>AI diagnosis</span></button>
    <button class="nav-btn" data-nav="versions" data-ic="branch">__IC__<span>Versions</span></button>
  </aside>
  <main id="main">
    <header class="page-head">
      <h1 id="pgtitle">Overview</h1>
      <button class="btn sm" id="helpbtn" data-nav="help">__IC__Help</button>
    </header>
    <section class="sec" id="sec-overview"></section>
    <section class="sec" id="sec-wizard"></section>
    <section class="sec" id="sec-jobs"></section>
    <section class="sec" id="sec-diagnosis"></section>
    <section class="sec" id="sec-versions"></section>
    <section class="sec" id="sec-help"></section>
  </main>
</div>
<div id="toasts"></div>
<script>window.__D__=__DATA__;</script>
<script>__JS__</script>
</body></html>'''


PUSH_TMPL = r"""<!doctype html><html><head><meta charset="utf-8"><style>html,body{margin:0;padding:0;overflow:hidden;background:transparent}</style></head>
<body><script>window.__P__=__DATA__;</script><script>__JS__</script></body></html>"""


CANVAS_TMPL = N_TMPL


def canvas_static():
    try:
        nbs = list_custom_notebooks() or []
    except Exception:
        nbs = []
    try:
        srcs = existing_sources() or {}
    except Exception:
        srcs = {}
    try:
        nbs = sorted([{"name": (n.get("name") or ""), "path": (n.get("path") or "")}
                      for n in nbs], key=lambda x: x["path"])
    except Exception:
        nbs = []
    for k in ("bronze", "silver", "gold"):
        try:
            srcs[k] = sorted(srcs.get(k) or [])
        except Exception:
            srcs[k] = []
    return {"v": 2, "meta": {"notebooks": nbs, "sources": srcs}}


def canvas_doc(data):
    djson = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return (CANVAS_TMPL
            .replace("__FONT__", FONT_LINK)
            .replace("__CSS__", DS_CSS)
            .replace("__SIDECSS__", SIDE_CSS)
            .replace("__DATA__", djson)
            .replace("__JS__", A_JS)
            .replace("__ICONS__", icons_json()))


def push_doc(d):
    djson = json.dumps(d, ensure_ascii=False, default=str).replace("</", "<\\/")
    return (PUSH_TMPL
            .replace("__DATA__", djson)
            .replace("__JS__", PUSH_JS))

