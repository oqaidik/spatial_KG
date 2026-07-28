"""Paper-oriented tables and summary for a real-provider evaluation run (4B).

Reads:
    evaluation/results/real_provider/real_provider_results.json

Writes:
    evaluation/results/real_provider/real_provider_summary.md
    evaluation/results/real_provider/real_provider_table.csv
    evaluation/results/real_provider/real_provider_by_question_type.csv
    evaluation/results/real_provider/real_provider_by_layout.csv
    evaluation/results/real_provider/real_provider_claim_faithfulness.csv

Fails gracefully (clear message, exit 0) if no real-provider results exist
yet — this is expected until LLM_PROVIDER and its API key are configured.
"""

import csv
import json
import sys
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

BENCHMARK_PATH = ROOT / "evaluation" / "benchmark_questions.json"
OUT_DIR = ROOT / "evaluation" / "results" / "real_provider"
RESULTS_PATH = OUT_DIR / "real_provider_results.json"

METRIC_KEYS = [
    "citation_validity", "evidence_coverage", "keyword_overlap",
    "cited_claim_rate", "unknown_citation_rate", "high_risk_claim_rate",
    "abstention_claim_rate",
]
CLAIM_KEYS = [
    "cited_claim_rate", "unknown_citation_rate",
    "high_risk_claim_rate", "abstention_claim_rate",
]
ABSTENTION_KEYS = [
    "abstention_rate", "correct_abstention_rate", "false_abstention_rate",
    "over_answer_rate", "answer_coverage_rate",
]


def _avg(values):
    vals = [float(v) for v in values if v is not None]
    return round(mean(vals), 4) if vals else None


def _fmt(v):
    return "-" if v is None else f"{v}"


def _question_lookup() -> dict:
    with open(BENCHMARK_PATH, encoding="utf-8") as f:
        questions = json.load(f)["questions"]
    return {q["question_id"]: q for q in questions}


def _grouped(evaluations: dict, lookup: dict, group_key: str, default) -> list[dict]:
    rows = []
    for method, data in evaluations.items():
        groups = {}
        for record in data["per_question"]:
            q = lookup.get(record["question_id"], {})
            group = q.get(group_key) or default
            groups.setdefault(group, []).append(record)
        for group, records in sorted(groups.items(), key=lambda kv: kv[0]):
            row = {"method": method, "group": group, "n_questions": len(records)}
            for key in METRIC_KEYS:
                values = [
                    r["answer_metrics"].get(key, r["claim_metrics"].get(key))
                    for r in records
                ]
                row[key] = _avg(values)
            rows.append(row)
    return rows


def _write_csv(rows: list[dict], path: Path) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _write_main_table(evaluations: dict, path: Path) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["method"] + METRIC_KEYS + ABSTENTION_KEYS)
        for method, data in evaluations.items():
            writer.writerow(
                [method]
                + [data["aggregates"].get(k, "") for k in METRIC_KEYS]
                + [data["abstention"].get(k, "") for k in ABSTENTION_KEYS]
            )


def _write_claim_faithfulness_csv(evaluations: dict, path: Path) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["method"] + CLAIM_KEYS)
        for method, data in evaluations.items():
            writer.writerow(
                [method] + [data["aggregates"].get(k, "") for k in CLAIM_KEYS]
            )


