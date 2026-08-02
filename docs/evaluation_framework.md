# Quantitative Evaluation Framework (Phase 3A)

## Why evaluation is central

The project's motivating hypothesis is that **hybrid GraphRAG can improve compliance QA over vector-only and Cypher-only retrieval** (RQ2/RQ3) and that **graph grounding can reduce hallucination risk** (RQ4). These are empirical claims that must be demonstrated, not assumed — the benchmark, gold evidence, and metrics defined here are what turn the pipeline into a study. As of Phase 4B-1, the hybrid-contribution ablation (`docs/hybrid_graphrag_baseline.md`) shows the current implementation does NOT yet support the RQ2 claim: the graph channel is the actual driver of evidence quality, and vector/MENTIONS anchoring needs improvement before fusion beats graph-only. This framework becomes the paper's experimental-setup section once the underlying claims are actually supported by evidence.

## Benchmark design

`evaluation/benchmark_questions.json` contains **80 layout-aware questions across 10 categories** spanning **6 controlled layout candidates** (Phase 4A: 60 core `dev` questions; Phase 4B-0: +8 `stress` questions; Phase 4B-1: +12 questions intended as a held-out `test` split; Phase 4D: those 12 re-tagged `diagnostic` — see "Benchmark splits" below, `test` is currently empty pending a genuine held-out sample), deliberately balanced so that:

- some questions are answerable from **text alone** (`regulation_context` — e.g. minimum door width),
- some only from **graph facts** (`adjacency_check`, `graph_neighborhood`, `simple_factual_graph_query`),
- some require **hybrid reasoning** (`violation_explanation`, `comparison_vector_vs_graph` — rule text *and* verified layout facts),
- and some are **unanswerable** (`insufficient_evidence`) — probes for honest abstention, central to RQ4.

Each question carries `question_type`, `reasoning_type` (single_hop / multi_hop / text_lookup / unanswerable), a short gold answer, gold evidence, and an `expected_capabilities` profile used for per-category analysis.

## Gold evidence format

```json
"gold_evidence": {
  "rooms": ["R4"],
  "requirements": ["REQ1"],
  "regulation_clauses": ["CL1"],
  "document_chunks": ["CHUNK_01"],
  "reasoning_paths": [["Room:R4","VIOLATES","Requirement:REQ1","SUPPORTED_BY","RegulationClause:CL1"]]
}
```

Gold evidence is defined at the **entity level**, matching the graph schema, so retrieval quality can be scored exactly rather than by text similarity.

## Retrieval metrics (`evaluation/retrieval_metrics.py`)

Retrieved evidence from every method is normalized into the gold categories, then scored:

- **evidence_precision / recall / F1** over typed evidence items (rooms, requirements, clauses, chunks),
- per-category **hit rates** (room, requirement, clause, document-chunk, reasoning-path); a hit rate is `None` when a question has no gold items of that category and is excluded from averages,
- reasoning-path hits are order-insensitive to accommodate symmetric relations (`ADJACENT_TO`).

## Answer / faithfulness metrics (`evaluation/answer_metrics.py`)

- **citation_validity** — fraction of cited ids that exist in the citation map,
- **has_required_citations / evidence_coverage** — does the answer cite, and how much of the offered evidence,
- **admits_insufficient_evidence_when_needed** — abstention on unanswerable questions,
- **keyword_overlap** — token overlap with the gold short answer (lexical proxy only),
- **unsupported/unknown citation counts** — hallucinated evidence references.

## Macro vs. micro metrics (Phase 3B)

Both aggregations are reported, because they answer different questions:

- **Macro** metrics compute precision/recall/F1 **per question**, then average over the questions where the metric applies (a question with no gold items has undefined recall and is excluded — explicitly, not silently).
- **Micro** metrics **pool all evidence items across questions** (total true positives, total retrieved, total gold) and compute P/R/F1 once globally, weighting questions by how much evidence they carry.

**Why F1 can look "inconsistent":** macro-F1 is the *average of per-question F1 values*, not the F1 of the average precision and average recall. Because F1 is a non-linear (harmonic-mean) function, `mean(F1_i) ≠ F1(mean(P), mean(R))` in general, and the sets of questions where P and R are defined can also differ. Reporting macro and micro side by side removes the ambiguity.

## Retrieval confidence and calibrated abstention (Phase 3B)

Hybrid GraphRAG now scores each retrieval trace with a deterministic confidence in [0,1], from four weighted components: best vector-chunk similarity (relative to `VECTOR_SCORE_THRESHOLD`), presence of graph evidence, presence of a reasoning path, and question-entity anchoring strength. The decision is:

