# Held-Out Evaluation Protocol (Phase 4E)

This document is the authoritative definition of what each benchmark
`split` means, what it may and may not be used for, and what must be
recorded whenever a split is evaluated. It formalizes the discipline that
Phase 4D imposed reactively (retiring Q069-Q080 from `test` to
`diagnostic` after they had already influenced code changes) so the same
mistake is structurally harder to repeat.

## Current status (honest, as of Phase 4E)

- `evaluation/benchmark_questions.json` currently has **80 questions**:
  60 `dev`, 12 `diagnostic`, 8 `stress`, **0 `test`**.
- The `test` split is **empty and pending**. It must stay empty until an
  external, untouched benchmark file is supplied. No question in this
  repository may be tagged `split: "test"` while that condition holds —
  `evaluation/validate_benchmark.py` enforces this as a CRITICAL check.
- Q069-Q080 are the Phase 4C paraphrase-routing probes. They were
  originally mis-tagged `test` and reported as if they were a headline
  held-out result. They are not: they were authored to stress specific
  paraphrase families, inspected during Phase 4C/4D debugging, and used
  to justify routing/entity-linking code changes. They are now `split:
  "diagnostic"` and must never be reported as, or silently treated as,
  `test` results.
- No paid/real-provider LLM evaluation has been run against any split in
  this repository's history. All published numbers to date are from the
  mock LLM provider.

## Split semantics

### `dev`
Freely usable for tuning thresholds, routing logic, prompts, and
debugging. Anything in `config/settings.py` (e.g.
`HYBRID_CONFIDENCE_THRESHOLD`) may be calibrated against `dev` results.
Numbers from `dev` are diagnostics, not held-out evidence — never report
them as a generalization result.

### `diagnostic`
Questions that were inspected during development and/or used to justify
a code or routing change (currently: Q069-Q080). Once a question lands
here, it can never move back to `dev`/`stress`/`test` treatment as
held-out evidence. `diagnostic` runs are for **regression tracking
only** — "did we break the paraphrase families we already know about" —
never for headline metrics, paper claims, or hybrid-vs-baseline
generalization arguments. `evaluation/run_full_evaluation.py` prints an
explicit non-headline banner on every diagnostic-split summary; keep
that banner if you touch that code.

### `stress`
Adversarial / robustness probes (edge cases, ambiguous phrasing,
multi-constraint questions, etc.). Usable descriptively — "how does the
system behave under these harder conditions" — but **not** as final
held-out evidence once any `stress` question has been inspected during
`dev` iteration. If a `stress` question's failure mode is read and then
used to change code, it must be retired to `diagnostic` the same way
Q069-Q080 were, with the retirement recorded in the benchmark file
(`test_paraphrase_of`/equivalent provenance field) and in the commit
message.

### `test`
Must stay frozen and untouched. Rules:
- **No code changes after seeing `test` failures**, unless the
  questions responsible are immediately retired to `diagnostic` in the
  same change. Reading a `test` result and then editing retrieval,
  routing, prompts, or thresholds without retiring the affected
  questions is exactly the mistake Phase 4D fixed.
- **No exact-phrase copying** from held-out `test` questions into
  entity-linking dictionaries, routing regexes, or test fixtures
  anywhere else in the repo (`retrieval/entity_linking.py`,
  `tests/test_cypher_routing.py`, etc.). If a fixture needs a "paraphrase
  of a violation-explanation question", write an original one — do not
  lift wording from `test`.
- `test` is currently **empty**. Nothing in this repository may claim a
  `test`-split headline result until a genuine external file is
  supplied (see `external_heldout` below) and merged in as `test`.

### `external_heldout` (future, optional)
A benchmark file authored **outside** the normal dev loop by someone who
has not seen this repository's `dev`/`stress`/`diagnostic` questions or
code. This is the only path to a real generalization claim. Until such a
file exists, do not describe any result in this repository as
"held-out" without the `diagnostic`/pending-`test` caveat above.

## Recording requirements for any held-out-adjacent run

Any run over `test`, `stress`, or `diagnostic` (and ideally `dev` too)
must persist a run manifest recording, at minimum:
- source git commit and whether the worktree was dirty, and branch name
- benchmark file path + content hash
- split evaluated, and the run ID
- prompt hash (`llm/prompt_templates.py` content hash)
- retrieval config (thresholds from `config/settings.py`)
- regulation corpus hash
- graph build identifier/hash if available
- provider + model, only if an LLM was actually invoked

`evaluation/run_metadata.py` (`collect_run_metadata`/`save_run_metadata`)
implements this and is used by `run_full_evaluation.py` and
`run_hybrid_ablation.py`. Any new evaluation entry point must call it
too rather than re-deriving this information ad hoc.

## Paid / real-provider runs

Paid LLM runs (`LLM_PROVIDER=anthropic` or any other billed provider)
are only permitted when **both**:
1. the code under test is frozen (no uncommitted changes, ideally a
   tagged commit), and
2. the benchmark file being evaluated is frozen (content hash recorded
   before the run, matched after).

No paid run may be used to iterate on code — if a paid run reveals a
bug, fix it, then re-run paid evaluation as a **new**, separately
recorded run against the (now different) frozen commit. Paid runs must
never be issued against `test` casually "to see" — see the `test` rules
above; a paid `test` run only makes sense once `test` is populated from
an external source and the code is genuinely frozen.

This repository's automation must never set `ANTHROPIC_API_KEY` (or any
other paid-provider credential) itself. See `docs/real_provider_experiments.md`
for the existing (manual, opt-in) real-provider process.

## Cross-references

- `docs/evaluation_framework.md` / `docs/evaluation_plan.md` — overall
  evaluation design.
- `docs/real_provider_experiments.md` — manual real-provider run process.
- `evaluation/validate_benchmark.py` — static + structural checks,
  including the `test`-must-be-empty check and split-overlap detection.
- `evaluation/run_full_evaluation.py` — split-aware evaluation runner;
  see `write_summary_md`'s per-split banners for the non-headline
  language this protocol requires.
- `evaluation/run_hybrid_ablation.py` — offline ablation runner, scoped
  to `dev`/`diagnostic`/`stress` only (never `test`).
