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

_GRAPH_JS = """
(function(){
const DATA = __DATA__;
const H = DATA.height || 560;
const svg = document.getElementById('gsvg');
const panel = document.getElementById('gpanel');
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
                      "info": (t.get("desc") or "Topic hub") + f" · {n_docs} direct docs"})
        if t.get("parent"):
            edges.append({"s": t["parent"], "t": t["id"], "k": "tree"})
    for d in kb["docs"].values():
        tid = d.get("topic") or "t_general"
        nodes.append({"id": d["id"], "label": d["title"], "kind": "doc", "col": topic_color(kb, tid),
                      "path": " › ".join(topic_path_names(kb, tid)),
                      "info": f"{int(d.get('chars') or 0)} chars · from {d.get('source') or ''}"})
        edges.append({"s": tid, "t": d["id"], "k": "doc"})
        for l in (d.get("links") or []):
            lid = title_map.get(str(l).strip().lower())
            if lid and lid != d["id"]:
                edges.append({"s": d["id"], "t": lid, "k": "link"})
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

    body = (f'<div class="rpanel surf"><div class="rhead">{badge}'
            f'<div class="rt"><b>Context given to the agent</b><small>{esc(sub)}</small></div></div>'
            f'<div class="rmap">{branches}</div>'
            f'<div class="rfoot">{icon_svg("bot", "#7c7263", 2)}<span>These {len(res["docs"])} docs are pasted into the system prompt, cited as [Doc 1], [Doc 2]…</span></div></div>')
    render(body, height=320, css=_ROUT_CSS)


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
