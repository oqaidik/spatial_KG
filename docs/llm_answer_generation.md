# Evidence-Grounded LLM Answer Generation (Phase 2D)

## Why generation is separated from retrieval

Phases 2A–2C produce deterministic, auditable retrieval results. Phase 2D adds generation as a **separate layer** so the experiments can vary one thing at a time: the same retrieval trace can be answered by different providers, and the same provider can be fed by different retrieval strategies. This isolation is what makes the RQ2/RQ3 comparison (LLM-only vs. vector+LLM vs. Cypher+LLM vs. hybrid+LLM) clean.

## Why evidence formatting matters

`llm/evidence_formatter.py` converts retrieval outputs into compact blocks with **stable citation ids** — `V1..` for vector chunks, `G1..` for graph nodes, `P1..` for reasoning paths — and returns a machine-readable citation map alongside the prompt text. The ids are the contract between retrieval, generation, and evaluation: the prompt demands them, the answer carries them, and the checker verifies them.

## Why citations are required

Grounded generation is only auditable if claims are traceable. The hybrid prompt (`llm/prompt_templates.py`) enforces: use only provided evidence, no outside knowledge, admit insufficiency, cite every factual claim as `[V1]`/`[G2]`/`[P1]`, never invent rooms/requirements/thresholds. Citation ids make claim-level verification mechanical rather than interpretive.

## What faithfulness means here

An answer is faithful when **every claim it makes is supported by evidence it cites**. `evaluation/faithfulness_checks.py` implements the first automatic layer: citations present, cited ids exist in the map, no unknown ids, LLM-only answers don't pretend to have evidence, and answers that ignore available evidence are flagged. Phase 3 extends this to claim-level checking (split the answer into claims; verify each against the cited item) — the RQ4 measurement.

## Why LLM-only is a weak but necessary baseline

LLM-only cannot know the sample layout — any specific claim it makes about the bedroom is definitionally ungrounded. It is still required: it establishes the floor that retrieval conditions must beat (RQ2), and its hallucination rate is the reference point for RQ4. The prompt forces honesty ("Evidence: none"; do not pretend to have inspected the layout).

## Support for the research questions

- **RQ2**: condition 2 vs. condition 4 isolates what graph evidence adds to generation over text-only RAG.
- **RQ3**: conditions 2–4 share the LLM and prompt rules; only retrieval varies.
- **RQ4**: the citation contract + faithfulness checker quantify whether graph grounding reduces unsupported claims.

## Current limitation: mock provider by default

`LLM_PROVIDER=mock` (default) is a deterministic template over the supplied evidence — it makes the pipeline runnable offline and in CI, but its outputs are scaffolding, not results. Set `LLM_PROVIDER=anthropic` (with `pip install anthropic` and `ANTHROPIC_API_KEY`) for real generation; OpenAI/Gemini providers are Phase 3 TODOs. All paper-facing numbers must come from real providers.
