"""Real-provider evaluation of the four LLM conditions (Phase 3C / 4B / 4B-1).

Requires LLM_PROVIDER != mock (e.g. anthropic, with ANTHROPIC_API_KEY and
optionally LLM_MODEL set). Costs real tokens — always start with a dry run
and then a small smoke test on the DEV split before any other run:

    python evaluation/run_real_provider_evaluation.py --dry-run --split dev
    python evaluation/run_real_provider_evaluation.py --split dev --limit 5
    python evaluation/run_real_provider_evaluation.py --split diagnostic --resume

`--split` is REQUIRED unless `--dry-run` is passed (Phase 4B-1: silently
defaulting to a mix of dev/test/stress questions made it too easy to burn a
real-provider budget on the wrong set, or to accidentally evaluate on dev —
the split used for threshold tuning). Recommended workflow: tune thresholds
on `dev` (offline, `run_threshold_ablation.py`), smoke-test the real
provider on a small `--split dev` slice, then report `--split stress`
separately.

NOTE (Phase 4D): `test` is currently EMPTY. The questions previously tagged
`test` (Q069-Q080) were retired to `diagnostic` — they were authored to
stress-test paraphrase/entity-linking routing, not sampled as a clean
held-out set, and reporting them as "the paper-facing headline run" was
itself a bug (see evaluation/run_full_evaluation.py). There is no headline
generalization split until a genuine `test` split is authored; `diagnostic`
is a routing-coverage probe only.

Outputs (evaluation/results/real_provider/):
    real_provider_results.json
    real_provider_summary.md
    real_provider_table.csv
    run_metadata.json
"""

import argparse
import csv
import json
import os
import sys
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from evaluation.abstention_metrics import (  # noqa: E402
    compute_abstention_metrics,
    is_abstention,
    is_unanswerable,
)
from evaluation.answer_metrics import compute_answer_metrics  # noqa: E402
from evaluation.claim_faithfulness import score_claims  # noqa: E402
from evaluation.method_registry import LLM_METHODS, METHODS, answer_of  # noqa: E402
from evaluation.run_metadata import _file_hash, save_run_metadata  # noqa: E402

BENCHMARK_PATH = ROOT / "evaluation" / "benchmark_questions.json"
OUT_DIR = ROOT / "evaluation" / "results" / "real_provider"
RESULTS_PATH = OUT_DIR / "real_provider_results.json"

VALID_SPLITS = ["dev", "test", "stress", "diagnostic", "all"]

METRIC_KEYS = [
    "citation_validity", "evidence_coverage", "keyword_overlap",
    "cited_claim_rate", "unknown_citation_rate", "high_risk_claim_rate",
    "abstention_claim_rate",
]

REQUIRED_ENV_BY_PROVIDER = {
    "anthropic": ["ANTHROPIC_API_KEY"],
    "openai": ["OPENAI_API_KEY"],
}


def _avg(values):
    vals = [float(v) for v in values if v is not None]
    return round(mean(vals), 4) if vals else None


def _method_names() -> list[str]:
    return ["llm_only", "vector_rag_llm", "cypher_llm", "hybrid_graphrag_llm"]


def _all_questions() -> list[dict]:
    with open(BENCHMARK_PATH, encoding="utf-8") as f:
        return json.load(f)["questions"]


def _load_questions(split: str, limit: int | None) -> list[dict]:
    questions = _all_questions()
    if split != "all":
        questions = [q for q in questions if q.get("split", "dev") == split]
    if limit is not None:
        questions = questions[:limit]
    return questions


# ---------------------------------------------------------------------------
# Resume-cache compatibility (Phase 4B-0, hardened Phase 4B-1)
# ---------------------------------------------------------------------------

_COMPATIBILITY_FIELDS = [
    "llm_provider", "llm_model_actual", "benchmark_file_hash", "prompt_hash",
    "regulation_corpus_hash", "split",
]


