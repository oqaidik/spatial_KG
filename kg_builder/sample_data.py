"""Hand-crafted sample floor-plan graph for Phase 0/1.

One building, one floor, five rooms, adjacency/connectivity relations,
three requirements, and one intentional violation: the bedroom area
(7.5 m2) is below the 9.0 m2 minimum.

TODO (Phase 2): replace/augment with graphs extracted from real IFC
files via IfcOpenShell (see gnn/ and kg_builder/ roadmap).
"""

# Nodes: (label, properties). `id` is unique per label.
NODES = [
    ("Building", {"id": "B1", "name": "Sample Residence"}),
    ("Floor", {"id": "F1", "name": "Ground Floor", "level": 0}),
    ("Room", {"id": "R1", "name": "Entrance", "type": "entrance", "area_m2": 4.0}),
    ("Room", {"id": "R2", "name": "Living Room", "type": "living", "area_m2": 22.0}),
    ("Room", {"id": "R3", "name": "Kitchen", "type": "kitchen", "area_m2": 10.5}),
    ("Room", {"id": "R4", "name": "Bedroom", "type": "bedroom", "area_m2": 7.5}),  # intentional violation
    ("Room", {"id": "R5", "name": "Bathroom", "type": "bathroom", "area_m2": 5.0}),
    (
        "Requirement",
        {
            "id": "REQ1",
            "name": "MinBedroomArea",
            "description": "Bedrooms must have a floor area of at least 9.0 m2.",
            "threshold": 9.0,
            "unit": "m2",
            "applies_to": "bedroom",
        },
    ),
    (
        "Requirement",
        {
            "id": "REQ2",
            "name": "KitchenAdjacentLiving",
            "description": "The kitchen should be adjacent to the living room.",
            "threshold": None,
            "unit": None,
            "applies_to": "kitchen",
        },
    ),
    (
        "Requirement",
        {
            "id": "REQ3",
            "name": "BathroomAccessible",
            "description": "Every bathroom must be reachable without passing through a bedroom.",
            "threshold": None,
            "unit": None,
            "applies_to": "bathroom",
        },
    ),
    (
        "RegulationClause",
        {
            "id": "CL1",
            "code": "SAMPLE-CODE 4.2.1",
            "text": "Habitable rooms used for sleeping shall have a minimum floor area of 9 square metres.",
        },
    ),
]

# Relationships: (rel_type, from_label, from_id, to_label, to_id)
RELATIONSHIPS = [
    ("HAS_FLOOR", "Building", "B1", "Floor", "F1"),
    ("CONTAINS_ROOM", "Floor", "F1", "Room", "R1"),
    ("CONTAINS_ROOM", "Floor", "F1", "Room", "R2"),
    ("CONTAINS_ROOM", "Floor", "F1", "Room", "R3"),
    ("CONTAINS_ROOM", "Floor", "F1", "Room", "R4"),
    ("CONTAINS_ROOM", "Floor", "F1", "Room", "R5"),
    # Adjacency (stored one direction, queried undirected)
    ("ADJACENT_TO", "Room", "R1", "Room", "R2"),
    ("ADJACENT_TO", "Room", "R2", "Room", "R3"),
    ("ADJACENT_TO", "Room", "R2", "Room", "R4"),
    ("ADJACENT_TO", "Room", "R4", "Room", "R5"),
    ("ADJACENT_TO", "Room", "R2", "Room", "R5"),
    # Passable connections (doors/openings)
    ("CONNECTED_TO", "Room", "R1", "Room", "R2"),
    ("CONNECTED_TO", "Room", "R2", "Room", "R3"),
    ("CONNECTED_TO", "Room", "R2", "Room", "R4"),
    ("CONNECTED_TO", "Room", "R2", "Room", "R5"),
    # Compliance
    ("VIOLATES", "Room", "R4", "Requirement", "REQ1"),
    ("SUPPORTED_BY", "Requirement", "REQ1", "RegulationClause", "CL1"),
]


def get_sample_graph() -> dict:
    """Return the sample graph as a dict of nodes and relationships."""
    return {"nodes": NODES, "relationships": RELATIONSHIPS}
