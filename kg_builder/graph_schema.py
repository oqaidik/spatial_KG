"""Graph schema constants for the spatial knowledge graph.

Mirrors docs/graph_schema.md — keep both in sync.
"""

NODE_LABELS = [
    "Building",
    "Floor",
    "Room",
    "Door",
    "Window",
    "Wall",
    "Requirement",
    "RegulationClause",
    "Violation",
    "LayoutCandidate",
    "DocumentChunk",
]

RELATIONSHIP_TYPES = [
    "HAS_FLOOR",
    "CONTAINS_ROOM",
    "ADJACENT_TO",
    "CONNECTED_TO",
    "HAS_DOOR",
    "HAS_WINDOW",
    "BOUNDED_BY",
    "VIOLATES",
    "SUPPORTED_BY",
    "CONTAINS",
    "MENTIONS",
]

# Labels that get a uniqueness constraint on `id`
UNIQUE_ID_LABELS = [
    "Building",
    "Floor",
    "Room",
    "Requirement",
    "RegulationClause",
    "Violation",
]


def schema_summary() -> dict:
    """Return a serializable summary of the schema (used by the backend)."""
    return {
        "node_labels": NODE_LABELS,
        "relationship_types": RELATIONSHIP_TYPES,
        "unique_id_labels": UNIQUE_ID_LABELS,
    }
