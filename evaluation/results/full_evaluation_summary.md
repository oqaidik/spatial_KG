# Full Evaluation Summary (Phase 3B)

Benchmark: **60 questions** across 10 categories, including 3 deliberately unanswerable (insufficient-evidence) probes.

LLM provider: mock (deterministic) unless LLM_PROVIDER is set.

## Macro vs. micro metrics

- **Macro**: metric computed per question, then averaged over questions where it applies (questions without gold/retrieved items are excluded).
- **Micro**: evidence items pooled over ALL questions first, then precision/recall/F1 computed once globally.
- Macro-F1 is the average of per-question F1 values, NOT the F1 of the average precision and recall — the two can legitimately differ, and both are reported to avoid ambiguity.

## Method comparison

| Method | macro_precision | macro_recall | macro_f1 | micro_precision | micro_recall | micro_f1 | reasoning_path_hit_rate | citation_validity |
|---|---|---|---|---|---|---|---|---|
| cypher_only_retrieval | 0.9138 | 0.4275 | 0.8448 | 0.9079 | 0.434 | 0.5872 | 0.0 | - |
| vector_only_retrieval | 0.1556 | 0.2269 | 0.1833 | 0.1556 | 0.1761 | 0.1652 | 0.0 | - |
| hybrid_graphrag_retrieval | 0.3188 | 0.9543 | 0.4986 | 0.3137 | 0.9371 | 0.47 | 0.7568 | - |
| llm_only | - | - | - | - | - | - | - | - |
| vector_rag_llm | 0.1556 | 0.2269 | 0.1833 | 0.1556 | 0.1761 | 0.1652 | 0.0 | 1.0 |
| cypher_llm | 0.9138 | 0.4275 | 0.8448 | 0.9079 | 0.434 | 0.5872 | 0.0 | 1.0 |
| hybrid_graphrag_llm | 0.3188 | 0.9543 | 0.4986 | 0.3137 | 0.9371 | 0.47 | 0.7568 | 1.0 |

## Claim-level faithfulness (Phase 3C, heuristic)

| Method | cited_claim_rate | unknown_citation_rate | high_risk_claim_rate | abstention_claim_rate |
|---|---|---|---|---|
| cypher_only_retrieval | 0.0 | 0.0 | 0.0 | 0.2333 |
| vector_only_retrieval | 0.0 | 0.0 | 0.0 | 0.0 |
| hybrid_graphrag_retrieval | 0.0 | 0.0 | 0.0 | 0.0 |
| llm_only | 0.0 | 0.0 | 0.0 | 0.6667 |
| vector_rag_llm | 0.5 | 0.0 | 0.0 | 0.0 |
| cypher_llm | 0.2417 | 0.0 | 0.0 | 0.3445 |
| hybrid_graphrag_llm | 0.7194 | 0.0 | 0.0 | 0.0167 |

## Abstention and confidence (RQ4)

| Method | abstention_rate | correct_abstention_rate | false_abstention_rate | over_answer_rate | answer_coverage_rate | mean_confidence | decisions |
|---|---|---|---|---|---|---|---|
| cypher_only_retrieval | 0.4667 | 1.0 | 0.4182 | 0.0 | 0.5818 | - | - |
| vector_only_retrieval | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | - | - |
| hybrid_graphrag_retrieval | 0.05 | 0.4 | 0.0182 | 0.6 | 0.9818 | 0.9127 | a:55 p:2 i:3 |
| llm_only | 1.0 | 1.0 | 1.0 | 0.0 | 0.0 | - | - |
| vector_rag_llm | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | - | - |
| cypher_llm | 0.5167 | 1.0 | 0.4727 | 0.0 | 0.5273 | - | - |
| hybrid_graphrag_llm | 0.05 | 0.4 | 0.0182 | 0.6 | 0.9818 | 0.9127 | a:55 p:2 i:3 |

## Expected hallucination risk notes

- `llm_only` has no grounding; it defines the risk ceiling for RQ4.
- `vector_*` conditions retrieve rules but not instance facts.
- `hybrid_*` conditions now include calibrated abstention: low-confidence retrieval yields an explicit `insufficient_evidence` result instead of asserting weak evidence — the direct mechanism for hallucination control.

## Limitations of this automatic evaluation

- Keyword overlap is lexical, not semantic.
- Citation validity checks id bookkeeping, not claim support (claim-level faithfulness is Phase 3C).
- Confidence scoring is deterministic and hand-weighted; thresholds (config/settings.py) are calibrated on this single layout only.
- Mock-provider answers are templates; paper-facing numbers require real providers.

Grouped results: `full_evaluation_by_question_type.csv`, `full_evaluation_by_reasoning_type.csv`, `full_evaluation_by_capability.csv`.