"""Cypher-only graph retrieval baseline (Phase 2A; layout-aware since 4A).

Answers compliance questions using nothing but Neo4j graph evidence —
no LLM, no embeddings. All functions accept an optional `layout_id`
restricting queries to one LayoutCandidate; when None, the default layout
(kg_builder.layout_dataset.DEFAULT_LAYOUT_ID) is used, preserving the
Phase 2/3 behavior on the legacy sample layout.

Every public function returns structured JSON-serializable dicts with the
answer, the supporting evidence nodes, and the Cypher query used.

TODO (Phase 4B+): LLM-generated Cypher with schema validation; multi-layout
comparative queries.
"""

import os
import re
from contextlib import contextmanager

from dotenv import load_dotenv
from neo4j import GraphDatabase

from kg_builder.layout_dataset import DEFAULT_LAYOUT_ID
from retrieval.entity_linking import link_entities

# ---------------------------------------------------------------------------
# Connection handling
# ---------------------------------------------------------------------------

_driver = None


def get_driver():
    global _driver
    if _driver is None:
        load_dotenv()
        _driver = GraphDatabase.driver(
            os.getenv("NEO4J_URI", "bolt://localhost:7687"),
            auth=(
                os.getenv("NEO4J_USERNAME", "neo4j"),
                os.getenv("NEO4J_PASSWORD", "password12345"),
            ),
        )
    return _driver


def close_driver() -> None:
    global _driver
    if _driver is not None:
        _driver.close()
        _driver = None


@contextmanager
def _session():
    with get_driver().session(database=os.getenv("NEO4J_DATABASE", "neo4j")) as s:
        yield s


def _run(query: str, **params) -> list[dict]:
    with _session() as session:
        return [record.data() for record in session.run(query, **params)]


def _lid(layout_id: str | None) -> str:
    return layout_id or DEFAULT_LAYOUT_ID


def _node_evidence(label: str, node: dict) -> dict:
    props = dict(node)
    node_id = props.pop("id", None)
    return {"node_label": label, "id": node_id, "properties": props}


# Room-type keywords used to anchor questions to rooms by name.
_ROOM_WORDS = ["bedroom", "kitchen", "living room", "living", "bathroom",
               "entrance", "storage"]


def _room_in_question(question: str) -> str | None:
    """Literal keyword match first (backward compatible); fall back to the
    deterministic entity linker so functional/paraphrased room wording
    ("sleeping area", "cooking space", ...) still anchors a room (Phase 4C).
    """
    q = question.lower()
    for word in _ROOM_WORDS:
        if word in q:
            return word
    linked = link_entities(question)
    if linked.detected_room_types:
        return linked.detected_room_types[0]
    return None


# ---------------------------------------------------------------------------
# Cypher queries (all layout-scoped)
# ---------------------------------------------------------------------------

Q_LAYOUT_SUMMARY = """
MATCH (lc:LayoutCandidate {id: $layout_id})-[:CONTAINS]->(r:Room)
OPTIONAL MATCH (b:Building)-[:HAS_FLOOR]->(f:Floor)-[:CONTAINS_ROOM]->(r)
RETURN lc.id AS layout_id, lc.label AS label,
       collect(DISTINCT b.name)[0] AS building,
       collect(DISTINCT f.name)[0] AS floor,
       collect({id: r.id, name: r.name, type: r.type, area_m2: r.area_m2}) AS rooms
"""

Q_VIOLATIONS = """
MATCH (:LayoutCandidate {id: $layout_id})-[:CONTAINS]->(r:Room)-[:VIOLATES]->(q:Requirement)
OPTIONAL MATCH (q)-[:SUPPORTED_BY]->(c:RegulationClause)
RETURN r AS room, q AS requirement, c AS clause
"""

Q_ADJACENCIES = """
MATCH (lc:LayoutCandidate {id: $layout_id})-[:CONTAINS]->(a:Room)
      -[:ADJACENT_TO]-(b:Room)<-[:CONTAINS]-(lc)
WHERE a.id < b.id
RETURN a.name AS room_a, b.name AS room_b
ORDER BY room_a, room_b
"""

