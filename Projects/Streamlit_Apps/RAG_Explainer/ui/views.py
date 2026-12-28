"""Animated components (light theme). Each function builds HTML + CSS + JS and renders it with
streamlit.components.v1.html (through ui.theme.render). No business logic lives here:
everything is computed in app.py / rag/ and passed in as plain data. Icons are inline SVG (Lucide)."""
import html as H
import json

import numpy as np

from .icons import icon
from .theme import render

# (css colour, ink colour for text on white) per retrieval family
MODE = {
    "Keyword": ("var(--kw)", "var(--kw-ink)", "text-search"),
    "Semantic": ("var(--sem)", "var(--sem-ink)", "brain-circuit"),
    "Hybrid": ("var(--hyb)", "var(--hyb-ink)", "git-merge"),
}


def _json(obj) -> str:
    """JSON that is safe to embed inside a <script> tag."""
    return json.dumps(obj).replace("</", "<\\/")


def chunk_color(i: int, n: int) -> str:
    """Stable per-chunk hue, reused by the timeline, the embedding map and the rank chart."""
    return f"hsl({int(190 + 170 * (i / max(n - 1, 1))) % 360} 68% 46%)"


# =============================================================================== top bar
def topbar():
    css = """
    .bar{ position:relative; display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:16px 24px; padding:22px 26px; min-height:128px; overflow:hidden; border-radius:20px; }
    canvas{ position:absolute; inset:0; width:100%; height:100%; opacity:.9;
      -webkit-mask-image:linear-gradient(90deg,transparent 30%,#000 80%); mask-image:linear-gradient(90deg,transparent 30%,#000 80%); }
    .brand{ position:relative; z-index:2; display:flex; gap:18px; align-items:center; min-width:0; }
    .mark{ flex:none; width:58px; height:58px; border-radius:17px; background:var(--ink); color:#fff; display:grid; place-items:center;
      box-shadow:0 14px 26px -10px rgba(29,42,109,.65); animation:pulse 3.2s ease-out infinite, pop .7s var(--spring) both; transition:transform .5s var(--spring); }
    .mark:hover{ transform:rotate(-8deg) scale(1.08); }
    .mark svg{ stroke-dasharray:90; stroke-dashoffset:90; animation:draw 1.5s .25s ease forwards; }
    h1{ font-size:clamp(26px,3.3vw,38px); font-weight:800; line-height:1.05; letter-spacing:-.035em; display:flex; flex-wrap:wrap; gap:0 .26em; }
    .w{ display:inline-flex; }
    .l{ display:inline-block; opacity:0; transform:translateY(28px) rotate(6deg); animation:letter .7s var(--spring) forwards; color:var(--text); transition:color .25s, transform .3s var(--spring); }
    .l:hover{ color:var(--hyb); transform:translateY(-6px) scale(1.14); }
    @keyframes letter{ to{ opacity:1; transform:none } }
    .sub{ margin-top:9px; font-size:clamp(13px,1.6vw,16px); color:var(--muted); font-weight:500; min-height:1.5em; }
    .typed{ color:var(--hyb-ink); font-weight:700; }
    .caret{ display:inline-block; width:2px; height:1.05em; background:var(--hyb); margin-left:3px; vertical-align:-3px; animation:blink 1s steps(1) infinite; }
    @keyframes blink{ 50%{ opacity:0 } }
    .legend{ position:relative; z-index:2; display:flex; gap:10px; flex-wrap:wrap; justify-content:flex-end; }
    .m{ display:flex; align-items:center; gap:10px; padding:9px 14px 9px 10px; border-radius:14px; background:#fff; border:1px solid var(--line); box-shadow:var(--sh);
      animation:rise .6s var(--ease) backwards, float 5s ease-in-out infinite; transition:border-color .25s, box-shadow .25s; }
    .m:hover{ border-color:var(--c); box-shadow:0 12px 22px -12px var(--c); }
    .m .i{ width:32px; height:32px; border-radius:10px; display:grid; place-items:center; background:color-mix(in srgb, var(--c) 13%, #fff); color:var(--ci); transition:transform .4s var(--spring); }
    .m:hover .i{ transform:rotate(-10deg) scale(1.12); }
    .m b{ font-size:13px; display:block; line-height:1.2; } .m small{ font-size:11px; color:var(--muted); font-weight:500; }
    @media(max-width:940px){ .m small{ display:none } .m{ padding:8px 13px 8px 9px } .legend{ gap:8px } }
    @media(max-width:620px){ .legend{ justify-content:flex-start } .mark{ width:48px; height:48px; border-radius:14px } }
    """
    words = ["RAG", "Explainer"]
    h1 = "".join(
        '<span class="w">' + "".join(
            f'<span class="l" style="animation-delay:{(wi * 4 + li) * 55 + 120}ms">{c}</span>' for li, c in enumerate(w)
        ) + "</span>" for wi, w in enumerate(words)
    )
    items = [("Keyword", "BM25", "Exact words", 0), ("Semantic", "Cosine", "Similar meaning", 1), ("Hybrid", "RRF", "Fused ranking", 2)]
    legend = "".join(
        f'<div class="m" style="--c:{MODE[f][0]};--ci:{MODE[f][1]};animation-delay:{.5 + k * .12}s,{k * .5}s">'
        f'<span class="i">{icon(MODE[f][2], 17)}</span><span><b>{name}</b><small>{sub}</small></span></div>'
        for f, name, sub, k in items
    )
    body = f"""
    <div class="bar surf">
      <canvas id="net"></canvas>
      <div class="brand">
        <div class="mark">{icon("scan-search", 28, stroke=1.8)}</div>
        <div><h1>{h1}</h1><div class="sub"><span class="typed" id="typed"></span><span class="caret"></span></div></div>
      </div>
      <div class="legend">{legend}</div>
    </div>"""
    js = r"""
    const cv = $('#net'), cx = cv.getContext('2d'), DPR = Math.min(devicePixelRatio||1, 2);
    let W, H, mouse = {x:-9999, y:-9999}, nodes = [];
    const COL = ['106,86,240','12,155,138','224,138,0'];
    function size(){ const r = cv.getBoundingClientRect(); W = cv.width = r.width*DPR; H = cv.height = r.height*DPR;
      const n = Math.round(r.width/20); nodes = Array.from({length:n}, () => ({x:Math.random()*W, y:Math.random()*H,
        vx:(Math.random()-.5)*.45*DPR, vy:(Math.random()-.5)*.45*DPR, c:COL[(Math.random()*3)|0], r:(1.2+Math.random()*1.8)*DPR})); }
    size(); addEventListener('resize', size);
    cv.parentElement.addEventListener('pointermove', e => { const r = cv.getBoundingClientRect(); mouse.x=(e.clientX-r.left)*DPR; mouse.y=(e.clientY-r.top)*DPR; });
    cv.parentElement.addEventListener('pointerleave', () => { mouse.x = mouse.y = -9999; });
    const LINK = 120*DPR, REACH = 170*DPR;
    function frame(){
      cx.clearRect(0,0,W,H);
      for (const a of nodes){ a.x += a.vx; a.y += a.vy; if(a.x<0||a.x>W) a.vx*=-1; if(a.y<0||a.y>H) a.vy*=-1;
        const dx = mouse.x-a.x, dy = mouse.y-a.y; if (Math.hypot(dx,dy) < REACH){ a.x += dx*.012; a.y += dy*.012; } }
      for (let i=0;i<nodes.length;i++){ const a = nodes[i];
        for (let j=i+1;j<nodes.length;j++){ const b = nodes[j], d = Math.hypot(a.x-b.x, a.y-b.y);
          if (d < LINK){ cx.strokeStyle = `rgba(${a.c},${(1-d/LINK)*.42})`; cx.lineWidth = DPR*.9; cx.beginPath(); cx.moveTo(a.x,a.y); cx.lineTo(b.x,b.y); cx.stroke(); } }
        const dm = Math.hypot(a.x-mouse.x, a.y-mouse.y);
        if (dm < REACH){ cx.strokeStyle = `rgba(29,42,109,${(1-dm/REACH)*.5})`; cx.beginPath(); cx.moveTo(a.x,a.y); cx.lineTo(mouse.x,mouse.y); cx.stroke(); }
        cx.fillStyle = `rgba(${a.c},.85)`; cx.beginPath(); cx.arc(a.x,a.y,a.r,0,7); cx.fill(); }
      requestAnimationFrame(frame);
    }
    if (!REDUCED) frame();

    /* rotating typewriter: the four verbs of retrieval */
    const phrases = ['Split the document into chunks.', 'Turn every chunk into a vector.', 'Score by keywords or by meaning.', 'Fuse both rankings with RRF.'];
    const el = $('#typed'); let p = 0, c = 0, del = false;
    (function tick(){
      const s = phrases[p];
      if (REDUCED){ el.textContent = s; return; }
      el.textContent = s.slice(0, c);
      if(!del && c === s.length){ del = true; return setTimeout(tick, 1600); }
      if(del && c === 0){ del = false; p = (p+1)%phrases.length; }
      c += del ? -1 : 1; setTimeout(tick, del ? 20 : 42);
    })();
    """
    render(body, height=150, css=css, script=js)


# =============================================================================== pipeline stepper
def pipeline(chars, n_chunks, dims, backend, mode, top_k):
    fam = mode.split()[0]
    steps = [
        ("Document", chars, ("characters", "chars"), "file-text", "var(--ink)", "var(--ink)"),
        ("Chunks", n_chunks, ("pieces", "pieces"), "scissors", "var(--ink)", "var(--ink)"),
        ("Embeddings", dims, ("dimensions", "dims"), "network", "var(--ink)", "var(--ink)"),
        ("Retrieve", top_k, (f"top results, {fam.lower()}", "top-k"), "scan-search", MODE[fam][0], MODE[fam][1]),
    ]
    css = """
    .row{ display:flex; align-items:center; padding:14px 14px; border-radius:18px; }
    .us{ display:none }
    @media(max-width:940px){ .ul{ display:none } .us{ display:inline } .lk{ width:16px !important } .vl{ font-size:20px } }
    @media(max-width:760px){ .us{ display:none } .ic{ width:38px; height:38px } .st{ gap:9px } }
    @media(max-width:700px){ .row{ flex-wrap:wrap; gap:10px 0 } .st{ flex:1 1 45% } .lk{ display:none } .us{ display:inline } }
    .st{ display:flex; align-items:center; gap:12px; flex:1 1 0; min-width:0; padding:4px 8px; border-radius:14px; animation:rise .65s var(--ease) backwards; cursor:default; transition:background .25s; }
    .st:hover{ background:var(--surface2); }
    .ic{ flex:none; width:44px; height:44px; border-radius:13px; display:grid; place-items:center; color:var(--ci);
      background:color-mix(in srgb, var(--c) 11%, #fff); border:1px solid color-mix(in srgb, var(--c) 28%, #fff); transition:transform .5s var(--spring); }
    .st:hover .ic{ transform:rotate(-8deg) scale(1.12); }
    .ic svg{ stroke-dasharray:90; stroke-dashoffset:90; animation:draw 1.3s ease forwards; animation-delay:inherit; }
    .lb{ font-size:12px; font-weight:600; color:var(--muted); }
    .vl{ font-size:22px; font-weight:800; letter-spacing:-.03em; line-height:1.15; color:var(--ci); }
    .vl small{ font-size:12px; font-weight:600; color:var(--muted); letter-spacing:0; margin-left:6px; }
    .lk{ flex:none; width:clamp(26px,5vw,64px); height:2px; position:relative;
      background:repeating-linear-gradient(90deg, var(--line2) 0 6px, transparent 6px 12px); background-size:12px 2px; animation:march .9s linear infinite; }
    @keyframes march{ to{ background-position:12px 0 } }
    .lk::after{ content:""; position:absolute; top:-3px; left:0; width:8px; height:8px; border-radius:50%; background:var(--ink2); box-shadow:0 0 0 4px rgba(43,58,143,.15);
      animation:packet 1.9s var(--ease) infinite; animation-delay:var(--pd); }
    @keyframes packet{ 0%{ left:0; opacity:0 } 15%{ opacity:1 } 85%{ opacity:1 } 100%{ left:calc(100% - 8px); opacity:0 } }
    """
    parts = []
    for i, (t, n, u, ic, c, ci) in enumerate(steps):
        parts.append(
            f'<div class="st" style="--c:{c};--ci:{ci};animation-delay:{i * 110}ms"><div class="ic" style="animation-delay:{i * 150}ms">{icon(ic, 22, stroke=1.9)}</div>'
            f'<div><div class="lb">{t}</div><div class="vl mono"><span data-count="{n}" data-delay="{i * 160}">0</span><small><span class="ul">{H.escape(u[0])}</span><span class="us">{H.escape(u[1])}</span></small></div></div></div>'
        )
        if i < len(steps) - 1:
            parts.append(f'<div class="lk" style="--pd:{i * .45}s"></div>')
    render(f'<div class="row surf">{"".join(parts)}</div>', height=96, css=css)


