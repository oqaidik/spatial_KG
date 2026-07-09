# Proposed Neo4j Graph Schema

## Node Labels

| Label | Purpose | Key properties |
|---|---|---|
| `Building` | Top-level building entity | `id`, `name` |
| `Floor` | Storey of a building | `id`, `name`, `level` |
| `Room` | Space / IfcSpace | `id`, `name`, `type`, `area_m2` |
| `Door` | Door element, connects spaces | `id`, `width_m` |
| `Window` | Window element | `id`, `area_m2` |
| `Wall` | Wall element bounding rooms | `id` |
| `Requirement` | Machine-checkable design requirement | `id`, `name`, `description`, `threshold`, `unit`, `applies_to` |
| `RegulationClause` | Source clause in a code/regulation | `id`, `code`, `text` |
| `Violation` | Detected non-compliance instance | `id`, `description`, `severity` |
| `LayoutCandidate` | A candidate layout (for later GNN work) | `id`, `label` (valid/invalid) |
| `DocumentChunk` | Text chunk for vector retrieval | `id`, `text`, `embedding` (later) |

## Relationship Types

| Relationship | From → To | Meaning |
|---|---|---|
| `HAS_FLOOR` | Building → Floor | Building contains storey |
| `CONTAINS_ROOM` | Floor → Room | Storey contains space |
| `ADJACENT_TO` | Room ↔ Room | Rooms share a boundary |
| `CONNECTED_TO` | Room ↔ Room | Rooms are passable (via door/opening) |
| `HAS_DOOR` | Room → Door | Room has a door |
| `HAS_WINDOW` | Room → Window | Room has a window |
| `BOUNDED_BY` | Room → Wall | Room is bounded by a wall |
| `VIOLATES` | Room (or element) → Requirement | Entity fails a requirement |
| `SUPPORTED_BY` | Requirement → RegulationClause | Requirement derives from a clause |
| `CONTAINS` | LayoutCandidate → Room / Building → element | Structural containment |
| `MENTIONS` | DocumentChunk → any entity | Text chunk references an entity |

Notes:
- `ADJACENT_TO` and `CONNECTED_TO` are semantically symmetric; they are stored as a single directed edge and queried undirected (`-[:ADJACENT_TO]-`).
- A `Violation` node can additionally reify a `VIOLATES` edge when provenance/severity metadata is needed.

## Constraints / Indexes

Uniqueness constraints on `id` for: `Building`, `Floor`, `Room`, `Requirement`, `RegulationClause` (created by `kg_builder/load_to_neo4j.py`).

Planned: vector index on `DocumentChunk.embedding` for hybrid GraphRAG.

## Example Cypher

```cypher
// Which room violates which requirement, and under which clause?
MATCH (r:Room)-[:VIOLATES]->(q:Requirement)-[:SUPPORTED_BY]->(c:RegulationClause)
RETURN r.name, r.area_m2, q.name, q.threshold, c.code, c.text;
```
