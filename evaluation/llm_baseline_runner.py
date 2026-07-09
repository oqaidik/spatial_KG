"""Shared runner for the four LLM baseline scripts (Phase 2D)."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

BENCHMARK_PATH = ROOT / "evaluation" / "benchmark_questions.json"
RESULTS_DIR = ROOT / "evaluation" / "results"


def run_llm_baseline(method: str, answer_fn, results_filename: str) -> None:
    """Run answer_fn over the benchmark, print, and save results."""
    with open(BENCHMARK_PATH, encoding="utf-8") as f:
        benchmark = json.load(f)

    results = []
    for item in benchmark["questions"]:
        result = answer_fn(item["question"])
        result["benchmark_id"] = item["id"]
        result["expected_answer"] = item.get("expected_answer")
        results.append(result)

        checks = result["faithfulness_checks"]
        print("=" * 78)
        print(f"[{item['id']}] {item['question']}")
        print(f"  Answer : {result['generated_answer']}")
        print(
            f"  Checks : has_citations={checks['has_citations']} "
            f"cited={checks['cited_ids']} "
            f"unsupported={checks['unsupported_claims_detected']}"
        )
        for note in checks["notes"]:
            print(f"  Note   : {note}")

    RESULTS_DIR.mkdir(exist_ok=True)
    path = RESULTS_DIR / results_filename
    with open(path, "w", encoding="utf-8") as f:
        json.dump(
            {"baseline": method, "provider": results[0]["provider"], "results": results},
            f, indent=2,
        )
    print("=" * 78)
    print(f"Saved {len(results)} results to {path.relative_to(ROOT)}")
