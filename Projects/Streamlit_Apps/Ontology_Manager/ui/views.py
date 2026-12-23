"""Ontology Manager canvas views: pure functions returning HTML, rendered as iframes.

Everything dynamic is escaped with esc(); JS payloads receive data via JSON with
'</' escaped. The graph is a self-contained force-directed simulation written inline
(components.declare_component does NOT work on the Databricks Apps runtime).
"""
import html as _h
import json as _j

from ontology.parser import topic_path_names

from .icons import icon_svg
from .theme import render

esc = _h.escape

# one colour per LEVEL (depth): L0 deep forest, L1 plum, L2 teal, L3 blue, L4 amber, L5 red, L6 violet.
# Amber is kept for L4+ so it stays unique to instruction nodes at realistic depths.
_TOPIC_COLORS = ["#0b3d2e", "#9d5bd2", "#0d9488", "#3a7bd5", "#d97706", "#d64550", "#b577e0"]


def _depth(kb, tid):
    d, seen = 0, set()
    p = kb["topics"].get(tid, {}).get("parent")
    while p and p not in seen:
        seen.add(p)
        d += 1
        p = kb["topics"].get(p, {}).get("parent")
    return d


def topic_color(kb, tid):
    return _TOPIC_COLORS[min(_depth(kb, tid or "t_general"), len(_TOPIC_COLORS) - 1)]


# --------------------------------------------------------------------------- topbar + stats
_TOP_CSS = """
.topbar{display:flex;align-items:center;gap:16px;padding:14px 18px;margin-bottom:2px}
.tb-logo{width:44px;height:44px;border-radius:13px;background:linear-gradient(135deg,var(--ink),var(--ink2));display:flex;align-items:center;justify-content:center;box-shadow:var(--sh2);flex:none}
.tb-logo svg{width:22px;height:22px}
.tb-title{flex:1;min-width:0}
.tb-title b{display:block;font-size:19px;letter-spacing:-.02em}
.tb-title span{display:block;font-size:12.5px;font-weight:600;background:linear-gradient(90deg,var(--ink2),#0d9488);-webkit-background-clip:text;background-clip:text;color:transparent}
.tb-chips{display:flex;gap:8px;flex-wrap:wrap;justify-content:flex-end}
.chip{display:flex;align-items:center;gap:7px;background:var(--surface2);border:1px solid var(--line);border-radius:999px;padding:6px 12px;font-size:12px;font-weight:650;color:var(--muted)}
.chip svg{width:13px;height:13px}
@media(max-width:760px){.tb-chips{display:none}}
"""


def _chip(icon, text):
    return f'<div class="chip">{icon_svg(icon, "#7c7263", 2)}<span>{esc(text)}</span></div>'


def topbar(n_docs=0, n_topics=0, n_links=0, service="AI"):
    body = (f'<div class="topbar surf">'
            f'<div class="tb-logo">{icon_svg("layers", "#ffffff", 2)}</div>'
            f'<div class="tb-title"><b>Ontology Manager</b><span>OKF knowledge graph &middot; topic-routed business agent</span></div>'
            f'<div class="tb-chips">{_chip("database", f"{n_docs} docs")}{_chip("folder-tree", f"{n_topics} topics")}'
            f'{_chip("link", f"{n_links} links")}{_chip("sparkles", service)}</div></div>')
    render(body, height=88, css=_TOP_CSS)


_STAT_CSS = """
.stats{display:flex;align-items:center;justify-content:space-around;gap:8px;padding:18px 12px;margin-bottom:2px;flex-wrap:wrap}
.stat{display:flex;align-items:center;gap:12px;position:relative;flex:1;min-width:150px;justify-content:center}
.stat + .stat::before{content:"";position:absolute;left:-6px;top:50%;width:12px;border-top:2px dashed var(--line2)}
.stat-ico{width:38px;height:38px;border-radius:12px;display:flex;align-items:center;justify-content:center;flex:none}
.stat-ico svg{width:18px;height:18px}
.statx small{display:block;font-size:11.5px;font-weight:650;color:var(--muted)}
.statx b{font-size:22px;letter-spacing:-.02em}
"""


def stats_strip(rows):
    """rows: [{icon, label, value, suffix, col}]"""
    cells = ""
    for r in rows:
        col = r.get("col", "#1e5f4e")
        cells += (f'<div class="stat"><span class="stat-ico" style="background:{col}1a">{icon_svg(r["icon"], col, 2)}</span>'
                  f'<div class="statx"><small>{esc(r["label"])}</small><b class="mono"><span data-count="{int(r["value"])}">0</span>{esc(r.get("suffix", ""))}</b></div></div>')
    render(f'<div class="stats surf">{cells}</div>', height=110, css=_STAT_CSS)


# --------------------------------------------------------------------------- knowledge library
_LIB_CSS = _TOP_CSS + """
.lib{display:flex;flex-direction:column;gap:14px}
.tblock{animation:rise .5s var(--ease) both}
.tblock .tblock{margin:12px 0 2px 14px;padding-left:16px;border-left:2px solid var(--line)}
.thead{display:flex;align-items:center;gap:10px;margin-bottom:10px;flex-wrap:wrap}
.tico{width:30px;height:30px;border-radius:9px;background:color-mix(in srgb, var(--tc) 12%, #fff);display:flex;align-items:center;justify-content:center;flex:none}
.tico svg{width:15px;height:15px}
.thead b{font-size:15px;letter-spacing:-.01em}
.thead .pill{font-size:11px;font-weight:650;color:var(--muted);background:var(--surface2);border:1px solid var(--line);border-radius:999px;padding:3px 10px}
.dgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:10px;margin-bottom:6px}
.dcard{padding:13px 14px;border-radius:14px}
.dtop{display:flex;align-items:flex-start;justify-content:space-between;gap:8px}
.dtop b{font-size:13.5px;line-height:1.35}
.dcard .pill{font-size:10.5px;font-weight:650;color:var(--muted);background:var(--surface2);border-radius:999px;padding:2px 8px;white-space:nowrap}
.dsrc{font-size:11px;color:var(--muted);font-weight:600;margin:3px 0 6px}
.dprev{font-size:12px;color:var(--muted);line-height:1.55;max-height:52px;overflow:hidden}
.lchips{display:flex;gap:6px;flex-wrap:wrap;margin-top:8px}
.lchip{display:inline-flex;align-items:center;gap:4px;font-size:10.5px;font-weight:600;color:var(--sem-ink);background:#f3ebfa;border-radius:999px;padding:2px 8px}
.lchip svg{width:10px;height:10px}
.hint{color:var(--muted);font-size:12.5px;padding:6px 2px}
"""


def _doc_card(kb, d):
    links = (d.get("links") or [])[:4]
    lchips = "".join(f'<span class="lchip">{icon_svg("link", "#7b3fae", 2)}{esc(l)}</span>' for l in links)
    preview = esc((d.get("content") or "").strip()[:200])
    return (f'<div class="dcard surf tilt ripple">'
            f'<div class="dtop"><b>{esc(d["title"])}</b><span class="pill mono">{int(d.get("chars") or 0)} ch</span></div>'
            f'<div class="dsrc">{esc(d.get("source") or "")}</div>'
            f'<p class="dprev">{preview}&hellip;</p>'
            f'<div class="lchips">{lchips}</div></div>')


def _topic_block(kb, t):
    docs = sorted([d for d in kb["docs"].values() if (d.get("topic") or "t_general") == t["id"]],
                  key=lambda d: d["title"].lower())
    kids = sorted([x for x in kb["topics"].values() if x.get("parent") == t["id"]],
                   key=lambda x: x["name"].lower())
    col = topic_color(kb, t["id"])
    cards = "".join(_doc_card(kb, d) for d in docs) or '<p class="hint">No docs directly under this topic.</p>'
    child_html = "".join(_topic_block(kb, k) for k in kids)
    return (f'<div class="tblock" style="--tc:{col}">'
            f'<div class="thead"><span class="tico">{icon_svg("folder-tree", col, 2)}</span><b>{esc(t["name"])}</b>'
            f'<span class="pill">{len(docs)} docs &middot; {len(kids)} sub-topics</span></div>'
            f'<div class="dgrid">{cards}</div>{child_html}</div>')


def library_view(kb):
    roots = sorted([t for t in kb["topics"].values() if not t.get("parent")], key=lambda t: t["name"].lower())
    blocks = "".join(_topic_block(kb, r) for r in roots) or '<p class="hint">No topics yet.</p>'
    render(f'<div class="lib">{blocks}</div>', height=420, css=_LIB_CSS)


