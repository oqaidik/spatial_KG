"""Unified quantitative evaluation over all 7 methods (Phase 3A/3B).

Usage (Neo4j running, sample graph + chunks loaded; mock LLM by default):
    python evaluation/run_full_evaluation.py

Outputs:
    evaluation/results/raw/<method>.json
    evaluation/results/full_evaluation_results.json
    evaluation/results/full_evaluation_summary.md
    evaluation/results/full_evaluation_table.csv
    evaluation/results/full_evaluation_by_question_type.csv
    evaluation/results/full_evaluation_by_reasoning_type.csv
    evaluation/results/full_evaluation_by_capability.csv

Phase 3B: macro AND micro retrieval metrics, retrieval-confidence
statistics, abstention metrics, and per-category grouped reporting.

TODO (Phase 3C): real-provider runs (LLM_PROVIDER=anthropic), claim-level
faithfulness via LLM-as-judge validated against human labels.
"""

import argparse
import csv
import json
import sys
from datetime import datetime, timezone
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
from evaluation.causal_metrics import (  # noqa: E402
    aggregate_causal_metrics,
    compute_causal_metrics,
)
from evaluation.claim_faithfulness import score_claims  # noqa: E402
from evaluation.method_registry import (  # noqa: E402
    METHODS,
    RETRIEVAL_METHODS,
    answer_of,
)
from evaluation.retrieval_metrics import compute_retrieval_metrics  # noqa: E402
from evaluation.run_metadata import save_run_metadata  # noqa: E402

BENCHMARK_PATH = ROOT / "evaluation" / "benchmark_questions.json"
RESULTS_DIR = ROOT / "evaluation" / "results"
RAW_DIR = RESULTS_DIR / "raw"

# Macro = per-question metric averaged over applicable questions.
MACRO_METRIC_KEYS = [
    "evidence_precision", "evidence_recall", "evidence_f1",
    "room_hit_rate", "requirement_hit_rate", "clause_hit_rate",
    "document_chunk_hit_rate", "reasoning_path_hit_rate",
]
# Modality-specific metrics (Phase 4B-0): isolate each modality's own
# quality instead of penalizing e.g. vector-only retrieval end-to-end for
# graph entities it cannot fetch by design.
MODALITY_METRIC_KEYS = [
    "vector_chunk_precision", "vector_chunk_recall",
    "graph_entity_precision", "graph_entity_recall",
    "reasoning_path_precision", "reasoning_path_recall",
]
ANSWER_METRIC_KEYS = [
    "citation_validity", "has_required_citations", "evidence_coverage",
    "admits_insufficient_evidence_when_needed", "keyword_overlap",
    "unsupported_citation_count",
]
CLAIM_METRIC_KEYS = [
    "cited_claim_rate", "unknown_citation_rate",
    "high_risk_claim_rate", "abstention_claim_rate",
]
# Phase 4E: causal/violation-evidence metrics, reported as a SEPARATE table
# (see evaluation/causal_metrics.py module docstring for why these are not
# merged into MACRO_METRIC_KEYS/MODALITY_METRIC_KEYS above).
CAUSAL_METRIC_KEYS = [
    "causal_node_precision", "causal_node_recall",
    "causal_path_precision", "causal_path_recall",
    "negative_fact_precision", "negative_fact_recall",
    "decision_accuracy", "causal_explanation_coverage",
]
CAPABILITY_KEYS = [
    "requires_text_context", "requires_graph_context",
    "requires_reasoning_path", "requires_spatial_validation",
]
GROUP_METRICS = ["evidence_precision", "evidence_recall", "evidence_f1",
                 "reasoning_path_hit_rate", "keyword_overlap"]


def _avg(values):
    vals = [float(v) for v in values if v is not None]
    return round(mean(vals), 4) if vals else None


