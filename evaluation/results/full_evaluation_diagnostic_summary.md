# Full Evaluation Summary (Phase 4D)

Benchmark: **12 questions** across 10 categories, including 3 deliberately unanswerable (insufficient-evidence) probes.

LLM provider: mock (deterministic) unless LLM_PROVIDER is set.

**DIAGNOSTIC SPLIT — NOT a headline held-out result (Phase 4D).** These are the Q069-Q080 functional/causal paraphrase questions (`test_paraphrase_of` in `evaluation/benchmark_questions.json`), kept specifically to probe router/entity-linking coverage gaps (e.g. "What compliance defect does this unit contain?"). They were originally mis-tagged `test` and reported as if they were the headline generalization result — they are not: they were authored to stress specific paraphrase families, not sampled as a clean held-out set. Use this report to track routing/coverage regressions only; do not cite it as a generalization result and do not tune thresholds against it.

## Macro vs. micro metrics

- **Macro**: metric computed per question, then averaged over questions where it applies. 'Applies' follows an explicit empty-gold/empty-retrieval policy (Phase 4B-0, see `evaluation/retrieval_metrics.py`): gold nonempty + retrieval empty scores 0.0 and IS included (a real miss); only the vacuous case (gold empty AND retrieval empty) and the over-answer case (gold empty, retrieval nonempty, recall N/A) are excluded from the macro average.
- **Micro**: evidence items pooled over ALL questions first, then precision/recall/F1 computed once globally.
- Macro-F1 is the average of per-question F1 values, NOT the F1 of the average precision and recall — the two can legitimately differ, and both are reported to avoid ambiguity.

## Method comparison

| Method | macro_precision | macro_recall | macro_f1 | micro_precision | micro_recall | micro_f1 | reasoning_path_hit_rate | citation_validity |
|---|---|---|---|---|---|---|---|---|
| cypher_only_retrieval | 0.7712 | 0.803 | 0.7794 | 0.7429 | 0.7879 | 0.7647 | 0.125 | - |
| vector_only_retrieval | 0.1111 | 0.1136 | 0.1169 | 0.1111 | 0.1212 | 0.1159 | 0.0 | - |
| hybrid_graphrag_retrieval | 0.2594 | 0.7955 | 0.4086 | 0.2989 | 0.7879 | 0.4333 | 0.5 | - |
| llm_only | - | - | - | - | - | - | - | - |
| vector_rag_llm | 0.1111 | 0.1136 | 0.1169 | 0.1111 | 0.1212 | 0.1159 | 0.0 | 1.0 |
| cypher_llm | 0.7712 | 0.803 | 0.7794 | 0.7429 | 0.7879 | 0.7647 | 0.125 | 1.0 |
| hybrid_graphrag_llm | 0.2594 | 0.7955 | 0.4086 | 0.2989 | 0.7879 | 0.4333 | 0.5 | 1.0 |

## Claim-level faithfulness (Phase 3C, heuristic)

| Method | cited_claim_rate | unknown_citation_rate | high_risk_claim_rate | abstention_claim_rate |
|---|---|---|---|---|
| cypher_only_retrieval | 0.0 | 0.0 | 0.0 | 0.0 |
| vector_only_retrieval | 0.0 | 0.0 | 0.0 | 0.0 |
| hybrid_graphrag_retrieval | 0.0 | 0.0 | 0.0 | 0.0 |
| llm_only | 0.0 | 0.0 | 0.0 | 0.6667 |
| vector_rag_llm | 0.5 | 0.0 | 0.0 | 0.0 |
| cypher_llm | 0.4583 | 0.0 | 0.0 | 0.0556 |
| hybrid_graphrag_llm | 0.6597 | 0.0 | 0.0 | 0.0555 |

## Abstention and confidence (RQ4)

| Method | abstention_rate | correct_abstention_rate | false_abstention_rate | over_answer_rate | answer_coverage_rate | mean_confidence | decisions |
|---|---|---|---|---|---|---|---|
| cypher_only_retrieval | 0.0 | - | 0.0 | - | 1.0 | - | - |
| vector_only_retrieval | 0.0 | - | 0.0 | - | 1.0 | - | - |
| hybrid_graphrag_retrieval | 0.1667 | - | 0.1667 | - | 0.8333 | 0.8114 | a:10 p:0 i:2 |
| llm_only | 1.0 | - | 1.0 | - | 0.0 | - | - |
| vector_rag_llm | 0.0 | - | 0.0 | - | 1.0 | - | - |
| cypher_llm | 0.0833 | - | 0.0833 | - | 0.9167 | - | - |
| hybrid_graphrag_llm | 0.1667 | - | 0.1667 | - | 0.8333 | 0.8114 | a:10 p:0 i:2 |

## Modality-specific evidence quality (Phase 4B-0)

End-to-end precision/recall (above) can penalize a modality for evidence categories it cannot retrieve by design (e.g. vector-only retrieval has no access to graph entities). These metrics score each modality only against the evidence it is capable of returning.

| Method | vector_chunk_precision | vector_chunk_recall | graph_entity_precision | graph_entity_recall | reasoning_path_precision | reasoning_path_recall |
|---|---|---|---|---|---|---|
| cypher_only_retrieval | 0.0 | 0.0 | 0.7712 | 1.0 | 0.0625 | 0.125 |
| vector_only_retrieval | 0.1111 | 0.5714 | 0.0 | 0.0 | 0.0 | 0.0 |
| hybrid_graphrag_retrieval | 0.1111 | 0.5714 | 0.4076 | 0.8182 | 0.1039 | 0.5 |
| llm_only | - | - | - | - | - | - |
| vector_rag_llm | 0.1111 | 0.5714 | 0.0 | 0.0 | 0.0 | 0.0 |
| cypher_llm | 0.0 | 0.0 | 0.7712 | 1.0 | 0.0625 | 0.125 |
| hybrid_graphrag_llm | 0.1111 | 0.5714 | 0.4076 | 0.8182 | 0.1039 | 0.5 |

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