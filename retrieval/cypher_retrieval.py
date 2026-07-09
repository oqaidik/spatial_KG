"""Cypher-only retrieval baseline (Phase 2 — placeholder).

TODO:
- Map questions to parameterized Cypher templates (kg_builder/cypher_queries.py)
- Optionally: LLM-generated Cypher with schema-constrained validation
- Return structured graph facts + evidence paths
"""


def retrieve(question: str) -> list[dict]:
    """Placeholder — returns graph facts for a compliance question."""
    raise NotImplementedError("Cypher retrieval is planned for Phase 2.")
