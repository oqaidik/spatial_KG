"""Multi-layout floor-plan dataset with controlled violations (Phase 4A).

Six layout candidates, each a small apartment graph with a known
valid/invalid label and (for invalid ones) exactly one controlled violation
type. Requirement and RegulationClause nodes are SHARED across layouts;
rooms/buildings/floors are layout-specific. The legacy sample layout
(kg_builder/sample_data.py) is preserved verbatim as the default layout
`layout_invalid_bedroom_area` (room ids R1..R5) so the Phase 2/3 benchmark
questions and scripts keep working unchanged.

TODO (Phase 4B+): replace/augment with graphs extracted from real IFC files.
"""

from kg_builder.sample_data import NODES as _LEGACY_NODES
from kg_builder.sample_data import RELATIONSHIPS as _LEGACY_RELS

DEFAULT_LAYOUT_ID = "layout_invalid_bedroom_area"

# ---------------------------------------------------------------------------
# Shared requirements and regulation clauses (loaded once, MERGEd by id)
# ---------------------------------------------------------------------------

SHARED_REQUIREMENTS = [
    # REQ1..REQ3 come from sample_data (legacy ids, kept stable).
    {
        "id": "REQ_WETROOM",
        "name": "WetRoomGrouping",
        "description": "Wet rooms (kitchen, bathroom) should be grouped near the plumbing zone.",
        "threshold": None, "unit": None, "applies_to": "bathroom",
    },
    {
        "id": "REQ_PRIVACY",
        "name": "BedroomPrivacySeparation",
        "description": "Bedrooms must not be directly exposed to the entrance; access must pass through a circulation space.",
        "threshold": None, "unit": None, "applies_to": "bedroom",
    },
    {
        "id": "REQ_DOOR_WIDTH",
        "name": "MinDoorWidth",
        "description": "Internal doors serving habitable rooms must have a clear opening width of at least 0.8 m.",
        "threshold": 0.8, "unit": "m", "applies_to": "door",
    },
]

SHARED_CLAUSES = [
    # CL1 comes from sample_data.
    {"id": "CL_KITCHEN", "code": "SAMPLE-CODE 4.2.2",
     "text": "The kitchen shall be directly adjacent to, or openly connected with, the living or dining area."},
    {"id": "CL_WETROOM", "code": "SAMPLE-CODE 4.5.3",
     "text": "Wet rooms should be grouped horizontally and stacked vertically to consolidate service shafts."},
    {"id": "CL_PRIVACY", "code": "SAMPLE-CODE 4.4.1",
     "text": "Bedrooms shall not serve as passage rooms and shall be separated from the entrance by circulation space."},
    {"id": "CL_DOOR", "code": "SAMPLE-CODE 4.4.2",
     "text": "Internal doors serving habitable rooms shall provide a clear opening width of at least 0.80 metres."},
]

# (requirement_id, clause_id) SUPPORTED_BY pairs. REQ1->CL1 comes from
# sample_data; these cover the new violation types.
SHARED_SUPPORTED_BY = [
    ("REQ2", "CL_KITCHEN"),
    ("REQ_WETROOM", "CL_WETROOM"),
    ("REQ_PRIVACY", "CL_PRIVACY"),
    ("REQ_DOOR_WIDTH", "CL_DOOR"),
]

# ---------------------------------------------------------------------------
# Layout candidates
# ---------------------------------------------------------------------------
# Room tuples: (id, name, type, area_m2, extra_props)