# --------------------------------------------------------------------------- graph view
_GRAPH_CSS = """
.gwrap{padding:14px}
.gbar{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:10px;flex-wrap:wrap}
.glegend{display:flex;gap:12px;font-size:12px;color:var(--muted);font-weight:600;flex-wrap:wrap}
.glegend span{display:flex;align-items:center;gap:6px}
.glegend i{width:10px;height:10px;border-radius:3px;display:inline-block}
.glegend .ldoc{background:#fff;border:2px solid #9d5bd2;border-radius:50%;width:9px;height:9px}
.glegend .llink{background:transparent;border-top:2px dashed var(--sem);height:0;border-radius:0;width:14px}
svg#gsvg{display:block;border-radius:12px;background:
 radial-gradient(640px 420px at 30% 20%, rgba(157,91,210,.05), transparent 60%),
 radial-gradient(560px 400px at 75% 80%, rgba(13,148,136,.05), transparent 60%);}
.gedge{stroke:var(--line2);stroke-width:1.2}
.gedge-tree{stroke:#d3cbb9}
.gedge-doc{stroke:#e0d9c9}
.gedge-link{stroke:var(--sem);stroke-dasharray:4 4;opacity:.55}
.ge-hi{stroke:var(--hyb);stroke-width:2.2;opacity:1 !important}
.ge-dim{opacity:.10}
.gnode text{font-size:10.5px;font-weight:650;fill:var(--muted);text-anchor:middle;paint-order:stroke;stroke:#ffffff;stroke-width:3px;stroke-linejoin:round}
.gn-topic text{fill:var(--text);font-weight:700}
.gn-hi rect{filter:drop-shadow(0 0 6px rgba(13,148,136,.65))}
.gn-hi circle{filter:drop-shadow(0 0 5px rgba(13,148,136,.7))}
.gn-hi text{fill:#0b7a70;font-weight:800}
.gn-dim{opacity:.16}
.gnode:hover rect, .gnode:hover circle{filter:drop-shadow(0 0 5px rgba(30,95,78,.45))}
.gpanel{margin-top:10px;border-top:1px dashed var(--line2);padding:10px 4px 2px;min-height:34px;display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.gpanel b{font-size:14px}
.gtag{color:#fff;font-size:10.5px;font-weight:700;border-radius:999px;padding:2px 9px}
.gpath{font-size:12px;color:var(--muted);font-weight:600}
.ginfo{font-size:12.5px;color:var(--text);width:100%}
.ghint{color:var(--muted);font-size:12.5px}
"""

# The force-graph builder as a reusable factory: graph_view runs it immediately on
# load, while the chat routing card calls it lazily on first reveal of its graph tab
# (an SVG inside display:none measures 0 wide, so it must be built when visible).
_GRAPH_FACTORY_JS = """
window.omGraph = function(svg, panel, DATA){
const H = DATA.height || 560;
const W = Math.max(640, (svg.clientWidth || (document.body.clientWidth - 12)));
svg.setAttribute('width', '100%');
svg.setAttribute('height', H);
svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H);
const NS = 'http://www.w3.org/2000/svg';
const hl = new Set(DATA.highlight || []);
const dimOthers = DATA.dimOthers !== false;
const S = DATA.scale || 1;
const REP = S > 1.2 ? 1.7 : 1;   // the focused chat graph gets a wider, airier layout
const MAXL = S > 1.2 ? 24 : 28;
const N = DATA.nodes;
N.forEach((n, i) => { const a = i * 2.3999, r = 16 * Math.sqrt(i + 1);
  n.x = W / 2 + r * Math.cos(a) * 1.9; n.y = H / 2 + r * Math.sin(a); });
const idx = {}; N.forEach(n => idx[n.id] = n);
const E = [];
(DATA.edges || []).forEach(e => { if (idx[e.s] && idx[e.t]) E.push({ s: idx[e.s], t: idx[e.t], k: e.k }); });
const LEN = { tree: 110, doc: 62, link: 160 };
for (let it = 0; it < 320; it++){
  for (let i = 0; i < N.length; i++){ const a = N[i];
    for (let j = i + 1; j < N.length; j++){ const b = N[j];
      let dx = b.x - a.x, dy = b.y - a.y, d2 = dx * dx + dy * dy;
      if (d2 < .5){ dx = Math.random() - .5; dy = Math.random() - .5; d2 = dx * dx + dy * dy; }
      const d = Math.sqrt(d2), f = (1400 * REP) / d2, fx = dx / d * f, fy = dy / d * f;
      a.x -= fx; a.y -= fy; b.x += fx; b.y += fy; } }
  E.forEach(e => { const dx = e.t.x - e.s.x, dy = e.t.y - e.s.y;
    const d = Math.sqrt(dx * dx + dy * dy) || 1;
    const f = (d - (LEN[e.k] || 80) * (S > 1.2 && e.k === 'doc' ? S * 1.3 : S)) * 0.05, ux = dx / d, uy = dy / d;
    e.s.x += ux * f; e.s.y += uy * f; e.t.x -= ux * f; e.t.y -= uy * f; });
  N.forEach(n => { n.x += (W / 2 - n.x) * 0.008; n.y += (H / 2 - n.y) * 0.012; });
}
const M = 34 * S;
N.forEach(n => { n.x = Math.max(M, Math.min(W - M, n.x)); n.y = Math.max(28 * S, Math.min(H - 12, n.y)); });

const gE = document.createElementNS(NS, 'g'); const gN = document.createElementNS(NS, 'g');
svg.appendChild(gE); svg.appendChild(gN);

function showNode(n){
  panel.innerHTML = '';
  const b = document.createElement('b'); b.textContent = n.label;
  const tag = document.createElement('span'); tag.className = 'gtag';
  tag.textContent = n.kind === 'topic' ? 'Topic' : 'Doc'; tag.style.background = n.col;
  const path = document.createElement('div'); path.className = 'gpath'; path.textContent = n.path || '';
  const info = document.createElement('div'); info.className = 'ginfo'; info.textContent = n.info || '';
  panel.appendChild(b); panel.appendChild(tag); panel.appendChild(path); panel.appendChild(info);
}

function draw(){
  E.forEach(e => { e.el.setAttribute('x1', e.s.x); e.el.setAttribute('y1', e.s.y);
    e.el.setAttribute('x2', e.t.x); e.el.setAttribute('y2', e.t.y); });
  N.forEach(n => { n.g.setAttribute('transform', 'translate(' + n.x.toFixed(1) + ',' + n.y.toFixed(1) + ')'); });
}

E.forEach(e => {
  const ln = document.createElementNS(NS, 'line');
  const both = hl.size && hl.has(e.s.id) && hl.has(e.t.id);
  ln.setAttribute('class', 'gedge gedge-' + e.k + (hl.size ? (both ? ' ge-hi' : (dimOthers ? ' ge-dim' : '')) : ''));
  gE.appendChild(ln); e.el = ln;
});
N.forEach(n => {
  const g = document.createElementNS(NS, 'g');
  const dim = dimOthers && hl.size && !hl.has(n.id);
  if (n.kind === 'topic'){
    const r = document.createElementNS(NS, 'rect');
    r.setAttribute('width', 22 * S); r.setAttribute('height', 22 * S);
    r.setAttribute('x', -11 * S); r.setAttribute('y', -11 * S); r.setAttribute('rx', 7 * S);
    r.setAttribute('fill', n.col);
    g.appendChild(r);
  } else {
    const c = document.createElementNS(NS, 'circle');
    c.setAttribute('r', (hl.has(n.id) ? 7 : 5.5) * S);
    c.setAttribute('fill', '#ffffff');
    c.setAttribute('stroke', n.col); c.setAttribute('stroke-width', 2);
    g.appendChild(c);
  }
  const t = document.createElementNS(NS, 'text');
  t.textContent = n.label.length > MAXL ? n.label.slice(0, MAXL - 1) + '\u2026' : n.label;
  t.setAttribute('y', (n.kind === 'topic' ? 24 : 17) * S);
  t.setAttribute('font-size', Math.min(10.5 * S, 13).toFixed(1) + 'px');
  t.setAttribute('text-anchor', 'middle');
  g.appendChild(t);
  g.setAttribute('class', 'gnode' + (n.kind === 'topic' ? ' gn-topic' : ' gn-doc')
    + (hl.has(n.id) ? ' gn-hi' : '') + (dim ? ' gn-dim' : ''));
  g.style.cursor = 'pointer';
  g.addEventListener('click', () => showNode(n));
  g.addEventListener('pointerdown', ev => startDrag(ev, n));
  gN.appendChild(g); n.g = g;
});

// entrance: nodes fade in with a stagger, tree/doc edges draw themselves in
N.forEach((n, i) => { try { n.g.animate([{ opacity: 0 }, { opacity: 1 }],
  { duration: 420, delay: Math.min(i * 45, 650), fill: 'backwards', easing: 'cubic-bezier(.2,.8,.2,1)' }); } catch (err) {} });
E.forEach((e, i) => { try {
  if (e.k === 'link') e.el.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 500, delay: Math.min(180 + i * 30, 700), fill: 'backwards' });
  else e.el.animate([{ strokeDashoffset: 240 }, { strokeDashoffset: 0 }], { duration: 640, delay: Math.min(i * 28, 520), fill: 'backwards', easing: 'cubic-bezier(.2,.8,.2,1)' });
} catch (err) {} });

function startDrag(ev, n){
  if (ev.button !== 0) return;
  ev.preventDefault();
  const pt = svg.createSVGPoint(); pt.x = ev.clientX; pt.y = ev.clientY;
  const move = e => { pt.x = e.clientX; pt.y = e.clientY;
    const p = pt.matrixTransform(svg.getScreenCTM().inverse());
    n.x = Math.max(M, Math.min(W - M, p.x)); n.y = Math.max(28 * S, Math.min(H - 10, p.y)); draw(); };
  const up = () => { window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up); };
  window.addEventListener('pointermove', move); window.addEventListener('pointerup', up);
}
draw();
if (hl.size && DATA.highlight.length){ const f = DATA.highlight[0]; if (idx[f]) showNode(idx[f]); }
};
"""