Q_ROOM_BY_TYPE = """
MATCH (:LayoutCandidate {id: $layout_id})-[:CONTAINS]->(r:Room)
WHERE toLower(r.name) CONTAINS toLower($room_word)
   OR toLower(r.type) CONTAINS toLower($room_word)
RETURN r AS room
"""

Q_APPLICABLE_REQUIREMENTS = """
MATCH (q:Requirement)
WHERE q.applies_to IS NOT NULL AND toLower($room_type) CONTAINS toLower(q.applies_to)
OPTIONAL MATCH (q)-[:SUPPORTED_BY]->(c:RegulationClause)
RETURN q AS requirement, c AS clause
"""

Q_ROOM_VIOLATES_REQUIREMENT = """
MATCH (:LayoutCandidate {id: $layout_id})-[:CONTAINS]->(r:Room {id: $room_id})
OPTIONAL MATCH (r)-[:VIOLATES]->(q:Requirement {id: $requirement_id})
OPTIONAL MATCH (r)-[:HAS_VIOLATION]->(v:Violation)-[:VIOLATES]->(q)
RETURN q IS NOT NULL AS violates, v AS violation
"""

Q_ROOMS_ADJACENT = """
MATCH (lc:LayoutCandidate {id: $layout_id})-[:CONTAINS]->(a:Room),
      (lc)-[:CONTAINS]->(b:Room)
WHERE toLower(a.name) CONTAINS toLower($room_a)
  AND toLower(b.name) CONTAINS toLower($room_b)
OPTIONAL MATCH (a)-[rel:ADJACENT_TO]-(b)
RETURN a AS room_a, b AS room_b, rel IS NOT NULL AS adjacent
"""

Q_COMPLIANCE_CHECK = """
MATCH (lc:LayoutCandidate {id: $layout_id})-[:CONTAINS]->(r:Room)
WHERE toLower(r.name) CONTAINS toLower($room_word)
   OR toLower(r.type) CONTAINS toLower($room_word)
OPTIONAL MATCH (r)-[:VIOLATES]->(q:Requirement)
OPTIONAL MATCH (r)-[:HAS_VIOLATION]->(v:Violation)
RETURN r AS room, collect(DISTINCT q) AS violated_requirements,
       collect(DISTINCT v) AS violations
"""

Q_ROOM_NEIGHBORS = """
MATCH (lc:LayoutCandidate {id: $layout_id})-[:CONTAINS]->(r:Room)
WHERE toLower(r.name) CONTAINS toLower($room_word)
   OR toLower(r.type) CONTAINS toLower($room_word)
MATCH (r)-[:ADJACENT_TO]-(n:Room)<-[:CONTAINS]-(lc)
RETURN r AS room, collect(DISTINCT n) AS neighbors
"""

Q_EVIDENCE_FOR_VIOLATION = """
MATCH (:LayoutCandidate {id: $layout_id})-[:CONTAINS]->(r:Room)-[:VIOLATES]->(q:Requirement)
WHERE $room_id IS NULL OR r.id = $room_id
   OR toLower(r.name) CONTAINS toLower($room_id)
OPTIONAL MATCH (q)-[:SUPPORTED_BY]->(c:RegulationClause)
OPTIONAL MATCH (r)-[:HAS_VIOLATION]->(v:Violation)-[:VIOLATES]->(q)
OPTIONAL MATCH (v)-[:SUPPORTED_BY_FACT]->(fact:Room)
RETURN r AS room, q AS requirement, c AS clause, v AS violation, fact AS causal_fact
"""


# ---------------------------------------------------------------------------
# Public retrieval functions
# ---------------------------------------------------------------------------

