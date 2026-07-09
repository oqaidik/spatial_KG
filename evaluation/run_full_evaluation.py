"""Unified quantitative evaluation over all 7 methods (Phase 3A).

Usage (Neo4j running, sample graph + chunks loaded; mock LLM by default):
    python evaluation/run_full_evaluation.py

Outputs:
    evaluation/results/raw/<method>.json          raw method outputs
    evaluation/results/full_evaluation_results.json
    evaluation/results/full_evaluation_summary.md
    evaluation/results/full_evaluation_table.csv

TODO (Phase 3B): real-provider runs (LLM_PROVIDER=anthropic), answer
accuracy via LLM-as-judge validated against human labels, significance
testing across multiple runs.
"""

import csv
import json
import sys
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from evaluation.answer_metrics import compute_answer_metrics  # noqa: E402
from evaluation.method_registry import (  # noqa: E402
    LLM_METHODS,
    METHODS,
    RETRIEVAL_METHODS,
    answer_of,
)
from evaluation.retrieval_metrics import compute_retrieval_metrics  # noqa: E402

BENCHMARK_PATH = ROOT / "evaluation" / "benchmark_questions.json"
RESULTS_DIR = ROOT / "evaluation" / "results"
RAW_DIR = RESULTS_DIR / "raw"

RETRIEVAL_METRIC_KEYS = [
    "evidence_precision", "evidence_recall", "evidence_f1",
    "room_hit_rate", "requirement_hit_rate", "clause_hit_rate",
    "document_chunk_hit_rate", "reasoning_path_hit_rate",
]
ANSWER_METRIC_KEYS = [
    "citation_validity", "has_required_citations", "evidence_coverage",
    "admits_insufficient_evidence_when_needed", "keyword_overlap",
    "unsupported_citation_count",
]


def _avg(values):
    vals = [float(v) for v in values if v is not None]
    return round(mean(vals), 4) if vals else None


def evaluate_method(method: str, run_fn, questions: list[dict]) -> dict:
    per_question = []
    raw_outputs = []
    for q in questions:
        try:
            result = run_fn(q["question"])
        except Exception as exc:  # keep the sweep running; record the failure
            result = {"error": f"{type(exc).__name__}: {exc}"}
        raw_outputs.append({"question_id": q["question_id"], "result": result})

        record = {"question_id": q["question_id"], "question_type": q["question_type"]}
        if method in RETRIEVAL_METHODS and "error" not in result:
            record["retrieval"] = compute_retrieval_metrics(q["gold_evidence"], result)
        record["answer"] = compute_answer_metrics(
            answer_of(result), result.get("citations") or {}, q
        )
        per_question.append(record)

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    with open(RAW_DIR / f"{method}.json", "w", encoding="utf-8") as f:
        json.dump({"method": method, "outputs": raw_outputs}, f, indent=2)

    aggregates = {}
    for key in RETRIEVAL_METRIC_KEYS:
        aggregates[key] = _avg(
            r.get("retrieval", {}).get(key) for r in per_question
        )
    for key in ANSWER_METRIC_KEYS:
        aggregates[key] = _avg(r["answer"].get(key) for r in per_question)

    return {"per_question": per_question, "aggregates": aggregates}


def write_csv(evaluations: dict, path: Path) -> None:
    keys = RETRIEVAL_METRIC_KEYS + ANSWER_METRIC_KEYS
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["method"] + keys)
        for method, data in evaluations.items():
            writer.writerow(
                [method] + [data["aggregates"].get(k, "") for k in keys]
            )


def write_summary_md(evaluations: dict, n_questions: int, path: Path) -> None:
    core = [
        "evidence_precision", "evidence_recall", "evidence_f1",
        "reasoning_path_hit_rate", "citation_validity",
        "admits_insufficient_evidence_when_needed", "keyword_overlap",
    ]
    lines = [
        "# Full Evaluation Summary (Phase 3A)",
        "",
        f"Benchmark: **{n_questions} questions** across 10 categories "
        "(violation explanation, area checks, adjacency, requirement lookup, "
        "evidence tracing, graph neighborhoods, regulation context, hybrid "
        "text-vs-graph comparisons, insufficient-evidence probes, factual "
        "graph queries).",
        "",
        "LLM provider: mock (deterministic) unless LLM_PROVIDER is set.",
        "",
        "## Method comparison (averages over applicable questions)",
        "",
        "| Method | " + " | ".join(core) + " |",
        "|---|" + "---|" * len(core),
    ]
    for method, data in evaluations.items():
        row = [
            "-" if data["aggregates"].get(k) is None else f"{data['aggregates'][k]}"
            for k in core
        ]
        lines.append(f"| {method} | " + " | ".join(row) + " |")

    lines += [
        "",
        "## Expected hallucination risk notes",
        "",
        "- `llm_only` has no grounding: any design-specific claim is unverifiable;",
        "  it defines the hallucination-risk ceiling for RQ4.",
        "- `vector_*` conditions retrieve rules but not instance facts; fluent",
        "  answers over rules invite guessing about the actual layout.",
        "- `cypher_*` and `hybrid_*` conditions ground claims in verified graph",
        "  facts; hybrid additionally cites regulation text, giving the lowest",
        "  expected risk with full rule coverage.",
        "",
        "## Limitations of this automatic evaluation",
        "",
        "- Keyword overlap measures lexical, not semantic, similarity.",
        "- Citation validity checks id bookkeeping, not whether the cited item",
        "  actually supports the claim (claim-level faithfulness is Phase 3B).",
        "- The default mock provider produces templated answers; all",
        "  paper-facing numbers must come from real providers.",
        "- Single sample layout; results must be replicated on multiple",
        "  IFC-derived graphs (Phase 3B/4).",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    with open(BENCHMARK_PATH, encoding="utf-8") as f:
        questions = json.load(f)["questions"]
    print(f"Loaded {len(questions)} benchmark questions.")

    evaluations = {}
    try:
        for method, run_fn in METHODS.items():
            print(f"Evaluating {method} ...")
            evaluations[method] = evaluate_method(method, run_fn, questions)
    finally:
        from retrieval.cypher_retrieval import close_driver as close_cypher
        from retrieval.vector_rag import close_driver as close_vector

        close_cypher()
        close_vector()

    RESULTS_DIR.mkdir(exist_ok=True)
    results_path = RESULTS_DIR / "full_evaluation_results.json"
    with open(results_path, "w", encoding="utf-8") as f:
        json.dump(
            {"n_questions": len(questions), "methods": evaluations}, f, indent=2
        )
    write_csv(evaluations, RESULTS_DIR / "full_evaluation_table.csv")
    write_summary_md(
        evaluations, len(questions), RESULTS_DIR / "full_evaluation_summary.md"
    )

    print("Wrote:")
    for name in (
        "full_evaluation_results.json",
        "full_evaluation_table.csv",
        "full_evaluation_summary.md",
    ):
        print(f"  evaluation/results/{name}")
    print(f"  evaluation/results/raw/<method>.json ({len(evaluations)} methods)")


if __name__ == "__main__":
    main()
