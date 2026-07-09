# Architecture

## Overview

```
                ┌────────────────────────────────────────────┐
 IFC / plans ──►│ kg_builder: parse → schema-map → load      │
 Regulations ──►│ (DocumentChunk nodes + vector index later) │
                └───────────────┬────────────────────────────┘
                                ▼
                         Neo4j spatial KG
                                ▲
                ┌───────────────┴────────────────┐
 Question ─────►│ retrieval: vector | Cypher |   │──► LLM ──► grounded answer
                │ hybrid GraphRAG                │        + graph evidence path
                └───────────────┬────────────────┘
                                ▼
              evaluation (benchmark)      gnn (layout classifier, later)
                                ▼
                      backend (FastAPI) → cloud (Docker / GCP, later)
```

## Components

- **kg_builder** — schema definitions, sample data, Neo4j loading. TODO: IFC parsing (IfcOpenShell), geometry-derived relations (adjacency from shared walls).
- **retrieval** — vector RAG, Cypher retrieval, and hybrid GraphRAG orchestration. TODO: implement all three; add LLM answer generation with citation of graph paths.
- **evaluation** — benchmark QA set and retrieval/answer metrics. TODO: faithfulness/hallucination metrics for RQ4.
- **gnn** — graph datasets exported from Neo4j for layout-validity classification. TODO: PyTorch Geometric experiments (Phase 4).
- **backend** — FastAPI service exposing the QA pipeline.
- **cloud** — Dockerfile and GCP deployment (Cloud Run + managed Neo4j / Aura). TODO.

## Design Principles (Phase 0/1)

- Keep the schema the single source of truth (`kg_builder/graph_schema.py` mirrors `docs/graph_schema.md`).
- Everything reproducible from `docker compose up` + one loader script.
- No heavy dependencies until the phase that needs them.
