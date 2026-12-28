"""Pure f-string HTML views for Stock AI Chat, rendered through ui.theme.render().

All dynamic values are escaped with esc(); CSS blocks are plain strings fed icon data-URIs
via .replace() placeholders - never f-strings (braces would explode)."""
import html as _html
import math

from .icons import mask_url

RUPEE = "\u20b9"  # hoisted out of f-string expressions: backslashes there are a SyntaxError on Python < 3.12


def esc(v) -> str:
    return _html.escape(str(v), quote=True)


def _num(v, dec=2):
    try:
        return f"{float(v):,.{dec}f}"
    except (TypeError, ValueError):
        return esc(v)


def _inr(v, dec=2):
    """Indian digit grouping (12,34,567.89), matching the JS count-up formatter."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        return esc(v)
    s = f"{abs(v):.{dec}f}"
    whole, _, frac = s.partition(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        whole = ",".join(parts + [tail])
    return ("-" if v < 0 else "") + whole + (("." + frac) if frac else "")


# --------------------------------------------------------------------- topbar
_TOPBAR_CSS = """
.topbar{ display:flex; align-items:center; justify-content:space-between; gap:16px; padding:14px 18px;
  animation:rise .5s var(--ease) both; }
.tb-left{ display:flex; align-items:center; gap:14px; min-width:0; }
.tb-logo{ width:44px; height:44px; border-radius:13px; flex:none; position:relative;
  background:linear-gradient(135deg,var(--ink),var(--teal)); box-shadow:0 8px 18px -8px rgba(15,87,194,.55); }
.tb-logo::after{ content:""; position:absolute; inset:0; background:#fff;
  -webkit-mask:url("__LOGO__") center/23px 23px no-repeat; mask:url("__LOGO__") center/23px 23px no-repeat; }
.tb-title{ font-size:1.32rem; font-weight:800; letter-spacing:-.02em; line-height:1.1; }
.tb-sub{ font-size:.82rem; color:var(--muted); font-weight:600; margin-top:2px; }
.tb-sub b{ background:linear-gradient(90deg,var(--ink),var(--teal)); -webkit-background-clip:text; background-clip:text;
  -webkit-text-fill-color:transparent; }
.tb-right{ display:flex; gap:8px; flex-wrap:wrap; justify-content:flex-end; }
.chip{ display:inline-flex; align-items:center; gap:7px; padding:7px 12px; border-radius:999px;
  background:var(--surface2); border:1px solid var(--line); font-size:.78rem; font-weight:650; color:var(--text);
  transition:transform .3s var(--spring), border-color .25s; }
.chip:hover{ transform:translateY(-2px); border-color:var(--line2); }
.chip .dot{ width:8px; height:8px; border-radius:50%; flex:none; }
.dot.pos{ background:var(--pos); box-shadow:0 0 0 0 rgba(12,157,110,.5); animation:chipPulse 2.4s ease-out infinite; }
.dot.neg{ background:var(--neg); }
.dot.mut{ background:var(--line2); }
.chip-ico{ width:14px; height:14px; background:var(--ink); flex:none;
  -webkit-mask:url("__BOT__") center/contain no-repeat; mask:url("__BOT__") center/contain no-repeat; }
@keyframes chipPulse{ 0%{box-shadow:0 0 0 0 rgba(12,157,110,.45)} 70%,100%{box-shadow:0 0 0 7px rgba(12,157,110,0)} }
@media (max-width:760px){ .topbar{ flex-direction:column; align-items:flex-start; } }
""".replace("__LOGO__", mask_url("chart-line")).replace("__BOT__", mask_url("bot"))


def topbar(model_label="GPT-OSS 120B", connected=True, market_open=False, source="off",
           broker="Angel One"):
    mkt_dot = "pos" if source in ("ws", "poll") or market_open else "mut"
    mkt_txt = {"ws": "Streaming", "poll": "Polling"}.get(source) or (
        "Open" if market_open else "Closed")
    conn = (f'<div class="chip"><span class="dot pos"></span>{esc(broker)} · connected</div>' if connected
            else f'<div class="chip"><span class="dot neg"></span>{esc(broker)} · offline</div>')
    html = f"""
