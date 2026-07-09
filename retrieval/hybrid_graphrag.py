"""Hybrid GraphRAG: vector + Cypher retrieval (Phase 2 — placeholder).

TODO:
- Combine vector_rag (regulation text) with cypher_retrieval (graph facts)
- Entity linking: anchor question entities to graph nodes, expand k-hop subgraph
- LLM answer generation grounded in the retrieved subgraph, with cited
  evidence paths (core of RQ2/RQ3/RQ4)
"""


def answer(question: str) -> dict:
    """Placeholder — full GraphRAG pipeline."""
    raise NotImplementedError("Hybrid GraphRAG is planned for Phase 2.")
