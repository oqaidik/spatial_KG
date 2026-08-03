# Spatial Knowledge Graph and GraphRAG Framework for Explainable BIM and Floor-Plan Compliance Reasoning

> **Status: Phase 0/1 — repository initialization, schema design, and minimal sample pipeline.**

## Project Goal

Build a research framework that represents BIM / floor-plan data as a **Neo4j spatial knowledge graph** and uses **GraphRAG** (graph-augmented retrieval with LLMs) to answer design-compliance questions with **explainable, graph-grounded evidence** — e.g. *"Why is this layout invalid?"* answered with an explicit path of rooms, requirements, and violations.

## Research Motivation

- LLMs and vector-only RAG struggle with **spatial and relational reasoning** (adjacency, connectivity, containment) and with **rule-based compliance checks** that require exact facts, not fuzzy similarity.
- Building codes and design requirements are naturally **relational constraints** over building entities — a knowledge graph is the natural substrate.
- Grounding LLM answers in explicit graph paths is intended to enable **auditable, evidence-linked explanations** for regulated AEC (Architecture, Engineering, Construction) workflows. This is the project's motivating hypothesis, not yet a demonstrated result — current ablations (see Phase 4B-1) show the hybrid pipeline's evidence quality on its own synthetic benchmark still needs work, and no hallucination-rate claim is supported until real-provider evaluation and human validation are complete.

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
- [x] **Phase 4B (tooling only, no real-provider results yet)**: real-provider evaluation *scaffold* — dry-run, resume, richer run metadata, paper-oriented result-table generation, and qualitative case-study extraction. No real-provider run has been executed against the paper-facing test split; the mock-provider numbers this scaffold currently produces are a pipeline check, not an evaluation result.
- [x] **Phase 4B-0**: Scientific audit fixes — corrected macro-F1 empty-evidence policy, directional reasoning-path matching, modality-specific metrics, dev/test/stress benchmark splits, benchmark validator, hybrid-fusion contribution ablation, resume-cache safety checks, and a pytest test suite. See [docs/evaluation_framework.md](docs/evaluation_framework.md).
- [x] **Phase 4B-1**: Held-out split repair (test split was contaminated by dev templates; rebuilt with genuine paraphrases), fixed a mislabeled benchmark question, explicit `--split` selection on every evaluation runner, provider-failure isolation (a failed API call now marks the run incomplete instead of being aggregated as a normal result), and a claim-language pass removing overclaiming wording ("paper-ready" → "paper-oriented", "low-hallucination" → "auditable evidence", "semantic faithfulness" → "heuristic claim-risk checks"). See [docs/evaluation_framework.md](docs/evaluation_framework.md) and [docs/real_provider_experiments.md](docs/real_provider_experiments.md).
- [x] **Phase 4B-2**: Causal violation evidence in the graph model — `Violation` nodes (`type`, `explanation`, `observed_value`, `expected_value`) with `Room-[:HAS_VIOLATION]->Violation-[:VIOLATES]->Requirement` and `Violation-[:SUPPORTED_BY_FACT]->Room` (the causally relevant room/property), additive to the original direct `Room-[:VIOLATES]->Requirement` edge; retrieval and diagnostics updated accordingly.
- [x] **Phase 4C**: Deterministic entity linking (`retrieval/entity_linking.py`) mapping functional/paraphrased AEC wording (e.g. "sleeping area" → bedroom, "cooking space" → kitchen, "main day zone" → living/dining, "wet room" → bathroom) to the canonical room-type vocabulary, wired into both `retrieval/hybrid_graphrag.py` and `retrieval/cypher_retrieval.py` as an additive fallback to literal keyword matching; a valid-layout compliance-verification helper (`check_room_compliance`) that reports observed value + threshold evidence (or names the missing fact) instead of assuming compliance from silence; tightened LLM grounding rules (no "no floor plan provided" when layout graph evidence exists, prefer causal `Violation` evidence over a bare `VIOLATES` label, name the specific missing evidence on partial answers); and additive real-provider diagnostics (`entity_linking_success`, `violation_node_present`, `causal_evidence_present`, `missing_layout_entity`). See [docs/hybrid_graphrag_baseline.md](docs/hybrid_graphrag_baseline.md), [docs/evaluation_framework.md](docs/evaluation_framework.md), [docs/real_provider_experiments.md](docs/real_provider_experiments.md). **This is deterministic rule-based linking on a limited phrase-family vocabulary, not general NLU, and no new real-provider run has been executed against it yet** — see below.
- [x] **Phase 4D**: Evaluation-integrity hardening — Q069-Q080 (previously mis-tagged `test`) retired to `diagnostic` after being inspected/used to justify routing changes; the `test` split is now empty and reported as pending, not populated.
- [x] **Phase 4E**: Held-out evaluation protocol (`docs/heldout_evaluation_protocol.md`) formalizing split semantics and recording rules; benchmark validator now rejects any `split="test"` question while the test split is pending, and validates the new optional causal-evidence gold fields; causal/violation-evidence metrics (`evaluation/causal_metrics.py`) scored as a separate table (unmatched retrieved `Violation` nodes count as causal false positives); a feature-flagged, mock-only hybrid ablation runner (`evaluation/run_hybrid_ablation.py`) over `dev`/`diagnostic`/`stress` only; extended run manifests (git branch, run id, environment warnings, dependency versions via `importlib.metadata`).
- [ ] IFC parsing, GraphRAG retrieval, LLM answering, evaluation, GNN, GCP — see [docs/roadmap.md](docs/roadmap.md)

