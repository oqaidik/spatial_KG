"""Hybrid GraphRAG retrieval (Phase 2C) — the project's main method.

Pipeline (deterministic, no LLM):
  A. Vector retrieval  — top-k DocumentChunk nodes (retrieval/vector_rag.py)
  B. Entity anchoring  — chunk MENTIONS edges + keyword matches in the question
  C. Graph expansion   — Cypher expansion from anchored Requirement/Room nodes
                          (violations, adjacency, connectivity, clauses)
  D. Evidence fusion   — one structured result: vector context + graph
                          evidence + reasoning paths + all Cypher used

The answer is a deterministic template over verified graph facts, framed
honestly: retrieval and evidence fusion only, no generated prose.

TODO (Phase 2D+):
- LLM answer generation grounded in this fused evidence (RQ2/RQ4)
- LLM question understanding replacing keyword anchoring
- GNN-based reranking of candidate evidence subgraphs (Phase 4)
"""

# Settings are read at call time (settings.X, not from-imports) so the
# threshold ablation runner can vary them without reloading modules.
from config import settings
from kg_builder.layout_dataset import DEFAULT_LAYOUT_ID
from retrieval.cypher_retrieval import _node_evidence, _run, close_driver  # noqa: F401
from retrieval.entity_linking import link_entities
from retrieval.vector_rag import retrieve_relevant_chunks

# ---------------------------------------------------------------------------
# Step B — entity anchoring
# ---------------------------------------------------------------------------

# question keyword -> room name fragment (matched against Room.name)
ROOM_KEYWORDS = {
    "bedroom": "Bedroom",
    "kitchen": "Kitchen",
    "living room": "Living Room",
    "living": "Living Room",
    "bathroom": "Bathroom",
    "entrance": "Entrance",
    "storage": "Storage",
}

# question keyword -> topic anchor (used to flag intent in the trace)
TOPIC_KEYWORDS = [
    "minimum area", "adjacency", "adjacent", "violation", "violates",
    "daylight", "privacy", "plumbing", "invalid", "evidence",
    # Generic compliance-check phrasing (Phase 4D, e.g. "does the apartment
    # pass all currently encoded checks?") — these ask for a whole-layout
    # violation check just as much as "is this layout invalid?" does.
    "encoded check", "compliance", "compliant", "pass all",
]

Q_CHUNK_MENTIONS = """
MATCH (c:DocumentChunk)-[:MENTIONS]->(r:Requirement)
WHERE c.id IN $chunk_ids
RETURN DISTINCT r AS requirement
"""

Q_EXPAND_REQUIREMENT = """
MATCH (q:Requirement) WHERE q.id IN $req_ids
OPTIONAL MATCH (:LayoutCandidate {id: $layout_id})-[:CONTAINS]->(room:Room)-[:VIOLATES]->(q)
OPTIONAL MATCH (q)-[:SUPPORTED_BY]->(clause:RegulationClause)
OPTIONAL MATCH (room)-[:HAS_VIOLATION]->(violation:Violation)-[:VIOLATES]->(q)
OPTIONAL MATCH (violation)-[:SUPPORTED_BY_FACT]->(causal_fact:Room)
RETURN q AS requirement, room, clause, violation, causal_fact, [] AS violations
"""

Q_ALL_VIOLATIONS = """
MATCH (:LayoutCandidate {id: $layout_id})-[:CONTAINS]->(room:Room)-[:VIOLATES]->(q:Requirement)
OPTIONAL MATCH (q)-[:SUPPORTED_BY]->(clause:RegulationClause)
OPTIONAL MATCH (room)-[:HAS_VIOLATION]->(violation:Violation)-[:VIOLATES]->(q)
OPTIONAL MATCH (violation)-[:SUPPORTED_BY_FACT]->(causal_fact:Room)
RETURN q AS requirement, room, clause, violation, causal_fact, [] AS violations
"""

VIOLATION_TOPICS = {
    "violation", "violates", "invalid", "evidence",
    "encoded check", "compliance", "compliant", "pass all",
}