LAYOUTS = {
    "layout_valid_compact": {
        "label": "valid",
        "violation_type": None,
        "description": "Valid compact apartment: all requirements satisfied.",
        "building": {"id": "L1_B", "name": "Compact Residence"},
        "floor": {"id": "L1_F", "name": "Ground Floor", "level": 0},
        "rooms": [
            ("L1_R1", "Entrance", "entrance", 4.0, {}),
            ("L1_R2", "Living Room", "living", 20.0, {}),
            ("L1_R3", "Kitchen", "kitchen", 9.5, {}),
            ("L1_R4", "Bedroom", "bedroom", 10.0, {"door_width_m": 0.9}),
            ("L1_R5", "Bathroom", "bathroom", 4.5, {}),
            ("L1_R6", "Storage", "storage", 2.0, {}),
        ],
        "adjacent": [
            ("L1_R1", "L1_R2"), ("L1_R2", "L1_R3"), ("L1_R2", "L1_R4"),
            ("L1_R2", "L1_R5"), ("L1_R3", "L1_R5"), ("L1_R2", "L1_R6"),
        ],
        "connected": [
            ("L1_R1", "L1_R2"), ("L1_R2", "L1_R3"), ("L1_R2", "L1_R4"),
            ("L1_R2", "L1_R5"), ("L1_R2", "L1_R6"),
        ],
        "violations": [],
    },
    # Legacy sample layout — data comes verbatim from sample_data.py (R1..R5).
    "layout_invalid_bedroom_area": {
        "label": "invalid",
        "violation_type": "minimum_bedroom_area",
        "description": "Bedroom (7.5 m2) below the 9.0 m2 minimum (legacy sample layout).",
        "legacy": True,
        "violations": [
            {
                "room_id": "R4", "requirement_id": "REQ1",
                "violation_id": "VIOL_R4", "type": "minimum_bedroom_area",
                "explanation": "Bedroom floor area (7.5 m2) is below the "
                "9.0 m2 minimum required for a habitable sleeping room.",
                "observed_value": "7.5 m2", "expected_value": ">= 9.0 m2",
                "causal_fact_room_id": "R4",  # property-based: the room's own area_m2
            },
        ],
    },
    "layout_invalid_kitchen_adjacency": {
        "label": "invalid",
        "violation_type": "kitchen_adjacency",
        "description": "Kitchen is isolated next to the entrance, not adjacent to the living area.",
        "building": {"id": "L3_B", "name": "Split Residence"},
        "floor": {"id": "L3_F", "name": "Ground Floor", "level": 0},
        "rooms": [
            ("L3_R1", "Entrance", "entrance", 5.0, {}),
            ("L3_R2", "Living Room", "living", 21.0, {}),
            ("L3_R3", "Kitchen", "kitchen", 10.0, {}),
            ("L3_R4", "Bedroom", "bedroom", 11.0, {}),
            ("L3_R5", "Bathroom", "bathroom", 5.0, {}),
        ],
        "adjacent": [
            ("L3_R1", "L3_R3"), ("L3_R1", "L3_R2"), ("L3_R2", "L3_R4"),
            ("L3_R4", "L3_R5"), ("L3_R2", "L3_R5"),
        ],
        "connected": [
            ("L3_R1", "L3_R3"), ("L3_R1", "L3_R2"), ("L3_R2", "L3_R4"),
            ("L3_R2", "L3_R5"),
        ],
        "violations": [
            {
                "room_id": "L3_R3", "requirement_id": "REQ2",
                "violation_id": "VIOL_L3_R3", "type": "kitchen_adjacency",
                "explanation": "Kitchen L3_R3 has no ADJACENT_TO or "
                "CONNECTED_TO edge to Living Room L3_R2 — the kitchen is "
                "isolated next to the entrance instead.",
                "observed_value": "not adjacent to living room",
                "expected_value": "adjacent to living/dining area",
                # Absence of an edge can't be cited as a fact node; point at
                # the room the kitchen SHOULD be (but isn't) adjacent to.
                "causal_fact_room_id": "L3_R2",
            },
        ],
    },
    "layout_invalid_bathroom_plumbing": {
        "label": "invalid",
        "violation_type": "wet_room_grouping",
        "description": "Bathroom is on the opposite side of the plan from the kitchen; wet rooms are not grouped.",
        "building": {"id": "L4_B", "name": "Stretched Residence"},
        "floor": {"id": "L4_F", "name": "Ground Floor", "level": 0},
        "rooms": [
            ("L4_R1", "Entrance", "entrance", 4.0, {}),
            ("L4_R2", "Living Room", "living", 24.0, {}),
            ("L4_R3", "Kitchen", "kitchen", 10.0, {}),
            ("L4_R4", "Bedroom", "bedroom", 12.0, {}),
            ("L4_R5", "Bathroom", "bathroom", 4.5, {}),
        ],
        "adjacent": [
            ("L4_R1", "L4_R2"), ("L4_R1", "L4_R3"), ("L4_R2", "L4_R4"),
            ("L4_R4", "L4_R5"),
        ],
        "connected": [
            ("L4_R1", "L4_R2"), ("L4_R1", "L4_R3"), ("L4_R2", "L4_R4"),
            ("L4_R4", "L4_R5"),
        ],
        "violations": [
            {
                "room_id": "L4_R5", "requirement_id": "REQ_WETROOM",
                "violation_id": "VIOL_L4_R5", "type": "wet_room_grouping",
                "explanation": "Bathroom L4_R5 has no ADJACENT_TO or "
                "CONNECTED_TO edge to Kitchen L4_R3 — the wet rooms are on "
                "opposite sides of the plan instead of grouped near a "
                "shared plumbing zone.",
                "observed_value": "not adjacent/connected to kitchen",
                "expected_value": "grouped horizontally with other wet rooms",
                "causal_fact_room_id": "L4_R3",
            },
        ],
    },
    "layout_invalid_privacy": {
        "label": "invalid",
        "violation_type": "bedroom_privacy",
        "description": "Bedroom opens directly onto the entrance, violating privacy separation.",
        "building": {"id": "L5_B", "name": "Exposed Residence"},
        "floor": {"id": "L5_F", "name": "Ground Floor", "level": 0},
        "rooms": [
            ("L5_R1", "Entrance", "entrance", 4.5, {}),
            ("L5_R2", "Living Room", "living", 19.0, {}),
            ("L5_R3", "Kitchen", "kitchen", 9.5, {}),
            ("L5_R4", "Bedroom", "bedroom", 10.5, {}),
            ("L5_R5", "Bathroom", "bathroom", 5.0, {}),
        ],
        "adjacent": [
            ("L5_R1", "L5_R4"), ("L5_R1", "L5_R2"), ("L5_R2", "L5_R3"),
            ("L5_R2", "L5_R5"), ("L5_R4", "L5_R2"),
        ],
        "connected": [
            ("L5_R1", "L5_R4"), ("L5_R1", "L5_R2"), ("L5_R2", "L5_R3"),
            ("L5_R2", "L5_R5"),
        ],
        "violations": [
            {
                "room_id": "L5_R4", "requirement_id": "REQ_PRIVACY",
                "violation_id": "VIOL_L5_R4", "type": "bedroom_privacy",
                "explanation": "Bedroom L5_R4 is directly ADJACENT_TO and "
                "CONNECTED_TO Entrance L5_R1, with no intervening "
                "circulation space, so it is exposed to the entrance in "
                "violation of the privacy-separation requirement.",
                "observed_value": "adjacent/connected to entrance",
                "expected_value": "separated from entrance by circulation space",
                # This one IS a real, retrievable graph fact (the ADJACENT_TO
                # edge to the entrance already in `adjacent` above).
                "causal_fact_room_id": "L5_R1",
            },
        ],
    },
    "layout_accessibility_issue": {
        "label": "invalid",
        "violation_type": "door_width",
        "description": "Bedroom door clear width 0.7 m, below the 0.8 m accessibility minimum.",
        "building": {"id": "L6_B", "name": "Narrow Residence"},
        "floor": {"id": "L6_F", "name": "Ground Floor", "level": 0},
        "rooms": [
            ("L6_R1", "Entrance", "entrance", 4.0, {}),
            ("L6_R2", "Living Room", "living", 22.0, {}),
            ("L6_R3", "Kitchen", "kitchen", 10.0, {}),
            ("L6_R4", "Bedroom", "bedroom", 11.5, {"door_width_m": 0.7}),
            ("L6_R5", "Bathroom", "bathroom", 5.0, {}),
        ],
        "adjacent": [
            ("L6_R1", "L6_R2"), ("L6_R2", "L6_R3"), ("L6_R2", "L6_R4"),
            ("L6_R4", "L6_R5"), ("L6_R2", "L6_R5"),
        ],
        "connected": [
            ("L6_R1", "L6_R2"), ("L6_R2", "L6_R3"), ("L6_R2", "L6_R4"),
            ("L6_R2", "L6_R5"),
        ],
        "violations": [
            {
                "room_id": "L6_R4", "requirement_id": "REQ_DOOR_WIDTH",
                "violation_id": "VIOL_L6_R4", "type": "door_width",
                "explanation": "Bedroom L6_R4 door clear opening width "
                "(0.7 m) is below the 0.8 m accessibility minimum.",
                "observed_value": "0.7 m", "expected_value": ">= 0.8 m",
                "causal_fact_room_id": "L6_R4",  # property-based: door_width_m
            },
        ],
    },
}


