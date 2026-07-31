# Full Evaluation Summary (Phase 3B)

Benchmark: **12 questions** across 10 categories, including 3 deliberately unanswerable (insufficient-evidence) probes.

LLM provider: mock (deterministic) unless LLM_PROVIDER is set.

**If this file covers all splits combined (default `run_full_evaluation.py` invocation), it is DESCRIPTIVE ONLY — dev, test, and stress questions are pooled together. Report `full_evaluation_test_summary.md` as the headline held-out result; `full_evaluation_dev_summary.md` is a tuning diagnostic, not a result; `full_evaluation_stress_summary.md` is reported separately as a robustness probe.**

## Macro vs. micro metrics

- **Macro**: metric computed per question, then averaged over questions where it applies. 'Applies' follows an explicit empty-gold/empty-retrieval policy (Phase 4B-0, see `evaluation/retrieval_metrics.py`): gold nonempty + retrieval empty scores 0.0 and IS included (a real miss); only the vacuous case (gold empty AND retrieval empty) and the over-answer case (gold empty, retrieval nonempty, recall N/A) are excluded from the macro average.
- **Micro**: evidence items pooled over ALL questions first, then precision/recall/F1 computed once globally.
- Macro-F1 is the average of per-question F1 values, NOT the F1 of the average precision and recall — the two can legitimately differ, and both are reported to avoid ambiguity.

## Method comparison

| Method | macro_precision | macro_recall | macro_f1 | micro_precision | micro_recall | micro_f1 | reasoning_path_hit_rate | citation_validity |
|---|---|---|---|---|---|---|---|---|
| cypher_only_retrieval | 0.2788 | 0.2348 | 0.2333 | 0.6667 | 0.2424 | 0.3556 | 0.0 | - |
| vector_only_retrieval | 0.1111 | 0.1136 | 0.1169 | 0.1111 | 0.1212 | 0.1159 | 0.0 | - |
| hybrid_graphrag_retrieval | 0.1821 | 0.6364 | 0.2995 | 0.25 | 0.6061 | 0.354 | 0.25 | - |
| llm_only | - | - | - | - | - | - | - | - |
| vector_rag_llm | 0.1111 | 0.1136 | 0.1169 | 0.1111 | 0.1212 | 0.1159 | 0.0 | 1.0 |
| cypher_llm | 0.2788 | 0.2348 | 0.2333 | 0.6667 | 0.2424 | 0.3556 | 0.0 | 1.0 |
| hybrid_graphrag_llm | 0.1821 | 0.6364 | 0.2995 | 0.25 | 0.6061 | 0.354 | 0.25 | 1.0 |

## Claim-level faithfulness (Phase 3C, heuristic)

| Method | cited_claim_rate | unknown_citation_rate | high_risk_claim_rate | abstention_claim_rate |
|---|---|---|---|---|
| cypher_only_retrieval | 0.0 | 0.0 | 0.0 | 0.2917 |
| vector_only_retrieval | 0.0 | 0.0 | 0.0 | 0.0 |
| hybrid_graphrag_retrieval | 0.0 | 0.0 | 0.0 | 0.0 |
| llm_only | 0.0 | 0.0 | 0.0 | 0.6667 |
| vector_rag_llm | 0.5 | 0.0 | 0.0 | 0.0 |
| cypher_llm | 0.1667 | 0.0 | 0.0 | 0.4445 |
| hybrid_graphrag_llm | 0.5764 | 0.0 | 0.0 | 0.1389 |

## Abstention and confidence (RQ4)

| Method | abstention_rate | correct_abstention_rate | false_abstention_rate | over_answer_rate | answer_coverage_rate | mean_confidence | decisions |
|---|---|---|---|---|---|---|---|
| cypher_only_retrieval | 0.5833 | - | 0.5833 | - | 0.4167 | - | - |
| vector_only_retrieval | 0.0 | - | 0.0 | - | 1.0 | - | - |
| hybrid_graphrag_retrieval | 0.4167 | - | 0.4167 | - | 0.5833 | 0.6781 | a:7 p:0 i:5 |
| llm_only | 1.0 | - | 1.0 | - | 0.0 | - | - |
| vector_rag_llm | 0.0 | - | 0.0 | - | 1.0 | - | - |
| cypher_llm | 0.6667 | - | 0.6667 | - | 0.3333 | - | - |
| hybrid_graphrag_llm | 0.4167 | - | 0.4167 | - | 0.5833 | 0.6781 | a:7 p:0 i:5 |

## Modality-specific evidence quality (Phase 4B-0)

End-to-end precision/recall (above) can penalize a modality for evidence categories it cannot retrieve by design (e.g. vector-only retrieval has no access to graph entities). These metrics score each modality only against the evidence it is capable of returning.

| Method | vector_chunk_precision | vector_chunk_recall | graph_entity_precision | graph_entity_recall | reasoning_path_precision | reasoning_path_recall |
|---|---|---|---|---|---|---|
| cypher_only_retrieval | 0.0 | 0.0 | 0.2788 | 0.303 | 0.0 | 0.0 |
| vector_only_retrieval | 0.1111 | 0.5714 | 0.0 | 0.0 | 0.0 | 0.0 |
| hybrid_graphrag_retrieval | 0.1111 | 0.5714 | 0.2485 | 0.6364 | 0.0433 | 0.25 |
| llm_only | - | - | - | - | - | - |
| vector_rag_llm | 0.1111 | 0.5714 | 0.0 | 0.0 | 0.0 | 0.0 |
| cypher_llm | 0.0 | 0.0 | 0.2788 | 0.303 | 0.0 | 0.0 |
| hybrid_graphrag_llm | 0.1111 | 0.5714 | 0.2485 | 0.6364 | 0.0433 | 0.25 |

## Expected hallucination risk notes

- `llm_only` has no grounding; it defines the risk ceiling for RQ4.
- `vector_*` conditions retrieve rules but not instance facts.
- `hybrid_*` conditions now include calibrated abstention: low-confidence retrieval yields an explicit `insufficient_evidence` result instead of asserting weak evidence — the direct mechanism for hallucination control.

## Limitations of this automatic evaluation

- Keyword overlap is lexical, not semantic.
- Citation validity checks id bookkeeping, not claim support (claim-level faithfulness is Phase 3C).
- Confidence scoring is deterministic and hand-weighted; thresholds (config/settings.py) are calibrated on this single layout only.
- Mock-provider answers are templates; paper-facing numbers require real providers.

Grouped results: `full_evaluation_by_question_type.csv`, `full_evaluation_by_reasoning_type.csv`, `full_evaluation_by_capability.csv`, `full_evaluation_by_split.csv`. Threshold tuning must only use the `dev` split; `test` and `stress` results should be reported separately and treated as locked/held-out.