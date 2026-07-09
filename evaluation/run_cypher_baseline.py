"""Run the Cypher-only retrieval baseline over the benchmark questions.

Usage (Neo4j must be running with the sample graph loaded):
    python evaluation/run_cypher_baseline.py

Prints each question, answer, evidence, and Cypher query, and saves all
results to evaluation/results/cypher_baseline_results.json.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from retrieval.cypher_retrieval import answer_sample_question, close_driver  # noqa: E402

BENCHMARK_PATH = ROOT / "evaluation" / "benchmark_questions.json"
RESULTS_DIR = ROOT / "evaluation" / "results"
RESULTS_PATH = RESULTS_DIR / "cypher_baseline_results.json"


def main() -> None:
    with open(BENCHMARK_PATH, encoding="utf-8") as f:
        benchmark = json.load(f)

    results = []
    try:
        for item in benchmark["questions"]:
            result = answer_sample_question(item["question"])
            result["benchmark_id"] = item["id"]
            result["expected_answer"] = item.get("expected_answer")
            results.append(result)

            print("=" * 78)
            print(f"[{item['id']}] {item['question']}")
            print(f"  Answer : {result['answer']}")
            for e in result.get("evidence", []):
                print(f"  Evidence: ({e['node_label']} id={e['id']}) {e['properties']}")
            if result.get("cypher_used"):
                cypher_one_line = " ".join(result["cypher_used"].split())
                print(f"  Cypher : {cypher_one_line}")
    finally:
        close_driver()

    RESULTS_DIR.mkdir(exist_ok=True)
    with open(RESULTS_PATH, "w", encoding="utf-8") as f:
        json.dump(
            {"baseline": "cypher_only", "results": results}, f, indent=2
        )
    print("=" * 78)
    print(f"Saved {len(results)} results to {RESULTS_PATH.relative_to(ROOT)}")

    # TODO (Phase 3): score answers against expected_answer / gold evidence,
    # and add vector-only and hybrid GraphRAG runs for RQ2/RQ3 comparison.


if __name__ == "__main__":
    main()
