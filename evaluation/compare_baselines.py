"""Compare the three retrieval baselines on qualitative criteria.

Usage (after running the three baseline scripts):
    python evaluation/compare_baselines.py

Reads the per-baseline result files from evaluation/results/ and writes
baseline_comparison.json and baseline_comparison.md.

TODO (Phase 3): replace the manually defined criteria below with computed
metrics — answer accuracy, retrieval precision/recall vs. gold evidence,
and faithfulness (RQ2/RQ3/RQ4).
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = ROOT / "evaluation" / "results"

BASELINE_FILES = {
    "cypher_only": "cypher_baseline_results.json",
    "vector_only": "vector_baseline_results.json",
    "hybrid_graphrag": "hybrid_graphrag_results.json",
}

# Manually defined qualitative criteria (Phase 2C).
CRITERIA = {
    "vector_only": {
        "uses_text_context": "yes",
        "uses_graph_facts": "no",
        "supports_spatial_validation": "no",
        "supports_evidence_paths": "no",
        "expected_hallucination_risk": "high (retrieved rules without instance facts invite guessing)",
        "main_limitation": "Retrieves regulation text only; cannot verify the actual layout.",
    },
    "cypher_only": {
        "uses_text_context": "limited (only requirements already formalized as nodes)",
        "uses_graph_facts": "yes",
        "supports_spatial_validation": "yes",
        "supports_evidence_paths": "yes",
        "expected_hallucination_risk": "none by construction (deterministic traversal)",
        "main_limitation": "Keyword-routed templates; no natural-language regulation grounding.",
    },
    "hybrid_graphrag": {
        "uses_text_context": "yes",
        "uses_graph_facts": "yes",
        "supports_spatial_validation": "yes",
        "supports_evidence_paths": "yes",
        "expected_hallucination_risk": "low (answers templated over verified graph facts + cited text)",
        "main_limitation": "Deterministic templates until LLM generation is added (Phase 2D).",
    },
}

CRITERIA_ORDER = [
    "uses_text_context",
    "uses_graph_facts",
    "supports_spatial_validation",
    "supports_evidence_paths",
    "expected_hallucination_risk",
    "main_limitation",
]


def load_results() -> dict:
    loaded = {}
    for baseline, filename in BASELINE_FILES.items():
        path = RESULTS_DIR / filename
        if not path.exists():
            sys.exit(
                f"Missing {path.relative_to(ROOT)} — run the corresponding "
                "baseline script first."
            )
        with open(path, encoding="utf-8") as f:
            loaded[baseline] = json.load(f)
    return loaded


def main() -> None:
    results = load_results()

    comparison = {
        "criteria": CRITERIA,
        "questions_answered": {
            baseline: len(data["results"]) for baseline, data in results.items()
        },
        "per_question_answers": [
            {
                "benchmark_id": item["benchmark_id"],
                "question": item["question"],
                "answers": {
                    baseline: next(
                        r["answer"]
                        for r in data["results"]
                        if r["benchmark_id"] == item["benchmark_id"]
                    )
                    for baseline, data in results.items()
                },
            }
            for item in results["cypher_only"]["results"]
        ],
    }

    json_path = RESULTS_DIR / "baseline_comparison.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(comparison, f, indent=2)

    baselines = list(BASELINE_FILES)
    lines = [
        "# Baseline Comparison (Phase 2C — qualitative)",
        "",
        "| Criterion | " + " | ".join(baselines) + " |",
        "|---|" + "---|" * len(baselines),
    ]
    for criterion in CRITERIA_ORDER:
        row = [CRITERIA[b][criterion] for b in baselines]
        lines.append(f"| {criterion} | " + " | ".join(row) + " |")
    lines += ["", "## Per-question answers", ""]
    for item in comparison["per_question_answers"]:
        lines.append(f"### [{item['benchmark_id']}] {item['question']}")
        lines.append("")
        for baseline in baselines:
            lines.append(f"- **{baseline}**: {item['answers'][baseline]}")
        lines.append("")

    md_path = RESULTS_DIR / "baseline_comparison.md"
    md_path.write_text("\n".join(lines), encoding="utf-8")

    print(f"Wrote {json_path.relative_to(ROOT)} and {md_path.relative_to(ROOT)}")
    print("\n".join(lines[:10]))


if __name__ == "__main__":
    main()
