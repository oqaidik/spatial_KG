# Baseline Comparison (Phase 2D — qualitative)

| Criterion | llm_only | vector_only_retrieval | cypher_only_retrieval | hybrid_graphrag_retrieval | vector_rag_llm | cypher_llm | hybrid_graphrag_llm |
|---|---|---|---|---|---|---|---|
| uses_llm | yes | no | no | no | yes | yes | yes |
| uses_vector_context | no | yes | limited (formalized requirements only) | yes | yes | no | yes |
| uses_graph_context | no | no | yes | yes | no | yes | yes |
| uses_reasoning_paths | no | no | yes | yes | no | no | yes |
| requires_citations | no (nothing to cite) | no | no | no | yes ([V*]) | yes ([G*]) | yes ([V*], [G*], [P*]) |
| automatic_faithfulness_check | yes | no | no | no | yes | yes | yes |
| expected_hallucination_risk | very high (no grounding at all) | high if answers were generated (rules without instance facts) | none by construction (deterministic traversal) | low (deterministic fusion of verified facts + cited text) | high (fluent answers over rules without instance facts) | low (claims traceable to graph facts) | low (every claim must cite fused evidence) |
| main_limitation | Cannot know the actual layout; specific claims are guesses. | Retrieves regulation text only; cannot verify the actual layout. | Keyword-routed templates; no natural-language regulation grounding. | Deterministic templates; no fluent generation. | Can explain rules fluently but cannot verify the layout. | No regulation-text grounding; retrieval is keyword-routed. | Mock provider by default; real-LLM results pending (Phase 3). |

## Per-question answers

### [Q1] Why is the sample layout invalid?

- **llm_only**: Answering without retrieval: I cannot verify the actual layout. In general, building codes impose minimum areas and adjacency rules, but without evidence I cannot state which element (if any) is non-compliant. (LLM-only baseline, no citations available.)
- **vector_only_retrieval**: Vector retrieval found 3 relevant regulation clause(s) about: 4.5.3 (services); 4.2.1 (space_dimensions); 4.5.1 (storage). Note: this baseline retrieves text only and does not check the actual layout against these clauses.
- **cypher_only_retrieval**: The layout is invalid because: Bedroom (area 7.5 m2) violates MinBedroomArea: Bedrooms must have a floor area of at least 9.0 m2.
- **hybrid_graphrag_retrieval**: The graph confirms that Bedroom (area 7.5 m2) violates MinBedroomArea (threshold 9.0 m2). Supported by SAMPLE-CODE 4.2.1. Retrieved regulation context: 4.5.3 (CHUNK_10); 4.2.1 (CHUNK_01); 4.5.1 (CHUNK_08).
- **vector_rag_llm**: The retrieved regulation text [V1] [V2] [V3] provides the rule context. (Mock provider: deterministic template over the supplied evidence.)
- **cypher_llm**: Based on the graph evidence [G1] [G2] [G3], the cited entities and their properties determine the answer. (Mock provider: deterministic template over the supplied evidence.)
- **hybrid_graphrag_llm**: Based on the graph evidence [G1] [G2] [G3] [G4], the cited entities and their properties determine the answer. The reasoning path [P1] connects the affected element to the violated requirement and its clause. The retrieved regulation text [V1] [V2] [V3] provides the rule context. (Mock provider: deterministic template over the supplied evidence.)

### [Q2] Which room violates the minimum area requirement?

- **llm_only**: Answering without retrieval: I cannot verify the actual layout. In general, building codes impose minimum areas and adjacency rules, but without evidence I cannot state which element (if any) is non-compliant. (LLM-only baseline, no citations available.)
- **vector_only_retrieval**: Vector retrieval found 3 relevant regulation clause(s) about: 4.2.1 (space_dimensions); 4.4.2 (accessibility); 4.3.2 (circulation). Note: this baseline retrieves text only and does not check the actual layout against these clauses.
- **cypher_only_retrieval**: Rooms violating requirements: Bedroom
- **hybrid_graphrag_retrieval**: The graph confirms that Bedroom (area 7.5 m2) violates MinBedroomArea (threshold 9.0 m2). Supported by SAMPLE-CODE 4.2.1. Retrieved regulation context: 4.2.1 (CHUNK_01); 4.4.2 (CHUNK_07); 4.3.2 (CHUNK_05).
- **vector_rag_llm**: The retrieved regulation text [V1] [V2] [V3] provides the rule context. (Mock provider: deterministic template over the supplied evidence.)
- **cypher_llm**: Based on the graph evidence [G1] [G2] [G3], the cited entities and their properties determine the answer. (Mock provider: deterministic template over the supplied evidence.)
- **hybrid_graphrag_llm**: Based on the graph evidence [G1] [G2] [G3], the cited entities and their properties determine the answer. The reasoning path [P1] connects the affected element to the violated requirement and its clause. The retrieved regulation text [V1] [V2] [V3] provides the rule context. (Mock provider: deterministic template over the supplied evidence.)

### [Q3] Is the kitchen adjacent to the living room?

