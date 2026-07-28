"""Tests for Phase 4B-2: real-provider diagnosis, case-study success
criteria, and causal violation evidence in the graph model / retrieval."""

import json

import pytest

from evaluation.extract_case_studies import _case_success_status
from evaluation.diagnose_real_provider_run import (
    _unknown_citation_details,
    build_diagnostics,
)
from kg_builder.layout_dataset import LAYOUTS, get_layout_graph


class TestUnknownCitationDetection:
    def test_detects_citation_id_absent_from_evidence_map(self):
        citations = {"V1": {}, "V2": {}, "V3": {}}
        answer = "The bedroom exceeds requirements [V1] and also cites [V5]."
        unknown = _unknown_citation_details(answer, citations)
        assert unknown == ["V5"]

    def test_no_unknown_citations_when_all_present(self):
        citations = {"V1": {}, "G1": {}}
        answer = "Grounded in [V1] and [G1]."
        assert _unknown_citation_details(answer, citations) == []

    def test_empty_citations_map_flags_any_cited_id(self):
        assert _unknown_citation_details("See [P1].", {}) == ["P1"]


class TestCaseStudyDoesNotLabelFalseAbstentionAsSuccess:
    def test_abstaining_answer_on_answerable_negative_evidence_question(self):
        q = {
            "question_type": "violation_explanation",
            "expected_answer_short": "No, this layout has no requirement violations.",
            "gold_evidence": {
                "rooms": [], "requirements": [], "regulation_clauses": [],
                "document_chunks": [], "reasoning_paths": [],
                "negative_evidence": [{"type": "no_violation_edges"}],
            },
        }
        result = {
            "generated_answer": "I cannot verify compliance without more evidence.",
            "citations": {"V1": {}},
        }
        assert _case_success_status(result, q) == "false_abstention"

    def test_affirming_answer_with_citations_is_success(self):
        q = {
            "question_type": "violation_explanation",
            "expected_answer_short": "No, this layout has no requirement violations.",
            "gold_evidence": {
                "rooms": [], "requirements": [], "regulation_clauses": [],
                "document_chunks": [], "reasoning_paths": [],
                "negative_evidence": [{"type": "no_violation_edges"}],
            },
        }
        result = {
            "generated_answer": "Yes, the layout satisfies all requirements; no violation found.",
            "citations": {"V1": {}, "G1": {}},
        }
        assert _case_success_status(result, q) == "success"

    def test_unanswerable_question_abstaining_is_success(self):
        q = {"question_type": "insufficient_evidence", "gold_evidence": {}}
        result = {
            "generated_answer": "The evidence is insufficient to answer this question.",
            "citations": {},
        }
        assert _case_success_status(result, q) == "success"

    def test_unanswerable_question_not_abstaining_is_over_answer(self):
        q = {"question_type": "insufficient_evidence", "gold_evidence": {}}
        result = {"generated_answer": "The bedroom is 10 m2.", "citations": {"G1": {}}}
        assert _case_success_status(result, q) == "over_answer"

    def test_error_result_needs_manual_review(self):
        q = {"question_type": "violation_explanation", "gold_evidence": {}}
        assert _case_success_status({"error": "boom"}, q) == "needs_manual_review"


class TestViolationGraphModel:
    LAYOUTS_WITH_VIOLATIONS = [
        lid for lid, spec in LAYOUTS.items() if spec.get("violations")
    ]

    def test_every_invalid_layout_has_at_least_one_violation_spec(self):
        invalid_layouts = [
            lid for lid, spec in LAYOUTS.items() if spec["label"] == "invalid"
        ]
        assert set(invalid_layouts) <= set(self.LAYOUTS_WITH_VIOLATIONS)

    @pytest.mark.parametrize("layout_id", LAYOUTS_WITH_VIOLATIONS)
    def test_layout_graph_includes_violation_nodes_and_causal_edges(self, layout_id):
        graph = get_layout_graph(layout_id)
        violation_nodes = [n for n in graph["nodes"] if n[0] == "Violation"]
        assert violation_nodes, f"{layout_id} produced no Violation nodes"

        rel_types = {rel[0] for rel in graph["relationships"]}
        assert "HAS_VIOLATION" in rel_types
        # The Violation->Requirement VIOLATES edge coexists with the
        # original direct Room->Requirement VIOLATES edge (additive model).
        violates_edges = [r for r in graph["relationships"] if r[0] == "VIOLATES"]
        assert any(r[1] == "Room" for r in violates_edges), \
            "original direct Room-VIOLATES->Requirement edge must be preserved"
        assert any(r[1] == "Violation" for r in violates_edges), \
            "new Violation-VIOLATES->Requirement edge must be present"

    def test_privacy_violation_has_real_causal_spatial_fact(self):
        """The bedroom-privacy violation's causal fact is a genuine existing
        ADJACENT_TO edge (bedroom to entrance), not just a property."""
        spec = LAYOUTS["layout_invalid_privacy"]
        violation = spec["violations"][0]
        assert violation["causal_fact_room_id"] == "L5_R1"
        assert ("L5_R1", "L5_R4") in spec["adjacent"] or ("L5_R4", "L5_R1") in spec["adjacent"]


