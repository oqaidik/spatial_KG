"""Phase 4E additions to evaluation/run_metadata.py: git_branch,
environment_warnings, run_id(), and the importlib.metadata-based
dependency_versions fix (no longer imports sentence_transformers just to
read its version)."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BENCHMARK_PATH = ROOT / "evaluation" / "benchmark_questions.json"

from evaluation.run_metadata import collect_run_metadata, run_id


def test_collect_run_metadata_has_git_branch_field():
    metadata = collect_run_metadata(BENCHMARK_PATH, 1)
    assert "git_branch" in metadata


def test_collect_run_metadata_default_environment_warnings_is_empty_list():
    metadata = collect_run_metadata(BENCHMARK_PATH, 1)
    assert metadata["environment_warnings"] == []


def test_collect_run_metadata_passes_through_environment_warnings():
    metadata = collect_run_metadata(
        BENCHMARK_PATH, 1, environment_warnings=["Neo4j unavailable"]
    )
    assert metadata["environment_warnings"] == ["Neo4j unavailable"]


def test_run_id_is_stable_shape_and_sortable():
    rid_a = run_id()
    rid_b = run_id()
    assert rid_a.count("_") >= 1
    # UTC-timestamp prefix means later calls sort >= earlier calls
    assert rid_b >= rid_a


def test_run_id_prefix_is_prepended():
    rid = run_id(prefix="dev")
    assert rid.startswith("dev_")


def test_dependency_versions_does_not_import_sentence_transformers():
    """The old implementation called `importlib.import_module(pkg)` to read
    __version__, which for sentence_transformers meant loading the full
    torch/transformers stack just for a metadata read. The fixed version
    must use importlib.metadata instead and must not have imported the
    package as a side effect of reading its version."""
    sys.modules.pop("sentence_transformers", None)
    metadata = collect_run_metadata(BENCHMARK_PATH, 1)
    assert "sentence_transformers" in metadata["dependency_versions"]
    assert "sentence_transformers" not in sys.modules, (
        "reading the dependency version must not import the package"
    )
