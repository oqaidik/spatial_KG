"""Abstention metrics (Phase 3B) — RQ4 hallucination-control measurements.

A question is *unanswerable* when `question_type == "insufficient_evidence"`
(its gold evidence is empty by construction). A method *abstains* on a
result when the retrieval layer marked it `insufficient_evidence`, the LLM
layer set `abstained`, or the answer text uses insufficiency phrasing.

Metrics:
- abstention_rate: abstentions / all questions
- correct_abstention_rate: abstentions on unanswerable questions / unanswerable
- false_abstention_rate: abstentions on answerable questions / answerable
- over_answer_rate: non-abstentions on unanswerable questions / unanswerable
- answer_coverage_rate: non-abstentions on answerable questions / answerable
"""

from evaluation.answer_metrics import _INSUFFICIENCY_MARKERS


def is_unanswerable(question: dict) -> bool:
    return question.get("question_type") == "insufficient_evidence"


def is_abstention(result: dict, answer: str) -> bool:
    if not result or "error" in result:
        return False
    if result.get("abstained") is True:
        return True
    if result.get("answer_type") == "insufficient_evidence":
        return True
    context = result.get("retrieval_context")
    if isinstance(context, dict) and context.get("answer_type") == "insufficient_evidence":
        return True
    confidence = result.get("retrieval_confidence") or (
        context.get("retrieval_confidence") if isinstance(context, dict) else None
    )
    if confidence and confidence.get("decision") == "insufficient_evidence":
        return True
    return any(m in (answer or "").lower() for m in _INSUFFICIENCY_MARKERS)


def compute_abstention_metrics(records: list[dict]) -> dict:
    """Aggregate abstention metrics for one method.

    `records` items: {"unanswerable": bool, "abstained": bool}.
    """
    total = len(records)
    unanswerable = [r for r in records if r["unanswerable"]]
    answerable = [r for r in records if not r["unanswerable"]]

    def _rate(items, predicate):
        return (
            round(sum(1 for r in items if predicate(r)) / len(items), 4)
            if items else None
        )

    return {
        "abstention_rate": _rate(records, lambda r: r["abstained"]) if total else None,
        "correct_abstention_rate": _rate(unanswerable, lambda r: r["abstained"]),
        "false_abstention_rate": _rate(answerable, lambda r: r["abstained"]),
        "over_answer_rate": _rate(unanswerable, lambda r: not r["abstained"]),
        "answer_coverage_rate": _rate(answerable, lambda r: not r["abstained"]),
        "n_unanswerable": len(unanswerable),
        "n_answerable": len(answerable),
    }