# =============================================================================== chunks (list + reader)
def chunks_view(chunks, overlaps, total_len, chunk_size):
    """chunks: list of dicts (id,start,end,text). overlaps[i] = number of leading chars carried over from chunk i-1."""
    n = len(chunks)
    data = {
        "n": n, "size": chunk_size,
        "c": [{"id": c["id"], "s": c["start"], "e": c["end"], "t": c["text"], "p": overlaps[i],
               "x": overlaps[i + 1] if i + 1 < n else 0} for i, c in enumerate(chunks)],
    }
    avg = int(np.mean([len(c["text"]) for c in chunks]))
    css = """
    .top{ display:flex; gap:12px; align-items:center; margin-bottom:12px; flex-wrap:wrap; }
    .search{ flex:1 1 240px; min-width:200px; position:relative; }
    .search input{ width:100%; padding:11px 14px 11px 40px; border-radius:12px; border:1px solid var(--line2); background:#fff; color:var(--text);
      font:500 14px var(--ui); outline:none; transition:all .3s var(--ease); }
    .search input:focus{ border-color:var(--ink2); box-shadow:0 0 0 4px rgba(43,58,143,.13); }
    .search .ico{ position:absolute; left:13px; top:50%; transform:translateY(-50%); color:var(--muted); }
    .facts{ display:flex; gap:8px; flex-wrap:wrap; }
    .fact{ padding:8px 12px; border-radius:11px; background:#fff; border:1px solid var(--line); font-size:12px; color:var(--muted); font-weight:600; animation:pop .5s var(--spring) backwards; white-space:nowrap; }
    .fact b{ color:var(--text); font-size:15px; margin-right:5px; font-weight:800; }
    .strip{ position:relative; height:76px; padding:10px 12px; margin-bottom:14px; overflow:hidden; }
    .seg{ position:absolute; height:24px; border-radius:7px; cursor:pointer; transform-origin:0 50%; background:var(--h); animation:grow .9s var(--ease) backwards;
      transition:transform .25s var(--spring), box-shadow .25s, opacity .3s, filter .25s; }
    .seg.l0{ top:10px } .seg.l1{ top:42px }
    .seg:hover{ filter:brightness(1.12); transform:scaleY(1.25); }
    .seg.on{ transform:scaleY(1.35); box-shadow:0 0 0 2px #fff, 0 0 0 4px var(--h), 0 10px 18px -6px var(--h); z-index:3; }
    .seg .ovl{ position:absolute; left:0; top:0; bottom:0; border-radius:7px 0 0 7px; background:repeating-linear-gradient(135deg, rgba(255,255,255,.85) 0 3px, transparent 3px 6px); }
    @keyframes grow{ from{ transform:scaleX(0); opacity:0 } to{ transform:scaleX(1); opacity:1 } }
    .split{ display:grid; grid-template-columns:minmax(0,.85fr) minmax(0,1.5fr); gap:14px; align-items:start; }
    @media(max-width:620px){ .split{ grid-template-columns:1fr } }
    .list{ max-height:580px; overflow-y:auto; padding:8px; scrollbar-width:thin; scrollbar-color:var(--line2) transparent; }
    .row{ display:grid; grid-template-columns:auto 1fr; gap:12px; align-items:center; width:100%; text-align:left; padding:10px 12px; border-radius:12px; border:1px solid transparent; background:transparent;
      cursor:pointer; font-family:var(--ui); color:var(--text); position:relative; overflow:hidden; animation:rise .55s var(--ease) backwards;
      transition:background .25s, transform .3s var(--spring), border-color .25s, opacity .3s; }
    .row + .row{ margin-top:2px; }
    .row:hover{ background:var(--surface2); transform:translateX(4px); }
    .row.on{ background:color-mix(in srgb, var(--h) 9%, #fff); border-color:color-mix(in srgb, var(--h) 40%, #fff); }
    .row.hide{ opacity:.25; pointer-events:none; }
    .row .id{ width:38px; height:38px; border-radius:11px; display:grid; place-items:center; background:var(--h); color:#fff; font-weight:800; font-size:14px; transition:transform .4s var(--spring); }
    .row:hover .id, .row.on .id{ transform:scale(1.1) rotate(-5deg); }
    .row .pv{ font-size:13px; line-height:1.45; color:var(--muted); display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; }
    .row.on .pv{ color:var(--text); }
    .row .mt{ display:flex; gap:8px; align-items:center; margin-top:5px; font-size:11px; color:var(--muted); font-weight:600; }
    .bar{ flex:1; max-width:90px; height:4px; border-radius:4px; background:var(--line); overflow:hidden; } .bar i{ display:block; height:100%; background:var(--h); transform-origin:0 50%; animation:fillbar 1s var(--ease) backwards; }
    .empty{ padding:30px; text-align:center; color:var(--muted); display:none; }
    .reader{ padding:22px 24px 20px; }
    .rh{ display:flex; align-items:center; gap:12px; margin-bottom:14px; }
    .rh .big{ width:48px; height:48px; border-radius:14px; background:var(--h); color:#fff; display:grid; place-items:center; font-size:20px; font-weight:800; animation:pop .5s var(--spring); flex:none; }
    .rh h2{ font-size:22px; font-weight:800; letter-spacing:-.03em; } .rh small{ display:block; font-size:12px; color:var(--muted); font-weight:600; margin-top:2px; }
    .rh .nav{ margin-left:auto; display:flex; gap:6px; }
    .nb{ width:36px; height:36px; border-radius:11px; border:1px solid var(--line2); background:#fff; color:var(--text); cursor:pointer; display:grid; place-items:center;
      transition:transform .25s var(--spring), border-color .25s, background .25s, color .25s; }
    .nb:hover{ transform:scale(1.1); border-color:var(--ink2); color:var(--ink2); } .nb:active{ transform:scale(.9); }
    .prog{ height:4px; border-radius:4px; background:var(--line); margin-bottom:16px; overflow:hidden; } .prog i{ display:block; height:100%; background:var(--h); border-radius:4px; transition:width .6s var(--ease); }
    .chips{ display:flex; gap:8px; flex-wrap:wrap; margin-bottom:16px; }
    .chip{ font-size:12px; font-weight:700; padding:5px 11px; border-radius:999px; border:1px solid var(--line2); color:var(--muted); background:var(--surface2); animation:pop .45s var(--spring) backwards; }
    .chip.ov{ color:var(--ov-ink); border-color:color-mix(in srgb, var(--ov) 45%, #fff); background:color-mix(in srgb, var(--ov) 8%, #fff); }
    .txt{ font-family:var(--read); font-size:18px; line-height:1.78; color:#1d2440; animation:swap .5s var(--ease); }
    @keyframes swap{ from{ opacity:0; transform:translateY(8px) } to{ opacity:1; transform:none } }
    .ovp{ background:linear-gradient(90deg, rgba(229,72,77,.10), rgba(229,72,77,.22), rgba(229,72,77,.10)); background-size:200% 100%; animation:shimmer 3s linear infinite;
      border-bottom:2px solid var(--ov); border-radius:3px 3px 0 0; padding:0 1px; }
    .ovn{ border-bottom:2px dashed var(--ov); background:rgba(229,72,77,.07); border-radius:3px 3px 0 0; padding:0 1px; }
    .key{ margin-top:18px; padding-top:14px; border-top:1px solid var(--line); display:flex; gap:18px; flex-wrap:wrap; font-size:12px; color:var(--muted); font-weight:600; }
    .key span{ display:inline-flex; align-items:center; gap:7px; } .key i{ width:18px; height:9px; border-radius:2px; display:inline-block; }
    """
    body = f"""
    <div class="top">
      <label class="search">{icon("search", 17)}<input id="q" placeholder="Filter chunks by word" autocomplete="off"></label>
      <div class="facts"><span class="fact"><b class="mono" data-count="{n}">0</b>chunks</span><span class="fact"><b class="mono" data-count="{avg}" data-delay="120">0</b>avg characters</span></div>
    </div>
    <div class="strip surf" id="strip"></div>
    <div class="split">
      <div class="list surf" id="list"></div>
      <div class="reader surf" id="reader"></div>
    </div>
    <div class="empty" id="empty">No chunk contains that word.</div>"""
    js = r"""
    const D = __DATA__, N = D.n, col = i => `hsl(${(190 + 170*(i/Math.max(N-1,1)))%360} 68% 46%)`;
    let sel = 0; const esc = s => s.replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
    const ICON = { l:'__ICON_L__', r:'__ICON_R__' };

    /* timeline strip: one block per chunk, striped where text is carried over */
    const total = Math.max(...D.c.map(c => c.e)), strip = $('#strip');
    D.c.forEach((c,i) => { const s = document.createElement('div'); s.className = 'seg l'+(i%2); s.dataset.k = i;
      s.style.cssText = `--h:${col(i)};left:${c.s/total*100}%;width:${Math.max((c.e-c.s)/total*100,.6)}%;animation-delay:${i*40}ms`;
      const prevEnd = i ? D.c[i-1].e : 0, ovc = Math.max(prevEnd - c.s, 0), w = Math.min(ovc/Math.max(c.e-c.s,1)*100,100);
      if (w) s.innerHTML = `<span class="ovl" style="width:${w}%"></span>`; s.title = 'Chunk '+c.id;
      s.onclick = () => select(i); strip.appendChild(s); });

    /* list of chunks */
    const list = $('#list');
    D.c.forEach((c,i) => { const b = document.createElement('button'); b.className = 'row'; b.dataset.k = i; b.style.setProperty('--h', col(i));
      b.style.animationDelay = Math.min(i,14)*45+'ms'; b.dataset.t = c.t.toLowerCase();
      b.innerHTML = `<span class="id">${c.id}</span><span><span class="pv">${esc(c.t)}</span><span class="mt"><span class="bar"><i style="width:${Math.min(c.t.length/Math.max(D.size,1)*100,100)}%;animation-delay:${Math.min(i,14)*45+200}ms"></i></span><span class="mono">${c.t.length} chars</span></span></span>`;
      b.onclick = () => select(i); list.appendChild(b); });

    /* reader pane */
    function select(i, scroll=true){
      sel = (i+N)%N; const c = D.c[sel], h = col(sel);
      $$('.seg').forEach(s => s.classList.toggle('on', +s.dataset.k === sel));
      $$('.row').forEach(r => r.classList.toggle('on', +r.dataset.k === sel));
      if (scroll){ const r = $(`.row[data-k="${sel}"]`); const L = list; const top = r.offsetTop - L.offsetTop; if (top < L.scrollTop || top+r.offsetHeight > L.scrollTop+L.clientHeight) L.scrollTo({top: top-60, behavior:'smooth'}); }
      const R = $('#reader'); R.style.setProperty('--h', h);
      const ovp = Math.min(c.p, c.t.length), ovn = Math.min(c.x, c.t.length - ovp);
      R.innerHTML = `
        <div class="rh"><div class="big">${c.id}</div><div><h2>Chunk ${c.id}</h2><small class="mono">characters ${c.s} to ${c.e}</small></div>
          <div class="nav"><button class="nb" id="pv" aria-label="Previous chunk">${ICON.l}</button><button class="nb" id="nx" aria-label="Next chunk">${ICON.r}</button></div></div>
        <div class="prog"><i style="width:${(sel+1)/N*100}%"></i></div>
        <div class="chips"><span class="chip mono">${c.t.length} characters</span><span class="chip mono">${c.t.split(/\s+/).length} words</span>
          ${ovp ? `<span class="chip ov mono">${ovp} characters shared with chunk ${c.id-1}</span>` : '<span class="chip">first chunk, nothing carried over</span>'}
          ${ovn ? `<span class="chip ov mono">${ovn} characters shared with chunk ${c.id+1}</span>` : ''}</div>
        <div class="txt" id="txt"></div>
        <div class="key"><span><i style="background:rgba(229,72,77,.28);border-bottom:2px solid var(--ov)"></i>start repeated from the previous chunk</span>
          <span><i style="background:rgba(229,72,77,.1);border-bottom:2px dashed var(--ov)"></i>end repeated in the next chunk</span></div>`;
      const t = $('#txt'); const mk = (cls, s) => { const e = document.createElement('span'); if (cls) e.className = cls; e.textContent = s; return e; };
      if (ovp) t.appendChild(mk('ovp', c.t.slice(0, ovp)));
      t.appendChild(mk('', c.t.slice(ovp, c.t.length - ovn)));
      if (ovn) t.appendChild(mk('ovn', c.t.slice(c.t.length - ovn)));
      $('#pv').onclick = () => select(sel-1); $('#nx').onclick = () => select(sel+1); fit();
    }
    addEventListener('keydown', e => { if (e.target && e.target.tagName === 'INPUT') return;
      if (e.key==='ArrowLeft'||e.key==='ArrowUp') { select(sel-1); e.preventDefault(); } if (e.key==='ArrowRight'||e.key==='ArrowDown') { select(sel+1); e.preventDefault(); } });

    /* live filter */
    $('#q').addEventListener('input', e => {
      const v = e.target.value.trim().toLowerCase(); let shown = 0, first = -1;
      $$('.row').forEach((r,i) => { const hit = !v || r.dataset.t.includes(v); r.classList.toggle('hide', !hit); $$('.seg')[i].style.opacity = hit ? 1 : .18; if (hit){ shown++; if (first<0) first = i; } });
      $('#empty').style.display = shown ? 'none' : 'block'; if (first >= 0 && v) select(first); fit();
    });
    select(0, false);
    """.replace("__DATA__", _json(data)).replace("__ICON_L__", icon("chevron-left", 18).replace("'", "\\'")).replace("__ICON_R__", icon("chevron-right", 18).replace("'", "\\'"))
    render(body, height=700, css=css, script=js)


