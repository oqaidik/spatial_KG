# Spatial Knowledge Graph and GraphRAG Framework for Explainable BIM and Floor-Plan Compliance Reasoning

> **Status: Phase 0/1 — repository initialization, schema design, and minimal sample pipeline.**

## Project Goal

Build a research framework that represents BIM / floor-plan data as a **Neo4j spatial knowledge graph** and uses **GraphRAG** (graph-augmented retrieval with LLMs) to answer design-compliance questions with **explainable, graph-grounded evidence** — e.g. *"Why is this layout invalid?"* answered with an explicit path of rooms, requirements, and violations.

## Research Motivation

- LLMs and vector-only RAG struggle with **spatial and relational reasoning** (adjacency, connectivity, containment) and with **rule-based compliance checks** that require exact facts, not fuzzy similarity.
- Building codes and design requirements are naturally **relational constraints** over building entities — a knowledge graph is the natural substrate.
- Grounding LLM answers in explicit graph paths enables **auditable, low-hallucination explanations**, which matter for regulated AEC (Architecture, Engineering, Construction) workflows.

## Target Architecture

```
IFC / floor-plan data ──► kg_builder ──► Neo4j spatial knowledge graph
                                             │
Regulations / requirements ──► DocumentChunk nodes + vector index
                                             │
User question ──► retrieval (vector | Cypher | hybrid GraphRAG) ──► LLM ──► grounded answer + graph evidence
                                             │
                     evaluation (benchmark QA)   gnn (layout classification, later)
                                             │
                          backend (FastAPI)  /  cloud (Docker, GCP, later)
```

## Main Technologies

- **Neo4j** (graph database, Cypher, APOC)
- **Python** (neo4j driver, FastAPI, networkx, pandas)
- **GraphRAG**: hybrid vector + Cypher retrieval feeding an LLM (planned)
- **IFC / BIM** parsing via IfcOpenShell (planned)
- **GNNs** (PyTorch Geometric, planned) for layout validity classification
- **GCP** deployment (planned)

## Research Questions

- **RQ1** — How can BIM/floor-plan entities, spatial relations, and design requirements be represented as a knowledge graph?
- **RQ2** — Does GraphRAG improve compliance-question answering compared with vector-only RAG?
- **RQ3** — Which retrieval strategy is more effective: vector-only, Cypher-only, or hybrid vector–Cypher GraphRAG?
- **RQ4** — Can graph-grounded explanations reduce hallucination in LLM-based design validation?

See [docs/research_problem.md](docs/research_problem.md) and [docs/graph_schema.md](docs/graph_schema.md).

## Current Status

- [x] Repository skeleton, docs, schema proposal
- [x] Sample floor-plan graph (`kg_builder/sample_data.py`) with one intentional violation
- [x] Neo4j loader (`kg_builder/load_to_neo4j.py`)
- [x] Minimal FastAPI backend with placeholder endpoints
- [x] Initial 5-question compliance benchmark
- [x] **Phase 2A**: Cypher-only graph retrieval baseline (answers all 5 benchmark questions from graph evidence, no LLM)
- [x] **Phase 2B**: DocumentChunk ingestion + Neo4j vector index + vector-only RAG baseline
- [x] **Phase 2C**: Hybrid GraphRAG retrieval (vector + entity anchoring + Cypher expansion + evidence fusion, no LLM)
- [x] **Phase 2D**: Evidence-grounded LLM answer generation with citations + automatic faithfulness checks (mock provider by default)
- [x] **Phase 3A**: 30-question benchmark with gold evidence + quantitative evaluation framework (retrieval and answer metrics over all 7 conditions)
- [x] **Phase 3B**: Evaluation audit (macro + micro metrics), retrieval confidence scoring, calibrated abstention in hybrid GraphRAG, and abstention metrics
- [x] **Phase 3C**: Configurable real provider + run metadata, claim-level faithfulness metrics, threshold ablation, optional real-provider runner
- [x] **Phase 4A**: Multi-layout dataset (6 controlled layouts, 5 violation types + valid control), layout-aware retrieval/LLM/API, 60-question benchmark
- [ ] IFC parsing, GraphRAG retrieval, LLM answering, evaluation, GNN, GCP — see [docs/roadmap.md](docs/roadmap.md)

## Run Locally

```bash
# 1. Start Neo4j
docker compose up -d

# 2. Install dependencies
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 3. Configure environment
cp .env.example .env    # then edit if needed

# 4. Load the sample graph
python -m kg_builder.load_to_neo4j

# 5. Start the API
uvicorn backend.main:app --reload
# → http://localhost:8000/health
```

Neo4j Browser: http://localhost:7474 (default: `neo4j` / `password12345`).

