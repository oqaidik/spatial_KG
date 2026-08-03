"""Phase 4E: prove the mock/default provider path never touches the
`anthropic` SDK — i.e. no accidental paid-provider call can happen when
LLM_PROVIDER is unset or set to "mock". `llm/providers.py` imports
`anthropic` lazily inside `AnthropicLLMProvider.__init__` specifically so
this is possible to guarantee; this test locks that contract in.
"""

import sys

import pytest

from llm.providers import MockLLMProvider, get_llm_provider, get_provider_config


def test_default_provider_is_mock(monkeypatch):
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    provider = get_llm_provider()
    assert isinstance(provider, MockLLMProvider)


def test_anthropic_module_not_imported_when_provider_unset(monkeypatch):
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    sys.modules.pop("anthropic", None)

    get_llm_provider()

    assert "anthropic" not in sys.modules, (
        "instantiating the default/mock provider must never import the "
        "anthropic SDK"
    )


def test_anthropic_module_not_imported_when_provider_explicitly_mock(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    sys.modules.pop("anthropic", None)

    get_llm_provider()

    assert "anthropic" not in sys.modules


def test_mock_provider_generate_makes_no_network_call(monkeypatch):
    """Sanity check that MockLLMProvider.generate is pure string logic (no
    requests/httpx/socket usage) by asserting it produces a deterministic
    answer from a prompt with no network access implied — this is a
    behavioral smoke test, not a network-sandboxing enforcement mechanism."""
    provider = MockLLMProvider()
    answer = provider.generate("Evidence: none\n\nQuestion: anything?")
    assert isinstance(answer, str)
    assert "LLM-only baseline" in answer


def test_get_provider_config_never_constructs_a_client(monkeypatch):
    """get_provider_config() is documented as safe to call with no API key —
    verify it doesn't require ANTHROPIC_API_KEY even when LLM_PROVIDER is
    (hypothetically) anthropic, since it must only report config, not
    connect."""
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    config = get_provider_config()  # must not raise
    assert config["provider"] == "anthropic"
    monkeypatch.delenv("LLM_PROVIDER", raising=False)


def test_anthropic_provider_requires_api_key_and_is_not_constructed_by_default(monkeypatch):
    from llm.providers import AnthropicLLMProvider

    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    # If the `anthropic` package isn't installed, construction fails with
    # ImportError before it even gets to check for an API key; if it IS
    # installed, it must still refuse to construct without a key. Either
    # way, no client gets constructed with no key present.
    with pytest.raises((EnvironmentError, ImportError)):
        AnthropicLLMProvider()