Q_EXPAND_ROOM = """
MATCH (lc:LayoutCandidate {id: $layout_id})-[:CONTAINS]->(room:Room)
WHERE room.name IN $room_names
OPTIONAL MATCH (room)-[:ADJACENT_TO]-(adj:Room)<-[:CONTAINS]-(lc)
OPTIONAL MATCH (room)-[:CONNECTED_TO]-(conn:Room)<-[:CONTAINS]-(lc)
OPTIONAL MATCH (room)-[:VIOLATES]->(q:Requirement)
OPTIONAL MATCH (q)-[:SUPPORTED_BY]->(clause:RegulationClause)
OPTIONAL MATCH (room)-[:HAS_VIOLATION]->(violation:Violation)-[:VIOLATES]->(q)
OPTIONAL MATCH (violation)-[:SUPPORTED_BY_FACT]->(causal_fact:Room)
RETURN room,
       collect(DISTINCT adj) AS adjacent_rooms,
       collect(DISTINCT conn) AS connected_rooms,
       collect(DISTINCT q) AS violated_requirements,
       collect(DISTINCT clause) AS clauses,
       collect(DISTINCT violation) AS violation_nodes,
       collect(DISTINCT causal_fact) AS causal_facts
"""


def anchor_entities(question: str, chunks: list[dict]) -> dict:
    """Anchor question + retrieved chunks to graph entities.

    Room anchoring combines two sources (Phase 4C): direct literal keyword
    matches (`ROOM_KEYWORDS`, e.g. "bedroom", "kitchen") and the
    deterministic entity linker (`retrieval.entity_linking`), which also
    resolves functional/paraphrased AEC wording ("sleeping area", "cooking
    space", "main day zone", ...) to the same canonical Room.name
    fragments. Both are additive — literal keyword matching keeps working
    exactly as before.
    """
    q = question.lower()
    room_names = {name for kw, name in ROOM_KEYWORDS.items() if kw in q}
    link_result = link_entities(question)
    room_names |= set(link_result.normalized_terms["room_types"])
    topics = [t for t in TOPIC_KEYWORDS if t in q]
    # Only semantically relevant chunks may anchor entities via MENTIONS —
    # otherwise weakly-related chunks drag unrelated graph evidence into
    # every question (Phase 3B abstention fix).
    chunk_ids = [
        c["chunk_id"] for c in chunks
        if float(c["score"]) >= settings.VECTOR_SCORE_THRESHOLD
    ]
    mentioned = _run(Q_CHUNK_MENTIONS, chunk_ids=chunk_ids) if chunk_ids else []
    requirement_ids = sorted({row["requirement"]["id"] for row in mentioned})
    return {
        "rooms": sorted(room_names),
        "requirements": requirement_ids,
        "topics": topics,
        "entity_linking": link_result.to_dict(),
    }


# ---------------------------------------------------------------------------
# Step C — graph expansion
# ---------------------------------------------------------------------------

