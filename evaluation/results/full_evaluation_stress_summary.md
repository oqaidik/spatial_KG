# Full Evaluation Summary (Phase 4D)

Benchmark: **8 questions** across 10 categories, including 3 deliberately unanswerable (insufficient-evidence) probes.

LLM provider: mock (deterministic) unless LLM_PROVIDER is set.

**If this file covers all splits combined (default `run_full_evaluation.py` invocation), it is DESCRIPTIVE ONLY — dev, stress, and diagnostic questions are pooled together (plus `test` once a genuine held-out split is authored — see below). `full_evaluation_dev_summary.md` is a tuning diagnostic, not a result; `full_evaluation_stress_summary.md` is reported separately as a robustness probe; `full_evaluation_diagnostic_summary.md` is a paraphrase-routing probe, NOT a headline result (Phase 4D — see its own banner). There is currently no populated `test` split: the questions previously tagged `test` (Q069-Q080) were retired to `diagnostic` because they were written to stress-test paraphrase routing, not sampled as a clean held-out set — a genuine held-out `test` split still needs to be authored before any headline generalization number can be reported.**

## Macro vs. micro metrics

- **Macro**: metric computed per question, then averaged over questions where it applies. 'Applies' follows an explicit empty-gold/empty-retrieval policy (Phase 4B-0, see `evaluation/retrieval_metrics.py`): gold nonempty + retrieval empty scores 0.0 and IS included (a real miss); only the vacuous case (gold empty AND retrieval empty) and the over-answer case (gold empty, retrieval nonempty, recall N/A) are excluded from the macro average.
- **Micro**: evidence items pooled over ALL questions first, then precision/recall/F1 computed once globally.
- Macro-F1 is the average of per-question F1 values, NOT the F1 of the average precision and recall — the two can legitimately differ, and both are reported to avoid ambiguity.

## Method comparison

| Method | macro_precision | macro_recall | macro_f1 | micro_precision | micro_recall | micro_f1 | reasoning_path_hit_rate | citation_validity |
|---|---|---|---|---|---|---|---|---|
| cypher_only_retrieval | 0.8333 | 0.7083 | 0.7619 | 1.0 | 0.7 | 0.8235 | 0.0 | - |
| vector_only_retrieval | 0.125 | 0.1389 | 0.1508 | 0.125 | 0.15 | 0.1364 | 0.0 | - |
| hybrid_graphrag_retrieval | 0.2413 | 0.7083 | 0.4101 | 0.2407 | 0.65 | 0.3514 | 0.6 | - |
| llm_only | - | - | - | - | - | - | - | - |
| vector_rag_llm | 0.125 | 0.1389 | 0.1508 | 0.125 | 0.15 | 0.1364 | 0.0 | 1.0 |
| cypher_llm | 0.8333 | 0.7083 | 0.7619 | 1.0 | 0.7 | 0.8235 | 0.0 | 1.0 |
| hybrid_graphrag_llm | 0.2413 | 0.7083 | 0.4101 | 0.2407 | 0.65 | 0.3514 | 0.6 | 1.0 |

## Claim-level faithfulness (Phase 3C, heuristic)

| Method | cited_claim_rate | unknown_citation_rate | high_risk_claim_rate | abstention_claim_rate |
|---|---|---|---|---|
| cypher_only_retrieval | 0.0 | 0.0 | 0.0 | 0.0625 |
| vector_only_retrieval | 0.0 | 0.0 | 0.0 | 0.0 |
| hybrid_graphrag_retrieval | 0.0 | 0.0 | 0.0 | 0.0 |
| llm_only | 0.0 | 0.0 | 0.0 | 0.6667 |
| vector_rag_llm | 0.5 | 0.0 | 0.0 | 0.0 |
| cypher_llm | 0.3125 | 0.0 | 0.0 | 0.25 |
| hybrid_graphrag_llm | 0.6146 | 0.0 | 0.0 | 0.0833 |

## Abstention and confidence (RQ4)

| Method | abstention_rate | correct_abstention_rate | false_abstention_rate | over_answer_rate | answer_coverage_rate | mean_confidence | decisions |
|---|---|---|---|---|---|---|---|
| cypher_only_retrieval | 0.125 | 1.0 | 0.0 | 0.0 | 1.0 | - | - |
| vector_only_retrieval | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | - | - |
| hybrid_graphrag_retrieval | 0.25 | 0.0 | 0.2857 | 1.0 | 0.7143 | 0.7498 | a:6 p:0 i:2 |
| llm_only | 1.0 | 1.0 | 1.0 | 0.0 | 0.0 | - | - |
| vector_rag_llm | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | - | - |
| cypher_llm | 0.375 | 1.0 | 0.2857 | 0.0 | 0.7143 | - | - |
| hybrid_graphrag_llm | 0.25 | 0.0 | 0.2857 | 1.0 | 0.7143 | 0.7498 | a:6 p:0 i:2 |

## Modality-specific evidence quality (Phase 4B-0)

End-to-end precision/recall (above) can penalize a modality for evidence categories it cannot retrieve by design (e.g. vector-only retrieval has no access to graph entities). These metrics score each modality only against the evidence it is capable of returning.

| Method | vector_chunk_precision | vector_chunk_recall | graph_entity_precision | graph_entity_recall | reasoning_path_precision | reasoning_path_recall |
|---|---|---|---|---|---|---|
| cypher_only_retrieval | 0.0 | 0.0 | 0.8333 | 0.8333 | 0.0 | 0.0 |
| vector_only_retrieval | 0.125 | 0.75 | 0.0 | 0.0 | 0.0 | 0.0 |
| hybrid_graphrag_retrieval | 0.125 | 0.75 | 0.3551 | 0.6667 | 0.1131 | 0.6 |
| llm_only | - | - | - | - | - | - |
| vector_rag_llm | 0.125 | 0.75 | 0.0 | 0.0 | 0.0 | 0.0 |
| cypher_llm | 0.0 | 0.0 | 0.8333 | 0.8333 | 0.0 | 0.0 |
| hybrid_graphrag_llm | 0.125 | 0.75 | 0.3551 | 0.6667 | 0.1131 | 0.6 |

## Expected hallucination risk notes

- `llm_only` has no grounding; it defines the risk ceiling for RQ4.
- `vector_*` conditions retrieve rules but not instance facts.
- `hybrid_*` conditions now include calibrated abstention: low-confidence retrieval yields an explicit `insufficient_evidence` result instead of asserting weak evidence — the direct mechanism for hallucination control.

## Limitations of this automatic evaluation

- Keyword overlap is lexical, not semantic.
- Citation validity checks id bookkeeping, not claim support (claim-level faithfulness is Phase 3C).
- Confidence scoring is deterministic and hand-weighted; thresholds (config/settings.py) are calibrated on this single layout only.
- Mock-provider answers are templates; paper-facing numbers require real providers.

Grouped results: `full_evaluation_by_question_type.csv`, `full_evaluation_by_reasoning_type.csv`, `full_evaluation_by_capability.csv`, `full_evaluation_by_split.csv`. Threshold tuning must only use the `dev` split; `stress` and `diagnostic` results should be reported separately and treated as locked/held-out (diagnostic is a routing probe, not a generalization result — see the banner above).