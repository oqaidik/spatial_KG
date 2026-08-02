"""Tests for the deterministic entity linker (Phase 4C).

All wording here is deliberately DIFFERENT from the locked `test` split in
evaluation/benchmark_questions.json — these are dev/stress-style
paraphrases used only to validate that the linker generalizes across a
phrase family, not to any single benchmark question id.
"""

import json
from pathlib import Path

from retrieval.entity_linking import (
    CANONICAL_TO_ROOM_NAME,
    EntityLinkResult,
    link_entities,
    linked_room_names,
)

ROOT = Path(__file__).resolve().parent.parent
BENCHMARK_PATH = ROOT / "evaluation" / "benchmark_questions.json"


def _locked_test_questions() -> set[str]:
    """Locked/held-out-style wording that dev-style test fixtures must never
    copy verbatim. Includes both `test` (currently empty, Phase 4D — see
    evaluation/run_full_evaluation.py) and `diagnostic` (the retired-from-
    headline Q069-Q080 paraphrase probes, still sensitive locked wording
    even though they're no longer reported as a headline result)."""
    with open(BENCHMARK_PATH, encoding="utf-8") as f:
        data = json.load(f)
    return {q["question"].strip().lower() for q in data["questions"]
            if q.get("split") in ("test", "diagnostic")}


class TestNoOverlapWithLockedTestSplit:
    """Guard rail: this test file's phrases must never equal locked test
    wording verbatim (paraphrase families are fine; exact copies are not)."""

    PARAPHRASES = [
        "Is the private sleeping room within the minimum floor area?",
        "Is the food preparation zone openly connected to the living zone?",
        "Is the main day area adjacent to the cooking area?",
        "Is the sleeping area separated from the entry point by a circulation buffer?",
        "Is the wet room grouped near the plumbing zone?",
        "Is the sanitary room adjacent to the kitchenette?",
        "Does the passageway provide a circulation buffer for the bedroom?",
        "Is the access door wide enough for accessibility?",
    ]

    def test_paraphrases_are_not_locked_test_questions(self):
        locked = _locked_test_questions()
        for phrase in self.PARAPHRASES:
            assert phrase.strip().lower() not in locked


class TestRoomTypeSynonyms:
    def test_sleeping_synonyms_map_to_bedroom(self):
        for phrase in [
            "Is the private sleeping area large enough?",
            "Does the sleeping room meet the area requirement?",
            "Is the night zone separated from the entrance?",
        ]:
            result = link_entities(phrase)
            assert "bedroom" in result.detected_room_types

    def test_cooking_synonyms_map_to_kitchen(self):
        for phrase in [
            "Is the cooking space connected to the living area?",
            "Is the food preparation zone adjacent to dining?",
        ]:
            result = link_entities(phrase)
            assert "kitchen" in result.detected_room_types

    def test_day_zone_synonyms_map_to_living(self):
        for phrase in [
            "Is the main day zone open to the kitchen?",
            "Is the living zone large enough for gatherings?",
        ]:
            result = link_entities(phrase)
            assert "living" in result.detected_room_types

    def test_wet_room_synonyms_map_to_bathroom(self):
        for phrase in [
            "Is the wet room grouped with the plumbing zone?",
            "Is the sanitary room adjacent to the kitchen?",
        ]:
            result = link_entities(phrase)
            assert "bathroom" in result.detected_room_types

    def test_entry_synonyms_map_to_entrance(self):
        for phrase in [
            "Is the bedroom exposed to the entry zone?",
            "Is there a circulation buffer before the access point?",
        ]:
            result = link_entities(phrase)
            assert "entrance" in result.detected_room_types

    def test_passage_synonyms_map_to_circulation(self):
        for phrase in [
            "Does the hallway separate the bedroom from the entrance?",
            "Is there a corridor buffering the sleeping room?",
        ]:
            result = link_entities(phrase)
            assert "circulation" in result.detected_room_types


class TestRequirementTopics:
    def test_area_topic_detected(self):
        result = link_entities("Does the sleeping room meet the minimum floor area?")
        assert "minimum_area" in result.detected_requirement_topics

    def test_adjacency_topic_detected(self):
        result = link_entities("Is the cooking area openly connected to the living zone?")
        assert "adjacency" in result.detected_requirement_topics

    def test_privacy_topic_detected(self):
        result = link_entities("Is the sleeping area exposed to the entrance without privacy?")
        assert "privacy" in result.detected_requirement_topics

    def test_door_width_topic_detected(self):
        result = link_entities("Does the access door have enough clear opening?")
        assert "door_width" in result.detected_requirement_topics


class TestSpatialRelations:
    def test_not_adjacent_detected(self):
        result = link_entities("Is the kitchen not adjacent to the living zone?")
        assert "not_adjacent" in result.detected_spatial_relations

    def test_circulation_buffer_detected(self):
        result = link_entities("Is the bedroom separated by circulation from the entrance?")
        assert "circulation_buffer" in result.detected_spatial_relations


class TestStructuredResult:
    def test_returns_entity_link_result_dataclass(self):
        result = link_entities("Is the sleeping area large enough?")
        assert isinstance(result, EntityLinkResult)
        d = result.to_dict()
        assert set(d) == {
            "question", "detected_room_types", "detected_requirement_topics",
            "detected_spatial_relations", "normalized_terms", "match_source",
            "confidence",
        }

    def test_confidence_zero_when_nothing_matched(self):
        result = link_entities("What color is the sky today?")
        assert result.confidence == 0.0
        assert result.detected_room_types == []

    def test_confidence_increases_with_more_hits(self):
        weak = link_entities("Is the sleeping area fine?")
        strong = link_entities(
            "Is the private sleeping area within the minimum floor area and "
            "separated from the entry by a circulation buffer?"
        )
        assert strong.confidence >= weak.confidence

    def test_normalized_terms_map_to_graph_room_names(self):
        result = link_entities("Is the cooking space adjacent to the day zone?")
        for name in result.normalized_terms["room_types"]:
            assert name in CANONICAL_TO_ROOM_NAME.values()


class TestLinkedRoomNames:
    def test_returns_graph_room_name_fragments(self):
        names = linked_room_names("Is the sleeping room adjacent to the cooking area?")
        assert "Bedroom" in names
        assert "Kitchen" in names


class TestNotHardcodedToASingleQuestion:
    """The linker must not rely on any specific benchmark question id or a
    single memorized sentence — it should generalize across a phrase family
    using independent, differently-worded inputs."""

    def test_generalizes_across_many_independent_bedroom_phrasings(self):
        phrasings = [
            "sleeping area", "sleeping room", "private sleeping space",
            "night zone", "master bedroom",
        ]
        results = [link_entities(f"Is the {p} compliant?") for p in phrasings]
        assert all("bedroom" in r.detected_room_types for r in results)
        # No single hardcoded lookup table keyed by question id / literal
        # full-sentence match is being used — confirm the module has no
        # such per-question special case.
        import inspect

        import retrieval.entity_linking as el
        source = inspect.getsource(el)
        assert "Q0" not in source and "question_id" not in source