# =============================================================================== embeddings
def embeddings_view(emb, texts, backend_name):
    n, d = emb.shape
    n_show = min(32, d)
    sims = emb @ emb.T
    np.fill_diagonal(sims, -9)
    k = min(3, n - 1)
    neigh = [[[int(j), float(round(sims[i, j], 3))] for j in np.argsort(-sims[i])[:k]] for i in range(n)] if k > 0 else [[] for _ in range(n)]
    pts = pts3 = None            # 2D and 3D PCA coordinates (None when there are too few chunks)
    var = [0.0, 0.0, 0.0]        # % of total variation kept by PC1, PC2, PC3
    if n >= 3:
        try:
            X = emb - emb.mean(axis=0)
            _, S, Vt = np.linalg.svd(X, full_matrices=False)
            P = X @ Vt[:2].T
            P = P / (np.abs(P).max(axis=0, keepdims=True) + 1e-9)
            pts = np.round(P, 4).tolist()
            energy = S ** 2
            total = float(energy.sum())
            if total > 0:
                var = [float(energy[i] / total * 100) if i < len(energy) else 0.0 for i in range(3)]
            if n >= 4 and Vt.shape[0] >= 3:               # a 3rd axis needs 4+ chunks and 3+ dimensions
                P3 = X @ Vt[:3].T
                P3 = P3 / (np.abs(P3).max() + 1e-9)       # one shared scale keeps the true shape of the cloud
                pts3 = np.round(P3, 4).tolist()
        except np.linalg.LinAlgError:                      # SVD did not converge: fall back to "no map"
            pts = pts3 = None
    data = {
        "pts": pts, "pts3": pts3, "var": [round(v, 1) for v in var],
        "vec": np.round(emb[:, :n_show], 3).tolist(),
        "prev": [t[:140] + ("…" if len(t) > 140 else "") for t in texts], "neigh": neigh,
    }
    css = """
    .head{ display:flex; align-items:center; gap:14px; flex-wrap:wrap; margin-bottom:14px; padding:14px 18px; animation:rise .6s var(--ease) backwards; }
    .eq{ display:flex; align-items:baseline; gap:10px; font-weight:800; font-size:26px; letter-spacing:-.03em; }
    .eq .x{ color:var(--muted); font-weight:500; font-size:20px; } .eq small{ font-size:12px; font-weight:600; color:var(--muted); letter-spacing:0; margin-left:-4px; }
    .eq .n{ color:var(--sem-ink); } .eq .dm{ color:var(--hyb-ink); }
    .bk{ margin-left:auto; display:flex; align-items:center; gap:8px; padding:7px 12px; border-radius:11px; background:var(--surface2); border:1px solid var(--line); font-size:12.5px; font-weight:600; color:var(--muted); }
    .bk b{ color:var(--text); } .bk .ico{ color:var(--ink2); }
    .cols{ display:grid; grid-template-columns:minmax(0,1.35fr) minmax(0,1fr); gap:14px; align-items:start; }
    @media(max-width:700px){ .cols{ grid-template-columns:1fr } }
    .panel{ padding:18px 18px 16px; animation:rise .6s var(--ease) .1s backwards; } .panel h3{ font-size:15px; font-weight:800; margin-bottom:3px; } .panel p{ font-size:12.5px; color:var(--muted); margin-bottom:12px; line-height:1.5; }
    #plot{ width:100%; height:400px; border-radius:12px; display:block; cursor:crosshair; background:
      radial-gradient(circle at 50% 50%, rgba(106,86,240,.07), transparent 70%), var(--surface2); border:1px solid var(--line); }
    .wrap{ position:relative; }
    #tip{ position:absolute; pointer-events:none; max-width:260px; padding:10px 13px; border-radius:12px; font-size:12.5px; line-height:1.5; background:#fff; border:1px solid var(--line2);
      box-shadow:var(--sh2); opacity:0; transform:translateY(6px) scale(.96); transition:opacity .18s, transform .25s var(--spring); z-index:5; }
    #tip.on{ opacity:1; transform:none; } #tip b{ color:var(--ink2); }
    .mh{ display:flex; align-items:flex-start; justify-content:space-between; gap:12px; }
    .dimseg{ flex:none; display:flex; gap:3px; padding:3px; border-radius:11px; background:#e6e9f3; }
    .dimseg button{ border:0; background:transparent; padding:6px 15px; border-radius:8px; font:700 12.5px var(--ui); color:var(--muted); cursor:pointer;
      transition:background .25s, color .25s, box-shadow .25s, transform .25s var(--spring); }
    .dimseg button:hover:not(:disabled){ color:var(--text); transform:translateY(-1px); }
    .dimseg button.on{ background:#fff; color:var(--ink); box-shadow:0 1px 2px rgba(20,27,52,.08), 0 6px 14px -6px rgba(20,27,52,.25); }
    .dimseg button:disabled{ opacity:.4; cursor:not-allowed; }
    .tools{ position:absolute; top:10px; right:10px; display:none; gap:6px; z-index:4; }
    .tools.show{ display:flex; animation:pop .4s var(--spring); }
    .tools button{ display:flex; align-items:center; gap:6px; padding:6px 11px; border-radius:10px; border:1px solid var(--line2); background:rgba(255,255,255,.92); color:var(--muted);
      font:700 11.5px var(--ui); cursor:pointer; transition:transform .25s var(--spring), border-color .25s, color .25s, background .25s; }
    .tools button:hover{ transform:translateY(-2px); border-color:var(--ink2); color:var(--ink2); }
    .tools button.on{ background:var(--ink); color:#fff; border-color:var(--ink); }
    .varline{ margin-top:10px; font-size:12px; color:var(--muted); line-height:1.55; }
    .varline b{ color:var(--text); }
    .nav{ display:flex; gap:8px; align-items:center; margin-bottom:12px; }
    .nav button{ width:36px; height:36px; border-radius:11px; border:1px solid var(--line2); background:#fff; color:var(--text); cursor:pointer; display:grid; place-items:center;
      transition:transform .25s var(--spring), border-color .25s, color .25s; }
    .nav button:hover{ transform:scale(1.1); border-color:var(--ink2); color:var(--ink2); } .nav button:active{ transform:scale(.9); }
    .nav .sel{ flex:1; font-size:17px; font-weight:800; letter-spacing:-.02em; } .nav .sel span{ display:inline-block; animation:pop .45s var(--spring); }
    .prev{ font-family:var(--read); font-size:15px; line-height:1.65; color:#2a3252; margin-bottom:16px; min-height:70px; }
    h4{ font-size:12.5px; margin:0 0 9px; color:var(--muted); font-weight:700; }
    .heat{ display:grid; grid-template-columns:repeat(var(--hc,16), minmax(0,44px)); gap:5px; }
    .cell{ aspect-ratio:1; border-radius:7px; transform:scale(0); animation:pop .5s var(--spring) forwards; cursor:default; transition:transform .2s var(--spring), box-shadow .2s; }
    .cell:hover{ transform:scale(1.3) !important; z-index:2; box-shadow:0 8px 16px -6px rgba(20,27,52,.5); }
    .read{ margin-top:10px; font-size:12.5px; color:var(--muted); min-height:18px; } .read b{ color:var(--text); }
    .scale{ display:flex; align-items:center; gap:8px; font-size:11px; color:var(--muted); font-weight:600; margin-top:9px; }
    .scale i{ flex:1; height:6px; border-radius:6px; background:linear-gradient(90deg,var(--neg),#eef0f7,var(--pos)); }
    .nbh{ margin:18px 0 6px; }
    .nbr{ display:grid; grid-template-columns:auto 1fr auto; gap:12px; align-items:center; padding:8px 10px; border-radius:11px; cursor:pointer; animation:rise .5s var(--ease) backwards;
      transition:background .25s, transform .25s var(--spring); }
    .nbr:hover{ background:var(--surface2); transform:translateX(4px); }
    .nbr .c{ font-weight:700; font-size:13px; display:flex; align-items:center; gap:8px; } .nbr .c i{ width:10px; height:10px; border-radius:50%; background:var(--h); }
    .nbr .bar{ height:6px; border-radius:6px; background:var(--line); overflow:hidden; }
    .nbr .bar i{ display:block; height:100%; background:linear-gradient(90deg,var(--sem),var(--hyb)); transform-origin:0 50%; animation:fillbar .8s var(--ease) backwards; }
    .nbr .s{ font-size:12px; color:var(--muted); font-weight:600; }
    """
    body = f"""
    <div class="head surf">
      <div class="eq mono"><span class="n" data-count="{n}">0</span><small>chunks</small><span class="x">×</span><span class="dm" data-count="{d}" data-delay="120">0</span><small>dimensions</small></div>
      <div class="bk">{icon("network", 16)}<span>Backend <b>{H.escape(backend_name)}</b></span></div>
    </div>
    <div class="cols">
      <div class="panel surf">
        <div class="mh">
          <div><h3>Chunk map</h3><p id="mapdesc"></p></div>
          <div class="dimseg" id="dimseg"><button data-d="2" class="on">2D</button><button data-d="3">3D</button></div>
        </div>
        <div class="wrap"><canvas id="plot"></canvas><div id="tip"></div>
          <div class="tools" id="tools"><button id="spin" class="on">Auto-spin</button><button id="rst">{icon("rotate-ccw", 13)}Reset view</button></div></div>
        <div class="varline" id="varline"></div>
        {'' if pts else '<p style="margin-top:10px">Need at least 3 chunks to draw the map.</p>'}
      </div>
      <div class="panel surf">
        <div class="nav"><button id="prev" aria-label="Previous chunk">{icon("chevron-left", 18)}</button><div class="sel" id="sel"></div><button id="next" aria-label="Next chunk">{icon("chevron-right", 18)}</button></div>
        <div class="prev" id="pv"></div>
        <h4>First {n_show} dimensions of this vector</h4>
        <div class="heat" id="heat"></div>
        <div class="scale"><span>negative</span><i></i><span>positive</span></div>
        <div class="read" id="read">Hover a cell to read its value.</div>
        <h4 class="nbh">Most similar chunks (cosine)</h4><div id="nbs"></div>
      </div>
    </div>"""
    js = r"""
    const D = __DATA__; const N = D.vec.length; let sel = 0, hover = -1, t0 = performance.now();
    const hue = i => (190 + 170*(i/Math.max(N-1,1)))%360, col = (i,a=1) => `hsla(${hue(i)},68%,46%,${a})`;

    function drawHeat(){
      const v = D.vec[sel], m = Math.max(...v.map(Math.abs)) || 1, h = $('#heat'); h.innerHTML = ''; h.style.setProperty('--hc', Math.min(v.length,16));
      v.forEach((x,i) => { const c = document.createElement('div'), a = Math.min(Math.abs(x)/m,1);
        c.className = 'cell'; c.style.animationDelay = (i*14)+'ms';
        c.style.background = x>=0 ? `rgba(47,125,246,${.10+a*.90})` : `rgba(229,72,77,${.10+a*.90})`;
        c.addEventListener('pointerenter', () => { $('#read').innerHTML = `<b>d${i}</b> = <b>${x.toFixed(3)}</b>`; });
        h.appendChild(c); });
    }
    function drawNeighbours(){
      const box = $('#nbs'); box.innerHTML = '';
      if (!D.neigh[sel].length){ box.innerHTML = '<div class="s">Only one chunk.</div>'; return; }
      D.neigh[sel].forEach(([j,s],i) => { const r = document.createElement('div'); r.className = 'nbr'; r.style.animationDelay = (i*90)+'ms'; r.style.setProperty('--h', col(j));
        r.innerHTML = `<span class="c"><i></i>Chunk ${j}</span><span class="bar"><i style="width:${Math.max(0,s)*100}%;animation-delay:${i*90+200}ms"></i></span><span class="s mono">${s.toFixed(3)}</span>`;
        r.addEventListener('click', () => select(j)); box.appendChild(r); });
    }
    function select(i){
      sel = (i+N)%N; t0 = performance.now();
      $('#sel').innerHTML = `<span style="color:${col(sel)}">Chunk ${sel}</span>`;
      const pv = $('#pv'); pv.style.opacity = 0; setTimeout(() => { pv.textContent = D.prev[sel]; pv.style.transition = 'opacity .4s'; pv.style.opacity = 1; }, 120);
      drawHeat(); drawNeighbours(); fit();
    }
    $('#prev').onclick = () => select(sel-1); $('#next').onclick = () => select(sel+1);
    addEventListener('keydown', e => { if(e.key==='ArrowLeft') select(sel-1); if(e.key==='ArrowRight') select(sel+1); });

    const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
    const clamp = (v,a,b) => Math.max(a, Math.min(b, v));

    /* ---- chunk map: one canvas, two views (mode 2 = flat PCA, mode 3 = rotatable 3D PCA) ---- */
    const cv = $('#plot'); let W = 0, H = 0;
    const DPR = Math.min(devicePixelRatio||1, 2), cx = cv.getContext('2d');
    let mode = 2, tApp = performance.now();                   // tApp restarts the spring-in animation on every switch
    let yaw = .6, pitch = .35, zoom = 1, spin = !REDUCED, inside = false, dragging = false, moved = false, lx = 0, ly = 0;
    let scr = [];                                             // screen position [x, y, depth, scale] of every chunk, per frame
    const spring = t => t<=0 ? 0 : t>=1 ? 1 : 1 - Math.pow(2,-9*t)*Math.cos(t*Math.PI*3.2);
    function resize(){ const r = cv.getBoundingClientRect(); W = r.width; H = r.height; cv.width = W*DPR; cv.height = H*DPR; cx.setTransform(DPR,0,0,DPR,0,0); }

    /* rotate by yaw (around y) then pitch (around x), then apply perspective */
    function proj3(p){
      const cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch), f = 3.4, k = Math.min(W,H)*.34*zoom;
      const x1 = p[0]*cy + p[2]*sy, z1 = -p[0]*sy + p[2]*cy, y1 = p[1]*cp - z1*sp, z2 = p[1]*sp + z1*cp, s = f/(f - z2);
      return [W/2 + x1*k*s, H/2 - y1*k*s, z2, s];
    }
    function layout(){
      if (mode === 3) scr = D.pts3.map(proj3);
      else scr = D.pts.map(p => [(p[0]*.5+.5)*(W-70)+35, (1-(p[1]*.5+.5))*(H-70)+35, 0, 1]);
    }
    function grid2(){
      cx.strokeStyle = 'rgba(20,27,52,.06)'; cx.lineWidth = 1;
      for(let x=35; x<W; x+=(W-70)/8){ cx.beginPath(); cx.moveTo(x,0); cx.lineTo(x,H); cx.stroke(); }
      for(let y=35; y<H; y+=(H-70)/6){ cx.beginPath(); cx.moveTo(0,y); cx.lineTo(W,y); cx.stroke(); }
    }
    const EDGES = [[0,1],[1,3],[3,2],[2,0],[4,5],[5,7],[7,6],[6,4],[0,4],[1,5],[2,6],[3,7]];
    const CORNERS = Array.from({length:8}, (_, i) => [(i&1)?1:-1, (i&2)?1:-1, (i&4)?1:-1]);
    function frame3(){                                        // faint cube + the three PCA axes with their variance share
      cx.strokeStyle = 'rgba(29,42,109,.13)'; cx.lineWidth = 1;
      const pc = CORNERS.map(proj3);
      EDGES.forEach(([a,b]) => { cx.beginPath(); cx.moveTo(pc[a][0],pc[a][1]); cx.lineTo(pc[b][0],pc[b][1]); cx.stroke(); });
      [[1,0,0],[0,1,0],[0,0,1]].forEach((v,i) => {
        const a = proj3(v.map(x => -x)), b = proj3(v);
        cx.strokeStyle = 'rgba(20,27,52,.22)'; cx.beginPath(); cx.moveTo(a[0],a[1]); cx.lineTo(b[0],b[1]); cx.stroke();
        cx.fillStyle = '#5b6585'; cx.font = '700 10px "Plus Jakarta Sans", sans-serif'; cx.textAlign = 'center'; cx.textBaseline = 'alphabetic';
        cx.fillText('PC' + (i+1) + ' ' + D.var[i] + '%', b[0], b[1]-6);
      });
    }

    function draw(now){
      if (mode === 3 && spin && !inside && !dragging && !REDUCED) yaw += .004;   // pauses while the pointer is on the map
      layout(); cx.clearRect(0,0,W,H);
      if (mode === 3) frame3(); else grid2();
      const [sx, sy] = scr[sel];
      D.neigh[sel].forEach(([j], k) => { const [x,y] = scr[j];                    // animated dashed lines to the 3 nearest chunks
        cx.save(); cx.setLineDash([6,6]); cx.lineDashOffset = -now/40; cx.strokeStyle = col(j,.9); cx.lineWidth = 2.2-k*.4;
        cx.beginPath(); cx.moveTo(sx,sy); cx.lineTo(x,y); cx.stroke(); cx.restore(); });
      const idx = Array.from({length:N}, (_, i) => i);
      if (mode === 3) idx.sort((a,b) => scr[a][2] - scr[b][2]);                   // far dots first, near dots on top
      idx.forEach(i => {
        const [x,y,z,s] = scr[i], appear = REDUCED ? 1 : spring((now - 60 - i*30 - tApp)/650);
        const fog = mode === 3 ? clamp(.72 + z*.3, .5, 1) : 1;                    // nearer = more opaque in 3D
        const r = (i===sel ? 9 : 6) * s * appear + (i===hover ? 3 : 0);
        const g = cx.createRadialGradient(x,y,0,x,y,Math.max(r*3,.1)); g.addColorStop(0,col(i,.28*fog)); g.addColorStop(1,col(i,0));
        cx.fillStyle = g; cx.beginPath(); cx.arc(x,y,Math.max(r*3,0),0,7); cx.fill();
        cx.globalAlpha = fog; cx.fillStyle = col(i); cx.beginPath(); cx.arc(x,y,Math.max(r,0),0,7); cx.fill();
        cx.strokeStyle = '#fff'; cx.lineWidth = 2; cx.beginPath(); cx.arc(x,y,Math.max(r,0),0,7); cx.stroke(); cx.globalAlpha = 1;
        if (i===sel){ const p = ((now-t0)%1400)/1400; cx.strokeStyle = col(i,1-p); cx.lineWidth = 2; cx.beginPath(); cx.arc(x,y,(12+p*22)*s,0,7); cx.stroke(); }
        if (r > 7){ cx.fillStyle = '#fff'; cx.font = '800 9px "Plus Jakarta Sans", sans-serif'; cx.textAlign = 'center'; cx.textBaseline = 'middle'; cx.fillText(i, x, y+.5); }
      });
      requestAnimationFrame(draw);
    }
    function pick(e){                                         // nearest dot under the pointer; in 3D the nearer one wins ties
      const r = cv.getBoundingClientRect(), mx = e.clientX-r.left, my = e.clientY-r.top; let best = -1, bs = Infinity;
      for (let i=0;i<scr.length;i++){ const [x,y,z] = scr[i], dd = (x-mx)**2 + (y-my)**2;
        if (dd < 18*18 && dd - z*60 < bs){ bs = dd - z*60; best = i; } }
      return [best,mx,my];
    }
    function hideTip(){ $('#tip').classList.remove('on'); }

    function setMode(m){
      if (m === 3 && !D.pts3) return;
      mode = m; tApp = performance.now(); hover = -1; hideTip();
      $$('#dimseg button').forEach(b => b.classList.toggle('on', +b.dataset.d === m));
      $('#tools').classList.toggle('show', m === 3);
      cv.style.touchAction = m === 3 ? 'none' : 'auto'; cv.style.cursor = m === 3 ? 'grab' : 'crosshair';
      $('#mapdesc').textContent = m === 3
        ? 'Chunks projected to 3D with PCA. Drag to rotate, scroll to zoom, hover for the text, click to inspect.'
        : 'Chunks projected to 2D with PCA. Nearby points are similar. Hover for the text, click to inspect.';
      const v = D.var, tot = (a) => a.reduce((x,y) => x+y, 0).toFixed(1);
      $('#varline').innerHTML = m === 3
        ? `3 axes keep <b>${v[0]}% + ${v[1]}% + ${v[2]}% = ${tot(v)}%</b> of the variation. The rest is hidden, so trust the similarity list for exact scores.`
        : `2 axes keep <b>${v[0]}% + ${v[1]}% = ${tot(v.slice(0,2))}%</b> of the variation. Switch to 3D to see a third axis.`;
      fit();
    }

    if (D.pts){
      resize(); addEventListener('resize', resize);
      if (!D.pts3){ const b = $('#dimseg button[data-d="3"]'); b.disabled = true; b.title = 'Needs at least 4 chunks and 3 dimensions'; }
      $$('#dimseg button').forEach(b => b.addEventListener('click', () => setMode(+b.dataset.d)));
      $('#spin').classList.toggle('on', spin);
      $('#spin').onclick = e => { spin = !spin; e.currentTarget.classList.toggle('on', spin); };
      $('#rst').onclick = () => { yaw = .6; pitch = .35; zoom = 1; };

      cv.addEventListener('pointerenter', () => { inside = true; });
      cv.addEventListener('pointerleave', () => { inside = false; hover = -1; hideTip(); });
      cv.addEventListener('pointerdown', e => {                // 3D only: start a rotate-drag
        if (mode !== 3) return; dragging = true; moved = false; lx = e.clientX; ly = e.clientY; cv.style.cursor = 'grabbing';
        try { cv.setPointerCapture(e.pointerId); } catch (_) {}
      });
      cv.addEventListener('pointermove', e => {
        if (dragging){
          const dx = e.clientX-lx, dy = e.clientY-ly; if (Math.abs(dx)+Math.abs(dy) > 2) moved = true;
          yaw += dx*.008; pitch = clamp(pitch + dy*.008, -1.4, 1.4); lx = e.clientX; ly = e.clientY; hideTip(); return;
        }
        const [b,mx,my] = pick(e), tip = $('#tip'); hover = b; cv.style.cursor = b>=0 ? 'pointer' : (mode === 3 ? 'grab' : 'crosshair');
        if (b>=0){ tip.innerHTML = `<b>Chunk ${b}</b><br>${esc(D.prev[b])}`; tip.style.left = Math.max(4, Math.min(mx+14, W-270))+'px'; tip.style.top = (my+14)+'px'; tip.classList.add('on'); }
        else hideTip();
      });
      cv.addEventListener('pointerup', e => {
        if (!dragging) return; dragging = false; cv.style.cursor = 'grab';
        if (!moved){ const [b] = pick(e); if (b>=0) select(b); }                   // a click without dragging selects
      });
      cv.addEventListener('click', e => { if (mode === 2){ const [b] = pick(e); if (b>=0) select(b); } });
      cv.addEventListener('wheel', e => { if (mode !== 3) return; e.preventDefault(); zoom = clamp(zoom * (e.deltaY < 0 ? 1.08 : .926), .5, 3); }, {passive:false});
      setMode(D.pts3 ? 3 : 2); requestAnimationFrame(draw);       // 3D by default; falls back to 2D when there are under 4 chunks
    } else { cv.style.display = 'none'; $('#dimseg').style.display = 'none'; }
    select(0);
    """.replace("__DATA__", _json(data))
    render(body, height=720, css=css, script=js)


