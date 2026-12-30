"""MDIF Console — theme layer: every CSS and JS constant (skill: ui/theme.py)."""


FONT_LINK = ('<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
             '<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700'
             '&display=swap" rel="stylesheet">')


SIDE_CSS = r"""
/* ===== fixed sidebar layout ===== */
.topbar{position:fixed!important;left:0;top:0;bottom:0;width:232px;z-index:80;flex-direction:column!important;align-items:stretch!important;justify-content:flex-start;gap:10px;padding:16px 12px 14px;background:rgba(244,243,250,.92);backdrop-filter:blur(18px);-webkit-backdrop-filter:blur(18px);border-right:1px solid var(--line);border-bottom:none}
.topbar .brand{padding:2px 4px 12px;border-bottom:1px solid var(--line);margin-bottom:4px}
.topbar .nav{flex-direction:column;gap:4px;background:transparent;border:none;border-radius:0;padding:0}
.topbar .nav-btn{justify-content:flex-start;border-radius:10px;padding:10px 12px}
.topbar .nav-btn:hover{background:rgba(124,77,255,.08)}
.sfoot{margin-top:auto;font:700 9.5px var(--font);color:var(--mut);text-transform:uppercase;letter-spacing:.14em;padding:12px 4px 0;border-top:1px solid var(--line)}
main{margin:0 0 0 232px!important;max-width:1080px!important;padding:20px 26px 44px!important}
.jrow{cursor:pointer}
.rrow{display:flex;align-items:center;gap:14px;flex-wrap:wrap;padding:10px 13px;margin-bottom:8px;border-radius:12px;background:rgba(255,255,255,.6);border:1px solid var(--line)}
.jd-top{display:flex;align-items:center;gap:14px;margin:4px 0 10px}
.jd-h{display:flex;align-items:center;gap:8px;font:700 14px var(--font);color:var(--ink);margin:2px 0 10px}
@media(max-width:900px){
.topbar{width:60px;padding:12px 8px}
.topbar .brand>div,.topbar .sfoot{display:none}
.topbar .nav-btn{justify-content:center;font-size:0;gap:0;padding:11px 0}
.topbar .nav-btn svg{width:16px;height:16px}
main{margin-left:60px!important;padding:16px 14px 34px!important}
}
/* ===== tooltips ===== */
[data-tip]{position:relative}
[data-tip]:hover::after{content:attr(data-tip);position:absolute;bottom:calc(100% + 8px);left:50%;transform:translateX(-50%);background:#241B4D;color:#fff;font:600 11px/1.45 var(--font);padding:7px 11px;border-radius:9px;white-space:nowrap;max-width:340px;overflow:hidden;text-overflow:ellipsis;z-index:300;pointer-events:none;box-shadow:0 10px 30px rgba(20,14,50,.30)}
[data-tip]:hover::before{content:"";position:absolute;bottom:calc(100% + 3px);left:50%;transform:translateX(-50%);border:5px solid transparent;border-top-color:#241B4D;z-index:300;pointer-events:none}
"""


N_CSS = r"""
/* ============ MDIF console v3 — wireframe design system ============ */
:root{
  --navy:#131c2e; --navy2:#263452; --navy3:#9fb0d0;
  --blue:#2457d6; --blue-ink:#1d47b0; --blue-tint:#eef3ff; --blue-tint2:#e8eefc;
  --halo:#dbe6fd; --link:#5b8cff;
  --bg:#fff; --ink:#222; --muted:#526077; --muted2:#8b9ab8;
  --line:#cfd6e4; --line2:#dde2ec; --tray:#eef1f7; --headbg:#f4f6fb; --rowhover:#f8faff;
  --ok:#16803c; --okbg:#e7f6ec; --oklt:#7ee2a0;
  --err:#c62828; --errbg:#fdecec;
  --warn:#b45309; --warnbg:#fdf1e3; --amber:#ffd27d;
  --r:8px; --r-lg:14px;
}
*{box-sizing:border-box}
html,body{height:100%;margin:0;padding:0}
body{background:var(--bg);color:var(--ink);font-family:Inter,system-ui,-apple-system,sans-serif;font-size:14px}
#cloak{position:fixed;inset:0;background:var(--navy);color:#dbe3f4;display:flex;align-items:center;justify-content:center;font-size:15px;z-index:99;transition:opacity .28s ease}
#cloak.gone{opacity:0;pointer-events:none}
#app{display:flex;height:100vh;overflow:hidden}
/* ---------------- sidebar ---------------- */
#side{width:200px;flex:none;background:var(--navy);color:#dbe3f4;padding:16px 12px;display:flex;flex-direction:column;gap:6px;height:100vh;overflow-y:auto}
#side .logo{padding:10px;font-weight:700;font-size:15px;letter-spacing:.01em;margin-bottom:6px}
.nav-btn{display:flex;align-items:center;padding:10px;font-size:14px;background:none;border:0;border-radius:6px;color:inherit;font:inherit;font-weight:400;text-align:left;cursor:pointer;width:100%}
.nav-btn:hover{background:#1b2740}
.nav-btn.on{background:var(--blue);color:#fff}
.nav-btn svg{margin-right:6px}
/* ---------------- main ---------------- */
#main{flex:1;min-width:0;padding:22px 28px;display:flex;flex-direction:column;gap:16px;height:100vh;overflow-y:auto;-webkit-overflow-scrolling:touch}
.page-head{display:flex;justify-content:space-between;align-items:center}
.page-head h1{margin:0;font-size:24px;font-weight:600;letter-spacing:-.01em}
.sec{display:none;flex-direction:column;gap:16px}
.sec.on{display:flex}
/* ---------------- segmented control ---------------- */
.seg{display:inline-flex;align-self:flex-start;gap:4px;padding:4px;background:var(--tray);border-radius:14px}
.seg-btn{height:34px;padding:0 18px;border:0;border-radius:10px;font:inherit;font-size:13px;font-weight:500;background:transparent;color:var(--muted);cursor:pointer;box-shadow:none}
.seg-btn.on{background:#fff;color:var(--blue-ink);box-shadow:0 2px 8px rgba(16,24,40,.14)}
/* ---------------- cards & grids ---------------- */
.card{border:1px solid var(--line);border-radius:var(--r);padding:14px;display:flex;flex-direction:column;gap:8px}
.card-lg{border:1px solid var(--line);border-radius:var(--r-lg);padding:18px;display:flex;flex-direction:column;gap:12px}
.card h2{margin:0;font-size:15px;font-weight:600;display:flex;align-items:center;gap:2px}
.grid2{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
.grid3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}
.grid4{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}
.wizgrid{display:grid;grid-template-columns:minmax(0,1fr) 250px;gap:14px;align-items:start}
/* stats */
.stat .num{font-size:26px;font-weight:700;font-variant-numeric:tabular-nums}
.stat .lbl{font-size:12px;color:var(--muted)}
/* ---------------- tables ---------------- */
table.t{border-collapse:collapse;font-size:13px;width:100%}
table.t th{text-align:left;padding:7px 8px;border-bottom:1px solid var(--line2);background:var(--headbg);color:#475569;font-size:12px;font-weight:600}
table.t td{padding:7px 8px;border-bottom:1px solid var(--line2);vertical-align:middle}
table.t tbody tr:hover td{background:var(--rowhover)}
table.t a{color:var(--blue);text-decoration:none;cursor:pointer;font-weight:500}
.row-btn{cursor:pointer}
/* ---------------- pills ---------------- */
.pill{display:inline-block;padding:3px 10px;border-radius:999px;font-size:12px;font-weight:600;line-height:1.3}
.pill.ok{background:var(--okbg);color:var(--ok)}
.pill.err{background:var(--errbg);color:var(--err)}
.pill.run{background:var(--blue-tint2);color:var(--blue)}
.pill.warn{background:var(--warnbg);color:var(--warn)}
.pill.idle{background:#f1f3f6;color:#6b7280}
/* ---------------- buttons ---------------- */
.btn{display:inline-flex;align-items:center;justify-content:center;gap:2px;height:44px;padding:0 18px;border:1px solid var(--line);border-radius:var(--r);background:#fff;color:var(--ink);font:inherit;font-size:14px;font-weight:600;cursor:pointer;box-shadow:0 1px 2px rgba(16,24,40,.08);transition:box-shadow .15s,filter .15s}
.btn:hover{box-shadow:0 4px 12px rgba(36,87,214,.22);filter:brightness(.97)}
.btn:active{transform:scale(.98)}
.btn.primary{background:var(--blue);border-color:var(--blue);color:#fff}
.btn.sm{height:34px;padding:0 12px;font-size:13px}
.btn svg{margin-right:6px}
.btnrow{display:flex;gap:10px;flex-wrap:wrap}
/* ---------------- inputs ---------------- */
label.lbl{display:flex;flex-direction:column;gap:4px;font-size:13px;color:var(--ink)}
input,select,textarea{height:40px;border:1px solid var(--line);border-radius:10px;background:#fff;padding:0 12px;font:inherit;font-size:13px;color:var(--ink)}
textarea{height:auto;min-height:70px;padding:8px 12px;resize:vertical;font-family:ui-monospace,Menlo,Consolas,monospace;font-size:12px}
select{appearance:none;background-image:linear-gradient(45deg,transparent 50%,#475569 50%),linear-gradient(135deg,#475569 50%,transparent 50%);background-position:calc(100% - 18px) 17px,calc(100% - 13px) 17px;background-size:5px 5px;background-repeat:no-repeat;padding-right:32px}
input:focus,select:focus,textarea:focus{outline:3px solid #9db7f5;outline-offset:1px;border-color:var(--blue)}
.chk{display:flex;align-items:center;gap:8px;font-size:13px}
.chk input{height:16px;width:16px}
.filters{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}
/* ---------------- wizard stepper ---------------- */
.steps{display:flex;align-items:center;gap:10px;padding:14px 16px;background:#f6f8fc;border:1px solid var(--line2);border-radius:16px}
.stnum{width:34px;height:34px;line-height:30px;text-align:center;border-radius:50%;font-weight:700;font-size:14px;flex:none}
.stnum.done{background:var(--ok);color:#fff;border:0}
.stnum.cur{background:var(--blue);color:#fff;border:0;box-shadow:0 0 0 5px var(--halo)}
.stnum.todo{background:#fff;color:var(--muted);border:2px solid var(--line);line-height:30px}
.stlab{font-size:13px}
.stlab b{display:block}
.stlab span{font-size:11px;color:var(--muted)}
.stline{flex:1;height:3px;border-radius:3px;background:var(--line2)}
.stline.done{background:var(--ok)}
/* source-type cards */
.kindrow{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}
.kindcard{height:64px;display:flex;flex-direction:column;align-items:flex-start;justify-content:center;padding:0 12px;border:2px solid var(--line2);border-radius:10px;background:#fff;font:inherit;cursor:pointer;box-shadow:0 1px 2px rgba(16,24,40,.08)}
.kindcard.on{border-color:var(--blue);background:var(--blue-tint)}
.kindcard b{font-size:14px}
.kindcard span{font-size:11px;font-weight:400;color:var(--muted)}
.trigrow{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}
/* ---------------- live metadata panel ---------------- */
.meta-panel{background:var(--navy);color:#dbe3f4;border-radius:16px;padding:16px;font-size:13px;display:flex;flex-direction:column;gap:10px;position:sticky;top:0}
.mp-bar{height:8px;border-radius:8px;background:var(--navy2);overflow:hidden}
.mp-bar i{display:block;height:8px;border-radius:8px;background:var(--link);transition:width .4s}
.mp-row{display:flex;justify-content:space-between;padding:6px 0;border-bottom:1px solid var(--navy2)}
.mp-row .st-editing{color:var(--amber)}
.mp-row .st-pending{color:var(--muted2)}
.mp-row .st-done{color:var(--oklt)}
.mp-note{color:var(--navy3)}
/* ---------------- deploy tracker ---------------- */
.trk{display:flex;align-items:center;gap:12px;padding:9px 0;border-bottom:1px solid #e5e9f2}
.trk:last-child{border-bottom:0}
.tknum{width:28px;height:28px;line-height:28px;text-align:center;border-radius:50%;font-weight:700;font-size:13px;flex:none}
.tknum.done{background:var(--okbg);color:var(--ok)}
.tknum.cur{background:var(--blue-tint2);color:var(--blue)}
.tknum.wait{background:#f1f3f6;color:#6b7280}
.trk .tk-body{flex:1;font-size:14px}
.trk .tk-body span{font-size:12px;color:var(--muted)}
/* ---------------- log feed ---------------- */
.logfeed{background:var(--navy);color:#dbe3f4;border-radius:var(--r-lg);padding:14px;font-size:12px;font-family:ui-monospace,Menlo,Consolas,monospace;max-height:300px;overflow:auto;line-height:1.7}
.logfeed .ok{color:var(--oklt)}
.logfeed .err{color:#ff8a80}
.logfeed .warn{color:var(--amber)}
.logfeed .info{color:#9db7f5}
.logfeed .phase{color:#fff;font-weight:600}
.logfeed .plain{color:#dbe3f4}
/* ---------------- misc ---------------- */
pre.code{margin:0;font-size:12px;white-space:pre-wrap;font-family:ui-monospace,Menlo,Consolas,monospace;background:#f6f8fc;border:1px solid var(--line2);border-radius:10px;padding:12px;line-height:1.6}
.hint{font-size:12px;color:var(--muted)}
.errcard{border:1px solid var(--err);border-radius:var(--r);background:var(--errbg);color:var(--err);padding:12px 14px;font-size:13px}
.okline{color:var(--ok);font-weight:600}
.daycell{width:22px;display:inline-block;text-align:center}
/* toasts */
#toasts{position:fixed;right:18px;bottom:18px;display:flex;flex-direction:column;gap:8px;z-index:200}
.toast{background:#fff;border:1px solid var(--line);border-left:4px solid var(--blue);border-radius:10px;padding:10px 14px;font-size:13px;box-shadow:0 4px 16px rgba(16,24,40,.14);animation:tin .25s both}
.toast.err{border-left-color:var(--err)}
.toast.ok{border-left-color:var(--ok)}
@keyframes tin{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
/* tooltips */
[data-tip]{position:relative}
[data-tip]:hover::after{content:attr(data-tip);position:absolute;left:100%;top:50%;transform:translate(6px,-50%);background:var(--navy);color:#dbe3f4;padding:6px 10px;border-radius:8px;font-size:12px;white-space:nowrap;z-index:150;box-shadow:0 4px 12px rgba(0,0,0,.25)}
@media (max-width:900px){
  #side{width:60px;padding:12px 8px}
  #side .logo,.nav-btn span{display:none}
  .grid2,.grid3,.grid4,.filters{grid-template-columns:1fr}
  .wizgrid{grid-template-columns:1fr}
}
"""


