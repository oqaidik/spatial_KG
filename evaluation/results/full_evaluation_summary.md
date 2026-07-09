# Full Evaluation Summary (Phase 3A)

Benchmark: **30 questions** across 10 categories (violation explanation, area checks, adjacency, requirement lookup, evidence tracing, graph neighborhoods, regulation context, hybrid text-vs-graph comparisons, insufficient-evidence probes, factual graph queries).

LLM provider: mock (deterministic) unless LLM_PROVIDER is set.

## Method comparison (averages over applicable questions)

| Method | evidence_precision | evidence_recall | evidence_f1 | reasoning_path_hit_rate | citation_validity | admits_insufficient_evidence_when_needed | keyword_overlap |
|---|---|---|---|---|---|---|---|
| cypher_only_retrieval | 0.7121 | 0.2247 | 0.6108 | 0.0 | - | 1.0 | 0.157 |
| vector_only_retrieval | 0.2 | 0.287 | 0.2344 | 0.0 | - | 0.0 | 0.0253 |
| hybrid_graphrag_retrieval | 0.3121 | 0.9611 | 0.497 | 0.7778 | - | 0.0 | 0.2976 |
| llm_only | - | - | - | - | - | 1.0 | 0.0536 |
| vector_rag_llm | 0.2 | 0.287 | 0.2344 | 0.0 | 1.0 | 0.0 | 0.0098 |
| cypher_llm | 0.7121 | 0.2247 | 0.6108 | 0.0 | 1.0 | 1.0 | 0.0389 |
| hybrid_graphrag_llm | 0.3121 | 0.9611 | 0.497 | 0.7778 | 1.0 | 0.0 | 0.0556 |

## Expected hallucination risk notes

- `llm_only` has no grounding: any design-specific claim is unverifiable;
  it defines the hallucination-risk ceiling for RQ4.
- `vector_*` conditions retrieve rules but not instance facts; fluent
  answers over rules invite guessing about the actual layout.
- `cypher_*` and `hybrid_*` conditions ground claims in verified graph
  facts; hybrid additionally cites regulation text, giving the lowest
  expected risk with full rule coverage.

## Limitations of this automatic evaluation

- Keyword overlap measures lexical, not semantic, similarity.
- Citation validity checks id bookkeeping, not whether the cited item
  actually supports the claim (claim-level faithfulness is Phase 3B).
- The default mock provider produces templated answers; all
  paper-facing numbers must come from real providers.
- Single sample layout; results must be replicated on multiple
  IFC-derived graphs (Phase 3B/4).