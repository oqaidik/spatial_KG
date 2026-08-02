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
- **RQ4** (hallucination risk / faithfulness auditability): the fused output is exactly the grounding context a Phase 2D LLM receives; because every claim in it is a graph fact or a cited chunk, answer claims can in principle be checked against it mechanically. This is an auditability property of the pipeline design, not yet a measured hallucination-reduction result — see "Scientific status" below.

## Role in the future paper

This is the **proposed method's retrieval layer**. The paper's method section will present the four-step pipeline; the experiments will compare it (with and without LLM generation on top) against the vector-only and Cypher-only conditions. Keeping Phase 2C deterministic means the retrieval contribution is measurable independently of any LLM.

## Confidence scoring and calibrated abstention (Phase 3B)

Each retrieval trace is scored with a deterministic confidence combining four components: best vector-chunk similarity, presence of graph evidence, presence of reasoning paths, and question-entity anchoring. Below the abstention threshold the pipeline returns `answer_type: "insufficient_evidence"` with an honest refusal — retrieved chunks stay in the output for analysis but are explicitly not asserted as evidence, and the downstream LLM is instructed not to answer. This directly addresses the naive-RAG failure mode of always producing top-k results regardless of relevance, and is the mechanism behind the RQ4 hallucination-control claims. Thresholds are configured in `config/settings.py`.

## Current limitations (before LLM integration)

- Entity anchoring is keyword-based; paraphrases outside the keyword list are missed. The benchmark's `stress` split (Phase 4B-0, `evaluation/benchmark_questions.json`) now includes paraphrase and adversarial-vocabulary questions specifically to surface this — the routing keyword lists (`ROOM_KEYWORDS`, `TOPIC_KEYWORDS` in `retrieval/hybrid_graphrag.py`) are NOT tuned against stress/test wording, so stress-split results are the honest measure of this weakness.

**TODO — entity linking for functional synonyms (Phase 4B-2, not implemented):** the real-provider smoke test's Q070 ("Does the private sleeping area satisfy the encoded spatial rules?") showed `ROOM_KEYWORDS` has no entry for "private sleeping area", so it never anchors to the Bedroom room. Future work should map functional synonyms to canonical room types — e.g. "private sleeping area" / "sleeping room" → bedroom, "cooking space" / "cooking area" → kitchen, "main day zone" → living/dining, "wet room" → bathroom/plumbing/wet zone, "entry zone" → entrance/circulation. **This must be developed and validated against `dev`/`stress` examples only.** Do not hardcode a fix keyed to Q070 or any other locked `test`-split question — that would be tuning on the evaluation set, exactly the leakage Phase 4B-1 fixed for thresholds.
- Answers are deterministic templates — correct but not fluent, and limited to violation/adjacency phrasings.
- Expansion depth is one hop from anchors; deeper multi-hop questions need parameterized expansion.
- No reranking of evidence; every anchored path is returned (GNN reranking planned in Phase 4).

## Causal violation evidence (Phase 4B-2)

The real-provider smoke test's Q073 showed a deeper evidence-modeling gap than routing: even when retrieval correctly found the gold `Room -[:VIOLATES]-> Requirement -[:SUPPORTED_BY]-> RegulationClause` path, `hybrid_graphrag_llm` refused to treat it as sufficient, saying the violation "isn't justified" without a causal spatial fact backing it (e.g. *why* the bedroom violates privacy, not just *that* it does). The direct `VIOLATES` edge asserts a conclusion without the fact that produced it.

The graph model now ADDITIVELY carries that causal fact for each controlled violation via a `Violation` node (`kg_builder/layout_dataset.py`):

```
Room -[:HAS_VIOLATION]-> Violation -[:VIOLATES]-> Requirement -[:SUPPORTED_BY]-> RegulationClause
Violation -[:SUPPORTED_BY_FACT]-> Room   (the room carrying the causal spatial/property fact)
```

