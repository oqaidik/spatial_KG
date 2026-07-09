"""Evaluation harness for retrieval strategies (Phase 3 — placeholder).

TODO:
- Load benchmark_questions.json
- Run each question through vector-only, Cypher-only, and hybrid GraphRAG
- Compute answer accuracy, retrieval precision/recall vs. gold evidence,
  and faithfulness/hallucination rate (RQ2-RQ4)
- Write results to data/processed/ for analysis
"""

import json
from pathlib import Path

BENCHMARK_PATH = Path(__file__).parent / "benchmark_questions.json"


def load_benchmark() -> dict:
    with open(BENCHMARK_PATH, encoding="utf-8") as f:
        return json.load(f)


def main() -> None:
    benchmark = load_benchmark()
    print(f"Loaded {len(benchmark['questions'])} benchmark questions.")
    print("Evaluation pipelines are planned for Phase 3 (see docs/evaluation_plan.md).")


if __name__ == "__main__":
    main()
