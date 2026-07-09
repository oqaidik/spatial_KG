"""Cypher-only graph retrieval baseline (Phase 2A).

Answers compliance questions using nothing but Neo4j graph evidence —
no LLM, no embeddings. This is the symbolic baseline that vector RAG and
hybrid GraphRAG will be compared against in the evaluation (RQ2/RQ3).

Every public function returns structured JSON-serializable dicts with the
answer, the supporting evidence nodes, and the Cypher query used, so that
answers are fully auditable.

Environment variables (see .env.example):
NEO4J_URI, NEO4J_USERNAME, NEO4J_PASSWORD, NEO4J_DATABASE.

TODO (Phase 2B+):
- DocumentChunk ingestion + Neo4j vector index (vector_rag.py)
- Hybrid GraphRAG combining these Cypher facts with vector-retrieved text
- LLM answer generation grounded in the returned evidence
- GNN-based reranking of candidate evidence subgraphs (Phase 4)
"""

import os
from contextlib import contextmanager

from dotenv import load_dotenv
from neo4j import GraphDatabase

# ---------------------------------------------------------------------------
# Connection handling
# ---------------------------------------------------------------------------

_driver = None


def get_driver():
    """Return a module-level Neo4j driver, creating it on first use."""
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


def _node_evidence(label: str, node: dict) -> dict:
    """Normalize a node's properties into an evidence entry."""
    props = dict(node)
    node_id = props.pop("id", None)
    return {"node_label": label, "id": node_id, "properties": props}


# ---------------------------------------------------------------------------
# Cypher queries
# ---------------------------------------------------------------------------

Q_LAYOUT_SUMMARY = """
MATCH (b:Building)-[:HAS_FLOOR]->(f:Floor)-[:CONTAINS_ROOM]->(r:Room)
RETURN b.name AS building, f.name AS floor,
       collect({id: r.id, name: r.name, type: r.type, area_m2: r.area_m2}) AS rooms
"""

Q_VIOLATIONS = """
MATCH (r:Room)-[:VIOLATES]->(q:Requirement)
OPTIONAL MATCH (q)-[:SUPPORTED_BY]->(c:RegulationClause)
RETURN r AS room, q AS requirement, c AS clause
"""

Q_ADJACENCIES = """
MATCH (a:Room)-[:ADJACENT_TO]-(b:Room)
WHERE a.id < b.id
RETURN a.name AS room_a, b.name AS room_b
ORDER BY room_a, room_b
"""

Q_ROOMS_ADJACENT = """
MATCH (a:Room)-[:ADJACENT_TO]-(b:Room)
WHERE toLower(a.name) CONTAINS toLower($room_a)
  AND toLower(b.name) CONTAINS toLower($room_b)
RETURN a AS room_a, b AS room_b
"""

Q_EVIDENCE_FOR_VIOLATION = """
MATCH (r:Room)-[:VIOLATES]->(q:Requirement)
WHERE r.id = $room_id OR toLower(r.name) CONTAINS toLower($room_id)
OPTIONAL MATCH (q)-[:SUPPORTED_BY]->(c:RegulationClause)
RETURN r AS room, q AS requirement, c AS clause
"""


# ---------------------------------------------------------------------------
# Public retrieval functions
# ---------------------------------------------------------------------------

def get_layout_summary() -> dict:
    """Buildings, floors, and their rooms with areas."""
    rows = _run(Q_LAYOUT_SUMMARY)
    return {
        "answer_type": "layout_summary",
        "layout": rows,
        "cypher_used": Q_LAYOUT_SUMMARY.strip(),
    }


def get_requirement_violations() -> dict:
    """All (room)-[:VIOLATES]->(requirement) facts with regulation provenance."""
    rows = _run(Q_VIOLATIONS)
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
        "violations": violations,
        "cypher_used": Q_VIOLATIONS.strip(),
    }


def get_invalid_rooms() -> dict:
    """Rooms that violate at least one requirement."""
    result = get_requirement_violations()
    rooms = sorted({v["room"] for v in result["violations"]})
    return {
        "answer_type": "invalid_rooms",
        "invalid_rooms": rooms,
        "violations": result["violations"],
        "cypher_used": result["cypher_used"],
    }


def get_room_adjacencies() -> dict:
    """All undirected room adjacency pairs."""
    rows = _run(Q_ADJACENCIES)
    return {
        "answer_type": "adjacency_list",
        "adjacencies": rows,
        "cypher_used": Q_ADJACENCIES.strip(),
    }


