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
