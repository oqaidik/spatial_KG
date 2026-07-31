# Real-Provider Run Diagnostics (Phase 4B-2)

Provider: **anthropic**, model: **claude-haiku-4-5-20251001**, split: **test**, run status: **complete**.

**This smoke test is a failure-analysis run, not a performance result.** It exists to surface failure modes (abstention behavior, citation errors, missing evidence) on a small sample, not to establish accuracy, coverage, or hallucination rates — those require a full run over the locked `test` split plus human review.

## Failure-category counts

| Category | Count |
|---|---|
| false_abstention | 14 |
| missing_layout_entity | 3 |
| needs_manual_review | 1 |
| missing_reasoning_path | 1 |
| missing_causal_spatial_evidence | 1 |

## Entity linking and causal evidence coverage (Phase 4C)

- Entity linking applicable rows: 0, success: 0, rate: -
- Rows with a Violation node in evidence: 0
- Rows with a causal violation-evidence reasoning path: 0
- Rows missing the gold layout entity entirely: 13

## False abstention by method

The single most actionable signal in this report: which methods decline to answer answerable questions, and how often.

| Method | false_abstention | answerable questions seen | rate |
|---|---|---|---|
| cypher_llm | 4 | 5 | 0.8 |
| hybrid_graphrag_llm | 4 | 5 | 0.8 |
| llm_only | 4 | 5 | 0.8 |
| vector_rag_llm | 2 | 5 | 0.4 |

## Unknown-citation details

| question_id | method | unknown_citation_ids | available_citation_ids | answer_snippet |
|---|---|---|---|---|
| Q070 | hybrid_graphrag_llm | V5 | G1, G2, G3, G4, G5, V1, V2, V3 | I cannot fully answer this question based on the evidence provided.  **What I can assess:**  The encoded spatial rules are defined in the graph evidence:  1. **Minimum bedroom area** [G1]: Bedrooms must be ≥9.0 m² [V1] 2. **Bathroom accessibility** [G3]: Bathrooms must be reachable without passing t... |

## Per-question / per-method detail

| question_id | method | category | unanswerable | abstained | citation_validity | evidence_coverage | keyword_overlap | unknown_citation_rate | high_risk_claim_rate |
|---|---|---|---|---|---|---|---|---|---|
| Q069 | llm_only | false_abstention | False | True | - | - | 0.0 | 0.0 | 0.0 |
| Q070 | llm_only | false_abstention | False | True | - | - | 0.1429 | 0.0 | 0.0 |
| Q071 | llm_only | false_abstention | False | True | - | - | 0.4286 | 0.0 | 0.0 |
| Q072 | llm_only | needs_manual_review | False | False | - | - | 0.0 | 0.0 | 0.0 |
| Q073 | llm_only | false_abstention | False | True | - | - | 0.0 | 0.0 | 0.0 |
| Q069 | vector_rag_llm | missing_layout_entity | False | False | 1.0 | 1.0 | 0.2 | 0.0 | 0.8 |
| Q070 | vector_rag_llm | false_abstention | False | True | 1.0 | 1.0 | 0.1429 | 0.0 | 0.25 |
| Q071 | vector_rag_llm | false_abstention | False | True | 1.0 | 0.3333333333333333 | 0.8571 | 0.0 | 0.3333 |
| Q072 | vector_rag_llm | missing_layout_entity | False | False | 1.0 | 1.0 | 0.0 | 0.0 | 0.8333 |
| Q073 | vector_rag_llm | missing_layout_entity | False | False | 1.0 | 1.0 | 0.0 | 0.0 | 0.75 |
| Q069 | cypher_llm | false_abstention | False | True | - | - | 0.0 | 0.0 | 0.0 |
| Q070 | cypher_llm | false_abstention | False | True | - | - | 0.1429 | 0.0 | 0.0 |
| Q071 | cypher_llm | false_abstention | False | True | - | - | 0.4286 | 0.0 | 0.0 |
| Q072 | cypher_llm | false_abstention | False | True | - | - | 0.0 | 0.0 | 0.0 |
| Q073 | cypher_llm | missing_reasoning_path | False | False | 1.0 | 1.0 | 0.0 | 0.0 | 0.6667 |
| Q069 | hybrid_graphrag_llm | false_abstention | False | True | 1.0 | 1.0 | 0.2 | 0.0 | 0.5 |
| Q070 | hybrid_graphrag_llm | false_abstention | False | True | 0.8571428571428571 | 0.75 | 0.2857 | 0.1667 | 0.5 |
| Q071 | hybrid_graphrag_llm | false_abstention | False | True | 1.0 | 0.3333333333333333 | 0.7143 | 0.0 | 0.5 |
| Q072 | hybrid_graphrag_llm | false_abstention | False | True | 1.0 | 1.0 | 0.0 | 0.0 | 0.5 |
| Q073 | hybrid_graphrag_llm | missing_causal_spatial_evidence | False | False | 1.0 | 0.5714285714285714 | 0.3333 | 0.0 | 0.1667 |