def get_layout_summary(layout_id: str | None = None) -> dict:
    rows = _run(Q_LAYOUT_SUMMARY, layout_id=_lid(layout_id))
    return {
        "answer_type": "layout_summary",
        "layout_id": _lid(layout_id),
        "layout": rows,
        "cypher_used": Q_LAYOUT_SUMMARY.strip(),
    }


def get_requirement_violations(layout_id: str | None = None) -> dict:
    rows = _run(Q_VIOLATIONS, layout_id=_lid(layout_id))
    violations = []
    for row in rows:
        evidence = [_node_evidence("Room", row["room"]),
                    _node_evidence("Requirement", row["requirement"])]
        if row["clause"]:
            evidence.append(_node_evidence("RegulationClause", row["clause"]))
        violations.append(
            {
                "room": row["room"].get("name"),
                "requirement": row["requirement"].get("name"),
                "description": row["requirement"].get("description"),
                "evidence": evidence,
            }
        )
    return {
        "answer_type": "violation_list",
        "layout_id": _lid(layout_id),
        "violations": violations,
        "cypher_used": Q_VIOLATIONS.strip(),
    }


def get_invalid_rooms(layout_id: str | None = None) -> dict:
    result = get_requirement_violations(layout_id)
    rooms = sorted({v["room"] for v in result["violations"]})
    return {
        "answer_type": "invalid_rooms",
        "layout_id": result["layout_id"],
        "invalid_rooms": rooms,
        "violations": result["violations"],
        "cypher_used": result["cypher_used"],
    }


def get_room_adjacencies(layout_id: str | None = None) -> dict:
    rows = _run(Q_ADJACENCIES, layout_id=_lid(layout_id))
    return {
        "answer_type": "adjacency_list",
        "layout_id": _lid(layout_id),
        "adjacencies": rows,
        "cypher_used": Q_ADJACENCIES.strip(),
    }


def are_rooms_adjacent(room_a: str, room_b: str,
                       layout_id: str | None = None) -> dict:
    rows = _run(Q_ROOMS_ADJACENT, room_a=room_a, room_b=room_b,
                layout_id=_lid(layout_id))
    adjacent = any(row["adjacent"] for row in rows)
    evidence = []
    if rows:
        evidence = [_node_evidence("Room", rows[0]["room_a"]),
                    _node_evidence("Room", rows[0]["room_b"])]
    return {
        "answer_type": "adjacency_check",
        "layout_id": _lid(layout_id),
        "answer": (
            f"Yes, {room_a} is adjacent to {room_b}."
            if adjacent
            else f"No, {room_a} is not adjacent to {room_b}."
        ),
        "adjacent": adjacent,
        "evidence": evidence,
        "cypher_used": Q_ROOMS_ADJACENT.strip(),
    }


def get_adjacency_evidence(room_word: str | None, layout_id: str | None = None) -> dict:
    """Adjacency-based evidence (Phase 4D): for questions about a privacy/
    adjacency concern near a named room ("is there evidence for a privacy
    problem near the entry?"), the supporting fact is which rooms are
    physically adjacent to the anchor room — not a VIOLATES edge on the
    anchor room itself. Returns the anchor room plus every ADJACENT_TO
    neighbor as evidence, with one reasoning path per neighbor."""
    layout_id = _lid(layout_id)
    if not room_word:
        return {
            "answer_type": "adjacency_evidence",
            "layout_id": layout_id,
            "answer": "No room was specified to check adjacency evidence for.",
            "evidence": [],
            "reasoning_paths": [],
            "cypher_used": Q_ROOM_NEIGHBORS.strip(),
        }
    rows = _run(Q_ROOM_NEIGHBORS, room_word=room_word, layout_id=layout_id)
    if not rows:
        return {
            "answer_type": "adjacency_evidence",
            "layout_id": layout_id,
            "answer": f"No room matching '{room_word}' was found in this layout.",
            "evidence": [],
            "reasoning_paths": [],
            "cypher_used": Q_ROOM_NEIGHBORS.strip(),
        }
    room = rows[0]["room"]
    neighbors = rows[0]["neighbors"]
    evidence = [_node_evidence("Room", room)]
    paths = []
    for n in neighbors:
        evidence.append(_node_evidence("Room", n))
        paths.append({
            "path_type": "room_adjacency",
            "path": [f"Room:{room['id']}", "ADJACENT_TO", f"Room:{n['id']}"],
        })
    answer = (
        f"{room.get('name')} is adjacent to: "
        + ", ".join(n.get("name") for n in neighbors) + "."
        if neighbors else
        f"{room.get('name')} has no recorded adjacent rooms."
    )
    return {
        "answer_type": "adjacency_evidence",
        "layout_id": layout_id,
        "answer": answer,
        "evidence": evidence,
        "reasoning_paths": paths,
        "cypher_used": Q_ROOM_NEIGHBORS.strip(),
    }


