"""Tests for Phase 4C: entity-linking integration into retrieval, valid-
layout compliance verification, and prompt-template grounding rules.

Wording used here is dev/stress-style paraphrasing, never the locked
`test` split's exact strings (see tests/test_entity_linking.py for the
overlap guard)."""

from llm.prompt_templates import (
    GROUNDING_RULES,
    cypher_llm_prompt,
    hybrid_graphrag_prompt,
)


class TestHybridAnchorEntitiesUsesEntityLinking:
    def test_paraphrased_room_wording_anchors_via_entity_linker(self, monkeypatch):
        import retrieval.hybrid_graphrag as hg

        monkeypatch.setattr(hg, "_run", lambda *a, **k: [])
        anchors = hg.anchor_entities(
            "Is the sleeping area within the minimum floor area?", chunks=[]
        )
        assert "Bedroom" in anchors["rooms"]
        assert "entity_linking" in anchors
        assert "bedroom" in anchors["entity_linking"]["detected_room_types"]

    def test_literal_keyword_anchoring_still_works(self, monkeypatch):
        import retrieval.hybrid_graphrag as hg

        monkeypatch.setattr(hg, "_run", lambda *a, **k: [])
        anchors = hg.anchor_entities("Is the kitchen adjacent to the living room?", chunks=[])
        assert "Kitchen" in anchors["rooms"]
        assert "Living Room" in anchors["rooms"]


class TestCypherRoomWordFallsBackToEntityLinking:
    def test_paraphrased_room_word_detected(self):
        from retrieval.cypher_retrieval import _room_in_question

        assert _room_in_question("Is the cooking space large enough?") is not None

    def test_literal_room_word_still_detected_first(self):
        from retrieval.cypher_retrieval import _room_in_question

        assert _room_in_question("Is the bedroom compliant?") == "bedroom"


class TestValidLayoutComplianceCheck:
    def test_compliance_check_includes_room_and_requirement_evidence(self, monkeypatch):
        import retrieval.cypher_retrieval as cr

        room = {"id": "L1_R4", "name": "Bedroom", "type": "bedroom", "area_m2": 10.0}
        requirement = {
            "id": "REQ1", "name": "MinBedroomArea", "threshold": 9.0,
            "unit": "m2", "applies_to": "bedroom",
        }

        def fake_run(query, **kwargs):
            if query.strip() == cr.Q_ROOM_BY_TYPE.strip():
                return [{"room": room}]
            if query.strip() == cr.Q_APPLICABLE_REQUIREMENTS.strip():
                return [{"requirement": requirement, "clause": None}]
            if query.strip() == cr.Q_ROOM_VIOLATES_REQUIREMENT.strip():
                return [{"violates": False, "violation": None}]
            return []

        monkeypatch.setattr(cr, "_run", fake_run)
        result = cr.check_room_compliance("bedroom", layout_id="layout_valid_compact")

        labels = {e["node_label"] for e in result["evidence"]}
        assert "Room" in labels and "Requirement" in labels
        assert result["checks"][0]["status"] == "passes"
        assert "satisfies" in result["answer"]

    def test_compliance_check_reports_violation_when_present(self, monkeypatch):
        import retrieval.cypher_retrieval as cr

        room = {"id": "L6_R4", "name": "Bedroom", "type": "bedroom", "door_width_m": 0.7}
        requirement = {
            "id": "REQ_DOOR_WIDTH", "name": "MinDoorWidth", "threshold": 0.8,
            "unit": "m", "applies_to": "door",
        }
        violation = {"id": "VIOL_L6_R4", "explanation": "door too narrow"}

        def fake_run(query, **kwargs):
            if query.strip() == cr.Q_ROOM_BY_TYPE.strip():
                return [{"room": room}]
            if query.strip() == cr.Q_APPLICABLE_REQUIREMENTS.strip():
                return [{"requirement": requirement, "clause": None}]
            if query.strip() == cr.Q_ROOM_VIOLATES_REQUIREMENT.strip():
                return [{"violates": True, "violation": violation}]
            return []

        monkeypatch.setattr(cr, "_run", fake_run)
        result = cr.check_room_compliance("bedroom", layout_id="layout_accessibility_issue")

        assert result["checks"][0]["status"] == "fails"
        assert any(e["node_label"] == "Violation" for e in result["evidence"])

    def test_no_room_found_reports_clearly(self, monkeypatch):
        import retrieval.cypher_retrieval as cr

        monkeypatch.setattr(cr, "_run", lambda *a, **k: [])
        result = cr.check_room_compliance("nonexistent", layout_id="layout_valid_compact")
        assert result["evidence"] == []
        assert "No room matching" in result["answer"]


class TestPromptTemplatesForbidUnknownCitationsAndFloorPlanDenial:
    def test_grounding_rules_forbid_inventing_citations(self):
        assert "Never invent" in GROUNDING_RULES

    def test_grounding_rules_forbid_no_floor_plan_denial(self):
        assert "no floor plan" in GROUNDING_RULES.lower()
        assert "layout graph evidence was retrieved" in GROUNDING_RULES.lower()

    def test_grounding_rules_prefer_causal_evidence_over_bare_violates(self):
        assert "Violation node" in GROUNDING_RULES

    def test_grounding_rules_allow_affirmative_valid_answers(self):
        assert "satisfies" in GROUNDING_RULES.lower()

    def test_cypher_and_hybrid_prompts_include_grounding_rules(self):
        for prompt in (
            cypher_llm_prompt("Q?", "Evidence: none"),
            hybrid_graphrag_prompt("Q?", "Evidence: none"),
        ):
            assert "Never invent" in prompt
