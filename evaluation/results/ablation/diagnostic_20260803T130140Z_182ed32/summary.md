# Hybrid GraphRAG Contribution Ablation (Phase 4E)

Split: **diagnostic** (12 questions). Deterministic retrieval only (no LLM, offline/mock). Each variant disables one pipeline component relative to `full_hybrid_graphrag`.

**DIAGNOSTIC SPLIT — regression probe only, not a headline ablation result.** These are the Q069-Q080 questions retired from held-out treatment in Phase 4D; use this report to track routing/coverage regressions, not to support a hybrid-vs-baseline improvement claim.

| variant | evidence_precision | evidence_recall | evidence_f1 | reasoning_path_hit_rate | micro_f1 | causal_causal_node_precision | causal_causal_node_recall | abstention_correct_abstention_rate | abstention_over_answer_rate |
|---|---|---|---|---|---|---|---|---|---|
| vector_only_retrieval | 0.1111 | 0.1136 | 0.1169 | 0.0 | 0.1159 | - | - | - | - |
| cypher_only_retrieval | 0.7712 | 0.803 | 0.7794 | 0.125 | 0.7647 | - | - | - | - |
| graph_only_with_entity_linking | 0.4104 | 0.5909 | 0.4575 | 0.5 | 0.5429 | 0.0 | - | - | - |
| hybrid_without_entity_linking | 0.2763 | 0.7045 | 0.4076 | 0.5 | 0.434 | 0.0 | - | - | - |
| hybrid_without_vector_chunks | 0.4104 | 0.5909 | 0.4575 | 0.5 | 0.5429 | 0.0 | - | - | - |
| hybrid_without_causal_paths | 0.2594 | 0.7955 | 0.4086 | 0.5 | 0.4333 | - | - | - | - |
| full_hybrid_graphrag | 0.2594 | 0.7955 | 0.4086 | 0.5 | 0.4333 | 0.0 | - | - | - |

## Reading the deltas (vs full_hybrid_graphrag)

- **vector_only_retrieval**: evidence_f1: -0.2917, reasoning_path_hit_rate: -0.5, micro_f1: -0.3174
- **cypher_only_retrieval**: evidence_f1: +0.3708, reasoning_path_hit_rate: -0.375, micro_f1: +0.3314
- **graph_only_with_entity_linking**: evidence_f1: +0.0489, reasoning_path_hit_rate: +0.0, micro_f1: +0.1096, causal_causal_node_precision: +0.0
- **hybrid_without_entity_linking**: evidence_f1: -0.001, reasoning_path_hit_rate: +0.0, micro_f1: +0.0007, causal_causal_node_precision: +0.0
- **hybrid_without_vector_chunks**: evidence_f1: +0.0489, reasoning_path_hit_rate: +0.0, micro_f1: +0.1096, causal_causal_node_precision: +0.0
- **hybrid_without_causal_paths**: evidence_f1: +0.0, reasoning_path_hit_rate: +0.0, micro_f1: +0.0

## What this ablation does and does not prove

- Deterministic retrieval-layer metrics only — no LLM generation, no claim-level faithfulness. A retrieval-side improvement here does not by itself prove a downstream answer-quality improvement.
- Run over a single split at a time; `dev` numbers may reflect threshold tuning already done against `dev` — only `stress` and `diagnostic` (both reported as probes, not headline results) offer any independence from tuning, and both were inspected during development, so neither is a clean held-out signal either.
- `causal_*` metrics score only the subset of questions carrying the optional Phase 4E gold_causal_nodes/gold_causal_paths/gold_negative_facts fields — currently a handful of questions, not the full split (see `evaluation/results/ablation/<run_id>/results.json` per-question causal records for exactly which).
- By-layout / by-violation-type breakdowns are in `results.json` (`by_layout`, `by_violation_type` per variant) — small per-group n, treat as descriptive, not statistically powered comparisons.