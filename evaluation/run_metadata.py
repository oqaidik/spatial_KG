"""Run metadata capture for reproducible evaluation runs (Phase 3C)."""

import json
import os
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from config import settings


def _git_commit() -> str | None:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True,
            stderr=subprocess.DEVNULL, timeout=10,
        ).strip()
    except Exception:
        return None


def collect_run_metadata(benchmark_path: Path, n_questions: int) -> dict:
    return {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "git_commit": _git_commit(),
        "llm_provider": os.getenv("LLM_PROVIDER", "mock"),
        "llm_model": os.getenv("LLM_MODEL") or None,
        "benchmark_file": str(benchmark_path),
        "n_benchmark_questions": n_questions,
        "config": {
            "HYBRID_CONFIDENCE_THRESHOLD": settings.HYBRID_CONFIDENCE_THRESHOLD,
            "HYBRID_PARTIAL_THRESHOLD": settings.HYBRID_PARTIAL_THRESHOLD,
            "VECTOR_SCORE_THRESHOLD": settings.VECTOR_SCORE_THRESHOLD,
            "ENABLE_HYBRID_ABSTENTION": settings.ENABLE_HYBRID_ABSTENTION,
        },
        "python_version": sys.version,
        "platform": platform.platform(),
    }


def save_run_metadata(path: Path, benchmark_path: Path, n_questions: int,
                      extra: dict | None = None) -> dict:
    metadata = collect_run_metadata(benchmark_path, n_questions)
    if extra:
        metadata.update(extra)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)
    return metadata