_GRAPH_JS = _GRAPH_FACTORY_JS + """
(function(){
const DATA = __DATA__;
window.omGraph(document.getElementById('gsvg'), document.getElementById('gpanel'), DATA);
})();
"""


def graph_data(kb):
    """KB -> (nodes, edges) for the force graph. Doc links resolve by title match."""
    nodes, edges = [], []
    title_map = {d["title"].strip().lower(): d["id"] for d in kb["docs"].values()}
    for t in kb["topics"].values():
        col = topic_color(kb, t["id"])
        n_docs = len([d for d in kb["docs"].values() if (d.get("topic") or "t_general") == t["id"]])
        nodes.append({"id": t["id"], "label": t["name"], "kind": "topic", "col": col,
                      "path": " › ".join(topic_path_names(kb, t["id"])),
                      "info": (t.get("desc") or "Topic hub") + f" · {n_docs} direct docs",
                      "badge": f"{n_docs} docs" if n_docs else "topic",
                      "sub": (t.get("desc") or "").strip()[:72]})
        if t.get("parent"):
            edges.append({"s": t["parent"], "t": t["id"], "k": "tree"})
    for d in kb["docs"].values():
        tid = d.get("topic") or "t_general"
        nodes.append({"id": d["id"], "label": d["title"], "kind": "doc", "col": topic_color(kb, tid),
                      "path": " › ".join(topic_path_names(kb, tid)),
                      "info": f"{int(d.get('chars') or 0)} chars · from {d.get('source') or ''}",
                      "badge": f"{int(d.get('chars') or 0)} ch",
                      "sub": ("from " + (d.get("source") or "")).strip() or "doc"})
        edges.append({"s": tid, "t": d["id"], "k": "doc"})
        for l in (d.get("links") or []):
            lid = title_map.get(str(l).strip().lower())
            if lid and lid != d["id"]:
                edges.append({"s": d["id"], "t": lid, "k": "link"})
    # related links (ticket -> landscape cross-refs, purple in the designer) render
    # here too - the routing KB graph is where the agent's context gets explained
    for t in kb["topics"].values():
        for rid in (t.get("related") or []):
            if rid in kb["topics"] and rid != t["id"] and rid != t.get("parent"):
                edges.append({"s": t["id"], "t": rid, "k": "rel"})
    return nodes, edges


def subgraph_data(kb, topic_id, doc_ids):
    """Focused view for the chat panel: only the walked topic chain + the routed docs.
    The full KB graph washed out by dimming told the user nothing about WHY these docs
    were chosen - this shows exactly the path the router walked and what it picked up."""
    nodes, edges = [], []
    chain, seen = [], set()
    p = topic_id
    while p and p not in seen and p in kb["topics"]:
        seen.add(p)
        chain.append(p)
        p = kb["topics"][p].get("parent")
    chain.reverse()
    for tid in chain:
        t = kb["topics"][tid]
        nodes.append({"id": tid, "label": t["name"], "kind": "topic", "col": topic_color(kb, tid),
                      "path": " › ".join(topic_path_names(kb, tid)),
                      "info": (t.get("desc") or "Topic hub")})
        if tid != chain[0]:
            edges.append({"s": t.get("parent"), "t": tid, "k": "tree"})
    for did in doc_ids or []:
        d = kb["docs"].get(did)
        if not d:
            continue
        tid = d.get("topic") or "t_general"
        nodes.append({"id": did, "label": d["title"], "kind": "doc", "col": topic_color(kb, tid),
                      "path": " › ".join(topic_path_names(kb, tid)),
                      "info": f"{int(d.get('chars') or 0)} chars · from {d.get('source') or ''}"})
        if tid in seen:  # only link to topic nodes present in this focused view
            edges.append({"s": tid, "t": did, "k": "doc"})
    return nodes, edges


def graph_view(nodes, edges, highlight=None, height=560, dim_others=True, scale=1.0, alt="Knowledge graph"):
    data = {"nodes": nodes, "edges": edges, "highlight": list(highlight or []), "height": height,
            "dimOthers": bool(dim_others), "scale": float(scale)}
    payload = _j.dumps(data).replace("</", "<\\/")
    body = ('<div class="gwrap surf"><div class="gbar">'
            f'<div class="chip">{icon_svg("share-2", "#7c7263", 2)}<span>Knowledge graph</span></div>'
            '<div class="glegend"><span><i style="background:#1e5f4e"></i>root topic</span>'
            '<span><i style="background:#9d5bd2"></i>sub-topic</span>'
            '<span><i class="ldoc"></i>doc</span><span><i class="llink"></i>link</span></div></div>'
            f'<svg id="gsvg"></svg>'
            '<div class="gpanel" id="gpanel"><div class="ghint">Click any node to inspect it · drag to rearrange.</div></div></div>')
    render(body, height=height + 86, css=_GRAPH_CSS, script=_GRAPH_JS.replace("__DATA__", payload), alt=alt)


