"""Threshold ablation for hybrid GraphRAG abstention (Phase 3C, offline).

Sweeps HYBRID_CONFIDENCE_THRESHOLD x HYBRID_PARTIAL_THRESHOLD x
VECTOR_SCORE_THRESHOLD over the **dev split only** (Phase 4B-0: tuning on
the same questions used for headline reporting is leakage) using only the
deterministic retrieval pipeline (no LLM required). Settings are patched
in-memory on `config.settings` for each configuration and restored
afterwards — .env and settings.py are never modified.

Usage:
    python evaluation/run_threshold_ablation.py

Outputs:
    evaluation/results/threshold_ablation_results.json
    evaluation/results/threshold_ablation_summary.md
    evaluation/results/threshold_ablation_table.csv
"""

import argparse
import csv
import itertools
import json
import sys
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from config import settings  # noqa: E402
from evaluation.abstention_metrics import (  # noqa: E402
    compute_abstention_metrics,
    is_abstention,
    is_unanswerable,
)
from evaluation.retrieval_metrics import compute_retrieval_metrics  # noqa: E402
from evaluation.run_metadata import collect_run_metadata  # noqa: E402

BENCHMARK_PATH = ROOT / "evaluation" / "benchmark_questions.json"
RESULTS_DIR = ROOT / "evaluation" / "results"

CONFIDENCE_VALUES = [0.45, 0.60, 0.75]
PARTIAL_VALUES = [0.25, 0.35, 0.50]
VECTOR_VALUES = [0.60, 0.70, 0.80]


def _avg(values):
    vals = [float(v) for v in values if v is not None]
    return round(mean(vals), 4) if vals else None