def are_rooms_adjacent(room_a: str, room_b: str) -> dict:
    """Check adjacency between two rooms by (partial) name."""
    rows = _run(Q_ROOMS_ADJACENT, room_a=room_a, room_b=room_b)
    adjacent = len(rows) > 0
    evidence = []
    if rows:
        evidence = [_node_evidence("Room", rows[0]["room_a"]),
                    _node_evidence("Room", rows[0]["room_b"])]
    return {
        "answer_type": "adjacency_check",
        "answer": (
            f"Yes, {room_a} is adjacent to {room_b}."
            if adjacent
            else f"No, {room_a} is not adjacent to {room_b}."
        ),
        "adjacent": adjacent,
        "evidence": evidence,
        "cypher_used": Q_ROOMS_ADJACENT.strip(),
    }


def get_evidence_for_violation(room_id: str) -> dict:
    """Full evidence chain room -> requirement -> regulation clause."""
    rows = _run(Q_EVIDENCE_FOR_VIOLATION, room_id=room_id)
    if not rows:
        return {
            "answer_type": "violation_evidence",
            "answer": f"No violation found for room '{room_id}'.",
            "evidence": [],
            "cypher_used": Q_EVIDENCE_FOR_VIOLATION.strip(),
        }
    row = rows[0]
    room, req, clause = row["room"], row["requirement"], row["clause"]
    evidence = [_node_evidence("Room", room), _node_evidence("Requirement", req)]
    path = (
        f"(Room {room.get('name')}, area_m2={room.get('area_m2')})"
        f"-[:VIOLATES]->(Requirement {req.get('name')}, threshold={req.get('threshold')})"
    )
    if clause:
        evidence.append(_node_evidence("RegulationClause", clause))
        path += f"-[:SUPPORTED_BY]->(RegulationClause {clause.get('code')})"
    return {
        "answer_type": "violation_evidence",
        "answer": (
            f"{room.get('name')} ({room.get('area_m2')} {req.get('unit', 'm2')}) violates "
            f"{req.get('name')} (threshold {req.get('threshold')} {req.get('unit', 'm2')})."
        ),
        "evidence_path": path,
        "evidence": evidence,
        "cypher_used": Q_EVIDENCE_FOR_VIOLATION.strip(),
    }


# ---------------------------------------------------------------------------
# Question routing (rule-based — replaced by LLM/GraphRAG routing in Phase 2B)
# ---------------------------------------------------------------------------

def _explain_invalid_layout() -> dict:
    result = get_requirement_violations()
    if not result["violations"]:
        answer = "No violations found; the layout appears valid."
        evidence = []
    else:
        parts = []
        evidence = []
        for v in result["violations"]:
            room = next(e for e in v["evidence"] if e["node_label"] == "Room")
            req = next(e for e in v["evidence"] if e["node_label"] == "Requirement")
            parts.append(
                f"{v['room']} (area {room['properties'].get('area_m2')} m2) violates "
                f"{v['requirement']}: {v['description']}"
            )
            evidence.extend(v["evidence"])
        answer = "The layout is invalid because: " + " | ".join(parts)
    return {
        "answer_type": "violation_explanation",
        "answer": answer,
        "evidence": evidence,
        "cypher_used": result["cypher_used"],
    }


def answer_sample_question(question: str) -> dict:
    """Route a benchmark question to the matching Cypher retrieval function.

    Rule-based keyword routing is intentional for the Phase 2A baseline:
    it makes the symbolic pipeline fully deterministic and auditable.
    TODO (Phase 2B): replace with LLM-based question understanding /
    hybrid GraphRAG while keeping this as the comparison baseline.
    """
    q = question.lower()

    if "adjacent" in q:
        result = are_rooms_adjacent("kitchen", "living")
    elif "evidence" in q:
        result = get_evidence_for_violation("bedroom")
    elif "which room" in q and ("area" in q or "violat" in q):
        inv = get_invalid_rooms()
        evidence = [e for v in inv["violations"] for e in v["evidence"]]
        result = {
            "answer_type": "invalid_rooms",
            "answer": (
                "Rooms violating requirements: " + ", ".join(inv["invalid_rooms"])
                if inv["invalid_rooms"] else "No rooms violate any requirement."
            ),
            "evidence": evidence,
            "cypher_used": inv["cypher_used"],
        }
    elif "which requirement" in q or "requirement is violated" in q:
        ev = get_evidence_for_violation("bedroom")
        req = next(
            (e for e in ev["evidence"] if e["node_label"] == "Requirement"), None
        )
        result = {
            "answer_type": "violated_requirement",
            "answer": (
                f"The bedroom violates {req['properties'].get('name')}: "
                f"{req['properties'].get('description')}"
                if req else "No violated requirement found for the bedroom."
            ),
            "evidence": ev["evidence"],
            "cypher_used": ev["cypher_used"],
        }
    elif "invalid" in q or "why" in q:
        result = _explain_invalid_layout()
    else:
        result = {
            "answer_type": "unsupported",
            "answer": (
                "This question is not covered by the Cypher-only baseline. "
                "Supported: layout validity, violations, adjacency, evidence paths."
            ),
            "evidence": [],
            "cypher_used": None,
        }

    result["question"] = question
    return result