## Current Status (research prototype, not paper-final)

This is a **research prototype** for spatial knowledge graphs and GraphRAG-based floor-plan compliance reasoning — it is not a finished tool and not a paper-final result. The repository currently supports: Neo4j graph construction over synthetic layout candidates, regulation-clause chunking, Cypher-only retrieval, vector RAG, hybrid GraphRAG (vector + Cypher fusion), LLM answer generation with citations, and a evaluation/ablation framework. Everything here should be read as work-in-progress evidence, not a validated benchmark result.

### What works

- Neo4j spatial/compliance knowledge graph construction (`kg_builder/`), including multi-layout support.
- Multi-layout synthetic benchmark: 6 controlled layouts, 5 violation types + a valid control, 80 questions across `dev`/`test`/`stress` splits.
- Four retrieval/answer conditions compared side by side: Cypher-only, vector-only, hybrid GraphRAG, and LLM-only baselines (each with and without LLM generation).
- Split-aware evaluation (`evaluation/run_full_evaluation.py --split ...`) with macro/micro metrics, grouped breakdowns, and abstention-quality metrics.
- A real-provider (Anthropic) smoke test with structured run metadata and resume-cache safety checks.
- Diagnostic reports for false abstention, citation validity, and evidence coverage (`evaluation/diagnose_real_provider_run.py`, `evaluation/extract_case_studies.py`).
- A pytest test suite covering retrieval metrics, benchmark validation, abstention policy, and claim-faithfulness edge cases — currently passing.

### Known limitations

