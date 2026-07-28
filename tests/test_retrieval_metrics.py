"""Tests for evaluation/retrieval_metrics.py (Phase 4B-0 audit fixes)."""

from evaluation.retrieval_metrics import canonical_path, compute_retrieval_metrics

EMPTY_GOLD = {"rooms": [], "requirements": [], "regulation_clauses": [],
             "document_chunks": [], "reasoning_paths": []}


def _gold(**overrides):
    return {**EMPTY_GOLD, **overrides}


def _result_with_room(room_id="R1"):
    return {"evidence": [{"node_label": "Room", "id": room_id}]}


class TestEmptyGoldPolicy:
    def test_gold_nonempty_retrieval_empty_is_a_scored_miss(self):
        m = compute_retrieval_metrics(_gold(rooms=["R4"]), {})
        assert m["evidence_precision"] == 0.0
        assert m["evidence_recall"] == 0.0
        assert m["evidence_f1"] == 0.0
        assert m["evidence_case"] == "miss_no_retrieval"

    def test_gold_empty_retrieval_empty_is_vacuous_not_a_hit(self):
        m = compute_retrieval_metrics(EMPTY_GOLD, {})
        assert m["evidence_precision"] is None
        assert m["evidence_recall"] is None
        assert m["evidence_f1"] is None
        assert m["evidence_case"] == "vacuous_no_gold_no_retrieval"

    def test_gold_empty_retrieval_nonempty_is_over_answer(self):
        m = compute_retrieval_metrics(EMPTY_GOLD, _result_with_room())
        assert m["evidence_precision"] == 0.0
        assert m["evidence_recall"] is None
        assert m["evidence_f1"] is None
        assert m["evidence_case"] == "over_answer_no_gold"

    def test_normal_partial_match(self):
        gold = _gold(rooms=["R1", "R2"])
        m = compute_retrieval_metrics(gold, _result_with_room("R1"))
        assert m["evidence_precision"] == 1.0
        assert m["evidence_recall"] == 0.5
        assert round(m["evidence_f1"], 4) == round(2 * 1.0 * 0.5 / 1.5, 4)
        assert m["evidence_case"] == "normal"


class TestMacroAveragingIncludesMisses:
    def test_a_complete_miss_is_not_silently_excluded(self):
        """The audited bug: gold nonempty + empty retrieval used to become
        None and vanish from macro averages, inflating macro-F1."""
        hit = compute_retrieval_metrics(_gold(rooms=["R1"]), _result_with_room("R1"))
        miss = compute_retrieval_metrics(_gold(rooms=["R9"]), {})
        f1_values = [hit["evidence_f1"], miss["evidence_f1"]]
        assert None not in f1_values
        assert sum(f1_values) / len(f1_values) == 0.5


class TestReasoningPathDirectionality:
    def test_symmetric_relation_matches_reversed(self):
        forward = ("Room:A", "ADJACENT_TO", "Room:B")
        reverse = ("Room:B", "ADJACENT_TO", "Room:A")
        assert canonical_path(forward) == canonical_path(reverse)

    def test_directed_relation_does_not_match_reversed(self):
        forward = ("Room:A", "VIOLATES", "Requirement:B")
        reverse = ("Requirement:B", "VIOLATES", "Room:A")
        assert canonical_path(forward) != canonical_path(reverse)

    def test_directed_multi_hop_path_requires_exact_order(self):
        gold = ["Room:R4", "VIOLATES", "Requirement:REQ1",
                "SUPPORTED_BY", "RegulationClause:CL1"]
        gold_evidence = _gold(
            rooms=["R4"], requirements=["REQ1"], regulation_clauses=["CL1"],
            reasoning_paths=[gold],
        )
        # A path with nodes reversed (not a valid reversal for a mixed
        # directed path) must NOT count as a hit.
        bad_result = {
            "reasoning_paths": [
                {"path": list(reversed(gold))}
            ]
        }
        m = compute_retrieval_metrics(gold_evidence, bad_result)
        assert m["reasoning_path_hit_rate"] == 0.0

        good_result = {"reasoning_paths": [{"path": gold}]}
        m2 = compute_retrieval_metrics(gold_evidence, good_result)
        assert m2["reasoning_path_hit_rate"] == 1.0


class TestModalitySpecificMetrics:
    def test_vector_only_not_penalized_for_missing_graph_entities(self):
        gold = _gold(rooms=["R4"], requirements=["REQ1"],
                     document_chunks=["CHUNK_01"])
        # A vector-only-shaped result: only a matching chunk, no graph nodes.
        result = {"vector_context": [{"chunk_id": "CHUNK_01"}]}
        m = compute_retrieval_metrics(gold, result)
        assert m["vector_chunk_precision"] == 1.0
        assert m["vector_chunk_recall"] == 1.0
        # End-to-end recall is still low because graph items are missing —
        # this is the metric that should NOT be used to fault vector-only.
        assert m["evidence_recall"] < 1.0