def expand_graph(anchors: dict, layout_id: str | None = None,
                 use_violation_fallback: bool = True) -> dict:
    """Expand anchored entities into evidence nodes and reasoning paths,
    scoped to one layout (default layout when layout_id is None).

    `use_violation_fallback` gates the "expand all VIOLATES facts when a
    violation-topic keyword is present but no MENTIONS-anchored requirement
    matched" behavior — exposed so evaluation/run_hybrid_ablation.py can
    measure its individual contribution (Phase 4B-0)."""
    layout_id = layout_id or DEFAULT_LAYOUT_ID
    evidence: dict[str, dict] = {}  # keyed by label:id to dedupe
    paths: list[dict] = []
    cypher_used: list[str] = []

    def add(label: str, node) -> str | None:
        if node is None or node.get("id") is None:
            return None
        key = f"{label}:{node['id']}"
        if key not in evidence:
            evidence[key] = _node_evidence(label, node)
        return key

    def add_causal_violation_path(room_key, req_key, row) -> None:
        """Additive causal-evidence path (Phase 4B-2): Room -[:HAS_VIOLATION]->
        Violation -[:VIOLATES]-> Requirement, plus the room carrying the
        causal spatial/property fact when one is representable. Complements
        (does not replace) the direct room_violation_requirement_clause path."""
        violation = row.get("violation")
        if not (room_key and req_key and violation and violation.get("id")):
            return
        violation_key = add("Violation", violation)
        if not violation_key:
            return
        path = [room_key, "HAS_VIOLATION", violation_key, "VIOLATES", req_key]
        paths.append({"path_type": "causal_violation_evidence", "path": path})
        causal_fact = row.get("causal_fact")
        if causal_fact:
            fact_key = add("Room", causal_fact)
            if fact_key:
                paths.append({
                    "path_type": "violation_causal_fact",
                    "path": [violation_key, "SUPPORTED_BY_FACT", fact_key],
                })

    requirement_rows = []
    if anchors["requirements"]:
        cypher_used.append(Q_EXPAND_REQUIREMENT.strip())
        requirement_rows = _run(
            Q_EXPAND_REQUIREMENT, req_ids=anchors["requirements"],
            layout_id=layout_id,
        )
    # Topic fallback: violation-focused questions expand all VIOLATES facts
    # even when no retrieved chunk MENTIONS the violated requirement.
    checked_all_violations = False
    if use_violation_fallback and VIOLATION_TOPICS & set(anchors["topics"]) and not any(
        row["room"] for row in requirement_rows
    ):
        cypher_used.append(Q_ALL_VIOLATIONS.strip())
        requirement_rows += _run(Q_ALL_VIOLATIONS, layout_id=layout_id)
        # A definitive "we looked, there are zero VIOLATES edges" fact is
        # positive evidence for a "yes, it's compliant" answer, not an
        # absence of evidence — distinct from never having checked at all
        # (Phase 4D fix, Q075 false-abstention on valid layouts).
        checked_all_violations = True
    if requirement_rows:
        for row in requirement_rows:
            req_key = add("Requirement", row["requirement"])
            room_key = add("Room", row["room"])
            clause_key = add("RegulationClause", row["clause"])
            if room_key and req_key:
                path = [room_key, "VIOLATES", req_key]
                if clause_key:
                    path += ["SUPPORTED_BY", clause_key]
                paths.append(
                    {"path_type": "room_violation_requirement_clause", "path": path}
                )
                add_causal_violation_path(room_key, req_key, row)

    if anchors["rooms"]:
        cypher_used.append(Q_EXPAND_ROOM.strip())
        for row in _run(Q_EXPAND_ROOM, room_names=anchors["rooms"],
                        layout_id=layout_id):
            room_key = add("Room", row["room"])
            for adj in row["adjacent_rooms"]:
                adj_key = add("Room", adj)
                if adj_key:
                    paths.append(
                        {
                            "path_type": "room_adjacency",
                            "path": [room_key, "ADJACENT_TO", adj_key],
                        }
                    )
            for conn in row["connected_rooms"]:
                conn_key = add("Room", conn)
                if conn_key:
                    paths.append(
                        {
                            "path_type": "room_connectivity",
                            "path": [room_key, "CONNECTED_TO", conn_key],
                        }
                    )
            for req in row["violated_requirements"]:
                req_key = add("Requirement", req)
                if req_key:
                    path = [room_key, "VIOLATES", req_key]
                    for clause in row["clauses"]:
                        clause_key = add("RegulationClause", clause)
                        if clause_key:
                            path = path + ["SUPPORTED_BY", clause_key]
                            break
                    paths.append(
                        {"path_type": "room_violation_requirement_clause", "path": path}
                    )
                    # Our controlled layouts have at most one violation per
                    # room, so a single-item violation_nodes/causal_facts
                    # list unambiguously corresponds to this requirement;
                    # skip (no misattribution) if a room ever has more than one.
                    if len(row["violated_requirements"]) == 1:
                        violation = (row["violation_nodes"] or [None])[0]
                        causal_fact = (row["causal_facts"] or [None])[0]
                        add_causal_violation_path(
                            room_key, req_key,
                            {"violation": violation, "causal_fact": causal_fact},
                        )

    # Dedupe identical paths (requirement- and room-expansion can overlap)
    seen, unique_paths = set(), []
    for p in paths:
        key = tuple(p["path"])
        if key not in seen:
            seen.add(key)
            unique_paths.append(p)

    return {
        "graph_evidence": list(evidence.values()),
        "reasoning_paths": unique_paths,
        "cypher_used": cypher_used,
        "checked_all_violations": checked_all_violations,
    }


# ---------------------------------------------------------------------------
# Step D — evidence fusion and deterministic answer template
# ---------------------------------------------------------------------------

def _find_evidence(evidence: list[dict], label: str, node_id: str) -> dict | None:
    return next(
        (e for e in evidence if e["node_label"] == label and e["id"] == node_id),
        None,
    )