def _compatible_run(prior_metadata: dict, current_split: str) -> tuple[bool, str]:
    """Whether a prior run's config matches the current one closely enough
    to safely reuse its cached outputs. Rejects the cache (rather than
    silently mixing) on ANY mismatch of provider, actual model, benchmark
    hash, prompt hash, regulation corpus hash, split, or thresholds."""
    from llm.providers import get_provider_config

    provider_config = get_provider_config()
    current = {
        "llm_provider": provider_config["provider"],
        "llm_model_actual": provider_config["actual_model"],
        "benchmark_file_hash": _file_hash(BENCHMARK_PATH),
        "prompt_hash": _file_hash(ROOT / "llm" / "prompt_templates.py"),
        "regulation_corpus_hash": _file_hash(
            ROOT / "data" / "raw" / "regulation_clauses" / "sample_building_requirements.md"
        ),
        "split": current_split,
    }
    for field in _COMPATIBILITY_FIELDS:
        prior_value = prior_metadata.get(field)
        if prior_value != current[field]:
            return False, (
                f"{field} mismatch (prior={prior_value!r}, "
                f"current={current[field]!r})"
            )
    prior_config = prior_metadata.get("config") or {}
    from config import settings

    current_config = {
        "HYBRID_CONFIDENCE_THRESHOLD": settings.HYBRID_CONFIDENCE_THRESHOLD,
        "HYBRID_PARTIAL_THRESHOLD": settings.HYBRID_PARTIAL_THRESHOLD,
        "VECTOR_SCORE_THRESHOLD": settings.VECTOR_SCORE_THRESHOLD,
        "ENABLE_HYBRID_ABSTENTION": settings.ENABLE_HYBRID_ABSTENTION,
    }
    if prior_config != current_config:
        return False, f"threshold config mismatch (prior={prior_config})"
    return True, "compatible"


def _load_existing_raw(resume: bool, split: str) -> dict:
    """Return {method: {question_id: result}} from a prior run, if resuming
    AND the prior run's provider/model/benchmark/prompt/thresholds/split are
    compatible with the current configuration. Incompatible or unreadable
    prior runs are skipped entirely (never silently mixed in), and any
    cached entry that itself recorded a failure is never treated as reusable
    (Phase 4B-1: a failed API call must not be masked by resume)."""
    if not resume or not RESULTS_PATH.exists():
        return {}
    try:
        with open(RESULTS_PATH, encoding="utf-8") as f:
            prior = json.load(f)
    except Exception as exc:
        print(f"Warning: could not read prior results for --resume ({exc}); "
              "starting fresh.")
        return {}

    prior_metadata = prior.get("run_metadata") or {}
    ok, reason = _compatible_run(prior_metadata, split)
    if not ok:
        print(f"--resume: prior results are NOT compatible with the current "
              f"run ({reason}); ignoring cache and regenerating everything.")
        return {}

    current_questions = {q["question_id"]: q["question"] for q in _all_questions()}
    existing = {}
    for method, outputs in prior.get("raw", {}).items():
        by_id = {}
        for o in outputs:
            qid = o["question_id"]
            result = o.get("result") or {}
            if o.get("failed") or "error" in result:
                continue
            if qid in current_questions and result.get("question") not in (
                None, current_questions[qid]
            ):
                continue
            by_id[qid] = result
        existing[method] = by_id
    return existing


def _check_env(provider: str) -> list[str]:
    required = REQUIRED_ENV_BY_PROVIDER.get(provider, [])
    return [var for var in required if not os.getenv(var)]


def _git_dirty_str() -> str:
    from evaluation.run_metadata import _git_dirty

    dirty = _git_dirty()
    return "unknown" if dirty is None else ("dirty" if dirty else "clean")


