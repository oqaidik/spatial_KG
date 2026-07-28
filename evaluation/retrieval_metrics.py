"""Retrieval evaluation: compare retrieved evidence with gold evidence.

Handles the (slightly different) result shapes of every method:
- Cypher baseline: `evidence` node list
- Vector baseline: `retrieved_chunks`
- Hybrid baseline: `graph_evidence` + `vector_context` + `reasoning_paths`
- LLM variants: same structures nested under `retrieval_context`

All evidence is normalized into the gold categories before scoring.
Hit rates are recall per category and are None when a question has no
gold items of that category (excluded from averages).

## Empty-gold / empty-retrieval policy (Phase 4B-0 audit fix)

Precision/recall/F1 previously became `None` (silently excluded from macro
averages) whenever EITHER side was empty — including the case where gold
evidence exists but retrieval returned nothing. That inflated macro-F1 by
letting complete retrieval failures disappear from the average instead of
scoring as failures. The explicit policy now is:

- gold nonempty, retrieved empty  -> precision=0.0, recall=0.0, f1=0.0
  (a genuine miss; MUST be included in macro averages)
- gold empty, retrieved empty     -> precision=recall=f1=None ("vacuous":
  nothing was expected and nothing was returned; excluded from macro
  averages, not conflated with a successful match)
- gold empty, retrieved nonempty  -> precision=0.0 (no retrieved item can be
  a true positive against empty gold), recall=None (not applicable — there
  is nothing to recall). This is an over-answer case; `over_answer_rate` in
  `evaluation/abstention_metrics.py` is the metric that should be used to
  judge it, not recall.
- gold nonempty, retrieved nonempty -> standard precision/recall/F1.

Each result also carries an `evidence_case` label
(`normal` | `miss_no_retrieval` | `vacuous_no_gold_no_retrieval` |
`over_answer_no_gold`) so callers can audit which questions fell into which
bucket instead of only seeing an aggregate number.
"""

from evaluation.evaluation_schema import NormalizedEvidence

_LABEL_TO_CATEGORY = {
    "Room": "rooms",
    "Requirement": "requirements",
    "RegulationClause": "regulation_clauses",
}

# Relations whose direction is not semantically meaningful for path matching
# (a physical adjacency/connection is the same fact read either way). All
# other relations (VIOLATES, SUPPORTED_BY, MENTIONS, ...) are directional:
# "Room VIOLATES Requirement" and "Requirement VIOLATES Room" are not
# interchangeable, so path order must be preserved for them.
SYMMETRIC_RELATIONS = {"ADJACENT_TO", "CONNECTED_TO"}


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


def canonical_path(path: tuple) -> tuple:
    """Canonical form for path comparison: order-sensitive for directed
    relations, but normalized to the lexicographically-smaller of the
    forward/reverse traversal when every relation in the path is symmetric
    (e.g. a pure ADJACENT_TO/CONNECTED_TO chain)."""
    path = tuple(path)
    relations = path[1::2]
    if relations and all(r in SYMMETRIC_RELATIONS for r in relations):
        reversed_path = tuple(reversed(path))
        return min(path, reversed_path)
    return path


def _path_matches(gold_path: tuple, retrieved: set) -> bool:
    """A gold path is hit if a retrieved path is the same directed sequence
    of nodes/relations, up to reversal for symmetric-only paths."""
    gold_canon = canonical_path(gold_path)
    return any(canonical_path(r) == gold_canon for r in retrieved)


def _hit_rate(gold_items: set, retrieved_items: set, path_mode=False):
    if not gold_items:
        return None
    if path_mode:
        hits = sum(1 for g in gold_items if _path_matches(g, retrieved_items))
    else:
        hits = len(gold_items & retrieved_items)
    return hits / len(gold_items)


def _score(gold_set: set, retrieved_set: set) -> dict:
    """Shared precision/recall/F1 + evidence_case under the empty-gold /
    empty-retrieval policy documented at module level."""
    true_positives = len(gold_set & retrieved_set)
    gold_empty = not gold_set
    retrieved_empty = not retrieved_set

    if gold_empty and retrieved_empty:
        return {"precision": None, "recall": None, "f1": None,
                "evidence_case": "vacuous_no_gold_no_retrieval",
                "true_positives": 0}
    if not gold_empty and retrieved_empty:
        return {"precision": 0.0, "recall": 0.0, "f1": 0.0,
                "evidence_case": "miss_no_retrieval", "true_positives": 0}
    if gold_empty and not retrieved_empty:
        return {"precision": 0.0, "recall": None, "f1": None,
                "evidence_case": "over_answer_no_gold", "true_positives": 0}

    precision = true_positives / len(retrieved_set)
    recall = true_positives / len(gold_set)
    f1 = (
        2 * precision * recall / (precision + recall)
        if (precision + recall) > 0 else 0.0
    )
    return {"precision": precision, "recall": recall, "f1": f1,
            "evidence_case": "normal", "true_positives": true_positives}


def _path_score(gold_paths: set, retrieved_paths: set) -> dict:
    """Precision/recall/F1 over reasoning paths using canonical-path
    equality (see `canonical_path`) instead of set-equality on flat items."""
    gold_canon = {canonical_path(p) for p in gold_paths}
    retrieved_canon = {canonical_path(p) for p in retrieved_paths}
    return _score(gold_canon, retrieved_canon)


def compute_retrieval_metrics(gold_evidence: dict, result: dict) -> dict:
    """All retrieval metrics for one question/method pair."""
    retrieved = normalize_retrieved_evidence(result)

    # Flat typed-item sets for end-to-end precision/recall (paths separate).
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

    scored = _score(gold_flat, retrieved_flat)
    true_positives, precision, recall, f1 = (
        scored["true_positives"], scored["precision"], scored["recall"], scored["f1"]
    )

    # Modality-specific metrics (Phase 4B-0): end-to-end precision/recall
    # penalizes vector-only retrieval for graph entities it cannot fetch by
    # design, and vice versa. These isolate each modality's own quality.
    vector_scored = _score(
        set(gold_evidence.get("document_chunks", [])), retrieved.document_chunks
    )
    graph_gold = {
        (cat, item)
        for cat in ("rooms", "requirements", "regulation_clauses")
        for item in gold_evidence.get(cat, [])
    }
    graph_retrieved = {
        (cat, item)
        for cat in ("rooms", "requirements", "regulation_clauses")
        for item in getattr(retrieved, cat)
    }
    graph_scored = _score(graph_gold, graph_retrieved)
    path_scored = _path_score(_gold_paths(gold_evidence), retrieved.reasoning_paths)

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
        "evidence_case": scored["evidence_case"],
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
        # Modality-specific precision/recall (Phase 4B-0).
        "vector_chunk_precision": vector_scored["precision"],
        "vector_chunk_recall": vector_scored["recall"],
        "graph_entity_precision": graph_scored["precision"],
        "graph_entity_recall": graph_scored["recall"],
        "reasoning_path_precision": path_scored["precision"],
        "reasoning_path_recall": path_scored["recall"],
        "retrieved_evidence": retrieved.as_dict(),
    }
