"""KEYWORD SEARCH - BM25, written from scratch so you can read how it scores.

Idea: score a chunk higher when it contains the query words, especially RARE words
(high IDF), with diminishing returns for repeated words and a penalty for long chunks.
"""
import math
from collections import Counter
import numpy as np
from .utils import tokenize


class KeywordSearch:
    def __init__(self, k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b

    def fit(self, texts):
        self.docs = [tokenize(t) for t in texts]
        self.N = len(self.docs)
        self.avgdl = sum(len(d) for d in self.docs) / max(self.N, 1)
        self.tf = [Counter(d) for d in self.docs]
        df = Counter()
        for d in self.docs:
            df.update(set(d))
        self.df = df
        self.idf = {t: math.log(1 + (self.N - n + 0.5) / (n + 0.5)) for t, n in df.items()}
        return self

    def query_tokens(self, query: str):
        return tokenize(query)

    def scores(self, query: str) -> np.ndarray:
        """BM25 score for every chunk (0 = no query term matched)."""
        q_tokens = self.query_tokens(query)
        out = np.zeros(self.N)
        for i, tf in enumerate(self.tf):
            dl = len(self.docs[i])
            s = 0.0
            for q in q_tokens:
                f = tf.get(q, 0)
                if f == 0:
                    continue
                s += self.idf[q] * f * (self.k1 + 1) / (
                    f + self.k1 * (1 - self.b + self.b * dl / self.avgdl)
                )
            out[i] = s
        return out

    def explain(self, query: str, chunk_id: int) -> dict:
        """Every intermediate number behind scores()[chunk_id], one entry per distinct query term."""
        tf, dl = self.tf[chunk_id], len(self.docs[chunk_id])
        terms, total = [], 0.0
        for t, qn in Counter(self.query_tokens(query)).items():
            n, f = self.df.get(t, 0), tf.get(t, 0)
            idf = self.idf.get(t, math.log(1 + (self.N + 0.5) / 0.5))
            terms.append({"t": t, "qn": qn, "df": int(n), "idf": float(idf), "f": int(f)})
            if f:
                total += qn * idf * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * dl / self.avgdl))
        return {"dl": dl, "terms": terms, "total": float(total)}