N_ANIM = r"""
/* ---- v3 motion layer: entrances, hovers, micro-interactions ---- */
@keyframes secIn{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}
@keyframes fadeUp{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
@keyframes popIn{from{opacity:0;transform:scale(.94)}to{opacity:1;transform:scale(1)}}
@keyframes growBar{from{width:0}}
@keyframes growLineX{from{transform:scaleX(0)}}
@keyframes pulseRun{0%,100%{opacity:1}50%{opacity:.45}}
@keyframes spinIt{to{transform:rotate(360deg)}}
.sec.on{animation:secIn .22s cubic-bezier(.2,.7,.3,1)}
.page-head{animation:popIn .3s cubic-bezier(.2,.7,.3,1) both}
.card,.card-lg{transition:box-shadow .18s ease,transform .18s ease}
.card:hover,.card-lg:hover{transform:translateY(-2px);box-shadow:0 10px 24px rgba(9,14,26,.35)}
.grid4>*,.grid2>*{animation:fadeUp .3s ease both}
.grid4>*:nth-child(2),.grid2>*:nth-child(2){animation-delay:.04s}
.grid4>*:nth-child(3),.grid2>*:nth-child(3){animation-delay:.08s}
.grid4>*:nth-child(4),.grid2>*:nth-child(4){animation-delay:.12s}
.grid4>*:nth-child(5){animation-delay:.16s}
.stat{transition:transform .18s ease,background .18s ease}
.stat:hover{transform:translateY(-1px)}
.stat .num{animation:popIn .3s cubic-bezier(.2,.7,.3,1) both}
.btn{transition:transform .15s ease,box-shadow .18s ease,background .18s ease,filter .18s ease}
.btn:hover{transform:translateY(-1px)}
.btn:active{transform:translateY(0) scale(.98)}
.btn:focus-visible,.row-btn:focus-visible,.seg-btn:focus-visible,.nav-btn:focus-visible{outline:2px solid var(--blue);outline-offset:2px}
.seg-btn{transition:background .18s ease,color .18s ease,transform .15s ease}
.seg-btn:hover{transform:translateY(-1px)}
.seg-btn.on{animation:popIn .22s cubic-bezier(.2,.7,.3,1)}
.nav-btn{transition:background .18s ease,color .18s ease}
.nav-btn svg{transition:transform .18s ease}
.nav-btn:hover svg{transform:translateX(2px)}
.nav-btn.on svg{animation:popIn .25s ease}
#helpbtn svg{transition:transform .3s ease}
#helpbtn:hover svg{transform:rotate(90deg)}
.pill.run{animation:pulseRun 1.4s ease-in-out infinite}
.pill.ok,.pill.err,.pill.warn{animation:popIn .25s ease both}
.stnum{transition:background .2s ease,color .2s ease,box-shadow .2s ease}
.stnum.cur{animation:popIn .3s cubic-bezier(.2,.7,.3,1)}
.stnum.done{animation:popIn .25s ease both}
.stline{transition:transform .35s ease}
.stline.done{transform-origin:left center;animation:growLineX .5s cubic-bezier(.2,.7,.3,1) both}
.sec.stepgo .wizgrid{animation:wizInF .28s cubic-bezier(.2,.7,.3,1) both}
.sec.stepgo .steps{animation:fadeUp .18s ease both}
.sec.stepback .wizgrid{animation:wizInB .28s cubic-bezier(.2,.7,.3,1) both}
.sec.stepback .steps{animation:fadeUp .18s ease both}
.mp-bar i{animation:growBar .7s cubic-bezier(.2,.7,.3,1) both}
.meta-panel{animation:fadeUp .35s ease both}
.trk>*{animation:fadeUp .3s ease both}
.trk>*:nth-child(2){animation-delay:.05s}
.trk>*:nth-child(3){animation-delay:.1s}
.trk>*:nth-child(4){animation-delay:.15s}
.trk>*:nth-child(5){animation-delay:.2s}
.tknum.cur{animation:pulseRun 1.2s ease-in-out infinite}
.tknum.done{animation:popIn .25s ease both}
table.t tr{transition:background .15s ease}
table.t tbody tr:hover{background:rgba(36,87,214,.06)}
input,select,textarea{transition:border-color .18s ease,box-shadow .18s ease}
input:focus,select:focus,textarea:focus{box-shadow:0 0 0 3px rgba(36,87,214,.18)}
.kindcard{transition:transform .18s ease,box-shadow .18s ease,border-color .18s ease}
.kindcard:hover{transform:translateY(-2px)}
.kindcard.on{animation:popIn .25s ease both}
.chk input{transition:transform .15s ease}
.chk input:checked{transform:scale(1.08)}
.spin{animation:spinIt .8s linear;transform-box:fill-box;transform-origin:center}
.logfeed,.pre.code,.errcard{animation:fadeUp .35s ease both}
/* ---- key-value editors ---- */
.kvwrap{display:flex;flex-direction:column;gap:8px;padding:12px 12px 10px;border:1px solid var(--line);border-radius:var(--r-lg);background:var(--tray)}
.kvlbl{font-size:12px;font-weight:600;color:var(--muted);letter-spacing:.02em}
.kved{display:flex;flex-direction:column;gap:6px}
.kvrow{display:flex;gap:6px;align-items:center;animation:fadeUp .22s ease both}
.kvrow .kvkey{width:36%;min-width:110px;font-weight:600}
.kvrow .kvval{flex:1;min-width:0}
.kvx{flex:0 0 auto;padding:4px 7px;color:var(--muted)}
.kvx:hover{color:var(--err);border-color:var(--err)}
.kvempty{font-size:12px;color:var(--muted2);padding:2px 0}
.kvadd{align-self:flex-start}
.kvrow:hover{background:var(--rowhover);border-radius:var(--r)}
/* ---- v3 vibrancy layer: gradients, chips, ripples, staggered rows ---- */
/* sidebar */
#side{background:linear-gradient(180deg,#141f34,#101827 55%,#0d1322)}
#side .logo{background:linear-gradient(90deg,#8fb0ff,#4d7df2);-webkit-background-clip:text;background-clip:text;color:transparent;letter-spacing:.02em}
.nav-btn{position:relative;transition:background .18s ease,color .18s ease,transform .18s ease,box-shadow .18s ease}
.nav-btn:hover{transform:translateX(3px)}
.nav-btn.on{background:linear-gradient(90deg,var(--blue),#3f6fe0);box-shadow:0 6px 16px rgba(36,87,214,.35)}
.nav-btn.on::before{content:'';position:absolute;left:0;top:9px;bottom:9px;width:3px;border-radius:3px;background:#8fb0ff;box-shadow:0 0 10px rgba(143,176,255,.9)}
/* headings */
.page-head h1{background:linear-gradient(90deg,#0f1728,#2457d6 140%);-webkit-background-clip:text;background-clip:text;color:transparent}
/* cards */
.card,.card-lg{position:relative;overflow:hidden}
.card::before,.card-lg::before{content:'';position:absolute;left:0;right:0;top:0;height:3px;background:linear-gradient(90deg,var(--blue),#8fb0ff 55%,transparent);opacity:0;transition:opacity .25s ease}
.card:hover::before,.card-lg:hover::before{opacity:1}
.card:hover,.card-lg:hover{transform:translateY(-2px);box-shadow:0 12px 26px rgba(9,14,26,.10)}
/* stat cards */
.card.stat{padding:16px;border-radius:var(--r-lg);background:linear-gradient(180deg,#fbfcff,#fff)}
.card.stat .num{font-size:28px}
.grid4>.card.stat:nth-child(1) h2 svg{stroke:#2457d6}
.grid4>.card.stat:nth-child(2) h2 svg{stroke:#16803c}
.grid4>.card.stat:nth-child(3) h2 svg{stroke:#c62828}
.grid4>.card.stat:nth-child(4) h2 svg{stroke:#b45309}
/* table rows: staggered entrance + hover slide */
@keyframes rowIn{from{opacity:0;transform:translateY(5px)}to{opacity:1;transform:none}}
table.t tbody tr{animation:rowIn .28s cubic-bezier(.2,.7,.3,1) backwards}
table.t tbody tr:nth-child(2){animation-delay:.03s}
table.t tbody tr:nth-child(3){animation-delay:.06s}
table.t tbody tr:nth-child(4){animation-delay:.09s}
table.t tbody tr:nth-child(5){animation-delay:.12s}
table.t tbody tr:nth-child(6){animation-delay:.15s}
table.t tbody tr:nth-child(7){animation-delay:.18s}
table.t tbody tr:nth-child(8){animation-delay:.21s}
table.t tbody tr:nth-child(n+9){animation-delay:.24s}
table.t tbody tr{transition:transform .15s ease,background .15s ease}
table.t tbody tr:hover{transform:translateX(3px)}
table.t tbody tr:hover td{background:var(--blue-tint2)}
/* layer chips */
.lchip{display:inline-block;padding:2px 8px;margin-right:8px;border-radius:999px;font-size:10.5px;font-weight:700;text-transform:uppercase;letter-spacing:.05em;vertical-align:1px}
.lchip.bronze{background:#f6ecdb;color:#8a5a1c}
.lchip.silver{background:#eef1f6;color:#5c6b84}
.lchip.gold{background:#fdf0dd;color:#a16207}
.lchip.generator,.lchip.support{background:#eef3ff;color:#2457d6}
.lchip.other{background:#f1f3f6;color:#6b7280}
/* pills: gradient + status dot */
.pill::before{content:'';display:inline-block;width:6px;height:6px;border-radius:50%;background:currentColor;margin-right:6px;vertical-align:1px}
.pill.ok{background:linear-gradient(135deg,#e7f6ec,#dbf1e4)}
.pill.err{background:linear-gradient(135deg,#fdecec,#fbdcdc)}
.pill.run{background:linear-gradient(135deg,#eef3ff,#e2ebfd)}
.pill.warn{background:linear-gradient(135deg,#fdf1e3,#fbe9d2)}
/* buttons: gradient primary + ripple */
.btn{position:relative;overflow:hidden}
.btn.primary{background:linear-gradient(135deg,#2457d6,#3f6fe0);box-shadow:0 4px 12px rgba(36,87,214,.25)}
.btn.primary:hover{box-shadow:0 8px 20px rgba(36,87,214,.4)}
.ripple{position:absolute;border-radius:50%;background:rgba(255,255,255,.5);transform:scale(0);animation:rip .55s ease-out;pointer-events:none}
@keyframes rip{to{transform:scale(2.6);opacity:0}}
/* stepper */
.stline.done{background:linear-gradient(90deg,#2457d6,#8fb0ff)}
/* toasts: spring in */
.toast{animation:toastIn .32s cubic-bezier(.34,1.56,.64,1) both}
@keyframes toastIn{from{opacity:0;transform:translateX(26px)}to{opacity:1;transform:none}}
/* micro-hovers */
.kvrow{transition:transform .15s ease,background .15s ease}
.kvrow:hover{transform:translateX(2px)}
input:hover,select:hover,textarea:hover{border-color:#b9c6e8}
pre.code{transition:box-shadow .2s ease}
pre.code:hover{box-shadow:0 8px 20px rgba(9,14,26,.08)}
/* scrollbar */
#main::-webkit-scrollbar{width:10px}
#main::-webkit-scrollbar-track{background:transparent}
#main::-webkit-scrollbar-thumb{background:#cfd6e4;border-radius:8px;border:2px solid #fff}
#main::-webkit-scrollbar-thumb:hover{background:#aeb9d4}
/* jobs master-detail */
.jobs2col{display:grid;grid-template-columns:minmax(290px,350px) minmax(0,1fr);gap:16px;align-items:start}
.jlist{display:flex;flex-direction:column;gap:10px;position:sticky;top:8px}
.jlisthead{display:flex;justify-content:space-between;align-items:baseline}
.jlisthead b{font-size:15px}
.jsearch{height:38px;width:100%}
.chips{display:flex;flex-wrap:wrap;gap:6px}
.chip{height:28px;padding:0 12px;border-radius:999px;border:1px solid var(--line);background:#fff;color:var(--muted);font:inherit;font-size:12px;font-weight:600;cursor:pointer;transition:border-color .18s ease,color .18s ease,transform .18s ease,box-shadow .18s ease;text-transform:capitalize}
.chip:hover{border-color:var(--blue);color:var(--blue);transform:translateY(-1px)}
.chip.on{background:var(--blue);border-color:var(--blue);color:#fff;box-shadow:0 3px 10px rgba(36,87,214,.3)}
.jrows{display:flex;flex-direction:column;gap:6px;max-height:calc(100vh - 330px);overflow-y:auto;padding-right:3px}
.jitem{border:1px solid var(--line);border-radius:var(--r);padding:10px 12px;cursor:pointer;background:#fff;transition:border-color .18s ease,transform .18s ease,box-shadow .18s ease;animation:rowIn .28s cubic-bezier(.2,.7,.3,1) backwards}
.jitem:nth-child(2){animation-delay:.03s}
.jitem:nth-child(3){animation-delay:.06s}
.jitem:nth-child(4){animation-delay:.09s}
.jitem:nth-child(n+5){animation-delay:.12s}
.jitem:hover{border-color:var(--blue);transform:translateX(3px);box-shadow:0 6px 16px rgba(36,87,214,.12)}
.jitem.sel{border-color:var(--blue);background:var(--blue-tint2);box-shadow:inset 3px 0 0 var(--blue)}
.jitem.sel:hover{box-shadow:inset 3px 0 0 var(--blue),0 6px 16px rgba(36,87,214,.12)}
.jitem-top{display:flex;align-items:center;gap:2px;font-size:13.5px}
.jitem-top b{flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.jitem-sub{display:flex;justify-content:space-between;align-items:center;margin-top:6px;font-size:12px;color:var(--muted)}
.jdetail{display:flex;flex-direction:column;gap:14px;min-width:0}
.jempty{border:1.5px dashed var(--line);border-radius:var(--r-lg);padding:48px 20px;display:flex;flex-direction:column;align-items:center;gap:8px;color:var(--muted);text-align:center;background:var(--tray)}
.jempty b{font-size:15px;color:var(--ink)}
.jempty span{font-size:12.5px}
.spin-forever{color:var(--blue)}
.spin-forever svg{animation:spinIt 1.1s linear infinite}
@media (max-width:1080px){.jobs2col{grid-template-columns:1fr}}
body.remounting,body.remounting *{animation:none!important;transition:none!important}
@media (prefers-reduced-motion: reduce){*{animation:none!important;transition:none!important}}
"""