def _compose_answer(question: str, anchors: dict, expansion: dict,
                    chunks: list[dict]) -> str:
    """Deterministic answer template over verified graph facts."""
    q = question.lower()
    evidence = expansion["graph_evidence"]
    paths = expansion["reasoning_paths"]
    parts: list[str] = []

    # Adjacency questions: report the verified graph fact.
    if ("adjacent" in q or "adjacency" in q) and len(anchors["rooms"]) >= 2:
        room_a, room_b = anchors["rooms"][0], anchors["rooms"][1]
        # paths reference nodes as "Room:<id>"; resolve ids to names via evidence
        room_keys = {
            e["id"]: e["properties"].get("name") for e in evidence
            if e["node_label"] == "Room"
        }
        adjacent = any(
            p["path_type"] == "room_adjacency"
            and {room_keys.get(n.split(":", 1)[1]) for n in p["path"] if n.startswith("Room:")}
            >= {room_a, room_b}
            for p in paths
        )
        parts.append(
            f"The graph confirms that {room_a} and {room_b} are "
            f"{'adjacent' if adjacent else 'NOT adjacent'}."
        )

    # Violation questions: report each verified violation path with numbers.
    violation_paths = [
        p for p in paths if p["path_type"] == "room_violation_requirement_clause"
    ]
    if violation_paths and any(
        t in q for t in ("invalid", "violat", "evidence", "requirement", "area", "why")
    ):
        for p in violation_paths:
            room = _find_evidence(evidence, "Room", p["path"][0].split(":", 1)[1])
            req = _find_evidence(evidence, "Requirement", p["path"][2].split(":", 1)[1])
            if not room or not req:
                continue
            sentence = (
                f"The graph confirms that {room['properties'].get('name')} "
                f"(area {room['properties'].get('area_m2')} m2) violates "
                f"{req['properties'].get('name')} "
                f"(threshold {req['properties'].get('threshold')} "
                f"{req['properties'].get('unit', 'm2')})."
            )
            if "SUPPORTED_BY" in p["path"]:
                clause = _find_evidence(
                    evidence, "RegulationClause", p["path"][-1].split(":", 1)[1]
                )
                if clause:
                    sentence += (
                        f" Supported by {clause['properties'].get('code')}."
                    )
            parts.append(sentence)
    elif expansion.get("checked_all_violations") and not evidence:
        parts.append(
            "The graph confirms no Room in this layout has a VIOLATES "
            "relationship: the layout currently passes all encoded checks."
        )

    if chunks:
        parts.append(
            f"Retrieved regulation context: "
            + "; ".join(f"{c['section']} ({c['chunk_id']})" for c in chunks)
            + "."
        )

    if not parts:
        if expansion.get("checked_all_violations") and not evidence:
            return (
                "The graph confirms no Room in this layout has a VIOLATES "
                "relationship: the layout currently passes all encoded checks."
            )
        return (
            "Hybrid retrieval found no graph evidence or regulation context "
            "matching this question."
        )
    return " ".join(parts)


# ---------------------------------------------------------------------------
# Retrieval confidence scoring (Phase 3B) — simple deterministic components
# ---------------------------------------------------------------------------

_CONFIDENCE_WEIGHTS = {
    "vector_score": 0.3,
    "graph_evidence_score": 0.3,
    "reasoning_path_score": 0.2,
    "question_entity_match_score": 0.2,
}


