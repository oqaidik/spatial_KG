"""Run the hybrid GraphRAG retrieval baseline over the benchmark questions.

Usage (Neo4j running, sample graph + chunks loaded):
    python evaluation/run_hybrid_baseline.py

Saves results to evaluation/results/hybrid_graphrag_results.json.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from retrieval.hybrid_graphrag import answer_with_hybrid_graphrag, close_driver  # noqa: E402

BENCHMARK_PATH = ROOT / "evaluation" / "benchmark_questions.json"
RESULTS_DIR = ROOT / "evaluation" / "results"
RESULTS_PATH = RESULTS_DIR / "hybrid_graphrag_results.json"


def main() -> None:
    with open(BENCHMARK_PATH, encoding="utf-8") as f:
        benchmark = json.load(f)

    results = []
    try:
        for item in benchmark["questions"]:
            result = answer_with_hybrid_graphrag(item["question"], top_k=3)
            result["benchmark_id"] = item["id"]
            result["expected_answer"] = item.get("expected_answer")
            results.append(result)

            print("=" * 78)
            print(f"[{item['id']}] {item['question']}")
            print(f"  Answer : {result['answer']}")
            for c in result["vector_context"]:
                print(f"  Chunk  : [{c['chunk_id']} {c['section']} score={c['score']}]")
            for e in result["graph_evidence"]:
                print(f"  Graph  : ({e['node_label']} id={e['id']}) {e['properties']}")
            for p in result["reasoning_paths"]:
                print(f"  Path   : [{p['path_type']}] {' -> '.join(p['path'])}")
            print(f"  Cypher : {len(result['cypher_used'])} expansion queries used")
    finally:
        close_driver()

    RESULTS_DIR.mkdir(exist_ok=True)
    with open(RESULTS_PATH, "w", encoding="utf-8") as f:
        json.dump({"baseline": "hybrid_graphrag", "results": results}, f, indent=2)
    print("=" * 78)
    print(f"Saved {len(results)} results to {RESULTS_PATH.relative_to(ROOT)}")

    # TODO (Phase 3): score all three baselines against gold evidence (RQ2/RQ3);
    # TODO (Phase 2D): add LLM answer generation on top of this fused evidence.


if __name__ == "__main__":
    main()