`Violation` properties: `type`, `explanation`, `observed_value`, `expected_value`. The causal fact is, per violation type: bedroom-area/door-width — the violating room itself (an existing property, `area_m2`/`door_width_m`); bedroom-privacy — the entrance room it's improperly adjacent to (a real `ADJACENT_TO` edge already in the graph); kitchen-adjacency/wet-room-grouping — the room it should be adjacent to but isn't (the missing edge itself can't be cited, so the explanation text states the absence and the fact edge points at the relevant room for context).

This is additive: the original direct `Room -[:VIOLATES]-> Requirement` edge is unchanged, so every existing benchmark gold reasoning path (Phase 2-4A) is still valid. `retrieval/cypher_retrieval.py` and `retrieval/hybrid_graphrag.py` now also retrieve the `Violation` node and causal fact when present, surfacing them as extra graph evidence and reasoning paths (`causal_violation_evidence`, `violation_causal_fact`) that reach the LLM prompt. Whether this actually resolves the Q073-style refusal requires a real-provider re-run — it has not been claimed to fix it, only to supply the evidence that was missing.

The prompt's grounding rules (`llm/prompt_templates.py`) were also tightened after the smoke test found `hybrid_graphrag_llm` citing `[V5]` when only `[V1]`-`[V3]` were offered: *"Use only the citation IDs explicitly listed in the evidence block below. Never invent, renumber, or extrapolate a citation ID."*

## Hybrid contribution ablation (Phase 4B-0/4B-1) — current finding is NOT "hybrid wins"

The claim that fusing vector retrieval and graph expansion beats either channel alone was previously untested — `evaluation/run_hybrid_ablation.py` isolates the contribution of vector retrieval, MENTIONS-based anchoring, graph expansion, and the violation-topic fallback by disabling each individually and re-scoring retrieval quality over the dev split. See `evaluation/results/hybrid_ablation_summary.md` after running it.

**The result, stated honestly:** on the current synthetic benchmark, `full_hybrid` is NOT the strongest variant. `vector_disabled` and `mentions_disabled` both score higher evidence-F1 and micro-F1 than `full_hybrid`; `graph_disabled` collapses evidence-F1 and reasoning-path hit rate to near zero. In other words: **the graph expansion component is the strongest contributor and is essentially load-bearing; the current vector-retrieval/MENTIONS-anchoring component adds textual regulation context but currently drags down entity-level evidence precision/recall rather than improving it.**

The scientifically accurate claim for this project right now is therefore:

> "Hybrid GraphRAG provides auditable text-plus-graph evidence, but current ablation shows that the vector-anchoring component needs improvement before fusion outperforms the graph-only pipeline on entity-level evidence quality."

NOT "Hybrid GraphRAG outperforms baselines" — that claim is not supported by the current ablation and must not be made until the vector/MENTIONS anchoring is improved (or the ablation is rerun after such a fix) and shows a genuine additive contribution.

## Entity linking (Phase 4C)

`retrieval/entity_linking.py` adds a small, fully deterministic, offline
phrase-family linker: functional/paraphrased AEC wording ("sleeping area",
"cooking space", "main day zone", "wet room", "entry zone", "passageway",
...) is regex-matched to a canonical room-type vocabulary (bedroom,
kitchen, living, dining, bathroom, entrance, circulation, door, window,
storage, habitable_room), plus canonical requirement topics and spatial
relations. It returns a structured `EntityLinkResult` (detected room
types/topics/relations, normalized graph room names, per-match source
phrase, a confidence score) — no ML, no LLM call. `retrieval/hybrid_graphrag.anchor_entities`
and `retrieval/cypher_retrieval._room_in_question` both now fall back to
it when literal keyword matching finds nothing, so it is additive: exact
keyword matching still works exactly as before.

This is a **limited, rule-based linker**, not a general NLU component: it
only recognizes the phrase families encoded in `retrieval/entity_linking.py`
and will miss wording outside them. It was developed and validated in
`tests/test_entity_linking.py` using dev/stress-style paraphrases only —
never against the locked `test` split's exact wording — and does not
special-case any individual benchmark question id.

## Valid-layout compliance verification (Phase 4C)

`retrieval/cypher_retrieval.check_room_compliance` answers "does room type
X satisfy requirement Y" questions with **positive evidence**, not silence:
it retrieves the room's observed value(s), the requirement(s) applicable to
its type, and explicit confirmation of whether a `VIOLATES`/`HAS_VIOLATION`
edge exists for that room/requirement pair. It only asserts "passes" when
both the observed value and a numeric threshold are available in the
retrieved evidence; otherwise it reports exactly what fact is missing
rather than assuming compliance from the mere absence of a violation edge.

## Scientific status (read before citing results)

- All current results come from **6 synthetic, hand-authored layouts**, not IFC-derived real buildings. Generalization to real floor plans is untested.
- Deterministic (mock-provider) results verify the retrieval/fusion pipeline works; they are **not** evidence about LLM answer quality or hallucination rates. Real-provider runs are required for any RQ2/RQ4 claim, and even then only against a genuine held-out `test` split (`docs/real_provider_experiments.md`) — **`test` is currently empty (Phase 4D)**, see below.
- Threshold tuning uses only the `dev` benchmark split. `stress` (run with `--split stress`) is a robustness probe reported separately. The Q069-Q080 questions previously run as `--split test` and reported as headline results are now `--split diagnostic` (Phase 4D) — they were authored to stress-test entity-linking/causal routing, not sampled as a clean held-out set, and citing them as a generalization result was itself a bug (see `docs/evaluation_framework.md`, "Benchmark splits"). There is currently no split that should be reported as a headline generalization result; `diagnostic` is for tracking routing-coverage regressions only.
- "Auditable evidence" (every claim traceable to a graph fact or cited chunk) is a property of the pipeline's design, not a measured hallucination-reduction rate — do not describe this project's citations as providing "low-hallucination" or "semantically faithful" answers; they provide **citation compliance** and **heuristic claim-risk checks** only (`evaluation/claim_faithfulness.py`), which is a lower bound, not a proof.