# =============================================================================== results
def _results_parts(*, mode, label, query_tokens, order, texts_html, main, kw, sem, rrf, kw_rank, sem_rank, rrf_rank,
                   rrf_k, kw_part, sem_part, n_chunks, previews, show_rows=60):
    fam = mode.split()[0]
    mc, mi, micon = MODE[fam]
    mx = {"kw": max(kw.max(), 1e-9), "sem": max(sem.max(), 1e-9), "rrf": max(rrf.max(), 1e-9)}
    css = """
    .tokens{ display:flex; gap:8px; flex-wrap:wrap; margin-bottom:6px; align-items:center; font-size:12.5px; color:var(--muted); font-weight:600; }
    .tok{ padding:5px 12px; border-radius:999px; font-weight:700; color:var(--kw-ink); background:color-mix(in srgb, var(--kw) 11%, #fff); border:1px solid color-mix(in srgb, var(--kw) 45%, #fff); animation:pop .5s var(--spring) backwards; }
    h2.t{ font-size:20px; font-weight:800; letter-spacing:-.025em; margin:14px 0 14px; display:flex; align-items:center; gap:11px; }
    h2.t .ib{ width:34px; height:34px; border-radius:10px; display:grid; place-items:center; background:color-mix(in srgb, var(--mc) 13%, #fff); color:var(--mi); animation:pulse 2.6s ease-out infinite; --pc:color-mix(in srgb, var(--mc) 40%, transparent); }
    .grid{ display:grid; grid-template-columns:minmax(0,1.6fr) minmax(0,1fr); gap:16px; align-items:start; }
    @media(max-width:700px){ .grid{ grid-template-columns:1fr } .side{ position:static } }
    .res{ display:flex; flex-direction:column; gap:14px; }
    .r{ padding:18px 20px 18px 20px; position:relative; overflow:hidden; animation:rise .7s var(--ease) backwards; }
    .r.first{ border:1.5px solid transparent; background:linear-gradient(#fff,#fff) padding-box, conic-gradient(from var(--ang,0deg), var(--mc), color-mix(in srgb, var(--mc) 30%, #fff), var(--mc)) border-box;
      animation:rise .7s var(--ease) backwards, rot 7s linear infinite; }
    @property --ang{ syntax:'<angle>'; initial-value:0deg; inherits:false; } @keyframes rot{ to{ --ang:360deg } }
    .scan{ position:absolute; top:0; bottom:0; width:90px; left:-120px; pointer-events:none; z-index:1; background:linear-gradient(90deg,transparent,rgba(47,76,200,.08),transparent);
      transform:skewX(-18deg); animation:scan 1.3s var(--ease) both; animation-delay:var(--sd); }
    @keyframes scan{ to{ left:110% } }
    .hd{ display:flex; align-items:center; gap:12px; margin-bottom:12px; position:relative; z-index:2; }
    .rank{ width:40px; height:40px; border-radius:12px; display:grid; place-items:center; font-size:18px; font-weight:800; color:#fff; background:var(--ink); animation:pop .6s var(--spring) backwards; animation-delay:var(--sd); flex:none; }
    .r.first .rank{ background:var(--mc); animation:pop .6s var(--spring) backwards, pulse 2.4s 1s infinite; --pc:color-mix(in srgb, var(--mc) 45%, transparent); }
    .hd .c{ font-size:16px; font-weight:800; letter-spacing:-.02em; } .hd .sc{ margin-left:auto; text-align:right; }
    .hd .sc b{ font-size:24px; font-weight:800; letter-spacing:-.03em; color:var(--mi); } .hd .sc small{ display:block; font-size:11px; color:var(--muted); font-weight:600; }
    .chips{ display:flex; gap:7px; flex-wrap:wrap; margin-bottom:12px; position:relative; z-index:2; }
    .chip{ font-size:11px; font-weight:700; padding:3px 10px; border-radius:999px; border:1px solid color-mix(in srgb, var(--cc) 45%, #fff); color:var(--ci); background:color-mix(in srgb, var(--cc) 8%, #fff);
      animation:pop .5s var(--spring) backwards; animation-delay:calc(var(--sd) + 300ms); }
    .bars{ display:grid; gap:7px; margin-bottom:14px; position:relative; z-index:2; }
    .br{ display:grid; grid-template-columns:58px 1fr 58px; gap:10px; align-items:center; font-size:11.5px; color:var(--muted); font-weight:600; }
    .br .t{ height:7px; border-radius:7px; background:var(--line); overflow:hidden; }
    .br .t i{ display:block; height:100%; border-radius:7px; background:var(--cc); transform-origin:0 50%; animation:fillbar 1.1s var(--ease) backwards; animation-delay:calc(var(--sd) + 250ms); }
    .body{ font-family:var(--read); font-size:16.5px; line-height:1.75; color:#1d2440; position:relative; z-index:2; }
    mark{ background:linear-gradient(transparent 58%, rgba(224,138,0,.42) 0); color:#000; font-weight:700; padding:0 1px; border-radius:2px; background-size:0% 100%; background-repeat:no-repeat;
      animation:hl .7s var(--ease) forwards; animation-delay:calc(var(--sd) + 500ms + var(--d)); }
    @keyframes hl{ to{ background-size:100% 100% } }
    .side{ position:sticky; top:6px; display:flex; flex-direction:column; gap:14px; }
    .panel{ padding:18px; animation:rise .7s var(--ease) .15s backwards; } .panel h3{ font-size:15px; font-weight:800; margin-bottom:3px; display:flex; align-items:center; gap:9px; } .panel h3 .ico{ color:var(--mi); }
    .panel p{ font-size:12.5px; color:var(--muted); margin-bottom:12px; line-height:1.5; }
    svg.bump{ width:100%; height:auto; overflow:visible; }
    .bl{ fill:none; stroke-width:3; stroke-linecap:round; stroke-dasharray:var(--len); stroke-dashoffset:var(--len); animation:dash 1.4s var(--ease) forwards; transition:opacity .25s, stroke-width .25s; }
    @keyframes dash{ to{ stroke-dashoffset:0 } }
    .bn{ animation:pop .5s var(--spring) backwards; transition:opacity .25s; cursor:pointer; transform-box:fill-box; transform-origin:center; }
    svg.bump:hover .dim{ opacity:.12; } .bl.hl{ stroke-width:5.5; }
    .colh{ font:700 11px var(--ui); fill:var(--muted); text-anchor:middle; }
    .rrf{ display:flex; flex-direction:column; gap:12px; }
    .fm{ font-size:14px; font-weight:700; display:flex; flex-wrap:wrap; gap:8px; align-items:center; }
    .fm .t, .fm .eq{ white-space:nowrap; }
    .fm .t{ padding:7px 12px; border-radius:11px; border:1px solid color-mix(in srgb, var(--cc) 45%, #fff); background:color-mix(in srgb, var(--cc) 8%, #fff); color:var(--ci); animation:pop .55s var(--spring) backwards; }
    .fm .op{ color:var(--muted); animation:pop .4s backwards; } .fm .eqs{ font-weight:800; font-size:18px; color:var(--hyb-ink); animation:pop .6s var(--spring) backwards; }
    .note{ font-size:12.5px; color:var(--muted); line-height:1.65; }
    .tblwrap{ margin-top:18px; padding:8px 8px 12px; overflow-x:auto; }
    table{ width:100%; border-collapse:separate; border-spacing:0 4px; font-size:13px; }
    th{ text-align:left; font-size:11.5px; color:var(--muted); font-weight:700; padding:8px 12px; cursor:pointer; user-select:none; white-space:nowrap; transition:color .2s; }
    th:hover{ color:var(--text); } th.on{ color:var(--ink2); }
    th .ar{ display:inline-block; vertical-align:middle; margin-left:3px; opacity:0; transition:transform .3s var(--spring), opacity .2s; } th:hover .ar{ opacity:.5; } th.on .ar{ opacity:1; }
    td{ padding:9px 12px; background:var(--surface2); white-space:nowrap; } td:first-child{ border-radius:10px 0 0 10px; } td:last-child{ border-radius:0 10px 10px 0; }
    tr.row{ transition:transform .5s var(--ease); animation:rise .55s var(--ease) backwards; } tr.row:hover td{ background:#eceff8; }
    td.pv{ white-space:normal; color:var(--muted); min-width:220px; max-width:420px; font-family:var(--read); font-size:13.5px; }
    .cb{ position:relative; min-width:116px; } .cb i{ position:absolute; left:0; top:0; bottom:0; background:var(--cc); opacity:.2; transform-origin:0 50%; animation:fillbar 1s var(--ease) backwards; }
    .cb span{ position:relative; font-weight:600; } tr.top td{ background:color-mix(in srgb, var(--mc) 9%, #fff); }
    """
    cards = []
    for pos, i in enumerate(order, 1):
        i = int(i)
        sd = f"{(pos - 1) * 150}ms"
        bars = "".join(
            f'<div class="br" style="--cc:{c}"><span>{nm}</span><span class="t"><i style="width:{v / mxv * 100:.1f}%"></i></span><span class="mono">{fmt}</span></div>'
            for nm, v, mxv, c, fmt in [
                ("BM25", kw[i], mx["kw"], "var(--kw)", f"{kw[i]:.3f}"),
                ("Cosine", max(sem[i], 0), mx["sem"], "var(--sem)", f"{sem[i]:.3f}"),
                ("RRF", rrf[i], mx["rrf"], "var(--hyb)", f"{rrf[i]:.4f}"),
            ]
        )
        chips = (
            f'<span class="chip" style="--cc:var(--kw);--ci:var(--kw-ink)">BM25 rank {int(kw_rank[i]) if kw[i] > 0 else "–"}</span>'
            f'<span class="chip" style="--cc:var(--sem);--ci:var(--sem-ink)">Semantic rank {int(sem_rank[i])}</span>'
            f'<span class="chip" style="--cc:var(--hyb);--ci:var(--hyb-ink)">Hybrid rank {int(rrf_rank[i])}</span>'
        )
        cards.append(
            f'<div class="r surf tilt{" first" if pos == 1 else ""}" style="--sd:{sd};animation-delay:{sd}">'
            f'<span class="scan"></span>'
            f'<div class="hd"><div class="rank">{pos}</div><span class="c">Chunk {i}</span>'
            f'<span class="sc"><b class="mono" data-count="{main[i]:.5f}" data-dec="4" data-delay="{(pos - 1) * 150 + 200}">0</b><small>{label}</small></span></div>'
            f'<div class="chips">{chips}</div><div class="bars">{bars}</div><div class="body">{texts_html[pos - 1]}</div></div>'
        )
    tok = "".join(f'<span class="tok" style="animation-delay:{j * 70}ms">{H.escape(t)}</span>' for j, t in enumerate(query_tokens)) \
        or '<span class="tok">no keyword tokens (stop-words removed)</span>'

    # ------- rank journey (rank of each retrieved chunk under each retriever; 1 = best)
    cols = ["BM25", "Semantic", "Hybrid"]
    pos_x = [90, 330, 570]
    # BM25 rank is only meaningful when the chunk matched a query word; unmatched chunks go in a "no match" lane
    ranks = {int(i): [int(kw_rank[i]) if kw[i] > 0 else None, int(sem_rank[i]), int(rrf_rank[i])] for i in order}
    rmax = max(r for v in ranks.values() for r in v if r is not None)
    has_nm = any(v[0] is None for v in ranks.values())
    lanes = rmax + 1 if has_nm else rmax
    ytop, ybot = 50, 50 + max(lanes - 1, 1) * 34
    ypos = lambda r: ytop + ((lanes if r is None else r) - 1) / max(lanes - 1, 1) * (ybot - ytop)
    svg = [f'<svg class="bump" viewBox="0 0 660 {ybot + 40}">']
    for cx_, nm in zip(pos_x, cols):
        svg.append(f'<text class="colh" x="{cx_}" y="22">{nm} rank</text><line x1="{cx_}" y1="34" x2="{cx_}" y2="{ybot + 16}" stroke="rgba(20,27,52,.10)"/>')
    if has_nm:
        svg.append(f'<line x1="30" y1="{ypos(None) - 17:.1f}" x2="630" y2="{ypos(None) - 17:.1f}" stroke="rgba(20,27,52,.16)" stroke-dasharray="4 5"/>'
                   f'<text class="colh" x="6" y="{ypos(None) + 4:.1f}" style="text-anchor:start">no match</text>')
    nm_seen = 0
    for k_, (cid, rs) in enumerate(ranks.items()):
        c = chunk_color(k_, len(ranks))
        xs = list(pos_x)
        if rs[0] is None:                      # fan unmatched chunks out along their lane so none hide each other
            xs[0] = pos_x[0] + 26 + nm_seen * 30
            nm_seen += 1
        d = "M" + " L".join(f"{x},{ypos(r):.1f}" for x, r in zip(xs, rs))
        ln = int(sum(((xs[a + 1] - xs[a]) ** 2 + (ypos(rs[a + 1]) - ypos(rs[a])) ** 2) ** .5 for a in range(2)) + 10)
        svg.append(f'<g class="bg" data-c="{cid}"><path class="bl" d="{d}" stroke="{c}" style="--len:{ln};animation-delay:{k_ * 150}ms"/>')
        for x, r in zip(xs, rs):
            y = ypos(r)
            if r is None:   # hollow node = "did not match any query word"
                svg.append(f'<g class="bn" style="animation-delay:{k_ * 150 + 700}ms"><circle cx="{x}" cy="{y:.1f}" r="13" fill="#fff" stroke="{c}" stroke-width="2" stroke-dasharray="3 3"/>'
                           f'<text x="{x}" y="{y + 4:.1f}" text-anchor="middle" font-size="11" font-weight="700" fill="{c}">{cid}</text>'
                           f'<title>Chunk {cid}: no keyword match</title></g>')
            else:
                svg.append(f'<g class="bn" style="animation-delay:{k_ * 150 + 700}ms"><circle cx="{x}" cy="{y:.1f}" r="13" fill="{c}"/>'
                           f'<text x="{x}" y="{y + 4:.1f}" text-anchor="middle" font-size="11" font-weight="700" fill="#fff">{cid}</text>'
                           f'<title>Chunk {cid}: rank {r}</title></g>')
        svg.append("</g>")
    svg.append("</svg>")

    # ------- explainer panel
    b = int(order[0])
    if fam == "Hybrid":
        kp, sp = float(kw_part[b]), float(sem_part[b])
        kr = int(kw_rank[b]) if kw[b] > 0 else None
        terms = (
            (f'<span class="t" style="--cc:var(--kw);--ci:var(--kw-ink);animation-delay:.1s">1/({rrf_k}+{kr}) = <span class="mono" data-count="{kp:.5f}" data-dec="5">0</span></span>'
             if kr else '<span class="t" style="--cc:var(--kw);--ci:var(--kw-ink);animation-delay:.1s">no keyword match = 0</span>')
            + '<span class="op" style="animation-delay:.35s">+</span>'
            f'<span class="t" style="--cc:var(--sem);--ci:var(--sem-ink);animation-delay:.6s">1/({rrf_k}+{int(sem_rank[b])}) = <span class="mono" data-count="{sp:.5f}" data-dec="5" data-delay="400">0</span></span>'
            '<span class="eqs" style="animation-delay:.9s">=</span>'
            f'<span class="t" style="--cc:var(--hyb);--ci:var(--hyb-ink);animation-delay:1.1s"><b class="mono" data-count="{rrf[b]:.5f}" data-dec="5" data-delay="800">0</b></span>'
        )
        explain = (f'<h3>{icon("git-merge", 18)}RRF for chunk {b}</h3><p>The winning chunk, term by term.</p><div class="rrf"><div class="fm">{terms}</div>'
                   '<div class="note">Only ranks matter, not raw scores, so BM25 and cosine can be fused without normalising.</div></div>')
    elif fam == "Keyword":
        explain = (f'<h3>{icon("text-search", 18)}How BM25 scored these</h3><p>Exact words only.</p><div class="note">Each chunk earns points for every query word it contains. '
                   'Rare words (high IDF) count more, repeats give diminishing returns, and long chunks are penalised. '
                   'A chunk with no matching word scores 0, even if it means the same thing.</div>')
    else:
        explain = (f'<h3>{icon("brain-circuit", 18)}How cosine ranked these</h3><p>Meaning, not spelling.</p><div class="note">The query becomes a vector, and every chunk vector is compared by dot product '
                   '(vectors are length-normalised, so this is cosine). A score near 1 means pointing the same way; chunks can match without sharing a single word.</div>')

    # ------- sortable scoring table
    rows_idx = np.argsort(-main)[:show_rows]
    cols_def = ["Chunk", "BM25", "BM25 rank", "Cosine", "Sem rank", "RRF"]
    trs = []
    for r_, i in enumerate(rows_idx):
        i = int(i)
        trs.append(
            f'<tr class="row{" top" if r_ == 0 else ""}" data-chunk="{i}" style="animation-delay:{min(r_, 20) * 30}ms">'
            f'<td data-v="{i}"><b>{i}</b></td>'
            f'<td class="cb" style="--cc:var(--kw)" data-v="{kw[i]:.5f}"><i style="width:{kw[i] / mx["kw"] * 100:.1f}%"></i><span class="mono">{kw[i]:.4f}</span></td>'
            f'<td data-v="{int(kw_rank[i]) if kw[i] > 0 else 9999}" class="mono">{int(kw_rank[i]) if kw[i] > 0 else "–"}</td>'
            f'<td class="cb" style="--cc:var(--sem)" data-v="{sem[i]:.5f}"><i style="width:{max(sem[i], 0) / mx["sem"] * 100:.1f}%"></i><span class="mono">{sem[i]:.4f}</span></td>'
            f'<td data-v="{int(sem_rank[i])}" class="mono">{int(sem_rank[i])}</td>'
            f'<td class="cb" style="--cc:var(--hyb)" data-v="{rrf[i]:.6f}"><i style="width:{rrf[i] / mx["rrf"] * 100:.1f}%"></i><span class="mono">{rrf[i]:.5f}</span></td>'
            f'<td class="pv">{H.escape(previews[i])}</td></tr>'
        )
    ar = icon("chevron-down", 13, "ar", 2.6)
    ths = "".join(f'<th data-c="{j}">{nm}{ar}</th>' for j, nm in enumerate(cols_def)) + "<th style='cursor:default'>Preview</th>"
    note = f"Showing the top {show_rows} of {n_chunks} chunks." if n_chunks > show_rows else ""

    body = f"""
    <div style="--mc:{mc};--mi:{mi}">
      <div class="tokens"><span>Query tokens</span>{tok}</div>
      <h2 class="t"><span class="ib">{icon(micon, 19)}</span>Top {len(order)} chunks, {H.escape(mode)}</h2>
      <div class="grid">
        <div class="res">{''.join(cards)}</div>
        <div class="side">
          <div class="panel surf">{explain}</div>
          <div class="panel surf"><h3>{icon("workflow", 18)}Rank journey</h3><p>Where each retrieved chunk lands under each method. Hover a line to isolate it.</p>{''.join(svg)}</div>
        </div>
      </div>
      <div class="tblwrap surf"><h3 style="padding:12px 12px 2px;font-size:16px;font-weight:800">Why these chunks? Scoring table</h3>
        <p style="padding:0 12px 6px;font-size:12.5px;color:var(--muted)">Click a column to sort. {note}</p>
        <table id="tbl"><thead><tr>{ths}</tr></thead><tbody>{''.join(trs)}</tbody></table></div>
    </div>"""
    js = r"""
    /* rank journey: isolate a line on hover */
    $$('.bg').forEach(g => {
      g.addEventListener('pointerenter', () => { $$('.bg').forEach(o => { o.classList.toggle('dim', o!==g); }); g.querySelector('.bl').classList.add('hl'); });
      g.addEventListener('pointerleave', () => { $$('.bg').forEach(o => o.classList.remove('dim')); g.querySelector('.bl').classList.remove('hl'); });
    });
    /* sortable table with FLIP animation */
    const tb = $('#tbl tbody'); let sortCol = -1, asc = false;
    $$('#tbl th[data-c]').forEach(th => th.addEventListener('click', () => {
      const c = +th.dataset.c; asc = (sortCol === c) ? !asc : (c === 2 || c === 4 || c === 0);
      sortCol = c; $$('#tbl th').forEach(x => x.classList.toggle('on', x === th));
      $$('#tbl th .ar').forEach(a => a.style.transform = 'none'); th.querySelector('.ar').style.transform = asc ? 'rotate(180deg)' : 'none';
      const rows = $$('tr.row', tb), first = new Map(rows.map(r => [r, r.getBoundingClientRect().top]));
      rows.sort((a,b) => { const x = parseFloat(a.children[c].dataset.v), y = parseFloat(b.children[c].dataset.v); return asc ? x-y : y-x; });
      rows.forEach(r => { r.style.animation = 'none'; tb.appendChild(r); });
      rows.forEach(r => { const dy = first.get(r) - r.getBoundingClientRect().top; r.style.transition = 'none'; r.style.transform = `translateY(${dy}px)`; });
      requestAnimationFrame(() => requestAnimationFrame(() => rows.forEach((r,i) => { r.style.transition = `transform .6s var(--ease) ${Math.min(i,15)*12}ms`; r.style.transform = ''; })));
    }));
    /* table row <-> rank-journey line link */
    $$('#tbl tr.row').forEach(r => { r.addEventListener('pointerenter', () => { const g = $$('.bg').find(x => x.dataset.c === r.dataset.chunk);
        if(g) g.dispatchEvent(new Event('pointerenter')); }); r.addEventListener('pointerleave', () => $$('.bg').forEach(g => g.dispatchEvent(new Event('pointerleave')))); });
    """
    return body, css, js


