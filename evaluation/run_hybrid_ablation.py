"""Hybrid GraphRAG contribution ablations (Phase 4E rewrite of Phase 4B-0).

DECISION LOG (Phase 4E): the Phase 4E spec asks for a `run_hybrid_ablation.py`
with a materially different variant set, split restriction, and metrics
scope than the Phase 4B-0 script this replaces. Two options were
considered: (a) rewrite this file in place, renaming/remapping the old
variants onto the new names, or (b) leave the old script untouched and add
a new module alongside it. Chosen: (a). Reasons: `grep -rn
run_hybrid_ablation` across the repo found only this file, its own
docstring comment in `retrieval/hybrid_graphrag.py` (a comment, not an
import), and `tests/test_phase_4b1.py::test_variant_list_is_stable_and_nonempty`
which only asserts `VARIANTS` is nonempty and contains `full_hybrid` — no
other module imports this file's functions, so nothing breaks by changing
their names/behavior. The Phase 4E spec explicitly frames this as
"evaluation/run_hybrid_ablation.py (new script)" at this exact path, so (a)
matches user intent better than parking a second, harder-to-discover
ablation script next to it. `test_phase_4b1.py` is updated in the same
change: `full_hybrid` -> `full_hybrid_graphrag`.

Old -> new variant mapping (conceptual, not literal renames — the new
variants are Phase 4E's, not a 1:1 port):
    full_hybrid            -> full_hybrid_graphrag
    vector_disabled         ~ graph_only_with_entity_linking (graph-only,
                              but the new variant explicitly keeps
                              entity-linking-based anchoring on)
    graph_disabled           ~ vector_only_retrieval
    mentions_disabled        -> hybrid_without_entity_linking
    no_violation_fallback    -> hybrid_without_causal_paths (both remove the
                              violation/causal-evidence layer, though via
                              different mechanisms — see `_run_variant`)
    question_keywords_only  (dropped: subsumed by cypher_only_retrieval +
                              vector_only_retrieval, which isolate the same
                              "graph vs vector alone" question more cleanly)
    shuffled_chunks          (dropped: was a modality-relevance control, not
                              a named component in the Phase 4E spec's
                              variant list; can be reintroduced if needed)
New in Phase 4E: cypher_only_retrieval (direct Cypher baseline, not the
hybrid pipeline's graph-expansion path), hybrid_without_vector_chunks (kept
as an explicit rename of the old vector_disabled semantics, now applied to
the hybrid pipeline specifically rather than standing in for
"graph-only").

Offline / no-LLM, deterministic retrieval only (same as Phase 4B-0). Never
runs over the `test` split (hard rejected below) — dev/diagnostic/stress
only, since running an ablation over a benchmark split doubles as
inspecting it.

Variants:
    vector_only_retrieval        — vector retrieval only, no graph at all
    cypher_only_retrieval        — direct Cypher/graph retrieval only
                                    (retrieval.cypher_retrieval), no vector
                                    chunks, no hybrid anchoring/expansion
    graph_only_with_entity_linking — hybrid pipeline's graph expansion only
                                    (entity-linking-based anchoring kept),
                                    vector retrieval disabled
    hybrid_without_entity_linking — full hybrid pipeline, but MENTIONS-based
                                    requirement anchoring disabled
    hybrid_without_vector_chunks — full hybrid pipeline, vector chunks
                                    disabled (chunks=[])
    hybrid_without_causal_paths  — full hybrid pipeline, but Violation-node
                                    evidence/paths stripped post-retrieval
                                    (isolates the causal/violation-evidence
                                    layer's contribution)
    full_hybrid_graphrag         — unmodified pipeline (baseline)

Usage:
    python evaluation/run_hybrid_ablation.py --split dev
    python evaluation/run_hybrid_ablation.py --split diagnostic
    python evaluation/run_hybrid_ablation.py --split stress

`--split test` is rejected (ValueError) — the held-out test split is
currently empty/pending (Phase 4D/4E) and must never be touched by
ablation/tuning runs.

Outputs (Phase 4E — versioned by run_id, not flat):
    evaluation/results/ablation/<run_id>/results.json
    evaluation/results/ablation/<run_id>/table.csv
    evaluation/results/ablation/<run_id>/summary.md
"""

