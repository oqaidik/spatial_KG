# Threshold Ablation (Phase 3C)

Hybrid GraphRAG retrieval over 30 questions, 27 threshold configurations, no LLM required.

| confidence_threshold | partial_threshold | vector_threshold | macro_f1 | micro_f1 | correct_abstention_rate | false_abstention_rate | over_answer_rate | answer_coverage_rate |
|---|---|---|---|---|---|---|---|---|
| 0.45 | 0.25 | 0.6 | 0.499 | 0.4753 | 0.0 | 0.0 | 1.0 | 1.0 |
| 0.45 | 0.25 | 0.7 | 0.5184 | 0.4936 | 0.0 | 0.0 | 1.0 | 1.0 |
| 0.45 | 0.25 | 0.8 | 0.527 | 0.5161 | 0.3333 | 0.0 | 0.6667 | 1.0 |
| 0.45 | 0.35 | 0.6 | 0.499 | 0.4753 | 0.0 | 0.0 | 1.0 | 1.0 |
| 0.45 | 0.35 | 0.7 | 0.5184 | 0.4936 | 0.3333 | 0.0 | 0.6667 | 1.0 |
| 0.45 | 0.35 | 0.8 | 0.527 | 0.5161 | 0.6667 | 0.0741 | 0.3333 | 0.9259 |
| 0.45 | 0.5 | 0.6 | 0.499 | 0.4753 | 0.0 | 0.0 | 1.0 | 1.0 |
| 0.45 | 0.5 | 0.7 | 0.5184 | 0.4936 | 0.3333 | 0.0 | 0.6667 | 1.0 |
| 0.45 | 0.5 | 0.8 | 0.527 | 0.5161 | 0.6667 | 0.0741 | 0.3333 | 0.9259 |
| 0.6 | 0.25 | 0.6 | 0.499 | 0.4753 | 0.0 | 0.0 | 1.0 | 1.0 |
| 0.6 | 0.25 | 0.7 | 0.5184 | 0.4936 | 0.0 | 0.0 | 1.0 | 1.0 |
| 0.6 | 0.25 | 0.8 | 0.527 | 0.5161 | 0.3333 | 0.0 | 0.6667 | 1.0 |
| 0.6 | 0.35 | 0.6 | 0.499 | 0.4753 | 0.0 | 0.0 | 1.0 | 1.0 |
| 0.6 | 0.35 | 0.7 | 0.5184 | 0.4936 | 0.3333 | 0.0 | 0.6667 | 1.0 |
| 0.6 | 0.35 | 0.8 | 0.527 | 0.5161 | 0.6667 | 0.0741 | 0.3333 | 0.9259 |
| 0.6 | 0.5 | 0.6 | 0.499 | 0.4753 | 0.0 | 0.0 | 1.0 | 1.0 |
| 0.6 | 0.5 | 0.7 | 0.5184 | 0.4936 | 0.3333 | 0.0 | 0.6667 | 1.0 |
| 0.6 | 0.5 | 0.8 | 0.527 | 0.5161 | 0.6667 | 0.0741 | 0.3333 | 0.9259 |
| 0.75 | 0.25 | 0.6 | 0.499 | 0.4753 | 0.0 | 0.0 | 1.0 | 1.0 |
| 0.75 | 0.25 | 0.7 | 0.5184 | 0.4936 | 0.0 | 0.0 | 1.0 | 1.0 |
| 0.75 | 0.25 | 0.8 | 0.527 | 0.5161 | 0.3333 | 0.0 | 0.6667 | 1.0 |
| 0.75 | 0.35 | 0.6 | 0.499 | 0.4753 | 0.0 | 0.0 | 1.0 | 1.0 |
| 0.75 | 0.35 | 0.7 | 0.5184 | 0.4936 | 0.3333 | 0.0 | 0.6667 | 1.0 |
| 0.75 | 0.35 | 0.8 | 0.527 | 0.5161 | 0.6667 | 0.0741 | 0.3333 | 0.9259 |
| 0.75 | 0.5 | 0.6 | 0.499 | 0.4753 | 0.0 | 0.0 | 1.0 | 1.0 |
| 0.75 | 0.5 | 0.7 | 0.5184 | 0.4936 | 0.3333 | 0.0 | 0.6667 | 1.0 |
| 0.75 | 0.5 | 0.8 | 0.527 | 0.5161 | 0.6667 | 0.0741 | 0.3333 | 0.9259 |

## Reading the trade-off

- Raising `vector_threshold` prunes weak chunk-based entity anchors: abstention improves on out-of-domain questions but text-only questions risk falling to partial answers.
- Raising `confidence_threshold` moves borderline questions from `answer` to `partial_answer`; abstention itself is governed by the partial threshold and the strong-chunk override.

**Best combined config** (correct abstention + coverage + macro-F1): conf=0.45, partial=0.35, vector=0.8 -> correct_abstention=0.6667, coverage=0.9259, macro_f1=0.527.

Thresholds are calibrated on a single layout; re-run this ablation when new layouts or corpora are added.