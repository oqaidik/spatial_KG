# Real-Provider Experiments (Phase 3C)

## Mock vs. real provider

The **mock provider** (`LLM_PROVIDER=mock`, the default) is a deterministic template over the retrieved evidence. It exists so the entire pipeline — retrieval, generation, citations, metrics — runs offline and in CI, and so evaluation code can be developed without token costs. Its numbers are **scaffolding**: they validate the plumbing, not the science. **Real-provider** runs replace the template with an actual LLM answering under the same strict grounding prompts; only those numbers belong in the paper.

## Configuring a real provider

Set environment variables (never commit them; `.env` is gitignored):

```powershell
$env:LLM_PROVIDER="anthropic"
$env:LLM_MODEL="your_model_name_here"     # optional; provider default used if empty
$env:ANTHROPIC_API_KEY="your_api_key_here"
```

The model is never hardcoded in method logic — it comes from `LLM_MODEL`, falling back to a single documented default constant in `llm/providers.py`. Missing package or key produces a clear error, not a silent fallback.

## Split selection is required (Phase 4B-1)

`--split {dev,test,stress,diagnostic,all}` is REQUIRED unless `--dry-run` is also passed. This is deliberate: before Phase 4B-1 it was too easy to burn real-provider budget on an unspecified mix of dev/test/stress questions, or worse, to accidentally run the "headline" evaluation on `dev` (the same split used for threshold tuning — evaluating on it would be leakage, not a result).

**`test` is currently EMPTY (Phase 4D).** The 12 questions previously run as `--split test` and reported as the paper-facing headline result (Q069-Q080) were retagged `diagnostic`: they were authored specifically to probe entity-linking/causal-routing coverage gaps, then reported as if they were a clean held-out sample — that conflation was itself a bug (see `docs/evaluation_framework.md`, "Benchmark splits"). There is no paper-facing headline split until a genuinely-sampled `test` split is authored. Do not run a real-provider evaluation expecting a headline result from `--split test` — it will exit with "No questions found."

**Recommended workflow:**

1. Tune thresholds offline on `dev` (`run_threshold_ablation.py --split dev`, no LLM cost).
2. Dry-run against `diagnostic` to see the plan and cost before spending anything: `--dry-run --split diagnostic`.
3. Smoke-test the real provider on a small `dev` slice to check the integration works: `--split dev --limit 5`.
4. Run `diagnostic` as a paraphrase-routing coverage check: `--split diagnostic`. **Report its numbers as a routing-coverage diagnostic only, never as a headline/generalization result.**
5. Run `stress` separately and report it as a robustness probe, not folded into any headline number.

## Cost control: dry run first

