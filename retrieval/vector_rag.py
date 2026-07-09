"""Vector-only RAG baseline (Phase 2B) — retrieval without LLM generation.

Embeds the question, retrieves the top-k most similar DocumentChunk nodes
via the Neo4j vector index (falling back to client-side cosine similarity
on older servers), and returns the retrieved clause text as-is.

This baseline is deliberately honest: it reports relevant regulation text
but does NOT verify spatial graph facts or validate the layout — that is
exactly the limitation the paper's RQ2/RQ3 comparison is designed to expose.

TODO (Phase 2C+):
- Hybrid GraphRAG: combine these chunks with Cypher graph facts
- LLM answer generation grounded in retrieved chunks + graph evidence
- GNN-based reranking of candidate evidence (Phase 4)
"""

import os
from contextlib import contextmanager

from dotenv import load_dotenv
from neo4j import GraphDatabase

from retrieval.embedding_utils import embed_text

VECTOR_INDEX_NAME = "document_chunk_embedding"

_driver = None


def get_driver():
    global _driver
    if _driver is None:
        load_dotenv()
        _driver = GraphDatabase.driver(
            os.getenv("NEO4J_URI", "bolt://localhost:7687"),
            auth=(
                os.getenv("NEO4J_USERNAME", "neo4j"),
                os.getenv("NEO4J_PASSWORD", "password12345"),
            ),
        )
    return _driver


def close_driver() -> None:
    global _driver
    if _driver is not None:
        _driver.close()
        _driver = None


@contextmanager
def _session():
    with get_driver().session(database=os.getenv("NEO4J_DATABASE", "neo4j")) as s:
        yield s


Q_VECTOR_INDEX = """
CALL db.index.vector.queryNodes($index_name, $top_k, $embedding)
YIELD node, score
RETURN node.id AS chunk_id, score, node.text AS text,
       node.source AS source, node.section AS section, node.category AS category
"""

# Fallback for Neo4j servers without vector indexes: cosine similarity in
# Cypher over all chunks (fine at this corpus size; not for production).
Q_CLIENT_SIDE = """
MATCH (c:DocumentChunk)
WHERE c.embedding IS NOT NULL
WITH c, reduce(dot = 0.0, i IN range(0, size(c.embedding) - 1) |
     dot + c.embedding[i] * $embedding[i]) AS score
RETURN c.id AS chunk_id, score, c.text AS text,
       c.source AS source, c.section AS section, c.category AS category
ORDER BY score DESC LIMIT $top_k
"""


def retrieve_relevant_chunks(question: str, top_k: int = 3) -> list[dict]:
    """Return the top-k DocumentChunk records most similar to the question."""
    embedding = embed_text(question)
    with _session() as session:
        try:
            result = session.run(
                Q_VECTOR_INDEX,
                index_name=VECTOR_INDEX_NAME,
                top_k=top_k,
                embedding=embedding,
            )
            return [r.data() for r in result]
        except Exception:
            result = session.run(Q_CLIENT_SIDE, embedding=embedding, top_k=top_k)
            return [r.data() for r in result]


def answer_with_vector_context(question: str, top_k: int = 3) -> dict:
    """Vector-only 'answer': the retrieved clauses, honestly framed."""
    chunks = retrieve_relevant_chunks(question, top_k=top_k)
    if chunks:
        topics = "; ".join(
            f"{c['section']} ({c['category']})" for c in chunks
        )
        answer = (
            f"Vector retrieval found {len(chunks)} relevant regulation clause(s) "
            f"about: {topics}. Note: this baseline retrieves text only and does "
            "not check the actual layout against these clauses."
        )
    else:
        answer = "Vector retrieval found no relevant regulation clauses."
    return {
        "question": question,
        "answer_type": "vector_context_only",
        "answer": answer,
        "retrieved_chunks": [
            {
                "chunk_id": c["chunk_id"],
                "score": round(float(c["score"]), 4),
                "text": c["text"],
                "source": c["source"],
                "section": c["section"],
                "category": c.get("category"),
            }
            for c in chunks
        ],
        "limitations": [
            "This baseline retrieves text chunks only.",
            "It does not verify spatial graph facts.",
            "It does not perform multi-hop graph reasoning.",
        ],
    }
