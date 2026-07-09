"""Run the LLM-only baseline (no retrieval) over the benchmark questions."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from evaluation.llm_baseline_runner import run_llm_baseline  # noqa: E402
from llm.answer_generation import answer_llm_only  # noqa: E402

if __name__ == "__main__":
    run_llm_baseline("llm_only", answer_llm_only, "llm_only_results.json")
