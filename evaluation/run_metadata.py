"""Run metadata capture for reproducible evaluation runs (Phase 3C/4B/4B-1)."""

import hashlib
import json
import os
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from config import settings

ROOT = Path(__file__).resolve().parent.parent

# Source files whose content materially affects what a run measures — hashed
# individually so a resume/comparison can detect "the code changed under me"
# even when the git commit lookup fails (e.g. no .git, dirty worktree).
_TRACKED_SOURCE_FILES = [
    "retrieval/hybrid_graphrag.py",
    "retrieval/cypher_retrieval.py",
    "retrieval/vector_rag.py",
    "llm/answer_generation.py",
    "llm/prompt_templates.py",
    "llm/providers.py",
]


def _relative(path: Path) -> str:
    """Path relative to the repo root — avoids leaking absolute local
    machine paths into committed/shared run metadata (Phase 4B-0)."""
    try:
        return str(Path(path).resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


def _git_commit() -> str | None:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True,
            stderr=subprocess.DEVNULL, timeout=10,
        ).strip()
    except Exception:
        return None


def _git_branch() -> str | None:
    try:
        branch = subprocess.check_output(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"], text=True,
            stderr=subprocess.DEVNULL, timeout=10,
        ).strip()
        return branch or None
    except Exception:
        return None


def _git_dirty() -> bool | None:
    """Whether the worktree has uncommitted changes. `None` if this isn't a
    git repo or git isn't available — treated as "unknown", not "clean"."""
    try:
        out = subprocess.check_output(
            ["git", "status", "--porcelain"], text=True,
            stderr=subprocess.DEVNULL, timeout=10,
        )
        return bool(out.strip())
    except Exception:
        return None


def _file_hash(path: Path) -> str | None:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()[:16]
    except Exception:
        return None


def _layout_count(benchmark_path: Path) -> int | None:
    try:
        questions = json.loads(benchmark_path.read_text(encoding="utf-8"))["questions"]
        layouts = {q["layout_id"] for q in questions if q.get("layout_id")}
        return len(layouts)
    except Exception:
        return None


def _corpus_hash() -> str | None:
    corpus_path = (
        ROOT / "data" / "raw" / "regulation_clauses" / "sample_building_requirements.md"
    )
    return _file_hash(corpus_path)


def _prompt_hash() -> str | None:
    """Hash of the prompt-template source — the closest thing this project
    has to a 'prompt version'. Any wording change to the prompts changes
    this hash, which resume-compatibility checks can key off."""
    return _file_hash(ROOT / "llm" / "prompt_templates.py")


def _source_hashes() -> dict:
    return {path: _file_hash(ROOT / path) for path in _TRACKED_SOURCE_FILES}


def _dependency_versions() -> dict:
    """Package versions via importlib.metadata (Phase 4E fix) — reads the
    installed distribution's metadata without importing the package. The
    previous implementation did `importlib.import_module(pkg)` just to read
    `__version__`, which for `sentence_transformers` meant loading the full
    torch/transformers stack (seconds of heavyweight import cost, and a
    potential download/network touch) on every metadata collection call,
    including ones that never otherwise use that library."""
    import importlib.metadata as _metadata

    versions = {}
    for pkg in ("neo4j", "sentence-transformers", "anthropic"):
        key = pkg.replace("-", "_")
        try:
            versions[key] = _metadata.version(pkg)
        except _metadata.PackageNotFoundError:
            versions[key] = None
    return versions


def run_id(prefix: str | None = None) -> str:
    """UTC-timestamp + short git-commit run identifier, e.g.
    `20260803T120000Z_1934b62` (or `20260803T120000Z_nogit` outside a git
    checkout). Follows the same "no absolute paths, git-commit-anchored"
    convention as the rest of this module so run directories/filenames sort
    chronologically and are traceable back to the exact code that produced
    them. `prefix` is prepended with an underscore (e.g. split name) when
    callers want run ids grouped/sortable by split."""
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    commit = _git_commit()
    short_commit = commit[:7] if commit else "nogit"
    stem = f"{ts}_{short_commit}"
    return f"{prefix}_{stem}" if prefix else stem


def collect_run_metadata(benchmark_path: Path, n_questions: int,
                         environment_warnings: list[str] | None = None) -> dict:
    """`environment_warnings` (Phase 4E): caller-supplied list of non-fatal
    environment conditions that affect how this run's numbers should be
    read — e.g. "Neo4j unavailable, live-graph checks skipped" or
    "tests/phase4b1_test_* ignored (permission denied)". Kept as free-text
    strings (not a fixed enum) since new callers should be able to add a
    warning without needing a schema change here."""
    all_questions = None
    try:
        all_questions = len(
            json.loads(benchmark_path.read_text(encoding="utf-8"))["questions"]
        )
    except Exception:
        pass

    try:
        from retrieval.embedding_utils import DEFAULT_MODEL as _EMBEDDING_MODEL
    except Exception:
        _EMBEDDING_MODEL = None
    try:
        from kg_builder.document_ingestion import VECTOR_INDEX_NAME as _VECTOR_INDEX
    except Exception:
        _VECTOR_INDEX = None

    try:
        from llm.providers import get_provider_config
        provider_config = get_provider_config()
    except Exception:
        provider_config = {
            "provider": os.getenv("LLM_PROVIDER", "mock"),
            "actual_model": os.getenv("LLM_MODEL") or None,
            "configured_model": os.getenv("LLM_MODEL") or None,
            "default_model_used": not os.getenv("LLM_MODEL"),
        }

    return {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "git_commit": _git_commit(),
        "git_branch": _git_branch(),
        "git_worktree_dirty": _git_dirty(),
        "environment_warnings": list(environment_warnings) if environment_warnings else [],
        # llm_model kept for backward compatibility with earlier result
        # files; llm_model_actual/llm_model_configured are the fields that
        # should be used going forward (Phase 4B-1: an unset LLM_MODEL was
        # previously recorded as `null` instead of the concrete fallback).
        "llm_provider": provider_config["provider"],
        "llm_model": provider_config["actual_model"],
        "llm_model_actual": provider_config["actual_model"],
        "llm_model_configured": provider_config["configured_model"],
        "llm_model_default_used": provider_config["default_model_used"],
        "benchmark_file": _relative(benchmark_path),
        "benchmark_file_hash": _file_hash(benchmark_path),
        "regulation_corpus_hash": _corpus_hash(),
        "prompt_hash": _prompt_hash(),
        "source_hashes": _source_hashes(),
        "n_benchmark_questions": n_questions,
        "n_benchmark_questions_total": all_questions,
        "is_partial_run": (
            all_questions is not None and n_questions < all_questions
        ),
        "layout_count": _layout_count(benchmark_path),
        "embedding_model": _EMBEDDING_MODEL,
        "vector_index_name": _VECTOR_INDEX,
        "dependency_versions": _dependency_versions(),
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
                      extra: dict | None = None,
                      environment_warnings: list[str] | None = None) -> dict:
    metadata = collect_run_metadata(benchmark_path, n_questions,
                                    environment_warnings=environment_warnings)
    if extra:
        metadata.update(extra)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)
    return metadata
