"""Tests for evaluation/validate_benchmark.py."""

import json

from evaluation.validate_benchmark import build_graph_index, validate

BENCHMARK_PATH_QUESTIONS = json.loads(
    (__import__("pathlib").Path(__file__).resolve().parent.parent
     / "evaluation" / "benchmark_questions.json").read_text(encoding="utf-8")
)


def test_current_benchmark_has_no_critical_errors():
    index = build_graph_index()
    report = validate(BENCHMARK_PATH_QUESTIONS, index)
    assert report.critical == []


def test_current_benchmark_all_questions_have_a_split():
    for q in BENCHMARK_PATH_QUESTIONS["questions"]:
        assert q.get("split") in {"dev", "test", "stress", "diagnostic"}


def test_detects_duplicate_question_id():
    index = build_graph_index()
    q = dict(BENCHMARK_PATH_QUESTIONS["questions"][0])
    benchmark = {"questions": [q, dict(q)]}
    report = validate(benchmark, index)
    assert any("duplicate" in c for c in report.critical)


def test_detects_room_not_in_layout():
    index = build_graph_index()
    bad = {
        "question_id": "QX", "question": "test", "question_type": "adjacency_check",
        "gold_evidence": {"rooms": ["NOT_A_REAL_ROOM"], "requirements": [],
                          "regulation_clauses": [], "document_chunks": [],
                          "reasoning_paths": []},
        "split": "dev",
    }
    report = validate({"questions": [bad]}, index)
    assert any("does not exist" in c for c in report.critical)


def test_detects_cross_layout_room_contamination():
    index = build_graph_index()
    bad = {
        "question_id": "QX", "question": "test", "question_type": "adjacency_check",
        "layout_id": "layout_valid_compact",
        "gold_evidence": {"rooms": ["R4"], "requirements": [], "regulation_clauses": [],
                          "document_chunks": [], "reasoning_paths": []},
        "split": "dev",
    }
    report = validate({"questions": [bad]}, index)
    assert any("does not exist" in c or "contamination" in c for c in report.critical)


def test_answerable_empty_gold_without_negative_evidence_marker_fails():
    index = build_graph_index()
    bad = {
        "question_id": "QX", "question": "Is everything ok?",
        "question_type": "violation_explanation",
        "gold_evidence": {"rooms": [], "requirements": [], "regulation_clauses": [],
                          "document_chunks": [], "reasoning_paths": []},
        "split": "dev",
    }
    report = validate({"questions": [bad]}, index)
    assert any("negative_evidence" in c for c in report.critical)


def test_answerable_empty_gold_with_negative_evidence_marker_passes():
    index = build_graph_index()
    ok = {
        "question_id": "QX", "question": "Is everything ok?",
        "question_type": "violation_explanation",
        "gold_evidence": {
            "rooms": [], "requirements": [], "regulation_clauses": [],
            "document_chunks": [], "reasoning_paths": [],
            "negative_evidence": [{"type": "no_violation_edges",
                                   "layout_id": "layout_valid_compact",
                                   "description": "none"}],
        },
        "layout_id": "layout_valid_compact",
        "split": "dev",
    }
    report = validate({"questions": [ok]}, index)
    assert report.critical == []


def test_unanswerable_question_with_nonempty_gold_fails():
    index = build_graph_index()
    bad = {
        "question_id": "QX", "question": "test",
        "question_type": "insufficient_evidence",
        "gold_evidence": {"rooms": ["R1"], "requirements": [], "regulation_clauses": [],
                          "document_chunks": [], "reasoning_paths": []},
        "split": "dev",
    }
    report = validate({"questions": [bad]}, index)
    assert any("nonempty" in c for c in report.critical)


# ---------------------------------------------------------------------------
# Phase 4E additions
# ---------------------------------------------------------------------------

def test_current_benchmark_has_no_test_split_questions():
    """The held-out test split must stay empty/pending (docs/
    heldout_evaluation_protocol.md) until an external benchmark file is
    supplied — this is the structural check that a fabricated/leaked test
    question would trip."""
    splits = {q.get("split") for q in BENCHMARK_PATH_QUESTIONS["questions"]}
    assert "test" not in splits