## Expected vs. generated answers

### Q069 / `llm_only` — false_abstention
- Layout: layout_invalid_bedroom_area
- Expected: The bedroom violates the minimum bedroom area requirement.
- Generated: I cannot identify any compliance defects because:

1. **No floor plan provided** - I haven't been given a layout, drawing, or image to review.

2. **No specific unit details** - I don't know which building, project, or unit you're referring to.

3. **No evidence available** - As stated in my instructions, I have no retrieved evidence about the actual building.

**To help you, I would need:**
- A floor plan image or drawing file
- Project/building context
- Relevant building codes or standards yo

### Q070 / `llm_only` — false_abstention
- Layout: layout_valid_compact
- Expected: Yes, the bedroom is 10.0 m2, above the 9.0 m2 minimum.
- Generated: I cannot verify whether the private sleeping area satisfies the encoded spatial rules.

To answer this question properly, I would need to:

1. **Review the specific floor plan/BIM model** to see the actual dimensions, layout, and configuration of the private sleeping area
2. **Know the encoded spatial rules** that apply (building codes, standards, or project-specific requirements regarding minimum area, ceiling height, natural light, ventilation, egress requirements, etc.)
3. **Compare the actua

### Q071 / `llm_only` — false_abstention
- Layout: layout_invalid_kitchen_adjacency
- Expected: No, the Kitchen is not adjacent to the Living Room in this layout.
- Generated: I cannot verify whether the cooking space is properly integrated with the main day zone, as I have no access to the building's floor plan or BIM model to inspect the actual layout.

To assess this, I would need to review:
- The floor plan showing the spatial relationship between kitchen and day zone
- The physical connections and openings between these spaces
- Relevant design standards or project requirements for integration

If you can share the floor plan or specific layout details, I'd be ha

### Q072 / `llm_only` — needs_manual_review
- Layout: layout_invalid_bathroom_plumbing
- Expected: WetRoomGrouping (REQ_WETROOM).
- Generated: I cannot answer this question because:

1. **No floor plan or design provided** - I don't have access to any candidate design, layout, or BIM model to evaluate.

2. **No encoded rules specified** - I don't know which compliance rules or codes should be applied.

3. **No failure criteria defined** - I don't know what specific violations you're referring to.

To help you, please provide:
- The floor plan or design documentation
- The applicable building codes or encoded rules
- Details about which

### Q073 / `llm_only` — false_abstention
- Layout: layout_invalid_privacy
- Expected: The path Room:L5_R4 -VIOLATES-> Requirement:REQ_PRIVACY -SUPPORTED_BY-> RegulationClause:CL_PRIVACY.
- Generated: I cannot verify whether a specific candidate's label is invalid without seeing:

