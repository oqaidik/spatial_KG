# Cypher-Only Retrieval Baseline (Phase 2A)

## Why this baseline matters

The Cypher-only baseline answers compliance questions **purely from explicit graph facts** — no LLM, no embeddings. It matters for three reasons:

1. **Upper bound on factual grounding.** Every answer is derived from a deterministic graph traversal, so evidence is exact and hallucination is impossible by construction. This is the reference point for the RQ4 faithfulness analysis.
2. **Fair comparison condition.** RQ3 compares vector-only, Cypher-only, and hybrid GraphRAG. A clean symbolic baseline isolates what graph structure alone contributes, separate from what LLM reasoning contributes.
3. **Auditable evidence format.** The structured output (`answer`, `evidence` nodes, `cypher_used`) defines the evidence-citation contract that later GraphRAG answers must also satisfy.

## What it can answer

All 5 seed benchmark questions (`evaluation/benchmark_questions.json`):

| Question | Mechanism |
|---|---|
| Why is the sample layout invalid? | `(:Room)-[:VIOLATES]->(:Requirement)` traversal + explanation template |
| Which room violates the minimum area requirement? | Same traversal, room projection |
| Is the kitchen adjacent to the living room? | Undirected `ADJACENT_TO` match |
| Which requirement is violated by the bedroom? | Violation lookup anchored on the bedroom |
| What graph evidence supports the violation? | Full path room → requirement → regulation clause |

Run it with `python evaluation/run_cypher_baseline.py`, or via the API (`POST /graph/ask`).

## Limitations

- **Rule-based question routing**: questions are matched by keywords to fixed Cypher templates. Paraphrases, unseen question types, and open-ended questions fail.
- **No natural-language grounding**: it cannot use regulation *text*, only requirements already formalized as graph nodes.
- **Templated answers**: fluent, context-sensitive explanations require an LLM.
- **Closed-world**: it only knows what the KG contains; missing facts silently produce "no result".

## Why GraphRAG comes next

Hybrid GraphRAG (Phase 2B) keeps the exact graph facts from this baseline but adds (a) vector retrieval over `DocumentChunk` regulation text, (b) LLM-based question understanding replacing keyword routing, and (c) LLM answer generation that must cite the same evidence structure. The hypothesis (RQ2) is that this improves coverage and fluency **without** sacrificing the groundedness this baseline guarantees.

## Role in the paper

This baseline appears in the experiments section as the *symbolic retrieval* condition. Its per-question structured results (`evaluation/results/cypher_baseline_results.json`) are directly comparable, question-by-question, with the vector-only and hybrid conditions, and its evidence paths serve as gold evidence for scoring the other conditions' citations.
