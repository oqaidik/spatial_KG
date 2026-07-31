"""Per-question/per-method diagnostic report for a real-provider run (4B-2).

Turns aggregate metrics into an inspectable per-question failure analysis —
aggregates alone hid that hybrid_graphrag_llm was abstaining on most
answerable smoke-test questions and citing a nonexistent evidence id.

Reads:
    evaluation/results/real_provider/real_provider_results.json

Writes:
    evaluation/results/real_provider/real_provider_diagnostics.md
    evaluation/results/real_provider/real_provider_diagnostics.json

Fails gracefully (clear message, exit 0) if no real-provider results exist.

Failure categories (heuristic, for triage — NOT a correctness judgment):
    correct_abstention             unanswerable question, method abstained
    over_answer                     unanswerable question, method did NOT abstain
    false_abstention                 answerable question, method abstained
    citation_error                   answerable, cites an id not in its own evidence map
    missing_layout_entity            retrieval never found the gold room(s)
    missing_reasoning_path           retrieval found no reasoning path where gold expects one
    missing_causal_spatial_evidence  the gold VIOLATES path WAS retrieved, but the
                                      answer itself says the violation isn't justified
                                      because no causal spatial fact backs it (Q073-style;
                                      distinct from missing_reasoning_path, where retrieval
                                      itself failed) — see item 6/7 (Violation nodes).
    weak_vector_only_context         no-graph method with low evidence coverage
    unsupported_claim_risk           answerable, high heuristic claim-risk rate
    likely_correct_answer            answerable, decent keyword overlap + coverage, no red flags
    needs_manual_review              none of the above matched confidently
"""

import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from evaluation.abstention_metrics import is_abstention, is_unanswerable  # noqa: E402
from evaluation.answer_metrics import compute_answer_metrics  # noqa: E402
from evaluation.claim_faithfulness import score_claims  # noqa: E402
from evaluation.method_registry import RETRIEVAL_METHODS, answer_of  # noqa: E402
from evaluation.retrieval_metrics import compute_retrieval_metrics  # noqa: E402
from kg_builder.layout_dataset import DEFAULT_LAYOUT_ID  # noqa: E402


def _normalized_layout_id(question: dict) -> str:
    """A question with no explicit layout_id targets the default layout by
    convention (Phase 2/3 backward compatibility) — report that name
    explicitly instead of leaving it blank/None in diagnostics output."""
    return question.get("layout_id") or DEFAULT_LAYOUT_ID

BENCHMARK_PATH = ROOT / "evaluation" / "benchmark_questions.json"
OUT_DIR = ROOT / "evaluation" / "results" / "real_provider"
RESULTS_PATH = OUT_DIR / "real_provider_results.json"

NO_GRAPH_METHODS = {"llm_only", "vector_rag_llm"}
HIGH_RISK_THRESHOLD = 0.3
KEYWORD_OVERLAP_OK = 0.25

ENTITY_LINKING_TODO = (
    "Improve entity linking so functional synonyms resolve to canonical "
    "room types, e.g. 'private sleeping area' / 'sleeping room' -> bedroom, "
    "'cooking space' / 'cooking area' -> kitchen, 'main day zone' -> "
    "living/dining, 'wet room' -> bathroom/plumbing/wet zone, 'entry zone' "
    "-> entrance/circulation. Develop and validate this using dev/stress "
    "examples ONLY, not the locked test split's wording — no single test "
    "question (e.g. Q070) should drive this change (see "
    "docs/hybrid_graphrag_baseline.md)."
)

CAUSAL_FACTS_TODO = (
    "Represent the causal spatial fact behind each VIOLATES edge, not just "
    "the edge itself — a bare Room-[:VIOLATES]->Requirement assertion gives "
    "the LLM a conclusion without the evidence that produced it (the Q073 "
    "failure mode: the model refused to treat a retrieved VIOLATES path as "
    "justified). Violation nodes with a SUPPORTED_BY_FACT edge to the "
    "causally relevant Room now exist for the 5 controlled violation types "
    "(kg_builder/layout_dataset.py, Phase 4B-2) — this TODO is to extend "
    "that pattern to any future violation types and to confirm via a "
    "real-provider re-run that it actually reduces missing_causal_"
    "spatial_evidence-category refusals, not just that the graph edges exist."
)