1. **The actual floor plan or BIM model** in question
2. **The labeling system or standards** being applied (e.g., IFC standards, local building codes, company conventions)
3. **The candidate label itself** and what it claims
4. **The justification** the system has provided

To answer your question properly, I would need you to provide:

- What label is being questioned?
- What makes it "invalid" according to your s

### Q069 / `vector_rag_llm` — missing_layout_entity
- Layout: layout_invalid_bedroom_area
- Expected: The bedroom violates the minimum bedroom area requirement.
- Generated: I cannot identify any compliance defect without evidence about the **actual layout** of this specific unit.

The evidence provided [V1, V2, V3] contains only **regulatory requirements**:

- Main entrance connection requirements [V1]
- Door width minimums [V2]
- Daylight/window requirements for habitable rooms [V3]

To assess compliance defects, I would need:

1. **Floor plan data** showing actual room relationships, door locations, and door widths
2. **Window specifications** (location, glazed a

### Q070 / `vector_rag_llm` — false_abstention
- Layout: layout_valid_compact
- Expected: Yes, the bedroom is 10.0 m2, above the 9.0 m2 minimum.
- Generated: I cannot verify compliance of the specific design because:

1. **No layout data provided** — I have only regulation text chunks [V1], [V2], [V3], not the actual floor plan or spatial graph of the "private sleeping area" in question.

2. **Required information is missing:**
   - Floor area of the sleeping area (needed to check [V1]: minimum 9 m²)
   - Door/access configuration (needed to check [V2]: whether it serves as a passage room)
   - Window/glazing dimensions and orientation (needed to che

### Q071 / `vector_rag_llm` — false_abstention
- Layout: layout_invalid_kitchen_adjacency
- Expected: No, the Kitchen is not adjacent to the Living Room in this layout.
- Generated: I cannot verify compliance with this question based on the evidence provided.

The regulation [V1] requires that "the kitchen shall be directly adjacent to, or openly connected with, the living or dining area to support functional circulation between cooking and eating zones."

However, to assess whether your cooking space is properly integrated, I would need:

- **Floor plan data** showing the actual spatial relationship between the kitchen and living/dining areas
- **Confirmation** of whether 

### Q072 / `vector_rag_llm` — missing_layout_entity
- Layout: layout_invalid_bathroom_plumbing
- Expected: WetRoomGrouping (REQ_WETROOM).
- Generated: I cannot answer this question because:

1. **No candidate layout provided** – You have not supplied a specific floor plan, BIM model, or design to evaluate.

2. **Evidence is regulatory text only** – The three regulation chunks [V1], [V2], [V3] define rules for:
   - Bedroom privacy (no pass-through) [V1]
   - Door widths (0.80 m internal, 0.90 m entrance) [V2]
   - Minimum bedroom area (9 m²) [V3]

   But they do not contain facts about any actual design.

3. **Compliance verification requires 

### Q073 / `vector_rag_llm` — missing_layout_entity
- Layout: layout_invalid_privacy
- Expected: The path Room:L5_R4 -VIOLATES-> Requirement:REQ_PRIVACY -SUPPORTED_BY-> RegulationClause:CL_PRIVACY.
- Generated: I cannot answer this question because:

1. **No candidate design provided**: You have not submitted a specific floor plan, layout diagram, or design proposal to evaluate.

2. **No "invalid label" specified**: You have not identified which label is claimed to be invalid, nor provided the design feature it applies to.

3. **Regulation text only**: The evidence [V1], [V2], [V3] contains only regulatory requirements. It does not contain information about any candidate design or labeling.

To assist 

### Q069 / `cypher_llm` — false_abstention
- Layout: layout_invalid_bedroom_area
- Expected: The bedroom violates the minimum bedroom area requirement.
- Generated: Insufficient evidence.

No graph facts, floor plan, BIM data, or visual evidence have been provided. I cannot identify any compliance defects without:

- A floor plan or BIM model showing room layout, dimensions, and features
- Specification of which code or standard applies (e.g., building code, accessibility standard, fire code)
- Documentation of the actual spatial relationships and design elements

Please provide the relevant evidence to proceed with compliance assessment.

### Q070 / `cypher_llm` — false_abstention
- Layout: layout_valid_compact
- Expected: Yes, the bedroom is 10.0 m2, above the 9.0 m2 minimum.
- Generated: I cannot answer this question because **no evidence has been provided**.

To assess whether a private sleeping area satisfies encoded spatial rules, I would need:

1. **Graph facts** describing the layout, dimensions, and spatial relationships of the private sleeping area
2. **Encoded spatial rules** specifying what requirements must be met (e.g., minimum area, door placement, window requirements, accessibility constraints, etc.)

Please provide the relevant evidence (floor plan data, spatial ru

### Q071 / `cypher_llm` — false_abstention
- Layout: layout_invalid_kitchen_adjacency
- Expected: No, the Kitchen is not adjacent to the Living Room in this layout.
- Generated: I cannot answer this question because no evidence has been provided.

To assess whether the cooking space is properly integrated with the main day zone, I would need:

- **Graph evidence** describing the spatial layout (e.g., adjacency relationships, door connections, open-plan configuration, or separation barriers between cooking and day-zone areas)
- **Plan data** showing room locations and their physical relationships

Please provide the floor plan graph or BIM data so I can evaluate this com

### Q072 / `cypher_llm` — false_abstention
- Layout: layout_invalid_bathroom_plumbing
- Expected: WetRoomGrouping (REQ_WETROOM).
- Generated: I cannot answer this question because **no evidence has been provided**.

To determine which encoded rule makes a candidate fail, I would need:

1. **Graph facts** describing the candidate layout/floor plan
2. **Encoded rules** (compliance requirements or constraints)
3. **The candidate design** being evaluated

Please provide:
- BIM/floor-plan data or graph structure
- Compliance rules or constraints to check against
- The specific candidate being assessed

Then I can cite evidence and identify

### Q073 / `cypher_llm` — missing_reasoning_path
- Layout: layout_invalid_privacy
- Expected: The path Room:L5_R4 -VIOLATES-> Requirement:REQ_PRIVACY -SUPPORTED_BY-> RegulationClause:CL_PRIVACY.
- Generated: I cannot answer this question based on the evidence provided.

**Reason:** The evidence does not contain:
- A "candidate" label or proposal to evaluate [G1, G2, G3]
- Any actual floor-plan connectivity data showing how L5_R4 (Bedroom) relates to entrance or circulation spaces [G1, G2, G3]
- A compliance assessment or determination of invalidity [G1, G2, G3]

**What the evidence shows:**
- L5_R4 is labeled a bedroom with 10.5 m² [G1]
- A privacy requirement exists for bedrooms [G2]
- A regulation

### Q069 / `hybrid_graphrag_llm` — false_abstention
- Layout: layout_invalid_bedroom_area
- Expected: The bedroom violates the minimum bedroom area requirement.
- Generated: **Insufficient evidence.**

The retrieval system did not identify any compliance defect in the unit you are asking about. No floor plan, BIM data, or specific unit description was provided for analysis.

To assess compliance defects, I would need:
- A floor plan or BIM model of the specific unit
- Room dimensions and locations
- Door and window specifications
- Entrance configuration details

The vector evidence retrieved [V1], [V2], [V3] shows *applicable requirements* (entrance circulation, do

### Q070 / `hybrid_graphrag_llm` — false_abstention
- Layout: layout_valid_compact
- Expected: Yes, the bedroom is 10.0 m2, above the 9.0 m2 minimum.
- Generated: I cannot fully answer this question based on the evidence provided.

**What I can assess:**

The encoded spatial rules are defined in the graph evidence:

1. **Minimum bedroom area** [G1]: Bedrooms must be ≥9.0 m² [V1]
2. **Bathroom accessibility** [G3]: Bathrooms must be reachable without passing through bedrooms [V2]
3. **Bedroom privacy separation** [G4]: Bedrooms must not serve as passage rooms and must be separated from entrance by circulation space [V5]
4. **Daylight requirement** [V3]: Ev

### Q071 / `hybrid_graphrag_llm` — false_abstention
- Layout: layout_invalid_kitchen_adjacency
- Expected: No, the Kitchen is not adjacent to the Living Room in this layout.
- Generated: **Insufficient Evidence**

The available evidence is insufficient to answer this question. The retrieval system did not identify matching evidence with adequate confidence for your specific query.

**What was retrieved:**

The weakly related evidence [V1] addresses kitchen adjacency requirements, stating that "The kitchen shall be directly adjacent to, or openly connected with, the living or dining area to support functional circulation between cooking and eating zones." However, this evidence a

### Q072 / `hybrid_graphrag_llm` — false_abstention
- Layout: layout_invalid_bathroom_plumbing
- Expected: WetRoomGrouping (REQ_WETROOM).
- Generated: I cannot answer this question. The available evidence is insufficient.

**Why:** You have asked which rule a candidate fails, but you have not provided:
- A candidate floor plan or design to evaluate
- Any claim about what the candidate violates

**What the evidence contains:** The retrieved chunks [V1], [V2], and [V3] define three compliance rules:
- Bedroom privacy separation [V1]
- Minimum door widths [V2]
- Minimum bedroom area [V3]

To answer your question, I would need both the candidate s

### Q073 / `hybrid_graphrag_llm` — missing_causal_spatial_evidence
- Layout: layout_invalid_privacy
- Expected: The path Room:L5_R4 -VIOLATES-> Requirement:REQ_PRIVACY -SUPPORTED_BY-> RegulationClause:CL_PRIVACY.
- Generated: No, the system **cannot justify** the invalid label based on the evidence provided.

**Analysis:**

The reasoning path [P1] claims that Room L5_R4 (Bedroom, 10.5 m²) violates Requirement REQ_PRIVACY, which is supported by Regulation Clause CL_PRIVACY [V2].

However, [P1] provides **only a violation assertion without supporting evidence**. To justify the violation, the system would need to cite **graph facts showing the actual spatial relationships**—specifically:

- A direct connection from L5_R

## TODO (not applied — future work only)

1. **Entity linking:** Improve entity linking so functional synonyms resolve to canonical room types, e.g. 'private sleeping area' / 'sleeping room' -> bedroom, 'cooking space' / 'cooking area' -> kitchen, 'main day zone' -> living/dining, 'wet room' -> bathroom/plumbing/wet zone, 'entry zone' -> entrance/circulation. Develop and validate this using dev/stress examples ONLY, not the locked test split's wording — no single test question (e.g. Q070) should drive this change (see docs/hybrid_graphrag_baseline.md).

2. **Causal spatial facts:** Represent the causal spatial fact behind each VIOLATES edge, not just the edge itself — a bare Room-[:VIOLATES]->Requirement assertion gives the LLM a conclusion without the evidence that produced it (the Q073 failure mode: the model refused to treat a retrieved VIOLATES path as justified). Violation nodes with a SUPPORTED_BY_FACT edge to the causally relevant Room now exist for the 5 controlled violation types (kg_builder/layout_dataset.py, Phase 4B-2) — this TODO is to extend that pattern to any future violation types and to confirm via a real-provider re-run that it actually reduces missing_causal_spatial_evidence-category refusals, not just that the graph edges exist.

## Notes

- Failure categories are a triage heuristic based on abstention, citation bookkeeping, retrieval-metric misses, and lexical overlap — they are NOT a human correctness judgment. Use `manual_review_template.csv` to record actual human review.
- `false_abstention` rows are the priority: they are answerable questions the method declined to answer at all.