import argparse
import csv
import json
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
from evaluation.causal_metrics import compute_causal_metrics  # noqa: E402
from evaluation.retrieval_metrics import compute_retrieval_metrics  # noqa: E402
from evaluation.run_metadata import collect_run_metadata, run_id as _make_run_id  # noqa: E402

BENCHMARK_PATH = ROOT / "evaluation" / "benchmark_questions.json"
RESULTS_DIR = ROOT / "evaluation" / "results" / "ablation"

ALLOWED_SPLITS = ("dev", "diagnostic", "stress")

VARIANTS = [
    "vector_only_retrieval",
    "cypher_only_retrieval",
    "graph_only_with_entity_linking",
    "hybrid_without_entity_linking",
    "hybrid_without_vector_chunks",
    "hybrid_without_causal_paths",
    "full_hybrid_graphrag",
]

FLAT_METRIC_KEYS = ["evidence_precision", "evidence_recall", "evidence_f1",
                    "reasoning_path_hit_rate"]
MODALITY_METRIC_KEYS = ["vector_chunk_precision", "vector_chunk_recall",
                        "graph_entity_precision", "graph_entity_recall"]
CAUSAL_METRIC_KEYS = ["causal_node_precision", "causal_node_recall",
                      "causal_path_precision", "causal_path_recall",
                      "negative_fact_precision", "negative_fact_recall",
                      "decision_accuracy", "causal_explanation_coverage"]


def _avg(values):
    vals = [float(v) for v in values if v is not None]
    return round(mean(vals), 4) if vals else None


def _strip_causal_evidence(retrieval_dict: dict) -> dict:
    """`hybrid_without_causal_paths`: post-filter Violation-node evidence and
    any reasoning path passing through one, leaving Room/Requirement/
    RegulationClause evidence and non-causal paths untouched. Applied after
    `expand_graph` rather than threaded through it as a new retrieval-layer
    flag, since the causal-evidence layer (Violation nodes/HAS_VIOLATION/
    SUPPORTED_BY_FACT) is additive graph output, not a separate query path —
    filtering its output is the correct level to ablate at."""
    graph_evidence = [
        e for e in retrieval_dict.get("graph_evidence", [])
        if e.get("node_label") != "Violation"
    ]
    reasoning_paths = [
        p for p in retrieval_dict.get("reasoning_paths", [])
        if not any(str(tok).startswith("Violation:")
                   for tok in tuple(p["path"] if isinstance(p, dict) else p)[0::2])
    ]
    return {**retrieval_dict, "graph_evidence": graph_evidence,
            "reasoning_paths": reasoning_paths}


def _run_variant(variant: str, question: str, layout_id: str | None,
                 top_k: int) -> dict:
    from retrieval.hybrid_graphrag import (
        anchor_entities,
        expand_graph,
        retrieve_relevant_chunks,
        score_retrieval_confidence,
    )

    if variant == "cypher_only_retrieval":
        from retrieval.cypher_retrieval import answer_sample_question
        return answer_sample_question(question, layout_id=layout_id)

    if variant == "vector_only_retrieval":
        chunks = retrieve_relevant_chunks(question, top_k=top_k)
        anchors = {"rooms": [], "requirements": [], "topics": []}
        expansion = {"graph_evidence": [], "reasoning_paths": [], "cypher_used": []}
    else:
        use_vector = variant not in ("graph_only_with_entity_linking", "hybrid_without_vector_chunks")
        use_mentions = variant != "hybrid_without_entity_linking"
        chunks = retrieve_relevant_chunks(question, top_k=top_k) if use_vector else []
        anchors = anchor_entities(question, chunks if use_mentions else [])
        if not use_mentions:
            anchors = {**anchors, "requirements": []}
        expansion = expand_graph(anchors, layout_id=layout_id, use_violation_fallback=True)
        if variant == "hybrid_without_causal_paths":
            expansion = _strip_causal_evidence(expansion)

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


def _layout_violation_type(question: dict) -> str:
    from kg_builder.layout_dataset import DEFAULT_LAYOUT_ID, LAYOUTS
    layout_id = question.get("layout_id") or DEFAULT_LAYOUT_ID
    spec = LAYOUTS.get(layout_id, {})
    return _normalize_group_key(spec.get("violation_type", "unknown"))