MOTION_CSS = r"""
/* ============ v3.2 motion + micro-interaction layer (jobs focus) ============ */
@keyframes jdIn{from{opacity:0;transform:translateY(12px) scale(.996)}to{opacity:1;transform:none}}
@keyframes mrip{to{transform:scale(2.4);opacity:0}}
@keyframes runGlow{0%,100%{box-shadow:0 0 0 1px rgba(91,140,255,.28),0 2px 10px rgba(36,87,214,.08)}50%{box-shadow:0 0 0 1px rgba(91,140,255,.55),0 4px 18px rgba(36,87,214,.16)}}
@keyframes floatY{0%,100%{transform:translateY(0)}50%{transform:translateY(-6px)}}
@keyframes logoPulse{0%,100%{transform:scale(1)}50%{transform:scale(1.18)}}
@keyframes growY{from{height:0}to{height:52%}}

/* page head: gradient rule draws in on every page */
.page-head{position:relative;padding-bottom:12px}
.page-head::after{content:'';position:absolute;left:0;bottom:0;height:2px;width:100%;border-radius:2px;
  background:linear-gradient(90deg,var(--blue),rgba(91,140,255,.05));transform-origin:left;
  animation:growLineX .55s cubic-bezier(.2,.8,.25,1) both}

/* sidebar: pulsing brand mark + active rail */
#side .logo{display:flex;align-items:center;gap:8px}
#side .logo::before{content:'';width:11px;height:11px;border-radius:4px;flex:0 0 auto;
  background:linear-gradient(135deg,var(--blue),#5b8cff);box-shadow:0 0 14px rgba(36,87,214,.55);
  animation:logoPulse 2.8s ease-in-out infinite}
.nav-btn{position:relative}
.nav-btn.on::before{content:'';position:absolute;left:0;top:50%;transform:translateY(-50%);
  width:3px;border-radius:0 3px 3px 0;background:#fff;animation:growY .32s cubic-bezier(.2,.8,.25,1) both}

/* cards + rows: pointer-follow spotlight */
.card,.card-lg,.stat,.jitem,.kindcard{position:relative}
.card::after,.card-lg::after,.stat::after,.jitem::after,.kindcard::after{content:'';position:absolute;inset:0;
  border-radius:inherit;pointer-events:none;opacity:0;transition:opacity .35s;
  background:radial-gradient(300px circle at var(--mx,50%) var(--my,50%),rgba(36,87,214,.08),transparent 46%)}
.card:hover::after,.card-lg:hover::after,.stat:hover::after,.jitem:hover::after,.kindcard:hover::after{opacity:1}

/* primary button: sheen sweep */
.btn.primary{position:relative;overflow:hidden}
.btn.primary::after{content:'';position:absolute;top:0;left:-75%;width:46%;height:100%;border-radius:0;
  background:linear-gradient(100deg,transparent,rgba(255,255,255,.35),transparent);
  transform:skewX(-18deg);transition:left .55s ease;pointer-events:none}
.btn.primary:hover::after{left:135%}

/* wizard kind cards: springy press */
.kindcard{transition:transform .24s cubic-bezier(.34,1.56,.64,1),border-color .2s,box-shadow .2s,background .2s}
.kindcard:hover{transform:translateY(-2px);box-shadow:0 8px 20px rgba(16,24,40,.12)}
.kindcard:active{transform:scale(.97)}
.kindcard.on{box-shadow:0 6px 18px rgba(36,87,214,.16),inset 0 0 0 1px rgba(36,87,214,.3)}

/* ---- jobs master-detail ---- */
.jobs2col{gap:18px}
.jlist{top:10px;background:linear-gradient(180deg,#ffffff,#fbfcff);border:1px solid var(--line2);
  border-radius:16px;padding:14px 14px 10px;box-shadow:0 10px 30px rgba(15,23,42,.08)}
.jlisthead b{font-size:15.5px;letter-spacing:-.01em}
.jlisthead .hint{font-variant-numeric:tabular-nums}
.chip{position:relative;overflow:hidden;display:inline-flex;align-items:center}
.chip::before{content:'';width:7px;height:7px;border-radius:50%;margin-right:6px;background:var(--dot,#c7cede);
  transition:transform .22s cubic-bezier(.34,1.56,.64,1),background .2s}
.chip:hover::before{transform:scale(1.3)}
.chip[data-k="all"]{--dot:#526077}
.chip[data-k="bronze"]{--dot:#c08a4a}
.chip[data-k="silver"]{--dot:#8b98c4}
.chip[data-k="gold"]{--dot:#d4a017}
.chip[data-k="generator"]{--dot:#2457d6}
.chip[data-k="support"]{--dot:#9aa7bd}
.chip.on::before{background:#fff}
.chip.on[data-k="bronze"]{background:linear-gradient(135deg,#b26e2e,#d29a55);border-color:transparent;box-shadow:0 3px 10px rgba(178,110,46,.3)}
.chip.on[data-k="silver"]{background:linear-gradient(135deg,#5b6ba8,#8794c4);border-color:transparent;box-shadow:0 3px 10px rgba(91,107,168,.3)}
.chip.on[data-k="gold"]{background:linear-gradient(135deg,#a16207,#d4a017);border-color:transparent;box-shadow:0 3px 10px rgba(161,98,7,.3)}
.chip.on[data-k="generator"]{background:linear-gradient(135deg,#2457d6,#5b8cff);border-color:transparent;box-shadow:0 3px 10px rgba(36,87,214,.3)}
.chip.on[data-k="support"],.chip.on[data-k="all"]{background:linear-gradient(135deg,#2457d6,#3f6fe0);border-color:transparent;box-shadow:0 3px 10px rgba(36,87,214,.3)}
.jitem{overflow:hidden;flex-shrink:0}
.jitem:hover{transform:translateX(3px) translateY(-1px)}
.jitem:active{transform:scale(.985)}
.jitem.sel{background:linear-gradient(135deg,var(--blue-tint2),#f6f9ff)}
.jitem.has-run{animation:runGlow 2.2s ease-in-out infinite}
.jrows{padding-right:5px}
.jrows::-webkit-scrollbar{width:7px}
.jrows::-webkit-scrollbar-track{background:transparent}
.jrows::-webkit-scrollbar-thumb{background:#cfd6e4;border-radius:8px}
.jrows::-webkit-scrollbar-thumb:hover{background:#aeb9d4}

/* detail pane: staggered entrance + sticky action bar */
.jdetail>*{animation:jdIn .4s cubic-bezier(.2,.8,.25,1) both}
.jdetail>*:nth-child(2){animation-delay:.05s}
.jdetail>*:nth-child(3){animation-delay:.09s}
.jdetail>*:nth-child(4){animation-delay:.13s}
.jdetail>*:nth-child(n+5){animation-delay:.17s}
.jdetail .btnrow{position:sticky;top:0;z-index:6;margin:-4px 0 2px;padding:9px 2px;
  background:#fff;border-bottom:1px solid var(--line2)}
.jempty svg{animation:floatY 3.2s ease-in-out infinite}
.jdetail .stat{overflow:hidden;padding-top:15px}
.jdetail .stat::before{content:'';position:absolute;left:0;top:0;right:0;height:3px;
  border-radius:3px 3px 0 0;background:linear-gradient(90deg,var(--blue),rgba(91,140,255,.15));opacity:.85}

/* keyboard hints in the list footer */
.kbd-hints{float:right;display:inline-flex;gap:4px;align-items:center;margin-top:1px}
.kbd-hints kbd{font:600 10px Inter,system-ui,sans-serif;border:1px solid var(--line2);border-bottom-width:2px;
  border-radius:5px;padding:1px 5px;background:#fff;color:var(--muted)}

/* overlay ripples (chips / nav / seg) */
.mrip{position:absolute;border-radius:50%;pointer-events:none;transform:scale(0);animation:mrip .55s ease-out forwards}

/* push-driven re-renders: silence entrance animations (no flicker on refresh) */
body.pushquiet #main *{animation:none!important;transition:none!important}
body.pushquiet #toasts *{animation:toastIn .32s cubic-bezier(.34,1.56,.64,1) both!important}
/* live skeleton loader (job detail + boot cloak) */
.sklwrap{display:flex;flex-direction:column;gap:10px;width:100%;max-width:440px}
.skl{position:relative;overflow:hidden;background:var(--tray);border-radius:8px;
  animation:sklp 1.7s ease-in-out infinite}
@keyframes sklp{0%,100%{opacity:.55}50%{opacity:.85}}
.skl-ring{display:inline-block;width:24px;height:24px;border-radius:50%;flex:none;
  border:3px solid var(--halo);border-top-color:var(--blue);animation:spinIt .8s linear infinite}
.cloin{display:flex;align-items:center;gap:12px;font-size:15px}
.cloin .dots{margin-left:2px}
.cloin .dots i{font-style:normal;animation:dotp 1.2s infinite}
.cloin .dots i:nth-child(2){animation-delay:.2s}
.cloin .dots i:nth-child(3){animation-delay:.4s}
@keyframes dotp{0%,60%,100%{opacity:.2}30%{opacity:1}}
/* page-switch crossfade: applied to #main itself, so the push-driven
   pushquiet rule (#main *) can never kill it */
#main.ptx{animation:pageIn .26s ease}
@keyframes pageIn{from{opacity:.3}to{opacity:1}}
.sec.on,.page-head,.page-head::after,.grid2>*,.grid4>*,.stat .num,.pill.ok,.pill.err,.pill.warn,.card,.card-lg,.jitem,.jdetail>*,table.t tbody tr,.meta-panel,.mp-bar i,.kvrow,.logfeed,.errcard,.trk>*,.tknum.done,.stnum,.stline.done,.kindcard.on,.seg-btn.on{animation:none!important}
.jitem.has-run{animation:runGlow 2.2s ease-in-out infinite!important}

/* ---- motion v4: choreographed entrances, gated behind body.anim (user navigation only — background pushes can never replay them) ---- */
body.anim .sec.on{animation:secIn .32s cubic-bezier(.2,.8,.2,1) both!important}
body.anim .page-head{animation:pageHeadIn .42s cubic-bezier(.2,.8,.2,1) both!important}
@keyframes pageHeadIn{from{opacity:0;transform:translateY(-6px)}to{opacity:1;transform:none}}
body.anim table.t tbody tr{animation:rowIn .36s ease both!important}
body.anim table.t tbody tr:nth-child(1){animation-delay:.03s!important}
body.anim table.t tbody tr:nth-child(2){animation-delay:.06s!important}
body.anim table.t tbody tr:nth-child(3){animation-delay:.09s!important}
body.anim table.t tbody tr:nth-child(4){animation-delay:.12s!important}
body.anim table.t tbody tr:nth-child(5){animation-delay:.15s!important}
body.anim table.t tbody tr:nth-child(n+6){animation-delay:.18s!important}
body.anim .grid2>*,body.anim .grid4>*{animation:fadeUp .42s cubic-bezier(.2,.8,.2,1) both!important}
body.anim .grid2>:nth-child(2),body.anim .grid4>:nth-child(2){animation-delay:.05s!important}
body.anim .grid2>:nth-child(3),body.anim .grid4>:nth-child(3){animation-delay:.1s!important}
body.anim .grid4>:nth-child(4){animation-delay:.15s!important}
body.anim .jdetail>*{animation:jdIn .34s ease both!important}
body.anim .jdetail>:nth-child(2){animation-delay:.05s!important}
body.anim .jdetail>:nth-child(3){animation-delay:.1s!important}
body.anim .jdetail>:nth-child(n+4){animation-delay:.14s!important}
body.anim .jrows .jitem{animation:rowIn .3s ease both!important}
body.anim .jrows .jitem:nth-child(1){animation-delay:.02s!important}
body.anim .jrows .jitem:nth-child(2){animation-delay:.05s!important}
body.anim .jrows .jitem:nth-child(3){animation-delay:.08s!important}
body.anim .jrows .jitem:nth-child(4){animation-delay:.11s!important}
body.anim .jrows .jitem:nth-child(n+5){animation-delay:.14s!important}
body.anim .stat .num{animation:popIn .4s cubic-bezier(.34,1.56,.64,1) both!important}

/* ---- micro-interactions: transition-based (transitions never replay on re-render) ---- */
.btn{position:relative;overflow:hidden;transition:transform .14s cubic-bezier(.34,1.56,.64,1),box-shadow .18s ease,filter .18s ease,background .18s ease}
.btn:hover{transform:translateY(-1px);box-shadow:0 4px 14px rgba(36,87,214,.22);filter:saturate(1.05)}
.btn:active{transform:translateY(0) scale(.97)}
.nav-btn{transition:background .18s ease,color .18s ease,transform .16s cubic-bezier(.2,.8,.2,1)}
.nav-btn:hover{transform:translateX(3px)}
.nav-btn:active{transform:translateX(3px) scale(.98)}
.card,.card-lg{transition:transform .22s cubic-bezier(.2,.8,.2,1),box-shadow .22s ease,border-color .22s ease}
.card:hover,.card-lg:hover{transform:translateY(-2px);box-shadow:0 10px 26px rgba(19,28,46,.09);border-color:var(--halo)}
.stat:hover .num{color:var(--blue)}
.pill{transition:transform .15s cubic-bezier(.34,1.56,.64,1)}
.jitem:hover .pill{transform:scale(1.05)}
.chip{transition:transform .13s cubic-bezier(.34,1.56,.64,1),background .18s ease,box-shadow .18s ease,color .18s ease}
.chip:hover{transform:translateY(-1px)}
.chip:active{transform:scale(.94)}
.seg-btn{transition:background .18s ease,color .18s ease,box-shadow .18s ease}
.seg-btn:hover{box-shadow:0 2px 8px rgba(19,28,46,.10)}
table.t tbody tr{transition:background .16s ease}
table.t tbody tr:hover{background:var(--rowhover)}
a{transition:color .15s ease}
/* polish: depth, type, focus, selection */
.card{box-shadow:0 1px 2px rgba(19,28,46,.05)}
.num{font-variant-numeric:tabular-nums}
::selection{background:var(--halo)}
:focus-visible{outline:2px solid var(--blue);outline-offset:2px}
/* ambient (static elements only — never recreated, so they never replay) */
.page-head h1{background:linear-gradient(90deg,var(--navy),var(--blue),var(--navy));background-size:200% auto;-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent;animation:gradShift 7s linear infinite!important}
@keyframes gradShift{to{background-position:200% center}}
/* direction-aware wizard steps + job-detail tab change (user-driven only) */
@keyframes wizInF{from{opacity:0;transform:translateX(22px)}to{opacity:1;transform:none}}
@keyframes wizInB{from{opacity:0;transform:translateX(-22px)}to{opacity:1;transform:none}}
.jdetail.tabgo>*{animation:fadeUp .3s cubic-bezier(.2,.7,.3,1) both!important}
.jdetail.tabgo>:nth-child(2){animation-delay:.04s!important}
.jdetail.tabgo>:nth-child(3){animation-delay:.08s!important}
.jdetail.tabgo>:nth-child(n+4){animation-delay:.12s!important}
/* micro-polish: focus rings, stepper, remove-buttons, kv editors */
.lbl input,.lbl select,.lbl textarea,.kvwrap input{transition:border-color .16s ease,box-shadow .16s ease}
.lbl input:focus,.lbl select:focus,.lbl textarea:focus,.kvwrap input:focus{border-color:var(--blue);box-shadow:0 0 0 3px var(--blue-tint2);outline:none}
.stnum,.stline{transition:background .3s ease,color .3s ease,box-shadow .3s ease,border-color .3s ease}
.stnum.cur{box-shadow:0 0 0 4px var(--blue-tint2)}
.xbtn{transition:transform .14s cubic-bezier(.34,1.56,.64,1),color .15s ease,background .15s ease}
.xbtn:hover{transform:rotate(8deg) scale(1.08)}
.rc{transition:border-color .18s ease,box-shadow .18s ease}
.rc:hover{border-color:var(--halo)}
.krow{transition:background .14s ease}
.krow:hover{background:var(--rowhover)}
/* wizard v6: write-mode chips, toggles, schedule builder, review redesign */
.lbltop{font-size:11.5px;font-weight:700;color:var(--muted);text-transform:uppercase;letter-spacing:.05em}
.wm-chip{flex:1;min-width:110px;padding:8px 10px;border:1.5px solid var(--line2);border-radius:10px;background:var(--surface);cursor:pointer;font:inherit;font-size:12.5px;font-weight:700;color:var(--ink);transition:border-color .16s ease,background .16s ease,box-shadow .16s ease,transform .16s ease;text-align:left}
.wm-chip small{display:block;font-weight:500;color:var(--muted);font-size:11px;margin-top:2px}
.wm-chip:hover{transform:translateY(-1px);box-shadow:0 2px 8px rgba(36,87,214,.12)}
.wm-chip.on{border-color:var(--blue);background:var(--blue-tint2)}
.tglbtn{display:flex;align-items:center;gap:10px;width:100%;padding:9px 12px;border:1px solid var(--line2);border-radius:10px;background:var(--surface);font:inherit;font-size:13px;font-weight:600;color:var(--ink);cursor:pointer;text-align:left;transition:border-color .16s ease,background .16s ease,box-shadow .16s ease}
.tglbtn:hover{box-shadow:0 0 0 3px var(--blue-tint2)}
.tglbtn .knob{width:30px;height:17px;border-radius:999px;background:var(--line2);position:relative;flex:none;transition:background .18s ease}
.tglbtn .knob::after{content:'';position:absolute;top:2px;left:2px;width:13px;height:13px;border-radius:50%;background:#fff;box-shadow:0 1px 2px rgba(19,28,46,.25);transition:transform .18s cubic-bezier(.34,1.56,.64,1)}
.tglbtn.on{border-color:var(--blue-tint2);background:var(--blue-tint2)}
.tglbtn.on .knob{background:var(--blue)}
.tglbtn.on .knob::after{transform:translateX(13px)}
.schedline{display:flex;align-items:center;gap:4px;padding:10px 12px;border-radius:10px;background:var(--blue-tint2);color:var(--blue-ink);font-size:13px;font-weight:600;margin-top:12px}
.revhero{display:flex;align-items:center;gap:14px}
.revicon{width:52px;height:52px;border-radius:14px;background:var(--blue-tint2);color:var(--blue);display:flex;align-items:center;justify-content:center;flex:none}
.revname{font-size:20px;font-weight:800;letter-spacing:-.01em}
.revsub{color:var(--muted);font-size:13px;margin-top:2px}
.revbadge{flex:none;font-size:12px;font-weight:700;color:var(--blue);background:var(--blue-tint2);border-radius:999px;padding:7px 13px}
.revrow{display:flex;gap:10px;align-items:flex-start;padding:10px 2px;border-bottom:1px dashed var(--line)}
.revrow:last-child{border-bottom:none}
.revico{width:32px;height:32px;border-radius:9px;background:var(--blue-tint2);display:flex;align-items:center;justify-content:center;flex:none;margin-top:1px}
.revrow b{font-size:13.5px}
.revrow .hint{margin:2px 0 0}
.revchips{display:flex;gap:6px;margin-top:6px;flex-wrap:wrap}
.rchip{font-size:11px;font-weight:700;padding:3px 9px;border-radius:999px;background:var(--blue-tint2);color:var(--blue-ink)}
.rchip.ok{background:var(--okbg);color:var(--ok)}
.rchip.mut{background:var(--bg);color:var(--muted)}
.rchip.warn2{background:var(--warnbg);color:var(--warn)}
.mfile{border:1px solid var(--line);border-radius:10px;margin-bottom:8px;overflow:hidden;transition:border-color .16s ease}
.mfile:hover{border-color:var(--line2)}
.mfile summary{cursor:pointer;list-style:none;display:flex;align-items:center;gap:8px;padding:9px 12px;font-size:13px;font-weight:600;transition:background .15s ease}
.mfile summary::-webkit-details-marker{display:none}
.mfile summary:hover{background:var(--rowhover)}
.mfile summary svg{transition:transform .2s ease}
.mfile[open] summary svg{transform:rotate(90deg)}
.sec.stepgo .revhero{animation:pageHeadIn .42s cubic-bezier(.2,.8,.2,1) both!important}
.sec.stepgo .revrow{animation:revIn .32s cubic-bezier(.2,.8,.2,1) both!important}
.sec.stepgo .revrow:nth-child(2){animation-delay:.04s!important}
.sec.stepgo .revrow:nth-child(3){animation-delay:.08s!important}
.sec.stepgo .revrow:nth-child(4){animation-delay:.12s!important}
.sec.stepgo .revrow:nth-child(n+5){animation-delay:.16s!important}
.sec.stepgo .mfile{animation:fadeUp .28s ease both!important}
.sec.stepgo .mfile:nth-of-type(2){animation-delay:.05s!important}
.sec.stepgo .mfile:nth-of-type(n+3){animation-delay:.09s!important}
@keyframes revIn{from{opacity:0;transform:translateX(16px)}to{opacity:1;transform:none}}
/* ---- v7: comfortable padding on every button-ish control ---- */
.btn{height:44px;padding:0 20px;line-height:1.3;white-space:nowrap}
.btn.sm{height:36px;padding:0 14px}
.btn svg{margin-right:7px}
.kindcard{height:auto;min-height:64px;padding:10px 14px;line-height:1.35}
.kindcard b{font-size:13.5px;line-height:1.3}
.kindcard span{font-size:11px;line-height:1.4;margin-top:3px}
.wm-chip{padding:10px 12px;line-height:1.35}
.wm-chip small{font-size:11px;line-height:1.4;margin-top:3px}
.chip{height:30px;padding:0 14px;line-height:1;white-space:nowrap}
.seg-btn{padding:0 18px;line-height:1.2;white-space:nowrap}
.nav-btn{padding:11px 12px;line-height:1.35}
.tglbtn{padding:11px 14px;line-height:1.4}
.rchip{padding:4px 11px;line-height:1.4;white-space:nowrap}
/* ---- v7: review step layout rework ---- */
.card-lg.revhero{padding:20px 22px;gap:16px;background:linear-gradient(135deg,#fff 55%,var(--blue-tint2));border-color:var(--blue-tint2)}
.revname{font-size:21px}
.revbadge{padding:8px 15px;box-shadow:0 2px 8px rgba(36,87,214,.14)}
.card-lg>h2{margin:0;font-size:15px;letter-spacing:-.01em;display:flex;align-items:center;gap:8px}
.card-lg>h2 svg{flex:none}
.revrow{padding:12px 10px;border-bottom:1px dashed transparent;border-radius:12px;transition:background .16s ease,transform .18s cubic-bezier(.2,.8,.2,1)}
.revrow:hover{background:var(--rowhover);transform:translateX(2px)}
.revrow+.revrow{border-top-color:transparent}
.revico{width:34px;height:34px;border-radius:10px}
.revrow b{font-size:14px}
.revrow .hint{margin:3px 0 0;line-height:1.5}
.revchips{gap:7px;margin-top:8px}
.mfile{margin-bottom:10px}
.mfile summary{padding:11px 14px;gap:10px}
.mfile[open]{border-color:var(--blue-tint2);box-shadow:0 4px 14px rgba(36,87,214,.08)}
"""


DS_CSS = N_CSS + N_ANIM + MOTION_CSS


PUSH_JS = r"""
(function(){
'use strict';
var d = window.__P__ || {};
try{ window.parent.__mdifLatest = d; }catch(e){}
var tries = 0;
function deliver(){
  try{
    var c = window.parent.__mdifCanvas;
    if(c && c.__push){ c.__push(d); return true; }
  }catch(e){}
  return false;
}
if(!deliver()){
  var iv = setInterval(function(){
    tries++;
    if(deliver() || tries > 40) clearInterval(iv);
  }, 120);
}
})();
"""


