"""LLM provider abstraction (Phase 2D).

Default provider is a deterministic mock so the project runs with no API
key — useful for testing and CI, not scientifically final. Real providers
are selected via the LLM_PROVIDER environment variable and are optional:
their SDKs are imported lazily and are NOT project dependencies yet.

    LLM_PROVIDER=mock        (default)
    LLM_PROVIDER=anthropic   (requires `pip install anthropic` + ANTHROPIC_API_KEY)
    LLM_MODEL=<model-id>     (optional override; provider-specific default used
                              when unset — never hardcoded inside method logic)

TODO (Phase 3C+): OpenAI and Gemini / Vertex AI providers for cross-model
robustness experiments.
"""

import os
import re


class LLMProvider:
    """Minimal provider interface: prompt in, answer text out."""

    name = "base"

    def generate(self, prompt: str) -> str:
        raise NotImplementedError


class MockLLMProvider(LLMProvider):
    """Deterministic mock: composes an answer from the evidence block in the
    prompt, citing the citation ids it finds there.

    This makes the full pipeline runnable and testable offline. It is a
    scaffold for the experiments, not a scientific result.
    """

    name = "mock"

    # Matches evidence headers like "[Graph Evidence G1]" and captures the id.
    _CITATION_RE = re.compile(r"\[(?:Vector|Graph) Evidence ([VG]\d+)\]|\[Reasoning Path (P\d+)\]")

    def generate(self, prompt: str) -> str:
        if "The retrieval system abstained" in prompt:
            vector_ids = re.findall(r"\[Vector Evidence (V\d+)\]", prompt)
            cited = (
                " Only weakly related regulation text was retrieved ("
                + " ".join(f"[{c}]" for c in vector_ids) + ")."
                if vector_ids else ""
            )
            return (
                "The available graph and document evidence is insufficient to "
                "answer this question reliably; I cannot verify the requested "
                f"facts.{cited} (Mock provider: abstention template.)"
            )
        if "Evidence: none" in prompt:
            return (
                "Answering without retrieval: I cannot verify the actual layout. "
                "In general, building codes impose minimum areas and adjacency "
                "rules, but without evidence I cannot state which element (if any) "
                "is non-compliant. (LLM-only baseline, no citations available.)"
            )

        vector_ids, graph_ids, path_ids = [], [], []
        for m in self._CITATION_RE.finditer(prompt):
            cid = m.group(1) or m.group(2)
            if cid.startswith("V"):
                vector_ids.append(cid)
            elif cid.startswith("G"):
                graph_ids.append(cid)
            else:
                path_ids.append(cid)

        if not (vector_ids or graph_ids or path_ids):
            return "The provided evidence is insufficient to answer this question."

        parts = []
        if graph_ids:
            parts.append(
                "Based on the graph evidence "
                + " ".join(f"[{c}]" for c in graph_ids)
                + ", the cited entities and their properties determine the answer."
            )
        if path_ids:
            parts.append(
                "The reasoning path "
                + " ".join(f"[{c}]" for c in path_ids)
                + " connects the affected element to the violated requirement and its clause."
            )
        if vector_ids:
            parts.append(
                "The retrieved regulation text "
                + " ".join(f"[{c}]" for c in vector_ids)
                + " provides the rule context."
            )
        parts.append("(Mock provider: deterministic template over the supplied evidence.)")
        return " ".join(parts)


# Safe default model for the Anthropic provider; override with LLM_MODEL.
DEFAULT_ANTHROPIC_MODEL = "claude-opus-4-8"


class AnthropicLLMProvider(LLMProvider):
    """Claude provider (optional). Requires `pip install anthropic` and
    ANTHROPIC_API_KEY in the environment. Model comes from LLM_MODEL (or the
    explicit `model` argument), falling back to DEFAULT_ANTHROPIC_MODEL."""

    name = "anthropic"

    def __init__(self, model: str | None = None):
        try:
            import anthropic
        except ImportError as exc:
            raise ImportError(
                "LLM_PROVIDER=anthropic requires the `anthropic` package: "
                "pip install anthropic (and set ANTHROPIC_API_KEY). "
                "Use LLM_PROVIDER=mock to run without it."
            ) from exc
        if not os.getenv("ANTHROPIC_API_KEY"):
            raise EnvironmentError(
                "LLM_PROVIDER=anthropic but ANTHROPIC_API_KEY is not set. "
                "Export the key (never commit it), or use LLM_PROVIDER=mock."
            )
        self._client = anthropic.Anthropic()
        self.model = model or os.getenv("LLM_MODEL") or DEFAULT_ANTHROPIC_MODEL

    def generate(self, prompt: str) -> str:
        response = self._client.messages.create(
            model=self.model,
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}],
        )
        return next(b.text for b in response.content if b.type == "text")


# TODO: OpenAILLMProvider (Phase 3C+)
# TODO: GeminiLLMProvider / Vertex AI (Phase 3C+)


_DEFAULT_MODELS = {
    "anthropic": DEFAULT_ANTHROPIC_MODEL,
    "mock": "mock",
}


def get_provider_config() -> dict:
    """Resolve the provider/model that will actually be used, WITHOUT
    constructing a client (no API key required to call this — used for
    metadata and --dry-run reporting, Phase 4B-1).

    Fixes a metadata bug where an unset LLM_MODEL was recorded as `null`
    instead of the concrete fallback model that generation actually uses.
    """
    provider = os.getenv("LLM_PROVIDER", "mock").lower()
    configured_model = os.getenv("LLM_MODEL") or None
    default_model = _DEFAULT_MODELS.get(provider)
    actual_model = configured_model or default_model
    return {
        "provider": provider,
        "actual_model": actual_model,
        "configured_model": configured_model,
        "default_model_used": configured_model is None,
    }


def get_llm_provider() -> LLMProvider:
    """Provider factory driven by the LLM_PROVIDER env var (default: mock)."""
    provider = os.getenv("LLM_PROVIDER", "mock").lower()
    if provider == "mock":
        return MockLLMProvider()
    if provider == "anthropic":
        return AnthropicLLMProvider()
    raise ValueError(
        f"Unknown LLM_PROVIDER '{provider}'. Supported: mock, anthropic."
    )