## Phase 2A: Cypher-only graph retrieval baseline

The first working retrieval condition: benchmark questions are answered **purely from Neo4j graph evidence** (deterministic Cypher, no LLM). See [docs/cypher_retrieval_baseline.md](docs/cypher_retrieval_baseline.md).

```bash
docker compose up -d
cp .env.example .env
python -m kg_builder.load_to_neo4j
python evaluation/run_cypher_baseline.py    # → evaluation/results/cypher_baseline_results.json
uvicorn backend.main:app --reload
```

API endpoints:

| Endpoint | Method | Purpose |
|---|---|---|
| `/health` | GET | Service status |
| `/schema-summary` | GET | Node labels and relationship types |
| `/graph/layout-summary` | GET | Buildings, floors, rooms with areas |
| `/graph/violations` | GET | All requirement violations with evidence |
| `/graph/adjacencies` | GET | Room adjacency pairs |
| `/graph/ask` | POST | `{"question": "..."}` → structured answer + evidence + Cypher used |

## Phase 2B: Vector-only retrieval baseline

The second research baseline: regulation clauses ([data/raw/regulation_clauses/](data/raw/regulation_clauses/)) are chunked, embedded locally with `all-MiniLM-L6-v2` (384-dim), stored as `DocumentChunk` nodes with a Neo4j vector index, and retrieved by cosine similarity — text retrieval only, no layout verification, no LLM. See [docs/vector_rag_baseline.md](docs/vector_rag_baseline.md).

```bash
pip install -r requirements.txt
python -m kg_builder.document_ingestion       # ingest chunks + embeddings + vector index
python evaluation/run_vector_baseline.py      # → evaluation/results/vector_baseline_results.json
uvicorn backend.main:app --reload
```

Additional API endpoints:

| Endpoint | Method | Purpose |
|---|---|---|
| `/vector/ask` | POST | `{"question": "...", "top_k": 3}` → retrieved clause chunks with scores |
| `/vector/chunks` | GET | All ingested DocumentChunks with their MENTIONS links |

## Phase 2C: Hybrid GraphRAG retrieval baseline

The project's main method (retrieval layer): **vector search → entity anchoring → Cypher subgraph expansion → structured evidence fusion**. Regulation chunks ground *which rules matter*; the spatial KG verifies *what the design actually is*. Deterministic and honest — no LLM yet. See [docs/hybrid_graphrag_baseline.md](docs/hybrid_graphrag_baseline.md).

```bash
python evaluation/run_cypher_baseline.py
python evaluation/run_vector_baseline.py
python evaluation/run_hybrid_baseline.py
python evaluation/compare_baselines.py      # → evaluation/results/baseline_comparison.{json,md}
uvicorn backend.main:app --reload
```

Additional API endpoints:

| Endpoint | Method | Purpose |
|---|---|---|
| `/hybrid/ask` | POST | `{"question": "...", "top_k": 3}` → fused vector context + graph evidence + reasoning paths |
| `/hybrid/status` | GET | Pipeline description and feature flags |
| `/evaluation/baseline-comparison` | GET | Comparison table across the three baselines |

## Phase 2D: Evidence-grounded LLM answer generation

Generation is layered on top of retrieval: evidence is formatted into citable blocks (`[V*]` vector chunks, `[G*]` graph nodes, `[P*]` reasoning paths), strict prompts require every claim to cite an id, and `evaluation/faithfulness_checks.py` verifies citations automatically. Runs offline with a deterministic **mock provider** (`LLM_PROVIDER=mock`, default); set `LLM_PROVIDER=anthropic` + `ANTHROPIC_API_KEY` for real generation. See [docs/llm_answer_generation.md](docs/llm_answer_generation.md).

```bash
python evaluation/run_llm_only_baseline.py
python evaluation/run_vector_llm_baseline.py
python evaluation/run_cypher_llm_baseline.py
python evaluation/run_hybrid_llm_baseline.py
python evaluation/compare_baselines.py      # now compares all 7 conditions
uvicorn backend.main:app --reload
```

Additional API endpoints:

| Endpoint | Method | Purpose |
|---|---|---|
| `/llm/ask` | POST | LLM-only answer (no retrieval, honest about it) |
| `/llm/vector/ask` | POST | Vector RAG + LLM with `[V*]` citations |
| `/llm/cypher/ask` | POST | Cypher retrieval + LLM with `[G*]` citations |
| `/llm/hybrid/ask` | POST | Hybrid GraphRAG + LLM with `[V*]`/`[G*]`/`[P*]` citations |
| `/llm/status` | GET | Active provider and supported conditions |

## Phase 3A: Quantitative evaluation framework