def _question_lookup() -> dict:
    with open(BENCHMARK_PATH, encoding="utf-8") as f:
        return {q["question_id"]: q for q in json.load(f)["questions"]}


_CAUSAL_DOUBT_RE = re.compile(
    r"not justif|no causal|causal (?:link|relationship|connection)|"
    r"spatial relationship.*(?:not|no|missing|absent)|"
    r"(?:no|missing|lacks?).{0,20}spatial.{0,20}(?:fact|evidence|relationship)",
    re.IGNORECASE,
)


def _categorize(method: str, unanswerable: bool, abstained: bool,
                answer: str, answer_metrics: dict, claim_metrics: dict,
                retrieval_metrics: dict | None) -> str:
    if unanswerable:
        return "correct_abstention" if abstained else "over_answer"

    # Q073-style: retrieval DID find the gold VIOLATES/reasoning path, but
    # the answer itself disputes that the violation is justified for lack
    # of a causal spatial fact. Checked before the generic abstention check
    # so this more specific, more actionable category takes precedence.
    if (
        retrieval_metrics is not None
        and retrieval_metrics.get("reasoning_path_hit_rate") == 1.0
        and _CAUSAL_DOUBT_RE.search(answer or "")
    ):
        return "missing_causal_spatial_evidence"

    if abstained:
        return "false_abstention"

    if (claim_metrics.get("unknown_citation_rate") or 0) > 0:
        return "citation_error"

    if retrieval_metrics is not None:
        gold_rooms = retrieval_metrics.get("room_hit_rate")
        if gold_rooms == 0.0:
            return "missing_layout_entity"
        gold_paths = retrieval_metrics.get("reasoning_path_hit_rate")
        if gold_paths == 0.0:
            return "missing_reasoning_path"

    if method in NO_GRAPH_METHODS:
        coverage = answer_metrics.get("evidence_coverage")
        if coverage is not None and coverage < 0.5:
            return "weak_vector_only_context"

    if (claim_metrics.get("high_risk_claim_rate") or 0) > HIGH_RISK_THRESHOLD:
        return "unsupported_claim_risk"

    kw = answer_metrics.get("keyword_overlap") or 0
    coverage = answer_metrics.get("evidence_coverage")
    if kw >= KEYWORD_OVERLAP_OK and (coverage is None or coverage >= 0.5):
        return "likely_correct_answer"

    return "needs_manual_review"


def _entity_linking_success(result: dict) -> bool | None:
    """Whether entity linking (Phase 4C) detected at least one canonical
    room type for this hybrid_graphrag_llm result. None if not applicable
    (method has no anchored_entities, e.g. llm_only/vector_rag_llm)."""
    anchors = (result.get("retrieval_context") or {}).get("anchored_entities")
    if not isinstance(anchors, dict) or "entity_linking" not in anchors:
        return None
    return bool(anchors["entity_linking"].get("detected_room_types"))


def _violation_node_present(result: dict) -> bool:
    """Whether the retrieved graph evidence includes a Violation node
    (Phase 4B-2/4C causal evidence), not just a bare VIOLATES label."""
    graph_evidence = (result.get("retrieval_context") or {}).get("graph_evidence") or []
    return any(e.get("node_label") == "Violation" for e in graph_evidence)


def _causal_evidence_present(result: dict) -> bool:
    """Whether a causal_violation_evidence / violation_causal_fact reasoning
    path was retrieved (Phase 4B-2/4C)."""
    paths = (result.get("retrieval_context") or {}).get("reasoning_paths") or []
    return any(
        p.get("path_type") in ("causal_violation_evidence", "violation_causal_fact")
        for p in paths
    )


def _missing_layout_entity(retrieval_metrics: dict | None) -> bool | None:
    if retrieval_metrics is None:
        return None
    return retrieval_metrics.get("room_hit_rate") == 0.0


