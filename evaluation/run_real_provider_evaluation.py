"""Real-provider evaluation of the four LLM conditions (Phase 3C).

Requires LLM_PROVIDER != mock (e.g. anthropic, with ANTHROPIC_API_KEY and
optionally LLM_MODEL set). Costs real tokens — start with a smoke test:

    python evaluation/run_real_provider_evaluation.py --limit 5
    python evaluation/run_real_provider_evaluation.py --limit 30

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
from evaluation.run_metadata import save_run_metadata  # noqa: E402

BENCHMARK_PATH = ROOT / "evaluation" / "benchmark_questions.json"
OUT_DIR = ROOT / "evaluation" / "results" / "real_provider"

METRIC_KEYS = [
    "citation_validity", "evidence_coverage", "keyword_overlap",
    "cited_claim_rate", "unknown_citation_rate", "high_risk_claim_rate",
    "abstention_claim_rate",
]


def _avg(values):
    vals = [float(v) for v in values if v is not None]
    return round(mean(vals), 4) if vals else None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=5,
                        help="Number of benchmark questions (cost control).")
    args = parser.parse_args()

    provider = os.getenv("LLM_PROVIDER", "mock").lower()
    if provider == "mock":
        sys.exit(
            "LLM_PROVIDER is 'mock'. This script is for real-provider runs "
            "only — set LLM_PROVIDER (e.g. anthropic) plus its API key, or "
            "use evaluation/run_full_evaluation.py for the offline sweep."
        )

    with open(BENCHMARK_PATH, encoding="utf-8") as f:
        questions = json.load(f)["questions"][: args.limit]
    print(f"Provider={provider}, model={os.getenv('LLM_MODEL') or '(default)'}, "
          f"{len(questions)} questions.")

    methods = {m: METHODS[m] for m in
               ("llm_only", "vector_rag_llm", "cypher_llm", "hybrid_graphrag_llm")}
    assert set(methods) <= LLM_METHODS

    evaluations = {}
    raw = {}
    try:
        for method, run_fn in methods.items():
            print(f"Running {method} ...")
            per_question = []
            abstention_records = []
            outputs = []
            for q in questions:
                try:
                    result = run_fn(q["question"], q.get("layout_id"))
                except Exception as exc:
                    result = {"error": f"{type(exc).__name__}: {exc}"}
                outputs.append({"question_id": q["question_id"], "result": result})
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
            }
            raw[method] = outputs
    finally:
        from retrieval.cypher_retrieval import close_driver as close_cypher
        from retrieval.vector_rag import close_driver as close_vector

        close_cypher()
        close_vector()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    metadata = save_run_metadata(
        OUT_DIR / "run_metadata.json", BENCHMARK_PATH, len(questions),
        extra={"limit": args.limit, "methods": list(methods)},
    )
    with open(OUT_DIR / "real_provider_results.json", "w", encoding="utf-8") as f:
        json.dump(
            {"run_metadata": metadata, "methods": evaluations, "raw": raw},
            f, indent=2,
        )

    with open(OUT_DIR / "real_provider_table.csv", "w", newline="",
              encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["method"] + METRIC_KEYS + ["correct_abstention_rate",
                                                    "over_answer_rate"])
        for method, data in evaluations.items():
            writer.writerow(
                [method]
                + [data["aggregates"].get(k, "") for k in METRIC_KEYS]
                + [data["abstention"].get("correct_abstention_rate", ""),
                   data["abstention"].get("over_answer_rate", "")]
            )

    fmt = lambda v: "-" if v is None else f"{v}"  # noqa: E731
    lines = [
        "# Real-Provider Evaluation (Phase 3C)",
        "",
        f"Provider: **{metadata['llm_provider']}**, model: "
        f"**{metadata['llm_model'] or 'provider default'}**, "
        f"{len(questions)} questions, run at {metadata['timestamp_utc']}.",
        "",
        "| Method | " + " | ".join(METRIC_KEYS) + " |",
        "|---|" + "---|" * len(METRIC_KEYS),
    ]
    for method, data in evaluations.items():
        lines.append(
            f"| {method} | "
            + " | ".join(fmt(data["aggregates"].get(k)) for k in METRIC_KEYS) + " |"
        )
    lines += [
        "",
        "Full per-question outputs and abstention metrics: "
        "`real_provider_results.json`. Config thresholds and environment: "
        "`run_metadata.json`.",
    ]
    (OUT_DIR / "real_provider_summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote results to {OUT_DIR.relative_to(ROOT)}/.")


if __name__ == "__main__":
    main()
