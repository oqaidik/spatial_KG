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
