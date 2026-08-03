# Hybrid GraphRAG Contribution Ablation (Phase 4E)

Split: **dev** (60 questions). Deterministic retrieval only (no LLM, offline/mock). Each variant disables one pipeline component relative to `full_hybrid_graphrag`.

| variant | evidence_precision | evidence_recall | evidence_f1 | reasoning_path_hit_rate | micro_f1 | causal_causal_node_precision | causal_causal_node_recall | abstention_correct_abstention_rate | abstention_over_answer_rate |
|---|---|---|---|---|---|---|---|---|---|
| vector_only_retrieval | 0.1556 | 0.2269 | 0.1833 | 0.0 | 0.1652 | 0.0 | 0.0 | 0.4 | 0.6 |
| cypher_only_retrieval | 0.559 | 0.5037 | 0.5157 | 0.0 | 0.6014 | 0.0 | 0.0 | 1.0 | 0.0 |
| graph_only_with_entity_linking | 0.4822 | 0.6914 | 0.5597 | 0.7568 | 0.5938 | 0.1111 | 1.0 | 0.4 | 0.6 |
| hybrid_without_entity_linking | 0.3412 | 0.9182 | 0.5232 | 0.7568 | 0.5035 | 0.1111 | 1.0 | 0.4 | 0.6 |
| hybrid_without_vector_chunks | 0.4822 | 0.6914 | 0.5597 | 0.7568 | 0.5938 | 0.1111 | 1.0 | 0.4 | 0.6 |
| hybrid_without_causal_paths | 0.2676 | 0.9543 | 0.433 | 0.7568 | 0.4027 | 0.0 | 0.0 | 0.4 | 0.6 |
| full_hybrid_graphrag | 0.2676 | 0.9543 | 0.433 | 0.7568 | 0.4027 | 0.0909 | 1.0 | 0.4 | 0.6 |

## Reading the deltas (vs full_hybrid_graphrag)

- **vector_only_retrieval**: evidence_f1: -0.2497, reasoning_path_hit_rate: -0.7568, micro_f1: -0.2375, causal_causal_node_precision: -0.0909
- **cypher_only_retrieval**: evidence_f1: +0.0827, reasoning_path_hit_rate: -0.7568, micro_f1: +0.1987, causal_causal_node_precision: -0.0909
- **graph_only_with_entity_linking**: evidence_f1: +0.1267, reasoning_path_hit_rate: +0.0, micro_f1: +0.1911, causal_causal_node_precision: +0.0202
- **hybrid_without_entity_linking**: evidence_f1: +0.0902, reasoning_path_hit_rate: +0.0, micro_f1: +0.1008, causal_causal_node_precision: +0.0202
- **hybrid_without_vector_chunks**: evidence_f1: +0.1267, reasoning_path_hit_rate: +0.0, micro_f1: +0.1911, causal_causal_node_precision: +0.0202
- **hybrid_without_causal_paths**: evidence_f1: +0.0, reasoning_path_hit_rate: +0.0, micro_f1: +0.0, causal_causal_node_precision: -0.0909

## What this ablation does and does not prove

- Deterministic retrieval-layer metrics only — no LLM generation, no claim-level faithfulness. A retrieval-side improvement here does not by itself prove a downstream answer-quality improvement.
- Run over a single split at a time; `dev` numbers may reflect threshold tuning already done against `dev` — only `stress` and `diagnostic` (both reported as probes, not headline results) offer any independence from tuning, and both were inspected during development, so neither is a clean held-out signal either.
- `causal_*` metrics score only the subset of questions carrying the optional Phase 4E gold_causal_nodes/gold_causal_paths/gold_negative_facts fields — currently a handful of questions, not the full split (see `evaluation/results/ablation/<run_id>/results.json` per-question causal records for exactly which).
- By-layout / by-violation-type breakdowns are in `results.json` (`by_layout`, `by_violation_type` per variant) — small per-group n, treat as descriptive, not statistically powered comparisons.