N_A_JS = r"""
'use strict';
(function(){
var D = window.__D__ || {v:0, meta:{notebooks:[], sources:{}}};

/* ---------------- icons (lucide paths) ---------------- */
var IC = __ICONS__;
function icon(n, c, sz){
  sz = sz || 16;
  return '<svg width="'+sz+'" height="'+sz+'" viewBox="0 0 24 24" fill="none" stroke="'+
    (c || 'currentColor')+'" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '+
    'style="vertical-align:-3px;flex:none;margin-right:6px"><path d="'+(IC[n] || IC.info)+'"/></svg>';
}
function esc(s){
  return String(s === null || s === undefined ? '' : s)
    .replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

/* ---------------- state ---------------- */
var S = {
  page: null, range: 'd7',
  jf: 'all', jsearch: '', jt: 'runs', jlayer: 'all', jsel: null,
  dxtab: 'dx', vtab: 'history', verSel: null,
  runSel: null, M: null, mts: 0, booted: false
};
var PAGES = {
  overview: 'Overview', wizard: 'New ingestion', deploy: 'New ingestion',
  jobs: 'Jobs', diagnosis: 'AI diagnosis', versions: 'Versions', help: 'Help'
};

/* ---------------- bridge to Streamlit ---------------- */
function _bridge(label, value){
  try{
    var doc = window.parent.document;
    var target = null;
    var blocks = doc.querySelectorAll('div[data-testid="stTextInput"]');
    for (var i = 0; i < blocks.length; i++){
      var lbl = (blocks[i].textContent || '').replace(/^\s+|\s+$/g, '');
      if (lbl === label || lbl.indexOf(label) >= 0){
        target = blocks[i].querySelector('input');
        if (target){ break; }
      }
    }
    if (!target){ target = doc.querySelector('input[aria-label="'+label+'"]'); }
    if (!target){ try{ console.log('bridge miss: ' + label); }catch(e2){} return false; }
    var proto = target.constructor && target.constructor.prototype;
    var desc = proto && Object.getOwnPropertyDescriptor(proto, 'value');
    if (desc && desc.set){ desc.set.call(target, value); }
    else { target.value = value; }
    target.dispatchEvent(new Event('input', {bubbles: true}));
    target.dispatchEvent(new Event('change', {bubbles: true}));
    var host = null;
    try{ host = target.closest('[data-testid="stForm"]') || target.closest('form'); }catch(e3){}
    var btn = null;
    if (host){ btn = host.querySelector('button[type="submit"]') || host.querySelector('button'); }
    if (!btn){
      var frms = doc.querySelectorAll('[data-testid="stForm"], form');
      for (var f = 0; f < frms.length; f++){
        if (frms[f].contains && frms[f].contains(target)){
          btn = frms[f].querySelector('button[type="submit"]') || frms[f].querySelector('button');
          break;
        }
      }
    }
    if (!btn){ try{ console.log('bridge btn miss: ' + label); }catch(e4){} return true; }
    setTimeout(function(){
      btn.dispatchEvent(new MouseEvent('click', {bubbles: true, cancelable: true}));
    }, 50);
    return true;
  }catch(e){ try{ console.log('bridge err: ' + label + ' ' + e); }catch(e5){} return false; }
}
function nav(p){ if (PAGES[p]){ S.page = p; render(); } _bridge('__nav__', p); }
function jobAct(a){ _bridge('__job_action__', a); }
function refreshJobs(){ _bridge('__refresh__', 'jobs'); }

/* ---------------- iframe auto-fit ---------------- */
var _lastH = 0;
function fit(){
  try{
    var h = 0;
    try{ h = Math.floor((window.parent.innerHeight - 12) / 4) * 4; }catch(e){ h = 800; }
    if (!h || h === _lastH){ return; }
    _lastH = h;
    var fr = window.frameElement;
    if (fr){ fr.style.height = h + 'px'; fr.setAttribute('height', h); }
    var n = fr && fr.parentElement, i = 0;
    while (n && i < 4){
      n.style.height = h + 'px';
      try{
        n.style.setProperty('min-height', h + 'px', 'important');
        n.style.setProperty('flex', '0 0 ' + h + 'px', 'important');
      }catch(e){}
      if (n.getAttribute && n.getAttribute('data-testid') === 'stElementContainer'){ break; }
      n = n.parentElement; i++;
    }
  }catch(e){}
}

/* ---------------- utils ---------------- */
function pill(st){
  var cls = {SUCCESS:'ok', FAILED:'err', RUNNING:'run', PENDING:'run', CANCELED:'idle',
             CANCELLED:'idle', TIMEOUT:'warn', SKIPPED:'idle'}[st] || 'idle';
  var tx = st || '—';
  return '<span class="pill '+cls+'">'+esc(tx)+'</span>';
}
function statPill(st, okw){
  if (st === 'SUCCESS'){ return '<span class="pill ok">'+icon('ok','var(--ok)',13)+'</span>'; }
  if (st === 'FAILED'){ return '<span class="pill err">'+icon('fail','var(--err)',13)+'</span>'; }
  return '<span class="pill idle">'+esc(st || '—')+'</span>';
}
function el(id){ return document.getElementById(id); }
function sec(id){
  var s = el(id);
  var secs = document.querySelectorAll('.sec');
  for (var i = 0; i < secs.length; i++){
    var on = secs[i] === s;
    if (on && !secs[i].classList.contains('on')){ secs[i].classList.add('on'); }
    else if (!on && secs[i].classList.contains('on')){ secs[i].classList.remove('on'); }
  }
}
function setHTML(root, h){
  if (!root){ return; }
  if (root.__lh === h){ return; }
  root.__lh = h;
  var ae = document.activeElement;
  var fk = null, fs = 0, fo = 0;
  if (ae && ae.getAttribute && root.contains && root.contains(ae) && ae !== root){
    fk = ae.getAttribute('data-tk') || ae.getAttribute('data-k') || (ae.id || null);
    if (ae.selectionStart != null){ try{ fs = ae.selectionStart; fo = ae.selectionEnd; }catch(e0){} }
  }
  var keep = Array.prototype.map.call(root.querySelectorAll('.jrows,.logfeed'), function(n){ return n.scrollTop; });
  root.innerHTML = h;
  Array.prototype.forEach.call(root.querySelectorAll('.jrows,.logfeed'), function(n, i){
    n.scrollTop = n.classList.contains('logfeed') ? n.scrollHeight : (keep[i] || 0);
  });
  if (fk){
    var ne = null;
    try{
      ne = root.querySelector('[data-tk="' + fk + '"]') || root.querySelector('[data-k="' + fk + '"]') || root.querySelector('#' + fk);
    }catch(e1){}
    if (ne){
      try{ ne.focus(); if (ne.setSelectionRange && fs){ ne.setSelectionRange(fs, fo); } }catch(e2){}
    }
  }
}
function toasts(list){
  var t = el('toasts'); if (!t){ return; }
  var h = '';
  (list || []).forEach(function(x){
    h += '<div class="toast '+(x.cls || '')+'">'+esc(x.txt)+'</div>';
  });
  if (t.__lh === h){ return; }
  t.__lh = h;
  t.innerHTML = h;
}
function seg(id, opts, cur){
  var h = '<div class="seg" id="'+id+'">';
  opts.forEach(function(o){
    h += '<button class="seg-btn'+(o.k === cur ? ' on' : '')+'" data-seg="'+o.k+'">'+esc(o.t)+'</button>';
  });
  return h + '</div>';
}
function durSec(v){
  if (typeof v === 'number'){ return isFinite(v) ? v / 1000 : 0; }
  if (typeof v !== 'string'){ return 0; }
  var m = v.match(/^(\d+)h\s*(\d+)m/); if (m){ return (+m[1]) * 3600 + (+m[2]) * 60; }
  m = v.match(/^(\d+)m\s*(\d+)s/); if (m){ return (+m[1]) * 60 + (+m[2]); }
  m = v.match(/^(\d+)s$/); if (m){ return +m[1]; }
  return 0;
}
function fmtDur(v){
  if (typeof v === 'string'){ return (v && v.indexOf('NaN') < 0 && v !== '\u2014') ? v : '\u2014'; }
  if (typeof v !== 'number' || !isFinite(v) || v < 0){ return '\u2014'; }
  var s = Math.round(v / 1000), m = Math.floor(s / 60);
  if (m < 1){ return s + 's'; }
  if (m < 60){ return m + 'm ' + (s % 60) + 's'; }
  return Math.floor(m / 60) + 'h ' + (m % 60) + 'm';
}

/* ------- client-side wizard validation + instant navigation (no reload) ------- */
function paramsOk(s){
  if (!s || !String(s).trim()){ return true; }
  try{ JSON.parse(String(s)); return true; }catch(e){ return false; }
}
function cronExpr(M){
  var fr = M.freq || 'daily';
  if (fr === 'hourly'){
    var n = parseInt(M.rh, 10); if (!(n > 0)){ n = 1; } if (n > 23){ n = 23; }
    return '0 0 0/' + n + ' * * ?';
  }
  var tp = String(M.rtime || '06:00').split(':');
  var hh = parseInt(tp[0], 10); if (!(hh >= 0 && hh < 24)){ hh = 6; }
  var mm = parseInt(tp[1], 10); if (!(mm >= 0 && mm < 60)){ mm = 0; }
  if (fr === 'weekly'){
    var days = (M.wdays || []).length ? M.wdays.slice() : ['MON'];
    return '0 ' + mm + ' ' + hh + ' ? * ' + days.join(',');
  }
  return '0 ' + mm + ' ' + hh + ' * * ?';
}
function syncCron(M){ M.cron = cronExpr(M); }
function scheduleText(M){
  var fr = M.freq || 'daily', tz = M.tz || 'Asia/Kolkata';
  if (fr === 'hourly'){
    var n = parseInt(M.rh, 10) || 1;
    return 'Runs every ' + n + (n === 1 ? ' hour' : ' hours') + ' (' + tz + ')';
  }
  if (fr === 'weekly'){
    var days = (M.wdays || []).length ? M.wdays : ['MON'];
    return 'Runs ' + days.join(', ') + ' at ' + (M.rtime || '06:00') + ' (' + tz + ')';
  }
  return 'Runs every day at ' + (M.rtime || '06:00') + ' (' + tz + ')';
}
function deriveCron(M){
  var f = String(M.cron || '').trim().split(/\s+/);
  if (f.length >= 6){
    var hs = f[2];
    if (hs && hs.indexOf('/') > 0){
      var st = parseInt(hs.split('/')[1], 10);
      if (st > 0){ M.freq = 'hourly'; M.rh = st; return; }
    }
    var hh = (f[2] === '*' || f[2] === '?') ? NaN : parseInt(f[2], 10);
    var mm = (f[1] === '*' || f[1] === '?') ? NaN : parseInt(f[1], 10);
    if (!isNaN(hh) && !isNaN(mm)){
      M.rtime = ('0' + hh).slice(-2) + ':' + ('0' + mm).slice(-2);
      var last = String(f[f.length - 1] || '').toUpperCase();
      if (/^(MON|TUE|WED|THU|FRI|SAT|SUN)/.test(last)){
        M.freq = 'weekly';
        M.wdays = last.split(',').filter(function(d){ return ['MON','TUE','WED','THU','FRI','SAT','SUN'].indexOf(d) >= 0; });
        if (!M.wdays.length){ M.wdays = ['MON']; }
        return;
      }
      M.freq = 'daily';
      return;
    }
  }
  M.freq = 'daily';
  M.rtime = M.rtime || '06:00';
}
function cronOk(c){
  var f = String(c || '').trim().split(/\s+/);
  if (f.length < 6 || f.length > 7){ return false; }
  for (var i = 0; i < f.length; i++){ if (!/^[0-9A-Za-z*,\-\/?]+$/.test(f[i])){ return false; } }
  return true;
}
function countUp(root){
  var nums = root.querySelectorAll('.stat .num');
  for (var i = 0; i < nums.length; i++){
    var n = nums[i];
    var target = parseFloat(n.textContent);
    if (isNaN(target)){ continue; }
    var suf = n.textContent.replace(/^-?[0-9.,]+/, '');
    if (n.__cu === n.textContent){ continue; }
    n.__cu = n.textContent;
    var dec = (target % 1 !== 0) ? 1 : 0;
    (function(n, target, suf, dec){
      var t0 = null;
      function step(ts){
        if (!t0){ t0 = ts; }
        var p = Math.min(1, (ts - t0) / 600);
        var v = target * (1 - Math.pow(1 - p, 3));
        n.textContent = v.toFixed(dec) + suf;
        if (p < 1){ requestAnimationFrame(step); }
      }
      requestAnimationFrame(step);
    })(n, target, suf, dec);
  }
}
function wizValidate(step, M){
  if (step === 1){
    if (!/^[a-z][a-z0-9_]*$/.test(M.source_name || '')){
      return 'Source name must be a lowercase slug (letters, digits, underscore).';
    }
  }
  if (step === 2){
    var tabs = M.tables || [];
    if (!tabs.length){ return 'Define at least one bronze table.'; }
    var seen = {};
    for (var i = 0; i < tabs.length; i++){
      var t = tabs[i], n = t.name || '';
      if (seen[n]){ return 'Table names must be unique.'; }
      seen[n] = 1;
      if (!/^[a-z][a-z0-9_]*$/.test(n)){ return 'Invalid table name: ' + n; }
      if ((t.kind || 'api') === 'api'){
        if (!t.notebook){ return 'Table ' + n + ': pick a notebook.'; }
        if (!paramsOk(t.params)){ return 'Table ' + n + ': parameters must be valid JSON.'; }
      } else if (!String(t.path || '').trim()){ return 'Table ' + n + ': file path required.'; }
    }
  }
  if (step === 3){
    var tm = M.trigger_mode || 'manual';
    if ((tm === 'cron' || tm === 'both') && !cronOk(M.cron)){
      return 'Cron expression looks invalid (6-7 space-separated fields, quartz ? allowed).';
    }
    if ((tm === 'file' || tm === 'both') && !String(M.paths || '').trim()){
      return 'File-arrival trigger needs at least one path.';
    }
  }
  return '';
}
function wizGo(target, act){
  var M = curM();
  S._wdir = (target < M.step || act === 'back') ? 'back' : 'fwd';
  if (target < 1 || target > 4){ return; }
  if (target > M.step){
    for (var s = M.step; s < target; s++){
      var err = wizValidate(s, M);
      if (err){
        M.error = err; M.step = s; S.mts = Date.now();
        renderWizard();
        return;
      }
    }
  }
  M.error = '';
  M.step = target;
  S.mts = Date.now();
  S.navAt = Date.now();
  S._lastStep = -1; /* force the stepgo entrance animation */
  render();
  /* steps 1-3 stay purely local (instant, no server round-trip); the server
     is synced only where it matters: entering Review (needs the built plan) */
  if (target === 4){
    clearTimeout(S._wizT);
    S._wizT = setTimeout(function(){ wizBridge('goto', M.step); }, 250);
  }
}

/* ------- key-value editors (friendly alternative to raw JSON) ------- */
function kvParse(s){
  var o = {};
  if (s && String(s).trim()){
    try{
      var v = JSON.parse(String(s));
      if (v && typeof v === 'object' && !Array.isArray(v)){ o = v; }
    }catch(e){}
  }
  return o;
}
function kvSerialize(o){
  var ks = Object.keys(o);
  if (!ks.length){ return ''; }
  return JSON.stringify(o, null, 2);
}
function kvJs(v){
  if (v === null || v === undefined){ return ''; }
  if (typeof v === 'object'){ return JSON.stringify(v); }
  return String(v);
}
function kvTyped(s){
  var v = String(s), t = v.trim();
  if (t === 'true'){ return true; }
  if (t === 'false'){ return false; }
  if (t === 'null'){ return null; }
  if (t !== '' && String(Number(t)) === t){ return Number(t); }
  return v;
}
function kvGet(pi){
  var M = curM(), p = pi.split('.');
  if (p.length === 2){
    var t = (M.tables || [])[parseInt(p[0], 10)];
    return t ? t[p[1]] : '';
  }
  return M[pi];
}
function kvSet(pi, json){
  var M = curM(), p = pi.split('.');
  if (p.length === 2){
    var t = (M.tables || [])[parseInt(p[0], 10)];
    if (t){ t[p[1]] = json; }
  } else { M[pi] = json; }
}
function kvRowsHTML(pi, json){
  var o = kvParse(json);
  var ks = Object.keys(o);
  if (!ks.length){
    return '<div class="kvempty">Nothing yet — add a name / value pair.</div>'+
      '<button class="btn sm kvadd" data-act="kvadd" data-kv="'+pi+'">'+icon('plus')+'Add one</button>';
  }
  var h = '<div class="kved">';
  ks.forEach(function(k){
    h += '<div class="kvrow">'+
      '<input class="kvkey" data-kv="'+pi+'" data-old="'+esc(k)+'" value="'+esc(k)+'" placeholder="name">'+
      '<input class="kvval" data-kv="'+pi+'" value="'+esc(kvJs(o[k]))+'" placeholder="value">'+
      '<button class="btn sm kvx" data-act="kvx" data-kv="'+pi+'" data-old="'+esc(k)+'" title="Remove">'+icon('fail')+'</button></div>';
  });
  h += '</div><button class="btn sm kvadd" data-act="kvadd" data-kv="'+pi+'">'+icon('plus')+'Add another</button>';
  return h;
}
function kvFieldHTML(label, pi, json, hint){
  return '<div class="kvwrap"><span class="kvlbl">'+label+'</span>'+kvRowsHTML(pi, json)+
    '<div class="hint">'+(hint || 'Values are typed automatically: numbers stay numbers, true / false stay true / false, the rest is text. No quotes or braces needed.')+'</div></div>';
}
function kvRebuildJSON(box){
  var o = {};
  var rows = box.querySelectorAll('.kvrow');
  for (var i = 0; i < rows.length; i++){
    var ki = rows[i].querySelector('.kvkey');
    var vi = rows[i].querySelector('.kvval');
    if (!ki || !vi){ continue; }
    var k = ki.value.trim();
    if (!k){ continue; }
    o[k] = kvTyped(vi.value);
  }
  return kvSerialize(o);
}
function kvAdd(pi){
  var o = kvParse(kvGet(pi));
  var k = 'param' + (Object.keys(o).length + 1);
  while (o[k] !== undefined){ k = k + '_'; }
  o[k] = '';
  kvSet(pi, kvSerialize(o));
  S.mts = Date.now();
  renderWizard();
  setTimeout(function(){
    var vs = document.querySelectorAll('.kvval');
    if (vs.length){ try{ vs[vs.length - 1].focus(); }catch(e){} }
  }, 40);
}
function kvDel(pi, oldKey){
  var o = kvParse(kvGet(pi));
  delete o[oldKey];
  kvSet(pi, kvSerialize(o));
  S.mts = Date.now();
  renderWizard();
}

/* ---------------- render dispatch ---------------- */
var WIZ_STEPS = [
  {t: 'Source', s: 'Where data comes from'},
  {t: 'Target', s: 'Table and keys'},
  {t: 'Schedule', s: 'When it runs'},
  {t: 'Review', s: 'Check metadata'},
  {t: 'Deploy', s: 'Create the job'}
];
function setNav(){
  var btns = document.querySelectorAll('.nav-btn');
  var active = (S.page === 'deploy') ? 'wizard' : S.page;
  for (var i = 0; i < btns.length; i++){
    var b = btns[i];
    if (!b.__mdic){
      b.__mdic = true;
      b.innerHTML = icon(b.getAttribute('data-ic') || 'info') + '<span>' + esc(b.textContent.replace('__IC__', '')) + '</span>';
    }
    b.classList.toggle('on', b.getAttribute('data-nav') === active);
  }
  var hb = el('helpbtn');
  if (hb){ hb.innerHTML = icon('help') + '<span>' + hb.textContent.replace('__IC__', '') + '</span>'; }
}
function render(){
  var p = S.page || 'overview';
  el('pgtitle').textContent = PAGES[p] || 'Overview';
  if (p === 'overview'){ sec('sec-overview'); renderOverview(); }
  else if (p === 'wizard' || p === 'deploy'){ sec('sec-wizard'); renderWizard(); }
  else if (p === 'jobs'){ sec('sec-jobs'); renderJobs(); }
  else if (p === 'diagnosis'){ sec('sec-diagnosis'); renderDiagnosis(); }
  else if (p === 'versions'){ sec('sec-versions'); renderVersions(); }
  else if (p === 'help'){ sec('sec-help'); renderHelp(); }
  setNav(); fit();
}

/* ================= OVERVIEW ================= */
function renderOverview(){
  var d = window.__ov || {};
  var root = el('sec-overview');
  if (!d || d.error){
    root.innerHTML = '<div class="errcard">'+esc((d && d.error) || 'Overview data unavailable.')+'</div>'+
      '<div class="btnrow"><button class="btn" data-act="refresh">Refresh</button>'+
      '<button class="btn primary" data-nav="wizard">'+icon('plus')+'New ingestion</button></div>';
    return;
  }
  var st = (d.stats || {})[S.range] || {};
  var atrisk = (d.attention || []).length;
  var h = '';
  h += seg('ovrange', [{k:'d1',t:'Today'},{k:'d7',t:'7 days'},{k:'d30',t:'30 days'}], S.range);
  h += '<div class="grid4">'+
    '<div class="card stat"><h2>'+icon('briefcase','var(--blue)')+'Active jobs</h2><b class="num">'+(d.active || 0)+'</b></div>'+
    '<div class="card stat"><h2>'+icon('ok','var(--blue)')+'Success, this window</h2><b class="num">'+(st.pct === null || st.pct === undefined ? '—' : st.pct + '%')+'</b><span class="hint">'+(st.ok || 0)+' ok / '+(st.fail || 0)+' failed</span></div>'+
    '<div class="card stat"><h2>'+icon('fail','var(--blue)')+'Failed runs</h2><b class="num">'+(st.fail || 0)+'</b></div>'+
    '<div class="card stat"><h2>'+icon('warn','var(--blue)')+'Needs attention</h2><b class="num">'+atrisk+'</b></div>'+
    '</div>';
  /* run health */
  h += '<div class="card"><h2>'+icon('clock','var(--blue)')+'Run health, last 7 days</h2><table class="t"><thead><tr><th>Job</th><th>D1</th><th>D2</th><th>D3</th><th>D4</th><th>D5</th><th>D6</th><th>D7</th></tr></thead><tbody>';
  (d.health || []).forEach(function(r){
    h += '<tr><td>'+esc(r.name)+'</td>';
    (r.days || []).forEach(function(x){
      if (x === 'ok'){ h += '<td class="daycell">'+icon('ok','var(--ok)',14)+'</td>'; }
      else if (x === 'fail'){ h += '<td class="daycell">'+icon('fail','var(--err)',14)+'</td>'; }
      else { h += '<td class="daycell" style="color:var(--muted2)">·</td>'; }
    });
    h += '</tr>';
  });
  if (!(d.health || []).length){ h += '<tr><td colspan="8" class="hint">No layer jobs found.</td></tr>'; }
  h += '</tbody></table></div>';
  h += '<div class="grid2">';
  h += '<div class="card"><h2>'+icon('warn','var(--blue)')+'Needs attention</h2><table class="t"><thead><tr><th>Item</th><th>Issue</th></tr></thead><tbody>';
  (d.attention || []).forEach(function(a){
    h += '<tr><td><a data-act="navjobs">'+esc(a.name)+'</a></td><td>'+esc(a.issue)+'</td></tr>';
  });
  if (!(d.attention || []).length){ h += '<tr><td colspan="2" class="hint">Nothing needs attention.</td></tr>'; }
  h += '</tbody></table></div>';
  h += '<div class="card"><h2>'+icon('layers','var(--blue)')+'Sources and tables</h2><table class="t"><thead><tr><th>Layer</th><th>Sources</th><th>Objects</th></tr></thead><tbody>';
  var L = d.layers || {};
  if (L.bronze){ h += '<tr><td>Bronze · landing + raw trusted</td><td>'+L.bronze.sources+'</td><td>'+L.bronze.tables+' tables</td></tr>'; }
  if (L.silver){ h += '<tr><td>Silver · clean + models</td><td>'+L.silver.sources+'</td><td>'+L.silver.tables+' cleans · '+L.silver.models+' models</td></tr>'; }
  if (L.gold){ h += '<tr><td>Gold · reports</td><td>'+L.gold.sources+'</td><td>'+L.gold.reports+' reports</td></tr>'; }
  if (!L.bronze && !L.silver && !L.gold){ h += '<tr><td colspan="3" class="hint">No metadata found.</td></tr>'; }
  h += '</tbody></table></div></div>';
  h += '<div class="btnrow"><button class="btn primary" data-nav="wizard">'+icon('plus')+'New ingestion</button>'+
       '<button class="btn" data-act="refresh">'+icon('refresh')+'Refresh</button></div>';
  setHTML(root, h);
}

/* ================= WIZARD ================= */
function defaultM(){
  return {step: 1, source_name: '', kind: 'api', notebook: '', params: '', timeout: 600,
          path: '', fmt: 'csv', trigger_mode: 'manual', cron: '', tz: 'Asia/Kolkata',
          freq: 'daily', rtime: '06:00', rh: 2, wdays: ['MON','TUE','WED','THU','FRI'],
          paths: '', wait: 60, cooldown: 300, paused: false,
          commit_message: '', tables: [], error: ''};
}
function curM(){
  if (S.M){ return S.M; }
  var dz = window.__wz || null;
  S.M = dz ? Object.assign(defaultM(), dz) : defaultM();
  return S.M;
}
function wizBridge(action, step){
  var M = curM();
  _bridge('__wiz__', JSON.stringify({action: action, step: step || M.step, data: M}));
}
function stepperHTML(step){
  var h = '<div class="steps">';
  for (var i = 0; i < 5; i++){
    var n = i + 1;
    var cls = n < step ? 'done' : (n === step ? 'cur' : 'todo');
    var mark = n < step ? '&#10003;' : n;
    h += '<div class="stnum '+cls+'">'+mark+'</div>'+
      '<div class="stlab"><b>'+WIZ_STEPS[i].t+'</b><span>'+WIZ_STEPS[i].s+'</span></div>';
    if (n < 5){ h += '<div class="stline'+(n < step ? ' done' : '')+'"></div>'; }
  }
  return h + '</div>';
}
function metaPanelHTML(M, dep){
  var done1 = /^[a-z][a-z0-9_]*$/.test(M.source_name || '');
  var ntab = (M.tables || []).length;
  var step = M.step || 1;
  var sched = (M.trigger_mode || 'manual') === 'manual' ? 'Manual' :
    (step > 3 ? 'Done' : (step === 3 ? 'Editing' : 'Pending'));
  var jobId = 'Pending';
  if (dep && dep.summary && dep.summary.bronze && dep.summary.bronze.job_id){
    jobId = esc(dep.summary.bronze.job_id);
  } else if (dep && dep.phase && dep.phase !== 'idle'){ jobId = 'Editing'; }
  var pct = Math.round(((step - 1) / 5) * 100);
  if (dep && dep.phase === 'done'){ pct = 100; }
  var rows = [
    ['feed_name, source', done1 ? (step > 1 ? 'Done' : 'Editing') : 'Editing'],
    ['target, keys', ntab ? (step > 2 ? 'Done' : 'Editing') : (step === 2 ? 'Editing' : 'Pending')],
    ['schedule', sched === 'Manual' ? 'Manual' : sched],
    ['validated', step > 4 ? 'Done' : (step === 4 ? 'Editing' : 'Pending')],
    ['job_id', jobId]
  ];
  var h = '<div class="meta-panel"><b>Live metadata</b>'+
    '<div class="mp-bar"><i style="width:'+pct+'%"></i></div><div>';
  rows.forEach(function(r){
    var cls = r[1] === 'Done' ? 'st-done' : (r[1] === 'Editing' ? 'st-editing' : 'st-pending');
    h += '<div class="mp-row"><span>'+r[0]+'</span><span class="'+cls+'">'+r[1]+'</span></div>';
  });
  h += '</div><div class="mp-note">Auto-saved as draft</div></div>';
  return h;
}
function tableCard(t, i){
  var h = '<div class="card-lg" style="border-color:var(--blue-tint2)">'+
    '<div style="display:flex;justify-content:space-between;align-items:center">'+
    '<h2>'+icon('table','var(--blue)')+'Table '+(i + 1)+': '+esc(t.name || '(unnamed)')+'</h2>'+
    '<button class="btn sm" data-act="rmtab" data-i="'+i+'">'+icon('fail')+'Remove</button></div>';
  h += '<div class="grid2"><div style="display:flex;flex-direction:column;gap:12px">'+
    '<label class="lbl">Table name<input data-tk="'+i+'.name" value="'+esc(t.name)+'" placeholder="e.g. hdfcbank"></label>';
  if ((t.kind || 'api') === 'api'){
    h += '<label class="lbl">Custom notebook<select data-tk="'+i+'.notebook">';
    var nbs = (D.meta && D.meta.notebooks) || [];
    var found = false;
    nbs.forEach(function(nb){
      var sel = nb.path === t.notebook ? ' selected' : '';
      if (sel){ found = true; }
      h += '<option value="'+esc(nb.path)+'"'+sel+'>'+esc(nb.name)+'</option>';
    });
    if (t.notebook && !found){ h += '<option value="'+esc(t.notebook)+'" selected>'+esc(t.notebook)+'</option>'; }
    if (!nbs.length && !t.notebook){ h += '<option value="">no notebooks found</option>'; }
    h += '</select></label>'+
      kvFieldHTML('Parameters', i + '.params', t.params, 'Name / value pairs sent to the notebook — no JSON typing needed.')+
      '<label class="lbl">Timeout (s)<input data-tk="'+i+'.timeout" value="'+esc(t.timeout || 600)+'"></label>';
  } else {
    var fv = (t.fmt || 'csv');
    h += '<div class="grid2">'+
      '<label class="lbl">Source path<input data-tk="'+i+'.path" value="'+esc(t.path || '')+'" placeholder="/Volumes/…/file.csv"></label>'+
      '<label class="lbl">File format<select data-tk="'+i+'.fmt">';
    ['csv','json','parquet','excel'].forEach(function(f){
      h += '<option'+(fv === f ? ' selected' : '')+'>'+f+'</option>';
    });
    h += '</select></label></div>';
    if (fv === 'csv'){
      h += '<label class="lbl" style="margin-top:10px">Delimiter<input data-tk="'+i+'.delim" value="'+esc(t.delim || ',')+'" placeholder="," style="max-width:140px"></label>'+
        '<div class="hint">The single character separating columns. Leave as is for a normal comma-separated file.</div>';
    } else if (fv === 'excel'){
      h += '<div class="grid3" style="margin-top:10px">'+
        '<label class="lbl">Header row<input data-tk="'+i+'.header_row" value="'+esc(t.header_row == null ? '' : t.header_row)+'" placeholder="0"></label>'+
        '<label class="lbl">Data starts at row<input data-tk="'+i+'.data_row" value="'+esc(t.data_row == null ? '' : t.data_row)+'" placeholder="1"></label>'+
        '<label class="lbl">Sheet index<input data-tk="'+i+'.sheet_index" value="'+esc(t.sheet_index == null ? '' : t.sheet_index)+'" placeholder="0"></label>'+
        '</div><div class="hint">All zero-based. Leave empty for normal: header on the first row, data right after it, first sheet.</div>';
    }
  }
  h += '</div><div style="display:flex;flex-direction:column;gap:12px">'+
    '<h2 style="font-size:14px">'+icon('sliders','var(--blue)')+'Load behaviour</h2>'+
    '<button class="tglbtn'+(t.rt_on !== false ? ' on' : '')+'" data-act="tgl" data-i="'+i+'" data-k="rt_on"><span class="knob"></span>Build the typed raw-trusted table</button>'+
    '<div class="hint" style="margin-top:-6px">'+(t.rt_on !== false ? 'On by default, as the framework does it — each landed file becomes a typed table.' : 'Landing only — raw files are stored in the volume, no typed table is built.')+'</div>';
  if (t.rt_on !== false){
    h += '<div><div class="lbltop" style="margin-bottom:6px">Write mode</div><div class="trigrow">'+
      [['scd2','Keep history','new versions, old rows kept'],['merge','Update in place','rows matched on keys'],['append','Just add rows','everything lands as-is'],['overwrite','Replace all','table rebuilt each run']].map(function(w){
        return '<button class="wm-chip'+((t.write_mode || 'scd2') === w[0] ? ' on' : '')+'" data-act="wm" data-i="'+i+'" data-val="'+w[0]+'">'+w[1]+'<small>'+w[2]+'</small></button>';
      }).join('') + '</div></div>';
    var wm = t.write_mode || 'scd2';
    if (wm === 'scd2' || wm === 'merge'){
      h += '<label class="lbl">Primary keys<input data-tk="'+i+'.primary_keys" value="'+esc(t.primary_keys || '')+'" placeholder="trade_date"></label>'+
        '<button class="tglbtn'+(t.dedupe !== false ? ' on' : '')+'" data-act="tgl" data-i="'+i+'" data-k="dedupe"><span class="knob"></span>Deduplicate rows on the keys</button>';
    } else {
      h += '<div class="hint">'+(wm === 'append' ? 'Append adds every row as-is — no keys needed.' : 'Overwrite rebuilds the table each run — no keys needed.')+'</div>';
    }
    h += '<button class="tglbtn'+(t.infer_schema !== false ? ' on' : '')+'" data-act="tgl" data-i="'+i+'" data-k="infer_schema"><span class="knob"></span>Read as typed columns</button>';
  }
  h += '</div></div></div>';
  return h;
}
function renderWizard(){
  var root = el('sec-wizard');
  var dep = window.__dep || null;
  var M = curM();
  if (dep && dep.phase){ renderDeploy(root, dep, M); return; }
  var step = M.step || 1;
  if (S._lastStep != null && S._lastStep !== step){
    var go = S._wdir === 'back' ? 'stepback' : 'stepgo';
    root.classList.remove('stepgo', 'stepback'); void root.offsetWidth; root.classList.add(go);
    setTimeout(function(){ root.classList.remove('stepgo', 'stepback'); }, 480);
  }
  S._lastStep = step;
  var h = stepperHTML(step) + '<div class="wizgrid"><div style="display:flex;flex-direction:column;gap:12px;min-width:0">';
  if (M.error){ h += '<div class="errcard">'+esc(M.error)+'</div>'; }
  if (step === 1){
    h += '<div class="grid2"><div class="card-lg"><h2>Source details</h2>'+
      '<div style="display:flex;flex-direction:column;gap:4px;font-size:13px">Source type<div class="kindrow">'+
      '<button class="kindcard'+(M.kind === 'api' ? ' on' : '')+'" data-act="kind" data-k="api"><b>API</b><span>custom notebook fetch</span></button>'+
      '<button class="kindcard'+(M.kind === 'file' ? ' on' : '')+'" data-act="kind" data-k="file"><b>File</b><span>CSV, Parquet, JSON, Excel</span></button>'+
      '<button class="kindcard'+(M.kind === 'delta' ? ' on' : '')+'" data-act="kind" data-k="delta" disabled style="opacity:.5"><b>Table</b><span>Delta / JDBC (soon)</span></button>'+
      '</div></div>'+
      '<label class="lbl">Source name (slug)<input data-k="source_name" value="'+esc(M.source_name)+'" placeholder="banking"></label></div>';
    if (M.kind === 'delta'){
      h += '<div class="card-lg"><h2>Location</h2><div class="hint">Delta / JDBC table ingestion is on the roadmap — pick API or File for now.</div></div>';
    } else if (M.kind === 'file'){
      h += '<div class="card-lg"><h2>'+icon('harddrive','var(--blue)')+'Files</h2>'+
        '<div class="hint">File type, path and read options are configured <b>per table</b> in the next step — CSV asks for a delimiter, Excel for header row, data row and sheet index. Leave a field empty for the normal default.</div>'+
        '<label class="lbl">Default source path (optional, pre-fills tables)<input data-k="path" value="'+esc(M.path || '')+'" placeholder="/Volumes/workspace/mdif_bronze/landing/…"></label></div>';
    } else {
      h += '<div class="card-lg"><h2>Location</h2>'+
        '<label class="lbl">Custom notebook<select data-k="notebook">';
      var nbs = (D.meta && D.meta.notebooks) || [];
      var found = false;
      nbs.forEach(function(nb){
        var sel = nb.path === M.notebook ? ' selected' : '';
        if (sel){ found = true; }
        h += '<option value="'+esc(nb.path)+'"'+sel+'>'+esc(nb.name)+'</option>';
      });
      if (M.notebook && !found){ h += '<option value="'+esc(M.notebook)+'" selected>'+esc(M.notebook)+'</option>'; }
      if (!nbs.length && !M.notebook){ h += '<option value="">no notebooks found</option>'; }
      h += '</select></label>'+
        kvFieldHTML('Parameters', 'params', M.params, 'Name / value pairs sent to the notebook — no JSON typing needed.')+
        '<label class="lbl">Timeout (s)<input data-k="timeout" value="'+esc(M.timeout || 600)+'"></label>'+
        '</div>';
    }
    h += '</div>';
  } else if (step === 2){
    h += '<div style="display:flex;justify-content:space-between;align-items:center">'+
      '<h2 style="margin:0;font-size:15px">'+icon('table','var(--blue)')+'Target tables (bronze)</h2>'+
      '<button class="btn sm" data-act="addtab">'+icon('plus')+'Add table</button></div>';
    (M.tables || []).forEach(function(t, i){ h += tableCard(t, i); });
    if (!(M.tables || []).length){ h += '<div class="card"><div class="hint">No tables yet — add one, or go back and fill the source location.</div></div>'; }
  } else if (step === 3){
    var usesCron = (M.trigger_mode === 'cron' || M.trigger_mode === 'both');
    if (usesCron && !M._cder){ deriveCron(M); M._cder = true; }
    if (usesCron){ syncCron(M); }
    h += '<div class="grid2"><div class="card-lg"><h2>Schedule</h2>'+
      '<div class="lbltop" style="margin-bottom:6px">Trigger mode</div><div class="trigrow">'+
      ['manual','cron','file','both'].map(function(tm){
        return '<button class="kindcard'+(M.trigger_mode === tm ? ' on' : '')+'" data-act="tm" data-k="'+tm+'"><b>'+
          {manual:'Manual', cron:'On a schedule', file:'File arrival', both:'Schedule + files'}[tm]+'</b><span>'+
          {manual:'run when I click Run', cron:'repeats automatically', file:'when new files appear', both:'whichever comes first'}[tm]+'</span></button>';
      }).join('') + '</div>';
    if (usesCron){
      var fr = M.freq || 'daily';
      h += '<div class="lbltop" style="margin:14px 0 6px">How often?</div><div class="trigrow">'+
        [['hourly','Every few hours','repeats through the day'],['daily','Every day','once a day'],['weekly','Pick days','on chosen weekdays']].map(function(f){
          return '<button class="kindcard'+(fr === f[0] ? ' on' : '')+'" data-act="freq" data-k="'+f[0]+'"><b>'+f[1]+'</b><span>'+f[2]+'</span></button>';
        }).join('') + '</div>';
      if (fr === 'hourly'){
        h += '<label class="lbl" style="margin-top:12px">Repeat every (hours)<input data-k="rh" value="'+esc(M.rh || 2)+'" placeholder="2"></label>';
      } else {
        if (fr === 'weekly'){
          h += '<div class="lbltop" style="margin:14px 0 6px">On which days?</div><div class="trigrow">'+
            ['MON','TUE','WED','THU','FRI','SAT','SUN'].map(function(d){
              return '<button class="chip'+((M.wdays || []).indexOf(d) >= 0 ? ' on' : '')+'" data-act="wd" data-k="'+d+'">'+d+'</button>';
            }).join('') + '</div>';
        }
        h += '<label class="lbl" style="margin-top:12px">At what time<input type="time" data-k="rtime" value="'+esc(M.rtime || '06:00')+'"></label>';
      }
      h += '<label class="lbl" style="margin-top:12px">Timezone<select data-k="tz">'+
        ['Asia/Kolkata','UTC','Asia/Singapore','Asia/Dubai','Europe/London','Europe/Berlin','America/New_York','America/Los_Angeles'].map(function(z){
          return '<option'+((M.tz || 'Asia/Kolkata') === z ? ' selected' : '')+'>'+z+'</option>';
        }).join('') + '</select></label>' +
        '<div class="schedline">'+icon('clock','var(--blue)')+esc(scheduleText(M))+'</div>';
    }
    if (M.trigger_mode === 'file' || M.trigger_mode === 'both'){
      h += '<label class="lbl" style="margin-top:12px">Watch these folders (comma separated)<input data-k="paths" value="'+esc(M.paths)+'" placeholder="/Volumes/…/in/, /Volumes/…/in2/"></label>'+
        '<div class="grid2"><label class="lbl">Wait after files settle (s)<input data-k="wait" value="'+esc(M.wait || 60)+'"></label>'+
        '<label class="lbl">Minimum gap between runs (s)<input data-k="cooldown" value="'+esc(M.cooldown || 300)+'"></label></div>';
    }
    h += '<label class="chk"><input type="checkbox" data-k="paused"'+(M.paused ? ' checked' : '')+'>Create the job paused (it won\u2019t run until you start it)</label>'+
      '<div class="hint" style="margin-top:10px">Bronze lands raw files in the landing volume and loads typed tables in <code>workspace.mdif_bronze.&lt;source&gt;_&lt;table&gt;</code>. The deploy step creates the job and its schedule for you.</div></div>';
    h += '<div class="card-lg"><h2>What deploy will do</h2>'+
      '<div class="revrow"><div class="revico">'+icon('ok','var(--blue)',14)+'</div><div style="flex:1"><b>Write the metadata</b><div class="hint">Source, table and schedule settings are committed to the git repo</div></div></div>'+
      '<div class="revrow"><div class="revico">'+icon('bolt','var(--blue)',14)+'</div><div style="flex:1"><b>Create the job</b><div class="hint">The bronze generator builds one ingestion job with ' + (M.trigger_mode === 'manual' ? 'a manual trigger' : 'your schedule attached') + '</div></div></div>'+
      '<div class="revrow"><div class="revico">'+icon('eye','var(--blue)',14)+'</div><div style="flex:1"><b>Watch it live</b><div class="hint">Runs, logs and failures show up in the Jobs tab — nothing else to set up</div></div></div>'+
      '</div></div>';
  } else if (step === 4){
    if ((M.trigger_mode === 'cron' || M.trigger_mode === 'both') && !M._cder){ deriveCron(M); M._cder = true; }
    if (M.trigger_mode === 'cron' || M.trigger_mode === 'both'){ syncCron(M); }
    var plan = window.__plan || {files: [], errors: []};
    var errs = plan.errors || [];
    var tabs = M.tables || [];
    var nfiles = (plan.files || []).length;
    var sched = M.trigger_mode === 'manual' ? 'when you click Run'
      : (M.trigger_mode === 'file' ? 'when new files arrive' : scheduleText(M) + (M.trigger_mode === 'both' ? ', or when new files arrive' : ''));
    var fmts = [];
    tabs.forEach(function(t){ var f = (t.kind === 'api' ? 'api' : (t.fmt || 'csv')); if (fmts.indexOf(f) < 0){ fmts.push(f); } });
    h += '<div class="card-lg revhero"><div class="revicon">'+icon(M.kind === 'file' ? 'harddrive' : 'play','var(--blue)',24)+'</div>'+
      '<div style="flex:1;min-width:0"><div class="revname">'+esc(M.source_name || '(unnamed)')+'</div>'+
      '<div class="revsub">'+(M.kind === 'file' ? tabs.length + ' table' + (tabs.length === 1 ? '' : 's') + ' \u00b7 ' + fmts.join(' + ') : 'custom notebook API') + ' \u00b7 runs ' + esc(sched) + '</div></div>'+
      '<div class="revbadge">'+nfiles+' file' + (nfiles === 1 ? '' : 's') + ' ready</div></div>';
    h += '<div class="grid2" style="margin-top:12px;align-items:start"><div class="card-lg"><h2>Tables</h2>';
    if (!tabs.length){ h += '<div class="hint">No tables yet — go back to Target to add one.</div>'; }
    tabs.forEach(function(t, i){
      var wm = t.write_mode || 'scd2';
      var needK = (wm === 'scd2' || wm === 'merge');
      h += '<div class="revrow"><div class="revico">'+icon(t.kind === 'api' ? 'play' : 'file','var(--blue)',14)+'</div>'+
        '<div style="flex:1;min-width:0"><b>'+esc(t.name || '(unnamed)')+'</b>'+
        '<div class="hint">'+(t.kind === 'api' ? esc(t.notebook || 'notebook not set') : esc(String(t.fmt || 'csv').toUpperCase() + ' \u00b7 ' + (t.path || 'path not set')))+'</div>'+
        '<div class="revchips">'+(t.rt_on === false ? '<span class="rchip mut">landing only — no typed table</span>' :
        '<span class="rchip">'+esc(wm.toUpperCase())+'</span>'+
        (needK ? (((t.primary_keys || '') ? '<span class="rchip mut">keys: ' + esc(t.primary_keys) + '</span>' : '') + (t.dedupe !== false ? '<span class="rchip ok">dedupe on</span>' : '<span class="rchip warn2">dedupe off</span>')) : '<span class="rchip mut">no keys needed</span>') +
        (t.infer_schema !== false ? '<span class="rchip ok">typed</span>' : '')) +
        '</div></div></div>';
    });
    h += '</div><div class="card-lg"><h2>Schedule &amp; destination</h2>'+
      '<div class="revrow"><div class="revico">'+icon('clock','var(--blue)',14)+'</div><div style="flex:1"><b>When it runs</b><div class="hint">'+esc(sched)+'</div></div></div>' +
      ((M.trigger_mode === 'file' || M.trigger_mode === 'both') ? '<div class="revrow"><div class="revico">'+icon('eye','var(--blue)',14)+'</div><div style="flex:1"><b>Watches</b><div class="hint">'+esc(M.paths || '(no paths set)')+'</div></div></div>' : '') +
      '<div class="revrow"><div class="revico">'+icon('database','var(--blue)',14)+'</div><div style="flex:1"><b>Where data lands</b><div class="hint">workspace.mdif_bronze.'+esc(M.source_name || 'source')+'._&lt;table&gt; — raw files in the landing volume, typed tables on top</div></div></div>'+
      '<div class="revrow"><div class="revico">'+icon('briefcase','var(--blue)',14)+'</div><div style="flex:1"><b>What deploy does</b><div class="hint">Commits '+nfiles+' metadata file' + (nfiles === 1 ? '' : 's') + ' and the generator creates the job</div></div></div>'+
      '</div></div>';
    h += '<div class="card-lg" style="margin-top:12px"><h2>Metadata to be written</h2>';
    if (nfiles){
      plan.files.forEach(function(f){
        h += '<details class="mfile"><summary>'+icon('chev','var(--muted)',13)+'<span class="rchip">'+esc(f.layer)+'</span><span style="flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">'+esc(f.short)+'</span></summary><pre class="code" style="max-height:240px;overflow:auto;border-top:1px solid var(--line)">'+esc(f.content.trim())+'</pre></details>';
      });
    } else {
      h += '<div class="hint">'+(errs.length ? 'Fix the checks below — the plan builds once everything is valid.' : 'The plan appears here as soon as every detail is complete.')+'</div>';
    }
    h += '</div>';
    h += '<div class="card-lg" style="margin-top:12px"><h2>Pre-deploy checks</h2>';
    (errs.length ? errs.map(function(e){ return {ok:false, t:e}; })
      : [{ok:true,t:'Source name valid and unique'},{ok:true,t:'Tables and keys defined'},{ok:true,t:'Schedule valid'},{ok:true,t:'Everything needed is in place'}]).forEach(function(c){
      h += '<div class="revrow"><div class="revico" style="background:'+(c.ok ? 'var(--okbg)' : 'var(--errbg)')+'">'+icon(c.ok ? 'ok' : 'fail', c.ok ? 'var(--ok)' : 'var(--err)',13)+'</div><div style="flex:1"><b style="font-weight:600">'+esc(c.t)+'</b></div></div>';
    });
    h += '</div>';
  }
  /* nav buttons */
  h += '<div style="display:flex;justify-content:space-between"><div>';
  if (step > 1){ h += '<button class="btn" data-act="wback">'+icon('back')+'\u2190 '+WIZ_STEPS[step - 2].t+'</button>'; }
  h += '</div><div class="btnrow"><button class="btn" data-act="wdraft">Save draft</button>';
  if (step < 4){ h += '<button class="btn primary" data-act="wnext">Next: '+WIZ_STEPS[step].t+'</button>'; }
  if (step === 4){ h += '<button class="btn primary" data-act="wdeploy">'+icon('play')+'Deploy</button>'; }
  h += '</div></div></div>';
  h += metaPanelHTML(M, dep) + '</div>';
  setHTML(root, h);
}
/* deploy tracker (step 5) */
function renderDeploy(root, dep, M){
  var ph = dep.phase || 'idle';
  var sum = dep.summary || {};
  var layers = dep.layers || ['bronze'];
  var steps = [
    {t: 'Save metadata to repo', s: (dep.nfiles || 0) + ' file(s) under metadata/'},
    {t: 'Commit and push (git)', s: 'mdif_git_commit job'},
    {t: 'Deployment pipeline', s: 'workspace FS settle + commit'},
    {t: 'Trigger job generator workflow', s: layers.join(', ') + ' generator'},
    {t: 'Databricks job created', s: 'mdif_' + layers[0] + '_' + (dep.source || '')}
  ];
  var doneIdx = 0;
  if (ph === 'write' || ph === 'settle'){ doneIdx = 0; }
  else if (ph === 'commit'){ doneIdx = 1; }
  else if (ph === 'generate'){ doneIdx = 3; }
  else if (ph === 'done'){ doneIdx = 5; }
  else if (ph === 'error'){ doneIdx = 1; }
  var h = stepperHTML(5) + '<div class="wizgrid"><div style="display:flex;flex-direction:column;gap:12px;min-width:0">';
  h += '<div class="card-lg"><h2>Deployment progress for '+esc(dep.source || '')+(dep.promo ? ' (silver promotion)' : '')+'</h2>';
  steps.forEach(function(st, i){
    var stt = (i < doneIdx) ? 'done' : ((ph !== 'error' && i === doneIdx && ph !== 'idle') ? 'cur' : 'wait');
    if (ph === 'error' && i === doneIdx){ stt = 'wait'; }
    var pillTxt = stt === 'done' ? 'Done' : (stt === 'cur' ? 'Running' : (ph === 'error' && i === doneIdx ? 'Failed' : 'Waiting'));
    var pillCls = stt === 'done' ? 'ok' : (stt === 'cur' ? 'run' : 'idle');
    var num = stt === 'done' ? '\u2713' : (i + 1);
    h += '<div class="trk"><span class="tknum '+stt+'">'+num+'</span>'+
      '<div class="tk-body"><b>'+st.t+'</b><span>'+st.s+'</span></div>'+
      '<span class="pill '+pillCls+'">'+pillTxt+'</span></div>';
    if (stt === 'done' && i === 1 && sum.commit && sum.commit.url){
      h += '<div class="hint" style="margin-left:40px"><a href="'+esc(sum.commit.url)+'" target="_blank">commit run '+esc(sum.commit.run_id)+'</a></div>';
    }
    if (stt === 'done' && i === 4 && sum.bronze && sum.bronze.job_id){
      h += '<div class="hint" style="margin-left:40px">job id '+esc(sum.bronze.job_id)+'</div>';
    }
  });
  h += '</div>';
  h += '<div class="card-lg"><h2>Live logs</h2><div class="logfeed">';
  var logs = dep.logs || [];
  if (!logs.length){ h += '<span class="plain">waiting for output\u2026</span>'; }
  logs.slice(-80).forEach(function(l){
    h += '<div class="'+esc(l.cls || 'plain')+'">'+esc(l.txt)+'</div>';
  });
  h += '</div></div>';
  h += '<div class="btnrow"><button class="btn" data-act="refresh">'+icon('refresh')+'Refresh status</button>';
  if (ph === 'error'){ h += '<button class="btn" data-act="wreset">'+icon('refresh')+'Retry from scratch</button>'; }
  if (ph === 'done'){
    var jobId = sum.bronze && sum.bronze.job_id;
    if (jobId){ h += '<button class="btn primary" data-act="runjob" data-id="'+esc(jobId)+'" data-src="'+esc(dep.source)+'">'+icon('play')+'Run job</button>'; }
    h += '<button class="btn" data-act="navjobs">View in Jobs</button>';
    h += '<button class="btn" data-act="wreset">New ingestion</button>';
  }
  h += '</div></div>';
  h += metaPanelHTML(Object.assign(defaultM(), M, {step: 5}), dep) + '</div>';
  setHTML(root, h);
}

/* ================= JOBS ================= */
function renderJobs(){
  var root = el('sec-jobs');
  var d = window.__jobs || {};
  var rows = d.rows || [];
  var act = d.active || {};
  var q = (S.jsearch || '').toLowerCase();
  var frows = rows.filter(function(r){
    var st = (r.last && r.last.state) || '';
    if (S.jf === 'failed' && st !== 'FAILED' && !(r.rfail && r.rfail.ago)){ return false; }
    if (S.jf === 'running' && !act[String(r.id)]){ return false; }
    if (S.jlayer && S.jlayer !== 'all' && (r.grp || 'other') !== S.jlayer){ return false; }
    if (q && (r.name || '').toLowerCase().indexOf(q) < 0){ return false; }
    return true;
  });
  var chips = [['all','All'],['bronze','Bronze'],['silver','Silver'],['gold','Gold'],['generator','Generator'],['support','Support']];
  var h = '<div class="jobs2col">';
  /* left: list pane */
  h += '<div class="jlist"><div class="jlisthead"><b>Jobs</b><span class="hint">'+frows.length+' of '+rows.length+'</span></div>';
  h += '<input id="jsearch" class="jsearch" value="'+esc(S.jsearch)+'" placeholder="Search feed or job name\u2026">';
  h += seg('jf', [{k:'all',t:'All'},{k:'failed',t:'Failed'},{k:'running',t:'Running'}], S.jf);
  h += '<div class="chips">';
  chips.forEach(function(c){
    h += '<button class="chip'+(S.jlayer === c[0] ? ' on' : '')+'" data-act="jlayer" data-k="'+c[0]+'">'+c[1]+'</button>';
  });
  h += '</div><div class="jrows">';
  frows.forEach(function(r){
    var lr = r.last || {};
    var st = (r.last && r.last.state) || '';
    var running = act[String(r.id)];
    var grp = r.grp || 'other';
    h += '<div class="jitem'+(String(S.jsel) === String(r.id) ? ' sel' : '')+'" data-act="jsel" data-id="'+esc(r.id)+'">'+
      '<div class="jitem-top"><span class="lchip '+esc(grp)+'">'+esc(grp)+'</span><b>'+esc(r.name)+'</b></div>'+
      '<div class="jitem-sub"><span>'+(lr.ago ? esc(lr.ago) : 'never')+(lr.dur && lr.dur !== '—' ? ' · ' + esc(lr.dur) : '')+'</span>'+
      (running ? '<span class="pill run">RUNNING</span>' : pill(lr.state) + (r.rfail && st !== 'FAILED' ? '<span class="pill warn" title="A recent run failed">failed</span>' : ''))+'</div></div>';
  });
  if (!frows.length){ h += '<div class="jempty"><b>No jobs match</b><span>Try a different search or filter.</span></div>'; }
  h += '</div>';
  if (d.error){ h += '<div class="errcard">'+esc(d.error)+'</div>'; }
  h += '<div class="hint" style="padding:0 4px 2px">mdif_* jobs · auto-refreshes every 20s</div></div>';
  /* right: detail pane */
  h += '<div class="jdetail">';
  var jd = window.__jd || null;
  if (jd && (!S.jsel || String(jd.id) === String(S.jsel))){
    h += jobDetailHTML(jd);
  } else if (S.jsel != null){
    h += loaderHTML('Loading job details…');
  } else {
    h += '<div class="jempty">'+icon('briefcase','var(--muted2)',30)+'<b>Select a job</b><span>Past runs, configuration and metadata appear here.</span></div>';
  }
  h += '</div></div>';
  setHTML(root, h);
}

/* ================= JOB DETAIL ================= */
function jobDetailHTML(jd){
  if (!jd){
    return '<div class="jempty">'+icon('briefcase','var(--muted2)',30)+'<b>Select a job</b><span>Past runs, configuration and metadata appear here.</span></div>';
  }
  if (jd.error){
    return '<div class="errcard">'+esc(jd.error)+'</div><div class="btnrow"><button class="btn" data-act="jdback">'+icon('back')+'Back to list</button></div>';
  }
  var runs = jd.runs || [];
  var okc = 0, failc = 0, totdur = 0, nd = 0;
  runs.forEach(function(r){
    if (r.state === 'SUCCESS'){ okc++; }
    if (r.state === 'FAILED'){ failc++; }
    var ds = durSec(r.dur);
    if (ds > 0){ totdur += ds; nd++; }
  });
  var avg = nd ? fmtDur((totdur / nd) * 1000) : '—';
  var succRate = (okc + failc) ? Math.round(100 * okc / (okc + failc)) + '%' : '—';
  var h = '<div class="btnrow">'+
    '<button class="btn sm" data-act="jdback">'+icon('back')+'Back</button>'+
    '<button class="btn sm primary" data-act="run" data-id="'+esc(jd.id)+'" data-src="'+esc(jd.src)+'">'+icon('play')+'Run now</button>'+
    (jd.src ? '<button class="btn sm" data-nav="versions">'+icon('file')+'Edit metadata</button>' : '')+
    '<a class="btn sm" href="'+esc(jd.url)+'" target="_blank">'+icon('external')+'Open in Databricks</a></div>';
  h += '<div class="grid2">'+
    '<div class="card stat"><span class="lbl">Last status</span><b class="num" style="font-size:20px">'+pill(runs.length ? runs[0].state : '')+'</b></div>'+
    '<div class="card stat"><span class="lbl">Success rate ('+runs.length+' runs)</span><b class="num" style="font-size:20px">'+succRate+'</b></div>'+
    '<div class="card stat"><span class="lbl">Avg duration</span><b class="num" style="font-size:20px">'+avg+'</b></div>'+
    '<div class="card stat"><span class="lbl">Schedule</span><b class="num" style="font-size:16px">'+esc(jd.schedule || 'manual')+'</b><span class="hint">last run '+(jd.last_ago ? esc(jd.last_ago) : 'never')+'</span></div></div>';
  h += seg('jt', [{k:'runs',t:'Runs'},{k:'config',t:'Configuration'},{k:'meta',t:'Metadata'}], S.jt);
  if (S.jt === 'runs'){
    h += '<div class="card"><h2>'+icon('clock','var(--blue)')+'Past runs (select a row)</h2><table class="t"><thead><tr><th>Run ID</th><th>Started</th><th>Duration</th><th>Trigger</th><th>Status</th><th></th></tr></thead><tbody>';
    runs.forEach(function(r){
      h += '<tr class="row-btn" data-act="runtasks" data-id="'+esc(r.run_id)+'">'+
        '<td>'+esc(r.run_id)+'</td><td>'+esc(r.start ? new Date(r.start).toLocaleString() : '—')+'</td>'+
        '<td>'+fmtDur(r.dur)+'</td><td>'+esc((r.trigger || '').replace('ONE_TIME_TRIGGER','Manual'))+'</td>'+
        '<td>'+pill(r.state)+'</td><td>'+(r.url ? '<a href="'+esc(r.url)+'" target="_blank" data-stop="1">'+icon('external')+'logs</a>' : '')+'</td></tr>';
    });
    if (!runs.length){ h += '<tr><td colspan="6" class="hint">No runs yet.</td></tr>'; }
    h += '</tbody></table></div>';
    var rt = window.__rt;
    if (S.runSel && rt && (rt.tasks || []).length){
      h += '<div class="grid2"><div class="card"><h2>'+icon('list','var(--blue)')+'Selected run: tasks</h2><table class="t"><thead><tr><th>Task</th><th>Duration</th><th>Status</th></tr></thead><tbody>';
      (rt.tasks || []).forEach(function(t){
        h += '<tr><td>'+esc(t.key)+'</td><td>'+fmtDur(t.dur)+'</td><td>'+statPill(t.result || t.life)+'</td></tr>';
      });
      h += '</tbody></table></div>';
      h += '<div class="card"><h2>'+icon('warn','var(--blue)')+'Error and parameters</h2><pre class="code">'+
        'Error: ' + esc(rt.error || '—') + '\nParams: mdif_source=' + esc(jd.src) + '\nLayer job: mdif_' + esc(jd.grp) + '_' + esc(jd.src) + '</pre>'+
        '<div class="btnrow"><button class="btn sm" data-act="repair" data-id="'+esc(rt.run_id)+'">'+icon('wrench')+'Repair run</button>'+
        '<button class="btn sm" data-act="dxjob" data-id="'+esc(jd.id)+'">'+icon('bolt')+'AI diagnosis</button></div></div></div>';
    }
  } else if (S.jt === 'config'){
    h += '<div class="grid2"><div class="card"><h2>'+icon('sliders','var(--blue)')+'Settings</h2><table class="t"><tbody>'+
      '<tr><td>Schedule</td><td>'+esc(jd.schedule || 'manual')+'</td></tr>'+
      '<tr><td>Max concurrent runs</td><td>'+esc(jd.max_concurrency || '—')+'</td></tr>'+
      '<tr><td>Timeout (s)</td><td>'+esc(jd.timeout || '—')+'</td></tr>'+
      '<tr><td>Layer / source</td><td>'+esc(jd.grp) + ' / ' + esc(jd.src)+'</td></tr></tbody></table></div>';
    h += '<div class="card"><h2>'+icon('terminal','var(--blue)')+'Tasks</h2><table class="t"><tbody>';
    (jd.tasks || []).forEach(function(t){
      h += '<tr><td>'+esc(t.key)+'</td><td class="hint">'+esc(t.type)+'</td></tr>';
    });
    h += '</tbody></table><div class="hint">Generated jobs chain discover_tables \u2192 ingest/clean (For Each over discovered tables) \u2192 models/reports \u2192 self_heal.</div></div></div>';
  } else if (S.jt === 'meta'){
    h += '<div class="card"><h2>'+icon('file','var(--blue)')+'Metadata files for source '+esc(jd.src)+'</h2>';
    var meta = jd.meta || [];
    if (!meta.length){ h += '<div class="hint">No metadata files found for this source.</div>'; }
    else {
      h += '<table class="t"><thead><tr><th>Layer</th><th>File</th><th></th></tr></thead><tbody>';
      meta.forEach(function(m){
        h += '<tr><td>'+esc(m.layer)+'</td><td>'+esc(m.name)+'</td><td><a data-act="vmeta" data-p="'+esc(m.path)+'">view</a></td></tr>';
      });
      h += '</tbody></table>';
    }
    var vm = window.__vm;
    if (vm && !vm.error){ h += '<pre class="code" style="max-height:300px;overflow:auto">'+esc(vm.content || '')+'</pre>'; }
    if (vm && vm.error){ h += '<div class="errcard">'+esc(vm.error)+'</div>'; }
    h += '</div>';
  }
  return h;
}

/* ================= AI DIAGNOSIS ================= */
function renderDiagnosis(){
  var root = el('sec-diagnosis');
  var d = window.__dx || {};
  var h = seg('dxtab', [{k:'dx',t:'Diagnosis'},{k:'past',t:'Past fixes'}], S.dxtab);
  if (S.dxtab === 'past'){
    var reps = d.repairs || [];
    h += '<div class="card"><h2>'+icon('wrench','var(--blue)')+'Repairs raised from this app</h2><table class="t"><thead><tr><th>Run</th><th>When</th></tr></thead><tbody>';
    reps.forEach(function(r){
      h += '<tr><td>'+esc(r.run_id)+'</td><td>'+esc(r.ts ? new Date(r.ts).toLocaleString() : '')+'</td></tr>';
    });
    if (!reps.length){ h += '<tr><td colspan="2" class="hint">No repairs yet. self_heal also auto-repairs transient failures at the end of every job run.</td></tr>'; }
    h += '</tbody></table></div>';
    setHTML(root, h);
    return;
  }
  var dx = d.dx || null;
  if (!dx){
    var failed = d.failed || [];
    h += '<div class="card"><h2>'+icon('bolt','var(--blue)')+'Diagnose a failed job</h2>'+
      '<div class="hint">Pick a job whose last run failed. The app reads the failed task logs, classifies the failure with MDIF self-heal rules (transient / metadata / unknown), and proposes a fix.</div></div>';
    h += '<div class="card"><table class="t"><thead><tr><th>Job</th><th>Failed</th><th></th></tr></thead><tbody>';
    failed.forEach(function(r){
      h += '<tr><td>'+esc(r.name)+'</td><td>'+(r.last ? esc(r.last.ago || '') + ' ago' : '')+'</td>'+
        '<td><button class="btn sm primary" data-act="dxjob" data-id="'+esc(r.id)+'">'+icon('bolt')+'Diagnose</button></td></tr>';
    });
    if (!failed.length){ h += '<tr><td colspan="3" class="hint">No jobs with a failed last run. All healthy.</td></tr>'; }
    h += '</tbody></table></div>';
    setHTML(root, h);
    return;
  }
  if (dx.error){
    h += '<div class="errcard">'+esc(dx.error)+'</div>';
    setHTML(root, h);
    return;
  }
  h += '<div class="grid2">'+
    '<div class="card"><h2>'+icon('bolt','var(--blue)')+'Root cause (suggested)</h2><pre class="code">'+
    'Classification: '+esc(dx.cls || 'unknown')+'\n'+esc(dx.root || '')+'\nScope: metadata · framework'+'</pre></div>'+
    '<div class="card"><h2>'+icon('eye','var(--blue)')+'Evidence</h2><pre class="code">'+
    'Job: '+esc(dx.name || '')+'\nFailed run: '+esc(dx.failed_run ? dx.failed_run.id + ' (' + dx.failed_run.ago + ' ago)' : '—')+
    '\nLast good run: '+esc(dx.last_good ? dx.last_good.id + ' (' + dx.last_good.ago + ' ago)' : 'none found')+
    '\n\n'+esc(dx.evidence || '(no logs)')+'</pre></div></div>';
  h += '<div class="card"><h2>'+icon('pencil','var(--blue)')+'Proposed fix</h2><pre class="code">'+esc(dx.fix || '—')+'</pre></div>';
  h += '<div class="card"><h2>'+icon('warn','var(--blue)')+'Guardrails</h2><table class="t"><thead><tr><th>Fix scope</th><th>Action</th></tr></thead><tbody>'+
    '<tr><td>runtime / infra (transient)</td><td>Apply and rerun \u2014 repair via Jobs API</td></tr>'+
    '<tr><td>metadata / code</td><td>Raise a commit for approval \u2014 edit the JSON first</td></tr></tbody></table></div>';
  h += '<div class="btnrow">';
  if (dx.cls === 'transient' && dx.failed_run){
    h += '<button class="btn primary" data-act="repair" data-id="'+esc(dx.failed_run.id)+'">'+icon('wrench')+'Repair run</button>';
  }
  if (dx.src){ h += '<button class="btn" data-nav="versions">'+icon('pr')+'View metadata (raise change)</button>'; }
  h += '<button class="btn" data-act="dxdismiss">'+icon('fail')+'Dismiss</button></div>';
  setHTML(root, h);
}

/* ================= VERSIONS ================= */
function renderVersions(){
  var root = el('sec-versions');
  var d = window.__ver || {};
  var rows = d.rows || [];
  if (!S.verSel && rows.length){ S.verSel = rows[0].source; }
  var sel = null;
  rows.forEach(function(r){ if (r.source === S.verSel){ sel = r; } });
  var h = '<div class="grid2"><div class="card"><h2>'+icon('search','var(--blue)')+'Source</h2><label class="lbl">Pick a source<select id="versel">';
  rows.forEach(function(r){
    h += '<option'+(r.source === S.verSel ? ' selected' : '')+'>'+esc(r.source)+'</option>';
  });
  h += '</select></label><div class="hint">A source is promoted bronze \u2192 silver \u2192 gold by adding layer metadata. Promote to silver writes default clean specs for every bronze table, commits them, and runs the silver generator.</div></div>';
  h += '<div class="card"><h2>'+icon('layers','var(--blue)')+'Promotion path</h2><div class="grid3">';
  if (sel){
    h += '<div class="card"><h2>'+icon('table','var(--blue)')+'Bronze</h2><b>'+(sel.bronze.tables || 0)+'</b><span class="hint">tables ingested · deployed</span></div>';
    h += '<div class="card" style="'+(sel.silver.on ? '' : 'opacity:.6')+'"><h2>'+icon('database','var(--blue)')+'Silver</h2><b>'+(sel.silver.on ? (sel.silver.cleans + ' cleans · ' + sel.silver.models + ' models') : 'not configured')+'</b>'+
      (sel.silver.on ? '<span class="hint">deployed</span>' : '<span class="hint">awaiting promotion</span>')+'</div>';
    h += '<div class="card" style="'+(sel.gold.on ? '' : 'opacity:.6')+'"><h2>'+icon('sparkles','var(--blue)')+'Gold</h2><b>'+(sel.gold.on ? (sel.gold.reports + ' reports') : 'not configured')+'</b>'+
      (sel.gold.on ? '<span class="hint">deployed</span>' : '<span class="hint">reports need SQL</span>')+'</div>';
  }
  h += '</div></div></div>';
  if (sel && !sel.silver.on){
    h += '<div class="btnrow"><button class="btn primary" data-act="promote" data-src="'+esc(sel.source)+'">'+icon('merge')+'Promote to Silver</button></div>';
  }
  h += seg('vtab', [{k:'history',t:'History'},{k:'files',t:'Metadata'}], S.vtab);
  if (S.vtab === 'history'){
    h += '<div class="card"><h2>'+icon('clock','var(--blue)')+'Deployment history (this app)</h2><table class="t"><thead><tr><th>When</th><th>Source</th><th>Layers</th><th>Jobs created</th><th>Message</th></tr></thead><tbody>';
    (d.history || []).slice().reverse().forEach(function(x){
      var jobs = [];
      Object.keys(x.jobs || {}).forEach(function(L){
        if (x.jobs[L]){ jobs.push(L + ':' + x.jobs[L]); }
      });
      h += '<tr><td>'+esc(x.ts ? new Date(x.ts).toLocaleString() : '')+'</td><td>'+esc(x.source)+'</td><td>'+esc((x.layers || []).join(', '))+'</td>'+
        '<td>'+esc(jobs.join(' · ') || '—')+'</td><td>'+esc(x.msg || '')+'</td></tr>';
    });
    if (!(d.history || []).length){ h += '<tr><td colspan="5" class="hint">No deployments recorded yet.</td></tr>'; }
    h += '</tbody></table></div>';
  } else {
    h += '<div class="card"><h2>'+icon('file','var(--blue)')+'Metadata files for '+esc(S.verSel || '')+'</h2><table class="t"><thead><tr><th>Layer</th><th>File</th><th></th></tr></thead><tbody>';
    ((sel && sel.files) || []).forEach(function(m){
      h += '<tr><td>'+esc(m.layer)+'</td><td>'+esc(m.name)+'</td><td><a data-act="vmeta" data-p="'+esc(m.path)+'">view</a></td></tr>';
    });
    if (!(sel && sel.files) || !sel.files.length){ h += '<tr><td colspan="3" class="hint">No files.</td></tr>'; }
    h += '</tbody></table>';
    var vm = d.detail;
    if (vm && vm.content){ h += '<pre class="code" style="max-height:300px;overflow:auto">'+esc(vm.content)+'</pre>'; }
    h += '</div>';
  }
  setHTML(root, h);
}

/* ================= HELP ================= */
function renderHelp(){
  var root = el('sec-help');
  var h = '<div class="grid2">';
  h += '<div class="card"><h2>'+icon('play','var(--blue)')+'Getting started</h2><div style="line-height:2">'+
    'Create your first ingestion (New ingestion wizard)<br>Deploy \u2014 metadata is written, committed, and generators create jobs<br>Run and watch it in Jobs<br></div></div>';
  h += '<div class="card"><h2>'+icon('book','var(--blue)')+'Field guide</h2><div style="line-height:2">'+
    'Source types: api (custom notebook), file (csv/json/parquet/excel)<br>Raw-trusted: primary keys, dedupe, write modes scd2/merge/append/overwrite<br>Triggers: manual, quartz cron, file arrival<br>Silver: clean rules + models · Gold: report SQL<br></div></div>';
  h += '<div class="card"><h2>'+icon('warn','var(--blue)')+'Troubleshooting checks</h2><div style="line-height:2">'+
    'Deployment stuck \u2192 check the git commit job run<br>Job not created \u2192 check the layer generator run<br>Failed run \u2192 AI diagnosis page classifies it (self_heal rules)<br></div></div>';
  h += '<div class="card"><h2>'+icon('bell','var(--blue)')+'Support and lineage</h2><div style="line-height:2">'+
    'Audit table: workspace.mdif_audit.mdif_ingestion_audit<br>Repo: sailesh-portfolio / Projects/Data Engineering/MDIF<br>Generators: mdif_bronze/silver/gold_generator<br></div></div>';
  h += '</div><button class="btn" data-nav="overview">'+icon('back')+'Back to Overview</button>';
  setHTML(root, h);
}

/* ---------------- events ---------------- */
document.addEventListener('click', function(ev){
  var t = ev.target;
  var stop = function(){ ev.stopPropagation(); ev.preventDefault(); };
  /* click ripple on buttons */
  try{
    var bb = t.closest ? t.closest('.btn') : null;
    if (bb){
      var rc = bb.getBoundingClientRect();
      var sz = Math.max(rc.width, rc.height);
      var sp = document.createElement('span');
      sp.className = 'ripple';
      sp.style.width = sp.style.height = sz + 'px';
      sp.style.left = (ev.clientX - rc.left - sz / 2) + 'px';
      sp.style.top = (ev.clientY - rc.top - sz / 2) + 'px';
      bb.appendChild(sp);
      setTimeout(function(){ if (sp.parentNode){ sp.parentNode.removeChild(sp); } }, 580);
    }
  }catch(e7){}
  while (t && t !== document){
    if (t.getAttribute && t.getAttribute('data-stop')){ return; }
    var navp = t.getAttribute && t.getAttribute('data-nav');
    if (navp){ stop(); nav(navp); return; }
    if (t.getAttribute && t.getAttribute('data-seg')){
      var segp = t.parentElement;
      var segid = segp.id;
      var k = t.getAttribute('data-seg');
      stop();
      var btns = segp.querySelectorAll('.seg-btn');
      for (var i = 0; i < btns.length; i++){ btns[i].classList.toggle('on', btns[i].getAttribute('data-seg') === k); }
      if (segid === 'ovrange'){ S.range = k; renderOverview(); }
      else if (segid === 'jf'){ S.jf = k; renderJobs(); }
      else if (segid === 'jt'){
        S.jt = k;
        renderJobs();
        try{
          var jd0 = document.querySelector('.jdetail');
          if (jd0){
            jd0.classList.remove('tabgo'); void jd0.offsetWidth; jd0.classList.add('tabgo');
            setTimeout(function(){ jd0.classList.remove('tabgo'); }, 440);
          }
        }catch(e9){}
      }
      else if (segid === 'dxtab'){ S.dxtab = k; renderDiagnosis(); }
      else if (segid === 'vtab'){ S.vtab = k; renderVersions(); }
      return;
    }
    var act = t.getAttribute && t.getAttribute('data-act');
    if (act){
      stop();
      var M = curM();
      if (act === 'refresh'){
        var rsvg = t.querySelector ? t.querySelector('svg') : null;
        if (rsvg){ rsvg.classList.add('spin'); setTimeout(function(){ rsvg.classList.remove('spin'); }, 850); }
        refreshJobs();
      }
      else if (act === 'navjobs'){ S.page = 'jobs'; jobAct('detail|||back'); render(); }
      else if (act === 'wm'){ var wi = parseInt(t.getAttribute('data-i'), 10); if (M.tables && M.tables[wi]){ M.tables[wi].write_mode = t.getAttribute('data-val'); S.mts = Date.now(); renderWizard(); } }
      else if (act === 'tgl'){ var gi = parseInt(t.getAttribute('data-i'), 10), gk = t.getAttribute('data-k'); if (M.tables && M.tables[gi]){ M.tables[gi][gk] = (M.tables[gi][gk] === false); S.mts = Date.now(); renderWizard(); } }
      else if (act === 'freq'){ M.freq = t.getAttribute('data-k'); syncCron(M); S.mts = Date.now(); renderWizard(); }
      else if (act === 'wd'){ var dd = t.getAttribute('data-k'); M.wdays = M.wdays || []; var ix2 = M.wdays.indexOf(dd); if (ix2 >= 0){ M.wdays.splice(ix2, 1); } else { M.wdays.push(dd); } syncCron(M); S.mts = Date.now(); renderWizard(); }
      else if (act === 'kind'){ M.kind = t.getAttribute('data-k'); S.mts = Date.now(); renderWizard(); }
      else if (act === 'tm'){ M.trigger_mode = t.getAttribute('data-k'); S.mts = Date.now(); renderWizard(); }
      else if (act === 'wnext'){
        if (M.step === 1 && !(M.tables || []).length){
          var tt = {name: 'data', kind: M.kind === 'file' ? 'file' : 'api',
                    infer_schema: true, dedupe: true, write_mode: 'scd2'};
          if (tt.kind === 'api'){ tt.notebook = M.notebook; tt.params = M.params; tt.timeout = M.timeout; }
          else { tt.path = M.path; tt.fmt = M.fmt; tt.options = M.options; }
          M.tables = [tt];
        }
        wizGo(M.step + 1, 'next');
      }
      else if (act === 'wback'){ wizGo(M.step - 1, 'back'); }
      else if (act === 'wdraft'){ S.mts = Date.now(); wizBridge('goto', M.step); }
      else if (act === 'wdeploy'){
        S.mts = Date.now();
        wizBridge('goto', M.step);
        setTimeout(function(){ _bridge('__deploy__', 'start'); }, 700);
      }
      else if (act === 'wreset'){ _bridge('__deploy__', 'reset'); }
      else if (act === 'addtab'){
        M.tables = M.tables || [];
        var nt = {name: 'table' + (M.tables.length + 1), kind: M.kind === 'file' ? 'file' : 'api',
                  infer_schema: true, dedupe: true, write_mode: 'scd2'};
        if (nt.kind === 'api'){ nt.notebook = M.notebook; nt.params = M.params; nt.timeout = M.timeout; }
        else { nt.path = M.path; nt.fmt = M.fmt; nt.options = M.options; }
        M.tables.push(nt); S.mts = Date.now(); renderWizard();
      }
      else if (act === 'rmtab'){
        M.tables.splice(parseInt(t.getAttribute('data-i'), 10), 1);
        S.mts = Date.now(); renderWizard();
      }
      else if (act === 'kvadd'){ kvAdd(t.getAttribute('data-kv') || ''); }
      else if (act === 'kvx'){ kvDel(t.getAttribute('data-kv') || '', t.getAttribute('data-old') || ''); }
      else if (act === 'jlayer'){
        S.jlayer = t.getAttribute('data-k') || 'all';
        renderJobs();
      }
      else if (act === 'jsel'){
        S.jsel = t.getAttribute('data-id');
        S.runSel = null; S.jt = 'runs';
        renderJobs();
        jobAct('detail|||' + S.jsel);
      }
      else if (act === 'jdback'){
        S.jsel = null; window.__jd = null; S.runSel = null;
        renderJobs();
        jobAct('detail|||back');
      }
      else if (act === 'run'){ jobAct('run|||' + t.getAttribute('data-id') + '|||' + (t.getAttribute('data-src') || '')); }
      else if (act === 'cancel'){ jobAct('cancel|||' + t.getAttribute('data-id')); }
      else if (act === 'detail'){ S.runSel = null; jobAct('detail|||' + t.getAttribute('data-id')); }
      else if (act === 'runtasks'){ S.runSel = t.getAttribute('data-id'); jobAct('runtasks|||' + S.runSel); renderJobs(); }
      else if (act === 'repair'){ jobAct('repair|||' + t.getAttribute('data-id')); }
      else if (act === 'dxjob'){ jobAct('diagnose|||' + t.getAttribute('data-id')); }
      else if (act === 'dxdismiss'){ jobAct('dxdismiss'); }
      else if (act === 'vmeta'){ jobAct('vmeta|||' + t.getAttribute('data-p')); }
      else if (act === 'promote'){ jobAct('promote|||' + t.getAttribute('data-src')); }
      else if (act === 'runjob'){ jobAct('run|||' + t.getAttribute('data-id') + '|||' + (t.getAttribute('data-src') || '')); }
      return;
    }
    t = t.parentElement;
  }
}, true);
function inp(ev){
  var t = ev.target;
  if (!t.getAttribute){ return; }
  var kvpi = t.getAttribute('data-kv');
  if (kvpi && t.classList && (t.classList.contains('kvkey') || t.classList.contains('kvval'))){
    var box = t.closest ? t.closest('.kvwrap') : null;
    if (box){
      kvSet(kvpi, kvRebuildJSON(box));
      S.mts = Date.now();
    }
    return;
  }
  var k = t.getAttribute('data-k'), tk = t.getAttribute('data-tk');
  if (!k && !tk){ return; }
  var M = curM();
  S.mts = Date.now();
  var val = (t.type === 'checkbox') ? t.checked : t.value;
  if (k){
    if (k.indexOf('.') < 0){ M[k] = val; }
    else {
      var pa = k.split('.');
      M[pa[0]] = M[pa[0]] || {};
      M[pa[0]][pa[1]] = val;
    }
  } else if (tk){
    var ix = parseInt(tk.split('.')[0], 10), fld = tk.split('.')[1];
    if (M.tables && M.tables[ix]){ M.tables[ix][fld] = val; }
  }
}
document.addEventListener('input', inp);
document.addEventListener('change', function(ev){
  var t = ev.target;
  if (t.id === 'versel'){ S.verSel = t.value; renderVersions(); return; }
  if (t.id === 'jsearch'){ S.jsearch = t.value; renderJobs(); return; }
  inp(ev);
  var tkf = t.getAttribute && t.getAttribute('data-tk');
  if (tkf && tkf.split('.').pop() === 'fmt'){ renderWizard(); }
  var dkf = t.getAttribute && t.getAttribute('data-k');
  if (dkf === 'rtime' || dkf === 'rh' || dkf === 'tz'){
    var Mc = curM();
    if (Mc.trigger_mode === 'cron' || Mc.trigger_mode === 'both'){ syncCron(Mc); }
    renderWizard();
  }
});

/* ---------------- push receiver ---------------- */
window.__push = function(d){
  try{
    if (!d){ return; }
    window.__ov = d.overview || null;
    window.__jobs = d.jobs || null;
    window.__jd = d.job_detail || null;
    window.__rt = d.run_tasks || null;
    window.__dx = d.diagnosis || null;
    window.__ver = d.versions || null;
    window.__vm = d.vmeta || null;
    window.__plan = d.plan || null;
    window.__wz = d.wiz || null;
    window.__dep = (d.deploy_idle ? null : (d.deploy || null));
    /* wizard model: server wins unless client navigated or typed more recently */
    if (d.wiz){
      if (S.navAt && Date.now() - S.navAt < 2500){
        var keep = S.M;
        S.M = Object.assign({}, d.wiz, keep);
        if (d.wiz.error){
          S.M.step = d.wiz.step;
          S.M.error = d.wiz.error;
          S.navAt = 0;
        } else {
          S.M.step = keep.step;
          S.M.error = '';
        }
      } else if (S.M && S.mts && S.mts > (d.wiz.ts || 0)){
        var keep2 = S.M;
        S.M = Object.assign({}, d.wiz, keep2);
        S.M.step = keep2.step;
        S.M.error = keep2.error;
      } else {
        S.M = Object.assign(defaultM(), d.wiz);
      }
    }
    if (d.deploy_reset_wiz){ S.M = null; }
    if (d.page){
      var newPage = d.page;
      if (newPage !== S.page){
        S.page = newPage;
        if (newPage === 'jobs' && !(d.job_detail)){ S.runSel = null; window.__jd = null; }
      }
    }
    toasts(d.toasts);
    render();
  }catch(e){ /* keep the canvas alive */ }
};
window.parent.__mdifCanvas = window;

/* ---------------- boot ---------------- */
function boot(){
  var remount = false;
  try{ remount = !!window.parent.__mdifBooted3; }catch(e0){}
  if (remount){
    /* a bridge-triggered remount replays every entrance animation; silence it */
    document.body.classList.add('remounting');
    setTimeout(function(){ document.body.classList.remove('remounting'); }, 900);
  }
  var c = el('cloak');
  if (c){
    try{ c.classList.add('gone'); }catch(e5a){}
    setTimeout(function(){
      if (c.parentNode){ c.parentNode.removeChild(c); }
      else { c.style.display = 'none'; }
    }, 300);
  }
  if (!S.page){ S.page = 'overview'; }
  var latest = null;
  try{ latest = window.parent.__mdifLatest; }catch(e){}
  if (latest && latest.page){ window.__push(latest); }
  else{ render(); }
  try{
    if (window.parent.__mdifBooted3){ /* remount: silent */ }
    window.parent.__mdifBooted3 = true;
  }catch(e){}
  fit(); setTimeout(fit, 300);
}
if (document.readyState === 'loading'){ document.addEventListener('DOMContentLoaded', boot); }
else { boot(); }
})();
"""


