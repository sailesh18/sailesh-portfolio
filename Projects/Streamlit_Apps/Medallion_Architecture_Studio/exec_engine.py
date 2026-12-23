"""In-app execution engine: runs the design DAG top-to-bottom on sample data.

Databricks Workflows remain the production target (the design document maps
cleanly onto job tasks later); inside the app we execute the SAME graph on a
seeded sample so every purpose is real: landing copies bytes as received, raw
adds audit columns, raw_trusted dedupes and quarantines, silver purposes
cleanse/conform/enrich, model builds a small star schema, aggregate rolls up,
mart projects, report computes KPIs. The canvas then shows per-node status and
row counts - the monitoring layer of the spec.
"""
import io
import random
import re
import time

import pandas as pd


# --------------------------------------------------------------------- sample source

def _sample_orders(n=180, seed=7):
    rng = random.Random(seed)
    products = [("Flat White", "coffee", 4.5), ("Latte", "coffee", 5.0), ("Cold Brew", "coffee", 5.5),
                ("Espresso", "coffee", 3.5), ("Chai Latte", "tea", 4.75), ("Green Tea", "tea", 3.9),
                ("Croissant", "bakery", 3.2), ("Banana Bread", "bakery", 4.1), ("Muffin", "bakery", 3.7)]
    cities = ["Melbourne", "Sydney", "Brisbane", "Adelaide", "Perth", "Hobart", "", "Unknown"]
    pays = ["card", "cash", "wallet", "", "CARD"]
    rows = []
    for i in range(n):
        p = rng.choice(products)
        qty = rng.randint(1, 4)
        rows.append({
            "order_id": 1000 + i,
            "order_date": f"2026-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}",
            "customer_name": rng.choice(["Ava Chen", "Liam Patel", "Mia Rossi", "Noah Kim", "Zoe Wright", "", "Unknown"]),
            "city": rng.choice(cities),
            "product": p[0], "category": p[1], "qty": qty, "unit_price": p[2],
            "payment_method": rng.choice(pays),
            "rating": rng.choice([3, 4, 5, 5, 4, -1, 99]),
        })
    # duplicate ~4% rows so dedupe is visible
    for r in rng.sample(rows, max(1, n // 25)):
        rows.append(dict(r))
    return pd.DataFrame(rows)


# --------------------------------------------------------------------- metadata helpers

def _split(v):
    return [s.strip() for s in str(v or "").split(",") if s.strip()]


def _load_frame(cfg, loader):
    """Load the attached upload per the node's ingestion-form metadata."""
    cfg = cfg or {}
    fmt = str(cfg.get("source_format") or "csv").lower()
    path = cfg.get("sourceFile")
    if not path:
        return _sample_orders()
    raw = loader(path) if loader else None
    if raw is None:
        return _sample_orders()
    data = raw.encode("utf-8", "replace") if isinstance(raw, str) else raw
    bio = io.BytesIO(data)
    hdr = 0 if cfg.get("has_header", True) else None
    if fmt == "excel":
        return pd.read_excel(bio, sheet_name=cfg.get("sheet") or 0, header=hdr)
    if fmt == "json":
        return pd.read_json(bio)
    if fmt == "ndjson":
        return pd.read_json(bio, lines=True)
    sep = str(cfg.get("delimiter") or ",").replace("\\t", "\t")
    return pd.read_csv(bio, sep=sep if sep else ",", header=hdr,
                       encoding=str(cfg.get("encoding") or "utf-8"))


def _apply_load(df, cfg, ctx):
    """Honour the load type: full / append / merge on key / SCD2 history."""
    cfg = cfg or {}
    lt = str(cfg.get("load_type") or "full")
    keys = [k for k in _split(cfg.get("merge_keys")) if k in getattr(df, "columns", [])]
    if lt == "merge" and keys:
        before = len(df)
        df = df.drop_duplicates(subset=keys, keep="last")
        ctx["load_note"] = "merge on " + ",".join(keys) + ": " + str(before - len(df)) + " superseded"
    elif lt == "history":
        out = df.copy()
        now = time.strftime("%Y-%m-%d %H:%M:%S")
        out["_scd_valid_from"] = now
        out["_scd_valid_to"] = ""
        out["_scd_is_current"] = 1
        if keys:
            out = out.sort_values(keys).reset_index(drop=True)
        ctx["load_note"] = "SCD2: " + str(len(out)) + " current rows on " + (",".join(keys) or "row id")
        return out
    return df


# --------------------------------------------------------------------- executors

def _ex_landing(df, ctx):
    cfg = ctx.get("cfg") or {}
    ctx["load_note"] = str(cfg.get("source_format") or "sample") + " landing"
    return _apply_load(df, cfg, ctx)


def _ex_raw(df, ctx):
    cfg = ctx.get("cfg") or {}
    out = _apply_load(df, cfg, ctx)
    if cfg.get("audit", True):
        out["_loaded_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        out["_source_node"] = ctx.get("name", "")
    return out


def _ex_raw_trusted(df, ctx):
    cfg = ctx.get("cfg") or {}
    keys = [k for k in _split(cfg.get("dedupe_keys")) if k in getattr(df, "columns", [])]
    dup = int(df.duplicated(subset=keys or None).sum())
    out = df.drop_duplicates(subset=keys or None).copy()
    rules = str(cfg.get("bad_rules") or "all")
    bad = pd.Series(False, index=out.index)
    if rules in ("all", "negative qty") and "qty" in out:
        bad |= pd.to_numeric(out["qty"], errors="coerce").fillna(0) <= 0
    if rules in ("all", "unknown customer"):
        for c in ("customer_name", "customer"):
            if c in out:
                bad |= out[c].astype(str).str.strip().isin(["", "Unknown", "unknown"])
    if rules in ("all", "blank key") and keys:
        bad |= out[keys].isna().any(axis=1) | (out[keys].astype(str).isin(["", "None"])).any(axis=1)
    action = str(cfg.get("bad_action") or "quarantine")
    quarantined = int(bad.sum()) if action != "drop" else 0
    if action in ("quarantine", "drop"):
        out = out[~bad]
    ctx["rejected"] = dup + quarantined
    if dup or quarantined:
        ctx["load_note"] = str(dup) + " dup removed, " + str(quarantined) + " bad rows " + action
    return out


def _ex_cleanse(df, ctx):
    cfg = ctx.get("cfg") or {}
    out = df.copy()
    if cfg.get("standardize_headers", True):
        ren, seen = {}, {}
        for c in out.columns:
            nc = re.sub(r"[^0-9a-zA-Z]+", "_", str(c).strip()).strip("_").lower() or "col"
            if nc in seen:
                seen[nc] += 1
                nc = nc + "_" + str(seen[nc])
            else:
                seen[nc] = 0
            ren[c] = nc
        out = out.rename(columns=ren)
    if cfg.get("trim_strings", True):
        for c in out.columns:
            if out[c].dtype == object:
                out[c] = out[c].astype(str).str.strip().str.replace(r"\s+", " ", regex=True)
    case = str(cfg.get("fix_case") or "none")
    if case in ("lower", "title"):
        for c in out.columns:
            if out[c].dtype == object:
                out[c] = out[c].str.lower() if case == "lower" else out[c].str.title()
    for c in _split(cfg.get("date_cols")):
        if c in out:
            out[c] = pd.to_datetime(out[c], errors="coerce").dt.strftime("%Y-%m-%d")
    if "rating" in out:
        num = pd.to_numeric(out["rating"], errors="coerce")
        out["rating"] = num.where(num.between(1, 5))
        ctx["rejected"] = ctx.get("rejected", 0) + int(num.notna().sum() - out["rating"].notna().sum())
    return out


def _ex_conform(df, ctx):
    cfg = ctx.get("cfg") or {}
    out = df.copy()
    if cfg.get("snake_case", True):
        ren = {c: c.strip().lower().replace(" ", "_") for c in out.columns}
        out = out.rename(columns=ren)
    if cfg.get("lower_values", True):
        for c in ("city", "payment_method", "category"):
            if c in out:
                out[c] = out[c].astype(str).str.lower().str.strip()
    return out


def _ex_enrich(df, ctx):
    want = str((ctx.get("cfg") or {}).get("derive") or "both")
    out = df.copy()
    if want in ("line_total", "both") and "qty" in out and "unit_price" in out:
        out["line_total"] = pd.to_numeric(out["qty"], errors="coerce") * pd.to_numeric(out["unit_price"], errors="coerce")
    if want in ("order_month", "both") and "order_date" in out:
        d = pd.to_datetime(out["order_date"], errors="coerce")
        out["order_month"] = d.dt.strftime("%Y-%m")
    return out


def _ex_model(df, ctx):
    """Star schema (dims + surrogate keys) or a flat pass-through, per metadata."""
    cfg = ctx.get("cfg") or {}
    if not hasattr(df, "columns") or len(df.columns) == 0:
        return df
    if str(cfg.get("schema") or "star") != "star" or not cfg.get("surrogate", True):
        ctx["dims"] = []
        return df
    out = df.copy()
    made = []
    for c in df.columns:
        if df[c].dtype == object and df[c].nunique() <= 30:
            out[c + "_key"] = pd.factorize(out[c])[0]
            made.append(c)
    ctx["dims"] = made
    return out


def _ex_aggregate(df, ctx):
    cfg = ctx.get("cfg") or {}
    cols = list(getattr(df, "columns", []))
    grp = [c for c in _split(cfg.get("group_by")) if c in cols] or \
          [c for c in ("order_month", "category", "city") if c in cols]
    if not grp:
        return df.head(0)
    measures = []
    for m in _split(cfg.get("measures")):
        if ":" in m:
            c, a = m.split(":", 1)
            if c.strip() in cols:
                measures.append((c.strip(), (a.strip() or "sum")))
    if measures:
        agg = {c + "_" + a: (c, a) for c, a in measures}
        return df.groupby(grp, dropna=True).agg(**agg).reset_index()
    if "line_total" in cols:
        return df.groupby(grp, dropna=True).agg(
            orders=(grp[0], "size"), revenue=("line_total", "sum")).reset_index()
    return df.groupby(grp, dropna=True).size().reset_index(name="rows")


def _ex_mart(df, ctx):
    cfg = ctx.get("cfg") or {}
    want = [c for c in _split(cfg.get("columns")) if c in getattr(df, "columns", [])]
    if not want:
        want = [c for c in ("order_month", "category", "city", "orders", "revenue")
                if c in getattr(df, "columns", [])]
    return df[want].copy() if want else df


def _ex_custom(df, ctx):
    return df.copy()


def _ex_report(df, ctx):
    want = str((ctx.get("cfg") or {}).get("kpis") or "all")
    cols = list(getattr(df, "columns", []))
    kpis = {}
    if want in ("all", "revenue") and "revenue" in cols:
        kpis["revenue"] = round(float(pd.to_numeric(df["revenue"], errors="coerce").fillna(0).sum()), 2)
    if want in ("all", "rows"):
        kpis["rows"] = int(len(df))
    if want in ("all", "orders"):
        kpis["orders"] = int(df["order_id"].nunique()) if "order_id" in cols else int(len(df))
    ctx["kpis"] = kpis
    return df.head(0)


EXECUTORS = {"landing": _ex_landing, "raw": _ex_raw, "raw_trusted": _ex_raw_trusted,
             "cleanse": _ex_cleanse, "conform": _ex_conform, "enrich": _ex_enrich,
             "model": _ex_model, "aggregate": _ex_aggregate, "mart": _ex_mart,
             "custom": _ex_custom, "report": _ex_report}


# --------------------------------------------------------------------- runner

def run_design(d, seed=7, loader=None):
    """Execute the design DAG. Returns {node_id: {state, rows, rejected, note}} in
    topological order; failures mark a node error and stop ITS downstream."""
    nodes = {n["id"]: n for n in d["nodes"]}
    indeg = {nid: 0 for nid in nodes}
    out = {}
    for e in d["edges"]:
        out.setdefault(e["from"], []).append(e["to"])
        indeg[e["to"]] = indeg.get(e["to"], 0) + 1
    order = [nid for nid, k in indeg.items() if k == 0]
    i = 0
    while i < len(order):
        cur = order[i]; i += 1
        for t in out.get(cur, []):
            indeg[t] -= 1
            if indeg[t] == 0:
                order.append(t)
    frames, states = {}, {}
    for nid in order:
        n = nodes[nid]
        ctx = {"name": n["name"], "cfg": n.get("config") or {}}
        try:
            if ctx["cfg"].get("sourceFile"):
                frames[nid] = _load_frame(ctx["cfg"], loader)
            elif n["kind"] == "source":
                frames[nid] = _sample_orders(seed=seed)
            else:
                parents = [frames[e["from"]] for e in d["edges"] if e["to"] == nid and e["from"] in frames]
                if not parents:
                    raise ValueError("no healthy upstream data reached this node")
                df = pd.concat([p for p in parents if hasattr(p, "columns")], ignore_index=True) if len(parents) > 1 else parents[0]
                ex = EXECUTORS.get(n["purpose"], _ex_custom)
                frames[nid] = ex(df, ctx)
            note = ctx.get("load_note") or ""
            if ctx.get("dims"):
                note = (note + " | " if note else "") + "dims: " + ", ".join(ctx["dims"])
            if ctx.get("kpis"):
                note = (note + " | " if note else "") + "kpis: " + ", ".join(f"{k}={v}" for k, v in ctx["kpis"].items())
            states[nid] = {"state": "done", "rows": int(len(frames[nid])),
                            "rejected": int(ctx.get("rejected", 0)), "note": note}
        except Exception as e:
            states[nid] = {"state": "error", "rows": 0, "rejected": 0, "note": str(e)[:120]}
    return states
