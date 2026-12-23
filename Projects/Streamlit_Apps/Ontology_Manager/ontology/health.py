"""Knowledge-base health scan for the Health tab: pure logic over the kb dict, no
Streamlit, no I/O, so the checkup runs in milliseconds and is fully testable.

The scan REPORTS what it finds - it never auto-fixes anything. In particular,
near-duplicate documents are often load-bearing overview-vs-SOP cross-references;
deleting them would silently gut the graph's routing quality.
"""
import time as _t

_DUP_COSINE = 0.80        # two docs above this cosine count as near-duplicates (reported, never removed)
_MAX_DIRECT_DOCS = 2      # the auto-split target: more direct docs on a leaf node = oversized branch
_MAX_CHILDREN = 8         # a node fanning out wider than this blurs routing


def _cos(a, b):
    """Dot product of two L2-normalized embedding vectors == cosine similarity."""
    if not a or not b or len(a) != len(b):
        return 0.0
    return sum(x * y for x, y in zip(a, b))


def scan_kb(kb):
    """One pass over the knowledge base -> {score, counts, checks, issues}.

    checks: [{key, label, ok, detail}] - ok=False marks a failed check.
    issues: [{sev: bad|warn|info, icon, title, detail, items}] worst-first
    ('bad' breaks routing or loses content, 'warn' degrades quality, 'info' is context).
    """
    topics = kb.get("topics") or {}
    docs = kb.get("docs") or {}
    groups = kb.get("groups") or []
    checks, issues = [], []

    def _issue(sev, icon, title, detail, items):
        issues.append({"sev": sev, "icon": icon, "title": title, "detail": detail, "items": items[:12]})

    kids = {}
    for t in topics.values():
        kids.setdefault(t.get("parent"), []).append(t)

    # --- broken parent links ----------------------------------------------------
    broken_parents = [t for t in topics.values()
                      if t.get("parent") is not None and t["parent"] not in topics]
    if broken_parents:
        _issue("bad", "x", "Broken parent links",
               "These topics point at a parent that no longer exists - they float disconnected and the "
               "router cannot walk them. Re-link them in the Designer.",
               [f"{t.get('name') or t.get('id')} \u2192 missing {t.get('parent')}" for t in broken_parents])
    checks.append({"key": "parents", "label": "Parent links intact", "ok": not broken_parents,
                   "detail": f"{len(topics) - len(broken_parents)} of {len(topics)} topics link to an existing parent"})

    # --- orphan documents ----------------------------------------------------------
    orphan_docs = [d for d in docs.values() if (d.get("topic") or "t_general") not in topics]
    if orphan_docs:
        _issue("bad", "x", "Orphan documents",
               "These documents are attached to topics that no longer exist - the router can never reach them.",
               [f"{d.get('title') or d.get('id')} \u2192 missing {d.get('topic') or 't_general'}" for d in orphan_docs])
    checks.append({"key": "docattach", "label": "Docs attached to real topics", "ok": not orphan_docs,
                   "detail": f"{len(docs) - len(orphan_docs)} of {len(docs)} documents sit on an existing topic"})

    # --- stale related links -------------------------------------------------------
    broken_rel = []
    for t in topics.values():
        for r in t.get("related") or []:
            if r not in topics:
                broken_rel.append(f"{t.get('name') or t.get('id')} \u2192 missing {r}")
    if broken_rel:
        _issue("bad", "x", "Stale related links",
               "Dashed purple links pointing at deleted topics - the router silently skips them.", broken_rel)
    n_rel = sum(len(t.get("related") or []) for t in topics.values())
    checks.append({"key": "related", "label": "Related links valid", "ok": not broken_rel,
                   "detail": f"{n_rel - len(broken_rel)} of {n_rel} links point at existing topics"})

    # --- parent cycles ---------------------------------------------------------------
    cyclic = []
    for tid, t in topics.items():
        seen, cur = {tid}, t.get("parent")
        while cur is not None and cur in topics and cur not in seen:
            seen.add(cur)
            cur = topics[cur].get("parent")
        if cur in seen:
            cyclic.append(t.get("name") or tid)
    if cyclic:
        _issue("bad", "rotate-ccw", "Parent cycles",
               "These topics sit in a parent loop - depth walks and routing cannot resolve them. Re-parent "
               "one node to break the loop.", cyclic)
    checks.append({"key": "cycles", "label": "No parent cycles", "ok": not cyclic,
                   "detail": "every parent chain terminates at a root" if not cyclic
                   else f"{len(cyclic)} topic(s) sit in loops"})

    # --- missing embeddings ------------------------------------------------------------
    t_noemb = [t for t in topics.values() if t.get("kind") != "instructions" and not t.get("embedding")]
    d_noemb = [d for d in docs.values() if not d.get("embedding")]
    if t_noemb or d_noemb:
        _issue("bad", "sparkles", "Missing embeddings",
               "Un-embedded content can never be matched by the router. Edit the node or document once to "
               "re-embed it.",
               [f"topic {t.get('name') or t.get('id')}" for t in t_noemb]
               + [f"doc {d.get('title') or d.get('id')}" for d in d_noemb])
    checks.append({"key": "emb", "label": "Everything embedded", "ok": not (t_noemb or d_noemb),
                   "detail": f"{len(topics) - len(t_noemb)} topics and {len(docs) - len(d_noemb)} docs embedded"})

    # --- missing descriptions ------------------------------------------------------------
    t_nodesc = [t for t in topics.values()
                if t.get("kind") != "instructions" and not (t.get("desc") or "").strip()]
    if t_nodesc:
        _issue("warn", "file-text", "Topics without descriptions",
               "The description is what the router matches on - an empty one makes the topic nearly unroutable. "
               "Add a sentence in the Designer.",
               [t.get("name") or t.get("id") for t in t_nodesc])
    checks.append({"key": "desc", "label": "Topics described", "ok": not t_nodesc,
                   "detail": f"{len(topics) - len(t_nodesc)} of {len(topics)} topics carry a description"})

    # --- oversized branches ----------------------------------------------------------------
    direct = {}
    for d in docs.values():
        direct[d.get("topic") or "t_general"] = direct.get(d.get("topic") or "t_general", 0) + 1
    oversized = [f"{topics.get(tid, {}).get('name') or tid} holds {n} direct documents "
                 f"(the auto-split target is {_MAX_DIRECT_DOCS})"
                 for tid, n in direct.items() if n > _MAX_DIRECT_DOCS and not kids.get(tid)]
    wide = [f"{t.get('name') or t.get('id')} fans out to {len(kids.get(t.get('id'), []))} child topics"
            for t in topics.values() if len(kids.get(t.get("id"), [])) > _MAX_CHILDREN]
    if oversized or wide:
        _issue("warn", "folder-tree", "Branches too big",
               "Big branches blur routing: a query matches the branch but not a specific document, so the "
               "agent receives a pile of loosely-related content. Split it into sub-topics (the canvas "
               "auto-splits leaf nodes holding more than two docs on the next sync).", oversized + wide)
    checks.append({"key": "branches", "label": "Branches right-sized", "ok": not (oversized or wide),
                   "detail": f"{len(oversized)} oversized node(s), {len(wide)} over-wide hub(s)"})

    # --- near-duplicate documents (informational - often load-bearing) ----------------------
    dups = []
    emb_docs = [d for d in docs.values() if d.get("embedding")]
    for i in range(len(emb_docs)):
        for j in range(i + 1, len(emb_docs)):
            c = _cos(emb_docs[i]["embedding"], emb_docs[j]["embedding"])
            if c >= _DUP_COSINE:
                dups.append((c, emb_docs[i].get("title") or emb_docs[i]["id"],
                             emb_docs[j].get("title") or emb_docs[j]["id"]))
    dups.sort(key=lambda x: -x[0])
    if dups:
        _issue("info", "layers", "Near-duplicate documents",
               "These pairs are very similar. Often intentional overview-vs-SOP cross-references - kept "
               "as-is; just keep both in sync when editing one of them.",
               [f"{a} \u2248 {b} (cosine {c:.2f})" for c, a, b in dups])
    checks.append({"key": "dups", "label": "Duplicate-similar docs", "ok": True,
                   "detail": f"{len(dups)} pair(s) above {_DUP_COSINE:.2f} cosine (reported, never removed)"})

    # --- empty documents -----------------------------------------------------------------------
    empties = [d for d in docs.values() if not (d.get("content") or "").strip()]
    if empties:
        _issue("warn", "file-text", "Empty documents",
               "Documents with no text embed nothing useful and pad the prompt.",
               [d.get("title") or d.get("id") for d in empties])
    checks.append({"key": "empty", "label": "No empty documents", "ok": not empties,
                   "detail": f"{len(docs) - len(empties)} of {len(docs)} documents carry content"})

    # --- duplicate titles ------------------------------------------------------------------------
    seen_t, dup_t = {}, []
    for d in docs.values():
        k = (d.get("title") or "").strip().lower()
        if not k:
            continue
        if k in seen_t and seen_t[k] != d["id"]:
            dup_t.append(d.get("title") or d["id"])
        else:
            seen_t[k] = d["id"]
    if dup_t:
        _issue("warn", "layers", "Duplicate doc titles",
               "Same-title documents are hard to tell apart in the Designer, the route map and citations.", dup_t)
    checks.append({"key": "titles", "label": "Unique doc titles", "ok": not dup_t,
                   "detail": f"{len(dup_t)} duplicated title(s)"})

    # --- instructions presence (informational) ----------------------------------------------------
    instr = [t for t in topics.values() if t.get("kind") == "instructions"]
    checks.append({"key": "instr", "label": "Agent instructions", "ok": True,
                   "detail": f"{len(instr)} instruction node(s) shape the agent's system prompt"})

    # --- group integrity ----------------------------------------------------------------------------
    bad_groups = [f"{g.get('name') or g.get('id')}: "
                  f"{len([m for m in (g.get('members') or []) if m not in topics])} stale member(s)"
                  for g in groups if any(m not in topics for m in (g.get("members") or []))]
    if bad_groups:
        _issue("warn", "layers", "Groups with stale members",
               "These named groups still list deleted topics - the box draws smaller than its label claims.",
               bad_groups)
    checks.append({"key": "groups", "label": "Groups consistent", "ok": not bad_groups,
                   "detail": f"{len(groups)} group(s), members verified" if not bad_groups
                   else f"{len(bad_groups)} group(s) with stale members"})

    # --- score: bad issues cost 14, warnings 6, info is free ------------------------------------------
    penalty = sum(14 if i["sev"] == "bad" else 6 for i in issues)
    score = max(0, min(100, 100 - penalty))
    counts = {"topics": len(topics), "docs": len(docs), "groups": len(groups), "links": n_rel,
              "versions": sum(1 for d in docs.values() if d.get("history"))}
    return {"score": score, "counts": counts, "checks": checks, "issues": issues, "scanned_at": _t.time()}
