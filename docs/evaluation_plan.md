# Evaluation Plan

## Benchmark

A compliance-QA benchmark over floor-plan graphs (`evaluation/benchmark_questions.json`, seeded with 5 questions). Each item will eventually carry:

- `question` — natural-language compliance question
- `expected_answer` — gold answer
- `gold_evidence` — the graph path(s) (nodes/relationships) that justify the answer
- `question_type` — factual / relational / multi-hop / explanatory

Target size: 50–100 questions across several layouts (valid and invalid), scaling with IFC ingestion.

## Conditions (RQ2, RQ3)

1. LLM only (no retrieval)
2. Vector-only RAG (regulation text chunks)
3. Cypher-only retrieval (graph facts)
4. Hybrid GraphRAG (vector + Cypher)

## Metrics

- **Answer accuracy** (exact / LLM-judged correctness)
- **Retrieval quality**: precision/recall of retrieved facts vs. gold evidence
- **Faithfulness / hallucination rate** (RQ4): fraction of answer claims supported by retrieved graph evidence
- **Explanation quality**: overlap of cited graph paths with gold evidence
- Latency and token cost as secondary metrics

## Protocol

- Fixed LLM and prompt template across conditions; retrieval strategy is the only variable.
- Multiple runs / seeds where sampling is involved; report mean ± std.
- Ablations: graph size, hop depth, with/without requirement thresholds in context.

## TODO

- Implement `evaluation/evaluate_retrieval.py` harness
- Define LLM-as-judge rubric and validate against human labels
- Add hallucination annotation guidelines
