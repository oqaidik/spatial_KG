"""Live-Neo4j integration tests (Phase 4D).

Every other test in this suite mocks or avoids the database, which is
exactly how the Phase 4C regression slipped through undetected: with
Neo4j down, `hybrid_graphrag_retrieval`/`vector_*` methods silently
degraded to `{"error": ...}` results that were dropped from macro
averages instead of failing loudly (see evaluation/run_full_evaluation.py
`evaluate_method`). These tests require a reachable Neo4j with the sample
dataset loaded (`python -m kg_builder.load_to_neo4j --clear --all-layouts`
+ `python -m kg_builder.document_ingestion`) and are skipped — not failed —
when the database isn't reachable, so they don't break environments/CI
without a DB. Run them explicitly when validating an evaluation pipeline
change end-to-end.
"""

import pytest

from retrieval.cypher_retrieval import (
    answer_sample_question,
    check_room_connectivity,
    get_adjacency_evidence,
    get_driver,
)
from retrieval.hybrid_graphrag import answer_with_hybrid_graphrag


def _neo4j_reachable() -> bool:
    try:
        get_driver().verify_connectivity()
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(
    not _neo4j_reachable(),
    reason="Neo4j is not reachable at NEO4J_URI (default bolt://localhost:7687); "
           "start it and load the sample dataset to run these live tests.",
)


class TestCypherLiveRouting:
    """Confirms the Phase 4C paraphrase family actually resolves through a
    live query, not just through the offline regex/routing-decision tests
    in test_cypher_routing.py."""

    def test_generic_defect_phrasing_does_not_fall_back_to_unsupported(self):
        result = answer_sample_question(
            "What compliance defect does this unit contain?",
            layout_id="layout_invalid_bedroom_area",
        )
        assert result["answer_type"] != "unsupported"
        assert result["evidence"], "expected non-empty graph evidence"

    def test_valid_layout_reports_no_violations_not_unsupported(self):
        result = answer_sample_question(
            "Does the apartment pass all currently encoded checks?",
            layout_id="layout_valid_compact",
        )
        assert result["answer_type"] != "unsupported"
        assert "no violations" in result["answer"].lower() or \
               "appears valid" in result["answer"].lower()


class TestAdjacencyEvidenceLive:
    """Q077 fix: 'evidence for a privacy problem near the entry' must be
    answered from ADJACENT_TO facts, not a VIOLATES lookup on the entrance
    room (which has no violation of its own)."""

    def test_privacy_adjacency_question_returns_adjacent_rooms(self):
        result = answer_sample_question(
            "Is there evidence for a privacy problem near the entry?",
            layout_id="layout_invalid_privacy",
        )
        room_ids = {e["id"] for e in result["evidence"] if e["node_label"] == "Room"}
        assert "L5_R1" in room_ids  # entrance, the anchored room
        assert len(room_ids) >= 2  # at least one adjacent room returned as evidence
        assert result.get("reasoning_paths"), "expected an ADJACENT_TO reasoning path"

    def test_get_adjacency_evidence_direct(self):
        result = get_adjacency_evidence("entrance", "layout_invalid_privacy")
        assert result["evidence"]
        paths = result["reasoning_paths"]
        assert all(p["path_type"] == "room_adjacency" for p in paths)


class TestConnectivityEvidenceLive:
    """Q080 fix: 'meet the requirement that cooking and living spaces
    connect' must surface both rooms AND the governing requirement (because
    the question explicitly says 'requirement'); a plain connect/integrated
    question without that word should not."""

    def test_requirement_keyword_includes_requirement_evidence(self):
        result = check_room_connectivity(
            "kitchen", "living", "layout_invalid_kitchen_adjacency",
            include_requirements=True,
        )
        labels = {e["node_label"] for e in result["evidence"]}
        assert "Room" in labels
        assert "Requirement" in labels

    def test_without_requirement_keyword_omits_requirement_evidence(self):
        result = check_room_connectivity(
            "kitchen", "living", "layout_invalid_kitchen_adjacency",
            include_requirements=False,
        )
        labels = {e["node_label"] for e in result["evidence"]}
        assert "Requirement" not in labels


class TestHybridLive:
    """Hybrid Q075 fix: a definitive 'checked, zero VIOLATES edges' fact on
    a valid layout must produce a confident answer, not a false abstention
    (`insufficient_evidence`) — the exact failure mode that inflated
    `false_abstention_rate` before this fix."""

    def test_valid_layout_compliance_question_does_not_abstain(self):
        result = answer_with_hybrid_graphrag(
            "Does the apartment pass all currently encoded checks?",
            top_k=3, layout_id="layout_valid_compact",
        )
        assert result["answer_type"] != "insufficient_evidence"
        assert result["retrieval_confidence"]["decision"] in ("answer", "partial_answer")