def _write_summary(evaluations: dict, metadata: dict, lookup: dict,
                   by_type_rows: list[dict], by_layout_rows: list[dict],
                   path: Path) -> None:
    n_questions = metadata.get("n_benchmark_questions", "?")
    methods = list(evaluations)

    lines = [
        "# Real-Provider Evaluation Summary (Phase 4B)",
        "",
        f"Provider: **{metadata.get('llm_provider')}**, model: "
        f"**{metadata.get('llm_model') or 'provider default'}**",
        f"Run at {metadata.get('timestamp_utc')}, git commit "
        f"`{metadata.get('git_commit') or 'unknown'}`, "
        f"benchmark hash `{metadata.get('benchmark_file_hash') or 'unknown'}`.",
        f"Questions evaluated: **{n_questions}** "
        f"({'partial' if metadata.get('is_partial_run') else 'full'} run "
        f"of {metadata.get('n_benchmark_questions_total', '?')} total), "
        f"covering **{metadata.get('layout_count', '?')}** layouts.",
        f"Methods evaluated: {', '.join(methods)}.",
        "",
        "## RQ2/RQ3 — citation validity, evidence coverage, claim faithfulness",
        "",
        "| Method | " + " | ".join(METRIC_KEYS) + " |",
        "|---|" + "---|" * len(METRIC_KEYS),
    ]
    for method, data in evaluations.items():
        lines.append(
            f"| {method} | "
            + " | ".join(_fmt(data["aggregates"].get(k)) for k in METRIC_KEYS) + " |"
        )

    lines += [
        "",
        "## RQ4 — abstention behavior",
        "",
        "| Method | " + " | ".join(ABSTENTION_KEYS) + " |",
        "|---|" + "---|" * len(ABSTENTION_KEYS),
    ]
    for method, data in evaluations.items():
        lines.append(
            f"| {method} | "
            + " | ".join(_fmt(data["abstention"].get(k)) for k in ABSTENTION_KEYS)
            + " |"
        )

    lines += [
        "",
        "## Grouped by question type",
        "",
        "See `real_provider_by_question_type.csv` for the full breakdown "
        f"({len(by_type_rows)} method x question_type rows).",
        "",
        "## Grouped by layout",
        "",
        "See `real_provider_by_layout.csv` for the full breakdown "
        f"({len(by_layout_rows)} method x layout_id rows).",
        "",
        "## Key qualitative findings",
        "",
    ]

    hybrid = evaluations.get("hybrid_graphrag_llm")
    vector = evaluations.get("vector_rag_llm")
    llm_only = evaluations.get("llm_only")
    if hybrid and vector:
        hv = hybrid["aggregates"].get("citation_validity")
        vv = vector["aggregates"].get("citation_validity")
        if hv is not None and vv is not None:
            lines.append(
                f"- Hybrid GraphRAG citation validity ({hv}) vs. vector-only "
                f"({vv}): {'higher' if hv > vv else 'lower or equal'}. Citation "
                "validity is a bookkeeping check (cited ids exist), not "
                "evidence that graph grounding produced a better answer — "
                "see the claim-scope note below."
            )
    for method, data in evaluations.items():
        abst = data.get("abstention", {})
        rate = abst.get("abstention_rate")
        hr = data["aggregates"].get("high_risk_claim_rate")
        if rate is not None and rate >= 0.5:
            note = (
                f"- **{method}** abstained on {rate:.0%} of questions in this "
                "run. Its low high-risk claim rate "
                f"({_fmt(hr)}) is a likely SIDE EFFECT of abstaining rather "
                "than evidence of accurate, well-grounded answering — a "
                "method that never answers cannot have high-risk claims. "
                "Do not read a low high-risk rate next to a high abstention "
                "rate as \"safer\"; check `answer_coverage_rate` alongside it."
            )
            lines.append(note)
    if not (hybrid or vector or llm_only):
        lines.append("- (Populate after inspecting per-method aggregates above.)")

    lines += [
        "",
        "## Reading these numbers: four separate things, not one score",
        "",
        "These metrics measure four different, non-substitutable things — "
        "collapsing them into a single \"good/bad\" read is how misleading "
        "conclusions happen:",
        "",
        "1. **Answer coverage** (`answer_coverage_rate`, `abstention_rate`) — "
        "did the method attempt an answer at all on answerable questions? "
        "A method with low high-risk claim rate but HIGH abstention rate is "
        "**conservative**, not necessarily accurate — it may simply be "
        "refusing to answer.",
        "2. **Citation compliance** (`citation_validity`, "
        "`unknown_citation_rate`) — bookkeeping only: do cited ids exist in "
        "the evidence map? This says nothing about whether the cited "
        "evidence actually supports the claim made next to it.",
        "3. **Claim-risk heuristic** (`high_risk_claim_rate`, "
        "`cited_claim_rate`) — a deterministic surface heuristic (entity-term "
        "detection, citation presence) for hallucination RISK, not a "
        "hallucination rate. A method with HIGH answer coverage but HIGH "
        "high-risk rate is useful (it answers) but risky (its claims are "
        "under-cited) — that combination needs human review, not a pass/fail "
        "label.",
        "4. **Actual correctness** — NOT measured by anything in this file. "
        "None of the above metrics verify that an answer is factually "
        "correct; that requires human review (`manual_review_template.csv`) "
        "or a validated LLM-as-judge step.",
        "",
        "An ideal method would show: high answer coverage on answerable "
        "questions, high correct-abstention on unanswerable questions, low "
        "unknown-citation rate, and low high-risk claim rate — "
        "**simultaneously**. Optimizing any one of these in isolation "
        "(e.g. abstaining more to lower high-risk rate) makes the system "
        "worse, not better.",
        "",
        "## Limitations",
        "",
        "- Claim-level faithfulness metrics are deterministic surface "
        "heuristics (citation bookkeeping and entity-term detection) — "
        "**heuristic claim-risk checks, not semantic faithfulness**. They do "
        "not verify that a cited item supports a claim.",
        "- Real-provider results reflect one model/provider snapshot at the "
        "timestamp above; provider updates can change results without "
        "code changes.",
        "- Small `--limit` runs are for cost control and configuration "
        "verification only — treat aggregates from partial runs as "
        "preliminary evidence, not a final paper result.",
        "- No claim in this file has been human-validated. Use "
        "`evaluation/diagnose_real_provider_run.py` for a per-question "
        "failure-category breakdown and `manual_review_template.csv` to "
        "record human judgments before citing any number as a paper claim.",
        "",
        "Full per-question outputs: `real_provider_results.json`. "
        "Run configuration: `run_metadata.json`. Per-question diagnostics: "
        "`real_provider_diagnostics.md`.",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    if not RESULTS_PATH.exists():
        print(
            "No real-provider results found at "
            f"{RESULTS_PATH.relative_to(ROOT)}.\n"
            "This is expected until a real LLM provider is configured. "
            "To generate results:\n"
            "  1) Set LLM_PROVIDER, LLM_MODEL, and the provider's API key "
            "env var (see docs/real_provider_experiments.md).\n"
            "  2) python evaluation/run_real_provider_evaluation.py --dry-run\n"
            "  3) python evaluation/run_real_provider_evaluation.py --limit 5\n"
            "  4) python evaluation/run_real_provider_evaluation.py --limit 60 "
            "--resume\n"
            "  5) python evaluation/analyze_real_provider_results.py\n"
        )
        return

    with open(RESULTS_PATH, encoding="utf-8") as f:
        payload = json.load(f)
    evaluations = payload.get("methods", {})
    metadata = payload.get("run_metadata", {})
    if not evaluations:
        print("real_provider_results.json exists but contains no method "
              "results; nothing to analyze.")
        return

    lookup = _question_lookup()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    _write_main_table(evaluations, OUT_DIR / "real_provider_table.csv")
    _write_claim_faithfulness_csv(
        evaluations, OUT_DIR / "real_provider_claim_faithfulness.csv"
    )

    by_type_rows = _grouped(evaluations, lookup, "question_type", "unknown")
    by_layout_rows = _grouped(evaluations, lookup, "layout_id", "no_layout")
    _write_csv(by_type_rows, OUT_DIR / "real_provider_by_question_type.csv")
    _write_csv(by_layout_rows, OUT_DIR / "real_provider_by_layout.csv")

    _write_summary(
        evaluations, metadata, lookup, by_type_rows, by_layout_rows,
        OUT_DIR / "real_provider_summary.md",
    )
    print(f"Wrote paper-oriented tables to {OUT_DIR.relative_to(ROOT)}/.")


if __name__ == "__main__":
    main()
