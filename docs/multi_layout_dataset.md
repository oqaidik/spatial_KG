# Multi-Layout Dataset (Phase 4A)

## Why multi-layout evaluation matters

A method evaluated on one toy graph proves plumbing, not generalization. Reviewers will (correctly) ask whether hybrid GraphRAG's advantages persist when the violation type, room topology, and validity label change. This phase replaces the single sample layout with **six controlled layout candidates** sharing one requirement/clause vocabulary, so every experimental contrast varies exactly one thing: the layout.

## The layout cases

| layout_id | Label | Controlled violation |
|---|---|---|
| `layout_valid_compact` | valid | none — all requirements satisfied (6 rooms incl. storage) |
| `layout_invalid_bedroom_area` | invalid | bedroom 7.5 m² < 9.0 m² minimum (**default**; the legacy sample layout, room ids `R1..R5` preserved) |
| `layout_invalid_kitchen_adjacency` | invalid | kitchen isolated by the entrance, not adjacent to living area |
| `layout_invalid_bathroom_plumbing` | invalid | bathroom on the opposite side of the plan — wet rooms not grouped |
| `layout_invalid_privacy` | invalid | bedroom opens directly onto the entrance |
| `layout_accessibility_issue` | invalid | bedroom door 0.7 m < 0.8 m accessibility minimum |

Each invalid layout has **exactly one** violation, expressed as a `(:Room)-[:VIOLATES]->(:Requirement)-[:SUPPORTED_BY]->(:RegulationClause)` chain. Rooms carry layout-prefixed ids (`L3_R3`); a `LayoutCandidate` node `-[:CONTAINS]->` its rooms and carries the validity label — these labels are also the future GNN classification targets (Phase 4B).

## Shared vs. layout-specific graph elements

`Requirement` and `RegulationClause` nodes are shared and MERGEd by id — loading all layouts does not duplicate them, and `DocumentChunk` MENTIONS edges stay valid. Buildings, floors, and rooms are layout-specific. Retrieval scopes graph queries with `(:LayoutCandidate {id: $layout_id})-[:CONTAINS]->(room)`; when no `layout_id` is given, the default layout is used, preserving all Phase 2/3 behavior.

## Layout-specific gold evidence

Benchmark questions Q031–Q060 carry a `layout_id` and gold evidence referencing that layout's node ids (e.g. `Room:L5_R4 VIOLATES Requirement:REQ_PRIVACY`). The evaluation runner passes each question's `layout_id` to layout-aware methods; vector-only and LLM-only conditions ignore it by design (regulation text is layout-independent), which itself is a measurable handicap — they cannot distinguish layouts at all.

## What this buys the paper

- **Generalization**: the same retrieval pipeline is tested across five violation types plus a valid control — no per-layout tuning.
- **Valid-layout control**: questions like "Does this layout violate any requirement?" on the valid layout probe false-positive violation claims.
- **Contrastive analysis**: identical questions ("Is the kitchen adjacent to the living room?") have opposite gold answers in different layouts — a direct test that methods read the graph rather than pattern-matching the question.

## Limitations

Layouts are still synthetic and small (5–6 rooms), authored to contain their violations by construction; the corpus remains one document. IFC-derived graphs from real models (IfcOpenShell ingestion) remain the Phase 4B+ path to external validity.
