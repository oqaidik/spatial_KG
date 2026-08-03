"""Typed schema constants for the Phase 3A evaluation framework.

Kept dependency-light (dataclasses, no Pydantic requirement) — these are
shared vocabulary between the benchmark, the metrics, and the runner.
"""

from dataclasses import dataclass, field

QUESTION_TYPES = [
    "violation_explanation",
    "minimum_area_check",
    "adjacency_check",
    "requirement_lookup",
    "evidence_trace",
    "graph_neighborhood",
    "regulation_context",
    "comparison_vector_vs_graph",
    "insufficient_evidence",
    "simple_factual_graph_query",
]

REASONING_TYPES = ["single_hop", "multi_hop", "text_lookup", "unanswerable"]

# Evidence categories in gold_evidence and in normalized retrieved evidence.
EVIDENCE_CATEGORIES = [
    "rooms",
    "requirements",
    "regulation_clauses",
    "document_chunks",
    "reasoning_paths",
]

RETRIEVAL_METRICS = [
    "evidence_precision",
    "evidence_recall",
    "evidence_f1",
    "room_hit_rate",
    "requirement_hit_rate",
    "clause_hit_rate",
    "document_chunk_hit_rate",
    "reasoning_path_hit_rate",
]

ANSWER_METRICS = [
    "citation_validity",
    "has_required_citations",
    "evidence_coverage",
    "admits_insufficient_evidence_when_needed",
    "keyword_overlap",
    "unsupported_citation_count",
    "unknown_citation_count",
]

# Phase 4E: optional causal-evidence gold fields. Additive to gold_evidence
# (rooms/requirements/regulation_clauses/document_chunks/reasoning_paths) —
# a question may carry any subset of these; absence means "not scored on
# causal metrics", not "no violation". See evaluation/causal_metrics.py and
# docs/heldout_evaluation_protocol.md.
#
# gold_causal_nodes: list[str] of Violation node ids the answer must cite
#   (e.g. ["VIOL_R4"]).
# gold_causal_paths: list[list[str]], same node/relation-alternating shape
#   as gold_evidence.reasoning_paths, but restricted to paths that pass
#   through a Violation node (e.g. Room->HAS_VIOLATION->Violation->
#   SUPPORTED_BY_FACT->Room).
# gold_negative_facts: list[dict] typed negative facts for absent-edge
#   violations or closed-world "nothing wrong" checks, e.g.
#   {"type": "absent_adjacency", "room_a": "...", "room_b": "...",
#    "expected": false} or
#   {"type": "checked_all_violations", "result": "no_encoded_violations_found"}.
# expected_decision: one of "answer" | "partial_answer" | "insufficient_evidence"
#   — matches the retrieval_confidence["decision"] vocabulary produced by
#   retrieval/hybrid_graphrag.py score_retrieval_confidence (NOT a separate
#   "violation_found"/"no_violation" vocabulary — decision_accuracy in
#   evaluation/causal_metrics.py compares directly against that field, so
#   this constant must stay in sync with evaluation/validate_benchmark.py's
#   EXPECTED_DECISIONS and with the actual decision values the pipeline
#   emits).
# unanswerable_reason: required when question_type == "insufficient_evidence";
#   short machine-readable reason category, e.g. "no_matching_layout",
#   "requirement_not_in_corpus", "ambiguous_room_reference".
CAUSAL_GOLD_FIELDS = [
    "gold_causal_nodes",
    "gold_causal_paths",
    "gold_negative_facts",
    "expected_decision",
    "unanswerable_reason",
]
EXPECTED_DECISIONS = ["answer", "partial_answer", "insufficient_evidence"]
NEGATIVE_FACT_TYPES = ["absent_adjacency", "absent_connection", "checked_all_violations"]

CAUSAL_METRICS = [
    "causal_node_precision",
    "causal_node_recall",
    "causal_path_precision",
    "causal_path_recall",
    "negative_fact_precision",
    "negative_fact_recall",
    "decision_accuracy",
    "valid_case_support_rate",
    "causal_explanation_coverage",
]

METHOD_NAMES = [
    "cypher_only_retrieval",
    "vector_only_retrieval",
    "hybrid_graphrag_retrieval",
    "llm_only",
    "vector_rag_llm",
    "cypher_llm",
    "hybrid_graphrag_llm",
]


@dataclass
class NormalizedEvidence:
    """Retrieved evidence normalized to the gold_evidence categories."""

    rooms: set = field(default_factory=set)
    requirements: set = field(default_factory=set)
    regulation_clauses: set = field(default_factory=set)
    document_chunks: set = field(default_factory=set)
    reasoning_paths: set = field(default_factory=set)  # set of tuples

    def as_dict(self) -> dict:
        return {
            "rooms": sorted(self.rooms),
            "requirements": sorted(self.requirements),
            "regulation_clauses": sorted(self.regulation_clauses),
            "document_chunks": sorted(self.document_chunks),
            "reasoning_paths": sorted(list(p) for p in self.reasoning_paths),
        }