- `answer` — score ≥ `HYBRID_CONFIDENCE_THRESHOLD` (default 0.60)
- `partial_answer` — score ≥ `HYBRID_PARTIAL_THRESHOLD` (0.35), or a strongly relevant text chunk exists (covers text-only regulation questions with no graph anchor)
- `insufficient_evidence` — otherwise: the system **abstains**, returning an explicit insufficiency answer while keeping retrieved chunks for analysis.

Thresholds live in `config/settings.py` (env-overridable); abstention can be disabled with `ENABLE_HYBRID_ABSTENTION=false` for ablations.

**Why abstention matters for RQ4:** hallucination in RAG systems is usually *over-answering* — fluently asserting facts the evidence does not contain. A calibrated refusal converts those cases into measurable, honest abstentions. The abstention metrics (`evaluation/abstention_metrics.py`) quantify the trade-off: `correct_abstention_rate` (abstaining on the unanswerable probes) vs. `false_abstention_rate` (wrongly refusing answerable questions), plus `over_answer_rate` and `answer_coverage_rate`.

## Empty-gold / empty-retrieval policy (Phase 4B-0 audit fix)

An independent audit found that macro-F1 was inflated: when gold evidence was nonempty but retrieval returned nothing, precision/recall/F1 became `None` and were silently **excluded** from the macro average instead of scoring as a failure. The explicit policy now applied everywhere (`evaluation/retrieval_metrics.py`):

| gold | retrieved | precision | recall | f1 | in macro average? |
|---|---|---|---|---|---|
| nonempty | empty | 0.0 | 0.0 | 0.0 | **yes** — a genuine miss |
| empty | empty | None | None | None | no — vacuous, nothing was expected or returned |
| empty | nonempty | 0.0 | None (N/A) | None | precision counted; recall/F1 excluded — this is an **over-answer**, judged by `over_answer_rate` (abstention metrics), not by recall |
| nonempty | nonempty | standard | standard | standard | yes |

Each retrieval-metrics result carries an `evidence_case` label (`normal` / `miss_no_retrieval` / `vacuous_no_gold_no_retrieval` / `over_answer_no_gold`) so this can be audited per question, not just trusted in aggregate.

**Macro precision / recall / F1**: each computed per question under the table above, then averaged over questions where the metric is defined (excludes only the vacuous and over-answer-recall rows).

**Micro precision / recall / F1**: item counts (true positives, retrieved, gold) are pooled across ALL questions first, then P/R/F1 computed once globally. Zero is a valid micro value — it must be produced with an explicit `is not None` check, not `if micro_p:` (a real zero-precision run was previously coerced to `None` and dropped by that bug too; see `run_threshold_ablation.py`).

**Why macro-F1 can differ from the harmonic mean of macro-P and macro-R**: macro-F1 is the *mean of per-question F1 values*, not `F1(mean(P), mean(R))`. Because F1 is a nonlinear (harmonic-mean) function of P and R, and because the set of questions contributing to each macro average can differ under the table above, the two numbers are not interchangeable — report both, don't derive one from the other.

## Modality-specific metrics (Phase 4B-0)

End-to-end precision/recall scores a method against ALL gold evidence categories, which unfairly penalizes vector-only retrieval for graph entities (rooms, requirements, clauses) it has no mechanism to retrieve, and vice versa for Cypher-only against document chunks. `evaluation/retrieval_metrics.py` additionally reports, per question: `vector_chunk_precision/recall` (document chunks only), `graph_entity_precision/recall` (rooms + requirements + clauses only), and `reasoning_path_precision/recall` (canonical-path matching, see below). Use end-to-end metrics for overall system comparison and modality-specific metrics to explain *why* a method scored the way it did.

## Reasoning-path matching is direction-sensitive (Phase 4B-0)

Reasoning paths were previously compared as `frozenset`s of their flat token list, which made ALL relations order-insensitive — `Room VIOLATES Requirement` and `Requirement VIOLATES Room` compared equal, which is not a meaningful reading of the graph. `canonical_path()` now preserves node/relation order for directional relations (`VIOLATES`, `SUPPORTED_BY`, `MENTIONS`) and only normalizes for reversal when a path consists **entirely** of symmetric relations (`ADJACENT_TO`, `CONNECTED_TO`) — a real, undirected physical fact read either way.

## Benchmark splits (Phase 4B-0, repaired Phase 4B-1)

