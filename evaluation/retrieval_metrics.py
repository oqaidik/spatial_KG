"""Retrieval evaluation: compare retrieved evidence with gold evidence.

Handles the (slightly different) result shapes of every method:
- Cypher baseline: `evidence` node list
- Vector baseline: `retrieved_chunks`
- Hybrid baseline: `graph_evidence` + `vector_context` + `reasoning_paths`
- LLM variants: same structures nested under `retrieval_context`

All evidence is normalized into the gold categories before scoring.
Hit rates are recall per category and are None when a question has no
gold items of that category (excluded from averages).
"""

from evaluation.evaluation_schema import NormalizedEvidence

_LABEL_TO_CATEGORY = {
    "Room": "rooms",
    "Requirement": "requirements",
    "RegulationClause": "regulation_clauses",
}


def normalize_retrieved_evidence(result: dict) -> NormalizedEvidence:
    """Extract retrieved evidence from any method result into gold categories."""
    ev = NormalizedEvidence()
    if not result:
        return ev

    # LLM variants nest the retrieval output.
    context = result.get("retrieval_context")
    sources = [result] + ([context] if isinstance(context, dict) else [])

    for src in sources:
        # Graph nodes: cypher `evidence`, hybrid `graph_evidence`
        for node in (src.get("evidence") or []) + (src.get("graph_evidence") or []):
            category = _LABEL_TO_CATEGORY.get(node.get("node_label"))
            if category and node.get("id"):
                getattr(ev, category).add(node["id"])
        # Text chunks: vector `retrieved_chunks`/`chunks`, hybrid `vector_context`
        for chunk in (
            (src.get("retrieved_chunks") or [])
            + (src.get("chunks") or [])
            + (src.get("vector_context") or [])
        ):
            if chunk.get("chunk_id"):
                ev.document_chunks.add(chunk["chunk_id"])
        # Reasoning paths (hybrid)
        for path in src.get("reasoning_paths") or []:
            ev.reasoning_paths.add(tuple(path["path"]))
    return ev


def _gold_paths(gold: dict) -> set:
    return {tuple(p) for p in gold.get("reasoning_paths", [])}


def _path_matches(gold_path: tuple, retrieved: set) -> bool:
    """A gold path is hit if a retrieved path contains the same node set and
    relations (order-insensitive on symmetric relations)."""
    gold_set = frozenset(gold_path)
    return any(frozenset(r) == gold_set for r in retrieved)


def _hit_rate(gold_items: set, retrieved_items: set, path_mode=False):
    if not gold_items:
        return None
    if path_mode:
        hits = sum(1 for g in gold_items if _path_matches(g, retrieved_items))
    else:
        hits = len(gold_items & retrieved_items)
    return hits / len(gold_items)


def compute_retrieval_metrics(gold_evidence: dict, result: dict) -> dict:
    """All retrieval metrics for one question/method pair."""
    retrieved = normalize_retrieved_evidence(result)

    # Flat typed-item sets for precision/recall (paths handled separately).
    gold_flat = {
        (cat, item)
        for cat in ("rooms", "requirements", "regulation_clauses", "document_chunks")
        for item in gold_evidence.get(cat, [])
    }
    retrieved_flat = {
        (cat, item)
        for cat in ("rooms", "requirements", "regulation_clauses", "document_chunks")
        for item in getattr(retrieved, cat)
    }

    true_positives = len(gold_flat & retrieved_flat)
    precision = true_positives / len(retrieved_flat) if retrieved_flat else None
    recall = true_positives / len(gold_flat) if gold_flat else None
    if precision is not None and recall is not None and (precision + recall) > 0:
        f1 = 2 * precision * recall / (precision + recall)
    elif precision is not None and recall is not None:
        f1 = 0.0
    else:
        f1 = None

    gold = gold_evidence
    return {
        # Raw counts for micro-averaged aggregation (Phase 3B): micro metrics
        # pool item counts over all questions before computing P/R/F1.
        "counts": {
            "true_positives": true_positives,
            "retrieved": len(retrieved_flat),
            "gold": len(gold_flat),
        },
        "evidence_precision": precision,
        "evidence_recall": recall,
        "evidence_f1": f1,
        "room_hit_rate": _hit_rate(set(gold.get("rooms", [])), retrieved.rooms),
        "requirement_hit_rate": _hit_rate(
            set(gold.get("requirements", [])), retrieved.requirements
        ),
        "clause_hit_rate": _hit_rate(
            set(gold.get("regulation_clauses", [])), retrieved.regulation_clauses
        ),
        "document_chunk_hit_rate": _hit_rate(
            set(gold.get("document_chunks", [])), retrieved.document_chunks
        ),
        "reasoning_path_hit_rate": _hit_rate(
            _gold_paths(gold), retrieved.reasoning_paths, path_mode=True
        ),
        "retrieved_evidence": retrieved.as_dict(),
    }