def evaluate_config(questions: list[dict]) -> dict:
    from retrieval.hybrid_graphrag import answer_with_hybrid_graphrag

    per_question_f1 = []
    counts = []
    abstention_records = []
    for q in questions:
        result = answer_with_hybrid_graphrag(
            q["question"], top_k=3, layout_id=q.get("layout_id")
        )
        metrics = compute_retrieval_metrics(q["gold_evidence"], result)
        per_question_f1.append(metrics["evidence_f1"])
        counts.append(metrics["counts"])
        abstention_records.append(
            {
                "unanswerable": is_unanswerable(q),
                "abstained": is_abstention(result, result.get("answer", "")),
            }
        )

    tp = sum(c["true_positives"] for c in counts)
    retrieved = sum(c["retrieved"] for c in counts)
    gold = sum(c["gold"] for c in counts)
    # Zero is a valid precision/recall value (e.g. tp=0, retrieved>0) — use
    # explicit `is not None` checks, not truthiness, or a genuine zero score
    # gets silently converted to None (Phase 4B-0 audit fix).
    micro_p = tp / retrieved if retrieved else None
    micro_r = tp / gold if gold else None
    micro_f1 = (
        round(2 * micro_p * micro_r / (micro_p + micro_r), 4)
        if micro_p is not None and micro_r is not None and (micro_p + micro_r) > 0
        else (0.0 if micro_p is not None and micro_r is not None else None)
    )

    return {
        "macro_f1": _avg(per_question_f1),
        "micro_f1": micro_f1,
        **compute_abstention_metrics(abstention_records),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--split", choices=["dev", "test", "stress", "all"], default="dev",
        help="Benchmark split to tune on. Defaults to 'dev' — the ONLY "
             "split threshold tuning should ever use (Phase 4B-1: tuning "
             "on test/stress is leakage into the held-out evaluation). "
             "Overriding this is for debugging only, never for producing "
             "thresholds that will be reported against test/stress results.",
    )
    args = parser.parse_args()
    if args.split != "dev":
        print(f"WARNING: tuning on split={args.split!r}, not 'dev'. Any "
              "thresholds chosen this way are leakage if later evaluated "
              "against the same split's results — this mode exists for "
              "debugging only.")

    with open(BENCHMARK_PATH, encoding="utf-8") as f:
        all_questions = json.load(f)["questions"]
    questions = (
        all_questions if args.split == "all"
        else [q for q in all_questions if q.get("split", "dev") == args.split]
    )
    if args.split != "all" and len(questions) < len(all_questions):
        print(f"Restricting to {args.split} split: {len(questions)}/"
              f"{len(all_questions)} questions.")
    print(f"Loaded {len(questions)} {args.split}-split questions; sweeping "
          f"{len(CONFIDENCE_VALUES) * len(PARTIAL_VALUES) * len(VECTOR_VALUES)} configs.")

    original = {
        "HYBRID_CONFIDENCE_THRESHOLD": settings.HYBRID_CONFIDENCE_THRESHOLD,
        "HYBRID_PARTIAL_THRESHOLD": settings.HYBRID_PARTIAL_THRESHOLD,
        "VECTOR_SCORE_THRESHOLD": settings.VECTOR_SCORE_THRESHOLD,
        "ENABLE_HYBRID_ABSTENTION": settings.ENABLE_HYBRID_ABSTENTION,
    }

    rows = []
    try:
        settings.ENABLE_HYBRID_ABSTENTION = True
        for conf, partial, vector in itertools.product(
            CONFIDENCE_VALUES, PARTIAL_VALUES, VECTOR_VALUES
        ):
            settings.HYBRID_CONFIDENCE_THRESHOLD = conf
            settings.HYBRID_PARTIAL_THRESHOLD = partial
            settings.VECTOR_SCORE_THRESHOLD = vector
            print(f"  conf={conf} partial={partial} vector={vector} ...")
            metrics = evaluate_config(questions)
            rows.append(
                {
                    "confidence_threshold": conf,
                    "partial_threshold": partial,
                    "vector_threshold": vector,
                    **metrics,
                }
            )
    finally:
        for key, value in original.items():
            setattr(settings, key, value)
        from retrieval.cypher_retrieval import close_driver as close_cypher
        from retrieval.vector_rag import close_driver as close_vector

        close_cypher()
        close_vector()

    RESULTS_DIR.mkdir(exist_ok=True)
    metadata = collect_run_metadata(BENCHMARK_PATH, len(questions))
    metadata["split"] = args.split
    metadata["question_ids"] = [q["question_id"] for q in questions]
    with open(RESULTS_DIR / "threshold_ablation_results.json", "w", encoding="utf-8") as f:
        json.dump({"run_metadata": metadata, "configurations": rows}, f, indent=2)

    fieldnames = list(rows[0].keys())
    with open(RESULTS_DIR / "threshold_ablation_table.csv", "w", newline="",
              encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    # Markdown summary: full table + best configs by two criteria.
    fmt = lambda v: "-" if v is None else f"{v}"  # noqa: E731
    show = ["confidence_threshold", "partial_threshold", "vector_threshold",
            "macro_f1", "micro_f1", "correct_abstention_rate",
            "false_abstention_rate", "over_answer_rate", "answer_coverage_rate"]
    lines = [
        "# Threshold Ablation (Phase 3C)",
        "",
        f"Hybrid GraphRAG retrieval over {len(questions)} questions, "
        f"{len(rows)} threshold configurations, no LLM required.",
        "",
        "| " + " | ".join(show) + " |",
        "|" + "---|" * len(show),
    ]
    for row in rows:
        lines.append("| " + " | ".join(fmt(row[k]) for k in show) + " |")

    def _score(row):
        return (
            (row["correct_abstention_rate"] or 0)
            + (row["answer_coverage_rate"] or 0)
            + (row["macro_f1"] or 0)
        )

    best = max(rows, key=_score)
    lines += [
        "",
        "## Reading the trade-off",
        "",
        "- Raising `vector_threshold` prunes weak chunk-based entity anchors: "
        "abstention improves on out-of-domain questions but text-only "
        "questions risk falling to partial answers.",
        "- Raising `confidence_threshold` moves borderline questions from "
        "`answer` to `partial_answer`; abstention itself is governed by the "
        "partial threshold and the strong-chunk override.",
        "",
        f"**Best combined config** (correct abstention + coverage + macro-F1): "
        f"conf={best['confidence_threshold']}, partial={best['partial_threshold']}, "
        f"vector={best['vector_threshold']} -> correct_abstention="
        f"{fmt(best['correct_abstention_rate'])}, coverage="
        f"{fmt(best['answer_coverage_rate'])}, macro_f1={fmt(best['macro_f1'])}.",
        "",
        "Thresholds are calibrated on a single layout; re-run this ablation "
        "when new layouts or corpora are added.",
    ]
    (RESULTS_DIR / "threshold_ablation_summary.md").write_text(
        "\n".join(lines), encoding="utf-8"
    )
    print("Wrote threshold_ablation_{results.json,table.csv,summary.md}.")


if __name__ == "__main__":
    main()
