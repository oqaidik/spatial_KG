# Full Evaluation Summary (Phase 3B)

Benchmark: **30 questions** across 10 categories, including 3 deliberately unanswerable (insufficient-evidence) probes.

LLM provider: mock (deterministic) unless LLM_PROVIDER is set.

## Macro vs. micro metrics

- **Macro**: metric computed per question, then averaged over questions where it applies (questions without gold/retrieved items are excluded).
- **Micro**: evidence items pooled over ALL questions first, then precision/recall/F1 computed once globally.
- Macro-F1 is the average of per-question F1 values, NOT the F1 of the average precision and recall — the two can legitimately differ, and both are reported to avoid ambiguity.

## Method comparison

| Method | macro_precision | macro_recall | macro_f1 | micro_precision | micro_recall | micro_f1 | reasoning_path_hit_rate | citation_validity |
|---|---|---|---|---|---|---|---|---|
| cypher_only_retrieval | 0.7121 | 0.2247 | 0.6108 | 0.7407 | 0.2439 | 0.367 | 0.0 | - |
| vector_only_retrieval | 0.2 | 0.287 | 0.2344 | 0.2 | 0.2195 | 0.2093 | 0.0 | - |
| hybrid_graphrag_retrieval | 0.333 | 0.9611 | 0.5184 | 0.3348 | 0.939 | 0.4936 | 0.7778 | - |
| llm_only | - | - | - | - | - | - | - | - |
| vector_rag_llm | 0.2 | 0.287 | 0.2344 | 0.2 | 0.2195 | 0.2093 | 0.0 | 1.0 |
| cypher_llm | 0.7121 | 0.2247 | 0.6108 | 0.7407 | 0.2439 | 0.367 | 0.0 | 1.0 |
| hybrid_graphrag_llm | 0.333 | 0.9611 | 0.5184 | 0.3348 | 0.939 | 0.4936 | 0.7778 | 1.0 |

## Claim-level faithfulness (Phase 3C, heuristic)

| Method | cited_claim_rate | unknown_citation_rate | high_risk_claim_rate | abstention_claim_rate |
|---|---|---|---|---|
| cypher_only_retrieval | 0.0 | 0.0 | 0.0 | 0.3167 |
| vector_only_retrieval | 0.0 | 0.0 | 0.0 | 0.0 |
| hybrid_graphrag_retrieval | 0.0 | 0.0 | 0.0 | 0.0 |
| llm_only | 0.0 | 0.0 | 0.0 | 0.6667 |
| vector_rag_llm | 0.5 | 0.0 | 0.0 | 0.0 |
| cypher_llm | 0.1833 | 0.0 | 0.0 | 0.4222 |
| hybrid_graphrag_llm | 0.7278 | 0.0 | 0.0 | 0.0111 |

## Abstention and confidence (RQ4)

| Method | abstention_rate | correct_abstention_rate | false_abstention_rate | over_answer_rate | answer_coverage_rate | mean_confidence | decisions |
|---|---|---|---|---|---|---|---|
| cypher_only_retrieval | 0.6333 | 1.0 | 0.5926 | 0.0 | 0.4074 | - | - |
| vector_only_retrieval | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | - | - |
| hybrid_graphrag_retrieval | 0.0333 | 0.3333 | 0.0 | 0.6667 | 1.0 | 0.9388 | a:28 p:1 i:1 |
| llm_only | 1.0 | 1.0 | 1.0 | 0.0 | 0.0 | - | - |
| vector_rag_llm | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | - | - |
| cypher_llm | 0.6333 | 1.0 | 0.5926 | 0.0 | 0.4074 | - | - |
| hybrid_graphrag_llm | 0.0333 | 0.3333 | 0.0 | 0.6667 | 1.0 | 0.9388 | a:28 p:1 i:1 |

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