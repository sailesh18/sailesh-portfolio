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
from .retrieval import bm25_rank, query_tokens, rrf_scores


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


def _candidates(kb, q):
    """Every topic branch that actually has documents in scope (the branch + descendants,
    plus everything reachable through related links), as (topic_score, topic_id, docs)."""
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
    return cands


def _best_doc(c, q):
    """Best document similarity inside a candidate branch (doc content separates
    'permission denied' issues from 'grant me permissions' requests far better than
    the topic blurb alone)."""
    sims = [float(np.asarray(d["embedding"]) @ q) for d in c[2] if d.get("embedding")]
    return max(sims) if sims else -1.0


def _hybrid(pool, q_text):
    """Order an already-gated doc pool: RRF fusion of the dense rank and the BM25
    rank. Gates stay dense (graph semantics untouched); fusion only decides the
    ORDER docs enter the prompt - BM25 anchors exact jargon (error codes, resource
    names) that embeddings blur, dense catches paraphrase, RRF needs no calibration.
    Without query text (or a single-doc pool) this is plain dense order."""
    sims = sorted(pool, key=lambda x: (-x[0], (x[1].get("id") or "")))
    if not (q_text or "").strip() or len(sims) < 2:
        return sims
    dense = [d.get("id") or "" for _, d in sims]
    lex = bm25_rank(query_tokens(q_text), [d for _, d in pool])
    fused = rrf_scores([dense, lex])
    by_id = {d.get("id") or "": (s, d) for s, d in pool}
    return [by_id[i] for i in sorted(fused, key=lambda k: (-fused[k], k))]


def route(kb, q_emb, min_sim=0.30, max_docs=10, q_text=""):
    """Everything the agent receives for one query, decided by the ontology graph."""
    q = np.asarray(q_emb, dtype=float)

    # 1. the highest-scoring topic that actually has docs in scope (itself + descendants,
    #    plus the landscape topics the ticket nodes are explicitly linked to via "related")
    cands = _candidates(kb, q)
    cands.sort(key=lambda x: -x[0])
    # branch choice blends topic fit with the best matching DOCUMENT under each branch
    # (0.45 topic + 0.55 best-doc, tuned on a ticket-phrase test suite): doc content
    # separates "permission denied" issues from "grant me permissions" requests far
    # better than the topic blurb alone, so near-ties tip on evidence
    cands.sort(key=lambda c: -(0.45 * c[0] + 0.55 * _best_doc(c, q)))
    # specificity: a parent's doc pool always contains its children's best doc, so the
    # parent wins ties and the agent receives every sibling SOP (e.g. a "create a schema"
    # request pulling the Azure and DevOps SOPs too). If a DESCENDANT of the current
    # branch blends within 0.05, walk down - the most specific branch answers.
    best = None
    if cands:
        def _blend(c):
            return 0.45 * c[0] + 0.55 * _best_doc(c, q)
        lead = cands[0]
        # specificity across branches: near-ties (within 0.05 of the leader) go to the
        # DEEPEST branch. A parent's blend is inflated because its pool already contains
        # every child's best doc, and a shallow meta branch (a ticket-templates doc that
        # lists intake fields like "order issue, Order ID" reads like the ticket itself)
        # must not outrun the specific SOP branch it ties with.
        tied = [c for c in cands if _blend(c) >= _blend(lead) - 0.05]
        lead = max(tied, key=lambda c: len(topic_path_names(kb, c[1])))
        while True:
            # the leader's best doc is the evidence that made it win; that doc lives in
            # exactly one child subtree, so descend along THAT path - never to a sibling
            # branch whose topic blurb merely scores well (a "create a schema" request
            # must land on Databricks Requests, not the DevOps/Azure request siblings)
            # (score, doc-id, doc): the id makes exact ties deterministic instead of
            # comparing dicts, which crashes on degenerate (all-zero) queries
            bd = max(((float(np.asarray(d["embedding"]) @ q), d.get("id") or "", d)
                      for d in lead[2] if d.get("embedding")), default=None)
            if not bd:
                break
            bt = bd[2].get("topic") or "t_general"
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
        # split the pool: CORE docs sit under the winning branch itself, CASCADE docs
        # arrive through the purple related links (platform / landscape context the
        # designer deliberately attached to this ticket type)
        core_topics = set(descendants(kb, tid))
        rel_topics = set()
        for sid in core_topics:
            for rid in kb["topics"].get(sid, {}).get("related") or []:
                rel_topics.add(rid)
                rel_topics.update(descendants(kb, rid))
        rel_topics -= core_topics
        core, casc = [], []
        for d in docs:
            s = float(np.asarray(d["embedding"]) @ q) if d.get("embedding") else 0.0
            (core if (d.get("topic") or "t_general") in core_topics else casc).append((s, d))
        # CORE relevance floor: keep only docs genuinely close to the query (>= 0.45
        # AND within 0.20 of the best) so sibling SOPs don't flood the prompt.
        # CASCADE docs are deliberate context links the designer attached, so they
        # ALWAYS ride along - ranked after core by the hybrid score, filling the
        # remaining max_docs slots. A vague ticket ("add a member to my team") sits
        # below every landscape doc in cosine terms (0.29 vs a 0.30 floor); gating
        # them would cut exactly the context the purple links exist to provide.
        core.sort(key=lambda x: -x[0])
        if core:
            core = [(s, d) for s, d in core if s >= max(0.45, core[0][0] - 0.20)]
        casc.sort(key=lambda x: -x[0])
        scored = _hybrid(core + casc, q_text)
        return {"mode": "topic", "topic": tid, "score": sim,
                "path": topic_path_names(kb, tid), "docs": _doc_results(kb, scored[:max_docs])}

    # 2. semantic fallback: nearest docs by meaning, whatever their topic
    # 2. semantic fallback: nearest docs by meaning, whatever their topic - ordered
    #    by the same BM25 + dense RRF fusion so exact jargon wins ties here too
    pool = [(float(np.asarray(d["embedding"]) @ q), d)
            for d in kb["docs"].values() if d.get("embedding")]
    scored = _hybrid(pool, q_text)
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


def explain_route(kb, q_emb, min_sim=0.30, max_docs=10, q_text=""):
    """The routing decision behind one query, for the Routing lab tab: the plain
    route() result plus the ranked candidate branches (blend, topic/doc fit, depth,
    doc-pool size) so the UI can show WHY the winner won. No LLM call - pure logic."""
    q = np.asarray(q_emb, dtype=float)
    res = route(kb, q, min_sim=min_sim, max_docs=max_docs, q_text=q_text)
    scored = []
    for c in _candidates(kb, q):
        scored.append({"id": c[1], "topic_score": c[0], "doc_score": _best_doc(c, q),
                       "blend": 0.45 * c[0] + 0.55 * _best_doc(c, q),
                       "depth": len(topic_path_names(kb, c[1])), "docs": len(c[2])})
    scored.sort(key=lambda x: -x["blend"])
    winner = next((s for s in scored if s["id"] == res.get("topic")), None)
    runner = None
    for s in scored:
        if s is not winner:
            runner = s
            break
    return {"result": res, "candidates": scored[:6], "winner": winner, "runner": runner,
            "specificity": bool(winner and scored and winner is not scored[0]),
            "min_sim": float(min_sim), "max_docs": int(max_docs)}
