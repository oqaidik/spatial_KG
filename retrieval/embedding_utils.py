"""Lightweight local text embeddings for the vector RAG baseline.

Uses sentence-transformers/all-MiniLM-L6-v2 (384 dimensions) loaded lazily
on first use, so importing this module stays cheap.
"""

DEFAULT_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
EMBEDDING_DIM = 384  # dimension of all-MiniLM-L6-v2

_model = None


def _get_model():
    global _model
    if _model is None:
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise ImportError(
                "sentence-transformers is required for vector retrieval. "
                "Install it with: pip install sentence-transformers "
                "(see requirements.txt). The Cypher-only baseline works without it."
            ) from exc
        _model = SentenceTransformer(DEFAULT_MODEL)
    return _model


def embed_text(text: str) -> list[float]:
    """Embed a single text into a 384-dim vector."""
    return embed_texts([text])[0]


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed a batch of texts into 384-dim vectors."""
    embeddings = _get_model().encode(texts, normalize_embeddings=True)
    return [e.tolist() for e in embeddings]