`evaluation/benchmark_questions.json` questions carry a `split` field:

- **dev** (60 questions): used for threshold tuning (`evaluation/run_threshold_ablation.py --split dev`, the default) and any routing/keyword-list changes.
- **test** (currently 0 questions, Phase 4D): reserved for a genuine held-out headline set. See "Phase 4D: `test` retired to `diagnostic`" below — there is no headline retrieval/answer number to report right now.
- **stress** (8 questions): paraphrases, adversarial vocabulary, negation, out-of-domain, and ambiguous questions, reported separately. The keyword-based routing in `retrieval/hybrid_graphrag.py` is deliberately NOT tuned against stress or diagnostic wording — a low score on either split is real signal about generalization, not a bug to be keyword-patched away.
- **diagnostic** (12 questions, Q069-Q080): functional/causal paraphrase probe (`test_paraphrase_of` in each question) used to stress-test entity-linking and violation-chain routing. **Not a headline result** — see below.

**Phase 4B-1 contamination fix (superseded by Phase 4D, see below):** a second independent audit found the original `test` split (12 questions) was template-identical to `dev` questions — same phrasing, different question id, targeting different layouts of the same violation type. That is not a held-out set; it measures nothing beyond dev. The contaminated items were reassigned to `dev`, and `test` was rebuilt from scratch (Q069-Q080) with genuinely different phrasing, sentence structure, and vocabulary (see the examples in the questions themselves, e.g. "What compliance defect does this unit contain?" instead of "Why is this layout invalid?"). Retrieval routing was NOT updated to recognize the new phrasing at the time — a low score reflected a real routing gap, not a benchmark bug to silently fix by expanding keyword lists to match the wording.

**Phase 4D: `test` retired to `diagnostic`.** The Phase 4B-1 rebuild above still had a structural problem: Q069-Q080 were authored specifically to probe entity-linking/causal-routing coverage (see `docs/hybrid_graphrag_baseline.md`), and were then reported as if they were a clean held-out headline sample — that conflation is itself the bug this phase fixes. These 12 questions are now tagged `split: "diagnostic"` instead of `split: "test"`; `test` is empty until a genuinely-sampled held-out split is authored (not derived from, or adversarially targeted at, the routing logic under test). **Do not report `diagnostic` numbers as a generalization/headline result** — use them only to track routing/entity-linking coverage regressions. `evaluation/run_full_evaluation.py --split diagnostic` prints this same warning in its own output banner.

`evaluation/validate_benchmark.py` includes automated split-overlap detection (exact-duplicate and template-Jaccard-similarity checks across all splits present) to catch dev/test contamination; dev/diagnostic template overlap is expected by design (diagnostic questions are deliberate paraphrases of dev templates) and is reported as a warning, not flagged critical.

Every evaluation runner accepts `--split {dev,test,stress,diagnostic,all}`:

```bash
python evaluation/run_full_evaluation.py --split diagnostic   # paraphrase-routing probe, NOT a headline result
python evaluation/run_full_evaluation.py --split stress       # robustness probe, reported separately
python evaluation/run_threshold_ablation.py --split dev       # default; only mode that is not leakage
python evaluation/run_real_provider_evaluation.py --split diagnostic --dry-run
```

`run_full_evaluation.py --split all` (the default with no flag) additionally writes `full_evaluation_{dev,stress,diagnostic}_summary.md`/`_table.csv` (plus `full_evaluation_test_*` once a `test` split exists) alongside the combined `full_evaluation_summary.md`/`_table.csv` — the combined file is explicitly labeled DESCRIPTIVE ONLY in its own text; there is currently no split whose summary should be cited as a headline generalization result.

## Negative-evidence vs. unanswerable questions (Phase 4B-0)

Two different things were previously conflated under "empty gold evidence": genuinely unanswerable questions (`question_type: insufficient_evidence`, e.g. asking about a nonexistent garage) and questions that are answerable with a **negative** answer (e.g. "does this valid layout have any violations?" → no, correctly, with no violation edges to cite). The former should trigger abstention; the latter should trigger a confident negative answer, and abstaining on it is a `false_abstention`, not correct behavior. Answerable empty-gold questions now carry an explicit `gold_evidence.negative_evidence` marker (see Q031, Q064) instead of being indistinguishable from unanswerable ones; `evaluation/validate_benchmark.py` enforces that every answerable+empty-gold question has one.

## Benchmark validation

