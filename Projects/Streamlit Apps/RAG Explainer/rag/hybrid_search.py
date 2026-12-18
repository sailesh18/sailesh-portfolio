"""HYBRID SEARCH - Reciprocal Rank Fusion (RRF) of keyword + semantic results.

BM25 scores and cosine scores live on different scales, so we ignore the raw scores
and fuse the RANKS:

    RRF(chunk) = sum over retrievers of  1 / (k + rank_in_that_retriever)

A chunk ranked high by BOTH retrievers wins. k (default 60) softens the gap between
rank 1 and rank 2.
"""
import numpy as np
from .utils import ranks_from_scores


class HybridSearch:
    def __init__(self, keyword: "KeywordSearch", semantic: "SemanticSearch", k: int = 60):
        self.keyword, self.semantic, self.k = keyword, semantic, k

    def search(self, query: str):
        kw = self.keyword.scores(query)
        sem = self.semantic.scores(query)
        kw_rank, sem_rank = ranks_from_scores(kw), ranks_from_scores(sem)
        sem_part = 1.0 / (self.k + sem_rank)
        # a chunk that matched no keyword gets no keyword contribution
        kw_part = np.where(kw > 0, 1.0 / (self.k + kw_rank), 0.0)
        return {
            "rrf": kw_part + sem_part,
            "kw_scores": kw, "sem_scores": sem,
            "kw_rank": kw_rank, "sem_rank": sem_rank,
            "kw_part": kw_part, "sem_part": sem_part,
        }

    def scores(self, query: str) -> np.ndarray:
        return self.search(query)["rrf"]
