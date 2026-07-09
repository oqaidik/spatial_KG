"""FastAPI backend for the spatial KG compliance service.

Run:
    uvicorn backend.main:app --reload

Phase 2A/2B: Cypher-only graph retrieval and vector-only RAG endpoints.
Requires a running Neo4j with the sample graph loaded (kg_builder/load_to_neo4j.py)
and, for /vector/*, ingested chunks (kg_builder/document_ingestion.py).

TODO (Phase 2D+):
- LLM answer generation on top of /hybrid/ask fused evidence
- GNN-based evidence reranking (Phase 4)
"""

import sys
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from kg_builder.graph_schema import schema_summary  # noqa: E402
from retrieval import cypher_retrieval  # noqa: E402

app = FastAPI(
    title="spatial_KG API",
    description="Explainable BIM / floor-plan compliance reasoning via spatial KG + GraphRAG",
    version="0.2.0",
)


class AskRequest(BaseModel):
    question: str
    layout_id: str | None = None


class VectorAskRequest(BaseModel):
    question: str
    top_k: int = 3
    layout_id: str | None = None


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "phase": "2D (retrieval baselines + evidence-grounded LLM generation)"}


@app.get("/schema-summary")
def get_schema_summary() -> dict:
    return schema_summary()


@app.get("/sample-question")
def sample_question() -> dict:
    return {
        "question": "Why is the sample layout invalid?",
        "note": "POST this question to /graph/ask for a graph-grounded answer.",
    }


def _graph_call(fn, *args):
    """Run a retrieval function, mapping Neo4j connection errors to HTTP 503."""
    try:
        return fn(*args)
    except Exception as exc:  # driver raises many subclasses; keep the API simple
        raise HTTPException(
            status_code=503,
            detail=f"Neo4j query failed ({type(exc).__name__}): {exc}. "
            "Is Neo4j running and the sample graph loaded?",
        )


@app.get("/graph/layout-summary")
def graph_layout_summary() -> dict:
    return _graph_call(cypher_retrieval.get_layout_summary)


@app.get("/graph/violations")
def graph_violations() -> dict:
    return _graph_call(cypher_retrieval.get_requirement_violations)


@app.get("/graph/adjacencies")
def graph_adjacencies() -> dict:
    return _graph_call(cypher_retrieval.get_room_adjacencies)


@app.get("/layouts")
def layouts() -> dict:
    from kg_builder.layout_dataset import list_layouts

    return {"layouts": list_layouts()}


@app.post("/graph/ask")
def graph_ask(request: AskRequest) -> dict:
    return _graph_call(
        cypher_retrieval.answer_sample_question, request.question,
        request.layout_id,
    )


@app.post("/vector/ask")
def vector_ask(request: VectorAskRequest) -> dict:
    from retrieval import vector_rag  # lazy: loads the embedding model on first call

    return _graph_call(
        vector_rag.answer_with_vector_context, request.question, request.top_k
    )


@app.get("/vector/chunks")
def vector_chunks() -> dict:
    query = """
    MATCH (c:DocumentChunk)
    OPTIONAL MATCH (c)-[:MENTIONS]->(r:Requirement)
    RETURN c.id AS chunk_id, c.section AS section, c.title AS title,
           c.category AS category, c.text AS text,
           collect(r.id) AS mentions_requirements
    ORDER BY chunk_id
    """

    def _list_chunks():
        from retrieval.cypher_retrieval import _run

        return {"chunks": _run(query), "cypher_used": query.strip()}

    return _graph_call(_list_chunks)


@app.post("/hybrid/ask")
def hybrid_ask(request: VectorAskRequest) -> dict:
    from retrieval import hybrid_graphrag  # lazy: loads the embedding model

    return _graph_call(
        hybrid_graphrag.answer_with_hybrid_graphrag, request.question,
        request.top_k, request.layout_id,
    )


@app.get("/hybrid/status")
def hybrid_status() -> dict:
    return {
        "method": "hybrid_graphrag",
        "pipeline": [
            "A. vector retrieval over DocumentChunk embeddings",
            "B. entity anchoring (MENTIONS edges + question keywords)",
            "C. Cypher graph expansion (violations, adjacency, connectivity, clauses)",
            "D. deterministic evidence fusion",
        ],
        "llm_generation": False,
        "gnn_reranking": False,
        "notes": "Phase 2C: retrieval and evidence fusion only; LLM generation is Phase 2D.",
    }


@app.post("/llm/ask")
def llm_ask(request: AskRequest) -> dict:
    from llm.answer_generation import answer_llm_only

    return _graph_call(answer_llm_only, request.question)


@app.post("/llm/vector/ask")
def llm_vector_ask(request: VectorAskRequest) -> dict:
    from llm.answer_generation import answer_with_vector_llm

    return _graph_call(answer_with_vector_llm, request.question, request.top_k)


@app.post("/llm/cypher/ask")
def llm_cypher_ask(request: AskRequest) -> dict:
    from llm.answer_generation import answer_with_cypher_llm

    return _graph_call(answer_with_cypher_llm, request.question, request.layout_id)


@app.post("/llm/hybrid/ask")
def llm_hybrid_ask(request: VectorAskRequest) -> dict:
    from llm.answer_generation import answer_with_hybrid_llm

    return _graph_call(
        answer_with_hybrid_llm, request.question, request.top_k,
        request.layout_id,
    )


@app.get("/llm/status")
def llm_status() -> dict:
    import os

    return {
        "provider": os.getenv("LLM_PROVIDER", "mock"),
        "supported_providers": ["mock", "anthropic"],
        "conditions": [
            "llm_only", "vector_rag_llm", "cypher_llm", "hybrid_graphrag_llm",
        ],
        "grounding": "Every factual claim must cite [V*], [G*], or [P*] evidence ids.",
        "notes": "Mock provider is deterministic and needs no API key (Phase 2D).",
    }


@app.get("/evaluation/baseline-comparison")
def baseline_comparison() -> dict:
    import json

    path = (
        Path(__file__).resolve().parent.parent
        / "evaluation" / "results" / "baseline_comparison.json"
    )
    if not path.exists():
        raise HTTPException(
            status_code=404,
            detail="Run evaluation/compare_baselines.py first to generate the comparison.",
        )
    with open(path, encoding="utf-8") as f:
        return json.load(f)