def list_layouts() -> list[dict]:
    """Short summaries of all layouts (used by GET /layouts)."""
    return [
        {
            "layout_id": layout_id,
            "label": spec["label"],
            "violation_type": spec["violation_type"],
            "description": spec["description"],
            "is_default": layout_id == DEFAULT_LAYOUT_ID,
        }
        for layout_id, spec in LAYOUTS.items()
    ]


def get_shared_graph() -> dict:
    """Shared Requirement/RegulationClause nodes and SUPPORTED_BY edges
    (in addition to those defined in sample_data.py)."""
    nodes = [("Requirement", dict(r)) for r in SHARED_REQUIREMENTS]
    nodes += [("RegulationClause", dict(c)) for c in SHARED_CLAUSES]
    relationships = [
        ("SUPPORTED_BY", "Requirement", req_id, "RegulationClause", clause_id)
        for req_id, clause_id in SHARED_SUPPORTED_BY
    ]
    return {"nodes": nodes, "relationships": relationships}


def _violation_graph(violations: list[dict]) -> tuple[list, list]:
    """Violation nodes + causal-evidence edges (Phase 4B-2), ADDITIVE to the
    existing direct Room-[:VIOLATES]->Requirement edge (kept unchanged so
    all existing benchmark gold reasoning paths stay valid).

    Emits, per violation:
        Room  -[:HAS_VIOLATION]-> Violation
        Violation -[:VIOLATES]-> Requirement
        Violation -[:SUPPORTED_BY_FACT]-> Room   (the room carrying the
            causal spatial/property fact — itself for property-based
            violations like area/door-width, or the "should have been
            adjacent to" room for missing-adjacency violations)
    """
    nodes, rels = [], []
    for v in violations:
        nodes.append((
            "Violation",
            {
                "id": v["violation_id"],
                "type": v["type"],
                "explanation": v["explanation"],
                "observed_value": v.get("observed_value"),
                "expected_value": v.get("expected_value"),
            },
        ))
        rels.append(("HAS_VIOLATION", "Room", v["room_id"], "Violation", v["violation_id"]))
        rels.append(("VIOLATES", "Violation", v["violation_id"], "Requirement", v["requirement_id"]))
        if v.get("causal_fact_room_id"):
            rels.append((
                "SUPPORTED_BY_FACT", "Violation", v["violation_id"],
                "Room", v["causal_fact_room_id"],
            ))
    return nodes, rels


