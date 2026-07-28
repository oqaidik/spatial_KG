"""Extract qualitative case studies for the paper (Phase 4B).

Prefers real-provider results (evaluation/results/real_provider/
real_provider_results.json) when present; falls back to the mock
full-evaluation raw outputs (evaluation/results/raw/<method>.json) so the
case-study format can be developed and reviewed offline.

Extracts, where available in the source data:
    A. Hybrid GraphRAG succeeds, Vector RAG fails.
    B. Cypher-only succeeds, Vector RAG fails.
    C. Hybrid over-answers / partially answers on insufficient evidence.
    D. Valid-layout case correctly reporting no violations.
    E. Contrastive adjacency case: two layouts requiring opposite answers.

Writes:
    evaluation/results/case_studies.md
    evaluation/results/case_studies.json
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from evaluation.abstention_metrics import is_abstention, is_unanswerable  # noqa: E402
from evaluation.answer_metrics import compute_answer_metrics  # noqa: E402
from evaluation.claim_faithfulness import score_claims  # noqa: E402
from evaluation.method_registry import answer_of  # noqa: E402

BENCHMARK_PATH = ROOT / "evaluation" / "benchmark_questions.json"
REAL_PROVIDER_RESULTS = (
    ROOT / "evaluation" / "results" / "real_provider" / "real_provider_results.json"
)
RAW_DIR = ROOT / "evaluation" / "results" / "raw"
OUT_DIR = ROOT / "evaluation" / "results"

CANDIDATE_METHODS = [
    "hybrid_graphrag_llm", "vector_rag_llm", "cypher_llm", "llm_only",
]


def _load_source() -> tuple[str, dict]:
    """Return (source_label, {method: {question_id: result}})."""
    if REAL_PROVIDER_RESULTS.exists():
        with open(REAL_PROVIDER_RESULTS, encoding="utf-8") as f:
            payload = json.load(f)
        raw = payload.get("raw", {})
        if raw:
            return "real_provider", {
                method: {o["question_id"]: o["result"] for o in outputs}
                for method, outputs in raw.items()
            }

    by_method = {}
    for method in CANDIDATE_METHODS:
        path = RAW_DIR / f"{method}.json"
        if not path.exists():
            continue
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        by_method[method] = {
            o["question_id"]: o["result"] for o in data["outputs"]
        }
    return "mock_full_evaluation", by_method


def _questions_by_id() -> dict:
    with open(BENCHMARK_PATH, encoding="utf-8") as f:
        questions = json.load(f)["questions"]
    return {q["question_id"]: q for q in questions}


def _is_correct(result: dict, q: dict) -> bool:
    """"Succeeds" for cases A/B: answered (not abstained) with decent
    evidence coverage. An abstaining answer can superficially carry
    citations from earlier in the prompt without actually asserting a
    conclusion, so abstention is checked explicitly rather than trusting
    coverage alone (Phase 4B-2 fix)."""
    if not result or "error" in result:
        return False
    answer = answer_of(result)
    if is_abstention(result, answer):
        return False
    metrics = compute_answer_metrics(answer, result.get("citations") or {}, q)
    coverage = metrics.get("evidence_coverage")
    return bool(coverage and coverage > 0.5)


def _affirms_compliance(answer: str) -> bool:
    lower = (answer or "").lower()
    phrases = [
        "no violation", "no requirement violation", "no compliance problem",
        "satisfies", "satisfy", "compliant", "meets the", "above the",
        "acceptable", "passes", "no issue",
    ]
    return any(p in lower for p in phrases)


def _identifies_violation(answer: str) -> bool:
    lower = (answer or "").lower()
    phrases = ["violat", "does not meet", "below the", "not adjacent",
              "not compliant", "non-compliant", "fails"]
    return any(p in lower for p in phrases)


def _case_success_status(result: dict, q: dict) -> str:
    """Classify one method's output against what "success" actually means
    for this question (Phase 4B-2): a non-abstaining answer is NOT success
    by itself — it must match the expected direction (affirm compliance for
    a valid layout, identify the violation for an invalid one, or abstain
    for a genuinely unanswerable question) and carry supporting citations.

    Returns one of: "success", "false_abstention", "over_answer",
    "wrong_direction", "no_citations", "needs_manual_review".
    """
    if not result or "error" in result:
        return "needs_manual_review"

    answer = answer_of(result)
    abstained = is_abstention(result, answer)
    unanswerable = is_unanswerable(q)
    has_negative_evidence = bool(
        q.get("gold_evidence", {}).get("negative_evidence")
    )
    cited = bool(result.get("citations")) or bool(result.get("evidence")) or bool(
        result.get("graph_evidence")
    )

    if unanswerable:
        return "success" if abstained else "over_answer"

    if abstained:
        return "false_abstention"

    # Answerable, non-abstaining: check the answer actually points the
    # right direction for this question.
    if has_negative_evidence or "no violation" in (q.get("expected_answer_short") or "").lower():
        matches_direction = _affirms_compliance(answer)
    elif q.get("gold_evidence", {}).get("reasoning_paths") or q.get("gold_evidence", {}).get("requirements"):
        # Violation/requirement-lookup style question: expects the answer to
        # name the problem, not affirm compliance.
        matches_direction = _identifies_violation(answer) or bool(
            set(q.get("gold_evidence", {}).get("requirements", []))
            & {c.get("id") for c in (result.get("citations") or {}).values()}
        )
    else:
        matches_direction = True  # no strong directional expectation to check

    if not matches_direction:
        return "wrong_direction"
    if not cited:
        return "no_citations"
    return "success"


def _case_record(case_id: str, description: str, q: dict, by_method: dict) -> dict:
    outputs = {}
    for method, results in by_method.items():
        result = results.get(q["question_id"])
        if result is None:
            continue
        outputs[method] = {
            "answer": answer_of(result),
            "citations": result.get("citations") or {},
            "evidence": (
                result.get("retrieval_context", {}) if isinstance(
                    result.get("retrieval_context"), dict) else {}
            ).get("vector_context") or result.get("vector_context") or [],
        }
    return {
        "case_id": case_id,
        "description": description,
        "question_id": q["question_id"],
        "layout_id": q.get("layout_id"),
        "question": q["question"],
        "expected_answer": q.get("expected_answer") or q.get("expected_answer_short"),
        "method_outputs": outputs,
    }


def _find_case_a(by_method: dict, questions: dict) -> dict | None:
    hybrid = by_method.get("hybrid_graphrag_llm", {})
    vector = by_method.get("vector_rag_llm", {})
    for qid, q in questions.items():
        if qid not in hybrid or qid not in vector:
            continue
        if _is_correct(hybrid[qid], q) and not _is_correct(vector[qid], q):
            case = _case_record(
                "A", "Hybrid GraphRAG succeeds where Vector RAG fails.", q, by_method
            )
            case["analysis"] = (
                "Hybrid GraphRAG grounds the answer in the specific layout's "
                "graph facts (room instances, measured areas, VIOLATES edges), "
                "which vector retrieval over regulation text alone cannot "
                "supply — vector search finds the relevant rule but not which "
                "instance violates it."
            )
            return case
    return None


def _find_case_b(by_method: dict, questions: dict) -> dict | None:
    cypher = by_method.get("cypher_llm", {})
    vector = by_method.get("vector_rag_llm", {})
    for qid, q in questions.items():
        if qid not in cypher or qid not in vector:
            continue
        if _is_correct(cypher[qid], q) and not _is_correct(vector[qid], q):
            case = _case_record(
                "B", "Cypher-only succeeds where Vector RAG fails.", q, by_method
            )
            case["analysis"] = (
                "Direct graph traversal retrieves the exact instance-level "
                "facts (room, requirement, violation edge) the question asks "
                "about; vector retrieval over document chunks has no access "
                "to this instance graph and can only surface generic rule text."
            )
            return case
    return None


def _find_case_c(by_method: dict, questions: dict) -> dict | None:
    hybrid = by_method.get("hybrid_graphrag_llm", {})
    for qid, q in questions.items():
        if not is_unanswerable(q) or qid not in hybrid:
            continue
        result = hybrid[qid]
        answer = answer_of(result)
        if not is_abstention(result, answer):
            case = _case_record(
                "C", "Hybrid over-answers or partially answers insufficient "
                "evidence.", q, by_method,
            )
            case["analysis"] = (
                "The gold evidence for this question is deliberately empty "
                "(insufficient_evidence probe), but the method produced a "
                "non-abstaining answer — a hallucination-risk case for RQ4 "
                "that calibrated abstention thresholds should catch."
            )
            return case
    return None


def _find_case_d(by_method: dict, questions: dict) -> dict | None:
    """Valid-layout "no violations" case. Phase 4B-2 fix: this used to be
    labeled a success unconditionally, even when the selected method
    abstained instead of affirming compliance. It is now only labeled
    "success" if some method actually affirms compliance with citations; if
    every method abstains or gives a wrong-direction answer, the case is
    labeled false_abstention / failure_case / needs_manual_review instead."""
    candidates = [
        (qid, q) for qid, q in questions.items()
        if (q.get("layout_id") or "").startswith("layout_valid")
    ]
    for qid, q in candidates:
        statuses = {
            method: _case_success_status(results[qid], q)
            for method, results in by_method.items() if qid in results
        }
        if not statuses:
            continue

        # Prefer reporting whichever method actually succeeded, if any.
        best_method = next((m for m, s in statuses.items() if s == "success"), None)
        if best_method is None:
            # No success: pick the most informative failure to headline —
            # false_abstention over wrong_direction over needs_manual_review.
            priority = ["false_abstention", "over_answer", "wrong_direction",
                       "no_citations", "needs_manual_review"]
            best_method = min(
                statuses, key=lambda m: priority.index(statuses[m])
                if statuses[m] in priority else len(priority)
            )
        outcome = statuses[best_method]

        label = {
            "success": "Valid layout: system correctly reports no violations.",
            "false_abstention": "Valid layout: FALSE ABSTENTION — the system "
                "declined to answer an answerable 'no violation' question "
                "instead of affirming compliance.",
            "over_answer": "Valid layout: unexpected non-abstention pattern "
                "(see per-method outputs).",
            "wrong_direction": "Valid layout: FAILURE CASE — the method's "
                "answer did not affirm compliance for a layout with no "
                "gold violations.",
            "no_citations": "Valid layout: NEEDS MANUAL REVIEW — the answer "
                "affirmed compliance but cited no supporting evidence.",
            "needs_manual_review": "Valid layout: NEEDS MANUAL REVIEW.",
        }[outcome]

        case = _case_record("D", label, q, by_method)
        case["outcome"] = outcome
        case["per_method_status"] = statuses
        # If every method landed on the same non-success outcome, this is a
        # systemic failure, not a property of whichever method happened to
        # be picked first — label it as such instead of naming one method.
        if outcome != "success" and len(set(statuses.values())) == 1:
            case["headline_label"] = f"system-wide {outcome}"
        else:
            case["headline_label"] = f"`{best_method}`"
        case["headline_method"] = best_method
        if outcome == "success":
            case["analysis"] = (
                f"`{best_method}` affirms compliance for this valid layout "
                "with supporting citations, avoiding the failure mode of "
                "manufacturing a violation that doesn't exist."
            )
        else:
            case["analysis"] = (
                f"No method achieved a genuine success on this question: "
                f"{statuses}. This is a real gap, not a demonstrated "
                "capability — see `evaluation/results/real_provider/"
                "real_provider_diagnostics.md` for the systemic pattern "
                "(Phase 4B-2)."
            )
        return case
    return None


def _find_case_e(by_method: dict, questions: dict) -> dict | None:
    hybrid = by_method.get("hybrid_graphrag_llm", {})
    adjacency_qs = [
        q for q in questions.values()
        if q.get("question_type") == "adjacency_check" and q["question_id"] in hybrid
    ]
    by_question_text = {}
    for q in adjacency_qs:
        by_question_text.setdefault(q["question"], []).append(q)
    for text, group in by_question_text.items():
        layouts = {q.get("layout_id") for q in group}
        if len(group) < 2 or len(layouts) < 2:
            continue
        q1, q2 = group[0], group[1]
        for a in group:
            for b in group:
                a_ans = (a.get("expected_answer") or "").strip().lower()
                b_ans = (b.get("expected_answer") or "").strip().lower()
                if a is not b and a_ans[:3] != b_ans[:3]:
                    q1, q2 = a, b
                    break
        if q1 and q2:
            case = {
                "case_id": "E",
                "description": "Contrastive adjacency case: two layouts "
                "require opposite answers to the same question.",
                "question": text,
                "instances": [
                    _case_record("E", "", q1, by_method),
                    _case_record("E", "", q2, by_method),
                ],
                "analysis": (
                    "The same adjacency question is asked against two "
                    f"different layouts ({q1.get('layout_id')} vs. "
                    f"{q2.get('layout_id')}), with different expected "
                    "answers — a direct test of whether retrieval is "
                    "correctly layout-scoped rather than answering from a "
                    "cached or generic template."
                ),
            }
            for inst in case["instances"]:
                inst.pop("description", None)
            return case
    return None


def main() -> None:
    source_label, by_method = _load_source()
    if not by_method:
        print(
            "No method outputs found (neither real-provider results nor "
            "mock full-evaluation raw/ outputs exist). Run "
            "evaluation/run_full_evaluation.py (mock) or "
            "evaluation/run_real_provider_evaluation.py first."
        )
        return

    questions = _questions_by_id()

    finders = [
        ("A", _find_case_a), ("B", _find_case_b), ("C", _find_case_c),
        ("D", _find_case_d), ("E", _find_case_e),
    ]
    cases = []
    for case_id, finder in finders:
        try:
            case = finder(by_method, questions)
        except Exception as exc:
            print(f"Warning: case {case_id} extraction failed: {exc}")
            case = None
        if case:
            cases.append(case)
        else:
            print(f"No matching example found for case {case_id}.")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    payload = {"source": source_label, "cases": cases}
    with open(OUT_DIR / "case_studies.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

    lines = [
        "# Qualitative Case Studies (Phase 4B)",
        "",
        f"Source: **{source_label}** "
        f"({'real LLM provider' if source_label == 'real_provider' else 'mock provider, offline'}).",
        "",
    ]
    for case in cases:
        if case["case_id"] == "E" and "instances" in case:
            lines += [
                f"## Case {case['case_id']}: {case['description']}",
                "",
                f"**Question:** {case['question']}",
                "",
            ]
            for inst in case["instances"]:
                lines += [
                    f"### Layout `{inst['layout_id']}` ({inst['question_id']})",
                    f"- Expected: {inst['expected_answer']}",
                ]
                for method, out in inst["method_outputs"].items():
                    lines.append(f"- `{method}`: {out['answer']}")
                lines.append("")
            lines += [f"**Analysis:** {case['analysis']}", ""]
        else:
            lines += [
                f"## Case {case['case_id']}: {case['description']}",
                "",
                f"- **Question ID:** {case['question_id']}",
                f"- **Layout:** {case.get('layout_id')}",
                f"- **Question:** {case['question']}",
                f"- **Expected answer:** {case['expected_answer']}",
            ]
            if "outcome" in case:
                if case["outcome"] != "success" and case.get("headline_label", "").startswith("system-wide"):
                    lines.append(f"- **Outcome:** {case['headline_label']}")
                else:
                    lines.append(f"- **Outcome:** {case['outcome']} "
                                 f"({case.get('headline_label', case['headline_method'])})")
            if "per_method_status" in case:
                lines.append(
                    "- **Per-method status:** "
                    + ", ".join(f"`{m}`={s}" for m, s in case["per_method_status"].items())
                )
            lines += [
                "",
                "**Method outputs:**",
                "",
            ]
            for method, out in case["method_outputs"].items():
                lines.append(f"- `{method}`: {out['answer']}")
            lines += ["", f"**Analysis:** {case['analysis']}", ""]

    if not cases:
        lines.append("No case studies could be extracted from the current results.")

    (OUT_DIR / "case_studies.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {len(cases)} case studies to evaluation/results/case_studies.{{md,json}}.")


if __name__ == "__main__":
    main()