- **llm_only**: Answering without retrieval: I cannot verify the actual layout. In general, building codes impose minimum areas and adjacency rules, but without evidence I cannot state which element (if any) is non-compliant. (LLM-only baseline, no citations available.)
- **vector_only_retrieval**: Vector retrieval found 3 relevant regulation clause(s) about: 4.2.2 (adjacency); 4.4.1 (privacy); 4.3.2 (circulation). Note: this baseline retrieves text only and does not check the actual layout against these clauses.
- **cypher_only_retrieval**: Yes, kitchen is adjacent to living.
- **hybrid_graphrag_retrieval**: The graph confirms that Kitchen and Living Room are adjacent. Retrieved regulation context: 4.2.2 (CHUNK_02); 4.4.1 (CHUNK_06); 4.3.2 (CHUNK_05).
- **vector_rag_llm**: The retrieved regulation text [V1] [V2] [V3] provides the rule context. (Mock provider: deterministic template over the supplied evidence.)
- **cypher_llm**: Based on the graph evidence [G1] [G2], the cited entities and their properties determine the answer. (Mock provider: deterministic template over the supplied evidence.)
- **hybrid_graphrag_llm**: Based on the graph evidence [G1] [G2] [G3] [G4] [G5] [G6] [G7], the cited entities and their properties determine the answer. The reasoning path [P1] [P2] [P3] [P4] [P5] [P6] [P7] [P8] [P9] [P10] connects the affected element to the violated requirement and its clause. The retrieved regulation text [V1] [V2] [V3] provides the rule context. (Mock provider: deterministic template over the supplied evidence.)

### [Q4] Which requirement is violated by the bedroom?

- **llm_only**: Answering without retrieval: I cannot verify the actual layout. In general, building codes impose minimum areas and adjacency rules, but without evidence I cannot state which element (if any) is non-compliant. (LLM-only baseline, no citations available.)
- **vector_only_retrieval**: Vector retrieval found 3 relevant regulation clause(s) about: 4.4.1 (privacy); 4.2.1 (space_dimensions); 4.3.2 (circulation). Note: this baseline retrieves text only and does not check the actual layout against these clauses.
- **cypher_only_retrieval**: The bedroom violates MinBedroomArea: Bedrooms must have a floor area of at least 9.0 m2.
- **hybrid_graphrag_retrieval**: The graph confirms that Bedroom (area 7.5 m2) violates MinBedroomArea (threshold 9.0 m2). Supported by SAMPLE-CODE 4.2.1. Retrieved regulation context: 4.4.1 (CHUNK_06); 4.2.1 (CHUNK_01); 4.3.2 (CHUNK_05).
- **vector_rag_llm**: The retrieved regulation text [V1] [V2] [V3] provides the rule context. (Mock provider: deterministic template over the supplied evidence.)
- **cypher_llm**: Based on the graph evidence [G1] [G2] [G3], the cited entities and their properties determine the answer. (Mock provider: deterministic template over the supplied evidence.)
- **hybrid_graphrag_llm**: Based on the graph evidence [G1] [G2] [G3] [G4] [G5] [G6], the cited entities and their properties determine the answer. The reasoning path [P1] [P2] [P3] [P4] connects the affected element to the violated requirement and its clause. The retrieved regulation text [V1] [V2] [V3] provides the rule context. (Mock provider: deterministic template over the supplied evidence.)

### [Q5] What graph evidence supports the violation?

- **llm_only**: Answering without retrieval: I cannot verify the actual layout. In general, building codes impose minimum areas and adjacency rules, but without evidence I cannot state which element (if any) is non-compliant. (LLM-only baseline, no citations available.)
- **vector_only_retrieval**: Vector retrieval found 3 relevant regulation clause(s) about: 4.2.2 (adjacency); 4.4.1 (privacy); 4.3.2 (circulation). Note: this baseline retrieves text only and does not check the actual layout against these clauses.
- **cypher_only_retrieval**: Bedroom (7.5 m2) violates MinBedroomArea (threshold 9.0 m2).
- **hybrid_graphrag_retrieval**: The graph confirms that Bedroom (area 7.5 m2) violates MinBedroomArea (threshold 9.0 m2). Supported by SAMPLE-CODE 4.2.1. Retrieved regulation context: 4.2.2 (CHUNK_02); 4.4.1 (CHUNK_06); 4.3.2 (CHUNK_05).
- **vector_rag_llm**: The retrieved regulation text [V1] [V2] [V3] provides the rule context. (Mock provider: deterministic template over the supplied evidence.)
- **cypher_llm**: Based on the graph evidence [G1] [G2] [G3], the cited entities and their properties determine the answer. (Mock provider: deterministic template over the supplied evidence.)
- **hybrid_graphrag_llm**: Based on the graph evidence [G1] [G2] [G3] [G4] [G5], the cited entities and their properties determine the answer. The reasoning path [P1] connects the affected element to the violated requirement and its clause. The retrieved regulation text [V1] [V2] [V3] provides the rule context. (Mock provider: deterministic template over the supplied evidence.)
