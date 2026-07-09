# Baseline Comparison (Phase 2C — qualitative)

| Criterion | cypher_only | vector_only | hybrid_graphrag |
|---|---|---|---|
| uses_text_context | limited (only requirements already formalized as nodes) | yes | yes |
| uses_graph_facts | yes | no | yes |
| supports_spatial_validation | yes | no | yes |
| supports_evidence_paths | yes | no | yes |
| expected_hallucination_risk | none by construction (deterministic traversal) | high (retrieved rules without instance facts invite guessing) | low (answers templated over verified graph facts + cited text) |
| main_limitation | Keyword-routed templates; no natural-language regulation grounding. | Retrieves regulation text only; cannot verify the actual layout. | Deterministic templates until LLM generation is added (Phase 2D). |

## Per-question answers

### [Q1] Why is the sample layout invalid?

- **cypher_only**: The layout is invalid because: Bedroom (area 7.5 m2) violates MinBedroomArea: Bedrooms must have a floor area of at least 9.0 m2.
- **vector_only**: Vector retrieval found 3 relevant regulation clause(s) about: 4.5.3 (services); 4.2.1 (space_dimensions); 4.5.1 (storage). Note: this baseline retrieves text only and does not check the actual layout against these clauses.
- **hybrid_graphrag**: The graph confirms that Bedroom (area 7.5 m2) violates MinBedroomArea (threshold 9.0 m2). Supported by SAMPLE-CODE 4.2.1. Retrieved regulation context: 4.5.3 (CHUNK_10); 4.2.1 (CHUNK_01); 4.5.1 (CHUNK_08).

### [Q2] Which room violates the minimum area requirement?

- **cypher_only**: Rooms violating requirements: Bedroom
- **vector_only**: Vector retrieval found 3 relevant regulation clause(s) about: 4.2.1 (space_dimensions); 4.4.2 (accessibility); 4.3.2 (circulation). Note: this baseline retrieves text only and does not check the actual layout against these clauses.
- **hybrid_graphrag**: The graph confirms that Bedroom (area 7.5 m2) violates MinBedroomArea (threshold 9.0 m2). Supported by SAMPLE-CODE 4.2.1. Retrieved regulation context: 4.2.1 (CHUNK_01); 4.4.2 (CHUNK_07); 4.3.2 (CHUNK_05).

### [Q3] Is the kitchen adjacent to the living room?

- **cypher_only**: Yes, kitchen is adjacent to living.
- **vector_only**: Vector retrieval found 3 relevant regulation clause(s) about: 4.2.2 (adjacency); 4.4.1 (privacy); 4.3.2 (circulation). Note: this baseline retrieves text only and does not check the actual layout against these clauses.
- **hybrid_graphrag**: The graph confirms that Kitchen and Living Room are adjacent. Retrieved regulation context: 4.2.2 (CHUNK_02); 4.4.1 (CHUNK_06); 4.3.2 (CHUNK_05).

### [Q4] Which requirement is violated by the bedroom?

- **cypher_only**: The bedroom violates MinBedroomArea: Bedrooms must have a floor area of at least 9.0 m2.
- **vector_only**: Vector retrieval found 3 relevant regulation clause(s) about: 4.4.1 (privacy); 4.2.1 (space_dimensions); 4.3.2 (circulation). Note: this baseline retrieves text only and does not check the actual layout against these clauses.
- **hybrid_graphrag**: The graph confirms that Bedroom (area 7.5 m2) violates MinBedroomArea (threshold 9.0 m2). Supported by SAMPLE-CODE 4.2.1. Retrieved regulation context: 4.4.1 (CHUNK_06); 4.2.1 (CHUNK_01); 4.3.2 (CHUNK_05).

### [Q5] What graph evidence supports the violation?

- **cypher_only**: Bedroom (7.5 m2) violates MinBedroomArea (threshold 9.0 m2).
- **vector_only**: Vector retrieval found 3 relevant regulation clause(s) about: 4.2.2 (adjacency); 4.4.1 (privacy); 4.3.2 (circulation). Note: this baseline retrieves text only and does not check the actual layout against these clauses.
- **hybrid_graphrag**: The graph confirms that Bedroom (area 7.5 m2) violates MinBedroomArea (threshold 9.0 m2). Supported by SAMPLE-CODE 4.2.1. Retrieved regulation context: 4.2.2 (CHUNK_02); 4.4.1 (CHUNK_06); 4.3.2 (CHUNK_05).