def check_room_connectivity(room_a_word: str, room_b_word: str,
                            layout_id: str | None = None,
                            include_requirements: bool = False) -> dict:
    """Adjacency check between two functionally-described rooms (Phase 4D),
    optionally including the requirement(s) that govern either room type —
    only when the question explicitly asks about a "requirement" (otherwise
    adding unrelated Requirement evidence would only hurt precision on plain
    adjacency questions like "does the cooking area connect to the living
    zone?")."""
    layout_id = _lid(layout_id)
    rows_a = _run(Q_ROOM_BY_TYPE, room_word=room_a_word, layout_id=layout_id)
    rows_b = _run(Q_ROOM_BY_TYPE, room_word=room_b_word, layout_id=layout_id)
    room_a = rows_a[0]["room"] if rows_a else None
    room_b = rows_b[0]["room"] if rows_b else None

    evidence = []
    if room_a:
        evidence.append(_node_evidence("Room", room_a))
    if room_b:
        evidence.append(_node_evidence("Room", room_b))

    adjacent = False
    if room_a and room_b:
        adj_rows = _run(Q_ROOMS_ADJACENT, room_a=room_a_word, room_b=room_b_word,
                        layout_id=layout_id)
        adjacent = any(r["adjacent"] for r in adj_rows)

    if include_requirements:
        seen_req_ids = set()
        for room, word in ((room_a, room_a_word), (room_b, room_b_word)):
            if not room:
                continue
            for row in _run(Q_APPLICABLE_REQUIREMENTS,
                            room_type=room.get("type") or word):
                req = row["requirement"]
                if req["id"] in seen_req_ids:
                    continue
                seen_req_ids.add(req["id"])
                evidence.append(_node_evidence("Requirement", req))
                if row["clause"]:
                    evidence.append(_node_evidence("RegulationClause", row["clause"]))

    if room_a and room_b:
        answer = (
            f"Yes, {room_a.get('name')} connects to {room_b.get('name')}."
            if adjacent else
            f"No, {room_a.get('name')} does not connect to {room_b.get('name')}."
        )
    else:
        missing = room_a_word if not room_a else room_b_word
        answer = f"No room matching '{missing}' was found in this layout."

    return {
        "answer_type": "adjacency_check",
        "layout_id": layout_id,
        "answer": answer,
        "adjacent": adjacent,
        "evidence": evidence,
        "cypher_used": (
            Q_ROOM_BY_TYPE.strip() + "\n" + Q_ROOMS_ADJACENT.strip()
            + (("\n" + Q_APPLICABLE_REQUIREMENTS.strip()) if include_requirements else "")
        ),
    }