<div class="topbar surf">
  <div class="tb-left">
    <div class="tb-logo"></div>
    <div>
      <div class="tb-title">Stock AI</div>
      <div class="tb-sub">your live <b>portfolio analyst</b></div>
    </div>
  </div>
  <div class="tb-right">
    {conn}
    <div class="chip"><span class="dot {mkt_dot}" data-p="mktdot"></span><span data-p="mkt">NSE · {mkt_txt}</span></div>
    <div class="chip"><span class="chip-ico"></span>{esc(model_label)}</div>
  </div>
</div>"""
    return html, _TOPBAR_CSS


# ------------------------------------------------------------- portfolio snapshot
_SNAP_CSS = """
.snap{ position:relative; padding:16px 18px 14px; animation:rise .5s var(--ease) both; }
.stats{ display:flex; align-items:stretch; flex-wrap:wrap; gap:6px 0; }
.stat{ display:flex; gap:12px; align-items:center; padding:4px 22px; position:relative; flex:1 1 210px; min-width:200px; }
.stat + .stat::before{ content:""; position:absolute; left:0; top:20%; bottom:20%; border-left:2px dashed var(--line2); }
.stat-ico{ width:38px; height:38px; border-radius:11px; flex:none; }
.i-wallet{ background:var(--inkbg); -webkit-mask:url("__I1__") center/19px 19px no-repeat; mask:url("__I1__") center/19px 19px no-repeat; }
.i-coins{ background:var(--tealbg); -webkit-mask:url("__I2__") center/19px 19px no-repeat; mask:url("__I2__") center/19px 19px no-repeat; }
.i-trend{ background:var(--warmbg); -webkit-mask:url("__I3__") center/19px 19px no-repeat; mask:url("__I3__") center/19px 19px no-repeat; }
.i-activity{ background:var(--negbg); -webkit-mask:url("__I4__") center/19px 19px no-repeat; mask:url("__I4__") center/19px 19px no-repeat; }
.i-cash{ background:var(--inkbg); -webkit-mask:url("__I5__") center/19px 19px no-repeat; mask:url("__I5__") center/19px 19px no-repeat; }
.stat-label{ font-size:.7rem; font-weight:700; letter-spacing:.08em; text-transform:uppercase; color:var(--muted); }
.stat-value{ font-size:1.45rem; font-weight:800; letter-spacing:-.02em; margin-top:1px; }
.stat-value.pos{ color:var(--pos-ink); } .stat-value.neg{ color:var(--neg-ink); }
.stat-sub{ font-size:.74rem; font-weight:650; margin-top:1px; }
.stat-sub.pos{ color:var(--pos-ink); } .stat-sub.neg{ color:var(--neg-ink); } .stat-sub.mut{ color:var(--muted); }
.chips{ display:flex; flex-wrap:wrap; gap:9px; margin-top:14px; padding-top:13px; border-top:1px dashed var(--line); }
.hchip{ display:flex; align-items:center; gap:10px; padding:8px 12px; border-radius:12px;
  background:var(--surface2); border:1px solid var(--line); }