def _micro(counts: list[dict]) -> dict:
    """Micro-averaged P/R/F1: pool item counts over all questions first."""
    tp = sum(c["true_positives"] for c in counts)
    retrieved = sum(c["retrieved"] for c in counts)
    gold = sum(c["gold"] for c in counts)
    precision = tp / retrieved if retrieved else None
    recall = tp / gold if gold else None
    if precision is not None and recall is not None and (precision + recall) > 0:
        f1 = 2 * precision * recall / (precision + recall)
    elif precision is not None and recall is not None:
        f1 = 0.0
    else:
        f1 = None
    rnd = lambda x: round(x, 4) if x is not None else None  # noqa: E731
    return {
        "micro_precision": rnd(precision),
        "micro_recall": rnd(recall),
        "micro_f1": rnd(f1),
    }


def _confidence_of(result: dict):
    confidence = result.get("retrieval_confidence")
    if confidence is None and isinstance(result.get("retrieval_context"), dict):
        confidence = result["retrieval_context"].get("retrieval_confidence")
    return confidence


def evaluate_method(method: str, run_fn, questions: list[dict],
                    split: str = "all") -> dict:
    per_question = []
    raw_outputs = []

    for q in questions:
        try:
            result = run_fn(q["question"], q.get("layout_id"))
        except Exception as exc:
            result = {"error": f"{type(exc).__name__}: {exc}"}
        raw_outputs.append({"question_id": q["question_id"], "result": result})

        answer = answer_of(result)
        record = {
            "question_id": q["question_id"],
            "layout_id": q.get("layout_id"),
            "question_type": q["question_type"],
            "reasoning_type": q.get("reasoning_type"),
            "split": q.get("split", "unassigned"),
            "expected_capabilities": q.get("expected_capabilities", {}),
        }
        if method in RETRIEVAL_METHODS and "error" not in result:
            record["retrieval"] = compute_retrieval_metrics(q["gold_evidence"], result)
        # Phase 4E: causal-evidence metrics, computed for every question
        # (most will be vacuous/None — only questions with gold_causal_*
        # fields score) and reported as a SEPARATE table, never merged into
        # the macro/micro evidence tables above.
        record["causal"] = compute_causal_metrics(q, result if "error" not in result else {})
        record["answer"] = compute_answer_metrics(
            answer, result.get("citations") or {}, q
        )
        claim_scores = score_claims(answer, result.get("citations") or {})
        record["claims"] = {
            k: v for k, v in claim_scores.items() if k != "claims"
        }
        abstained = is_abstention(result, answer)
        record["abstained"] = abstained
        record["_unanswerable"] = is_unanswerable(q)
        confidence = _confidence_of(result)
        if confidence:
            record["retrieval_confidence"] = confidence
        per_question.append(record)

    # Raw outputs are versioned by split (Phase 4D): a `--split dev` run and
    # a `--split test`/`diagnostic` run of the same method no longer
    # silently overwrite each other's raw/<method>.json with only whichever
    # split happened to run last. RAW_DIR/<split>/<method>.json is the
    # split-scoped, authoritative copy; RAW_DIR/<method>.json is kept as a
    # "most recent run, any split" convenience copy for tools that don't
    # care which split produced it (e.g. evaluation/extract_case_studies.py).
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "method": method,
        "split": split,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "outputs": raw_outputs,
    }
    with open(RAW_DIR / f"{method}.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    split_dir = RAW_DIR / split
    split_dir.mkdir(parents=True, exist_ok=True)
    with open(split_dir / f"{method}.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

    return aggregate_records(per_question)


def aggregate_records(per_question: list[dict]) -> dict:
    """Aggregates (macro/micro/answer/claim/modality metrics, abstention,
    confidence) computed from a list of per-question records. Factored out
    of `evaluate_method` (Phase 4B-1) so the same aggregation logic can be
    reapplied to a SUBSET of records — e.g. filtering the full run's
    per-question records down to just the `test` split for a split-specific
    summary, without re-running retrieval/generation."""
    abstention_records = [
        {"unanswerable": r.get("_unanswerable", False), "abstained": r.get("abstained", False)}
        for r in per_question
    ]
    confidence_scores = [
        r["retrieval_confidence"]["score"] for r in per_question
        if r.get("retrieval_confidence")
    ]
    decisions = {"answer": 0, "partial_answer": 0, "insufficient_evidence": 0}
    for r in per_question:
        conf = r.get("retrieval_confidence")
        if conf:
            decisions[conf["decision"]] = decisions.get(conf["decision"], 0) + 1

    aggregates = {
        f"macro_{k.replace('evidence_', '')}" if k.startswith("evidence_") else k: _avg(
            r.get("retrieval", {}).get(k) for r in per_question
        )
        for k in MACRO_METRIC_KEYS
    }
    counts = [r["retrieval"]["counts"] for r in per_question if "retrieval" in r]
    aggregates.update(
        _micro(counts) if counts
        else {"micro_precision": None, "micro_recall": None, "micro_f1": None}
    )
    for key in ANSWER_METRIC_KEYS:
        aggregates[key] = _avg(r["answer"].get(key) for r in per_question)
    for key in CLAIM_METRIC_KEYS:
        aggregates[key] = _avg(r["claims"].get(key) for r in per_question)
    for key in MODALITY_METRIC_KEYS:
        aggregates[key] = _avg(r.get("retrieval", {}).get(key) for r in per_question)

    # Phase 4E: causal-evidence table, reported SEPARATELY from the macro/
    # micro evidence tables above — see evaluation/causal_metrics.py.
    causal_records = [r["causal"] for r in per_question if "causal" in r]
    causal = aggregate_causal_metrics(causal_records) if causal_records else None

    return {
        "per_question": per_question,
        "aggregates": aggregates,
        "causal": causal,
        "abstention": compute_abstention_metrics(abstention_records),
        "confidence": {
            "mean_score": _avg(confidence_scores),
            "n_scored": len(confidence_scores),
            "decisions": decisions,
        },
    }


# ---------------------------------------------------------------------------
# Grouped reporting
# ---------------------------------------------------------------------------

def _grouped_rows(evaluations: dict, group_fn) -> list[dict]:
    rows = []
    for method, data in evaluations.items():
        groups = {}
        for record in data["per_question"]:
            for group in group_fn(record):
                groups.setdefault(group, []).append(record)
        for group, records in sorted(groups.items()):
            row = {"method": method, "group": group, "n_questions": len(records)}
            for metric in GROUP_METRICS:
                values = [
                    r.get("retrieval", {}).get(metric)
                    if metric != "keyword_overlap"
                    else r["answer"].get(metric)
                    for r in records
                ]
                row[metric] = _avg(values)
            row["abstention_rate"] = _avg(
                1.0 if r["abstained"] else 0.0 for r in records
            )
            rows.append(row)
    return rows


def _write_group_csv(rows: list[dict], path: Path) -> None:
    if not rows:
        return
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def write_main_csv(evaluations: dict, path: Path) -> None:
    sample = next(iter(evaluations.values()))
    keys = list(sample["aggregates"].keys())
    abst_keys = ["abstention_rate", "correct_abstention_rate",
                 "false_abstention_rate", "over_answer_rate",
                 "answer_coverage_rate"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["method"] + keys + abst_keys + ["mean_confidence"])
        for method, data in evaluations.items():
            writer.writerow(
                [method]
                + [data["aggregates"].get(k, "") for k in keys]
                + [data["abstention"].get(k, "") for k in abst_keys]
                + [data["confidence"]["mean_score"]]
            )


def write_causal_csv(evaluations: dict, path: Path) -> None:
    """Phase 4E: causal/violation-evidence metrics as their own CSV, never
    merged into full_evaluation_table.csv's macro/micro columns."""
    causal_keys = ["causal_node_precision", "causal_node_recall",
                   "causal_path_precision", "causal_path_recall",
                   "negative_fact_precision", "negative_fact_recall",
                   "decision_accuracy", "valid_case_support_rate",
                   "causal_explanation_coverage", "n_causal_questions",
                   "n_valid_cases", "n_total"]
    if not any(data.get("causal") for data in evaluations.values()):
        return
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["method"] + causal_keys)
        for method, data in evaluations.items():
            causal = data.get("causal") or {}
            writer.writerow([method] + [causal.get(k, "") for k in causal_keys])


def write_summary_md(evaluations: dict, n_questions: int, path: Path,
                     split: str = "all") -> None:
    fmt = lambda v: "-" if v is None else f"{v}"  # noqa: E731
    core = ["macro_precision", "macro_recall", "macro_f1",
            "micro_precision", "micro_recall", "micro_f1",
            "reasoning_path_hit_rate", "citation_validity"]
    abst = ["abstention_rate", "correct_abstention_rate",
            "false_abstention_rate", "over_answer_rate", "answer_coverage_rate"]
    claim = ["cited_claim_rate", "unknown_citation_rate",
             "high_risk_claim_rate", "abstention_claim_rate"]

    if split == "diagnostic":
        banner = (
            "**DIAGNOSTIC SPLIT — NOT a headline held-out result (Phase 4D).** "
            "These are the Q069-Q080 functional/causal paraphrase questions "
            "(`test_paraphrase_of` in `evaluation/benchmark_questions.json`), "
            "kept specifically to probe router/entity-linking coverage gaps "
            "(e.g. \"What compliance defect does this unit contain?\"). They "
            "were originally mis-tagged `test` and reported as if they were "
            "the headline generalization result — they are not: they were "
            "authored to stress specific paraphrase families, not sampled as "
            "a clean held-out set. Use this report to track routing/coverage "
            "regressions only; do not cite it as a generalization result and "
            "do not tune thresholds against it."
        )
    else:
        banner = (
            "**If this file covers all splits combined (default `run_full_evaluation.py` "
            "invocation), it is DESCRIPTIVE ONLY — dev, stress, and diagnostic "
            "questions are pooled together (plus `test` once a genuine held-out "
            "split is authored — see below). `full_evaluation_dev_summary.md` is "
            "a tuning diagnostic, not a result; `full_evaluation_stress_summary.md` "
            "is reported separately as a robustness probe; "
            "`full_evaluation_diagnostic_summary.md` is a paraphrase-routing "
            "probe, NOT a headline result (Phase 4D — see its own banner). "
            "There is currently no populated `test` split: the questions "
            "previously tagged `test` (Q069-Q080) were retired to `diagnostic` "
            "because they were written to stress-test paraphrase routing, not "
            "sampled as a clean held-out set — a genuine held-out `test` split "
            "still needs to be authored before any headline generalization "
            "number can be reported.**"
        )

    lines = [
        "# Full Evaluation Summary (Phase 4D)",
        "",
        f"Benchmark: **{n_questions} questions** across 10 categories, including "
        "3 deliberately unanswerable (insufficient-evidence) probes.",
        "",
        "LLM provider: mock (deterministic) unless LLM_PROVIDER is set.",
        "",
        banner,
        "",
        "## Macro vs. micro metrics",
        "",
        "- **Macro**: metric computed per question, then averaged over questions "
        "where it applies. 'Applies' follows an explicit empty-gold/empty-"
        "retrieval policy (Phase 4B-0, see `evaluation/retrieval_metrics.py`): "
        "gold nonempty + retrieval empty scores 0.0 and IS included (a real "
        "miss); only the vacuous case (gold empty AND retrieval empty) and "
        "the over-answer case (gold empty, retrieval nonempty, recall N/A) "
        "are excluded from the macro average.",
        "- **Micro**: evidence items pooled over ALL questions first, then "
        "precision/recall/F1 computed once globally.",
        "- Macro-F1 is the average of per-question F1 values, NOT the F1 of the "
        "average precision and recall — the two can legitimately differ, and "
        "both are reported to avoid ambiguity.",
        "",
        "## Method comparison",
        "",
        "| Method | " + " | ".join(core) + " |",
        "|---|" + "---|" * len(core),
    ]
    for method, data in evaluations.items():
        lines.append(
            f"| {method} | "
            + " | ".join(fmt(data["aggregates"].get(k)) for k in core) + " |"
        )

    lines += [
        "",
        "## Claim-level faithfulness (Phase 3C, heuristic)",
        "",
        "| Method | " + " | ".join(claim) + " |",
        "|---|" + "---|" * len(claim),
    ]
    for method, data in evaluations.items():
        lines.append(
            f"| {method} | "
            + " | ".join(fmt(data["aggregates"].get(k)) for k in claim) + " |"
        )

    lines += [
        "",
        "## Abstention and confidence (RQ4)",
        "",
        "| Method | " + " | ".join(abst) + " | mean_confidence | decisions |",
        "|---|" + "---|" * (len(abst) + 2),
    ]
    for method, data in evaluations.items():
        decisions = data["confidence"]["decisions"]
        decisions_str = (
            f"a:{decisions.get('answer', 0)} p:{decisions.get('partial_answer', 0)} "
            f"i:{decisions.get('insufficient_evidence', 0)}"
            if data["confidence"]["n_scored"] else "-"
        )
        lines.append(
            f"| {method} | "
            + " | ".join(fmt(data["abstention"].get(k)) for k in abst)
            + f" | {fmt(data['confidence']['mean_score'])} | {decisions_str} |"
        )

    modality = ["vector_chunk_precision", "vector_chunk_recall",
                "graph_entity_precision", "graph_entity_recall",
                "reasoning_path_precision", "reasoning_path_recall"]
    lines += [
        "",
        "## Modality-specific evidence quality (Phase 4B-0)",
        "",
        "End-to-end precision/recall (above) can penalize a modality for "
        "evidence categories it cannot retrieve by design (e.g. vector-only "
        "retrieval has no access to graph entities). These metrics score "
        "each modality only against the evidence it is capable of returning.",
        "",
        "| Method | " + " | ".join(modality) + " |",
        "|---|" + "---|" * len(modality),
    ]
    for method, data in evaluations.items():
        lines.append(
            f"| {method} | "
            + " | ".join(fmt(data["aggregates"].get(k)) for k in modality) + " |"
        )

    causal_keys = ["causal_node_precision", "causal_node_recall",
                   "causal_path_precision", "causal_path_recall",
                   "negative_fact_precision", "negative_fact_recall",
                   "decision_accuracy", "valid_case_support_rate",
                   "causal_explanation_coverage"]
    any_causal = any(data.get("causal") for data in evaluations.values())
    lines += [
        "",
        "## Causal / violation evidence (Phase 4E)",
        "",
        "Scored SEPARATELY from the macro/micro/modality evidence tables "
        "above — see `evaluation/causal_metrics.py`. Only questions carrying "
        "the optional `gold_causal_nodes`/`gold_causal_paths`/"
        "`gold_negative_facts`/`expected_decision` fields contribute; a "
        "retrieved `Violation` node that does not match gold counts as a "
        "causal false positive (this is the property "
        "`tests/test_causal_metrics.py` checks directly).",
        "",
    ]
    if not any_causal:
        lines += ["No questions in this report carry causal gold fields — "
                  "table omitted.", ""]
    else:
        lines += [
            "| Method | " + " | ".join(causal_keys) + " | n_causal | n_valid_cases |",
            "|---|" + "---|" * (len(causal_keys) + 2),
        ]
        for method, data in evaluations.items():
            causal = data.get("causal") or {}
            lines.append(
                f"| {method} | "
                + " | ".join(fmt(causal.get(k)) for k in causal_keys)
                + f" | {causal.get('n_causal_questions', 0)} | "
                f"{causal.get('n_valid_cases', 0)} |"
            )
        lines.append("")

    lines += [
        "",
        "## Expected hallucination risk notes",
        "",
        "- `llm_only` has no grounding; it defines the risk ceiling for RQ4.",
        "- `vector_*` conditions retrieve rules but not instance facts.",
        "- `hybrid_*` conditions now include calibrated abstention: low-confidence "
        "retrieval yields an explicit `insufficient_evidence` result instead of "
        "asserting weak evidence — the direct mechanism for hallucination control.",
        "",
        "## Limitations of this automatic evaluation",
        "",
        "- Keyword overlap is lexical, not semantic.",
        "- Citation validity checks id bookkeeping, not claim support "
        "(claim-level faithfulness is Phase 3C).",
        "- Confidence scoring is deterministic and hand-weighted; thresholds "
        "(config/settings.py) are calibrated on this single layout only.",
        "- Mock-provider answers are templates; paper-facing numbers require "
        "real providers.",
        "",
        "Grouped results: `full_evaluation_by_question_type.csv`, "
        "`full_evaluation_by_reasoning_type.csv`, "
        "`full_evaluation_by_capability.csv`, `full_evaluation_by_split.csv`. "
        "Threshold tuning must only use the `dev` split; `stress` and "
        "`diagnostic` results should be reported separately and treated as "
        "locked/held-out (diagnostic is a routing probe, not a "
        "generalization result — see the banner above).",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def _filter_evaluations(evaluations: dict, split: str) -> dict:
    """Rebuild an evaluations dict restricted to one split's per-question
    records, with aggregates recomputed from just that subset (Phase
    4B-1) — no retrieval/generation is re-run."""
    filtered = {}
    for method, data in evaluations.items():
        records = [r for r in data["per_question"] if r.get("split") == split]
        filtered[method] = aggregate_records(records)
    return filtered


def _write_split_outputs(evaluations: dict, n_questions: int, split_label: str,
                         prefix: str) -> None:
    write_main_csv(evaluations, RESULTS_DIR / f"{prefix}_table.csv")
    write_causal_csv(evaluations, RESULTS_DIR / f"{prefix}_causal_table.csv")
    write_summary_md(evaluations, n_questions, RESULTS_DIR / f"{prefix}_summary.md",
                     split=split_label)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--split", choices=["dev", "test", "stress", "diagnostic", "all"],
        default="all",
        help="Benchmark split to evaluate. 'all' (default) runs every "
             "question and writes split-specific summaries in addition to "
             "the combined report — the combined ('all') numbers are "
             "descriptive only, NOT a headline generalization result. "
             "'test' is currently EMPTY (Phase 4D): the Q069-Q080 paraphrase "
             "questions previously tagged 'test' were retired from headline "
             "held-out reporting and re-tagged 'diagnostic' because they "
             "were written to probe/expose routing gaps, not to serve as a "
             "clean held-out sample — report 'diagnostic' as a paraphrase-"
             "robustness probe, NOT a headline generalization result, until "
             "a genuine held-out 'test' split is authored. A specific split "
             "runs only that subset and writes only its own outputs.",
    )
    args = parser.parse_args()

    with open(BENCHMARK_PATH, encoding="utf-8") as f:
        all_questions = json.load(f)["questions"]
    questions = (
        all_questions if args.split == "all"
        else [q for q in all_questions if q.get("split", "dev") == args.split]
    )
    print(f"Loaded {len(questions)} questions (split={args.split}).")

    environment_warnings = []
    evaluations = {}
    try:
        for method, run_fn in METHODS.items():
            print(f"Evaluating {method} ...")
            evaluations[method] = evaluate_method(method, run_fn, questions, args.split)
    finally:
        from retrieval.cypher_retrieval import close_driver as close_cypher
        from retrieval.vector_rag import close_driver as close_vector

        try:
            close_cypher()
            close_vector()
        except Exception as exc:
            environment_warnings.append(f"Neo4j driver close failed (likely unavailable): {exc}")

    RESULTS_DIR.mkdir(exist_ok=True)
    metadata = save_run_metadata(
        RESULTS_DIR / "run_metadata.json", BENCHMARK_PATH, len(questions),
        extra={"split": args.split, "question_ids": [q["question_id"] for q in questions]},
        environment_warnings=environment_warnings,
    )

    if args.split != "all":
        prefix = f"full_evaluation_{args.split}"
        with open(RESULTS_DIR / f"{prefix}_results.json", "w", encoding="utf-8") as f:
            json.dump(
                {"n_questions": len(questions), "split": args.split,
                 "run_metadata": metadata, "methods": evaluations},
                f, indent=2,
            )
        _write_split_outputs(evaluations, len(questions), args.split, prefix)
        print(f"Wrote split-specific results to evaluation/results/{prefix}_*.")
        return

    with open(RESULTS_DIR / "full_evaluation_results.json", "w", encoding="utf-8") as f:
        json.dump(
            {
                "n_questions": len(questions),
                "run_metadata": metadata,
                "methods": evaluations,
            },
            f, indent=2,
        )

    # Split-specific summaries derived from the same run (Phase 4B-1/4D): dev
    # is a tuning diagnostic, stress is a robustness probe reported
    # separately and never used to tune anything, diagnostic is the Phase 4C
    # paraphrase-routing probe (also never used to tune anything — it was
    # retired from headline reporting, see write_summary_md). There is
    # currently no populated 'test' split (Phase 4D) pending a genuine
    # held-out sample; the loop below simply skips it via `if not
    # split_questions`.
    for split in ("dev", "test", "stress", "diagnostic"):
        split_questions = [q for q in questions if q.get("split", "dev") == split]
        if not split_questions:
            continue
        split_evaluations = _filter_evaluations(evaluations, split)
        prefix = f"full_evaluation_{split}"
        with open(RESULTS_DIR / f"{prefix}_results.json", "w", encoding="utf-8") as f:
            json.dump(
                {"n_questions": len(split_questions), "split": split,
                 "run_metadata": metadata, "methods": split_evaluations},
                f, indent=2,
            )
        _write_split_outputs(split_evaluations, len(split_questions), split, prefix)
    print("Wrote per-split summaries: full_evaluation_{dev,stress,diagnostic}_"
          "{summary.md,table.csv} (plus full_evaluation_test_* if a 'test' "
          "split is populated). The combined full_evaluation_summary.md "
          "below is DESCRIPTIVE ONLY and pools all splits including "
          "'diagnostic' — it is not a headline generalization result.")

    write_main_csv(evaluations, RESULTS_DIR / "full_evaluation_table.csv")
    write_causal_csv(evaluations, RESULTS_DIR / "full_evaluation_causal_table.csv")
    write_summary_md(evaluations, len(questions),
                     RESULTS_DIR / "full_evaluation_summary.md")

    _write_group_csv(
        _grouped_rows(evaluations, lambda r: [r["question_type"]]),
        RESULTS_DIR / "full_evaluation_by_question_type.csv",
    )
    _write_group_csv(
        _grouped_rows(evaluations, lambda r: [r.get("reasoning_type") or "unknown"]),
        RESULTS_DIR / "full_evaluation_by_reasoning_type.csv",
    )
    _write_group_csv(
        _grouped_rows(evaluations, lambda r: [r.get("split") or "unassigned"]),
        RESULTS_DIR / "full_evaluation_by_split.csv",
    )
    _write_group_csv(
        _grouped_rows(
            evaluations,
            lambda r: [
                key for key in CAPABILITY_KEYS
                if r.get("expected_capabilities", {}).get(key)
            ] or ["no_capability_required"],
        ),
        RESULTS_DIR / "full_evaluation_by_capability.csv",
    )

    print("Wrote results to evaluation/results/ (json, md, 4 csv files, raw/).")


if __name__ == "__main__":
    main()