MOTION_JS = r"""
/* ============ v3.2 micro-interaction overlay (independent IIFE) ============ */
(function(){
'use strict';
var RM=false;
try{ RM=!!(window.matchMedia&&window.matchMedia('(prefers-reduced-motion: reduce)').matches); }catch(e0){}
function one(s,r){ return (r||document).querySelector(s); }
function qa(s,r){ return Array.prototype.slice.call((r||document).querySelectorAll(s)); }
/* live skeleton loader (global so the main render functions can use it) */
window.loaderHTML = function(msg){
  return '<div class="jempty" style="padding:30px 20px;gap:12px">'+
    '<span class="skl-ring"></span><b>'+(msg||'Loading')+'</b>'+
    '<div class="sklwrap">'+
    '<div class="skl" style="height:54px"></div>'+
    '<div class="skl" style="height:32px;width:82%"></div>'+
    '<div class="skl" style="height:32px;width:64%"></div>'+
    '<div class="skl" style="height:118px"></div></div></div>';
};
/* page-switch crossfade: soft dissolve on every section change (user nav and
   push-driven page change). Applied to #main so pushquiet can't suppress it. */
var __pt;
function pulse(){
  try{
    document.body.classList.add('anim');
    if(__pt){ clearTimeout(__pt); }
    __pt = setTimeout(function(){ document.body.classList.remove('anim'); }, 1200);
  }catch(e0){}
}
function ptx(){
  try{
    pulse();
    var m = document.getElementById('main');
    if (!m){ return; }
    m.classList.remove('ptx'); void m.offsetWidth; m.classList.add('ptx');
    setTimeout(function(){ m.classList.remove('ptx'); }, 320);
  }catch(e1){}
}
try{
  if (typeof window.nav === 'function'){
    var _nav = window.nav;
    window.nav = function(p){ ptx(); return _nav(p); };
  }
}catch(e2){}
setTimeout(function(){ try{ pulse(); }catch(e8){} }, 60);

/* animated count-up for stat numbers */
function animNum(el){
  if(RM||!el||el.__busy){ return; }
  var raw=(el.textContent||'').trim();
  var m=raw.match(/^(\d[\d,]*)(\s*%?)$/);
  if(!m){ return; }
  var end=parseInt(m[1].replace(/,/g,''),10);
  if(!isFinite(end)){ return; }
  if(end===0||el.__cv===raw){ el.__cv=raw; return; }
  el.__cv=raw; el.__busy=true;
  var suf=raw.slice(m[1].length), t0=null, dur=680;
  function step(t){
    if(t0===null){ t0=t; }
    var p=Math.min(1,(t-t0)/dur), e=1-Math.pow(1-p,3);
    el.textContent=Math.round(end*e).toLocaleString()+suf;
    if(p<1){ requestAnimationFrame(step); }
    else{ el.textContent=end.toLocaleString()+suf; el.__busy=false; }
  }
  if(window.requestAnimationFrame){ requestAnimationFrame(step); } else { el.__busy=false; }
}
function scanNums(root){ try{ if(!document.body.classList.contains('anim')){ return; } qa('.stat .num',root).forEach(animNum); }catch(e5){} }

/* pointer-follow spotlight */
document.addEventListener('pointermove',function(ev){
  var t=ev.target;
  if(!t||!t.closest){ return; }
  var c=t.closest('.card,.card-lg,.stat,.jitem,.kindcard');
  if(!c){ return; }
  var r=c.getBoundingClientRect();
  if(!r.width||!r.height){ return; }
  c.style.setProperty('--mx',((ev.clientX-r.left)/r.width*100).toFixed(1)+'%');
  c.style.setProperty('--my',((ev.clientY-r.top)/r.height*100).toFixed(1)+'%');
},true);

/* overlay ripples on chips / nav / seg */
document.addEventListener('pointerdown',function(ev){
  if(RM){ return; }
  var t=ev.target;
  if(!t||!t.closest){ return; }
  var b=t.closest('.chip,.nav-btn,.seg-btn');
  if(!b){ return; }
  var r=b.getBoundingClientRect();
  var s=Math.max(r.width,r.height)*1.15;
  var sp=document.createElement('span');
  sp.className='mrip';
  sp.style.width=s+'px'; sp.style.height=s+'px';
  sp.style.left=(ev.clientX-r.left-s/2)+'px';
  sp.style.top=(ev.clientY-r.top-s/2)+'px';
  sp.style.background=b.classList.contains('on')?'rgba(255,255,255,.4)':'rgba(36,87,214,.16)';
  b.appendChild(sp);
  setTimeout(function(){ if(sp.parentNode){ sp.parentNode.removeChild(sp); } },620);
},true);

/* mark running rows so they glow */
function markRunning(root){
  qa('.jitem',root).forEach(function(it){
    var run=!!it.querySelector('.pill.run');
    if(it.classList.contains('has-run')!==run){ it.classList.toggle('has-run',run); }
  });
}

/* keyboard hints in the list footer */
function kbdHints(root){
  var hints=qa('.jlist .hint',root);
  var h=hints[hints.length-1];
  if(h&&!h.__kbd){
    h.__kbd=true;
    var sp=document.createElement('span');
    sp.className='kbd-hints';
    sp.innerHTML='<kbd>\u2191</kbd><kbd>\u2193</kbd> navigate \u00b7 <kbd>/</kbd> search';
    h.appendChild(sp);
  }
}

/* re-hook after every re-render of a section */
function wire(sel,fn){
  var n=one(sel);
  if(n&&window.MutationObserver){
    try{ new MutationObserver(function(){ fn(n); }).observe(n,{childList:true,subtree:true}); }catch(e1){}
  }
}
wire('#sec-jobs',function(n){ try{ window.__mdifMutTs = Date.now(); }catch(e6){} markRunning(n); scanNums(n); kbdHints(n); });
wire('#sec-overview',function(n){ try{ window.__mdifMutTs = Date.now(); }catch(e7){} scanNums(n); });

/* keyboard: up/down selects jobs, / focuses search, Esc clears it */
document.addEventListener('keydown',function(ev){
  var ae=document.activeElement, typing=!!(ae&&/^(INPUT|TEXTAREA|SELECT)$/.test(ae.tagName));
  if(ev.key==='/'&&!typing){
    var sec0=one('#sec-jobs');
    if(sec0&&sec0.classList.contains('on')){
      var s=one('#jsearch');
      if(s){ ev.preventDefault(); s.focus(); if(s.select){ s.select(); } }
    }
    return;
  }
  if(ev.key==='Escape'&&typing&&ae.id==='jsearch'){
    ae.value='';
    ae.dispatchEvent(new Event('change',{bubbles:true}));
    ae.blur();
    return;
  }
  if(typing){ return; }
  var sec=one('#sec-jobs');
  if(!sec||!sec.classList.contains('on')){ return; }
  if(ev.key!=='ArrowDown'&&ev.key!=='ArrowUp'){ return; }
  var rows=qa('.jrows .jitem',sec);
  if(!rows.length){ return; }
  ev.preventDefault();
  var idx=-1;
  rows.forEach(function(r,i){ if(r.classList.contains('sel')){ idx=i; } });
  var n;
  if(idx<0){ n=(ev.key==='ArrowDown')?0:rows.length-1; }
  else{ n=(ev.key==='ArrowDown')?Math.min(rows.length-1,idx+1):Math.max(0,idx-1); }
  if(n===idx){ return; }
  rows.forEach(function(r){ r.classList.remove('sel'); });
  var t=rows[n];
  t.classList.add('sel');
  try{ t.scrollIntoView({block:'nearest',behavior:RM?'auto':'smooth'}); }catch(e2){ t.scrollIntoView(false); }
  t.click();
});

/* silence push-driven re-renders (kills the refresh flicker); soft dissolve on real data change */
(function(){
  var orig = window.__push;
  if (typeof orig !== 'function'){ return; }
  window.__push = function(d){
    var recent = false;
    try{ recent = Date.now() - (window.__mdifLastAct || 0) < 700; }catch(e0){}
    if (recent){ pulse(); }
    try{ orig(d); } finally {
      setTimeout(function(){
        try{
          if (typeof S !== 'undefined' && S && S.page !== window.__mdifPg){
            window.__mdifPg = S.page; ptx();
          }
        }catch(e4){}
        try{ document.body.classList.remove('pushquiet'); }catch(e2){}
      }, 30);
    }
  };
})();
document.addEventListener('pointerdown',function(){ try{ window.__mdifLastAct = Date.now(); }catch(e9){} },true);
function boot(){
  markRunning(document);
  scanNums(document);
  kbdHints(document);
}
if(document.readyState==='loading'){ document.addEventListener('DOMContentLoaded',boot); } else { boot(); }
})();
"""


A_JS = N_A_JS + MOTION_JS

