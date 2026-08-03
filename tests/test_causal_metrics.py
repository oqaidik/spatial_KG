"""Tests for evaluation/causal_metrics.py (Phase 4E).

No Neo4j required — these operate on synthetic gold/result dicts, the same
shapes evaluation/retrieval_metrics.py tests use.
"""

from evaluation.causal_metrics import (
    aggregate_causal_metrics,
    compute_causal_metrics,
    extract_retrieved_violation_ids,
    score_negative_facts,
)


def _graph_evidence(*ids_and_labels):
    return [{"node_label": label, "id": nid} for nid, label in ids_and_labels]


class TestViolationNodeFalsePositives:
    """The property the Phase 4E spec calls out explicitly: retrieved
    Violation nodes that don't match gold must lower precision, not
    disappear."""

    def test_unmatched_violation_node_is_a_false_positive(self):
        question = {"gold_causal_nodes": ["VIOL_R4"]}
        result = {
            "graph_evidence": _graph_evidence(
                ("VIOL_R4", "Violation"),      # matches gold
                ("VIOL_SPURIOUS", "Violation"),  # does NOT match gold -> FP
            )
        }
        metrics = compute_causal_metrics(question, result)
        # 1 true positive, 1 false positive -> precision 0.5, recall 1.0
        assert metrics["causal_node_precision"] == 0.5
        assert metrics["causal_node_recall"] == 1.0
        assert metrics["causal_node_false_positives"] == 1

    def test_only_spurious_violation_node_tanks_precision_to_zero(self):
        question = {"gold_causal_nodes": ["VIOL_R4"]}
        result = {"graph_evidence": _graph_evidence(("VIOL_OTHER", "Violation"))}
        metrics = compute_causal_metrics(question, result)
        assert metrics["causal_node_precision"] == 0.0
        assert metrics["causal_node_recall"] == 0.0

    def test_extract_retrieved_violation_ids_ignores_non_violation_nodes(self):
        result = {
            "graph_evidence": _graph_evidence(
                ("R4", "Room"), ("REQ1", "Requirement"), ("VIOL_R4", "Violation"),
            )
        }
        assert extract_retrieved_violation_ids(result) == {"VIOL_R4"}

    def test_no_gold_no_retrieval_is_vacuous_not_zero(self):
        metrics = compute_causal_metrics({}, {})
        assert metrics["causal_node_precision"] is None
        assert metrics["causal_node_recall"] is None


class TestCausalPaths:
    def test_matching_causal_path_scores_perfectly(self):
        path = ["Room:R4", "HAS_VIOLATION", "Violation:VIOL_R4",
                "SUPPORTED_BY_FACT", "Room:R4"]
        question = {"gold_causal_paths": [path]}
        result = {"reasoning_paths": [{"path": path}]}
        metrics = compute_causal_metrics(question, result)
        assert metrics["causal_path_precision"] == 1.0
        assert metrics["causal_path_recall"] == 1.0

    def test_missing_causal_path_is_a_real_miss(self):
        path = ["Room:R4", "HAS_VIOLATION", "Violation:VIOL_R4",
                "SUPPORTED_BY_FACT", "Room:R4"]
        question = {"gold_causal_paths": [path]}
        metrics = compute_causal_metrics(question, {})
        assert metrics["causal_path_precision"] == 0.0
        assert metrics["causal_path_recall"] == 0.0


class TestNegativeFacts:
    def test_absent_adjacency_correct_when_not_asserted(self):
        gold_negative_facts = [
            {"type": "absent_adjacency", "room_a": "R3", "room_b": "R2", "expected": False}
        ]
        result = {"reasoning_paths": []}
        scored = score_negative_facts(gold_negative_facts, result, set(), set())
        assert scored["precision"] == 1.0

    def test_absent_adjacency_wrong_when_hallucinated(self):
        gold_negative_facts = [
            {"type": "absent_adjacency", "room_a": "R3", "room_b": "R2", "expected": False}
        ]
        result = {"reasoning_paths": [
            {"path": ["Room:R3", "ADJACENT_TO", "Room:R2"]}
        ]}
        scored = score_negative_facts(gold_negative_facts, result, set(), set())
        assert scored["precision"] == 0.0

    def test_checked_all_violations_correct_when_no_spurious_violation(self):
        gold_negative_facts = [
            {"type": "checked_all_violations", "result": "no_encoded_violations_found"}
        ]
        scored = score_negative_facts(gold_negative_facts, {}, set(), set())
        assert scored["precision"] == 1.0

    def test_checked_all_violations_wrong_when_spurious_violation_retrieved(self):
        gold_negative_facts = [
            {"type": "checked_all_violations", "result": "no_encoded_violations_found"}
        ]
        scored = score_negative_facts(
            gold_negative_facts, {}, {"VIOL_HALLUCINATED"}, set()
        )
        assert scored["precision"] == 0.0


class TestDecisionAccuracy:
    def test_matching_decision_scores_one(self):
        question = {"expected_decision": "answer"}
        result = {"retrieval_confidence": {"decision": "answer", "score": 0.9}}
        metrics = compute_causal_metrics(question, result)
        assert metrics["decision_accuracy"] == 1.0

    def test_mismatched_decision_scores_zero(self):
        question = {"expected_decision": "answer"}
        result = {"retrieval_confidence": {"decision": "insufficient_evidence", "score": 0.1}}
        metrics = compute_causal_metrics(question, result)
        assert metrics["decision_accuracy"] == 0.0

    def test_no_expected_decision_is_none(self):
        metrics = compute_causal_metrics({}, {"retrieval_confidence": {"decision": "answer"}})
        assert metrics["decision_accuracy"] is None


class TestAggregation:
    def test_valid_case_support_rate_aggregates_across_questions(self):
        supported = compute_causal_metrics(
            {"gold_negative_facts": [{"type": "checked_all_violations",
                                      "result": "no_encoded_violations_found"}]},
            {},
        )
        unsupported = compute_causal_metrics(
            {"gold_negative_facts": [{"type": "checked_all_violations",
                                      "result": "no_encoded_violations_found"}]},
            {"graph_evidence": _graph_evidence(("VIOL_X", "Violation"))},
        )
        agg = aggregate_causal_metrics([supported, unsupported])
        assert agg["n_valid_cases"] == 2
        assert agg["valid_case_support_rate"] == 0.5

    def test_non_causal_questions_do_not_pollute_aggregate(self):
        plain = compute_causal_metrics({"question_type": "adjacency_check"}, {})
        agg = aggregate_causal_metrics([plain])
        assert agg["n_causal_questions"] == 0
        assert agg["causal_node_precision"] is None
