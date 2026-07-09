"""Minimal FastAPI backend for the spatial KG compliance service.

Run:
    uvicorn backend.main:app --reload

Phase 0/1: placeholder endpoints only.
TODO (Phase 2+): wire /ask endpoint to hybrid GraphRAG with LLM answer
generation and graph-evidence citations; add Neo4j health check.
"""

import sys
from pathlib import Path

from fastapi import FastAPI

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from kg_builder.graph_schema import schema_summary  # noqa: E402

app = FastAPI(
    title="spatial_KG API",
    description="Explainable BIM / floor-plan compliance reasoning via spatial KG + GraphRAG",
    version="0.1.0",
)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "phase": "0/1 (initialization)"}


@app.get("/schema-summary")
def get_schema_summary() -> dict:
    return schema_summary()


@app.get("/sample-question")
def sample_question() -> dict:
    return {
        "question": "Why is the sample layout invalid?",
        "answer": None,
        "note": (
            "Placeholder. In Phase 2 this endpoint will run hybrid GraphRAG: "
            "retrieve graph facts (Cypher) + regulation text (vector index), "
            "generate an LLM answer, and cite the supporting graph evidence path."
        ),
        "expected_evidence_path": (
            "(Room Bedroom)-[:VIOLATES]->(Requirement MinBedroomArea)"
            "-[:SUPPORTED_BY]->(RegulationClause SAMPLE-CODE 4.2.1)"
        ),
    }