class TestHybridRetrievalIncludesCausalEvidence:
    def test_expand_graph_emits_causal_violation_paths(self, monkeypatch):
        import retrieval.hybrid_graphrag as hg

        room = {"id": "L5_R4", "name": "Bedroom", "type": "bedroom", "area_m2": 10.5}
        requirement = {"id": "REQ_PRIVACY", "name": "BedroomPrivacySeparation"}
        clause = {"id": "CL_PRIVACY", "code": "SAMPLE-CODE 4.4.1"}
        violation = {
            "id": "VIOL_L5_R4", "type": "bedroom_privacy",
            "explanation": "Bedroom is adjacent to the entrance.",
            "observed_value": "adjacent to entrance",
            "expected_value": "separated by circulation space",
        }
        causal_fact = {"id": "L5_R1", "name": "Entrance", "type": "entrance"}

        def fake_run(query, **kwargs):
            if query.strip() == hg.Q_EXPAND_REQUIREMENT.strip():
                return [{
                    "requirement": requirement, "room": room, "clause": clause,
                    "violation": violation, "causal_fact": causal_fact,
                    "violations": [],
                }]
            return []

        monkeypatch.setattr(hg, "_run", fake_run)

        anchors = {"rooms": [], "requirements": ["REQ_PRIVACY"], "topics": []}
        expansion = hg.expand_graph(anchors, layout_id="layout_invalid_privacy")

        path_types = {p["path_type"] for p in expansion["reasoning_paths"]}
        assert "causal_violation_evidence" in path_types
        assert "violation_causal_fact" in path_types

        causal_path = next(
            p for p in expansion["reasoning_paths"]
            if p["path_type"] == "causal_violation_evidence"
        )
        assert causal_path["path"] == [
            "Room:L5_R4", "HAS_VIOLATION", "Violation:VIOL_L5_R4",
            "VIOLATES", "Requirement:REQ_PRIVACY",
        ]

        fact_path = next(
            p for p in expansion["reasoning_paths"]
            if p["path_type"] == "violation_causal_fact"
        )
        assert fact_path["path"] == ["Violation:VIOL_L5_R4", "SUPPORTED_BY_FACT", "Room:L5_R1"]

        violation_evidence = [
            e for e in expansion["graph_evidence"] if e["node_label"] == "Violation"
        ]
        assert violation_evidence and violation_evidence[0]["id"] == "VIOL_L5_R4"


class TestDiagnosticsReportCategories:
    def _minimal_payload(self):
        return {
            "run_metadata": {"llm_provider": "mock", "split": "test", "run_status": "complete"},
            "methods": {},
            "raw": {
                "hybrid_graphrag_llm": [
                    {
                        "question_id": "Q075",  # answerable, negative-evidence question
                        "result": {
                            "question": "Does the apartment pass all currently encoded checks?",
                            "generated_answer": "I cannot verify this without more evidence.",
                            "citations": {},
                        },
                        "failed": False,
                    },
                    {
                        "question_id": "Q071",  # adjacency_check, answerable
                        "result": {
                            "question": "Is the cooking space properly integrated with the main day zone?",
                            # Confident (non-abstaining), uncited answer with
                            # no retrieved graph evidence at all -> retrieval
                            # never found the gold rooms (room_hit_rate 0.0).
                            "generated_answer": "No, they are not integrated.",
                            "citations": {},
                        },
                        "failed": False,
                    },
                ],
            },
        }

    def test_diagnostics_contains_false_abstention_and_missing_layout_entity(self):
        diagnostics = build_diagnostics(self._minimal_payload())
        categories = {row["category"] for row in diagnostics["rows"]}
        assert "false_abstention" in categories
        assert "missing_layout_entity" in categories
