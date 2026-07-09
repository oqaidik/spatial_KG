"""Vector-only RAG baseline (Phase 2 — placeholder).

TODO:
- Embed regulation/requirement text into DocumentChunk nodes
- Create and query a Neo4j vector index
- Retrieve top-k chunks for a question and pass to an LLM
"""


def retrieve(question: str, top_k: int = 5) -> list[dict]:
    """Placeholder — returns no results until the vector index exists."""
    raise NotImplementedError("Vector RAG is planned for Phase 2.")
