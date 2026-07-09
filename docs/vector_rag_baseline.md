# Vector-Only RAG Baseline (Phase 2B)

## Why this baseline matters

Vector RAG is the **standard industry approach** to grounding LLMs, so it is the natural comparison condition for any claim that graph structure helps (RQ2/RQ3). It represents "what you get without a knowledge graph": regulation text chunked, embedded (`all-MiniLM-L6-v2`, 384-dim, cosine), indexed in Neo4j's vector index, and retrieved by semantic similarity to the question.

## What it answers well

- **Regulation lookup**: "What is the minimum bedroom area?" — the relevant clause text is exactly what similarity search retrieves.
- **Topic grounding**: questions phrased in natural language, with paraphrases and synonyms, still match the right clauses — something the keyword-routed Cypher baseline cannot do.
- **Open corpora**: it scales to many documents without schema design.

## What it cannot answer

- **Instance facts**: it retrieves *rules*, not the *actual layout*. It cannot know the bedroom is 7.5 m² — that fact lives in graph nodes, not text chunks.
- **Spatial reasoning**: adjacency, connectivity, and multi-hop queries ("which rooms on this floor violate anything?") have no textual counterpart to retrieve.
- **Verification**: it can surface the minimum-area clause but cannot *check* compliance, so any generated answer would have to guess — the hallucination risk RQ4 measures.

The implementation is deliberately honest about this: `answer_with_vector_context` returns retrieved clauses plus an explicit `limitations` list, and never claims to validate the layout.

## Expected failure mode on the benchmark

For "Which room violates the minimum area requirement?", vector retrieval returns the *minimum-area clause* — relevant text, but not the answer (Bedroom, 7.5 m²). The Cypher baseline answers this exactly. This asymmetry is the core empirical contrast of the paper.

## Comparison design

All baselines answer the same benchmark (`evaluation/benchmark_questions.json`) and write structured results to `evaluation/results/`:

| Condition | Retrieves | Script |
|---|---|---|
| Cypher-only | graph facts + evidence paths | `run_cypher_baseline.py` |
| Vector-only | regulation text chunks | `run_vector_baseline.py` |
| Hybrid GraphRAG (Phase 2C) | both, fused | TODO |

Phase 3 scoring will compute answer accuracy and retrieval precision/recall against gold evidence per condition.