- The current real-provider run is a **failure-analysis smoke test**, not a performance result — it exists to surface failure modes on 5 questions, not to establish accuracy or hallucination rates.
- **High false-abstention rate**: on the initial 5-question real-provider `test`-split run, `llm_only`, `cypher_llm`, and `hybrid_graphrag_llm` each declined to answer 4/5 answerable questions (80% false abstention); `vector_rag_llm` declined 2/5 (40%).
- **Entity linking is now deterministic but still limited (Phase 4C)**: `retrieval/entity_linking.py` maps a fixed set of functional/paraphrased phrase families (e.g. "private sleeping area", "cooking space", "main day zone") to canonical room types via regex, additively to the pre-existing literal keyword matching. It is not general NLU — wording outside its phrase families still won't be linked — and it has not yet been validated by a new real-provider run (the "Entity linking is still weak" finding above was measured before this phase; whether it is actually fixed for real-provider answers is unverified).
- **Citation validity is not semantic faithfulness**: citation-validity metrics only check that cited ids exist in the evidence map, not that the cited evidence actually supports the claim next to it.
- **`Violation` nodes exist but `VIOLATES` alone is still not sufficient explanation on its own**: causal evidence (`Violation.explanation`/`observed_value`/`expected_value`, `SUPPORTED_BY_FACT` edges) is additive graph structure and synthetic/controlled, covering exactly the 5 controlled violation types in `kg_builder/layout_dataset.py`. The prompt now instructs the LLM to prefer this causal evidence over a bare `VIOLATES` label when both are present, but whether that measurably reduces the Q073-style refusal (see the diagnostics report) is unverified until a real-provider re-run and human review.
- The synthetic, controlled-violation benchmark should **not be overgeneralized** to real BIM/IFC data — no real floor-plan data has been used yet.
- **The held-out `test` split is currently empty/pending** (Phase 4D/4E — see `docs/heldout_evaluation_protocol.md`): Q069-Q080 were retired to `diagnostic` after being inspected during development. No result in this repository should be described as a "held-out"/generalization number until a genuine external benchmark file is authored and merged as `test`.
- **Mock-provider results do not support hallucination-rate claims.** All numbers produced by the default `LLM_PROVIDER=mock` runs (including every `run_full_evaluation.py`/`run_hybrid_ablation.py` invocation in this repo's automated validation) are deterministic templates for pipeline-plumbing checks, not evidence about a real model's behavior.
- **Citation validity is not semantic faithfulness** (repeated here deliberately): a cited id existing in the evidence map does not mean the cited evidence supports the adjacent claim.
- **Causal/violation evidence is now scored, but only where gold fields exist.** `evaluation/causal_metrics.py` covers a handful of representative dev questions (bedroom area, door width, kitchen adjacency, wet-room grouping, one valid layout) — it is not yet applied benchmark-wide, and it is reported as a separate table, never merged into headline evidence-precision/recall numbers.
- **Any hybrid-vs-baseline improvement claim must be demonstrated with `evaluation/run_hybrid_ablation.py` ablations**, not assumed from the hybrid method's presence in the method comparison table.
- **Paid/real-provider runs must wait for frozen code + a frozen benchmark file** (see `docs/heldout_evaluation_protocol.md`); none of the Phase 4E automation adds or uses `ANTHROPIC_API_KEY`.

### Real-provider smoke test findings

Latest run: provider **Anthropic**, model **claude-haiku-4-5-20251001**, split **test**, limit **5** questions, run status **complete** — 20 completed calls (5 questions × 4 methods), 0 failed calls.

Main finding: the end-to-end API pipeline works correctly (no failed calls, valid run metadata), but the results themselves show high false abstention and missing layout-entity grounding rather than good compliance answering. This is a pipeline-health check, not evidence that the methods work well.

Full detail:

- [evaluation/results/real_provider/real_provider_summary.md](evaluation/results/real_provider/real_provider_summary.md)
- [evaluation/results/real_provider/real_provider_diagnostics.md](evaluation/results/real_provider/real_provider_diagnostics.md)
- [evaluation/results/case_studies.md](evaluation/results/case_studies.md)

### Next research steps

- Improve entity linking for functional/paraphrased room references, developed and validated on `dev`/`stress` examples only — never on the locked `test` split.
- Extend causal spatial evidence (`SUPPORTED_BY_FACT` edges) behind controlled violations beyond the current 5 violation types.
- Re-run real-provider evaluation on the `test` split only after retrieval/evidence grounding has measurably improved, not before.
- Add human or semantic evaluation for claim support (`manual_review_template.csv` or an LLM-as-judge step), since current claim-faithfulness checks are surface heuristics only.
- Prepare larger and more realistic floor-plan/BIM datasets beyond the current synthetic layouts.
- Later: explore GNN-based retrieval/reranking over the spatial KG.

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

Real provider smoke test (cmd) — `--split` is required unless `--dry-run` is used:

```bash
set LLM_PROVIDER=anthropic
set LLM_MODEL=your_model_name_here
set ANTHROPIC_API_KEY=your_api_key_here
python evaluation/run_real_provider_evaluation.py --split dev --limit 5
```

PowerShell:

```powershell
$env:LLM_PROVIDER="anthropic"
$env:LLM_MODEL="your_model_name_here"
$env:ANTHROPIC_API_KEY="your_api_key_here"
python evaluation/run_real_provider_evaluation.py --split dev --limit 5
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

## Phase 4B: Real-provider evaluation over the 60-question benchmark

Turns the pipeline into a reproducible experimental study: cost-controlled real-provider runs over all 60 layout-aware questions, paper-oriented result tables (RQ2/RQ3/RQ4), and qualitative case studies. Mock stays the default; real-provider runs only execute if `LLM_PROVIDER` and its API key are configured, and every run saves full metadata (provider, model, timestamp, git commit, benchmark file hash, question count, partial/full flag, layout count, thresholds). See [docs/real_provider_experiments.md](docs/real_provider_experiments.md).

```powershell
$env:LLM_PROVIDER="anthropic"
$env:LLM_MODEL="your_model_name_here"
$env:ANTHROPIC_API_KEY="your_api_key_here"

# Dry run: no API calls, prints split/plan/estimated calls/model/hash/worktree state
python evaluation/run_real_provider_evaluation.py --dry-run --split diagnostic

# Smoke test on dev (never report dev-split numbers as a result)
python evaluation/run_real_provider_evaluation.py --split dev --limit 5

# Diagnostic split: paraphrase-routing coverage check, NOT a headline result
# (Phase 4D: `test` is currently EMPTY — the questions that used to run here
# were retired to `diagnostic` because they were never a clean held-out
# sample; see docs/evaluation_framework.md, "Benchmark splits")
python evaluation/run_real_provider_evaluation.py --split diagnostic --resume

# Stress split, reported separately — never folded into any headline number
python evaluation/run_real_provider_evaluation.py --split stress

# Paper-oriented tables and grouped analysis
python evaluation/analyze_real_provider_results.py

# Qualitative case studies (Hybrid vs. Vector, Cypher vs. Vector, over-answering,
# correct no-violation reporting, contrastive layout adjacency)
python evaluation/extract_case_studies.py
```

If no real provider is configured, `analyze_real_provider_results.py` and `extract_case_studies.py` print setup instructions and exit cleanly instead of crashing — `extract_case_studies.py` also works offline over the mock `run_full_evaluation.py` outputs.

Outputs: `evaluation/results/real_provider/{real_provider_results.json, real_provider_summary.md, real_provider_table.csv, real_provider_by_question_type.csv, real_provider_by_layout.csv, real_provider_claim_faithfulness.csv}` and `evaluation/results/case_studies.{md,json}`.

## Phase 4B-0: Scientific audit fixes

An independent review found the evaluation not yet paper-ready: macro-F1 silently excluded complete retrieval misses (inflating scores), thresholds were tuned and evaluated on the same data (leakage), reasoning-path matching ignored edge direction, faithfulness metrics only checked citation syntax, and hybrid fusion's contribution was never isolated. This phase is a corrective audit, not new capability — see [docs/evaluation_framework.md](docs/evaluation_framework.md) for the full policy writeups.

```bash
# Static benchmark validation (no Neo4j required)
python evaluation/validate_benchmark.py

# Threshold tuning now restricted to the dev split automatically
python evaluation/run_threshold_ablation.py

# Isolates the contribution of vector retrieval, MENTIONS anchoring,
# graph expansion, and the violation-topic fallback
python evaluation/run_hybrid_ablation.py

# Test suite: retrieval metrics, benchmark validation, abstention policy,
# claim-faithfulness edge cases, resume-cache compatibility
pytest
```

Key fixes: an explicit empty-gold/empty-retrieval policy for precision/recall/F1 (`evaluation/retrieval_metrics.py`), `is not None` zero-handling in the threshold ablation, direction-sensitive reasoning-path matching (symmetric relations like `ADJACENT_TO` only), modality-specific precision/recall so vector-only isn't penalized for graph entities it can't retrieve, an initial `dev`/`test`/`stress` split, explicit `negative_evidence` semantics for answerable "no violation" questions (previously indistinguishable from unanswerable ones), and resume-cache compatibility checks (provider/model/benchmark-hash/thresholds must match or the cache is discarded).

## Phase 4B-1: Held-out split repair, run safety, and claim-scope correction

A second independent re-audit found the Phase 4B-0 fixes correct but the repository **still not safe for paper-facing real-provider evaluation**: the new `test` split was template-identical to `dev` (same phrasing, different layout — not actually held out), one benchmark question (Q068) was mislabeled unanswerable despite targeting a layout with a known violation, evaluation runners had no way to select a split explicitly, resume-cache checks were too weak (didn't cover prompt/corpus hashes or dirty-worktree state), and a failed API call could be silently aggregated as a normal answer. Several doc phrases ("paper-ready", "low-hallucination", "semantic faithfulness") overclaimed relative to the evidence.

```bash
python evaluation/validate_benchmark.py          # now also reports split-overlap/duplicate counts
python evaluation/run_full_evaluation.py --split test      # headline result at the time (see Phase 4D below — retired)
python evaluation/run_full_evaluation.py --split stress    # robustness probe, reported separately
python evaluation/run_threshold_ablation.py --split dev    # explicit; this is the only non-leakage mode
python evaluation/run_real_provider_evaluation.py --dry-run --split test
pytest
```

Key fixes: **Q068** relabeled from `insufficient_evidence` to answerable with correct door-width-violation gold evidence; the contaminated 12-question `test` split reassigned to `dev` and rebuilt from scratch with genuinely paraphrased wording (Q069-Q080) not used to tune retrieval; `evaluation/validate_benchmark.py` now detects exact and template-level (Jaccard-similarity) overlap across splits and fails on exact dev/test duplicates; every evaluation runner takes an explicit `--split` (required on the real-provider runner unless `--dry-run`); resume-cache compatibility now also checks prompt-template hash, regulation-corpus hash, and split, and a `get_provider_config()` helper (`llm/providers.py`) ensures an unset `LLM_MODEL` is recorded as its concrete fallback, never `null`; a failed real-provider call is marked `failed: true`, excluded from metric aggregates, and flips the run's `run_status` to `incomplete`; and doc language was corrected project-wide (hybrid ablation's actual finding — full fusion currently underperforms the graph-only variant — is now stated plainly instead of assuming hybrid superiority).

**Note (Phase 4D): the "headline result" framing above was itself later found to be a bug.** Q069-Q080 were authored to stress-test specific entity-linking/causal-routing phrasings, then reported as a clean held-out sample — see the next section.

## Phase 4D: retire the paraphrase probe from headline reporting; fix the routing gaps it exposed

Running the Phase 4C entity-linking/causal-evidence work against `--split test` (Q069-Q080) surfaced two distinct problems, now both fixed:

1. **Reporting bug**: those 12 questions were never a clean held-out sample — they were deliberately written to probe specific paraphrase/causal-routing phrasings (`test_paraphrase_of` on each question) — but were tagged `split: "test"` and reported as the paper-facing headline number. They are now tagged `split: "diagnostic"`; `test` is empty until a genuinely-sampled held-out split is authored. `run_full_evaluation.py --split diagnostic` and its summary banner make clear this is a routing-coverage probe, not a generalization result.
2. **Real routing gaps** the probe exposed: the Cypher-only router had no branches for generic compliance-defect phrasing ("What compliance defect does this unit contain?", "Does the apartment pass all currently encoded checks?") — narrowed to specific compound phrases (not bare words like "fail"/"problem"/"acceptable", which are common in ordinary AEC questions) so it doesn't over-match; a "privacy problem near the entry" question was wrongly routed to a direct-VIOLATES lookup on the anchored room instead of an adjacency-evidence query (`get_adjacency_evidence`); a "cooking and living spaces connect" question needed a new `check_room_connectivity` helper that includes governing-requirement evidence only when the question says "requirement"; and the hybrid pipeline abstained (`insufficient_evidence`) on valid-layout compliance questions even though "checked, zero VIOLATES edges" is a definitive positive fact, not an absence of evidence — fixed via a `checked_all_violations` flag threaded through `expand_graph` → `score_retrieval_confidence` → `_compose_answer`.

```bash
python evaluation/run_full_evaluation.py --split dev
python evaluation/run_full_evaluation.py --split stress
python evaluation/run_full_evaluation.py --split diagnostic   # NOT a headline result — see banner in its own summary.md
pytest
```

Raw per-method outputs are now versioned by split (`evaluation/results/raw/<split>/<method>.json`) in addition to the flat `evaluation/results/raw/<method>.json` "most recent run" convenience copy, so a `--split dev` run no longer silently clobbers a `--split stress` run's raw evidence with the same filename. New tests: `tests/test_cypher_routing.py` (offline routing-decision/regex adversarial tests) and `tests/test_cypher_routing_live.py` (live-Neo4j integration tests for the fixed questions — skipped, not failed, when Neo4j isn't reachable).

## Expected Paper Contribution

1. A **reusable spatial KG schema** unifying BIM entities, spatial relations, design requirements, and regulation text.
2. A **hybrid GraphRAG pipeline** (vector + Cypher) for compliance QA over floor plans.
3. A **compliance-QA benchmark** with graph-grounded gold explanations.
4. An **empirical comparison** of vector-only vs. Cypher-only vs. hybrid retrieval, including hallucination/faithfulness analysis (RQ2–RQ4).

## License

MIT — see [LICENSE](LICENSE).