def results_view(**kw):
    """Standalone render of the scoring breakdown (kept for reuse)."""
    body, css, js = _results_parts(**kw)
    render(body, height=1500, css=css, script=js)


# =============================================================================== the math (live formulas)
def math_view(data):
    """data: see app.py (math_data). Typesets BM25, cosine and RRF with the real numbers of one chunk.
    k1, b and the RRF constant have what-if sliders that recompute the formula in JS."""
    css = """
    .sel{ display:flex; gap:8px; flex-wrap:wrap; align-items:center; padding:12px 16px; margin-bottom:14px; }
    .sel .lab{ font-size:12.5px; font-weight:700; color:var(--muted); margin-right:4px; }
    .pill{ padding:7px 14px; border-radius:999px; border:1px solid var(--line2); background:#fff; color:var(--text); font:700 12.5px var(--ui); cursor:pointer;
      transition:transform .25s var(--spring), background .25s, color .25s, border-color .25s; }
    .pill:hover{ transform:translateY(-2px); border-color:var(--ink2); } .pill.on{ background:var(--ink); color:#fff; border-color:var(--ink); }
    .pvw{ width:100%; font-family:var(--read); font-size:14px; color:var(--muted); line-height:1.55; margin-top:6px; }
    .card{ padding:20px 24px 18px; margin-bottom:14px; border-left:4px solid var(--c); animation:rise .6s var(--ease) backwards; }
    .card h3{ font-size:17px; font-weight:800; display:flex; align-items:center; gap:10px; margin-bottom:4px; } .card h3 .ico{ color:var(--ci); }
    .card > p{ font-size:12.5px; color:var(--muted); margin-bottom:10px; line-height:1.55; }
    h5{ font-size:11.5px; font-weight:800; letter-spacing:.04em; text-transform:uppercase; color:var(--ci); margin:16px 0 4px; }
    .fx{ font-family:var(--read); font-size:18px; line-height:2.2; color:#1d2440; overflow-x:auto; padding:2px 0; white-space:nowrap; }
    .fx i{ font-style:italic; } .fx sub{ font-size:.7em; }
    .fr{ display:inline-flex; flex-direction:column; vertical-align:middle; text-align:center; margin:0 5px; line-height:1.5; }
    .fr > span:first-child{ border-bottom:1.5px solid currentColor; padding:0 5px 2px; } .fr > span:last-child{ padding:2px 5px 0; }
    .res{ color:var(--ci); font-weight:800; font-variant-numeric:tabular-nums; }
    .gen{ background:var(--surface2); border:1px solid var(--line); border-radius:12px; padding:8px 16px; margin-bottom:6px; }
    .trm{ border:1px solid var(--line); border-radius:12px; padding:10px 16px; margin-top:10px; background:#fff; animation:pop .45s var(--spring) backwards; }
    .th{ display:flex; align-items:baseline; gap:10px; flex-wrap:wrap; font-size:15px; } .th small{ font-size:12px; color:var(--muted); font-weight:600; }
    .ln{ font-family:var(--read); font-size:16.5px; line-height:2.3; color:#1d2440; overflow-x:auto; white-space:nowrap; }
    .ln .k{ font-family:var(--ui); font-size:11.5px; font-weight:700; color:var(--muted); display:inline-block; min-width:92px; }
    .tot{ display:flex; align-items:center; gap:12px; flex-wrap:wrap; margin-top:14px; padding:12px 16px; border-radius:12px; background:color-mix(in srgb, var(--c) 9%, #fff);
      border:1px solid color-mix(in srgb, var(--c) 40%, #fff); font-family:var(--read); font-size:19px; }
    .badge{ margin-left:auto; font:700 11.5px var(--ui); padding:4px 11px; border-radius:999px; background:#fff; border:1px solid var(--line2); color:var(--muted); }
    .badge.ok{ color:var(--hyb-ink); border-color:var(--hyb); } .badge.wi{ color:var(--kw-ink); border-color:var(--kw); }
    .ctl{ display:flex; gap:18px; flex-wrap:wrap; align-items:center; font-size:12.5px; font-weight:700; color:var(--muted); margin-top:12px; }
    .ctl label{ display:flex; align-items:center; gap:8px; } .ctl input{ accent-color:var(--ink); width:130px; } .ctl b{ color:var(--text); min-width:30px; display:inline-block; }
    .ctl button{ border:1px solid var(--line2); background:#fff; border-radius:9px; padding:5px 11px; font:700 12px var(--ui); cursor:pointer; color:var(--text); }
    table{ border-collapse:separate; border-spacing:0 3px; font-size:13px; margin-top:6px; }
    th{ text-align:left; font-size:11.5px; color:var(--muted); padding:5px 16px 5px 0; } td{ padding:5px 16px 5px 0; font-variant-numeric:tabular-nums; }
    tr.mut td{ color:var(--muted); }
    details.lg{ border:1px dashed var(--line2); border-radius:12px; padding:0 14px; margin:10px 0 4px; background:#fff; }
    details.lg > summary{ list-style:none; cursor:pointer; display:flex; align-items:center; gap:10px; padding:11px 0; user-select:none;
      font:800 11.5px var(--ui); color:var(--muted); text-transform:uppercase; letter-spacing:.04em; transition:color .2s; }
    details.lg > summary::-webkit-details-marker{ display:none; }
    details.lg > summary:hover{ color:var(--ci); }
    details.lg > summary::after{ content:""; margin-left:auto; width:8px; height:8px; border-right:2px solid currentColor; border-bottom:2px solid currentColor;
      transform:rotate(45deg) translate(-2px,-2px); transition:transform .3s var(--spring); }
    details.lg[open] > summary::after{ transform:rotate(225deg) translate(-2px,-2px); }
    details.lg .cnt{ font-weight:700; text-transform:none; letter-spacing:0; padding:2px 9px; border-radius:999px; background:var(--surface2); border:1px solid var(--line); }
    details.lg[open]{ padding-bottom:6px; }
    .lgr{ display:grid; grid-template-columns:104px 1fr auto; gap:12px; align-items:baseline; padding:6px 0; border-top:1px solid var(--line); font-size:13px; }
    .lgr .sy{ font-family:var(--read); font-size:16px; font-style:italic; color:var(--ci); }
    .lgr .mn{ color:var(--text); }
    .lgr .vl{ font-weight:700; color:var(--ci); text-align:right; font-variant-numeric:tabular-nums; max-width:260px; overflow-wrap:anywhere; }
    @media(max-width:620px){ .lgr{ grid-template-columns:80px 1fr; } .lgr .vl{ grid-column:2; text-align:left; } }
    """
    body = """
    <div class="sel surf"><span class="lab">Explain chunk</span><span id="sel" style="display:contents"></span><div class="pvw" id="pvw"></div></div>

    <div class="card surf" style="--c:var(--kw);--ci:var(--kw-ink)">
      <h3>__I1__BM25 (keyword)</h3>
      <p>Each query word adds points. Rare words count more (IDF), repeats saturate, and long chunks are penalised.</p>
      <h5>The formula</h5>
      <div class="gen fx">
        <i>BM25</i>(<i>q</i>, <i>d</i>) = Σ<sub><i>t</i>∈<i>q</i></sub>&nbsp;<i>IDF</i>(<i>t</i>) ·
        <span class="fr"><span><i>f</i>(<i>t</i>,<i>d</i>)·(<i>k</i><sub>1</sub>+1)</span><span><i>f</i>(<i>t</i>,<i>d</i>) + <i>k</i><sub>1</sub>·(1 − <i>b</i> + <i>b</i>·<span class="fr"><span>|<i>d</i>|</span><span><i>avgdl</i></span></span>)</span></span>
        &emsp;<i>IDF</i>(<i>t</i>) = ln(1 +
        <span class="fr"><span><i>N</i> − <i>n</i> + 0.5</span><span><i>n</i> + 0.5</span></span>)
      </div>
      <div id="lgbm"></div>
      <h5>Your numbers</h5>
      <div class="ctl">
        <label>k<sub>1</sub> <input type="range" id="k1" min="0" max="3" step="0.1"><b id="k1v"></b></label>
        <label>b <input type="range" id="bb" min="0" max="1" step="0.05"><b id="bbv"></b></label>
        <button id="bmreset">Reset to app values</button><span>what-if: drag to see the score move</span>
      </div>
      <div id="bm"></div>
    </div>

    <div class="card surf" style="--c:var(--sem);--ci:var(--sem-ink)">
      <h3>__I2__Cosine (semantic)</h3>
      <p id="cosnote"></p>
      <h5>The formula</h5>
      <div class="gen fx"><i>cos</i>(<i>q</i>, <i>d</i>) =
        <span class="fr"><span><i>q</i> · <i>d</i></span><span>‖<i>q</i>‖ × ‖<i>d</i>‖</span></span> =
        <span class="fr"><span>Σ<sub><i>i</i></sub> <i>q<sub>i</sub></i> × <i>d<sub>i</sub></i></span><span>‖<i>q</i>‖ × ‖<i>d</i>‖</span></span></div>
      <div id="lgcos"></div>
      <h5>Your numbers</h5>
      <div id="cos"></div>
    </div>

    <div class="card surf" style="--c:var(--hyb);--ci:var(--hyb-ink)">
      <h3>__I3__Hybrid (RRF)</h3>
      <p>Raw scores are on different scales, so only the <b>ranks</b> are fused. A chunk with no keyword match gets no keyword term.</p>
      <h5>The formula</h5>
      <div class="gen fx"><i>RRF</i>(<i>d</i>) =
        <span class="fr"><span>1</span><span><i>k</i> + <i>rank</i><sub>BM25</sub>(<i>d</i>)</span></span> +
        <span class="fr"><span>1</span><span><i>k</i> + <i>rank</i><sub>cosine</sub>(<i>d</i>)</span></span></div>
      <div id="lgrrf"></div>
      <h5>Your numbers</h5>
      <div class="ctl"><label>k <input type="range" id="rk" min="1" max="100" step="1"><b id="rkv"></b></label>
        <button id="rkreset">Reset to app value</button><span>ranks stay fixed; only k changes</span></div>
      <div id="rrf"></div>
    </div>
    """.replace("__I1__", icon("text-search", 19)).replace("__I2__", icon("brain-circuit", 19)).replace("__I3__", icon("git-merge", 19))
    js = r"""
    const D = __DATA__;
    const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
    const fr = (n,d) => `<span class="fr"><span>${n}</span><span>${d}</span></span>`;
    const f = (x,d=3) => Number(x).toFixed(d);
    let cur = 0, K1 = D.k1, B = D.b, RK = D.rrf_k;
    const legend = (rows, id) => {
      const old = document.getElementById(id), open = old && old.querySelector('details.lg') && old.querySelector('details.lg').open;
      return `<details class="lg"${open ? ' open' : ''}><summary>What each symbol means<span class="cnt">${rows.length} symbols</span></summary>` +
        rows.map(([s,m,v]) => `<div class="lgr"><span class="sy">${s}</span><span class="mn">${m}</span><span class="vl">${v}</span></div>`).join('') + '</details>';
    };

    const sel = $('#sel');
    D.c.forEach((c,i) => { const b = document.createElement('button'); b.className = 'pill'; b.textContent = 'Chunk ' + c.id;
      b.onclick = () => { cur = i; draw(); }; sel.appendChild(b); });
    $('#cosnote').textContent = 'Vectors from ' + D.backend + ' (' + D.dims + ' dimensions), each scaled to length 1, so cosine is just the dot product.';

    function drawBM(){
      const bm = D.c[cur].bm25; let total = 0, rows = '';
      bm.terms.forEach(t => {
        if (!t.f){
          rows += `<div class="trm"><div class="th"><b>“${esc(t.t)}”</b><small>in ${t.df} of ${D.N} chunks · not in this chunk</small></div>
            <div class="ln"><span class="k">result</span>f = 0 &rarr; adds <b class="res">0</b></div></div>`; return; }
        const norm = 1 - B + B*bm.dl/D.avgdl, den = t.f + K1*norm, num = t.f*(K1+1), tfp = num/den, c = t.qn*t.idf*tfp; total += c;
        rows += `<div class="trm"><div class="th"><b>“${esc(t.t)}”</b><small>in ${t.df} of ${D.N} chunks · appears ${t.f}× here · ${bm.dl} words in chunk</small></div>
          <div class="ln"><span class="k">IDF</span>ln(1 + ${fr(`${D.N} − ${t.df} + 0.5`, `${t.df} + 0.5`)}) = <b class="res">${f(t.idf)}</b></div>
          <div class="ln"><span class="k">TF part</span>${fr(`${t.f} × (${f(K1,2)} + 1)`, `${t.f} + ${f(K1,2)} × (1 − ${f(B,2)} + ${f(B,2)} × ${bm.dl}/${f(D.avgdl,1)})`)}
            = ${fr(f(num), f(den))} = <b class="res">${f(tfp)}</b></div>
          <div class="ln"><span class="k">adds</span>${t.qn > 1 ? t.qn + ' × ' : ''}${f(t.idf)} × ${f(tfp)} = <b class="res">${f(c,4)}</b></div></div>`;
      });
      const same = Math.abs(K1-D.k1) < 1e-9 && Math.abs(B-D.b) < 1e-9;
      $('#bm').innerHTML = rows + `<div class="tot">BM25 = <b class="res">${f(total,4)}</b>
        <span class="badge ${same ? 'ok' : 'wi'}">${same ? 'matches the score in the results' : 'what-if · real score ' + f(bm.total,4)}</span></div>`;
      $('#k1v').textContent = f(K1,1); $('#bbv').textContent = f(B,2);
      const m = bm.terms.find(t => t.f) || bm.terms[0], w = m ? ` (for “${esc(m.t)}”)` : '';
      $('#lgbm').innerHTML = legend([
        ['q', 'query: what you typed in the search box', '“' + esc(D.query) + '”'],
        ['d', 'document: the one chunk being scored', 'Chunk ' + D.c[cur].id],
        ['t', 'term: one single word from the query', bm.terms.map(t => esc(t.t)).join(', ') || '–'],
        ['Σ  t∈q', 'add up: do the calculation for every word t in the query, then sum', ''],
        ['BM25(q, d)', 'the final score of this chunk for this query', f(bm.total, 4)],
        ['IDF(t)', 'how rare the word is (rare = big reward)' + w, m ? f(m.idf) : '–'],
        ['f(t, d)', 'how many times the word appears in this chunk' + w, m ? m.f : '–'],
        ['n', 'number of chunks that contain the word' + w, m ? m.df : '–'],
        ['N', 'total number of chunks', D.N],
        ['|d|', 'length of the chunk, in words', bm.dl],
        ['avgdl', 'average chunk length, in words', f(D.avgdl, 1)],
        ['k₁', 'repeat knob: higher = repeats keep helping longer', f(K1, 1)],
        ['b', 'length knob: 0 = ignore length, 1 = full penalty', f(B, 2)],
        ['ln', 'natural log: squashes big numbers; rarer word = bigger IDF', ''],
      ], 'lgbm');
    }

    function drawCos(){
      const c = D.c[cur].cos;
      const rows = c.top.map(([j,q,d,p]) => `<tr><td>dim ${j}</td><td>${f(q,4)}</td><td>${f(d,4)}</td><td><b class="res">${f(p,5)}</b></td></tr>`).join('')
        + (c.rest_n > 0 ? `<tr class="mut"><td>other ${c.rest_n} dims</td><td>…</td><td>…</td><td>${f(c.rest,5)}</td></tr>` : '');
      const dn = c.qn * c.dn;
      $('#lgcos').innerHTML = legend([
        ['q', 'the query turned into a list of numbers (a vector)', c.dims + ' numbers'],
        ['d', 'the chunk turned into a vector of the same size', 'Chunk ' + D.c[cur].id],
        ['i', 'position in the vector: dimension 0, 1, 2, …', '0 … ' + (c.dims - 1)],
        ['q<sub>i</sub>, d<sub>i</sub>', 'the i-th number of the query / of the chunk', 'see table'],
        ['q · d', 'dot product: multiply matching positions, then add', f(c.dot, 5)],
        ['Σ', 'add up all the products q<sub>i</sub> × d<sub>i</sub>', ''],
        ['‖q‖', 'length of the query vector', f(c.qn)],
        ['‖d‖', 'length of the chunk vector', f(c.dn)],
        ['cos(q, d)', 'final similarity: 1 = same direction, 0 = unrelated, −1 = opposite', f(c.cos, 4)],
      ], 'lgcos');
      $('#cos').innerHTML = `<table><thead><tr><th>dimension</th><th>query q<sub>i</sub></th><th>chunk d<sub>i</sub></th><th>q<sub>i</sub> × d<sub>i</sub></th></tr></thead><tbody>${rows}</tbody></table>
        <div class="ln"><span class="k">dot product</span>q · d = Σ q<sub>i</sub>d<sub>i</sub> = <b class="res">${f(c.dot,5)}</b></div>
        <div class="ln"><span class="k">lengths</span>‖q‖ = ${f(c.qn)} &nbsp; ‖d‖ = ${f(c.dn)}</div>
        <div class="tot">${dn > 0 ? `cos = ${fr(f(c.dot,5), `${f(c.qn)} × ${f(c.dn)}`)} = <b class="res">${f(c.cos,4)}</b>`
          : 'The query vector is all zeros (none of its words are known to the model), so cosine = <b class="res">0</b>'}
          <span class="badge ok">matches the score in the results</span></div>`;
    }

    function drawRRF(){
      const c = D.c[cur], kp = c.kw_rank ? 1/(RK + c.kw_rank) : 0, sp = 1/(RK + c.sem_rank), same = RK === D.rrf_k;
      $('#rrf').innerHTML = `<div class="trm">
        <div class="ln"><span class="k">keyword</span>${c.kw_rank ? `${fr('1', `${RK} + ${c.kw_rank}`)} = <b class="res">${f(kp,5)}</b> <small style="font-family:var(--ui);color:var(--muted)">(BM25 rank ${c.kw_rank})</small>`
          : 'no query word in this chunk &rarr; no keyword rank &rarr; <b class="res">0</b>'}</div>
        <div class="ln"><span class="k">semantic</span>${fr('1', `${RK} + ${c.sem_rank}`)} = <b class="res">${f(sp,5)}</b> <small style="font-family:var(--ui);color:var(--muted)">(cosine rank ${c.sem_rank})</small></div></div>
        <div class="tot">RRF = ${f(kp,5)} + ${f(sp,5)} = <b class="res">${f(kp+sp,5)}</b>
        <span class="badge ${same ? 'ok' : 'wi'}">${same ? 'matches the score in the results' : 'what-if · real score ' + f(c.rrf,5)}</span></div>`;
      $('#rkv').textContent = RK;
      $('#lgrrf').innerHTML = legend([
        ['RRF(d)', 'final fused score of chunk d', f(kp + sp, 5)],
        ['k', 'smoothing constant (slider): higher = rank 1 and rank 2 count more alike', RK],
        ['rank<sub>BM25</sub>(d)', 'position of this chunk in the keyword ranking (1 = best)', c.kw_rank || 'no match'],
        ['rank<sub>cosine</sub>(d)', 'position of this chunk in the semantic ranking (1 = best)', c.sem_rank],
        ['1 / (k + rank)', 'points from one ranking: better rank = bigger fraction', ''],
        ['+', 'add the keyword points and the semantic points', ''],
      ], 'lgrrf');
    }

    function draw(){
      $$('.pill').forEach((p,i) => p.classList.toggle('on', i === cur));
      $('#pvw').textContent = D.c[cur].preview; drawBM(); drawCos(); drawRRF(); fit();
    }
    $('#k1').value = K1; $('#bb').value = B; $('#rk').value = RK;
    $('#k1').oninput = e => { K1 = +e.target.value; drawBM(); fit(); };
    $('#bb').oninput = e => { B = +e.target.value; drawBM(); fit(); };
    $('#rk').oninput = e => { RK = +e.target.value; drawRRF(); fit(); };
    $('#bmreset').onclick = () => { K1 = D.k1; B = D.b; $('#k1').value = K1; $('#bb').value = B; drawBM(); fit(); };
    $('#rkreset').onclick = () => { RK = D.rrf_k; $('#rk').value = RK; drawRRF(); fit(); };
    draw();
    """.replace("__DATA__", _json(data))
    render(body, height=1500, css=css, script=js)


