# evaluation

Compliance-QA benchmark and evaluation harness (see [docs/evaluation_plan.md](../docs/evaluation_plan.md)).

- `benchmark_questions.json` — seed set of 5 questions over the sample graph; will grow to 50–100 with gold graph evidence.
- `evaluate_retrieval.py` — Phase 3 harness comparing vector-only, Cypher-only, and hybrid GraphRAG (RQ2–RQ4).
