"""Provider-failure handling (Phase 4B-1): a failed API call must mark the
run incomplete and be excluded from metric aggregates, not silently
aggregated as a normal answer."""

import json
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

import evaluation.run_real_provider_evaluation as rpe


@pytest.fixture
def tmp_path():
    """Local replacement for pytest's `tmp_path` fixture: the sandboxed test
    environment denies access to the default AppData temp base pytest uses
    for numbered tmp dirs, so create/clean up our own under the repo."""
    d = Path(tempfile.mkdtemp(prefix="phase4b1_test_", dir=str(Path(__file__).resolve().parent)))
    try:
        yield d
    finally:
        shutil.rmtree(d, ignore_errors=True)


def _fake_ok(question, layout_id=None):
    return {"question": question, "generated_answer": "ok", "citations": {}}


def _fake_fail(question, layout_id=None):
    raise RuntimeError("simulated provider timeout")


def test_failed_call_excluded_from_aggregates_and_marks_run_incomplete(
    tmp_path, monkeypatch
):
    out_dir = tmp_path / "real_provider"
    monkeypatch.setattr(rpe, "OUT_DIR", out_dir)
    monkeypatch.setattr(rpe, "RESULTS_PATH", out_dir / "real_provider_results.json")
    monkeypatch.setattr(rpe, "_method_names", lambda: ["llm_only"])
    monkeypatch.setitem(rpe.METHODS, "llm_only", _fake_fail)
    monkeypatch.setattr(rpe, "LLM_METHODS", {"llm_only"})

    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "dummy-not-used")
    monkeypatch.setattr(rpe, "_check_env", lambda provider: [])

    monkeypatch.setattr(
        sys, "argv", ["run_real_provider_evaluation.py", "--split", "diagnostic", "--limit", "2"]
    )

    import retrieval.cypher_retrieval as cypher_mod
    import retrieval.vector_rag as vector_mod
    monkeypatch.setattr(cypher_mod, "close_driver", lambda: None)
    monkeypatch.setattr(vector_mod, "close_driver", lambda: None)

    rpe.main()

    results = json.loads((out_dir / "real_provider_results.json").read_text(encoding="utf-8"))
    assert results["run_metadata"]["run_status"] == "incomplete"
    assert results["run_metadata"]["n_failed_answers"] == 2
    assert results["run_metadata"]["n_completed_answers"] == 0
    assert results["methods"]["llm_only"]["n_failed"] == 2
    # Failed calls must not appear as scored per_question records.
    assert results["methods"]["llm_only"]["per_question"] == []
    for output in results["raw"]["llm_only"]:
        assert output["failed"] is True
        assert "error" in output["result"]


def test_successful_call_is_complete_and_scored(tmp_path, monkeypatch):
    out_dir = tmp_path / "real_provider"
    monkeypatch.setattr(rpe, "OUT_DIR", out_dir)
    monkeypatch.setattr(rpe, "RESULTS_PATH", out_dir / "real_provider_results.json")
    monkeypatch.setattr(rpe, "_method_names", lambda: ["llm_only"])
    monkeypatch.setitem(rpe.METHODS, "llm_only", _fake_ok)
    monkeypatch.setattr(rpe, "LLM_METHODS", {"llm_only"})

    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "dummy-not-used")
    monkeypatch.setattr(rpe, "_check_env", lambda provider: [])

    monkeypatch.setattr(
        sys, "argv", ["run_real_provider_evaluation.py", "--split", "diagnostic", "--limit", "1"]
    )

    import retrieval.cypher_retrieval as cypher_mod
    import retrieval.vector_rag as vector_mod
    monkeypatch.setattr(cypher_mod, "close_driver", lambda: None)
    monkeypatch.setattr(vector_mod, "close_driver", lambda: None)

    rpe.main()

    results = json.loads((out_dir / "real_provider_results.json").read_text(encoding="utf-8"))
    assert results["run_metadata"]["run_status"] == "complete"
    assert results["run_metadata"]["n_failed_answers"] == 0
    assert results["run_metadata"]["n_completed_answers"] == 1