The benchmark ([evaluation/benchmark_questions.json](evaluation/benchmark_questions.json)) now has **30 questions across 10 categories** with entity-level gold evidence (rooms, requirements, clauses, chunks, reasoning paths). A unified runner evaluates all 7 conditions and computes retrieval metrics (evidence precision/recall/F1, per-category hit rates) and answer metrics (citation validity, evidence coverage, abstention on unanswerable questions, keyword overlap). Runs fully offline with the mock provider. See [docs/evaluation_framework.md](docs/evaluation_framework.md).

```bash
python evaluation/run_full_evaluation.py
```

Results are saved to `evaluation/results/`: raw per-method outputs in `raw/`, aggregates in `full_evaluation_results.json`, `full_evaluation_table.csv`, and the readable `full_evaluation_summary.md`.

## Phase 3B: Evaluation audit and calibrated abstention

The evaluation now reports **macro and micro** precision/recall/F1 side by side (macro-F1 is the mean of per-question F1 values, so it legitimately differs from the F1 of the averaged P/R — both are reported to avoid ambiguity), plus grouped breakdowns by question type, reasoning type, and required capability. Hybrid GraphRAG scores each retrieval with a deterministic **confidence** (vector similarity, graph evidence, reasoning paths, entity anchoring; thresholds in [config/settings.py](config/settings.py)) and **abstains** on low-confidence questions instead of asserting weak evidence; the LLM layer respects the abstention. Abstention quality is measured (correct/false abstention, over-answer, coverage rates).

```bash
python evaluation/run_full_evaluation.py
```

Results now include macro + micro metrics, grouped metrics (`full_evaluation_by_{question_type,reasoning_type,capability}.csv`), confidence statistics, and abstention metrics.

## Phase 3C: Real-provider evaluation and ablation

Answers are now scored at **claim level** (sentence-split claims with per-claim citation checks and a heuristic unsupported-claim risk), every run saves **metadata** (provider, model, git commit, thresholds, benchmark version) for reproducibility, and the LLM provider/model are fully configurable via `LLM_PROVIDER` / `LLM_MODEL` (mock stays the default; keys are never committed). See [docs/real_provider_experiments.md](docs/real_provider_experiments.md).

Offline ablation (no LLM needed — sweeps the abstention thresholds):

```bash
python evaluation/run_threshold_ablation.py
```

Mock full evaluation:

```bash
python evaluation/run_full_evaluation.py
```

Real provider smoke test (cmd):

```bash
set LLM_PROVIDER=anthropic
set LLM_MODEL=your_model_name_here
set ANTHROPIC_API_KEY=your_api_key_here
python evaluation/run_real_provider_evaluation.py --limit 5
```

PowerShell:

```powershell
$env:LLM_PROVIDER="anthropic"
$env:LLM_MODEL="your_model_name_here"
$env:ANTHROPIC_API_KEY="your_api_key_here"
python evaluation/run_real_provider_evaluation.py --limit 5
```

Real-provider results are saved under `evaluation/results/real_provider/` with their `run_metadata.json`.

## Phase 4A: Multi-layout dataset expansion

The dataset now contains **6 controlled layouts** ([kg_builder/layout_dataset.py](kg_builder/layout_dataset.py)): a valid compact apartment plus five invalid variants, each with exactly one controlled violation (bedroom area, kitchen adjacency, wet-room grouping, bedroom privacy, door width). `Requirement`/`RegulationClause` nodes are shared; rooms are layout-scoped via `LayoutCandidate` nodes. Retrieval, LLM generation, and the API accept an optional `layout_id` (default: the legacy sample layout — all Phase 2/3 behavior preserved). The benchmark is now **60 questions** across all layouts. See [docs/multi_layout_dataset.md](docs/multi_layout_dataset.md).

```bash
python -m kg_builder.load_to_neo4j --clear --all-layouts
python evaluation/run_full_evaluation.py
uvicorn backend.main:app --reload
```

New endpoint: `GET /layouts` lists layout ids and summaries; `/graph/ask`, `/hybrid/ask`, `/llm/cypher/ask`, and `/llm/hybrid/ask` accept an optional `"layout_id"` in the request body.

## Expected Paper Contribution

1. A **reusable spatial KG schema** unifying BIM entities, spatial relations, design requirements, and regulation text.
2. A **hybrid GraphRAG pipeline** (vector + Cypher) for compliance QA over floor plans.
3. A **compliance-QA benchmark** with graph-grounded gold explanations.
4. An **empirical comparison** of vector-only vs. Cypher-only vs. hybrid retrieval, including hallucination/faithfulness analysis (RQ2–RQ4).

## License

MIT — see [LICENSE](LICENSE).
