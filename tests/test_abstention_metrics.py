"""Tests for evaluation/abstention_metrics.py, including negative-evidence
questions (Phase 4B-0): a correctly-answered 'no violation' case must not be
conflated with the unanswerable / insufficient_evidence probes."""

from evaluation.abstention_metrics import (
    compute_abstention_metrics,
    is_abstention,
    is_unanswerable,
)


def test_negative_evidence_question_is_not_unanswerable():
    q = {
        "question_type": "violation_explanation",
        "gold_evidence": {
            "rooms": [], "requirements": [], "regulation_clauses": [],
            "document_chunks": [], "reasoning_paths": [],
            "negative_evidence": [{"type": "no_violation_edges"}],
        },
    }
    assert is_unanswerable(q) is False


def test_insufficient_evidence_question_is_unanswerable():
    q = {"question_type": "insufficient_evidence", "gold_evidence": {}}
    assert is_unanswerable(q) is True


def test_correct_abstention_on_unanswerable_question():
    records = [{"unanswerable": True, "abstained": True}]
    m = compute_abstention_metrics(records)
    assert m["correct_abstention_rate"] == 1.0
    assert m["over_answer_rate"] == 0.0


def test_over_answer_on_unanswerable_question():
    records = [{"unanswerable": True, "abstained": False}]
    m = compute_abstention_metrics(records)
    assert m["correct_abstention_rate"] == 0.0
    assert m["over_answer_rate"] == 1.0


def test_false_abstention_on_answerable_question():
    records = [{"unanswerable": False, "abstained": True}]
    m = compute_abstention_metrics(records)
    assert m["false_abstention_rate"] == 1.0
    assert m["answer_coverage_rate"] == 0.0


def test_is_abstention_reads_insufficiency_marker_in_text():
    result = {"answer_type": "hybrid_graphrag_retrieval"}
    answer = "The evidence is insufficient to answer this question."
    assert is_abstention(result, answer) is True


def test_is_abstention_false_on_error_result():
    assert is_abstention({"error": "boom"}, "") is False
