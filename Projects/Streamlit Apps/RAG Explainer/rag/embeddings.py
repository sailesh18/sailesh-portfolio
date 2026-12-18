"""EMBEDDINGS - turn text into vectors.

Backends (all return L2-normalised vectors, so cosine similarity = dot product):

  * lsa       (default) : TF-IDF + truncated SVD (Latent Semantic Analysis). Dense vectors
                          learned from YOUR document; words that appear in similar contexts
                          land close together. Needs only scikit-learn. No downloads.
  * tfidf               : sparse word-count style vectors. Purely lexical.
  * neural   (optional) : sentence-transformers. Real pretrained embeddings. Needs
                          `pip install sentence-transformers` and a one-time model download.
"""
import numpy as np

_MODEL_CACHE = {}


def _norm(m):
    n = np.linalg.norm(m, axis=1, keepdims=True)
    return m / np.where(n == 0, 1, n)


class TfidfEmbedder:
    name = "TF-IDF (sparse, lexical)"

    def fit_transform(self, texts):
        from sklearn.feature_extraction.text import TfidfVectorizer

        self.vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
        return _norm(self.vec.fit_transform(texts).toarray())

    def transform_query(self, query):
        return _norm(self.vec.transform([query]).toarray())[0]


class LsaEmbedder:
    """TF-IDF -> SVD. The SVD compresses word counts into a few 'topic' dimensions."""

    def __init__(self, dims=100):
        self.dims = dims

    @property
    def name(self):
        return f"LSA (TF-IDF + SVD, {self.k} dims)"

    def fit_transform(self, texts):
        from sklearn.decomposition import TruncatedSVD
        from sklearn.feature_extraction.text import TfidfVectorizer

        self.vec = TfidfVectorizer(stop_words="english", sublinear_tf=True)
        tfidf = self.vec.fit_transform(texts)
        # cannot have more dimensions than chunks or vocabulary words
        self.k = max(1, min(self.dims, tfidf.shape[0] - 1, tfidf.shape[1] - 1))
        self.svd = TruncatedSVD(n_components=self.k, random_state=42)
        return _norm(self.svd.fit_transform(tfidf))

    def transform_query(self, query):
        return _norm(self.svd.transform(self.vec.transform([query])))[0]


class SentenceTransformerEmbedder:
    def __init__(self, model_name="all-MiniLM-L6-v2"):
        from sentence_transformers import SentenceTransformer

        if model_name not in _MODEL_CACHE:
            _MODEL_CACHE[model_name] = SentenceTransformer(model_name)
        self.model = _MODEL_CACHE[model_name]
        self.name = f"Neural: {model_name}"

    def fit_transform(self, texts):
        return np.asarray(self.model.encode(texts, normalize_embeddings=True, show_progress_bar=False))

    def transform_query(self, query):
        return np.asarray(self.model.encode([query], normalize_embeddings=True)[0])


def get_embedder(backend="lsa", model_name="all-MiniLM-L6-v2"):
    if backend == "neural":
        try:
            return SentenceTransformerEmbedder(model_name)
        except Exception as e:  # not installed / no internet
            print(f"[embeddings] neural backend unavailable, using LSA: {e}")
    if backend == "tfidf":
        return TfidfEmbedder()
    return LsaEmbedder()