# --------------------------------------------------------------------------- routing panel
_ROUT_CSS = _TOP_CSS + _GRAPH_CSS + """
.rpanel{padding:16px 18px}
.rhead{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:12px}
.rtag{display:inline-flex;align-items:center;gap:6px;color:#fff;font-size:11.5px;font-weight:700;border-radius:999px;padding:5px 12px}
.rtag svg{width:13px;height:13px}
.rt{display:flex;flex-direction:column;gap:1px}
.rt b{font-size:14.5px}
.rt small{font-size:11.5px;color:var(--muted);font-weight:600}
.rpath{display:flex;gap:6px;flex-wrap:wrap;margin-left:auto}
.rpstep{font-size:11.5px;font-weight:700;color:var(--hyb-ink);background:#e6f7f3;border-radius:999px;padding:3px 10px}
.rpstep:not(:last-child)::after{content:"\203a";margin-left:7px;color:var(--muted)}
.rdlist{display:flex;flex-direction:column;gap:8px}
.rdcard{display:flex;gap:12px;padding:11px 13px;border-radius:13px}
.rrank{flex:none;width:26px;height:26px;border-radius:9px;background:var(--ink);color:#fff;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:12px}
.rdbody{flex:1;min-width:0}
.rdbody b{font-size:13.5px}
.rdbody small{display:block;font-size:11px;color:var(--muted);font-weight:600;margin:2px 0 5px}
.rdbody p{font-size:12px;color:var(--muted);line-height:1.5;max-height:38px;overflow:hidden}
.rfoot{display:flex;align-items:center;gap:8px;margin-top:12px;padding-top:10px;border-top:1px dashed var(--line2);color:var(--muted);font-size:12px}
.rfoot svg{width:14px;height:14px}
/* route map: deterministic branch tree that replaces the force-graph blob in chat */
.rmap{display:flex;flex-direction:column;gap:8px}
.rmbranch{border:1px solid var(--line);border-radius:12px;background:var(--surface2);padding:10px 12px;display:flex;flex-direction:column;gap:2px}
.rmbranch.hit{border:1.5px solid var(--ink);background:#eef6f0}
.rmhead{display:flex;align-items:center;gap:8px;margin-bottom:4px}
.rmdot{flex:none;width:10px;height:10px;border-radius:4px}
.rmpath{font-size:11.5px;font-weight:700;color:var(--muted);letter-spacing:.2px;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.rmbranch.hit .rmpath{color:var(--ink)}
.rmhit{flex:none;font-size:9.5px;font-weight:800;color:#fff;background:var(--ink);border-radius:999px;padding:2px 8px}
.rmlink{flex:none;display:inline-flex;align-items:center;gap:4px;font-size:9.5px;font-weight:800;color:#7b3fae;background:#f3ebfa;border-radius:999px;padding:2px 8px}
.rmlink svg{width:9px;height:9px}
.rmcar{flex:none;font-size:9.5px;font-weight:800;color:#7b3fae;background:#f3ebfa;border-radius:999px;padding:2px 8px}
.rmdoc{display:flex;align-items:center;gap:8px;padding:3px 0;font-size:12.5px}
.rmdoc b{min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.rmsim{flex:none;margin-left:auto;font-size:10.5px;font-weight:700;color:var(--muted);background:#fff;border:1px solid var(--line);border-radius:999px;padding:1px 7px}
.rmprev{font-size:11px;color:var(--muted);line-height:1.45;max-height:30px;overflow:hidden;margin:0 0 2px 34px}
/* in-card toggle: route map <-> full KB graph with the used nodes highlighted */
.rmtabs{display:flex;gap:4px;background:var(--surface2);border:1px solid var(--line);border-radius:999px;padding:3px;flex:none;width:fit-content;margin-bottom:10px}
.rmtab{border:0;background:transparent;border-radius:999px;padding:5px 13px;font-family:var(--ui);font-size:11.5px;font-weight:700;color:var(--muted);cursor:pointer;display:inline-flex;align-items:center;gap:6px;transition:background .25s,color .25s,box-shadow .25s}
.rmtab svg{width:12px;height:12px}
.rmtab:hover{color:var(--text)}
.rmtab.on{background:#fff;color:var(--ink);box-shadow:0 1px 2px rgba(43,38,32,.08)}
/* collapsible dropdown: the route map AND the KB graph both live inside; CLOSED by default */
#rm-body{display:none;animation:rise .35s var(--ease) both}
.rmdd{display:flex;align-items:center;gap:11px;width:100%;border:1px solid var(--line);background:var(--surface2);border-radius:12px;padding:10px 14px;cursor:pointer;font-family:var(--ui);text-align:left;transition:border-color .2s,background .2s,transform .25s var(--spring);margin:2px 0 12px}
.rmdd:hover{border-color:var(--ink2);background:#eef6f0;transform:translateX(2px)}
.rmdd.on{border-color:var(--ink2);background:#eef6f0}
.rmdd-ico{width:30px;height:30px;border-radius:9px;background:#eae4d7;display:flex;align-items:center;justify-content:center;flex:none}
.rmdd-ico svg{width:15px;height:15px}
.rmdd-t{flex:1;min-width:0}
.rmdd-t b{display:block;font-size:13px;color:var(--text)}
.rmdd-t small{display:block;font-size:11px;color:var(--muted);font-weight:600;margin-top:1px}
.rmdd .chev{flex:none;font-size:14px;color:var(--muted);transition:transform .35s var(--ease)}
.rmdd.on .chev{transform:rotate(90deg)}
#rm-graph{display:none}
.rmhint{font-size:12px;color:var(--muted);font-weight:600;padding:0 2px 8px}
#rm-graph .gpanel{border-top:0;padding-top:2px}
/* the KB graph canvas: the SAME look and interactions as the Designer builder tab */
#rmc{position:relative;height:470px;border-radius:12px;border:1px solid var(--line);overflow:hidden;background-color:#faf7f0;background-image:radial-gradient(circle,var(--line) 1px,transparent 1px);background-size:26px 26px;cursor:grab}
#rmc.panning{cursor:grabbing}
#rmc-inner{position:absolute;left:0;top:0;transform-origin:0 0}
#rmc-world{position:absolute;left:0;top:0}
#rmc-edges{position:absolute;inset:0;overflow:visible;pointer-events:none}
#rmc-ctrl{position:absolute;right:10px;bottom:10px;z-index:5;display:flex;align-items:center;gap:5px;background:#fff;border:1px solid var(--line2);border-radius:999px;padding:3px 7px;box-shadow:var(--sh);font-family:var(--ui)}
#rmc-ctrl button{border:none;background:transparent;border-radius:999px;width:22px;height:22px;font-size:13px;font-weight:800;color:var(--muted);cursor:pointer;line-height:1;padding:0}
#rmc-ctrl button:hover{color:var(--ink2);background:var(--surface2)}
#rmc-zoomval{font-size:10.5px;font-weight:800;color:var(--muted);min-width:34px;text-align:center;font-variant-numeric:tabular-nums}
#rmc-fit{position:absolute;right:10px;bottom:44px;z-index:5;border:1px solid var(--line2);background:#fff;border-radius:999px;padding:5px 12px;font-size:11px;font-weight:700;color:var(--muted);cursor:pointer;box-shadow:var(--sh);font-family:var(--ui);transition:all .2s}
#rmc-fit:hover{color:var(--ink2);border-color:var(--ink2);transform:translateY(-1px)}
#rmc-inner.anim{transition:transform .38s cubic-bezier(.2,.8,.2,1)}
/* builder-identical node cards + wires, scoped to the chat graph */
#rm-graph .cetree{fill:none;stroke:#cfc7b6;stroke-width:2.4}
#rm-graph .cedoc{fill:none;stroke:#e0d9c9;stroke-width:2}
#rm-graph .celink{fill:none;stroke:#8b5cf6;stroke-width:1.6;stroke-dasharray:5 5;opacity:.5}
#rm-graph .cerel{fill:none;stroke:#8b5cf6;stroke-width:1.8;stroke-dasharray:2 4;opacity:.55}
#rm-graph .cetree.ce-hi,#rm-graph .cedoc.ce-hi{stroke:var(--hyb) !important;stroke-width:3 !important;stroke-dasharray:none;opacity:1 !important}
#rm-graph .celink.ce-hi{stroke:#8b5cf6 !important;stroke-width:2.6 !important;stroke-dasharray:5 5;opacity:1 !important}
#rm-graph .cerel.ce-hi{stroke:#8b5cf6 !important;stroke-width:2.8 !important;stroke-dasharray:2 4;opacity:1 !important}
#rm-graph .ce-dim{stroke-opacity:.06}
#rm-graph .fnode{position:absolute;width:220px;border-radius:14px;background:#fff;border:1.5px solid var(--line2);box-shadow:var(--sh);cursor:grab;user-select:none;touch-action:none;will-change:left,top;animation:pop .3s var(--spring)}
#rm-graph .fnode:hover{border-color:var(--ink2)}
#rm-graph .fnode.cb-hi{border-color:var(--hyb);box-shadow:0 0 0 3px rgba(13,148,136,.16),0 0 14px rgba(13,148,136,.35)}
#rm-graph .fnode.dim{opacity:.13;filter:grayscale(.85) blur(1px)}
#rm-graph .fnhead{display:flex;align-items:center;gap:7px;padding:8px 10px;border-radius:12px 12px 0 0;color:#fff;font-weight:700;font-size:12.5px}
#rm-graph .fnhead svg{width:14px;height:14px;flex:none}
#rm-graph .fntitle{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:1;min-width:0}
#rm-graph .badge{margin-left:auto;background:rgba(255,255,255,.25);border-radius:999px;font-size:10.5px;padding:1px 8px;font-weight:800;flex:none;white-space:nowrap}
#rm-graph .fnbody{padding:7px 10px 9px}
#rm-graph .fnbody small{font-size:10.5px;color:var(--muted);font-weight:600;display:block;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}
#rm-graph .fnode.fdoc{background:#fffdf4;border-style:dashed}
#rm-graph .fnode.fdoc .fnhead{background:transparent;border-bottom:1px dashed var(--line2)}
#rm-graph .fnode.fdoc .badge{background:rgba(139,92,246,.14);color:#6d28d9}
#rm-graph .fdocchip{flex:none;font-size:8.5px;font-weight:800;letter-spacing:.1em;color:#fff;background:#8b5cf6;border-radius:999px;padding:2px 6px}
"""