`--dry-run` never calls the API. It prints the selected split, provider/model config (actual model AND whether it's a fallback default), question count, methods, estimated call count (`n_questions x n_llm_methods`, 4 LLM methods), whether `--resume` is enabled and how many calls it would save, the benchmark file hash, and the git worktree's dirty/clean state:

```powershell
$env:LLM_PROVIDER="anthropic"
$env:LLM_MODEL="your_model_name_here"
$env:ANTHROPIC_API_KEY="your_api_key_here"

python evaluation/run_real_provider_evaluation.py --dry-run --split diagnostic
```

## Run a smoke test, then the diagnostic routing-coverage split

Always start with a small dev-split smoke test to verify configuration and estimate cost:

```bash
python evaluation/run_real_provider_evaluation.py --split dev --limit 5
```

Then `diagnostic` (there is no `test` split to run against, Phase 4D). `--resume` reuses any already-saved method/question outputs from a prior run (matched by question id, AND only if provider/model/benchmark-hash/prompt-hash/corpus-hash/split/thresholds all still match — see "Resume-cache safety" below) — safer and cheaper for reruns after a partial failure:

```bash
python evaluation/run_real_provider_evaluation.py --split diagnostic --resume
```

Report `stress` separately, never folded into the diagnostic numbers, and don't cite either as a headline result:

```bash
python evaluation/run_real_provider_evaluation.py --split stress
```

The script refuses to run with `LLM_PROVIDER=mock` (use `run_full_evaluation.py` for offline sweeps) and exits with a clear message (not a traceback) if required environment variables for the configured provider are missing. It runs only the four LLM conditions (llm_only, vector_rag_llm, cypher_llm, hybrid_graphrag_llm) and writes to `evaluation/results/real_provider/`.

## Provider-failure handling (Phase 4B-1)

A failed API call (timeout, rate limit, malformed response) is recorded as `{"question_id": ..., "result": {"error": ...}, "failed": true}` in `real_provider_results.json` and is **excluded from the metric aggregates** for that method — it is never silently counted as a normal answered question. `run_metadata.json` records `run_status: "incomplete"` whenever any call failed, plus `n_completed_answers`, `n_failed_answers`, and `n_resumed_from_cache`. The summary markdown prints the run status in bold and will not let an incomplete run's numbers pass as if they were a clean, complete evaluation. Always check `run_status` before reporting a result table.

## Generating paper-oriented tables and case studies

After a real-provider run (or even over the mock full-evaluation outputs, for format development):

```bash
python evaluation/analyze_real_provider_results.py
python evaluation/extract_case_studies.py
```

`analyze_real_provider_results.py` reads `real_provider_results.json` and writes `real_provider_summary.md`, `real_provider_table.csv`, `real_provider_by_question_type.csv`, `real_provider_by_layout.csv`, and `real_provider_claim_faithfulness.csv`. If no real-provider results exist yet, it prints setup instructions and exits cleanly rather than crashing.

`extract_case_studies.py` prefers real-provider results but falls back to the mock `evaluation/results/raw/` outputs, and writes `evaluation/results/case_studies.md` and `case_studies.json` with representative cases (Hybrid vs. Vector RAG, Cypher-only vs. Vector RAG, over-answering on insufficient evidence, correct no-violation reporting, and a contrastive layout-scoped adjacency pair).

## Interpreting claim-level faithfulness

Answers are split into sentence-level claims (`evaluation/claim_extraction.py`) and each claim is scored (`evaluation/claim_faithfulness.py`):

- **cited_claim_rate** — fraction of claims carrying at least one citation. Higher is better for grounded conditions.
- **unknown_citation_rate** — claims citing ids that don't exist in the evidence: direct evidence hallucination.
- **high_risk_claim_rate** — the key RQ4 number: claims asserting domain facts (rooms, thresholds, relationships) without citation while evidence was available.
- **abstention_claim_rate** — claims that state insufficiency; should be high on unanswerable questions and low elsewhere.

These are deterministic surface heuristics. They catch citation bookkeeping failures and obvious ungrounded assertions; they do **not** verify that a cited item semantically supports the claim. Treat them as a lower bound on hallucination, and pair headline results with a human-validated sample (planned LLM-as-judge step).

## Reproducibility: why metadata is stored

Every run writes `run_metadata.json`, including (Phase 4B-1 additions in *italics*): timestamp, git commit, *git worktree dirty/clean state*, provider, *actual model used (with `llm_model_default_used` making explicit whether it's a configured value or the concrete fallback default — an unset `LLM_MODEL` is never recorded as `null`)*, benchmark file path and content hash, *prompt-template hash*, *regulation corpus hash*, *source hashes for the retrieval/generation modules*, number of questions evaluated vs. total in the benchmark, whether the run is partial or full, layout count, *selected split*, *question ids evaluated*, all abstention thresholds, *embedding model name and vector index name*, *dependency versions*, Python version, and platform. LLM results are not interpretable without knowing exactly which model, prompt, code, and data version produced them — reviewers will ask, and re-runs must be comparable. Keep the metadata file with any result table you report.

## Why API keys must never be committed

Keys grant billable and potentially abusable access. `.env` is gitignored; only `.env.example` (with empty placeholders) is tracked. If a key is ever committed, revoke it immediately — removing the commit does not un-leak it.

## Resume-cache safety (Phase 4B-0, hardened Phase 4B-1)

`--resume` reuses cached outputs only when ALL of the following match the current run exactly: provider, actual model (not just the configured value — the resolved fallback), benchmark file hash, prompt-template hash, regulation corpus hash, and selected split, plus the abstention/vector thresholds (`_compatible_run` in `run_real_provider_evaluation.py`). On any mismatch it prints the specific field that differs and regenerates everything from scratch rather than silently mixing results from two different models, prompts, or benchmark versions. Per-entry, a cached answer is also dropped if its stored question text no longer matches the current benchmark entry for that id, or if the cached entry itself recorded a failure (`failed: true` — a failed call is never treated as a reusable result).

## Scientific status — what real-provider results can and cannot support (Phase 4B-1)

Before citing any number from this pipeline in a paper:

- **Mock-provider results cannot support LLM or hallucination claims.** They verify plumbing (retrieval → citation → metrics), not answer quality. Only real-provider runs against a genuine held-out split would count — and **no such split currently exists (Phase 4D): `test` is empty**, and `diagnostic`/`dev`/`stress`/`all` real-provider runs are smoke tests or routing-coverage checks, not headline results.
- **Citation validity and claim-faithfulness scores are heuristic claim-risk checks, not semantic faithfulness.** `citation_validity` confirms a cited id exists in the evidence map, not that the cited item supports the claim. `evaluation/claim_faithfulness.py`'s `high_risk_claim_rate` etc. are deterministic surface heuristics (see `docs/evaluation_framework.md` and `tests/test_claim_faithfulness.py` for pinned failure cases they do NOT catch). Do not describe these as "semantic faithfulness" or a calibrated hallucination rate anywhere in a paper draft.
- **The current hybrid-fusion ablation does not support an RQ2 "hybrid beats vector-only" claim** — see `docs/hybrid_graphrag_baseline.md`: graph expansion is the actual driver of evidence quality; vector/MENTIONS anchoring currently needs improvement before fusion adds value over graph-only. Any RQ2 paper claim must either fix this or state the finding honestly as-is.
- **Layouts are synthetic.** All 6 layouts (and all 80 benchmark questions) are hand-authored, not IFC-derived from a real building. Generalization is untested.
- **A real-provider paper claim additionally requires**: (0) **a genuine held-out `test` split to be authored** — the current benchmark has none (Phase 4D; the former `test` split, Q069-Q080, is now `diagnostic` and was never a clean held-out sample — it was written to probe specific routing gaps), (1) once authored, a real-provider run over it reported separately from `stress`/`diagnostic` and with `run_status: "complete"` (no failed calls silently dropped), (2) a human-validated sample of claim-level faithfulness judgments (or an LLM-as-judge step itself validated against human labels), (3) a stronger non-trivial baseline than `llm_only` if the paper claims more than "grounding beats no grounding", (4) resolution of the hybrid-ablation finding above, and (5) at least one real/IFC-derived layout before claiming generalization beyond this synthetic dataset.

## Phase 4C additions (entity linking + causal evidence diagnostics)

`retrieval/entity_linking.py` (deterministic, offline, rule-based —
see `docs/hybrid_graphrag_baseline.md`) and the `check_room_compliance`
valid-layout verification helper are new since the smoke test described
above was run. `evaluation/diagnose_real_provider_run.py` now also reports,
per row: `entity_linking_success`, `violation_node_present`,
`causal_evidence_present`, and `missing_layout_entity`, plus aggregate
`entity_linking_summary`/`causal_evidence_summary` blocks, so a future
real-provider re-run can be compared against this baseline on those
specific axes. **No new real-provider run has been executed for Phase
4C** — these are pipeline-level unit-tested additions (see
`tests/test_entity_linking.py`, `tests/test_phase_4c.py`) validated
offline with the mock provider and Cypher-query unit tests, not a new
performance result. A full real-provider re-run (dev smoke test first,
then `--split diagnostic`, since there is no `test` split — Phase 4D)
should only happen after this phase is itself reviewed, exactly as the
existing policy below requires.

**Bottom line on what's safe right now:** (A) a small real-provider **smoke test** on `--split dev --limit 5` is safe and recommended to verify the integration. (B) a **`diagnostic`-split real-provider run** (`--split diagnostic`) is safe to execute as a routing-coverage check (split leakage fixed, Q068 fixed, resume/failure handling hardened) — but **its numbers must be reported as a paraphrase-routing diagnostic only, never as a headline/generalization result** (Phase 4D: reporting these as headline was itself the bug this phase fixes). There is currently no `test` split to run at all — `--split test` will error with "No questions found" until one is authored. (C) **paper claims about hallucination reduction or semantic faithfulness are NOT yet supported** by anything in this repository — those require human validation and, per the ablation finding above, an improved vector-anchoring component before an RQ2 superiority claim can be made at all.