def run_dry_run(split: str, provider: str, questions: list[dict], resume: bool) -> None:
    from llm.providers import get_provider_config

    methods = _method_names()
    n_calls = len(questions) * len(methods)

    existing = _load_existing_raw(resume, split) if resume else {}
    n_reused = 0
    n_needed = 0
    for method in methods:
        cached = existing.get(method, {})
        for q in questions:
            if q["question_id"] in cached:
                n_reused += 1
            else:
                n_needed += 1

    provider_config = get_provider_config()

    print("=== DRY RUN (no API calls will be made) ===")
    print(f"Split:         {split}")
    print(f"Provider:      {provider_config['provider']}")
    print(f"Model (actual):     {provider_config['actual_model']}")
    print(f"Model (configured): {provider_config['configured_model'] or '(unset — using default)'}")
    print(f"Questions:     {len(questions)}")
    print(f"Methods:       {', '.join(methods)}")
    print(f"Estimated calls (questions x llm_methods): "
          f"{len(questions)} x {len(methods)} = {n_calls}")
    print(f"Resume:        {'enabled' if resume else 'disabled'}"
          + (f" ({n_reused} would be cached, {n_needed} would call the API)"
             if resume else ""))
    print(f"Benchmark hash: {_file_hash(BENCHMARK_PATH)}")
    print(f"Git worktree:   {_git_dirty_str()}"
          + (" — WARNING: uncommitted changes may affect reproducibility"
             if _git_dirty_str() == "dirty" else ""))

    missing_env = _check_env(provider)
    if provider == "mock":
        print("LLM_PROVIDER is 'mock' — no environment variables required, "
              "but this script is meant for real-provider runs.")
    elif missing_env:
        print(f"MISSING required environment variable(s) for '{provider}': "
              f"{', '.join(missing_env)}")
    else:
        print(f"Required environment variables for '{provider}' are set.")

    print("\nQuestion IDs that would be evaluated:")
    print(", ".join(q["question_id"] for q in questions))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=VALID_SPLITS, default=None,
                        help="Benchmark split to evaluate. REQUIRED unless "
                             "--dry-run is also passed. 'dev' for smoke "
                             "tests, 'stress' reported separately, "
                             "'diagnostic' is a paraphrase-routing probe "
                             "(NOT a headline result — see write_summary_md "
                             "in run_full_evaluation.py), 'all' (dry-run "
                             "only recommended) mixes everything. 'test' is "
                             "currently EMPTY (Phase 4D): the questions "
                             "previously tagged 'test' were retired to "
                             "'diagnostic' because they were authored to "
                             "stress paraphrase routing, not sampled as a "
                             "clean held-out set — there is no paper-facing "
                             "headline split until a genuine 'test' split "
                             "is authored.")
    parser.add_argument("--limit", type=int, default=None,
                        help="Cap the number of questions within the "
                             "selected split (cost control).")
    parser.add_argument("--dry-run", action="store_true",
                        help="Print the plan and estimated call count; make "
                             "no API calls.")
    parser.add_argument("--resume", action="store_true",
                        help="Reuse cached results from a prior run and "
                             "only call the LLM for missing question/method "
                             "pairs.")
    args = parser.parse_args()

    if args.split is None:
        if args.dry_run:
            args.split = "all"
        else:
            sys.exit(
                "--split is required (dev | test | stress | diagnostic | "
                "all) unless --dry-run is used. Recommended: tune on dev "
                "offline, smoke-test real-provider calls on --split dev, "
                "report --split stress separately. 'test' is currently "
                "empty (Phase 4D) — there is no headline held-out split "
                "until one is authored; 'diagnostic' is a paraphrase-"
                "routing probe, not a headline result."
            )

    provider = os.getenv("LLM_PROVIDER", "mock").lower()
    questions = _load_questions(args.split, args.limit)
    if not questions:
        sys.exit(f"No questions found for split={args.split!r}.")

    if args.dry_run:
        run_dry_run(args.split, provider, questions, args.resume)
        return

    if provider == "mock":
        sys.exit(
            "LLM_PROVIDER is 'mock'. This script is for real-provider runs "
            "only — set LLM_PROVIDER (e.g. anthropic) plus its API key, or "
            "use evaluation/run_full_evaluation.py for the offline sweep."
        )

    missing_env = _check_env(provider)
    if missing_env:
        sys.exit(
            f"LLM_PROVIDER={provider} but required environment variable(s) "
            f"are missing: {', '.join(missing_env)}. Set them and re-run, "
            "or use --dry-run to inspect the plan without calling the API."
        )

    from llm.providers import get_provider_config
    provider_config = get_provider_config()
    print(f"Split={args.split}, provider={provider_config['provider']}, "
          f"model={provider_config['actual_model']}"
          f"{' (default)' if provider_config['default_model_used'] else ''}, "
          f"{len(questions)} questions"
          + (", resume=on" if args.resume else "") + ".")

    methods = {m: METHODS[m] for m in _method_names()}
    assert set(methods) <= LLM_METHODS

    existing_raw = _load_existing_raw(args.resume, args.split)

    evaluations = {}
    raw = {}
    run_incomplete = False
    total_completed = total_failed = total_skipped = 0
    try:
        for method, run_fn in methods.items():
            print(f"Running {method} ...")
            cached = existing_raw.get(method, {})
            per_question = []
            abstention_records = []
            outputs = []
            n_reused = n_called = n_failed = 0
            for q in questions:
                if q["question_id"] in cached:
                    result = cached[q["question_id"]]
                    failed = False
                    n_reused += 1
                else:
                    try:
                        result = run_fn(q["question"], q.get("layout_id"))
                        failed = False
                    except Exception as exc:
                        # Phase 4B-1: a provider/API failure must NOT become
                        # a normal (metric-eligible) result record.
                        result = {"error": f"{type(exc).__name__}: {exc}"}
                        failed = True
                        n_failed += 1
                        run_incomplete = True
                    n_called += 1
                outputs.append({
                    "question_id": q["question_id"], "result": result,
                    "failed": failed,
                })
                if failed:
                    continue
                answer = answer_of(result)
                citations = result.get("citations") or {}
                claim_scores = score_claims(answer, citations)
                per_question.append(
                    {
                        "question_id": q["question_id"],
                        "answer_metrics": compute_answer_metrics(answer, citations, q),
                        "claim_metrics": {
                            k: v for k, v in claim_scores.items() if k != "claims"
                        },
                    }
                )
                abstention_records.append(
                    {"unanswerable": is_unanswerable(q),
                     "abstained": is_abstention(result, answer)}
                )
            if args.resume or n_failed:
                print(f"  {method}: {n_reused} reused, {n_called} newly called, "
                      f"{n_failed} failed.")
            aggregates = {
                key: _avg(
                    r["answer_metrics"].get(key, r["claim_metrics"].get(key))
                    for r in per_question
                )
                for key in METRIC_KEYS
            }
            evaluations[method] = {
                "per_question": per_question,
                "aggregates": aggregates,
                "abstention": compute_abstention_metrics(abstention_records),
                "n_completed": len(per_question),
                "n_failed": n_failed,
                "n_total": len(questions),
            }
            raw[method] = outputs
            total_completed += len(per_question)
            total_failed += n_failed
            total_skipped += n_reused
    finally:
        from retrieval.cypher_retrieval import close_driver as close_cypher
        from retrieval.vector_rag import close_driver as close_vector

        close_cypher()
        close_vector()

    layouts_covered = {q.get("layout_id") for q in questions if q.get("layout_id")}
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    metadata = save_run_metadata(
        OUT_DIR / "run_metadata.json", BENCHMARK_PATH, len(questions),
        extra={
            "split": args.split,
            "limit": args.limit,
            "resume": args.resume,
            "methods": list(methods),
            "n_layouts_covered": len(layouts_covered),
            "question_ids": [q["question_id"] for q in questions],
            "run_status": "incomplete" if run_incomplete else "complete",
            "n_completed_answers": total_completed,
            "n_failed_answers": total_failed,
            "n_resumed_from_cache": total_skipped,
        },
    )
    with open(RESULTS_PATH, "w", encoding="utf-8") as f:
        json.dump(
            {"run_metadata": metadata, "methods": evaluations, "raw": raw},
            f, indent=2,
        )

    with open(OUT_DIR / "real_provider_table.csv", "w", newline="",
              encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["method"] + METRIC_KEYS
                        + ["correct_abstention_rate", "over_answer_rate",
                           "n_completed", "n_failed", "n_total"])
        for method, data in evaluations.items():
            writer.writerow(
                [method]
                + [data["aggregates"].get(k, "") for k in METRIC_KEYS]
                + [data["abstention"].get("correct_abstention_rate", ""),
                   data["abstention"].get("over_answer_rate", ""),
                   data["n_completed"], data["n_failed"], data["n_total"]]
            )

    fmt = lambda v: "-" if v is None else f"{v}"  # noqa: E731
    lines = [
        "# Real-Provider Evaluation (Phase 3C / 4B / 4B-1)",
        "",
        f"Split: **{args.split}**. Provider: **{metadata['llm_provider']}**, "
        f"model: **{metadata['llm_model_actual']}**"
        + (" (default, not explicitly configured)"
           if metadata.get("llm_model_default_used") else "")
        + f", {len(questions)} questions, run at {metadata['timestamp_utc']}.",
        "",
        f"**Run status: {metadata['run_status'].upper()}**"
        + (" — one or more API calls failed; see per-method n_failed below. "
           "Failed calls are EXCLUDED from the metric aggregates, not "
           "counted as answers." if run_incomplete else "."),
        f"Completed answers: {total_completed}. Failed: {total_failed}. "
        f"Resumed from cache: {total_skipped}.",
        "",
        "| Method | " + " | ".join(METRIC_KEYS) + " | n_completed | n_failed |",
        "|---|" + "---|" * len(METRIC_KEYS) + "---|---|",
    ]
    for method, data in evaluations.items():
        lines.append(
            f"| {method} | "
            + " | ".join(fmt(data["aggregates"].get(k)) for k in METRIC_KEYS)
            + f" | {data['n_completed']} | {data['n_failed']} |"
        )
    lines += [
        "",
        "Full per-question outputs and abstention metrics: "
        "`real_provider_results.json`. Config thresholds and environment: "
        "`run_metadata.json`.",
    ]
    if args.split == "dev":
        lines.append(
            "\nThis is a DEV-split run (smoke test / configuration check). "
            "It must not be reported as a headline result — use `--split "
            "test` for that."
        )
    (OUT_DIR / "real_provider_summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote results to {OUT_DIR.relative_to(ROOT)}/. "
          f"Status: {metadata['run_status']}.")


if __name__ == "__main__":
    main()
