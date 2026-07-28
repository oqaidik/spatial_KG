"""Hybrid GraphRAG contribution ablations (Phase 4B-0, offline, no LLM).

Codex audit: the project claims hybrid fusion (vector + graph) beats either
modality alone, but had no ablation isolating *which component* of the
fusion pipeline actually drives that result. This script re-runs retrieval
over the dev split with individual pipeline components disabled, so the
contribution of vector retrieval, MENTIONS-based anchoring, graph expansion,
and the violation-topic fallback can each be measured directly.

Variants:
    full_hybrid            — unmodified pipeline (baseline)
    vector_disabled        — no vector retrieval (chunks=[]); anchoring and
                              graph expansion still run from question-text
                              keywords alone
    graph_disabled         — vector retrieval runs, but graph expansion is
                              skipped entirely (no Cypher evidence/paths)
    mentions_disabled      — vector retrieval runs, but MENTIONS-based
                              requirement anchoring is disabled (forces the
                              violation-topic fallback path when applicable)
    shuffled_chunks        — the top-k chunk *set* is replaced with a fixed
                              random sample from the full corpus, ignoring
                              vector similarity, to test whether retrieval
                              relevance (not just chunk presence) matters
    question_keywords_only — no vector retrieval AND no violation-topic
                              fallback: evidence only reachable via a room
                              name appearing verbatim in the question
    no_violation_fallback  — full pipeline minus the VIOLATION_TOPICS
                              fallback query (Q_ALL_VIOLATIONS)

Usage:
    python evaluation/run_hybrid_ablation.py

Outputs:
    evaluation/results/hybrid_ablation_results.json
    evaluation/results/hybrid_ablation_table.csv
    evaluation/results/hybrid_ablation_summary.md
"""

import csv
import json
import random
import sys
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from evaluation.abstention_metrics import (  # noqa: E402
    compute_abstention_metrics,
    is_abstention,
    is_unanswerable,
)
from evaluation.retrieval_metrics import compute_retrieval_metrics  # noqa: E402
from evaluation.run_metadata import collect_run_metadata  # noqa: E402

BENCHMARK_PATH = ROOT / "evaluation" / "benchmark_questions.json"
RESULTS_DIR = ROOT / "evaluation" / "results"

VARIANTS = [
    "full_hybrid", "vector_disabled", "graph_disabled", "mentions_disabled",
    "shuffled_chunks", "question_keywords_only", "no_violation_fallback",
]

METRIC_KEYS = ["evidence_precision", "evidence_recall", "evidence_f1",
              "reasoning_path_hit_rate"]


def _avg(values):
    vals = [float(v) for v in values if v is not None]
    return round(mean(vals), 4) if vals else None


def _corpus_chunk_pool() -> list[dict]:
    from kg_builder.document_ingestion import CORPUS_PATH, parse_clauses
    from retrieval.embedding_utils import embed_texts

    chunks = parse_clauses(CORPUS_PATH.read_text(encoding="utf-8"))
    embeddings = embed_texts([c["text"] for c in chunks])
    for c, emb in zip(chunks, embeddings):
        c["_embedding"] = emb
    return chunks


def _run_variant(variant: str, question: str, layout_id: str | None,
                 top_k: int, chunk_pool: list[dict], rng: random.Random) -> dict:
    from retrieval.hybrid_graphrag import (
        anchor_entities,
        expand_graph,
        retrieve_relevant_chunks,
        score_retrieval_confidence,
    )

    use_vector = variant not in ("vector_disabled", "question_keywords_only")
    use_mentions = variant != "mentions_disabled"
    use_graph = variant != "graph_disabled"
    use_fallback = variant not in ("no_violation_fallback", "question_keywords_only")

    if variant == "shuffled_chunks":
        sample = rng.sample(chunk_pool, min(top_k, len(chunk_pool)))
        chunks = [
            {"chunk_id": c["chunk_id"], "section": c["section"],
             "text": c["text"], "score": 0.5}
            for c in sample
        ]
    elif use_vector:
        chunks = retrieve_relevant_chunks(question, top_k=top_k)
    else:
        chunks = []

    anchors = anchor_entities(question, chunks if use_mentions else [])
    if not use_mentions:
        # Preserve room/topic anchoring (question-text keywords), only
        # remove the MENTIONS-derived requirement anchors.
        anchors = {**anchors, "requirements": []}

    if use_graph:
        expansion = expand_graph(anchors, layout_id=layout_id,
                                 use_violation_fallback=use_fallback)
    else:
        expansion = {"graph_evidence": [], "reasoning_paths": [], "cypher_used": []}

    confidence = score_retrieval_confidence(chunks, anchors, expansion)
    return {
        "graph_evidence": expansion["graph_evidence"],
        "reasoning_paths": expansion["reasoning_paths"],
        "vector_context": [
            {"chunk_id": c["chunk_id"], "score": c.get("score", 0.0),
             "section": c.get("section", ""), "text": c.get("text", "")}
            for c in chunks
        ],
        "retrieval_confidence": confidence,
        "answer": "" if confidence["decision"] != "insufficient_evidence" else
                  "The available evidence is insufficient to answer this question.",
    }


