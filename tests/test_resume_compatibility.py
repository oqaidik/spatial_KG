"""Tests for real-provider resume-cache compatibility checks (Phase 4B-0/4B-1)."""

from evaluation.run_real_provider_evaluation import BENCHMARK_PATH, _compatible_run
from evaluation.run_metadata import collect_run_metadata


def _clear_env(monkeypatch):
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    monkeypatch.delenv("LLM_MODEL", raising=False)


def test_matching_config_is_compatible(monkeypatch):
    _clear_env(monkeypatch)
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("LLM_MODEL", "claude-x")

    prior = collect_run_metadata(BENCHMARK_PATH, 5)
    prior["split"] = "test"
    ok, reason = _compatible_run(prior, "test")
    assert ok, reason


def test_different_model_is_incompatible(monkeypatch):
    _clear_env(monkeypatch)
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("LLM_MODEL", "claude-old")

    prior = collect_run_metadata(BENCHMARK_PATH, 5)
    prior["split"] = "test"

    monkeypatch.setenv("LLM_MODEL", "claude-new")
    ok, reason = _compatible_run(prior, "test")
    assert not ok
    assert "llm_model_actual" in reason


def test_different_provider_is_incompatible(monkeypatch):
    _clear_env(monkeypatch)
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")

    prior = collect_run_metadata(BENCHMARK_PATH, 5)
    prior["split"] = "test"

    monkeypatch.setenv("LLM_PROVIDER", "openai")
    ok, reason = _compatible_run(prior, "test")
    assert not ok
    assert "llm_provider" in reason


def test_different_split_is_incompatible(monkeypatch):
    _clear_env(monkeypatch)
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")

    prior = collect_run_metadata(BENCHMARK_PATH, 5)
    prior["split"] = "dev"

    ok, reason = _compatible_run(prior, "test")
    assert not ok
    assert "split" in reason


def test_different_threshold_config_is_incompatible(monkeypatch):
    _clear_env(monkeypatch)
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    from config import settings

    prior = collect_run_metadata(BENCHMARK_PATH, 5)
    prior["split"] = "test"
    original = settings.HYBRID_CONFIDENCE_THRESHOLD
    try:
        settings.HYBRID_CONFIDENCE_THRESHOLD = original + 0.05
        ok, reason = _compatible_run(prior, "test")
        assert not ok
        assert "threshold" in reason
    finally:
        settings.HYBRID_CONFIDENCE_THRESHOLD = original


def test_unset_model_records_concrete_fallback_not_null(monkeypatch):
    _clear_env(monkeypatch)
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")

    metadata = collect_run_metadata(BENCHMARK_PATH, 5)
    assert metadata["llm_model_actual"] is not None
    assert metadata["llm_model_configured"] is None
    assert metadata["llm_model_default_used"] is True
    # Backward-compatible field must also carry the concrete fallback.
    assert metadata["llm_model"] == metadata["llm_model_actual"]
