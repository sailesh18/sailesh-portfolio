"""HYBRID RETRIEVAL - lexical BM25 + dense cosine, fused with Reciprocal Rank
Fusion (RRF). Pure python + math, no index, no new dependencies: the KB is small
enough to score in memory on every route.

Why: dense embeddings blur exact ticket jargon (error codes like ADB-403, resource
names) where lexical match is sharp; BM25 catches that, dense catches paraphrase,
and RRF merges the two ranked lists rank-based, so no score calibration is needed
(the same trick Elasticsearch- and Bing-style engines use). It only ORDERS the docs
the router already selected - gates stay dense, so the graph semantics cannot
regress. Without query text the fusion degrades to plain dense order.
"""
import math
import re

_TOKEN = re.compile(r"[a-z0-9]+")
_CAMEL = re.compile(r"(?<=[a-z])(?=[A-Z])")
_STOP = frozenset(("a an and are as at be by for from has have how i in is it its of on or "
                   "that the to was what when where which who why will with do does did "
                   "can cannot could should would me my we our you your not no yes").split())
_K1 = 1.4     # BM25 term-frequency saturation
_B = 0.75     # BM25 length normalisation
_RRF_K = 60   # standard RRF constant


def query_tokens(text):
    """Query/doc tokens: camelCase split, lowercased, stopwords dropped. Error-code
    fragments (adb, 403, v2) survive as themselves."""
    return [t for t in _TOKEN.findall(_CAMEL.sub(" ", text or "").lower())
            if len(t) > 1 and t not in _STOP]


def bm25_rank(q_tokens, docs):
    """Okapi BM25 over a doc pool; returns doc ids best-first (ties deterministic).
    Title tokens count twice - the title is the strongest lexical anchor."""
    texts = []
    for d in docs:
        title = d.get("title") or ""
        toks = query_tokens(title + " " + title + " " + (d.get("content") or ""))
        texts.append((d.get("id") or "", toks))
    n = len(texts)
    if not n or not q_tokens:
        return []
    avgdl = (sum(len(t) for _, t in texts) / n) or 1.0
    df = {}
    for _, toks in texts:
        for term in set(toks):
            df[term] = df.get(term, 0) + 1
    scored = []
    for did, toks in texts:
        tf = {}
        for term in toks:
            tf[term] = tf.get(term, 0) + 1
        dl = len(toks) or 1
        s = 0.0
        for term in q_tokens:
            f = tf.get(term)
            if not f:
                continue
            idf = math.log(1.0 + (n - df[term] + 0.5) / (df[term] + 0.5))
            s += idf * (f * (_K1 + 1.0)) / (f + _K1 * (1.0 - _B + _B * dl / avgdl))
        scored.append((s, did))
    scored.sort(key=lambda x: (-x[0], x[1]))
    return [did for s, did in scored if s > 0.0]


def rrf_scores(ranked_lists):
    """RRF: each doc earns 1/(k + rank) per list it appears in, summed over lists.
    Rank-based fusion, so dense cosine and BM25 never need to share a scale."""
    out = {}
    for ids in ranked_lists:
        for r, did in enumerate(ids):
            out[did] = out.get(did, 0.0) + 1.0 / (_RRF_K + r + 1)
    return out