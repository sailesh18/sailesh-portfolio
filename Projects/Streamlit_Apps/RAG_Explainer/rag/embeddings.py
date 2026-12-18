"""EMBEDDINGS - turn text into vectors.

Backends are Databricks AI Gateway embedding model services in Unity Catalog
(`system.ai.*`). Authentication is handled by `databricks-sdk` using the Databricks
App's own service principal - no API keys, no local model downloads. All vectors
are L2-normalised here, so cosine similarity = dot product.
"""
import numpy as np
import requests
from databricks.sdk import WorkspaceClient

# key -> fully qualified Unity Catalog model service
def _default_spec(name):
    return {"service": name, "label": name, "short": name[:8].upper()}


MODELS = {
    "qwen3-embedding": {"service": "workspace.default.databricks-qwen3-embedding-0-6b", "label": "Qwen3 Embedding (0.6B)", "short": "Qwen"},
}

_BATCH = 32          # texts per embeddings request


def _norm(m):
    n = np.linalg.norm(m, axis=1, keepdims=True)
    return m / np.where(n == 0, 1, n)


class DatabricksEmbedder:
    """Calls the Unity Gateway MLflow embeddings API (/ai-gateway/mlflow/v1/embeddings)."""

    def __init__(self, model_key):
        spec = MODELS.get(model_key, _default_spec(model_key))
        self.service = spec["service"]
        self.name = f"Databricks: {self.service}"
        self._w = WorkspaceClient()   # Apps runtime provides host + OAuth client credentials

    def _embed(self, texts):
        out = []
        for i in range(0, len(texts), _BATCH):
            batch = list(texts[i:i + _BATCH])
            resp = requests.post(
                f"{self._w.config.host.rstrip('/')}/ai-gateway/mlflow/v1/embeddings",
                headers={**self._w.config.authenticate(), "Content-Type": "application/json"},
                json={"model": self.service, "input": batch},
                timeout=120,
            )
            resp.raise_for_status()
            out.extend(d["embedding"] for d in resp.json()["data"])
        return _norm(np.asarray(out, dtype=float))

    def fit_transform(self, texts):
        return self._embed(texts)

    def transform_query(self, query):
        return self._embed([query])[0]


def get_embedder(backend="qwen3-embedding", model_name=None):
    """`backend` (or `model_name`) is a key of MODELS or a full system.ai.<model> name."""
    return DatabricksEmbedder(model_name or backend)