# =============================================================================== empty state
def ask_prompt():
    css = """
    .e{ display:flex; align-items:center; gap:24px; padding:22px 26px; }
    .radar{ position:relative; width:76px; height:76px; flex:none; border-radius:50%; border:1px solid color-mix(in srgb, var(--hyb) 55%, #fff);
      background:radial-gradient(circle, color-mix(in srgb, var(--hyb) 14%, #fff), #fff 72%); overflow:hidden; }
    .radar::before,.radar::after{ content:""; position:absolute; inset:15px; border-radius:50%; border:1px solid color-mix(in srgb, var(--hyb) 35%, #fff); } .radar::after{ inset:29px; }
    .sweep{ position:absolute; inset:0; border-radius:50%; background:conic-gradient(from 0deg, color-mix(in srgb, var(--hyb) 55%, transparent), transparent 28%); animation:spin 2.4s linear infinite; }
    .blip{ position:absolute; width:7px; height:7px; border-radius:50%; background:var(--hyb); animation:blip 2.4s infinite; }
    @keyframes blip{ 0%,20%{ opacity:0; transform:scale(.3) } 30%{ opacity:1; transform:scale(1.4) } 80%,100%{ opacity:0 } }
    h3{ font-size:18px; font-weight:800; letter-spacing:-.02em; margin-bottom:5px; } p{ font-size:13.5px; color:var(--muted); line-height:1.65; max-width:62ch; }
    """
    body = """<div class="e surf tilt"><div class="radar"><div class="sweep"></div>
      <i class="blip" style="left:46px;top:18px"></i><i class="blip" style="left:20px;top:46px;animation-delay:.8s"></i><i class="blip" style="left:52px;top:54px;animation-delay:1.5s"></i></div>
      <div><h3>Ask a question about your document</h3><p>Type a question above or pick a suggestion. You will see which chunks each method retrieves, how each one scored, and how RRF fuses the two rankings.</p></div></div>"""
    render(body, height=130, css=css)