def get_layout_graph(layout_id: str) -> dict:
    """One layout as {nodes, relationships} in the loader's format,
    including its LayoutCandidate node and CONTAINS edges."""
    spec = LAYOUTS[layout_id]
    candidate = (
        "LayoutCandidate",
        {
            "id": layout_id,
            "label": spec["label"],
            "violation_type": spec["violation_type"],
            "description": spec["description"],
        },
    )

    if spec.get("legacy"):
        # Legacy sample layout: reuse sample_data verbatim, add the candidate
        # plus (Phase 4B-2) additive Violation causal-evidence nodes/edges.
        room_ids = [p["id"] for label, p in _LEGACY_NODES if label == "Room"]
        violation_nodes, violation_rels = _violation_graph(spec.get("violations", []))
        return {
            "nodes": [candidate] + list(_LEGACY_NODES) + violation_nodes,
            "relationships": list(_LEGACY_RELS)
            + [("CONTAINS", "LayoutCandidate", layout_id, "Room", rid)
               for rid in room_ids]
            + violation_rels,
        }

    nodes = [candidate,
             ("Building", dict(spec["building"])),
             ("Floor", dict(spec["floor"]))]
    for rid, name, rtype, area, extra in spec["rooms"]:
        nodes.append(("Room", {"id": rid, "name": name, "type": rtype,
                               "area_m2": area, **extra}))

    rels = [("HAS_FLOOR", "Building", spec["building"]["id"],
             "Floor", spec["floor"]["id"])]
    for rid, *_ in spec["rooms"]:
        rels.append(("CONTAINS_ROOM", "Floor", spec["floor"]["id"], "Room", rid))
        rels.append(("CONTAINS", "LayoutCandidate", layout_id, "Room", rid))
    for a, b in spec["adjacent"]:
        rels.append(("ADJACENT_TO", "Room", a, "Room", b))
    for a, b in spec["connected"]:
        rels.append(("CONNECTED_TO", "Room", a, "Room", b))
    for v in spec["violations"]:
        # Kept unchanged: existing benchmark gold reasoning paths depend on
        # this direct edge. Violation nodes (below) are additive detail.
        rels.append(("VIOLATES", "Room", v["room_id"], "Requirement", v["requirement_id"]))
    violation_nodes, violation_rels = _violation_graph(spec["violations"])
    nodes += violation_nodes
    rels += violation_rels

    return {"nodes": nodes, "relationships": rels}
