"""SEMANTIC SEARCH - cosine similarity between query vector and chunk vectors.

No vector DB needed: vectors are L2-normalised, so cosine similarity is just a dot
product, i.e. one NumPy matrix multiplication.
"""
import numpy as np
from .embeddings import get_embedder


class SemanticSearch:
    def __init__(self, backend="lsa", model_name="all-MiniLM-L6-v2"):
        self.embedder = get_embedder(backend, model_name)

    @property
    def backend_name(self):
        return self.embedder.name

    def fit(self, texts):
        self.matrix = self.embedder.fit_transform(texts)   # shape: (n_chunks, dims)
        return self

    def scores(self, query: str) -> np.ndarray:
        """Cosine similarity of the query to every chunk (-1 .. 1)."""
        return self.matrix @ self.embedder.transform_query(query)

    def explain(self, query: str, chunk_id: int, top: int = 6) -> dict:
        """Dot-product breakdown for one chunk: biggest per-dimension products + the sum of the rest."""
        q = np.asarray(self.embedder.transform_query(query), dtype=float)
        d = np.asarray(self.matrix[chunk_id], dtype=float)
        prod = q * d
        idx = np.argsort(-np.abs(prod))[:top]
        qn, dn, dot = float(np.linalg.norm(q)), float(np.linalg.norm(d)), float(prod.sum())
        return {
            "dims": int(len(d)), "qn": qn, "dn": dn, "dot": dot,
            "cos": dot / (qn * dn) if qn * dn > 0 else 0.0,
            "top": [[int(j), float(q[j]), float(d[j]), float(prod[j])] for j in idx],
            "rest": float(prod.sum() - prod[idx].sum()), "rest_n": int(len(d) - len(idx)),
        }
