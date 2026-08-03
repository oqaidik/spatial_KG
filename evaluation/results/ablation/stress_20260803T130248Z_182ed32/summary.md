# Hybrid GraphRAG Contribution Ablation (Phase 4E)

Split: **stress** (8 questions). Deterministic retrieval only (no LLM, offline/mock). Each variant disables one pipeline component relative to `full_hybrid_graphrag`.

| variant | evidence_precision | evidence_recall | evidence_f1 | reasoning_path_hit_rate | micro_f1 | causal_causal_node_precision | causal_causal_node_recall | abstention_correct_abstention_rate | abstention_over_answer_rate |
|---|---|---|---|---|---|---|---|---|---|
| vector_only_retrieval | 0.125 | 0.1389 | 0.1508 | 0.0 | 0.1364 | - | - | 1.0 | 0.0 |
| cypher_only_retrieval | 0.8333 | 0.7083 | 0.7619 | 0.0 | 0.8235 | 0.0 | - | 1.0 | 0.0 |
| graph_only_with_entity_linking | 0.3837 | 0.5694 | 0.4669 | 0.6 | 0.4444 | 0.0 | - | 0.0 | 1.0 |
| hybrid_without_entity_linking | 0.2594 | 0.7083 | 0.4385 | 0.6 | 0.3768 | 0.0 | - | 0.0 | 1.0 |
| hybrid_without_vector_chunks | 0.3837 | 0.5694 | 0.4669 | 0.6 | 0.4444 | 0.0 | - | 0.0 | 1.0 |
| hybrid_without_causal_paths | 0.2413 | 0.7083 | 0.4101 | 0.6 | 0.3514 | - | - | 0.0 | 1.0 |
| full_hybrid_graphrag | 0.2413 | 0.7083 | 0.4101 | 0.6 | 0.3514 | 0.0 | - | 0.0 | 1.0 |

## Reading the deltas (vs full_hybrid_graphrag)

- **vector_only_retrieval**: evidence_f1: -0.2593, reasoning_path_hit_rate: -0.6, micro_f1: -0.215
- **cypher_only_retrieval**: evidence_f1: +0.3518, reasoning_path_hit_rate: -0.6, micro_f1: +0.4721, causal_causal_node_precision: +0.0
- **graph_only_with_entity_linking**: evidence_f1: +0.0568, reasoning_path_hit_rate: +0.0, micro_f1: +0.093, causal_causal_node_precision: +0.0
- **hybrid_without_entity_linking**: evidence_f1: +0.0284, reasoning_path_hit_rate: +0.0, micro_f1: +0.0254, causal_causal_node_precision: +0.0
- **hybrid_without_vector_chunks**: evidence_f1: +0.0568, reasoning_path_hit_rate: +0.0, micro_f1: +0.093, causal_causal_node_precision: +0.0
- **hybrid_without_causal_paths**: evidence_f1: +0.0, reasoning_path_hit_rate: +0.0, micro_f1: +0.0

## What this ablation does and does not prove

- Deterministic retrieval-layer metrics only — no LLM generation, no claim-level faithfulness. A retrieval-side improvement here does not by itself prove a downstream answer-quality improvement.
- Run over a single split at a time; `dev` numbers may reflect threshold tuning already done against `dev` — only `stress` and `diagnostic` (both reported as probes, not headline results) offer any independence from tuning, and both were inspected during development, so neither is a clean held-out signal either.
- `causal_*` metrics score only the subset of questions carrying the optional Phase 4E gold_causal_nodes/gold_causal_paths/gold_negative_facts fields — currently a handful of questions, not the full split (see `evaluation/results/ablation/<run_id>/results.json` per-question causal records for exactly which).
- By-layout / by-violation-type breakdowns are in `results.json` (`by_layout`, `by_violation_type` per variant) — small per-group n, treat as descriptive, not statistically powered comparisons.