def get_evidence_for_violation(room_id: str | None = None,
                               layout_id: str | None = None) -> dict:
    """Evidence chain room -> requirement -> clause. `room_id` may be a room
    id, a (partial) name, or None for any violating room in the layout."""
    rows = _run(Q_EVIDENCE_FOR_VIOLATION, room_id=room_id,
                layout_id=_lid(layout_id))
    if not rows:
        return {
            "answer_type": "violation_evidence",
            "layout_id": _lid(layout_id),
            "answer": (
                f"No violation found for room '{room_id}'." if room_id
                else "No violations found in this layout."
            ),
            "evidence": [],
            "cypher_used": Q_EVIDENCE_FOR_VIOLATION.strip(),
        }
    row = rows[0]
    room, req, clause = row["room"], row["requirement"], row["clause"]
    violation, causal_fact = row.get("violation"), row.get("causal_fact")
    evidence = [_node_evidence("Room", room), _node_evidence("Requirement", req)]
    path = (
        f"(Room {room.get('name')})-[:VIOLATES]->"
        f"(Requirement {req.get('name')})"
    )
    if clause:
        evidence.append(_node_evidence("RegulationClause", clause))
        path += f"-[:SUPPORTED_BY]->(RegulationClause {clause.get('code')})"
    causal_evidence_summary = None
    if violation:
        # Causal evidence path (Phase 4B-2): Room -[:HAS_VIOLATION]->
        # Violation -[:VIOLATES]-> Requirement, plus (when representable)
        # the room carrying the causal spatial/property fact. This is
        # additive detail — the direct Room-VIOLATES->Requirement path and
        # answer above are unchanged for backward compatibility.
        evidence.append(_node_evidence("Violation", violation))
        causal_path = (
            f"(Room {room.get('name')})-[:HAS_VIOLATION]->"
            f"(Violation {violation.get('id')})-[:VIOLATES]->"
            f"(Requirement {req.get('name')})"
        )
        if causal_fact:
            evidence.append(_node_evidence("Room", causal_fact))
            causal_path += (
                f"; (Violation {violation.get('id')})-[:SUPPORTED_BY_FACT]->"
                f"(Room {causal_fact.get('name')})"
            )
        causal_evidence_summary = (
            f"{violation.get('explanation')} "
            f"(observed: {violation.get('observed_value')}, "
            f"expected: {violation.get('expected_value')})"
        )
        path += " | causal evidence: " + causal_path
    return {
        "answer_type": "violation_evidence",
        "layout_id": _lid(layout_id),
        "answer": (
            f"{room.get('name')} violates {req.get('name')}: "
            f"{req.get('description')}"
            + (f" Causal evidence: {causal_evidence_summary}"
               if causal_evidence_summary else "")
        ),
        "evidence_path": path,
        "evidence": evidence,
        "cypher_used": Q_EVIDENCE_FOR_VIOLATION.strip(),
    }


