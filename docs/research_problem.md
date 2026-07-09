# Research Problem

## Problem Statement

Verifying that a building design (BIM model or floor plan) complies with design requirements and regulations is largely manual, slow, and error-prone. LLMs promise natural-language compliance QA ("Does this apartment meet the minimum bedroom area?"), but out of the box they cannot reliably reason over the **spatial structure** of a design or produce **auditable justifications**. This project studies whether representing designs, requirements, and regulation text as a **spatial knowledge graph** and querying it via **GraphRAG** yields more accurate and more explainable compliance answers.

## Why plain LLMs and vector-only RAG are not enough

- **Spatial/relational reasoning**: adjacency, connectivity, containment, and access paths are graph-structured facts. LLMs hallucinate them when they are only implicit in text; embeddings cannot represent "Room A is adjacent to Room B" as a checkable fact.
- **Exactness**: compliance is rule-based (e.g., area ≥ 9 m²). Vector similarity retrieves *text about* rules, not the ground-truth measurements needed to evaluate them.
- **Multi-hop queries**: "Which rooms on floor 2 violate any egress requirement?" requires joins across entities — a traversal, not a nearest-neighbor lookup.
- **Explainability**: regulated domains need evidence chains. Vector RAG returns chunks; it cannot cite the entity-level path (room → measured area → requirement → violation) that justifies a verdict.

## Why knowledge graphs and GraphRAG help

- A KG stores building entities, geometry-derived attributes, spatial relations, and requirements as **explicit, queryable facts** with a schema.
- **Cypher retrieval** answers relational/quantitative sub-questions exactly; **vector retrieval** over regulation text handles fuzzy natural-language grounding. **Hybrid GraphRAG** combines both, giving the LLM verified facts plus relevant clause text.
- Graph paths double as **explanations**: the subgraph supporting an answer is a machine-checkable provenance trail, which should reduce hallucination (RQ4).

## Research Questions

- **RQ1**: How can BIM/floor-plan entities, spatial relations, and design requirements be represented as a knowledge graph?
- **RQ2**: Does GraphRAG improve compliance-question answering compared with vector-only RAG?
- **RQ3**: Which retrieval strategy is more effective: vector-only, Cypher-only, or hybrid vector–Cypher GraphRAG?
- **RQ4**: Can graph-grounded explanations reduce hallucination in LLM-based design validation?

## Scope (Phase 0/1)

A hand-crafted sample floor-plan graph with one intentional violation, a proposed schema (see `graph_schema.md`), and a 5-question benchmark seed. IFC ingestion, retrieval pipelines, and evaluation harness follow in later phases (see `roadmap.md`).
