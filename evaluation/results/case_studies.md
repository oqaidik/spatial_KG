# Qualitative Case Studies (Phase 4B)

Source: **real_provider** (real LLM provider).

## Case D: Valid layout: FALSE ABSTENTION — the system declined to answer an answerable 'no violation' question instead of affirming compliance.

- **Question ID:** Q070
- **Layout:** layout_valid_compact
- **Question:** Does the private sleeping area satisfy the encoded spatial rules?
- **Expected answer:** Yes, the bedroom is 10.0 m2, above the 9.0 m2 minimum.
- **Outcome:** system-wide false_abstention
- **Per-method status:** `llm_only`=false_abstention, `vector_rag_llm`=false_abstention, `cypher_llm`=false_abstention, `hybrid_graphrag_llm`=false_abstention

**Method outputs:**

- `llm_only`: I cannot verify whether the private sleeping area satisfies the encoded spatial rules.

To answer this question properly, I would need to:

1. **Review the specific floor plan/BIM model** to see the actual dimensions, layout, and configuration of the private sleeping area
2. **Know the encoded spatial rules** that apply (building codes, standards, or project-specific requirements regarding minimum area, ceiling height, natural light, ventilation, egress requirements, etc.)
3. **Compare the actual design against those rules**

Since I have no evidence about the building's actual design or the specific spatial rules in question, I cannot make this determination. 

**Please provide:**
- The floor plan or BIM data showing the private sleeping area
- The relevant spatial rules/codes that apply
- Any specific compliance criteria you're checking against

Then I can help assess compliance.
- `vector_rag_llm`: I cannot verify compliance of the specific design because:

1. **No layout data provided** — I have only regulation text chunks [V1], [V2], [V3], not the actual floor plan or spatial graph of the "private sleeping area" in question.

2. **Required information is missing:**
   - Floor area of the sleeping area (needed to check [V1]: minimum 9 m²)
   - Door/access configuration (needed to check [V2]: whether it serves as a passage room)
   - Window/glazing dimensions and orientation (needed to check [V3]: minimum 10% glazed area ratio)

**To assess compliance, I would need:**
- Floor plan showing room dimensions and layout
- Door locations and connections to other rooms
- Window specifications (size, external facing, glazed area)

Please provide the spatial evidence (floor plan, room measurements, or graph facts about the design).
- `cypher_llm`: I cannot answer this question because **no evidence has been provided**.

To assess whether a private sleeping area satisfies encoded spatial rules, I would need:

1. **Graph facts** describing the layout, dimensions, and spatial relationships of the private sleeping area
2. **Encoded spatial rules** specifying what requirements must be met (e.g., minimum area, door placement, window requirements, accessibility constraints, etc.)

Please provide the relevant evidence (floor plan data, spatial rules, or BIM graph facts) and I will conduct a compliance assessment based strictly on that material.
- `hybrid_graphrag_llm`: I cannot fully answer this question based on the evidence provided.

**What I can assess:**

The encoded spatial rules are defined in the graph evidence:

1. **Minimum bedroom area** [G1]: Bedrooms must be ≥9.0 m² [V1]
2. **Bathroom accessibility** [G3]: Bathrooms must be reachable without passing through bedrooms [V2]
3. **Bedroom privacy separation** [G4]: Bedrooms must not serve as passage rooms and must be separated from entrance by circulation space [V5]
4. **Daylight requirement** [V3]: Every habitable room (including bedrooms) needs ≥10% glazed area relative to floor area

**What is missing:**

- **No floor plan data**: I have no graph facts describing the actual layout, dimensions, room connectivity, window sizes, or entrance configuration of the "private sleeping area"
- **No spatial relationships**: No evidence of actual door positions, circulation paths, or adjacencies
- **No measurements**: No actual floor areas, glazed areas, or distances provided

**To complete compliance verification, provide:**
- Room dimensions and calculated areas [m²]
- Door/passage connectivity diagram
- Window dimensions and calculated glazed percentages
- Position relative to entrance and circulation spaces

**Analysis:** No method achieved a genuine success on this question: {'llm_only': 'false_abstention', 'vector_rag_llm': 'false_abstention', 'cypher_llm': 'false_abstention', 'hybrid_graphrag_llm': 'false_abstention'}. This is a real gap, not a demonstrated capability — see `evaluation/results/real_provider/real_provider_diagnostics.md` for the systemic pattern (Phase 4B-2).
