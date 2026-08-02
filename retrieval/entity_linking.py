"""Deterministic entity linking for functional/paraphrased AEC phrases
(Phase 4C).

Maps functional room descriptions ("private sleeping area", "cooking
space", "main day zone", ...) to the canonical room-type vocabulary used
by the graph (Room.type / Room.name) and by requirement/topic keywords
used for graph expansion. This is intentionally a small, deterministic,
rule-based linker — not an ML entity linker — so behavior stays auditable
and fully offline.

IMPORTANT: phrase families here are generic AEC vocabulary, not tuned to
any single benchmark question. They are validated in
tests/test_entity_linking.py against dev/stress-style paraphrases only;
the locked `test` split's exact wording must never be copied into this
module or its tests (see evaluation/benchmark_questions.json).

Canonical room-type vocabulary: bedroom, kitchen, living, dining, bathroom,
entrance, circulation, door, window, storage, habitable_room.
Canonical requirement-topic vocabulary: minimum_area, adjacency,
wet_room_grouping, privacy, door_width, accessibility.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# Canonical vocabulary
# ---------------------------------------------------------------------------

CANONICAL_ROOM_TYPES = [
    "bedroom", "kitchen", "living", "dining", "bathroom",
    "entrance", "circulation", "door", "window", "storage",
    "habitable_room",
]

# canonical room type -> the Room.name substring used by Cypher/keyword
# matching elsewhere in the codebase (retrieval/hybrid_graphrag.ROOM_KEYWORDS,
# retrieval/cypher_retrieval._ROOM_WORDS).
CANONICAL_TO_ROOM_NAME = {
    "bedroom": "Bedroom",
    "kitchen": "Kitchen",
    "living": "Living Room",
    "dining": "Living Room",  # shared open living/dining zone in the dataset
    "bathroom": "Bathroom",
    "entrance": "Entrance",
    "storage": "Storage",
}

CANONICAL_REQUIREMENT_TOPICS = [
    "minimum_area", "adjacency", "wet_room_grouping", "privacy",
    "door_width", "accessibility",
]

CANONICAL_SPATIAL_RELATIONS = [
    "adjacent", "connected", "circulation_buffer", "not_adjacent",
]

# ---------------------------------------------------------------------------
# Phrase families: (regex, canonical_target). Ordered; first match per
# category wins for a given phrase. Word-boundary matching, case-insensitive.
# These are generic functional/synonym phrasings, not literal test-question
# strings.
# ---------------------------------------------------------------------------

_ROOM_PHRASES: list[tuple[str, str]] = [
    # bedroom / sleeping
    (r"\b(private\s+)?sleeping\s+(area|room|space|zone)\b", "bedroom"),
    (r"\bbed\s*room\b", "bedroom"),
    (r"\bmaster\s+bedroom\b", "bedroom"),
    (r"\brest(ing)?\s+room\b", "bedroom"),
    (r"\bnight\s+zone\b", "bedroom"),
    # kitchen / cooking
    (r"\bcooking\s+(space|area|zone|room)s?\b", "kitchen"),
    (r"\bfood\s+preparation\s+(zone|area|space)s?\b", "kitchen"),
    (r"\bkitchen(ette)?\b", "kitchen"),
    (r"\bcooking\b", "kitchen"),
    # living / dining / day zone
    (r"\bmain\s+day\s+(zone|area)s?\b", "living"),
    (r"\bday\s+(zone|area)s?\b", "living"),
    (r"\bliving\s+(zone|area|room|space)s?\b", "living"),
    (r"\bcommunal\s+(living\s+)?(space|area|zone)s?\b", "living"),
    (r"\bdining\s+(area|zone|room|space)s?\b", "dining"),
    (r"\bgathering\s+space\b", "living"),
    # bathroom / wet room
    (r"\bwet\s+room\b", "bathroom"),
    (r"\bsanitary\s+room\b", "bathroom"),
    (r"\bbath\s*room\b", "bathroom"),
    (r"\btoilet\s+room\b", "bathroom"),
    (r"\bwc\b", "bathroom"),
    # entrance / entry
    (r"\bentry\s+(zone|point|area|space)\b", "entrance"),
    (r"\baccess\s+point\b", "entrance"),
    (r"\bfront\s+door\s+area\b", "entrance"),
    (r"\bentrance\b", "entrance"),
    (r"\bentry\b", "entrance"),
    # circulation / passage
    (r"\bpassage(way)?\b", "circulation"),
    (r"\bhallway\b", "circulation"),
    (r"\bcorridor\b", "circulation"),
    (r"\bcirculation\s+(space|zone|area|buffer)\b", "circulation"),
    (r"\btransition\s+space\b", "circulation"),
    # door / opening
    (r"\baccess\s+door\b", "door"),
    (r"\bopening\b", "door"),
    (r"\bdoorway\b", "door"),
    (r"\bdoor\b", "door"),
    # window
    (r"\bwindow\b", "window"),
    (r"\bglazing\b", "window"),
    # storage
    (r"\bstorage\s+(space|room|zone)?\b", "storage"),
    (r"\bstore\s*room\b", "storage"),
    # generic habitable room
    (r"\bhabitable\s+room\b", "habitable_room"),
]

_TOPIC_PHRASES: list[tuple[str, str]] = [
    (r"\bminimum\s+(floor\s+)?area\b", "minimum_area"),
    (r"\bfloor\s+area\b", "minimum_area"),
    (r"\bsquare\s+meters?\b|\bm2\b|\bm²\b", "minimum_area"),
    (r"\badjacen(t|cy)\b", "adjacency"),
    (r"\bopenly\s+connected\b|\bopen\s+plan\b", "adjacency"),
    (r"\bwet\s+room(s)?\b|\bplumbing\s+zone\b|\bwet\s+zone\b", "wet_room_grouping"),
    (r"\bgrouped?\b.*\bplumbing\b|\bplumbing\b.*\bgroup", "wet_room_grouping"),
    (r"\bprivacy\b|\bexposed\s+to\s+the\s+entrance\b|\bpassage\s+room\b", "privacy"),
    (r"\bdoor\s+width\b|\bclear\s+opening\b", "door_width"),
    (r"\baccessib(le|ility)\b", "accessibility"),
]

_RELATION_PHRASES: list[tuple[str, str]] = [
    (r"\bnot\s+adjacent\b|\bnot\s+directly\s+adjacent\b", "not_adjacent"),
    (r"\badjacent\b|\badjacency\b", "adjacent"),
    (r"\bconnected\b|\bconnectivity\b", "connected"),
    (r"\bcirculation\s+buffer\b|\bseparated\s+by\s+circulation\b", "circulation_buffer"),
]


@dataclass
class EntityLinkResult:
    """Structured, deterministic entity-linking result for one question."""

    question: str
    detected_room_types: list[str] = field(default_factory=list)
    detected_requirement_topics: list[str] = field(default_factory=list)
    detected_spatial_relations: list[str] = field(default_factory=list)
    normalized_terms: dict[str, list[str]] = field(default_factory=dict)
    match_source: dict[str, str] = field(default_factory=dict)
    confidence: float = 0.0

    def to_dict(self) -> dict:
        return {
            "question": self.question,
            "detected_room_types": self.detected_room_types,
            "detected_requirement_topics": self.detected_requirement_topics,
            "detected_spatial_relations": self.detected_spatial_relations,
            "normalized_terms": self.normalized_terms,
            "match_source": self.match_source,
            "confidence": self.confidence,
        }


def _match_all(text: str, phrases: list[tuple[str, str]]) -> tuple[list[str], dict[str, str]]:
    """Return (ordered unique canonical targets, {canonical: matched phrase})."""
    hits: list[str] = []
    sources: dict[str, str] = {}
    for pattern, canonical in phrases:
        match = re.search(pattern, text, re.IGNORECASE)
        if match and canonical not in hits:
            hits.append(canonical)
            sources[canonical] = match.group(0).strip().lower()
    return hits, sources


def link_entities(question: str) -> EntityLinkResult:
    """Deterministically link a question's functional AEC phrasing to
    canonical room types, requirement topics, and spatial relations.

    General-purpose phrase-family matching — not tied to any individual
    benchmark question id.
    """
    text = question or ""
    room_types, room_sources = _match_all(text, _ROOM_PHRASES)
    topics, topic_sources = _match_all(text, _TOPIC_PHRASES)
    relations, relation_sources = _match_all(text, _RELATION_PHRASES)

    match_source = {**room_sources, **topic_sources, **relation_sources}
    normalized_terms = {
        "room_types": [CANONICAL_TO_ROOM_NAME.get(t, t) for t in room_types],
        "requirement_topics": list(topics),
        "spatial_relations": list(relations),
    }

    n_hits = len(room_types) + len(topics) + len(relations)
    if n_hits == 0:
        confidence = 0.0
    else:
        # More independent phrase-family hits -> higher confidence; capped.
        confidence = round(min(0.5 + 0.15 * n_hits, 1.0), 4)

    return EntityLinkResult(
        question=question,
        detected_room_types=room_types,
        detected_requirement_topics=topics,
        detected_spatial_relations=relations,
        normalized_terms=normalized_terms,
        match_source=match_source,
        confidence=confidence,
    )


def linked_room_names(question: str) -> list[str]:
    """Convenience helper: canonical Room.name fragments detected in
    `question`, for callers that only need the room-name list (e.g.
    retrieval/hybrid_graphrag.anchor_entities)."""
    result = link_entities(question)
    return sorted({CANONICAL_TO_ROOM_NAME[t] for t in result.detected_room_types
                   if t in CANONICAL_TO_ROOM_NAME})