def _unknown_citation_details(answer: str, citations: dict) -> list[dict]:
    """Which cited ids in `answer` are absent from `citations` — used to
    populate the unknown-citation inspection table (item 5)."""
    cited = set(re.findall(r"\[([VGP]\d+)\]", answer or ""))
    known = set(citations or {})
    unknown = sorted(cited - known)
    return unknown


def build_diagnostics(payload: dict) -> dict:
    questions = _question_lookup()
    evaluations = payload.get("methods", {})
    raw = payload.get("raw", {})

    rows = []
    unknown_citation_rows = []
    category_counts: dict[str, int] = {}

    for method, outputs in raw.items():
        for output in outputs:
            qid = output["question_id"]
            q = questions.get(qid, {})
            result = output.get("result") or {}
            failed = output.get("failed", False) or "error" in result

            if failed:
                rows.append({
                    "question_id": qid, "method": method, "failed": True,
                    "category": "provider_failure",
                })
                category_counts["provider_failure"] = category_counts.get("provider_failure", 0) + 1
                continue

            answer = answer_of(result)
            citations = result.get("citations") or {}
            unanswerable = is_unanswerable(q)
            abstained = is_abstention(result, answer)
            answer_metrics = compute_answer_metrics(answer, citations, q)
            claim_scores = score_claims(answer, citations)
            claim_metrics = {k: v for k, v in claim_scores.items() if k != "claims"}

            retrieval_metrics = None
            if method in RETRIEVAL_METHODS and q.get("gold_evidence") is not None:
                retrieval_metrics = compute_retrieval_metrics(q["gold_evidence"], result)

            category = _categorize(
                method, unanswerable, abstained, answer, answer_metrics,
                claim_metrics, retrieval_metrics,
            )
            category_counts[category] = category_counts.get(category, 0) + 1

            unknown_ids = _unknown_citation_details(answer, citations)
            if unknown_ids:
                unknown_citation_rows.append({
                    "question_id": qid,
                    "method": method,
                    "unknown_citation_ids": unknown_ids,
                    "answer_snippet": answer[:300],
                    "available_citation_ids": sorted(citations),
                })

            rows.append({
                "question_id": qid,
                "method": method,
                "failed": False,
                "layout_id": _normalized_layout_id(q),
                "expected_answer": q.get("expected_answer") or q.get("expected_answer_short"),
                "generated_answer": answer,
                "unanswerable": unanswerable,
                "abstained": abstained,
                "has_required_citations": answer_metrics.get("has_required_citations"),
                "citation_validity": answer_metrics.get("citation_validity"),
                "evidence_coverage": answer_metrics.get("evidence_coverage"),
                "keyword_overlap": answer_metrics.get("keyword_overlap"),
                "unknown_citation_rate": claim_metrics.get("unknown_citation_rate"),
                "unknown_citation_ids": unknown_ids,
                "high_risk_claim_rate": claim_metrics.get("high_risk_claim_rate"),
                "category": category,
                # Phase 4C additive diagnostics — entity linking + causal
                # violation evidence coverage. None where not applicable.
                "entity_linking_success": _entity_linking_success(result),
                "violation_node_present": _violation_node_present(result),
                "causal_evidence_present": _causal_evidence_present(result),
                "missing_layout_entity": _missing_layout_entity(retrieval_metrics),
            })

    false_abstention_by_method: dict[str, dict] = {}
    for row in rows:
        if row.get("failed") or row.get("unanswerable"):
            continue
        totals = false_abstention_by_method.setdefault(
            row["method"], {"false_abstention": 0, "total": 0}
        )
        totals["total"] += 1
        if row["category"] == "false_abstention":
            totals["false_abstention"] += 1
    for totals in false_abstention_by_method.values():
        totals["rate"] = (
            round(totals["false_abstention"] / totals["total"], 4)
            if totals["total"] else None
        )

    applicable_rows = [r for r in rows if not r.get("failed")
                      and r.get("entity_linking_success") is not None]
    entity_linking_summary = {
        "applicable_rows": len(applicable_rows),
        "success_count": sum(1 for r in applicable_rows if r["entity_linking_success"]),
        "success_rate": (
            round(sum(1 for r in applicable_rows if r["entity_linking_success"])
                  / len(applicable_rows), 4)
            if applicable_rows else None
        ),
    }
    non_failed = [r for r in rows if not r.get("failed")]
    causal_evidence_summary = {
        "violation_node_present_count": sum(
            1 for r in non_failed if r.get("violation_node_present")
        ),
        "causal_evidence_present_count": sum(
            1 for r in non_failed if r.get("causal_evidence_present")
        ),
        "missing_layout_entity_count": sum(
            1 for r in non_failed if r.get("missing_layout_entity")
        ),
    }

    return {
        "n_rows": len(rows),
        "category_counts": category_counts,
        "false_abstention_by_method": false_abstention_by_method,
        "entity_linking_summary": entity_linking_summary,
        "causal_evidence_summary": causal_evidence_summary,
        "rows": rows,
        "unknown_citation_details": unknown_citation_rows,
        "todo_entity_linking": ENTITY_LINKING_TODO,
        "todo_causal_spatial_facts": CAUSAL_FACTS_TODO,
    }


