# Real-Provider Experiments (Phase 3C)

## Mock vs. real provider

The **mock provider** (`LLM_PROVIDER=mock`, the default) is a deterministic template over the retrieved evidence. It exists so the entire pipeline — retrieval, generation, citations, metrics — runs offline and in CI, and so evaluation code can be developed without token costs. Its numbers are **scaffolding**: they validate the plumbing, not the science. **Real-provider** runs replace the template with an actual LLM answering under the same strict grounding prompts; only those numbers belong in the paper.

## Configuring a real provider

Set environment variables (never commit them; `.env` is gitignored):

```powershell
$env:LLM_PROVIDER="anthropic"
$env:LLM_MODEL="your_model_name_here"     # optional; provider default used if empty
$env:ANTHROPIC_API_KEY="your_api_key_here"
```

The model is never hardcoded in method logic — it comes from `LLM_MODEL`, falling back to a single documented default constant in `llm/providers.py`. Missing package or key produces a clear error, not a silent fallback.

## Run a smoke test first

Always start with 5 questions to verify configuration and estimate cost:

```bash
python evaluation/run_real_provider_evaluation.py --limit 5
```

Then the full benchmark:

```bash
python evaluation/run_real_provider_evaluation.py --limit 30
```

The script refuses to run with `LLM_PROVIDER=mock` (use `run_full_evaluation.py` for offline sweeps). It runs only the four LLM conditions (llm_only, vector_rag_llm, cypher_llm, hybrid_graphrag_llm) and writes to `evaluation/results/real_provider/`.

## Interpreting claim-level faithfulness

Answers are split into sentence-level claims (`evaluation/claim_extraction.py`) and each claim is scored (`evaluation/claim_faithfulness.py`):

- **cited_claim_rate** — fraction of claims carrying at least one citation. Higher is better for grounded conditions.
- **unknown_citation_rate** — claims citing ids that don't exist in the evidence: direct evidence hallucination.
- **high_risk_claim_rate** — the key RQ4 number: claims asserting domain facts (rooms, thresholds, relationships) without citation while evidence was available.
- **abstention_claim_rate** — claims that state insufficiency; should be high on unanswerable questions and low elsewhere.

These are deterministic surface heuristics. They catch citation bookkeeping failures and obvious ungrounded assertions; they do **not** verify that a cited item semantically supports the claim. Treat them as a lower bound on hallucination, and pair headline results with a human-validated sample (planned LLM-as-judge step).

## Reproducibility: why metadata is stored

Every run writes `run_metadata.json`: timestamp, git commit, provider, model, benchmark file and size, all abstention thresholds, Python version, and platform. LLM results are not interpretable without knowing exactly which model and configuration produced them — reviewers will ask, and re-runs must be comparable. Keep the metadata file with any result table you report.

## Why API keys must never be committed

Keys grant billable and potentially abusable access. `.env` is gitignored; only `.env.example` (with empty placeholders) is tracked. If a key is ever committed, revoke it immediately — removing the commit does not un-leak it.