def _normalize_group_key(value) -> str:
    """Coerce a grouping key (e.g. violation_type) to a sortable, reportable string.

    Some layouts (valid, no-violation ones) carry violation_type=None in the
    dataset itself; that's a legitimate label, not missing data, so it's
    normalized here for grouping/sorting only — the source records are untouched.
    """
    if value is None or value == "":
        return "none"
    return str(value)


def evaluate_variant(variant: str, questions: list[dict]) -> dict:
    per_question = []
    abstention_records = []
    counts = []
    by_layout: dict[str, list[dict]] = {}
    by_violation_type: dict[str, list[dict]] = {}

    for q in questions:
        try:
            result = _run_variant(variant, q["question"], q.get("layout_id"), 3)
        except Exception as exc:
            result = {"error": f"{type(exc).__name__}: {exc}"}

        if "error" in result:
            retrieval = compute_retrieval_metrics(q["gold_evidence"], {})
            causal = compute_causal_metrics(q, {})
        else:
            retrieval = compute_retrieval_metrics(q["gold_evidence"], result)
            causal = compute_causal_metrics(q, result)

        record = {"question_id": q["question_id"], "retrieval": retrieval,
                  "causal": causal}
        per_question.append(record)
        counts.append(retrieval["counts"])
        abstention_records.append({
            "unanswerable": is_unanswerable(q),
            "abstained": is_abstention(result, result.get("answer", "")) if "error" not in result else False,
        })

        layout_key = _normalize_group_key(q.get("layout_id") or "layout_invalid_bedroom_area")
        by_layout.setdefault(layout_key, []).append(record)
        by_violation_type.setdefault(_layout_violation_type(q), []).append(record)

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

    def _group_summary(groups: dict) -> dict:
        normalized: dict[str, list[dict]] = {}
        for name, records in groups.items():
            normalized.setdefault(_normalize_group_key(name), []).extend(records)
        return {
            name: {
                "n_questions": len(records),
                "evidence_f1": _avg(r["retrieval"].get("evidence_f1") for r in records),
                "causal_node_precision": _avg(r["causal"].get("causal_node_precision") for r in records),
                "causal_node_recall": _avg(r["causal"].get("causal_node_recall") for r in records),
            }
            for name, records in sorted(normalized.items())
        }

    aggregates = {k: _avg(r["retrieval"].get(k) for r in per_question) for k in FLAT_METRIC_KEYS}
    aggregates.update({k: _avg(r["retrieval"].get(k) for r in per_question) for k in MODALITY_METRIC_KEYS})
    aggregates["micro_f1"] = micro_f1
    causal_aggregates = {k: _avg(r["causal"].get(k) for r in per_question) for k in CAUSAL_METRIC_KEYS}

    return {
        "aggregates": aggregates,
        "causal_aggregates": causal_aggregates,
        "abstention": compute_abstention_metrics(abstention_records),
        "by_layout": _group_summary(by_layout),
        "by_violation_type": _group_summary(by_violation_type),
        "per_question": per_question,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=list(ALLOWED_SPLITS), default="dev",
                        help="Benchmark split to ablate over. 'test' is not "
                             "an allowed choice — the held-out test split "
                             "must never be used for ablation/tuning runs.")
    args = parser.parse_args()
    if args.split == "test":
        raise ValueError("run_hybrid_ablation.py must never run over the "
                         "'test' split (currently empty/pending, Phase 4D/4E).")

    with open(BENCHMARK_PATH, encoding="utf-8") as f:
        all_questions = json.load(f)["questions"]
    questions = [q for q in all_questions if q.get("split", "dev") == args.split]
    print(f"Loaded {len(questions)} {args.split}-split questions; running "
          f"{len(VARIANTS)} hybrid ablation variants.")

    environment_warnings = []
    if not questions:
        environment_warnings.append(f"No questions found for split={args.split}.")

    rows = []
    variant_results = {}
    try:
        for variant in VARIANTS:
            print(f"  {variant} ...")
            result = evaluate_variant(variant, questions)
            variant_results[variant] = result
            rows.append({
                "variant": variant, **result["aggregates"],
                **{f"causal_{k}": v for k, v in result["causal_aggregates"].items()},
                **{f"abstention_{k}": v for k, v in result["abstention"].items()},
            })
    finally:
        from retrieval.cypher_retrieval import close_driver as close_cypher
        from retrieval.vector_rag import close_driver as close_vector

        try:
            close_cypher()
            close_vector()
        except Exception as exc:
            environment_warnings.append(f"Neo4j driver close failed (likely unavailable): {exc}")

    run_id = _make_run_id(prefix=args.split)
    out_dir = RESULTS_DIR / run_id
    out_dir.mkdir(parents=True, exist_ok=True)

    metadata = collect_run_metadata(BENCHMARK_PATH, len(questions),
                                    environment_warnings=environment_warnings)
    metadata["split"] = args.split
    metadata["run_id"] = run_id

    with open(out_dir / "results.json", "w", encoding="utf-8") as f:
        json.dump({"run_metadata": metadata, "variants": {
            v: {"aggregates": r["aggregates"], "causal_aggregates": r["causal_aggregates"],
                "abstention": r["abstention"], "by_layout": r["by_layout"],
                "by_violation_type": r["by_violation_type"]}
            for v, r in variant_results.items()
        }, "per_question": {v: r["per_question"] for v, r in variant_results.items()}},
            f, indent=2)

    if rows:
        fieldnames = list(rows[0].keys())
        with open(out_dir / "table.csv", "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

    fmt = lambda v: "-" if v is None else f"{v}"  # noqa: E731
    show = ["variant"] + FLAT_METRIC_KEYS + ["micro_f1",
            "causal_causal_node_precision", "causal_causal_node_recall",
            "abstention_correct_abstention_rate", "abstention_over_answer_rate"]
    lines = [
        "# Hybrid GraphRAG Contribution Ablation (Phase 4E)",
        "",
        f"Split: **{args.split}** ({len(questions)} questions). Deterministic "
        "retrieval only (no LLM, offline/mock). Each variant disables one "
        "pipeline component relative to `full_hybrid_graphrag`.",
        "",
    ]
    if args.split == "diagnostic":
        lines += [
            "**DIAGNOSTIC SPLIT — regression probe only, not a headline "
            "ablation result.** These are the Q069-Q080 questions retired "
            "from held-out treatment in Phase 4D; use this report to track "
            "routing/coverage regressions, not to support a hybrid-vs-"
            "baseline improvement claim.",
            "",
        ]
    if environment_warnings:
        lines += ["**Environment warnings:** " + "; ".join(environment_warnings), ""]
    lines += [
        "| " + " | ".join(show) + " |",
        "|" + "---|" * len(show),
    ]
    for row in rows:
        lines.append("| " + " | ".join(fmt(row.get(k)) for k in show) + " |")

    baseline = next((r for r in rows if r["variant"] == "full_hybrid_graphrag"), None)
    if baseline:
        lines += ["", "## Reading the deltas (vs full_hybrid_graphrag)", ""]
        for row in rows:
            if row["variant"] == "full_hybrid_graphrag":
                continue
            deltas = []
            for k in ("evidence_f1", "reasoning_path_hit_rate", "micro_f1",
                     "causal_causal_node_precision"):
                b, v = baseline.get(k), row.get(k)
                if b is not None and v is not None:
                    deltas.append(f"{k}: {round(v - b, 4):+}")
            lines.append(f"- **{row['variant']}**: " + ", ".join(deltas))

    lines += [
        "",
        "## What this ablation does and does not prove",
        "",
        "- Deterministic retrieval-layer metrics only — no LLM generation, "
        "no claim-level faithfulness. A retrieval-side improvement here "
        "does not by itself prove a downstream answer-quality improvement.",
        "- Run over a single split at a time; `dev` numbers may reflect "
        "threshold tuning already done against `dev` — only `stress` and "
        "`diagnostic` (both reported as probes, not headline results) offer "
        "any independence from tuning, and both were inspected during "
        "development, so neither is a clean held-out signal either.",
        "- `causal_*` metrics score only the subset of questions carrying "
        "the optional Phase 4E gold_causal_nodes/gold_causal_paths/"
        "gold_negative_facts fields — currently a handful of questions, not "
        "the full split (see `evaluation/results/ablation/<run_id>/"
        "results.json` per-question causal records for exactly which).",
        "- By-layout / by-violation-type breakdowns are in `results.json` "
        "(`by_layout`, `by_violation_type` per variant) — small per-group "
        "n, treat as descriptive, not statistically powered comparisons.",
    ]
    (out_dir / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote evaluation/results/ablation/{run_id}/{{results.json,table.csv,summary.md}}.")


if __name__ == "__main__":
    main()
