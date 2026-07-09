"""Run the hybrid GraphRAG + LLM condition over the benchmark questions."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from evaluation.llm_baseline_runner import run_llm_baseline  # noqa: E402
from llm.answer_generation import answer_with_hybrid_llm  # noqa: E402
from retrieval.hybrid_graphrag import close_driver  # noqa: E402

if __name__ == "__main__":
    try:
        run_llm_baseline(
            "hybrid_graphrag_llm", answer_with_hybrid_llm, "hybrid_llm_results.json"
        )
    finally:
        close_driver()
