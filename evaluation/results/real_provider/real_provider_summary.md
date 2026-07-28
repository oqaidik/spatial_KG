# Real-Provider Evaluation Summary (Phase 4B)

Provider: **anthropic**, model: **claude-haiku-4-5-20251001**
Run at 2026-07-28T18:23:52.124848+00:00, git commit `360747b3a7a333df88e3627a0c2b9bd182965de9`, benchmark hash `bb24ef8af00d3226`.
Questions evaluated: **5** (partial run of 80 total), covering **5** layouts.
Methods evaluated: llm_only, vector_rag_llm, cypher_llm, hybrid_graphrag_llm.

## RQ2/RQ3 — citation validity, evidence coverage, claim faithfulness

| Method | citation_validity | evidence_coverage | keyword_overlap | cited_claim_rate | unknown_citation_rate | high_risk_claim_rate | abstention_claim_rate |
|---|---|---|---|---|---|---|---|
| llm_only | - | - | 0.1143 | 0.0 | 0.0 | 0.0 | 0.2175 |
| vector_rag_llm | 1.0 | 0.8667 | 0.24 | 0.29 | 0.0 | 0.5933 | 0.1167 |
| cypher_llm | 1.0 | 1.0 | 0.1143 | 0.0667 | 0.0 | 0.1333 | 0.2567 |
| hybrid_graphrag_llm | 0.9714 | 0.731 | 0.3067 | 0.45 | 0.0333 | 0.4333 | 0.1833 |

## RQ4 — abstention behavior

| Method | abstention_rate | correct_abstention_rate | false_abstention_rate | over_answer_rate | answer_coverage_rate |
|---|---|---|---|---|---|
| llm_only | 0.8 | - | 0.8 | - | 0.2 |
| vector_rag_llm | 0.4 | - | 0.4 | - | 0.6 |
| cypher_llm | 0.8 | - | 0.8 | - | 0.2 |
| hybrid_graphrag_llm | 0.8 | - | 0.8 | - | 0.2 |

## Grouped by question type

See `real_provider_by_question_type.csv` for the full breakdown (20 method x question_type rows).

## Grouped by layout

See `real_provider_by_layout.csv` for the full breakdown (20 method x layout_id rows).

## Key qualitative findings

- Hybrid GraphRAG citation validity (0.9714) vs. vector-only (1.0): lower or equal. Citation validity is a bookkeeping check (cited ids exist), not evidence that graph grounding produced a better answer — see the claim-scope note below.
- **llm_only** abstained on 80% of questions in this run. Its low high-risk claim rate (0.0) is a likely SIDE EFFECT of abstaining rather than evidence of accurate, well-grounded answering — a method that never answers cannot have high-risk claims. Do not read a low high-risk rate next to a high abstention rate as "safer"; check `answer_coverage_rate` alongside it.
- **cypher_llm** abstained on 80% of questions in this run. Its low high-risk claim rate (0.1333) is a likely SIDE EFFECT of abstaining rather than evidence of accurate, well-grounded answering — a method that never answers cannot have high-risk claims. Do not read a low high-risk rate next to a high abstention rate as "safer"; check `answer_coverage_rate` alongside it.
- **hybrid_graphrag_llm** abstained on 80% of questions in this run. Its low high-risk claim rate (0.4333) is a likely SIDE EFFECT of abstaining rather than evidence of accurate, well-grounded answering — a method that never answers cannot have high-risk claims. Do not read a low high-risk rate next to a high abstention rate as "safer"; check `answer_coverage_rate` alongside it.

## Reading these numbers: four separate things, not one score

These metrics measure four different, non-substitutable things — collapsing them into a single "good/bad" read is how misleading conclusions happen:

1. **Answer coverage** (`answer_coverage_rate`, `abstention_rate`) — did the method attempt an answer at all on answerable questions? A method with low high-risk claim rate but HIGH abstention rate is **conservative**, not necessarily accurate — it may simply be refusing to answer.
2. **Citation compliance** (`citation_validity`, `unknown_citation_rate`) — bookkeeping only: do cited ids exist in the evidence map? This says nothing about whether the cited evidence actually supports the claim made next to it.
3. **Claim-risk heuristic** (`high_risk_claim_rate`, `cited_claim_rate`) — a deterministic surface heuristic (entity-term detection, citation presence) for hallucination RISK, not a hallucination rate. A method with HIGH answer coverage but HIGH high-risk rate is useful (it answers) but risky (its claims are under-cited) — that combination needs human review, not a pass/fail label.
4. **Actual correctness** — NOT measured by anything in this file. None of the above metrics verify that an answer is factually correct; that requires human review (`manual_review_template.csv`) or a validated LLM-as-judge step.

An ideal method would show: high answer coverage on answerable questions, high correct-abstention on unanswerable questions, low unknown-citation rate, and low high-risk claim rate — **simultaneously**. Optimizing any one of these in isolation (e.g. abstaining more to lower high-risk rate) makes the system worse, not better.

## Limitations

- Claim-level faithfulness metrics are deterministic surface heuristics (citation bookkeeping and entity-term detection) — **heuristic claim-risk checks, not semantic faithfulness**. They do not verify that a cited item supports a claim.
- Real-provider results reflect one model/provider snapshot at the timestamp above; provider updates can change results without code changes.
- Small `--limit` runs are for cost control and configuration verification only — treat aggregates from partial runs as preliminary evidence, not a final paper result.
- No claim in this file has been human-validated. Use `evaluation/diagnose_real_provider_run.py` for a per-question failure-category breakdown and `manual_review_template.csv` to record human judgments before citing any number as a paper claim.

Full per-question outputs: `real_provider_results.json`. Run configuration: `run_metadata.json`. Per-question diagnostics: `real_provider_diagnostics.md`.