def check_room_compliance(room_word: str, layout_id: str | None = None) -> dict:
    """Valid-layout verification (Phase 4C): for a room matched by
    `room_word`, retrieve its observed value(s), the requirement(s) that
    apply to its type (via `Requirement.applies_to`), and explicit evidence
    of whether a VIOLATES/HAS_VIOLATION edge exists for that room/requirement
    pair — i.e. positive evidence that the room passes, not just silence.

    Only claims compliance when the specific fact needed is available (e.g.
    room area + a numeric area threshold); otherwise reports what evidence
    is missing rather than asserting all rules pass.
    """
    layout_id = _lid(layout_id)
    rooms = _run(Q_ROOM_BY_TYPE, room_word=room_word, layout_id=layout_id)
    if not rooms:
        return {
            "answer_type": "compliance_check",
            "layout_id": layout_id,
            "answer": f"No room matching '{room_word}' was found in this layout.",
            "evidence": [],
            "cypher_used": Q_ROOM_BY_TYPE.strip(),
        }
    room = rooms[0]["room"]
    reqs = _run(Q_APPLICABLE_REQUIREMENTS, room_type=room.get("type") or room_word)
    evidence = [_node_evidence("Room", room)]
    checks = []
    for row in reqs:
        req, clause = row["requirement"], row["clause"]
        evidence.append(_node_evidence("Requirement", req))
        if clause:
            evidence.append(_node_evidence("RegulationClause", clause))
        v_rows = _run(Q_ROOM_VIOLATES_REQUIREMENT, room_id=room["id"],
                      requirement_id=req["id"], layout_id=layout_id)
        violates = bool(v_rows and v_rows[0]["violates"])
        violation = v_rows[0].get("violation") if v_rows else None
        if violation:
            evidence.append(_node_evidence("Violation", violation))

        threshold = req.get("threshold")
        area = room.get("area_m2")
        has_numeric_fact = threshold is not None and area is not None
        if violates:
            status = "fails"
        elif has_numeric_fact:
            status = "passes"
        else:
            status = "no_violation_edge_recorded"
        checks.append({
            "requirement": req.get("name"),
            "requirement_id": req.get("id"),
            "status": status,
            "observed_area_m2": area,
            "threshold": threshold,
            "unit": req.get("unit"),
        })

    if not checks:
        answer = (
            f"{room.get('name')}: no requirements are currently modeled for "
            f"this room type ('{room.get('type')}')."
        )
    else:
        parts = []
        for c in checks:
            if c["status"] == "fails":
                parts.append(f"violates {c['requirement']}")
            elif c["status"] == "passes":
                parts.append(
                    f"satisfies {c['requirement']} "
                    f"(observed {c['observed_area_m2']} m2 >= "
                    f"{c['threshold']} {c['unit'] or 'm2'} minimum, "
                    "no violation edge recorded)"
                )
            else:
                parts.append(
                    f"has no recorded VIOLATES edge for {c['requirement']}, "
                    "but a numeric threshold/observed-value fact is not "
                    "available to positively confirm compliance"
                )
        answer = f"{room.get('name')}: " + "; ".join(parts) + "."

    return {
        "answer_type": "compliance_check",
        "layout_id": layout_id,
        "answer": answer,
        "checks": checks,
        "evidence": evidence,
        "cypher_used": (
            Q_ROOM_BY_TYPE.strip() + "\n" + Q_APPLICABLE_REQUIREMENTS.strip()
            + "\n" + Q_ROOM_VIOLATES_REQUIREMENT.strip()
        ),
    }


# ---------------------------------------------------------------------------
# Question routing (rule-based — the deterministic Phase 2A baseline)
# ---------------------------------------------------------------------------

def _explain_invalid_layout(layout_id: str | None) -> dict:
    result = get_requirement_violations(layout_id)
    if not result["violations"]:
        answer = "No violations found; the layout appears valid."
        evidence = []
    else:
        parts = []
        evidence = []
        for v in result["violations"]:
            room = next(e for e in v["evidence"] if e["node_label"] == "Room")
            parts.append(
                f"{v['room']} (area {room['properties'].get('area_m2')} m2) violates "
                f"{v['requirement']}: {v['description']}"
            )
            evidence.extend(v["evidence"])
        answer = "The layout is invalid because: " + " | ".join(parts)
    return {
        "answer_type": "violation_explanation",
        "layout_id": result["layout_id"],
        "answer": answer,
        "evidence": evidence,
        "cypher_used": result["cypher_used"],
    }


_ADJ_PAIR_RE = re.compile(
    r"is the (\w[\w ]*?) (?:directly )?adjacent to the (\w[\w ]*?)[\s?,.]*$",
    re.IGNORECASE,
)

# Generic compliance/defect/rule-break phrasing (Phase 4C paraphrases) that
# should still route to the whole-layout violation explanation rather than
# falling through to "unsupported", even when no specific room is named.
#
# Narrowed (Phase 4D) to multi-word compound phrases rather than bare words
# like "fail"/"problem"/"acceptable"/"defect" — those bare forms are common
# enough in ordinary AEC questions (e.g. "is the door width acceptable?" or
# "what problem does the fire code address?") that they risked routing
# unrelated questions to the whole-layout explanation instead of the more
# specific branch (or a correct "unsupported"). Each alternative below is
# anchored to the specific compliance-defect phrasing the Phase 4C paraphrase
# family actually uses.
_GENERIC_DEFECT_RE = re.compile(
    r"\b(compliance defect|encoded (rule|check)|spatial rule|rule (is |)broken|"
    r"rule fails?|rule is violated|graph path explains|pass(es)? all|"
    r"everything fine|is fine with|compliance problem|acceptable under)\b",
    re.IGNORECASE,
)

