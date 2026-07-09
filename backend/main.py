"""FastAPI backend for the spatial KG compliance service.

Run:
    uvicorn backend.main:app --reload

Phase 2A: Cypher-only graph retrieval endpoints (requires a running Neo4j
with the sample graph loaded — see kg_builder/load_to_neo4j.py).

TODO (Phase 2B+):
- DocumentChunk ingestion + vector index endpoints
- /graph/ask backed by hybrid GraphRAG with LLM answer generation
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


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "phase": "2A (Cypher-only retrieval baseline)"}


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


@app.post("/graph/ask")
def graph_ask(request: AskRequest) -> dict:
    return _graph_call(cypher_retrieval.answer_sample_question, request.question)
