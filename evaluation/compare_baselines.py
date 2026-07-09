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

# Retrieval-only conditions (Phase 2A-2C) and LLM conditions (Phase 2D).
BASELINE_FILES = {
    "llm_only": "llm_only_results.json",
    "vector_only_retrieval": "vector_baseline_results.json",
    "cypher_only_retrieval": "cypher_baseline_results.json",
    "hybrid_graphrag_retrieval": "hybrid_graphrag_results.json",
    "vector_rag_llm": "vector_llm_results.json",
    "cypher_llm": "cypher_llm_results.json",
    "hybrid_graphrag_llm": "hybrid_llm_results.json",
}


def _criteria(uses_llm, vector, graph, paths, citations, faithfulness,
              risk, limitation):
    return {
        "uses_llm": uses_llm,
        "uses_vector_context": vector,
        "uses_graph_context": graph,
        "uses_reasoning_paths": paths,
        "requires_citations": citations,
        "automatic_faithfulness_check": faithfulness,
        "expected_hallucination_risk": risk,
        "main_limitation": limitation,
    }


# Manually defined qualitative criteria (computed metrics arrive in Phase 3).
CRITERIA = {
    "llm_only": _criteria(
        "yes", "no", "no", "no", "no (nothing to cite)", "yes",
        "very high (no grounding at all)",
        "Cannot know the actual layout; specific claims are guesses.",
    ),
    "vector_only_retrieval": _criteria(
        "no", "yes", "no", "no", "no", "no",
        "high if answers were generated (rules without instance facts)",
        "Retrieves regulation text only; cannot verify the actual layout.",
    ),
    "cypher_only_retrieval": _criteria(
        "no", "limited (formalized requirements only)", "yes", "yes", "no", "no",
        "none by construction (deterministic traversal)",
        "Keyword-routed templates; no natural-language regulation grounding.",
    ),
    "hybrid_graphrag_retrieval": _criteria(
        "no", "yes", "yes", "yes", "no", "no",
        "low (deterministic fusion of verified facts + cited text)",
        "Deterministic templates; no fluent generation.",
    ),
    "vector_rag_llm": _criteria(
        "yes", "yes", "no", "no", "yes ([V*])", "yes",
        "high (fluent answers over rules without instance facts)",
        "Can explain rules fluently but cannot verify the layout.",
    ),
    "cypher_llm": _criteria(
        "yes", "no", "yes", "no", "yes ([G*])", "yes",
        "low (claims traceable to graph facts)",
        "No regulation-text grounding; retrieval is keyword-routed.",
    ),
    "hybrid_graphrag_llm": _criteria(
        "yes", "yes", "yes", "yes", "yes ([V*], [G*], [P*])", "yes",
        "low (every claim must cite fused evidence)",
        "Mock provider by default; real-LLM results pending (Phase 3).",
    ),
}

CRITERIA_ORDER = [
    "uses_llm",
    "uses_vector_context",
    "uses_graph_context",
    "uses_reasoning_paths",
    "requires_citations",
    "automatic_faithfulness_check",
    "expected_hallucination_risk",
    "main_limitation",
]


def _answer_of(result: dict) -> str:
    # Retrieval baselines store "answer"; LLM baselines store "generated_answer".
    return result.get("generated_answer") or result.get("answer") or ""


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
                        _answer_of(r)
                        for r in data["results"]
                        if r["benchmark_id"] == item["benchmark_id"]
                    )
                    for baseline, data in results.items()
                },
            }
            for item in results["cypher_only_retrieval"]["results"]
        ],
    }

    json_path = RESULTS_DIR / "baseline_comparison.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(comparison, f, indent=2)

    baselines = list(BASELINE_FILES)
    lines = [
        "# Baseline Comparison (Phase 2D — qualitative)",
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