.hchip b{ font-weight:800; font-size:.84rem; letter-spacing:-.01em; }
.hchip small{ color:var(--muted); font-weight:600; font-size:.7rem; }
.pnl{ font-weight:800; font-size:.84rem; }
.pnl.pos{ color:var(--pos-ink); } .pnl.neg{ color:var(--neg-ink); }
.bar{ width:56px; height:5px; border-radius:99px; background:var(--line); overflow:hidden; flex:none; }
.bar i{ display:block; height:100%; border-radius:99px; transform-origin:0 50%; animation:fillbar .9s var(--ease) both; }
.bar i.pos{ background:linear-gradient(90deg,var(--pos),#3ecf9a); }
.bar i.neg{ background:linear-gradient(90deg,var(--neg),#f28b94); }
@media (max-width:760px){ .stat{ padding:4px 12px; } .stat + .stat::before{ display:none; } }

/* live-feed badge + per-chip live values (patched by the bridge in app.py) */
.live-badge{ position:absolute; top:10px; right:14px; z-index:2; font-size:.68rem; font-weight:750;
  padding:4px 10px; border-radius:999px; letter-spacing:.04em; transition:background .3s, color .3s; }
.live-badge.on{ color:var(--pos-ink); background:var(--posbg); }
.live-badge.idle{ color:var(--muted); background:var(--surface2); border:1px solid var(--line); }
.hchip .lp{ color:var(--ink); font-weight:700; }
.dpc{ font-size:.72rem; font-weight:750; padding:2px 8px; border-radius:999px; flex:none; }
.dpc.pos{ color:var(--pos-ink); background:var(--posbg); }
.dpc.neg{ color:var(--neg-ink); background:var(--negbg); }
""".replace("__I1__", mask_url("wallet")).replace("__I2__", mask_url("coins")) \
    .replace("__I3__", mask_url("trend-up")).replace("__I4__", mask_url("activity")) \
    .replace("__I5__", mask_url("banknote"))


def _count(value, dec, pre="", suf="", cls="", p=""):
    attr = f' data-p="{esc(p)}"' if p else ""
    return (f'<span class="mono {cls}"{attr} data-count="{esc(value)}" data-dec="{dec}" '
            f'data-pre="{esc(pre)}" data-suf="{esc(suf)}">{pre}{_inr(value, dec)}{suf}</span>')


def _hold_chip(r):
    raw = str(r.get("tradingsymbol") or "")
    pnl_pct = float(r.get("pnl_pct") or 0.0)
    day_pct = float(r.get("day_pct") or 0.0)
    cls = "pos" if pnl_pct >= 0 else "neg"
    dcls = "pos" if day_pct >= 0 else "neg"
    width = min(100.0, abs(pnl_pct))
    side = "left" if pnl_pct >= 0 else "right"
    return (f'<div class="hchip tilt"><b>{esc(raw)}</b>'
            f'<small>{int(float(r.get("quantity") or 0))} sh @ {_inr(r.get("averageprice"), 2)} · '
            f'<span class="lp mono" data-p="ltp|{esc(raw)}">{RUPEE}{_inr(r.get("ltp"), 2)}</span></small>'
            f'<span class="pnl {cls}" data-p="pnlc|{esc(raw)}">{"+" if pnl_pct >= 0 else ""}{_inr(pnl_pct, 1)}%</span>'
            f'<span class="dpc {dcls}" data-p="dpc|{esc(raw)}">{"+" if day_pct >= 0 else ""}{_inr(day_pct, 2)}%</span>'
            f'<span class="bar"><i class="{cls}" style="width:{width:.0f}%;{side}:0"></i></span></div>')


def src_label(source):
    """(badge text, badge class) describing the live-feed source."""
    if source == "angel":
        return "Live · Angel One", "on"
    if source == "poll":
        return "Live · Yahoo fallback", "on"
    return "Feed idle · no recent tick", "idle"


def portfolio_snapshot(records, totals, source="off", cash=None):
    if records:
        _lb, _lb_cls = src_label(source)
    else:
        _lb, _lb_cls = "No holdings tracked yet", "idle"
    pnl = float(totals.get("pnl") or 0.0)
    pnl_pct = float(totals.get("pnl_pct") or 0.0)
    day = float(totals.get("day_pnl") or 0.0)
    pnl_cls = "pos" if pnl >= 0 else "neg"
    day_cls = "pos" if day >= 0 else "neg"
    chips = "".join(_hold_chip(r) for r in records) or '<div class="hchip"><small>no holdings yet</small></div>'
    cash_html = ""
    if cash is not None:
        cash_html = ('<div class="stat"><div class="stat-ico i-cash"></div><div>'
                     '<div class="stat-label">Cash available</div>'
                     f'<div class="stat-value">{_count(cash, 0, RUPEE)}</div>'
                     '<div class="stat-sub mut">available to trade</div></div></div>')
    html = f"""
<div class="snap surf">
  <div class="live-badge {_lb_cls}" data-p="src">● {_lb}</div>
  <div class="stats">
    <div class="stat"><div class="stat-ico i-wallet"></div><div>
      <div class="stat-label">Invested</div>
      <div class="stat-value">{_count(totals.get("invested", 0), 0, RUPEE)}</div></div></div>
    <div class="stat"><div class="stat-ico i-coins"></div><div>
      <div class="stat-label">Current value</div>
      <div class="stat-value">{_count(totals.get("current", 0), 0, RUPEE, p="cur")}</div></div></div>
    <div class="stat"><div class="stat-ico i-trend"></div><div>
      <div class="stat-label">Total P&amp;L</div>
      <div class="stat-value {pnl_cls}" data-p="pnlv">{_count(abs(pnl), 0, RUPEE if pnl >= 0 else "-" + RUPEE, p="pnl")}</div>
      <div class="stat-sub {pnl_cls}" data-p="pnlp">{"+" if pnl_pct >= 0 else ""}{_inr(pnl_pct, 2)}% all-time</div></div></div>
    <div class="stat"><div class="stat-ico i-activity"></div><div>
      <div class="stat-label">Today</div>
      <div class="stat-value {day_cls}" data-p="dayv">{_count(abs(day), 0, RUPEE if day >= 0 else "-" + RUPEE, p="day")}</div>
      <div class="stat-sub {day_cls}" data-p="days">vs previous close</div></div></div>
    {cash_html}
  </div>
  <div class="chips">{chips}</div>
</div>"""
    rows = math.ceil(max(1, len(records)) / 4)
    height = 210 + rows * 58 + (40 if cash is not None else 0)
    return html, _SNAP_CSS, height


# ----------------------------------------------------------------- error card
_ERR_CSS = """
.err{ display:flex; align-items:center; gap:14px; padding:16px 18px; animation:rise .5s var(--ease) both; }
.err-ico{ width:40px; height:40px; border-radius:12px; flex:none; background:var(--negbg);
  -webkit-mask:url("__I1__") center/20px 20px no-repeat; mask:url("__I1__") center/20px 20px no-repeat; }
.err b{ display:block; font-size:.98rem; font-weight:800; }
.err small{ display:block; font-size:.85rem; color:var(--muted); line-height:1.5; margin-top:3px; }
""".replace("__I1__", mask_url("alert"))


def error_card(title, detail=""):
    html = f"""
<div class="err surf">
  <div class="err-ico"></div>
  <div><b>{esc(title)}</b><small>{esc(detail)}</small></div>
</div>"""
    return html, _ERR_CSS, 96


# ---------------------------------------------------------------- order ticket
_TICKET_CSS = """
.tkt{ padding:16px 18px 14px; animation:rise .5s var(--ease) both; }
.tkt-head{ display:flex; align-items:center; justify-content:space-between; gap:12px; }
.tkt-title{ font-size:.7rem; font-weight:750; letter-spacing:.09em; text-transform:uppercase; color:var(--muted); }
.tkt-side{ display:inline-flex; align-items:center; gap:8px; padding:6px 14px; border-radius:999px;
  font-size:.84rem; font-weight:800; letter-spacing:.05em; }
.tkt-side::before{ content:""; width:8px; height:8px; border-radius:50%; background:currentColor; }
.tkt-side.buy{ color:var(--pos-ink); background:var(--posbg); }
.tkt-side.sell{ color:var(--neg-ink); background:var(--negbg); }
.tkt-sym{ font-size:1.55rem; font-weight:800; letter-spacing:-.02em; margin-top:10px; }
.tkt-ex{ font-size:.64rem; font-weight:750; letter-spacing:.07em; color:var(--muted);
  border:1px solid var(--line2); border-radius:6px; padding:3px 7px; margin-left:10px; vertical-align:middle; }
.tkt-sub{ font-size:.78rem; color:var(--muted); font-weight:600; margin-top:3px; }
.tkt-grid{ display:flex; flex-wrap:wrap; gap:8px 0; margin-top:13px; padding-top:12px; border-top:1px dashed var(--line); }
.tkt-cell{ flex:1 1 130px; min-width:120px; padding:2px 14px; position:relative; }
.tkt-cell + .tkt-cell::before{ content:""; position:absolute; left:0; top:15%; bottom:15%; border-left:2px dashed var(--line2); }
.tkt-k{ font-size:.66rem; font-weight:700; letter-spacing:.07em; text-transform:uppercase; color:var(--muted); }
.tkt-v{ font-size:1rem; font-weight:800; margin-top:2px; }
.tkt-v.buy{ color:var(--pos-ink); } .tkt-v.sell{ color:var(--neg-ink); }
.tkt-wait{ margin-top:12px; font-size:.74rem; color:var(--warm-ink); font-weight:700;
  display:flex; align-items:center; gap:8px; }
.tkt-wait::before{ content:""; width:7px; height:7px; border-radius:50%; background:var(--warm);
  box-shadow:0 0 0 0 rgba(245,158,11,.45); animation:tktPulse 2s ease-out infinite; }
@keyframes tktPulse{ 0%{box-shadow:0 0 0 0 rgba(245,158,11,.4)} 70%,100%{box-shadow:0 0 0 8px rgba(245,158,11,0)} }
"""


def order_ticket(t):
    """Confirmation card for a drafted order. Pure display - nothing has executed."""
    side = "SELL" if str(t.get("side") or "").upper() == "SELL" else "BUY"
    scls = side.lower()
    qty = int(float(t.get("quantity") or 0))
    otype = "LIMIT" if str(t.get("order_type") or "").upper() == "LIMIT" else "MARKET"
    product = str(t.get("product") or "DELIVERY").upper()
    price = float(t.get("price") or 0.0)
    ltp = float(t.get("ltp") or 0.0)
    eff = price if (otype == "LIMIT" and price > 0) else (ltp if ltp > 0 else 0.0)
    est = qty * eff
    type_txt = (f"Limit {RUPEE}{_inr(price, 2)}" if otype == "LIMIT"
                else f"Market ~{RUPEE}{_inr(ltp, 2)}")
    prod_txt = "Delivery · CNC" if product == "DELIVERY" else "Intraday · MIS"
    html = f"""
<div class="tkt surf">
  <div class="tkt-head">
    <div class="tkt-title">Order ticket · awaiting your confirmation</div>
    <div class="tkt-side {scls}">{side}</div>
  </div>
  <div class="tkt-sym">{esc(t.get("symbol"))}<span class="tkt-ex">NSE</span></div>
  <div class="tkt-sub">Drafted from live data · Confirm places a REAL order on Angel One</div>
  <div class="tkt-grid">
    <div class="tkt-cell"><div class="tkt-k">Quantity</div><div class="tkt-v">{qty:,} shares</div></div>
    <div class="tkt-cell"><div class="tkt-k">Order type</div><div class="tkt-v">{type_txt}</div></div>
    <div class="tkt-cell"><div class="tkt-k">Product</div><div class="tkt-v">{prod_txt}</div></div>
    <div class="tkt-cell"><div class="tkt-k">Est. value</div><div class="tkt-v {scls}">{RUPEE}{_inr(est, 0)}</div></div>
  </div>
  <div class="tkt-wait">Pending your review · real money</div>
</div>"""
    return html, _TICKET_CSS, 205
