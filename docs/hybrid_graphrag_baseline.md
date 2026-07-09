# Hybrid GraphRAG Retrieval (Phase 2C)

## What "Hybrid GraphRAG" means here

The proposed method fuses two complementary retrieval channels over one Neo4j store:

1. **Vector channel** — top-k `DocumentChunk` regulation clauses by embedding similarity (what the *rules say*).
2. **Graph channel** — Cypher expansion over the spatial KG (what the *design actually is*): rooms, areas, adjacency, connectivity, violations, and their supporting clauses.

Pipeline: **(A) vector retrieval → (B) entity anchoring → (C) graph expansion → (D) evidence fusion.** Anchoring links retrieved chunks to `Requirement` nodes via `MENTIONS` edges and links question keywords to `Room` nodes; expansion follows `VIOLATES`, `SUPPORTED_BY`, `ADJACENT_TO`, and `CONNECTED_TO` from those anchors. The output is one structured object with vector context, deduplicated graph evidence, explicit reasoning paths, and every Cypher query used.

## Why neither single channel suffices

- **Vector-only** retrieves relevant *rules* but has no access to instance facts — it cannot know the bedroom is 7.5 m², so it cannot validate anything (see `docs/vector_rag_baseline.md`).
- **Cypher-only** verifies instance facts exactly but is keyword-routed and blind to regulation *text* — paraphrased questions and unformalized rules fail (see `docs/cypher_retrieval_baseline.md`).
- **Hybrid** uses text similarity to find *which rules matter*, then the graph to *check them against the actual layout*, and returns both as linked evidence: chunk → MENTIONS → requirement → VIOLATES ← room.

## Support for the research questions

- **RQ2** (GraphRAG vs. vector RAG): identical questions, identical corpus — the only difference is the graph channel, isolating its contribution.
- **RQ3** (retrieval-strategy comparison): all three conditions emit the same structured result format to `evaluation/results/`, enabling per-question, per-evidence comparison (`compare_baselines.py`).
- **RQ4** (hallucination reduction): the fused output is exactly the grounding context a Phase 2D LLM will receive; because every claim in it is a graph fact or a cited chunk, answer claims can be audited against it mechanically.

## Role in the future paper

This is the **proposed method's retrieval layer**. The paper's method section will present the four-step pipeline; the experiments will compare it (with and without LLM generation on top) against the vector-only and Cypher-only conditions. Keeping Phase 2C deterministic means the retrieval contribution is measurable independently of any LLM.

## Confidence scoring and calibrated abstention (Phase 3B)

Each retrieval trace is scored with a deterministic confidence combining four components: best vector-chunk similarity, presence of graph evidence, presence of reasoning paths, and question-entity anchoring. Below the abstention threshold the pipeline returns `answer_type: "insufficient_evidence"` with an honest refusal — retrieved chunks stay in the output for analysis but are explicitly not asserted as evidence, and the downstream LLM is instructed not to answer. This directly addresses the naive-RAG failure mode of always producing top-k results regardless of relevance, and is the mechanism behind the RQ4 hallucination-control claims. Thresholds are configured in `config/settings.py`.

## Current limitations (before LLM integration)

- Entity anchoring is keyword-based; paraphrases outside the keyword list are missed.
- Answers are deterministic templates — correct but not fluent, and limited to violation/adjacency phrasings.
- Expansion depth is one hop from anchors; deeper multi-hop questions need parameterized expansion.
- No reranking of evidence; every anchored path is returned (GNN reranking planned in Phase 4).