def _used_ids(kb, res):
    """Node ids that GLOW in the chat KB graph = content the agent actually received,
    plus the route that got there, nothing more: the matched topic's own chain (the
    walked route), every routed doc, and - for docs pulled in via related links from
    OUTSIDE that chain - only their OWN topic. Ancestor-only hubs (e.g. Platform
    Landscape) and bridge topics with no routed doc stay blurred, and wires light up
    only between two glowing endpoints, so just the direct connections glow."""
    def chain(tid):
        out, seen = [], set()
        while tid and tid in kb["topics"] and tid not in seen:
            seen.add(tid)
            out.append(tid)
            tid = kb["topics"][tid].get("parent")
        return out
    used = list(chain(res["topic"])) if res.get("topic") else []
    on_route = set(used)
    for d in res["docs"]:
        tid = (kb["docs"].get(d["id"]) or {}).get("topic") or "t_general"
        if tid not in on_route:      # cascade context: own topic only, no ancestor walk
            used.append(tid)
        used.append(d["id"])
    seen, out = set(), []
    for x in used:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


# Designer-look canvas for the chat card: card nodes + bezier wires on a dotted grid,
# drag to pan, ctrl/cmd+scroll or the +/- pill to zoom, Fit view - the SAME look and
# interactions as the Builder tab, with the used nodes glowing and the rest blurred out.
_CANVAS_JS = """
window.omCanvas = function(cv, DATA){
  const NW = 220, NH = 64, MINZ = 0.3, MAXZ = 2.5;
  const inner = document.getElementById('rmc-inner');
  const world = document.getElementById('rmc-world');
  const eSvg = document.getElementById('rmc-edges');
  const zv = document.getElementById('rmc-zoomval');
  const panel = document.getElementById('gpanel');
  if (!cv || !inner || !world || !eSvg) return;
  const hl = new Set(DATA.highlight || []);
  const dimOthers = DATA.dimOthers !== false;
  const nodes = DATA.nodes || [];
  const idx = {};
  nodes.forEach(function(n){ idx[n.id] = n; });
  function escLabel(s){
    return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/\"/g, '&quot;');
  }
  /* ---- layout: a tidy tree - topics AND their docs hang off the parent topic,
     parents left / children right, exactly like the builder's semantics ---- */
  const kids = {};
  Object.keys(idx).forEach(function(k){ kids[k] = []; });
  (DATA.edges || []).forEach(function(e){
    if (e.k !== 'link' && e.k !== 'rel' && idx[e.s] && idx[e.t] && e.s !== e.t) kids[e.s].push(e.t);
  });
  Object.keys(kids).forEach(function(k){
    kids[k].sort(function(a, b){
      const da = idx[a].kind === 'doc' ? 1 : 0, db = idx[b].kind === 'doc' ? 1 : 0;
      return da - db || String(idx[a].label).localeCompare(String(idx[b].label));
    });
  });
  const placed = {};
  let cursor = 40;
  function place(id, d){
    if (placed[id]) return;
    placed[id] = 1;
    const n = idx[id];
    n.x = 36 + d * 292;
    const ks = (kids[id] || []).filter(function(k){ return !placed[k]; });
    if (!ks.length){ n.y = cursor; cursor += (n.kind === 'doc' ? 54 : 78); return; }
    ks.forEach(function(k){ place(k, d + 1); });
    n.y = (idx[ks[0]].y + idx[ks[ks.length - 1]].y) / 2;
  }
  nodes.forEach(function(n){ if (!placed[n.id]) place(n.id, 0); });
  let bw = 0, bh = 0;
  nodes.forEach(function(n){ bw = Math.max(bw, n.x + NW + 70); bh = Math.max(bh, n.y + NH + 70); });
  world.style.width = bw + 'px'; world.style.height = bh + 'px';
  eSvg.setAttribute('width', bw); eSvg.setAttribute('height', bh);
  /* ---- edges: bezier wires like the builder; doc cross-links stay dashed purple ---- */
  const E = [];
  (DATA.edges || []).forEach(function(e){
    if (!idx[e.s] || !idx[e.t] || e.s === e.t) return;
    const both = hl.size && hl.has(e.s) && hl.has(e.t);
    const p = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    p.setAttribute('class', (e.k === 'link' ? 'celink' : (e.k === 'rel' ? 'cerel' : (e.k === 'tree' ? 'cetree' : 'cedoc')))
      + (hl.size ? (both ? ' ce-hi' : (dimOthers ? ' ce-dim' : '')) : ''));
    E.push({s: e.s, t: e.t, k: e.k, el: p});
    eSvg.appendChild(p);
  });
  function drawE(){
    E.forEach(function(w){
      const a = idx[w.s], b = idx[w.t];
      if (w.k === 'link' || w.k === 'rel'){
        w.el.setAttribute('d', 'M' + (a.x + NW / 2) + ',' + (a.y + NH / 2) + ' L' + (b.x + NW / 2) + ',' + (b.y + NH / 2));
      } else {
        const x1 = a.x + NW, y1 = a.y + NH / 2, x2 = b.x, y2 = b.y + NH / 2, mx = (x1 + x2) / 2;
        w.el.setAttribute('d', 'M' + x1 + ',' + y1 + ' C' + mx + ',' + y1 + ' ' + mx + ',' + y2 + ' ' + x2 + ',' + y2);
      }
    });
  }
  function showNode(n){
    if (!panel) return;
    panel.innerHTML = '';
    const b = document.createElement('b'); b.textContent = n.label;
    const tag = document.createElement('span'); tag.className = 'gtag';
    tag.textContent = n.kind === 'topic' ? 'Topic' : 'Doc'; tag.style.background = n.col;
    const path = document.createElement('div'); path.className = 'gpath'; path.textContent = n.path || '';
    const info = document.createElement('div'); info.className = 'ginfo'; info.textContent = n.info || '';
    panel.appendChild(b); panel.appendChild(tag); panel.appendChild(path); panel.appendChild(info);
  }
  /* ---- nodes: builder-style cards (coloured header, badge, one-line body) ---- */
  nodes.forEach(function(n){
    const el = document.createElement('div');
    const used = hl.has(n.id);
    el.className = 'fnode' + (used ? ' cb-hi' : '') + (dimOthers && hl.size && !used ? ' dim' : '');
    el.style.left = n.x + 'px'; el.style.top = n.y + 'px';
    el.title = n.path || n.label;
    const ico = n.kind === 'topic' ? (DATA.topicIcon || '\u25A6') : (DATA.docIcon || '\u25AC');
    let card;
    if (n.kind === 'doc'){
      /* docs read as documents: paper card, dashed border + colour accent, no solid header */
      el.classList.add('fdoc');
      el.style.borderLeft = '3px solid ' + n.col;
      const dico = ico.split('#ffffff').join(n.col);
      card = '<div class="fnhead fdochead" style="color:' + n.col + '">' + dico +
        '<span class="fntitle">' + escLabel(n.label) + '</span>' +
        '<span class="fdocchip">DOC</span>' +
        '<span class="badge">' + escLabel(n.badge || '') + '</span></div>' +
        '<div class="fnbody"><small>' + escLabel(n.sub || '') + '</small></div>';
    } else {
      card = '<div class="fnhead" style="background:' + n.col + '">' + ico +
        '<span class="fntitle">' + escLabel(n.label) + '</span>' +
        '<span class="badge">' + escLabel(n.badge || '') + '</span></div>' +
        '<div class="fnbody"><small>' + escLabel(n.sub || '') + '</small></div>';
    }
    el.innerHTML = card;
    el.addEventListener('click', function(){ showNode(n); });
    el.addEventListener('pointerdown', function(ev){ startDrag(ev, n, el); });
    world.appendChild(el);
  });
  drawE();
  /* ---- zoom + pan (identical maths to the builder canvas) ---- */
  let zoom = 1, px = 0, py = 0;
  function applyZoom(){
    inner.style.transform = 'translate(' + (px | 0) + 'px,' + (py | 0) + 'px) scale(' + zoom + ')';
    cv.style.backgroundSize = (26 * zoom) + 'px ' + (26 * zoom) + 'px';
    cv.style.backgroundPosition = (px | 0) + 'px ' + (py | 0) + 'px';
    if (zv) zv.textContent = Math.round(zoom * 100) + '%';
  }
  function zoomAt(cxp, cyp, factor){
    const nz = Math.min(MAXZ, Math.max(MINZ, zoom * factor));
    if (nz === zoom) return;
    const r = cv.getBoundingClientRect();
    const ox = cxp - r.left, oy = cyp - r.top;
    const k = nz / zoom;
    px = ox - (ox - px) * k; py = oy - (oy - py) * k;
    zoom = nz; applyZoom();
  }
  cv.addEventListener('wheel', function(ev){
    ev.preventDefault();
    if (ev.ctrlKey || ev.metaKey){
      zoomAt(ev.clientX, ev.clientY, ev.deltaY < 0 ? 1.12 : 1 / 1.12);
    } else {
      px -= (ev.shiftKey ? ev.deltaY : ev.deltaX);
      py -= (ev.shiftKey ? 0 : ev.deltaY);
      applyZoom();
    }
  }, {passive: false});
  cv.addEventListener('pointerdown', function(ev){
    if (ev.button === 2) return;
    if (ev.target.closest && (ev.target.closest('.fnode') || ev.target.closest('#rmc-ctrl') || ev.target.closest('#rmc-fit'))) return;
    const sx = px, sy = py, mx = ev.clientX, my = ev.clientY;
    let moved = false;
    function mv(e){
      const dx = e.clientX - mx, dy = e.clientY - my;
      if (!moved && Math.abs(dx) + Math.abs(dy) > 4){ moved = true; cv.classList.add('panning'); }
      if (moved){ px = sx + dx; py = sy + dy; applyZoom(); }
    }
    function up(){
      window.removeEventListener('pointermove', mv); window.removeEventListener('pointerup', up);
      cv.classList.remove('panning');
    }
    window.addEventListener('pointermove', mv); window.addEventListener('pointerup', up);
    ev.preventDefault();
  });
  function startDrag(ev, n, el){
    if (ev.button !== 0) return;
    ev.preventDefault(); ev.stopPropagation();
    const r = world.getBoundingClientRect();
    const ox = (ev.clientX - r.left) / zoom - n.x, oy = (ev.clientY - r.top) / zoom - n.y;
    let moved = false;
    function mv(e){
      const nx = (e.clientX - r.left) / zoom - ox, ny = (e.clientY - r.top) / zoom - oy;
      if (!moved && Math.abs(nx - n.x) + Math.abs(ny - n.y) < 3) return;
      moved = true;
      n.x = Math.round(nx); n.y = Math.round(ny);
      el.style.left = n.x + 'px'; el.style.top = n.y + 'px';
      drawE();
    }
    function up(){ window.removeEventListener('pointermove', mv); window.removeEventListener('pointerup', up); }
    window.addEventListener('pointermove', mv); window.addEventListener('pointerup', up);
  }
  /* fit on the nodes that matter: the used set when there is one, the whole graph otherwise */
  let fb = null;
  const focusIds = (DATA.highlight || []).filter(function(id){ return idx[id]; });
  const tgt = (hl.size && focusIds.length) ? focusIds.map(function(id){ return idx[id]; }) : nodes;
  if (tgt.length){
    fb = {minX: 1e9, minY: 1e9, maxX: -1e9, maxY: -1e9};
    tgt.forEach(function(n){
      fb.minX = Math.min(fb.minX, n.x); fb.minY = Math.min(fb.minY, n.y);
      fb.maxX = Math.max(fb.maxX, n.x + NW); fb.maxY = Math.max(fb.maxY, n.y + NH);
    });
  }
  function fitView(){
    const r = cv.getBoundingClientRect();
    if (r.width < 60 || r.height < 60) return;
    const minX = fb ? fb.minX : 0, minY = fb ? fb.minY : 0;
    const fw = fb ? Math.max(1, fb.maxX - fb.minX) : bw, fh = fb ? Math.max(1, fb.maxY - fb.minY) : bh;
    const z = Math.min(MAXZ, Math.max(MINZ, Math.min((r.width - 56) / fw, (r.height - 56) / fh, 1.25)));
    inner.classList.add('anim');
    zoom = z;
    px = Math.round((r.width - fw * z) / 2 - minX * z);
    py = Math.round((r.height - fh * z) / 2 - minY * z);
    applyZoom();
    setTimeout(function(){ inner.classList.remove('anim'); }, 460);
  }
  function zoomBtn(f){
    const r = cv.getBoundingClientRect();
    inner.classList.add('anim');
    zoomAt(r.left + r.width / 2, r.top + r.height / 2, f);
    setTimeout(function(){ inner.classList.remove('anim'); }, 460);
  }
  const zin = document.getElementById('rmc-zin'), zout = document.getElementById('rmc-zout');
  if (zin) zin.addEventListener('click', function(){ zoomBtn(1.2); });
  if (zout) zout.addEventListener('click', function(){ zoomBtn(1 / 1.2); });
  const fitBtn = document.getElementById('rmc-fit');
  if (fitBtn) fitBtn.addEventListener('click', fitView);
  fitView();
  if (hl.size){
    for (let i = 0; i < (DATA.highlight || []).length; i++){
      if (idx[DATA.highlight[i]]){ showNode(idx[DATA.highlight[i]]); break; }
    }
  }
};
"""

