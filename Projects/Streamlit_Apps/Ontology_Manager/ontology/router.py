"""Topic routing: embed the query, match it to a topic, then walk DOWN the graph and
collect every doc under that topic. Falls back to plain semantic top-k docs when no
topic is similar enough. Pure logic + numpy - no Streamlit.

Route result dict:
  mode    "topic" (graph walk) | "semantic" (fallback)
  topic   winning topic id (None in fallback)
  score   cosine of the winning match
  path    topic names from the root, e.g. ["Sales", "Refunds"]
  docs    [{rank, id, title, path, chars, preview, score}] in prompt order
"""
import numpy as np

from .parser import descendants, topic_path_names


def _doc_results(kb, scored):
    out = []
    for rank, (score, d) in enumerate(scored, 1):
        out.append({
            "rank": rank,
            "id": d["id"],
            "title": d["title"],
            "path": " › ".join(topic_path_names(kb, d.get("topic") or "t_general")),
            "chars": d.get("chars", len(d.get("content") or "")),
            "preview": (d.get("content") or "").strip()[:220],
            "score": f"{score:.3f}",
        })
    return out


def route(kb, q_emb, min_sim=0.30, max_docs=10):
    """Everything the agent receives for one query, decided by the ontology graph."""
    q = np.asarray(q_emb, dtype=float)

    # 1. the highest-scoring topic that actually has docs in scope (itself + descendants,
    #    plus the landscape topics the ticket nodes are explicitly linked to via "related")
    cands = []
    for tid, t in kb["topics"].items():
        if not t.get("embedding"):
            continue
        scope = set(descendants(kb, tid))
        extra = set()
        for sid in scope:
            for rid in kb["topics"].get(sid, {}).get("related") or []:
                extra.add(rid)
                extra.update(descendants(kb, rid))
        if extra:
            scope |= extra
        docs = [d for d in kb["docs"].values() if (d.get("topic") or "t_general") in scope]
        if docs:
            cands.append((float(np.asarray(t["embedding"]) @ q), tid, docs))
    cands.sort(key=lambda x: -x[0])
    # branch choice blends topic fit with the best matching DOCUMENT under each branch
    # (0.45 topic + 0.55 best-doc, tuned on a ticket-phrase test suite): doc content
    # separates "permission denied" issues from "grant me permissions" requests far
    # better than the topic blurb alone, so near-ties tip on evidence
    def _best_doc(c):
        sims = [float(np.asarray(d["embedding"]) @ q) for d in c[2] if d.get("embedding")]
        return max(sims) if sims else -1.0
    cands.sort(key=lambda c: -(0.45 * c[0] + 0.55 * _best_doc(c)))
    # specificity: a parent's doc pool always contains its children's best doc, so the
    # parent wins ties and the agent receives every sibling SOP (e.g. a "create a schema"
    # request pulling the Azure and DevOps SOPs too). If a DESCENDANT of the current
    # branch blends within 0.05, walk down - the most specific branch answers.
    best = None
    if cands:
        def _blend(c):
            return 0.45 * c[0] + 0.55 * _best_doc(c)
        lead = cands[0]
        while True:
            # the leader's best doc is the evidence that made it win; that doc lives in
            # exactly one child subtree, so descend along THAT path - never to a sibling
            # branch whose topic blurb merely scores well (a "create a schema" request
            # must land on Databricks Requests, not the DevOps/Azure request siblings)
            bd = max(((float(np.asarray(d["embedding"]) @ q), d) for d in lead[2] if d.get("embedding")), default=None)
            if not bd:
                break
            bt = bd[1].get("topic") or "t_general"
            nxt = None
            for c in cands:
                if c[1] == lead[1] or c[1] not in descendants(kb, lead[1]):
                    continue
                if bt not in descendants(kb, c[1]):
                    continue
                if _blend(c) >= _blend(lead) - 0.05 and (nxt is None or len(topic_path_names(kb, c[1])) > len(topic_path_names(kb, nxt[1]))):
                    nxt = c
            if nxt is None:
                break
            lead = nxt
        best = (lead[1], lead[0], lead[2])

    if best and best[1] >= min_sim:
        tid, sim, docs = best
        scored = []
        for d in docs:
            s = float(np.asarray(d["embedding"]) @ q) if d.get("embedding") else 0.0
            scored.append((s, d))
        scored.sort(key=lambda x: -x[0])
        # relevance floor: the related-link cascade pulls in landscape topics that are
        # adjacent but weakly matching - pasting them into the prompt just adds noise
        # and tokens. Keep a doc only if it is genuinely close to the query (>= 0.45)
        # AND within 0.20 of the best doc in scope; max_docs still caps the final list.
        if scored:
            floor = max(0.45, scored[0][0] - 0.20)
            scored = [(s, d) for s, d in scored if s >= floor]
        return {"mode": "topic", "topic": tid, "score": sim,
                "path": topic_path_names(kb, tid), "docs": _doc_results(kb, scored[:max_docs])}

    # 2. semantic fallback: nearest docs by meaning, whatever their topic
    scored = []
    for d in kb["docs"].values():
        if d.get("embedding"):
            scored.append((float(np.asarray(d["embedding"]) @ q), d))
    scored.sort(key=lambda x: -x[0])
    return {"mode": "semantic", "topic": None,
            "score": scored[0][0] if scored else 0.0, "path": [],
            "docs": _doc_results(kb, scored[:max_docs])}


def same_branch(kb, a, b):
    """True when two topics sit on the same ancestry line: equal, or one is an ancestor
    of the other. Used by the chat loop to keep the routed context (the landscape docs)
    alive across the follow-up turns of ONE ongoing request; a genuinely new branch
    starts clean."""
    if not a or not b:
        return False
    if a == b:
        return True
    for start in (a, b):
        anc, seen = kb["topics"].get(start, {}).get("parent"), set()
        other = b if start == a else a
        while anc and anc not in seen:
            if anc == other:
                return True
            seen.add(anc)
            anc = kb["topics"].get(anc, {}).get("parent")
    return False