def test_split_test_rejected_while_test_split_pending():
    index = build_graph_index()
    bad = {
        "question_id": "QX", "question": "test", "question_type": "adjacency_check",
        "gold_evidence": {"rooms": ["R1"], "requirements": [], "regulation_clauses": [],
                          "document_chunks": [], "reasoning_paths": []},
        "split": "test",
    }
    report = validate({"questions": [bad]}, index)
    assert any("split='test'" in c or "TEST_SPLIT_PENDING" in c for c in report.critical)


def test_unanswerable_question_without_reason_fails():
    index = build_graph_index()
    bad = {
        "question_id": "QX", "question": "test",
        "question_type": "insufficient_evidence",
        "gold_evidence": {"rooms": [], "requirements": [], "regulation_clauses": [],
                          "document_chunks": [], "reasoning_paths": []},
        "split": "dev",
    }
    report = validate({"questions": [bad]}, index)
    assert any("unanswerable_reason" in c for c in report.critical)


def test_unanswerable_question_with_reason_passes():
    index = build_graph_index()
    ok = {
        "question_id": "QX", "question": "test",
        "question_type": "insufficient_evidence",
        "unanswerable_reason": "no_matching_property_in_graph",
        "gold_evidence": {"rooms": [], "requirements": [], "regulation_clauses": [],
                          "document_chunks": [], "reasoning_paths": []},
        "split": "dev",
    }
    report = validate({"questions": [ok]}, index)
    assert report.critical == []


def test_gold_causal_nodes_must_reference_real_violation_id():
    index = build_graph_index()
    bad = {
        "question_id": "QX", "question": "test", "question_type": "violation_explanation",
        "gold_evidence": {"rooms": [], "requirements": [], "regulation_clauses": [],
                          "document_chunks": [], "reasoning_paths": [],
                          "negative_evidence": [{"type": "x"}]},
        "gold_causal_nodes": ["VIOL_DOES_NOT_EXIST"],
        "split": "dev",
    }
    report = validate({"questions": [bad]}, index)
    assert any("gold_causal_nodes" in c for c in report.critical)


def test_gold_causal_path_must_pass_through_violation_node():
    index = build_graph_index()
    bad = {
        "question_id": "QX", "question": "test", "question_type": "violation_explanation",
        "layout_id": "layout_invalid_bedroom_area",
        "gold_evidence": {"rooms": ["R4"], "requirements": ["REQ1"],
                          "regulation_clauses": [], "document_chunks": [],
                          "reasoning_paths": []},
        "gold_causal_paths": [["Room:R4", "VIOLATES", "Requirement:REQ1"]],
        "split": "dev",
    }
    report = validate({"questions": [bad]}, index)
    assert any("does not pass through any Violation" in c for c in report.critical)


def test_gold_negative_facts_unknown_type_fails():
    index = build_graph_index()
    bad = {
        "question_id": "QX", "question": "test", "question_type": "violation_explanation",
        "gold_evidence": {"rooms": [], "requirements": [], "regulation_clauses": [],
                          "document_chunks": [], "reasoning_paths": [],
                          "negative_evidence": [{"type": "x"}]},
        "gold_negative_facts": [{"type": "not_a_real_type"}],
        "split": "dev",
    }
    report = validate({"questions": [bad]}, index)
    assert any("unknown type" in c for c in report.critical)


def test_expected_decision_must_be_valid_value():
    index = build_graph_index()
    bad = {
        "question_id": "QX", "question": "test", "question_type": "violation_explanation",
        "gold_evidence": {"rooms": [], "requirements": [], "regulation_clauses": [],
                          "document_chunks": [], "reasoning_paths": [],
                          "negative_evidence": [{"type": "x"}]},
        "expected_decision": "totally_not_a_decision",
        "split": "dev",
    }
    report = validate({"questions": [bad]}, index)
    assert any("expected_decision" in c for c in report.critical)