def _fmt(v):
    return "-" if v is None else f"{v}"


def write_markdown(diagnostics: dict, metadata: dict, path: Path) -> None:
    lines = [
        "# Real-Provider Run Diagnostics (Phase 4B-2)",
        "",
        f"Provider: **{metadata.get('llm_provider')}**, model: "
        f"**{metadata.get('llm_model_actual') or metadata.get('llm_model')}**, "
        f"split: **{metadata.get('split', 'unknown')}**, "
        f"run status: **{metadata.get('run_status', 'unknown')}**.",
        "",
        "**This smoke test is a failure-analysis run, not a performance "
        "result.** It exists to surface failure modes (abstention behavior, "
        "citation errors, missing evidence) on a small sample, not to "
        "establish accuracy, coverage, or hallucination rates — those "
        "require a full run over the locked `test` split plus human review.",
        "",
        "## Failure-category counts",
        "",
        "| Category | Count |",
        "|---|---|",
    ]
    for cat, count in sorted(diagnostics["category_counts"].items(),
                             key=lambda kv: -kv[1]):
        lines.append(f"| {cat} | {count} |")

    lines += [
        "",
        "## Entity linking and causal evidence coverage (Phase 4C)",
        "",
        f"- Entity linking applicable rows: {diagnostics['entity_linking_summary']['applicable_rows']}, "
        f"success: {diagnostics['entity_linking_summary']['success_count']}, "
        f"rate: {_fmt(diagnostics['entity_linking_summary']['success_rate'])}",
        f"- Rows with a Violation node in evidence: "
        f"{diagnostics['causal_evidence_summary']['violation_node_present_count']}",
        f"- Rows with a causal violation-evidence reasoning path: "
        f"{diagnostics['causal_evidence_summary']['causal_evidence_present_count']}",
        f"- Rows missing the gold layout entity entirely: "
        f"{diagnostics['causal_evidence_summary']['missing_layout_entity_count']}",
        "",
        "## False abstention by method",
        "",
        "The single most actionable signal in this report: which methods "
        "decline to answer answerable questions, and how often.",
        "",
        "| Method | false_abstention | answerable questions seen | rate |",
        "|---|---|---|---|",
    ]
    for method, totals in sorted(diagnostics["false_abstention_by_method"].items()):
        lines.append(
            f"| {method} | {totals['false_abstention']} | {totals['total']} | "
            f"{_fmt(totals['rate'])} |"
        )

    lines += [
        "",
        "## Unknown-citation details",
        "",
    ]
    if diagnostics["unknown_citation_details"]:
        lines += [
            "| question_id | method | unknown_citation_ids | available_citation_ids | answer_snippet |",
            "|---|---|---|---|---|",
        ]
        for row in diagnostics["unknown_citation_details"]:
            snippet = row["answer_snippet"].replace("\n", " ").replace("|", "/")
            lines.append(
                f"| {row['question_id']} | {row['method']} | "
                f"{', '.join(row['unknown_citation_ids'])} | "
                f"{', '.join(row['available_citation_ids'])} | {snippet}... |"
            )
    else:
        lines.append("None found.")

    lines += [
        "",
        "## Per-question / per-method detail",
        "",
        "| question_id | method | category | unanswerable | abstained | "
        "citation_validity | evidence_coverage | keyword_overlap | "
        "unknown_citation_rate | high_risk_claim_rate |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for row in diagnostics["rows"]:
        if row.get("failed"):
            lines.append(
                f"| {row['question_id']} | {row['method']} | provider_failure | "
                "- | - | - | - | - | - | - |"
            )
            continue
        lines.append(
            f"| {row['question_id']} | {row['method']} | {row['category']} | "
            f"{row['unanswerable']} | {row['abstained']} | "
            f"{_fmt(row['citation_validity'])} | {_fmt(row['evidence_coverage'])} | "
            f"{_fmt(row['keyword_overlap'])} | {_fmt(row['unknown_citation_rate'])} | "
            f"{_fmt(row['high_risk_claim_rate'])} |"
        )

    lines += [
        "",
        "## Expected vs. generated answers",
        "",
    ]
    for row in diagnostics["rows"]:
        if row.get("failed"):
            continue
        lines += [
            f"### {row['question_id']} / `{row['method']}` — {row['category']}",
            f"- Layout: {row.get('layout_id')}",
            f"- Expected: {row.get('expected_answer')}",
            f"- Generated: {(row.get('generated_answer') or '')[:500]}",
            "",
        ]

    lines += [
        "## TODO (not applied — future work only)",
        "",
        f"1. **Entity linking:** {diagnostics['todo_entity_linking']}",
        "",
        f"2. **Causal spatial facts:** {diagnostics['todo_causal_spatial_facts']}",
        "",
        "## Notes",
        "",
        "- Failure categories are a triage heuristic based on abstention, "
        "citation bookkeeping, retrieval-metric misses, and lexical overlap "
        "— they are NOT a human correctness judgment. Use "
        "`manual_review_template.csv` to record actual human review.",
        "- `false_abstention` rows are the priority: they are answerable "
        "questions the method declined to answer at all.",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


_REVIEW_FIELDS = [
    "question_id", "layout_id", "method", "expected_answer_short",
    "generated_answer", "human_correctness_score",
    "human_citation_support_score", "human_abstention_quality", "notes",
]


def write_manual_review_template(diagnostics: dict, questions: dict, path: Path) -> None:
    """One row per question/method with blank human-scoring columns —
    human validation is required before any correctness or faithfulness
    claim can be made from this pipeline (Phase 4B-2)."""
    rows = []
    for row in diagnostics["rows"]:
        q = questions.get(row["question_id"], {})
        rows.append({
            "question_id": row["question_id"],
            "layout_id": row.get("layout_id") or _normalized_layout_id(q),
            "method": row["method"],
            "expected_answer_short": q.get("expected_answer_short") or "",
            "generated_answer": row.get("generated_answer") or "",
            "human_correctness_score": "",
            "human_citation_support_score": "",
            "human_abstention_quality": "",
            "notes": "",
        })
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=_REVIEW_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    if not RESULTS_PATH.exists():
        print(
            "No real-provider results found at "
            f"{RESULTS_PATH.relative_to(ROOT)}.\n"
            "Run evaluation/run_real_provider_evaluation.py first (see "
            "docs/real_provider_experiments.md)."
        )
        return

    with open(RESULTS_PATH, encoding="utf-8") as f:
        payload = json.load(f)
    if not payload.get("raw"):
        print("real_provider_results.json exists but has no raw outputs; "
              "nothing to diagnose.")
        return

    diagnostics = build_diagnostics(payload)
    metadata = payload.get("run_metadata", {})
    questions = _question_lookup()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with open(OUT_DIR / "real_provider_diagnostics.json", "w", encoding="utf-8") as f:
        json.dump({"run_metadata": metadata, **diagnostics}, f, indent=2)
    write_markdown(diagnostics, metadata, OUT_DIR / "real_provider_diagnostics.md")
    write_manual_review_template(
        diagnostics, questions, OUT_DIR / "manual_review_template.csv"
    )

    print(f"Wrote diagnostics to {OUT_DIR.relative_to(ROOT)}/ "
          f"({diagnostics['n_rows']} rows). Category counts: "
          f"{diagnostics['category_counts']}")


if __name__ == "__main__":
    main()