def score_retrieval_confidence(chunks: list[dict], anchors: dict,
                               expansion: dict) -> dict:
    """Deterministic confidence estimate for a hybrid retrieval trace.

    Components (each in [0, 1]):
    - vector_score: best chunk similarity relative to VECTOR_SCORE_THRESHOLD
    - graph_evidence_score: 1 if any graph evidence was retrieved
    - reasoning_path_score: 1 if any reasoning path was found
    - question_entity_match_score: 1 if the question anchored to concrete
      entities (rooms/requirements), 0.5 if only topic keywords matched
    """
    max_chunk_score = max((float(c["score"]) for c in chunks), default=0.0)
    vector_score = min(max_chunk_score / settings.VECTOR_SCORE_THRESHOLD, 1.0)
    # An explicit layout-wide violation check that confirms zero VIOLATES
    # edges is a definitive fact ("checked, and it's compliant"), not an
    # absence of evidence — it should score like graph evidence was found,
    # not like the graph was never queried (Phase 4D fix, Q075).
    graph_score = (
        1.0 if expansion["graph_evidence"] or expansion.get("checked_all_violations")
        else 0.0
    )
    path_score = 1.0 if expansion["reasoning_paths"] else 0.0
    if anchors["rooms"] or anchors["requirements"]:
        entity_score = 1.0
    elif anchors["topics"]:
        entity_score = 0.5
    else:
        entity_score = 0.0

    components = {
        "vector_score": round(vector_score, 4),
        "graph_evidence_score": graph_score,
        "reasoning_path_score": path_score,
        "question_entity_match_score": entity_score,
    }
    score = round(
        sum(_CONFIDENCE_WEIGHTS[k] * v for k, v in components.items()), 4
    )

    # Decision: strong overall evidence answers; a strongly relevant text
    # chunk alone (regulation-context questions) yields a partial answer;
    # weak everything abstains.
    if score >= settings.HYBRID_CONFIDENCE_THRESHOLD:
        decision = "answer"
    elif (
        score >= settings.HYBRID_PARTIAL_THRESHOLD
        or max_chunk_score >= settings.VECTOR_SCORE_THRESHOLD
    ):
        decision = "partial_answer"
    else:
        decision = "insufficient_evidence"

    return {"score": score, "components": components, "decision": decision}


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def hybrid_retrieve(question: str, top_k: int = 3,
                    layout_id: str | None = None) -> dict:
    """Run steps A-C and return the raw fused retrieval trace."""
    chunks = retrieve_relevant_chunks(question, top_k=top_k)          # Step A
    anchors = anchor_entities(question, chunks)                        # Step B
    expansion = expand_graph(anchors, layout_id=layout_id)             # Step C
    return {"chunks": chunks, "anchors": anchors, "expansion": expansion}


def answer_with_hybrid_graphrag(question: str, top_k: int = 3,
                                layout_id: str | None = None) -> dict:
    """Full hybrid GraphRAG retrieval with deterministic evidence fusion and
    calibrated abstention (Phase 3B).

    When confidence is below the abstention threshold (and abstention is
    enabled), the result is marked `insufficient_evidence`; retrieved chunks
    are kept for analysis but graph evidence/paths are not asserted.
    """
    trace = hybrid_retrieve(question, top_k=top_k, layout_id=layout_id)
    chunks, anchors, expansion = (
        trace["chunks"], trace["anchors"], trace["expansion"]
    )
    confidence = score_retrieval_confidence(chunks, anchors, expansion)

    if (
        settings.ENABLE_HYBRID_ABSTENTION
        and confidence["decision"] == "insufficient_evidence"
    ):
        return {
            "question": question,
            "layout_id": layout_id or DEFAULT_LAYOUT_ID,
            "answer_type": "insufficient_evidence",
            "answer": (
                "The current graph and retrieved document chunks do not "
                "provide enough evidence to answer this question reliably."
            ),
            "retrieval_confidence": confidence,
            "anchored_entities": anchors,
            "vector_context": [
                {
                    "chunk_id": c["chunk_id"],
                    "score": round(float(c["score"]), 4),
                    "section": c["section"],
                    "text": c["text"],
                }
                for c in chunks
            ],
            "graph_evidence": [],
            "reasoning_paths": [],
            "cypher_used": expansion["cypher_used"],
            "limitations": [
                "The system abstained: retrieval confidence "
                f"{confidence['score']} is below the abstention threshold.",
                "Retrieved chunks are kept for analysis only and are not "
                "asserted as supporting evidence.",
            ],
        }

    return {
        "question": question,
        "layout_id": layout_id or DEFAULT_LAYOUT_ID,
        "answer_type": "hybrid_graphrag_retrieval",
        "answer": _compose_answer(question, anchors, expansion, chunks),
        "retrieval_confidence": confidence,
        "anchored_entities": anchors,
        "vector_context": [
            {
                "chunk_id": c["chunk_id"],
                "score": round(float(c["score"]), 4),
                "section": c["section"],
                "text": c["text"],
            }
            for c in chunks
        ],
        "graph_evidence": expansion["graph_evidence"],
        "reasoning_paths": expansion["reasoning_paths"],
        "cypher_used": expansion["cypher_used"],
        "limitations": [
            "This phase performs retrieval and deterministic evidence fusion only.",
            "No LLM answer generation is used yet.",
            "The answer template is deterministic.",
        ],
    }