`evaluation/validate_benchmark.py` statically checks the benchmark against the graph definitions in `kg_builder/` (no Neo4j connection needed): unique question ids, required fields, valid layout ids, gold rooms/requirements/clauses/chunks actually exist in their layout, reasoning paths correspond to real graph edges, no cross-layout room contamination, unanswerable questions have empty gold evidence, and answerable empty-gold questions are explicitly marked negative-evidence. Run it after any benchmark edit:

```bash
python evaluation/validate_benchmark.py
```

## Diagnostics: entity linking and causal evidence coverage (Phase 4C)

`evaluation/diagnose_real_provider_run.py` now records, per question/method
row: `entity_linking_success` (did `retrieval/entity_linking.py` detect a
canonical room type for a `hybrid_graphrag_llm` row — `None` where not
applicable), `violation_node_present` and `causal_evidence_present` (was a
`Violation` node / causal reasoning path actually in the retrieved
evidence, not just a bare `VIOLATES` label), and `missing_layout_entity`
(retrieval never found the gold room(s)). These are additive: none of the
Phase 4B-0/4B-1 metrics were removed or changed.

## Limitations of the automatic evaluation

Stated plainly, because they bound what the current numbers mean:

1. Keyword overlap is lexical — a wrong answer with the right vocabulary scores well.
2. Citation validity is bookkeeping — it does not check that the cited item *supports* the claim. Claim-level faithfulness (`evaluation/claim_faithfulness.py`) improves on this but is still a **deterministic surface heuristic** (citation presence, unknown-id detection, entity-term matching), not semantic verification — it will not catch a claim that cites a real, known evidence id which does not actually support what the claim asserts (see `tests/test_claim_faithfulness.py` for pinned examples). Treat it as a lower bound on hallucination until an LLM-as-judge step validated against human labels is added.
3. The default **mock provider produces deterministic templated answers**. It exists to verify the pipeline (retrieval → fusion → citation → metrics) runs correctly and to keep CI free — it is scaffolding, not a scientific result. No LLM-quality or hallucination-rate claim can be supported by mock-provider numbers; only real-provider runs count (`docs/real_provider_experiments.md`).
4. All layouts are synthetic and hand-authored (6 controlled floor plans, Phase 4A); generalization to real, IFC-derived buildings is untested.
5. Benchmark wording was originally tightly coupled to the retrieval layer's routing keywords, inflating apparent accuracy. The `stress` split (Phase 4B-0) exists specifically to measure this gap honestly, and routing keywords are not tuned against it.

Phase 3B addresses citation/coverage checks via claim-level faithfulness scoring; full resolution (LLM-as-judge validated against human annotation) and real-provider sweeps are Phase 4B+ work — see `docs/real_provider_experiments.md` for what's still required before any RQ1/RQ2 paper claim.

## Support for the research questions

- **RQ2** (does GraphRAG beat vector RAG?): compare `hybrid_graphrag_llm` vs. `vector_rag_llm` on evidence recall, keyword overlap, and unsupported citations.
- **RQ3** (which retrieval strategy?): the three retrieval conditions and their LLM counterparts share the benchmark and metrics; per-category breakdowns show *where* each strategy wins (text-only questions vs. spatial questions).
- **RQ4** (does grounding reduce hallucination?): unsupported-citation counts, abstention on `insufficient_evidence` questions, and (Phase 3B) claim-level faithfulness across conditions.

## Running

Mock provider (offline, default, deterministic):

```bash
python evaluation/run_full_evaluation.py
```

Raw outputs land in `evaluation/results/raw/`, aggregates in `full_evaluation_results.json`, `full_evaluation_table.csv`, and the human-readable `full_evaluation_summary.md`.

Real-provider runs, paper-oriented tables, and case studies (Phase 4B — see `docs/real_provider_experiments.md` for full details):

```bash
python evaluation/run_real_provider_evaluation.py --dry-run
python evaluation/run_real_provider_evaluation.py --limit 5
python evaluation/run_real_provider_evaluation.py --limit 60 --resume
python evaluation/analyze_real_provider_results.py
python evaluation/extract_case_studies.py
```

`analyze_real_provider_results.py` and `extract_case_studies.py` use the same method names and metric keys as the mock full evaluation (`METHODS`/`LLM_METHODS` in `evaluation/method_registry.py`, `METRIC_KEYS` shared across scripts), so mock and real-provider numbers are directly comparable in the same tables.

Benchmark validation, hybrid contribution ablation, and the test suite:

```bash
python evaluation/validate_benchmark.py
python evaluation/run_hybrid_ablation.py
pytest
```
