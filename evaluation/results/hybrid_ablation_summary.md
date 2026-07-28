# Hybrid GraphRAG Contribution Ablation (Phase 4B-0)

Dev-split questions: 60. Deterministic retrieval only (no LLM). Each variant disables one pipeline component relative to `full_hybrid`; a large drop from `full_hybrid` on a metric is evidence that component contributes to it.

| variant | evidence_precision | evidence_recall | evidence_f1 | reasoning_path_hit_rate | micro_f1 | abstention_correct_abstention_rate | abstention_over_answer_rate |
|---|---|---|---|---|---|---|---|
| full_hybrid | 0.2766 | 0.9543 | 0.4421 | 0.7568 | 0.4082 | 0.4 | 0.6 |
| vector_disabled | 0.5051 | 0.6775 | 0.5621 | 0.7297 | 0.6016 | 0.6 | 0.4 |
| graph_disabled | 0.1556 | 0.2269 | 0.1833 | 0.0 | 0.1652 | 0.4 | 0.6 |
| mentions_disabled | 0.3452 | 0.9043 | 0.5232 | 0.7297 | 0.5064 | 0.4 | 0.6 |
| shuffled_chunks | 0.302 | 0.7886 | 0.4575 | 0.7297 | 0.459 | 0.6 | 0.4 |
| question_keywords_only | 0.2968 | 0.4892 | 0.3619 | 0.4324 | 0.4565 | 0.6 | 0.4 |
| no_violation_fallback | 0.1905 | 0.7784 | 0.3169 | 0.4595 | 0.3329 | 0.4 | 0.6 |

## Reading the deltas

- **vector_disabled** vs full_hybrid: evidence_f1: +0.12, reasoning_path_hit_rate: -0.0271, micro_f1: +0.1934
- **graph_disabled** vs full_hybrid: evidence_f1: -0.2588, reasoning_path_hit_rate: -0.7568, micro_f1: -0.243
- **mentions_disabled** vs full_hybrid: evidence_f1: +0.0811, reasoning_path_hit_rate: -0.0271, micro_f1: +0.0982
- **shuffled_chunks** vs full_hybrid: evidence_f1: +0.0154, reasoning_path_hit_rate: -0.0271, micro_f1: +0.0508
- **question_keywords_only** vs full_hybrid: evidence_f1: -0.0802, reasoning_path_hit_rate: -0.3244, micro_f1: +0.0483
- **no_violation_fallback** vs full_hybrid: evidence_f1: -0.1252, reasoning_path_hit_rate: -0.2973, micro_f1: -0.0753

## Limitations

- Run over the dev split only (avoids leaking test/stress results into a component-selection decision).
- Deterministic retrieval metrics only; does not measure the downstream effect on LLM-generated answers or claim faithfulness (requires a real-provider run over these same variants).
- `shuffled_chunks` uses a fixed per-question seed for reproducibility, not multiple random draws — treat as indicative, not a confidence interval.