# =============================================================================== chat: the chunks fed to the LLM
def chat_context(entries, model_label):
    """entries: [{rank, id, score, preview, text}] - the retrieval chunks that were pasted into the LLM prompt.
    Each card shows its RRF rank and score; open it to read the exact text the model saw."""
    css = """
    .ctx{ padding:16px 20px 12px; }
    .hd{ display:flex; align-items:center; gap:10px; margin-bottom:10px; }
    .hd .i{ width:30px; height:30px; flex:none; border-radius:9px; display:grid; place-items:center; color:var(--hyb-ink); background:color-mix(in srgb, var(--hyb) 13%, #fff); }
    .hd h4{ font-size:14px; font-weight:800; } .hd small{ color:var(--muted); font-size:12px; font-weight:600; }
    .cd{ border:1px solid var(--line); border-radius:12px; background:#fff; margin-bottom:7px; overflow:hidden; animation:rise .5s var(--ease) backwards; }
    .cd > summary{ list-style:none; cursor:pointer; display:flex; align-items:center; gap:10px; padding:9px 13px; user-select:none; transition:background .2s; }
    .cd > summary::-webkit-details-marker{ display:none; } .cd > summary:hover{ background:var(--surface2); }
    .rk{ flex:none; min-width:70px; text-align:center; font:800 11px var(--ui); padding:4px 8px; border-radius:999px; background:color-mix(in srgb, var(--hyb) 14%, #fff); color:var(--hyb-ink); }
    .pv{ flex:1; min-width:0; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; font-size:12.5px; color:var(--text); }
    .sc{ flex:none; font:700 11.5px var(--ui); color:var(--muted); font-variant-numeric:tabular-nums; cursor:help; border-bottom:1px dotted currentColor; }
    .ar{ flex:none; width:8px; height:8px; border-right:2px solid var(--muted); border-bottom:2px solid var(--muted); transform:rotate(45deg) translate(-1px,-1px); transition:transform .3s var(--spring); }
    .cd[open] > summary .ar{ transform:rotate(225deg) translate(-2px,-2px); }
    .cd[open] > summary{ background:var(--surface2); }
    .tx{ padding:2px 15px 12px; font-family:var(--read); font-size:13.5px; line-height:1.6; color:#1d2440; white-space:pre-wrap; }
    """
    body = [
        '<div class="ctx surf">',
        f'<div class="hd"><span class="i">{icon("layers", 16)}</span>'
        f'<h4>Chunks fed to the LLM</h4><small>{len(entries)} pieces · {H.escape(model_label)}</small></div>',
    ]
    for e in entries:
        body.append(
            f'<details class="cd" style="animation-delay:{e["rank"] * 90}ms">'
            f'<summary><span class="rk">Chunk {e["id"]}</span><span class="pv">{H.escape(e["preview"])}</span>'
            f'<span class="sc" title="{H.escape(e.get("tip", "RRF score of this chunk"))}">{e["score"]}</span><span class="ar"></span></summary>'
            f'<div class="tx">{H.escape(e["text"])}</div></details>'
        )
    body.append("</div>")
    render("".join(body), height=120, css=css)


