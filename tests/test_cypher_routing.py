"""Routing-decision tests for the Cypher-only baseline's keyword router
(Phase 4D).

These test the *routing signals* directly (`_GENERIC_DEFECT_RE`,
`_CONNECT_RE`, `_room_in_question`) rather than `answer_sample_question`
end-to-end, so they run without a live Neo4j connection — see
`tests/test_cypher_routing_live.py` for the live-DB integration tests that
verify the full routed query actually returns correct evidence.

All wording here is deliberately DIFFERENT from the locked `test`/
`diagnostic` split in evaluation/benchmark_questions.json (dev/stress-style
phrasing only) — see TestNoOverlapWithLockedSplit.
"""

import json
from pathlib import Path

from retrieval.cypher_retrieval import (
    _CONNECT_RE,
    _GENERIC_DEFECT_RE,
    _room_in_question,
)
from retrieval.entity_linking import link_entities

ROOT = Path(__file__).resolve().parent.parent
BENCHMARK_PATH = ROOT / "evaluation" / "benchmark_questions.json"


def _locked_questions() -> set[str]:
    with open(BENCHMARK_PATH, encoding="utf-8") as f:
        data = json.load(f)
    return {q["question"].strip().lower() for q in data["questions"]
            if q.get("split") in ("test", "diagnostic")}


class TestNoOverlapWithLockedSplit:
    """Guard rail: adversarial phrases below must never equal locked
    test/diagnostic wording verbatim (near-misses are fine; exact copies
    are not)."""

    def test_phrases_are_not_locked_questions(self):
        locked = _locked_questions()
        for phrase in _ADVERSARIAL_NON_MATCHES + _ADVERSARIAL_CONNECT_NON_MATCHES:
            assert phrase.strip().lower() not in locked


# Ordinary AEC questions that must NOT trigger the generic compliance-defect
# fallback, even though they share individual words with the Phase 4C
# paraphrase family (this is exactly what "narrow the regex" (Phase 4D)
# guards against regressing back to).
_ADVERSARIAL_NON_MATCHES = [
    "What is the failure temperature rating of the fire-rated door?",
    "Is there a known problem with the window glazing supplier?",
    "Is a 900mm clear opening acceptable for a service corridor?",
    "What is the ceiling height of the bedroom?",
    "How much enclosed storage space must a dwelling provide?",
    "What does the daylight requirement say about windows in habitable rooms?",
    "Which formalized requirement applies to the kitchen in this project?",
    "Does the garage comply with the parking requirements?",
]

_ADVERSARIAL_CONNECT_NON_MATCHES = [
    "The door connector hardware must be corrosion-resistant.",
    "Is the fire-rated connection between floors documented?",
]


class TestGenericDefectRegexNarrowness:
    def test_bare_words_do_not_match(self):
        for phrase in _ADVERSARIAL_NON_MATCHES:
            assert _GENERIC_DEFECT_RE.search(phrase.lower()) is None, phrase

    def test_compound_phrases_still_match(self):
        # The Phase 4C paraphrase family this regex exists to route.
        must_match = [
            "what compliance defect does this unit contain?",
            "which encoded rule makes this candidate fail?",
            "does the apartment pass all currently encoded checks?",
            "which graph path explains the failed compliance decision?",
            "is the access route acceptable under the encoded door-width requirement?",
            "is there any compliance problem, or is the layout acceptable?",
            "is everything fine with this apartment?",
            "which spatial rule is broken here?",
            "what accessibility rule fails for the bedroom's door?",
        ]
        for phrase in must_match:
            assert _GENERIC_DEFECT_RE.search(phrase) is not None, phrase


class TestConnectRegexRequiresTwoRooms:
    def test_connect_word_alone_is_not_enough(self):
        """`_CONNECT_RE` matching 'connect'/'integrat' is necessary but not
        sufficient — the router only takes the two-room adjacency branch
        when entity linking also resolves >=2 distinct room types. These
        phrases contain 'connect'-like substrings but don't name two rooms,
        so they must not be mistaken for a two-room connectivity question."""
        for phrase in _ADVERSARIAL_CONNECT_NON_MATCHES:
            linked = link_entities(phrase).detected_room_types
            matches_word = bool(_CONNECT_RE.search(phrase.lower()))
            # It's fine if the bare substring matches; what matters is that
            # fewer than two rooms were resolved, so the router's `elif`
            # falls through instead of calling check_room_connectivity.
            if matches_word:
                assert len(linked) < 2, phrase

    def test_two_functional_rooms_resolve_for_connect_phrasing(self):
        linked = link_entities(
            "Is the cooking space connected to the main day zone?"
        ).detected_room_types
        assert set(linked) >= {"kitchen", "living"}


class TestRoomWordExtractionAdversarial:
    def test_no_false_positive_room_for_unrelated_question(self):
        # "storage" substring inside "restoration" must not be mistaken for
        # the storage room type via naive substring matching.
        assert _room_in_question(
            "What is the historical restoration policy for this facade?"
        ) != "storage"