_ROUT_TOGGLE_JS = """
(function(){
const DATA = __DATA__;
const dd = document.getElementById('rm-dd');
const body = document.getElementById('rm-body');
const map = document.getElementById('rm-map');
const graph = document.getElementById('rm-graph');
const bMap = document.getElementById('rmb-map');
const bGraph = document.getElementById('rmb-graph');
let open = false, mode = 'map', built = false;
function buildGraph(){
  if (built) return;
  built = true;
  try { window.omCanvas(document.getElementById('rmc'), DATA); }
  catch(e){ graph.innerHTML = '<p class="ghint">Graph could not be rendered.</p>'; }
}
function setOpen(o){
  open = o;
  body.style.display = o ? 'block' : 'none';
  dd.classList.toggle('on', o);
  if (o && mode === 'graph') buildGraph();
}
function setMode(m){
  mode = m;
  bMap.classList.toggle('on', m === 'map');
  bGraph.classList.toggle('on', m === 'graph');
  map.style.display = m === 'map' ? '' : 'none';
  graph.style.display = m === 'graph' ? 'block' : 'none';
  if (m === 'graph' && open) buildGraph();
}
dd.addEventListener('click', function(){ setOpen(!open); });
bMap.addEventListener('click', function(ev){ ev.stopPropagation(); setMode('map'); });
bGraph.addEventListener('click', function(ev){ ev.stopPropagation(); setMode('graph'); });
})();
"""


def routing_view(res, kb):
    """Everything the agent gets for one query, drawn as a ROUTE MAP: the walked topic
    path first (highlighted branch), then one branch per contributing linked topic with
    its routed docs. Deterministic tree - no force layout, nothing can overlap."""
    if res["mode"] == "topic":
        badge = f'<span class="rtag" style="background:var(--hyb)">{icon_svg("route", "#ffffff", 2)}Topic routing</span>'
        sub = f"topic match {res['score']:.2f} · walks the graph down from here"
    else:
        badge = f'<span class="rtag" style="background:var(--sem)">{icon_svg("search", "#ffffff", 2)}Semantic fallback</span>'
        sub = f"best doc match {res['score']:.2f}"

    # group the routed docs by the topic branch they came from; matched branch first
    hit_path = " › ".join(res["path"]) if res["mode"] == "topic" else None
    groups, order = {}, []
    for d in res["docs"]:
        key = d["path"] or "(no topic)"
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(d)
    order.sort(key=lambda k: (0 if (hit_path and k == hit_path) else 1,
                              -max(float(d["score"]) for d in groups[k])))

    branches = ""
    for key in order:
        docs = groups[key]
        hit = hit_path is not None and key == hit_path
        tid = kb["docs"].get(docs[0]["id"], {}).get("topic") or "t_general"
        col = topic_color(kb, tid)
        rows = "".join(
            f'<div class="rmdoc"><span class="rrank mono">{d["rank"]}</span>'
            f'<b>{esc(d["title"])}</b>'
            + ('<span class="rmcar">from earlier turn</span>' if d.get("carried") else '') +
            f'<span class="rmsim">similarity {esc(str(d["score"]))} · {int(d["chars"])} chars</span></div>'
            f'<div class="rmprev">{esc(d["preview"])}&hellip;</div>'
            for d in docs)
        if hit:
            tag = '<span class="rmhit">matched branch</span>'
        elif hit_path:
            tag = f'<span class="rmlink">{icon_svg("link", "#7b3fae", 2)}via linked topic</span>'
        else:
            tag = ""
        branches += (f'<div class="rmbranch{" hit" if hit else ""}">'
                     f'<div class="rmhead"><span class="rmdot" style="background:{col}"></span>'
                     f'<span class="rmpath">{esc(key)}</span>{tag}</div>{rows}</div>')
    if not branches:
        branches = '<p class="ghint">No docs matched — upload more knowledge files.</p>'

    # Collapsible context card: the route map AND the KB graph live inside a dropdown
    # that is CLOSED by default (click to expand). The KB graph tab reuses the SAME
    # canvas as the Designer builder tab - card nodes, bezier wires, dotted grid, drag
    # to pan, ctrl+scroll or +/- to zoom, Fit view - with the nodes this query hands
    # the agent glowing and every other node blurred out. Built lazily on first reveal
    # (a canvas inside display:none has no measurable box).
    g_nodes, g_edges = graph_data(kb)
    gdata = {"nodes": g_nodes, "edges": g_edges, "highlight": _used_ids(kb, res),
             "dimOthers": True,
             "topicIcon": icon_svg("folder-tree", "#ffffff", 2),
             "docIcon": icon_svg("file-text", "#ffffff", 2)}
    payload = _j.dumps(gdata).replace("</", "<\\/")
    script = _CANVAS_JS + _ROUT_TOGGLE_JS.replace("__DATA__", payload)
    n_routed = len(res["docs"])
    body = (f'<div class="rpanel surf"><div class="rhead">{badge}'
            f'<div class="rt"><b>Context given to the agent</b><small>{esc(sub)}</small></div></div>'
            f'<button id="rm-dd" class="rmdd" type="button">'
            f'<span class="rmdd-ico">{icon_svg("share-2", "#1e5f4e", 2)}</span>'
            f'<span class="rmdd-t"><b>Route map &amp; KB graph</b>'
            f'<small>{len(order)} branches &middot; {n_routed} docs routed &middot; click to expand</small></span>'
            f'<span class="chev">&#9656;</span></button>'
            f'<div id="rm-body">'
            f'<div class="rmtabs"><button id="rmb-map" class="rmtab on" type="button">{icon_svg("route", "currentColor", 2)}Route map</button>'
            f'<button id="rmb-graph" class="rmtab" type="button">{icon_svg("share-2", "currentColor", 2)}KB graph</button></div>'
            f'<div class="rmap" id="rm-map">{branches}</div>'
            f'<div id="rm-graph"><div class="rmhint">Full KB graph &middot; glowing nodes are what this query hands the agent &middot; the rest is blurred out &middot; drag to pan &middot; ctrl+scroll or &plusmn; to zoom &middot; click a node to inspect, drag it to rearrange.</div>'
            f'<div id="rmc"><div id="rmc-inner"><div id="rmc-world"><svg id="rmc-edges"></svg></div></div>'
            f'<button id="rmc-fit" type="button">Fit view</button>'
            f'<div id="rmc-ctrl"><button id="rmc-zout" type="button">&minus;</button><span id="rmc-zoomval">100%</span><button id="rmc-zin" type="button">+</button></div></div>'
            f'<div class="gpanel" id="gpanel"><div class="ghint">Click any node to inspect it.</div></div></div>'
            f'</div>'
            f'<div class="rfoot">{icon_svg("bot", "#7c7263", 2)}<span>These {n_routed} docs are pasted into the system prompt, cited as [Doc 1], [Doc 2]…</span></div></div>')
    render(body, height=220, css=_ROUT_CSS, script=script, alt="Routing context")


