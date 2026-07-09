"""Reusable Cypher queries for compliance reasoning over the spatial KG."""

FIND_VIOLATIONS = """
MATCH (r:Room)-[:VIOLATES]->(q:Requirement)
OPTIONAL MATCH (q)-[:SUPPORTED_BY]->(c:RegulationClause)
RETURN r.name AS room, r.area_m2 AS area_m2,
       q.name AS requirement, q.threshold AS threshold,
       c.code AS clause_code, c.text AS clause_text
"""

ROOM_ADJACENCY = """
MATCH (a:Room {name: $room_a})-[:ADJACENT_TO]-(b:Room {name: $room_b})
RETURN count(*) > 0 AS adjacent
"""

FLOOR_SUMMARY = """
MATCH (f:Floor)-[:CONTAINS_ROOM]->(r:Room)
RETURN f.name AS floor, collect({name: r.name, type: r.type, area_m2: r.area_m2}) AS rooms
"""

VIOLATION_EVIDENCE_PATH = """
MATCH p = (r:Room)-[:VIOLATES]->(:Requirement)-[:SUPPORTED_BY]->(:RegulationClause)
RETURN p
"""

# TODO (Phase 2): parameterized retrieval queries for GraphRAG (entity-anchored
# subgraph expansion, k-hop neighborhoods, DocumentChunk MENTIONS lookups).
