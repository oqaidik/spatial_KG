"""Run the vector-only RAG baseline over the benchmark questions.

Usage (Neo4j running, sample graph loaded, chunks ingested):
    python -m kg_builder.document_ingestion
    python evaluation/run_vector_baseline.py

Saves results to evaluation/results/vector_baseline_results.json.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from retrieval.vector_rag import answer_with_vector_context, close_driver  # noqa: E402

BENCHMARK_PATH = ROOT / "evaluation" / "benchmark_questions.json"
RESULTS_DIR = ROOT / "evaluation" / "results"
RESULTS_PATH = RESULTS_DIR / "vector_baseline_results.json"


def main() -> None:
    with open(BENCHMARK_PATH, encoding="utf-8") as f:
        benchmark = json.load(f)

    results = []
    try:
        for item in benchmark["questions"]:
            result = answer_with_vector_context(item["question"], top_k=3)
            result["benchmark_id"] = item["id"]
            result["expected_answer"] = item.get("expected_answer")
            results.append(result)

            print("=" * 78)
            print(f"[{item['id']}] {item['question']}")
            print(f"  Answer : {result['answer']}")
            for c in result["retrieved_chunks"]:
                print(f"  Chunk  : [{c['chunk_id']} {c['section']} score={c['score']}] "
                      f"{c['text'][:90]}...")
    finally:
        close_driver()

    RESULTS_DIR.mkdir(exist_ok=True)
    with open(RESULTS_PATH, "w", encoding="utf-8") as f:
        json.dump({"baseline": "vector_only", "results": results}, f, indent=2)
    print("=" * 78)
    print(f"Saved {len(results)} results to {RESULTS_PATH.relative_to(ROOT)}")

    # TODO (Phase 3): score retrieval precision/recall vs. gold evidence and
    # compare against cypher_baseline_results.json (RQ2/RQ3).


if __name__ == "__main__":
    main()
