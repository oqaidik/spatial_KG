# Full Evaluation Summary (Phase 3B)

Benchmark: **68 questions** across 10 categories, including 3 deliberately unanswerable (insufficient-evidence) probes.

LLM provider: mock (deterministic) unless LLM_PROVIDER is set.

## Macro vs. micro metrics

- **Macro**: metric computed per question, then averaged over questions where it applies. 'Applies' follows an explicit empty-gold/empty-retrieval policy (Phase 4B-0, see `evaluation/retrieval_metrics.py`): gold nonempty + retrieval empty scores 0.0 and IS included (a real miss); only the vacuous case (gold empty AND retrieval empty) and the over-answer case (gold empty, retrieval nonempty, recall N/A) are excluded from the macro average.
- **Micro**: evidence items pooled over ALL questions first, then precision/recall/F1 computed once globally.
- Macro-F1 is the average of per-question F1 values, NOT the F1 of the average precision and recall — the two can legitimately differ, and both are reported to avoid ambiguity.

## Method comparison

| Method | macro_precision | macro_recall | macro_f1 | micro_precision | micro_recall | micro_f1 | reasoning_path_hit_rate | citation_validity |
|---|---|---|---|---|---|---|---|---|
| cypher_only_retrieval | 0.4831 | 0.4209 | 0.4467 | 0.9146 | 0.4286 | 0.5837 | 0.0 | - |
| vector_only_retrieval | 0.152 | 0.2218 | 0.1831 | 0.152 | 0.1771 | 0.1636 | 0.0 | - |
| hybrid_graphrag_retrieval | 0.2676 | 0.9328 | 0.4376 | 0.2556 | 0.9086 | 0.399 | 0.7317 | - |
| llm_only | - | - | - | - | - | - | - | - |
| vector_rag_llm | 0.152 | 0.2218 | 0.1831 | 0.152 | 0.1771 | 0.1636 | 0.0 | 1.0 |
| cypher_llm | 0.4831 | 0.4209 | 0.4467 | 0.9146 | 0.4286 | 0.5837 | 0.0 | 1.0 |
| hybrid_graphrag_llm | 0.2676 | 0.9328 | 0.4376 | 0.2556 | 0.9086 | 0.399 | 0.7317 | 1.0 |

## Claim-level faithfulness (Phase 3C, heuristic)

| Method | cited_claim_rate | unknown_citation_rate | high_risk_claim_rate | abstention_claim_rate |
|---|---|---|---|---|
| cypher_only_retrieval | 0.0 | 0.0 | 0.0 | 0.2426 |
| vector_only_retrieval | 0.0 | 0.0 | 0.0 | 0.0 |
| hybrid_graphrag_retrieval | 0.0 | 0.0 | 0.0 | 0.0 |
| llm_only | 0.0 | 0.0 | 0.0 | 0.6667 |
| vector_rag_llm | 0.5 | 0.0 | 0.0 | 0.0 |
| cypher_llm | 0.2279 | 0.0 | 0.0 | 0.3628 |
| hybrid_graphrag_llm | 0.7059 | 0.0 | 0.0 | 0.0343 |

## Abstention and confidence (RQ4)

| Method | abstention_rate | correct_abstention_rate | false_abstention_rate | over_answer_rate | answer_coverage_rate | mean_confidence | decisions |
|---|---|---|---|---|---|---|---|
| cypher_only_retrieval | 0.4853 | 1.0 | 0.4262 | 0.0 | 0.5738 | - | - |
| vector_only_retrieval | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | - | - |
| hybrid_graphrag_retrieval | 0.1029 | 0.4286 | 0.0656 | 0.5714 | 0.9344 | 0.8994 | a:61 p:0 i:7 |
| llm_only | 1.0 | 1.0 | 1.0 | 0.0 | 0.0 | - | - |
| vector_rag_llm | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | - | - |
| cypher_llm | 0.5441 | 1.0 | 0.4918 | 0.0 | 0.5082 | - | - |
| hybrid_graphrag_llm | 0.1029 | 0.4286 | 0.0656 | 0.5714 | 0.9344 | 0.8994 | a:61 p:0 i:7 |

## Modality-specific evidence quality (Phase 4B-0)

End-to-end precision/recall (above) can penalize a modality for evidence categories it cannot retrieve by design (e.g. vector-only retrieval has no access to graph entities). These metrics score each modality only against the evidence it is capable of returning.

| Method | vector_chunk_precision | vector_chunk_recall | graph_entity_precision | graph_entity_recall | reasoning_path_precision | reasoning_path_recall |
|---|---|---|---|---|---|---|
| cypher_only_retrieval | 0.0 | 0.0 | 0.5278 | 0.5525 | 0.0 | 0.0 |
| vector_only_retrieval | 0.152 | 0.8378 | 0.0 | 0.0 | 0.0 | 0.0 |
| hybrid_graphrag_retrieval | 0.152 | 0.8378 | 0.3825 | 0.9481 | 0.278 | 0.7317 |
| llm_only | - | - | - | - | - | - |
| vector_rag_llm | 0.152 | 0.8378 | 0.0 | 0.0 | 0.0 | 0.0 |
| cypher_llm | 0.0 | 0.0 | 0.5278 | 0.5525 | 0.0 | 0.0 |
| hybrid_graphrag_llm | 0.152 | 0.8378 | 0.3825 | 0.9481 | 0.278 | 0.7317 |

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