# --------------------------------------------------------------------------- empty / error
_EC_CSS = """
.ecard{display:flex;align-items:center;gap:16px;padding:22px 24px}
.eico{width:46px;height:46px;border-radius:14px;display:flex;align-items:center;justify-content:center;flex:none}
.eico svg{width:22px;height:22px}
.ecard b{display:block;font-size:15px;margin-bottom:3px}
.ecard small{color:var(--muted);font-size:12.5px;font-weight:550}
"""


def empty_card(title, hint="", icon="upload", col="#1e5f4e"):
    body = (f'<div class="ecard surf tilt"><span class="eico" style="background:{col}14">{icon_svg(icon, col, 2)}</span>'
            f'<div><b>{esc(title)}</b><small>{esc(hint)}</small></div></div>')
    render(body, height=118, css=_EC_CSS)


def error_card(title, err=""):
    body = (f'<div class="ecard surf"><span class="eico" style="background:#fdeaea">{icon_svg("x", "#c02a30", 2)}</span>'
            f'<div><b>{esc(title)}</b><small>{esc(str(err)[:300])}</small></div></div>')
    render(body, height=118, css=_EC_CSS)


# --------------------------------------------------------------------------- routing lab
_LAB_CSS = _TOP_CSS + """
.labwrap{display:flex;flex-direction:column;gap:12px}
.hint{color:var(--muted);font-size:12.5px;padding:6px 2px;font-weight:600}
.rtag{display:inline-flex;align-items:center;gap:6px;color:#fff;font-size:11.5px;font-weight:700;border-radius:999px;padding:5px 12px}
.rtag svg{width:13px;height:13px}
.rhead{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:2px}
.rt{display:flex;flex-direction:column;gap:1px;min-width:0}
.rt b{font-size:14.5px;overflow-wrap:anywhere}
.rt small{font-size:11.5px;color:var(--muted);font-weight:600}
.whygrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:9px}
.whycell{background:var(--surface2);border:1px solid var(--line);border-radius:13px;padding:11px 13px;animation:rise .5s var(--ease) both}
.whycell small{display:block;font-size:9.5px;font-weight:800;letter-spacing:.07em;color:var(--muted)}
.whycell b{display:block;font-size:17px;letter-spacing:-.02em;margin-top:2px}
.whycell em{display:block;font-style:normal;font-size:10.5px;color:var(--muted);font-weight:600;margin-top:3px;line-height:1.45}
.cands{display:flex;flex-direction:column;gap:7px}
.cand{display:grid;grid-template-columns:12px 1fr 120px;gap:10px;align-items:center;padding:9px 12px;border-radius:12px;background:#fff;border:1px solid var(--line);animation:rise .5s var(--ease) both}
.cand.win{border-color:var(--ink);background:#eef6f0;box-shadow:0 0 0 3px rgba(30,95,78,.08)}
.cdot{width:10px;height:10px;border-radius:4px;flex:none}
.candtxt{min-width:0}
.candpath{font-size:12.5px;font-weight:650;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.candsub{font-size:10.5px;color:var(--muted);font-weight:600;margin-top:1px}
.btrack{height:8px;border-radius:999px;background:var(--surface2);border:1px solid var(--line);overflow:hidden;margin-top:4px}
.bfill{display:block;height:100%;border-radius:999px;background:linear-gradient(90deg,var(--ink2),var(--hyb));transform-origin:0 50%;animation:fillbar .9s var(--ease) both}
.candval{text-align:right;font-size:12px;font-weight:700;font-variant-numeric:tabular-nums;line-height:1.5}
.candval small{display:block;font-size:9px;font-weight:800;color:var(--muted);letter-spacing:.05em}
"""


def lab_view(query, expl, kb):
    """Routing lab result: the winning branch, the blend arithmetic that picked it and the
    runner-up branches it beat - the routing decision only, no LLM answer."""
    res = expl["result"]
    cands = expl.get("candidates") or []
    win = expl.get("winner")
    if res["mode"] == "topic":
        badge = f'<span class="rtag" style="background:var(--hyb)">{icon_svg("route", "#ffffff", 2)}Topic routing</span>'
        path = " \u203a ".join(res.get("path") or [])
    else:
        badge = f'<span class="rtag" style="background:var(--sem)">{icon_svg("search", "#ffffff", 2)}Semantic fallback</span>'
        path = "no branch cleared the similarity floor - nearest docs from anywhere"
    why = ""
    if win:
        runner = expl.get("runner") or {}
        if expl.get("specificity"):
            note = "won the near-tie on specificity - the deepest branch"
        elif runner:
            note = f"beat the runner-up by {win['blend'] - runner.get('blend', win['blend']):.3f}"
        else:
            note = "the only branch with documents in scope"
        why = (f'<div class="whygrid" style="margin-bottom:2px">'
               f'<div class="whycell" style="animation-delay:.05s"><small>TOPIC SIMILARITY &times; 0.45</small><b class="mono">{win["topic_score"]:.3f}</b><em>name + description vs the question</em></div>'
               f'<div class="whycell" style="animation-delay:.13s"><small>BEST DOCUMENT &times; 0.55</small><b class="mono">{win["doc_score"]:.3f}</b><em>strongest document under the branch</em></div>'
               f'<div class="whycell" style="animation-delay:.21s"><small>WINNING BLEND</small><b class="mono">{win["blend"]:.3f}</b><em>{esc(note)}</em></div>'
               f'<div class="whycell" style="animation-delay:.29s"><small>DOCS THE AGENT GETS</small><b class="mono">{len(res.get("docs") or [])}</b><em>everything under the branch, capped by the sidebar limit</em></div></div>')
    top = max((c["blend"] for c in cands), default=1.0) or 1.0
    rows = ""
    for i, c in enumerate(cands[:5]):
        is_win = res.get("topic") == c["id"]
        pct = max(6, min(100, round(100 * c["blend"] / top)))
        name = esc(" \u203a ".join(topic_path_names(kb, c["id"])) or c["id"])
        sub = f"topic {c['topic_score']:.3f} \u00b7 best doc {c['doc_score']:.3f} \u00b7 {c['docs']} docs in scope"
        tag = "WINNER" if is_win else f"level {c['depth']}"
        # precomputed: a \u escape INSIDE f-string braces is a SyntaxError before Python 3.12,
        # and the app runtime is older than the scratch session that compiled clean
        prefix = "\u25b8 " if is_win else ""
        rows += (f'<div class="cand{" win" if is_win else ""}" style="animation-delay:{.08 + i * .07:.2f}s">'
                 f'<span class="cdot" style="background:{topic_color(kb, c["id"])}"></span>'
                 f'<div class="candtxt"><div class="candpath">{prefix}{name}</div>'
                 f'<div class="candsub">{esc(sub)}</div>'
                 f'<div class="btrack"><span class="bfill" style="width:{pct}%"></span></div></div>'
                 f'<div class="candval mono">{c["blend"]:.3f}<small>{esc(tag)}</small></div></div>')
    rows = rows or '<p class="hint">No candidate branches - attach documents to topics first.</p>'
    body = (f'<div class="labwrap surf" style="padding:16px 18px">'
            f'<div class="rhead">{badge}<div class="rt"><b>{esc(query)}</b><small>{esc(path)}</small></div></div>'
            f'{why}'
            f'<div class="cands" style="margin-top:2px">{rows}</div></div>')
    render(body, height=480, css=_LAB_CSS, alt="Routing trace")