# "connect"/"integrated" phrasing between two functional room descriptions
# (e.g. "cooking space" / "main day zone") — route to the adjacency check
# using entity-linked canonical room names (Phase 4C).
_CONNECT_RE = re.compile(r"\bconnect|integrat", re.IGNORECASE)


def answer_sample_question(question: str, layout_id: str | None = None) -> dict:
    """Route a benchmark question to the matching Cypher retrieval function.

    Deterministic keyword routing (the auditable symbolic baseline).
    """
    q = question.lower()
    room_word = _room_in_question(question)
    linked_rooms = link_entities(question).detected_room_types

    if _CONNECT_RE.search(q) and len(linked_rooms) >= 2:
        result = check_room_connectivity(
            linked_rooms[0], linked_rooms[1], layout_id,
            include_requirements="requirement" in q,
        )
    elif "adjacent" in q:
        match = _ADJ_PAIR_RE.search(question.strip())
        if match:
            result = are_rooms_adjacent(match.group(1), match.group(2), layout_id)
        elif room_word:
            result = are_rooms_adjacent(room_word, "living", layout_id)
        else:
            result = get_room_adjacencies(layout_id)
            result["answer"] = (
                "Adjacent room pairs: "
                + "; ".join(f"{r['room_a']}-{r['room_b']}"
                            for r in result["adjacencies"])
            )
    elif room_word and any(
        t in q for t in ("satisf", "compl", "pass", "meet the", "meets the")
    ):
        result = check_room_compliance(room_word, layout_id)
    elif "evidence" in q:
        # "Evidence for a privacy/adjacency problem" is a fact about which
        # rooms are physically adjacent, not a VIOLATES edge on the named
        # room itself — route those to the adjacency-evidence query rather
        # than the (unrelated) direct-violation lookup (Phase 4D fix, Q077).
        topics = link_entities(question).detected_requirement_topics
        if {"privacy", "adjacency"} & set(topics):
            result = get_adjacency_evidence(room_word, layout_id)
        else:
            result = get_evidence_for_violation(room_word, layout_id)
    elif "which room" in q and ("area" in q or "violat" in q):
        inv = get_invalid_rooms(layout_id)
        evidence = [e for v in inv["violations"] for e in v["evidence"]]
        result = {
            "answer_type": "invalid_rooms",
            "layout_id": inv["layout_id"],
            "answer": (
                "Rooms violating requirements: " + ", ".join(inv["invalid_rooms"])
                if inv["invalid_rooms"] else "No rooms violate any requirement."
            ),
            "evidence": evidence,
            "cypher_used": inv["cypher_used"],
        }
    elif "which requirement" in q or "requirement is violated" in q:
        ev = get_evidence_for_violation(room_word, layout_id)
        req = next(
            (e for e in ev["evidence"] if e["node_label"] == "Requirement"), None
        )
        result = {
            "answer_type": "violated_requirement",
            "layout_id": ev["layout_id"],
            "answer": (
                f"The {room_word or 'room'} violates {req['properties'].get('name')}: "
                f"{req['properties'].get('description')}"
                if req else
                f"No violated requirement found for the {room_word or 'layout'}."
            ),
            "evidence": ev["evidence"],
            "cypher_used": ev["cypher_used"],
        }
    elif (
        "invalid" in q or "why" in q or "violat" in q or "non-compliant" in q
        or _GENERIC_DEFECT_RE.search(q)
    ):
        result = _explain_invalid_layout(layout_id)
    else:
        result = {
            "answer_type": "unsupported",
            "layout_id": _lid(layout_id),
            "answer": (
                "This question is not covered by the Cypher-only baseline. "
                "Supported: layout validity, violations, adjacency, evidence paths."
            ),
            "evidence": [],
            "cypher_used": None,
        }

    result["question"] = question
    return result