# =============================================================================== chat: retrieval reveal (smooth, zero-rerun)
def retrieval_reveal(*, ti, query, ctx_k, kw_top, sem_top, fused_top, **results):
    """The "How retrieval happened" control under a chat answer — one self-contained component:
    a springy switch button plus an accordion panel that opens with a buttery grid-rows animation,
    entirely client-side (clicking never triggers a Streamlit rerun, so nothing flickers).
    Every open replays the animated retrieval story and the full scoring breakdown."""
    rbody, rcss, rjs = _results_parts(**results)

    css = """
    .story{ display:flex; align-items:stretch; gap:9px; padding:14px 16px; }
    .node{ flex:1 1 0; min-width:0; display:flex; align-items:center; gap:10px; padding:9px 12px; border-radius:13px; background:#fff;
      border:1px solid var(--line); animation:rise .6s var(--ease) backwards; position:relative;
      transition:transform .35s var(--spring), box-shadow .3s, border-color .3s; }
    .node:hover{ transform:translateY(-4px) scale(1.02); box-shadow:0 14px 26px -14px rgba(29,42,109,.45); }
    .node .ic{ flex:none; width:34px; height:34px; border-radius:10px; display:grid; place-items:center; transition:transform .4s var(--spring); }
    .node:hover .ic{ transform:rotate(-8deg) scale(1.12); }
    .node b{ font-size:12px; display:block; line-height:1.25; letter-spacing:-.01em; }
    .node small{ font-size:11px; color:var(--muted); font-weight:600; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; display:block; }
    .q{ border-color:color-mix(in srgb, var(--ink) 25%, #fff); } .q .ic{ background:color-mix(in srgb, var(--ink) 10%, #fff); color:var(--ink); }
    .kw{ border-color:color-mix(in srgb, var(--kw) 32%, #fff); } .kw .ic{ background:color-mix(in srgb, var(--kw) 12%, #fff); color:var(--kw-ink); }
    .sem{ border-color:color-mix(in srgb, var(--sem) 32%, #fff); } .sem .ic{ background:color-mix(in srgb, var(--sem) 12%, #fff); color:var(--sem-ink); }
    .hyb{ border-color:color-mix(in srgb, var(--hyb) 38%, #fff); animation:rise .6s var(--ease) backwards, pulse 2.8s 1.2s infinite;
      --pc:color-mix(in srgb, var(--hyb) 40%, transparent); }
    .hyb .ic{ background:color-mix(in srgb, var(--hyb) 13%, #fff); color:var(--hyb-ink); }
    .llm .ic{ background:var(--ink); color:#fff; }
    .arrow{ flex:none; display:grid; place-items:center; color:var(--muted); animation:pop .5s var(--spring) backwards; }
    .arrow svg{ animation:nudge 1.5s var(--ease) infinite; }
    @keyframes nudge{ 0%,100%{ transform:translateX(0) } 50%{ transform:translateX(4px) } }
    @media(max-width:860px){ .story{ flex-wrap:wrap; } .arrow{ transform:rotate(90deg); } .node{ flex:1 1 40%; } }

    .rr-btn{ display:inline-flex; align-items:center; gap:11px; padding:8px 13px 8px 9px; border-radius:999px; border:1px solid var(--line2);
      background:#fff; cursor:pointer; font:700 13px var(--ui); color:var(--text); box-shadow:0 1px 2px rgba(20,27,52,.06);
      position:relative; overflow:hidden;
      transition:transform .3s var(--spring), box-shadow .3s var(--ease), border-color .25s, background .3s, color .25s; }
    .rr-btn:hover{ transform:translateY(-2px); border-color:color-mix(in srgb, var(--hyb) 60%, #fff); box-shadow:0 10px 24px -12px rgba(7,118,106,.45); }
    .rr-btn:active{ transform:scale(.96); }
    .rr-btn:focus-visible{ outline:2px solid var(--hyb); outline-offset:2px; }
    .rr-btn.on{ background:color-mix(in srgb, var(--hyb) 10%, #fff); border-color:color-mix(in srgb, var(--hyb) 65%, #fff); color:var(--hyb-ink); }
    .rr-sw{ flex:none; width:40px; height:22px; border-radius:999px; background:var(--line); position:relative; transition:background .35s var(--ease); }
    .rr-btn.on .rr-sw{ background:var(--hyb); }
    .rr-knob{ position:absolute; top:3px; left:3px; width:16px; height:16px; border-radius:999px; background:#fff; box-shadow:0 1px 3px rgba(20,27,52,.35);
      transition:transform .5s var(--spring); }
    .rr-btn.on .rr-knob{ transform:translateX(18px); }
    .rr-lab{ display:inline-flex; align-items:center; gap:8px; }
    .rr-lab svg{ color:var(--muted); transition:transform .4s var(--spring), color .3s; }
    .rr-btn:hover .rr-lab svg{ transform:rotate(-10deg) scale(1.15); color:var(--hyb-ink); }
    .rr-chev{ display:grid; place-items:center; color:var(--muted); transition:transform .5s var(--spring), color .3s; }
    .rr-btn.on .rr-chev{ transform:rotate(180deg); color:var(--hyb-ink); }
    .rr-panel{ display:grid; grid-template-rows:0fr; opacity:0; margin-top:0;
      transition:grid-template-rows .65s var(--ease), opacity .5s var(--ease) .08s, margin-top .45s var(--ease); }
    .rr.open .rr-panel{ grid-template-rows:1fr; opacity:1; margin-top:12px; }
    .rr-in{ min-height:0; overflow:hidden; padding:10px 0 2px; transform:translateY(16px) scale(.992); filter:blur(4px);
      transition:transform .6s var(--ease), filter .55s var(--ease); }
    .rr.open .rr-in{ transform:none; filter:none; }
    .rr-in .story{ margin-bottom:14px; }
    """ + rcss

    nodes = [
        ("q", "message-circle", "Your question", query if len(query) <= 44 else query[:42] + "…"),
        ("kw", "text-search", "BM25 ranks chunks", "best match: chunk %s" % kw_top if kw_top is not None else "no query word matched"),
        ("sem", "brain-circuit", "Cosine ranks chunks", "best match: chunk %s" % sem_top),
        ("hyb", "git-merge", "RRF fuses the ranks", "winner: chunk %s" % fused_top),
        ("llm", "bot", "Top %s chunks" % ctx_k, "pasted into the prompt"),
    ]
    parts = []
    for i, (cls, ic, b, small) in enumerate(nodes):
        parts.append('<div class="node %s" style="animation-delay:%dms"><span class="ic">%s</span>'
                     '<span style="min-width:0"><b>%s</b><small>%s</small></span></div>'
                     % (cls, i * 110, icon(ic, 18), H.escape(b), H.escape(str(small))))
        if i < len(nodes) - 1:
            parts.append('<span class="arrow" style="animation-delay:%dms">%s</span>' % (i * 110 + 70, icon("chevron-right", 16)))
    story = '<div class="story surf tilt">%s</div>' % "".join(parts)

    html = (
        '<div class="rr">'
        '<button class="rr-btn ripple" type="button" aria-expanded="false" aria-controls="rr-panel"'
        ' title="Show the full scoring breakdown behind this answer: BM25 and cosine scores, the RRF fusion, the rank journey and the sortable scoring table.">'
        '<span class="rr-sw"><i class="rr-knob"></i></span>'
        '<span class="rr-lab">%sHow retrieval happened</span>'
        '<span class="rr-chev">%s</span></button>'
        '<div class="rr-panel" id="rr-panel"><div class="rr-in">%s%s</div></div></div>'
        % (icon("crosshair", 17), icon("chevron-down", 15), story, rbody)
    )
    js = r"""
    /* the smooth toggle: pure client-side, no Streamlit rerun, so nothing flickers */
    const root = $('.rr'), btn = $('.rr-btn'), KEY = 'rr-open-__TI__';
    let saved = null; try{ saved = localStorage.getItem(KEY); }catch(e){}
    if (saved === '1'){ root.classList.add('open'); btn.classList.add('on'); btn.setAttribute('aria-expanded', 'true'); }
    function replay(){                       // re-run every count-up and CSS animation inside the panel
      if (REDUCED) return;
      const els = $$('.rr-in *').filter(el => { const n = getComputedStyle(el).animationName; return n && n !== 'none'; });
      els.forEach(el => el.style.animation = 'none');
      root.getBoundingClientRect();          // one reflow, then let the styles back in
      els.forEach(el => el.style.animation = '');
      countUp(root);
    }
    btn.addEventListener('click', () => {
      const on = root.classList.toggle('open');
      btn.classList.toggle('on', on);
      btn.setAttribute('aria-expanded', on);
      try{ localStorage.setItem(KEY, on ? '1' : '0'); }catch(e){}
      if (on) setTimeout(replay, 150);        // the show replays on every open
      fit();
    });
    """.replace("__TI__", str(ti)) + "\n" + rjs
    render(html, height=64, css=css, script=js)

