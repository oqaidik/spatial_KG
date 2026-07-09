# Quantitative Evaluation Framework (Phase 3A)

## Why evaluation is central

The project's claimed contribution is that **hybrid GraphRAG improves compliance QA over vector-only and Cypher-only retrieval** (RQ2/RQ3) and **reduces hallucination via graph grounding** (RQ4). Those are empirical claims; the benchmark, gold evidence, and metrics defined here are what turn the pipeline into a study. This framework becomes the paper's experimental-setup section.

## Benchmark design

`evaluation/benchmark_questions.json` (v0.3) contains **30 questions across 10 categories**, deliberately balanced so that:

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

## Limitations of the automatic evaluation

Stated plainly, because they bound what the current numbers mean:

1. Keyword overlap is lexical — a wrong answer with the right vocabulary scores well.
2. Citation validity is bookkeeping — it does not check that the cited item *supports* the claim.
3. The default mock provider produces templated answers; only real-provider runs are scientifically meaningful.
4. One sample layout; generalization requires multiple IFC-derived graphs.

Phase 3B addresses (1)–(3) via claim-level faithfulness scoring (LLM-as-judge, validated against human annotation) and real-provider sweeps.

## Support for the research questions

- **RQ2** (does GraphRAG beat vector RAG?): compare `hybrid_graphrag_llm` vs. `vector_rag_llm` on evidence recall, keyword overlap, and unsupported citations.
- **RQ3** (which retrieval strategy?): the three retrieval conditions and their LLM counterparts share the benchmark and metrics; per-category breakdowns show *where* each strategy wins (text-only questions vs. spatial questions).
- **RQ4** (does grounding reduce hallucination?): unsupported-citation counts, abstention on `insufficient_evidence` questions, and (Phase 3B) claim-level faithfulness across conditions.

## Running

```bash
python evaluation/run_full_evaluation.py
```

Raw outputs land in `evaluation/results/raw/`, aggregates in `full_evaluation_results.json`, `full_evaluation_table.csv`, and the human-readable `full_evaluation_summary.md`.