def evaluate_variant(variant: str, questions: list[dict], chunk_pool: list[dict]) -> dict:
    per_question = []
    abstention_records = []
    counts = []
    for q in questions:
        rng = random.Random(f"{variant}:{q['question_id']}")  # deterministic
        try:
            result = _run_variant(variant, q["question"], q.get("layout_id"),
                                  3, chunk_pool, rng)
        except Exception as exc:
            result = {"error": f"{type(exc).__name__}: {exc}"}
        if "error" in result:
            metrics = compute_retrieval_metrics(q["gold_evidence"], {})
        else:
            metrics = compute_retrieval_metrics(q["gold_evidence"], result)
        per_question.append(metrics)
        counts.append(metrics["counts"])
        abstention_records.append({
            "unanswerable": is_unanswerable(q),
            "abstained": is_abstention(result, result.get("answer", "")) if "error" not in result else False,
        })

    tp = sum(c["true_positives"] for c in counts)
    retrieved = sum(c["retrieved"] for c in counts)
    gold = sum(c["gold"] for c in counts)
    micro_p = tp / retrieved if retrieved else None
    micro_r = tp / gold if gold else None
    micro_f1 = (
        round(2 * micro_p * micro_r / (micro_p + micro_r), 4)
        if micro_p is not None and micro_r is not None and (micro_p + micro_r) > 0
        else (0.0 if micro_p is not None and micro_r is not None else None)
    )

    aggregates = {k: _avg(r.get(k) for r in per_question) for k in METRIC_KEYS}
    aggregates["micro_f1"] = micro_f1
    return {
        "aggregates": aggregates,
        "abstention": compute_abstention_metrics(abstention_records),
    }


def main() -> None:
    with open(BENCHMARK_PATH, encoding="utf-8") as f:
        all_questions = json.load(f)["questions"]
    questions = [q for q in all_questions if q.get("split", "dev") == "dev"]
    print(f"Loaded {len(questions)} dev-split questions; running "
          f"{len(VARIANTS)} hybrid ablation variants.")

    chunk_pool = _corpus_chunk_pool()

    rows = []
    try:
        for variant in VARIANTS:
            print(f"  {variant} ...")
            metrics = evaluate_variant(variant, questions, chunk_pool)
            rows.append({"variant": variant, **metrics["aggregates"],
                        **{f"abstention_{k}": v for k, v in metrics["abstention"].items()}})
    finally:
        from retrieval.cypher_retrieval import close_driver as close_cypher
        from retrieval.vector_rag import close_driver as close_vector

        close_cypher()
        close_vector()

    RESULTS_DIR.mkdir(exist_ok=True)
    metadata = collect_run_metadata(BENCHMARK_PATH, len(questions))
    with open(RESULTS_DIR / "hybrid_ablation_results.json", "w", encoding="utf-8") as f:
        json.dump({"run_metadata": metadata, "variants": rows}, f, indent=2)

    fieldnames = list(rows[0].keys())
    with open(RESULTS_DIR / "hybrid_ablation_table.csv", "w", newline="",
              encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    fmt = lambda v: "-" if v is None else f"{v}"  # noqa: E731
    show = ["variant"] + METRIC_KEYS + ["micro_f1", "abstention_correct_abstention_rate",
                                        "abstention_over_answer_rate"]
    lines = [
        "# Hybrid GraphRAG Contribution Ablation (Phase 4B-0)",
        "",
        f"Dev-split questions: {len(questions)}. Deterministic retrieval only "
        "(no LLM). Each variant disables one pipeline component relative to "
        "`full_hybrid`; a large drop from `full_hybrid` on a metric is "
        "evidence that component contributes to it.",
        "",
        "| " + " | ".join(show) + " |",
        "|" + "---|" * len(show),
    ]
    for row in rows:
        lines.append("| " + " | ".join(fmt(row.get(k)) for k in show) + " |")

    baseline = rows[0]
    lines += ["", "## Reading the deltas", ""]
    for row in rows[1:]:
        deltas = []
        for k in ("evidence_f1", "reasoning_path_hit_rate", "micro_f1"):
            b, v = baseline.get(k), row.get(k)
            if b is not None and v is not None:
                deltas.append(f"{k}: {round(v - b, 4):+}")
        lines.append(f"- **{row['variant']}** vs full_hybrid: " + ", ".join(deltas))

    lines += [
        "",
        "## Limitations",
        "",
        "- Run over the dev split only (avoids leaking test/stress results "
        "into a component-selection decision).",
        "- Deterministic retrieval metrics only; does not measure the "
        "downstream effect on LLM-generated answers or claim faithfulness "
        "(requires a real-provider run over these same variants).",
        "- `shuffled_chunks` uses a fixed per-question seed for "
        "reproducibility, not multiple random draws — treat as indicative, "
        "not a confidence interval.",
    ]
    (RESULTS_DIR / "hybrid_ablation_summary.md").write_text(
        "\n".join(lines), encoding="utf-8"
    )
    print("Wrote hybrid_ablation_{results.json,table.csv,summary.md}.")


if __name__ == "__main__":
    main()
