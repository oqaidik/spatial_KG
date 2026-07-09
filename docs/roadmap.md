# Roadmap

## Phase 0/1 — Initialization (current)

- [x] Repository skeleton, docs, license
- [x] Proposed graph schema (nodes, relationships, constraints)
- [x] Sample floor-plan graph with one intentional violation
- [x] Neo4j loader script + docker-compose
- [x] Placeholder FastAPI backend
- [x] 5 seed benchmark questions

## Phase 2 — Data & Retrieval

- [ ] IFC parsing with IfcOpenShell → graph extraction (spaces, doors, walls, adjacency)
- [ ] Regulation text ingestion → `DocumentChunk` nodes
- [ ] Neo4j vector index + embedding pipeline
- [ ] `retrieval/vector_rag.py`, `retrieval/cypher_retrieval.py`, `retrieval/hybrid_graphrag.py`
- [ ] LLM answer generation with graph-path citations

## Phase 3 — Evaluation (paper core)

- [ ] Expand benchmark to 50–100 questions with gold graph evidence
- [ ] Run RQ2/RQ3 comparison (vector vs. Cypher vs. hybrid)
- [ ] Faithfulness / hallucination study (RQ4)

## Phase 4 — GNN Experiments

- [ ] Export layout graphs from Neo4j (`gnn/dataset_builder.py`)
- [ ] Layout-validity classifier (PyTorch Geometric)
- [ ] Compare GNN vs. symbolic (Cypher) vs. LLM compliance checking

## Phase 5 — Deployment & Paper

- [ ] Dockerized service, GCP deployment (Cloud Run + Neo4j Aura)
- [ ] Demo UI
- [ ] Paper writing, targeting a Q1/Q2 venue (e.g., Automation in Construction, Advanced Engineering Informatics)