# --------------------------------------------------------------------------- health scan
_HEALTH_CSS = _TOP_CSS + """
.hwrap{display:flex;flex-direction:column;gap:12px}
.hgrid{display:grid;grid-template-columns:172px 1fr;gap:16px;align-items:center;padding:16px 18px}
@media(max-width:640px){.hgrid{grid-template-columns:1fr;justify-items:center}}
.ring{position:relative;width:172px;height:172px;flex:none}
.ring svg{width:100%;height:100%;transform:rotate(-90deg)}
.ring circle{fill:none;stroke-width:13;stroke-linecap:round}
.ring .rtrack{stroke:var(--surface2)}
.ring .rprog{stroke:url(#hgrad);stroke-dasharray:339.3;stroke-dashoffset:339.3;animation:ringin 1.2s var(--ease) .2s both}
@keyframes ringin{to{stroke-dashoffset:__OFF__}}
.rlabel{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:1px}
.rlabel b{font-size:34px;letter-spacing:-.03em}
.rlabel small{font-size:10px;font-weight:800;letter-spacing:.06em;color:var(--muted)}
.hmeta{display:flex;flex-direction:column;gap:8px;min-width:0}
.hgrade{font-size:21px;letter-spacing:-.02em;display:flex;align-items:center;gap:9px}
.hgrade svg{width:19px;height:19px;flex:none}
.hsub{font-size:12.5px;color:var(--muted);font-weight:600;line-height:1.65}
.checks{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:9px}
.chk{display:flex;gap:9px;align-items:flex-start;padding:10px 12px;border-radius:12px;background:#fff;border:1px solid var(--line);animation:rise .5s var(--ease) both}
.chk.ok{border-color:#d6e6dc}
.chk-ico{width:26px;height:26px;border-radius:9px;display:flex;align-items:center;justify-content:center;flex:none}
.chk-ico svg{width:13px;height:13px}
.chk b{font-size:12.5px;display:block}
.chk small{font-size:10.5px;color:var(--muted);font-weight:600;line-height:1.45;display:block;margin-top:2px}
.issues{display:flex;flex-direction:column;gap:9px}
.issue{display:flex;gap:12px;padding:13px 15px;border-radius:13px;background:#fff;border:1px solid var(--line);border-left-width:4px;animation:rise .5s var(--ease) both}
.issue.bad{border-left-color:#d64550}
.issue.warn{border-left-color:#d97706}
.issue.info{border-left-color:#9d5bd2}
.issue-ico{width:32px;height:32px;border-radius:10px;display:flex;align-items:center;justify-content:center;flex:none}
.issue-ico svg{width:15px;height:15px}
.issue-body{min-width:0}
.issue b{font-size:13.5px}
.issue small{display:block;font-size:11.5px;color:var(--muted);font-weight:600;margin-top:2px;line-height:1.5}
.ilist{display:flex;flex-wrap:wrap;gap:5px;margin-top:8px}
.ichip{font-size:10.5px;font-weight:650;color:var(--muted);background:var(--surface2);border:1px solid var(--line);border-radius:999px;padding:3px 9px;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
"""

_SEV_META = {"bad": ("#d64550", "#fdeaea"), "warn": ("#d97706", "#fdf3e3"), "info": ("#9d5bd2", "#f3ebfa")}


def health_view(report):
    """The Health tab: an animated score ring + grade, a checklist grid (one card per
    scan check) and severity-coded issue cards. Pure presentation of scan_kb output."""
    score = int(report.get("score") or 0)
    counts = report.get("counts") or {}
    checks = report.get("checks") or []
    issues = report.get("issues") or []
    if score >= 90:
        grade, gcol, gico = "Excellent shape", "#1e5f4e", "sparkles"
    elif score >= 70:
        grade, gcol, gico = "Healthy, minor cleanup", "#0d9488", "check"
    else:
        grade, gcol, gico = "Needs attention", "#d97706", "bell"
    n_bad = len([i for i in issues if i["sev"] == "bad"])
    n_warn = len([i for i in issues if i["sev"] == "warn"])
    n_info = len([i for i in issues if i["sev"] == "info"])
    if not n_bad:
        extra = "nothing is broken - " + (f"{n_warn} warning(s) to consider" if n_warn
                                           else "the graph is fully consistent")
    else:
        extra = ""
    off = 339.3 * (1 - score / 100)
    css = _HEALTH_CSS.replace("__OFF__", f"{off:.1f}")
    chks = ""
    for i, c in enumerate(checks):
        col = "#1e5f4e" if c.get("ok") else "#d64550"
        chks += (f'<div class="chk{" ok" if c.get("ok") else ""}" style="animation-delay:{.05 + i * .04:.2f}s">'
                 f'<span class="chk-ico" style="background:{col}1a">{icon_svg("check" if c.get("ok") else "x", col, 2.4)}</span>'
                 f'<div><b>{esc(c.get("label") or "")}</b><small>{esc(c.get("detail") or "")}</small></div></div>')
    cards = ""
    for i, iss in enumerate(issues):
        col, bg = _SEV_META.get(iss.get("sev"), _SEV_META["warn"])
        chips = "".join(f'<span class="ichip" title="{esc(it)}">{esc(it)}</span>'
                        for it in (iss.get("items") or [])[:10])
        cards += (f'<div class="issue {esc(iss.get("sev") or "warn")}" style="animation-delay:{.1 + i * .08:.2f}s">'
                  f'<span class="issue-ico" style="background:{bg}">{icon_svg(iss.get("icon") or "bell", col, 2)}</span>'
                  f'<div class="issue-body"><b>{esc(iss.get("title") or "")}</b>'
                  f'<small>{esc(iss.get("detail") or "")}</small>'
                  f'<div class="ilist">{chips}</div></div></div>')
    body = (f'<div class="hwrap">'
            f'<div class="hgrid surf"><div class="ring">'
            f'<svg viewBox="0 0 120 120"><defs><linearGradient id="hgrad" x1="0" y1="0" x2="1" y2="1">'
            f'<stop offset="0%" stop-color="#0d9488"/><stop offset="100%" stop-color="#9d5bd2"/></linearGradient></defs>'
            f'<circle class="rtrack" cx="60" cy="60" r="54"/><circle class="rprog" cx="60" cy="60" r="54"/></svg>'
            f'<div class="rlabel"><b class="mono"><span data-count="{score}" data-dur="1100" data-delay="250">0</span></b><small>HEALTH SCORE</small></div></div>'
            f'<div class="hmeta"><div class="hgrade" style="color:{gcol}">{icon_svg(gico, gcol, 2)}{esc(grade)}</div>'
            f'<div class="hsub">{n_bad} problem(s) &middot; {n_warn} warning(s) &middot; {n_info} note(s) across '
            f'{int(counts.get("topics") or 0)} topics, {int(counts.get("docs") or 0)} documents and '
            f'{int(counts.get("groups") or 0)} groups.{esc(chr(10) + extra if extra else "")}'
            f'<br>Fix issues in the Designer tab, then run the checkup again.</div></div></div>'
            f'<div class="checks">{chks}</div>'
            + (f'<div class="issues">{cards}</div>' if cards else "")
            + '</div>')
    render(body, height=560, css=css, alt="Knowledge base health report")
