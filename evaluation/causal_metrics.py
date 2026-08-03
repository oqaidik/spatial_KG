"""Causal-evidence metrics (Phase 4E).

Scores the optional causal-evidence gold fields introduced in Phase 4E
(`gold_causal_nodes`, `gold_causal_paths`, `gold_negative_facts`,
`expected_decision`) SEPARATELY from the flat evidence metrics in
`evaluation/retrieval_metrics.py`. These are reported as their own table
by `evaluation/run_full_evaluation.py` and `evaluation/run_hybrid_ablation.py`
— they are not merged into the macro/micro evidence tables.

Design note (important correctness property): `evaluation/retrieval_metrics.py`
`normalize_retrieved_evidence` does NOT map `node_label == "Violation"` into
any gold category, so a retrieved Violation node that doesn't match gold is
currently invisible everywhere else in the pipeline — it is neither counted
as a hit nor as a miss. That is exactly the blind spot Phase 4E closes for
causal scoring: `extract_retrieved_violation_ids` pulls every retrieved
Violation node id regardless of match, and `_score` (below, same
empty-gold/empty-retrieval policy as retrieval_metrics.py) puts every
non-matching one in the precision denominator as a false positive.

Gold schema (all optional, additive — existing `gold_evidence` fields are
unchanged):
    "gold_causal_nodes": ["V1", ...]                # gold Violation node ids
    "gold_causal_paths": [["Room:R4", "HAS_VIOLATION", "Violation:V1",
                            "VIOLATES", "Requirement:REQ1"], ...]
    "gold_negative_facts": [
        {"type": "absent_adjacency", "room_a": "R1", "room_b": "R2",
         "expected": false},
        {"type": "checked_all_violations",
         "result": "no_encoded_violations_found"},
        ...
    ]
    "expected_decision": "answer" | "partial_answer" | "insufficient_evidence"
    "unanswerable_reason": "<free text category>"   # required when
                                                      # question_type ==
                                                      # "insufficient_evidence"
"""

from evaluation.retrieval_metrics import canonical_path

NEGATIVE_FACT_TYPES = {"absent_adjacency", "absent_connection", "checked_all_violations"}


def _score(gold_set: set, retrieved_set: set) -> dict:
    """Same empty-gold/empty-retrieval policy as retrieval_metrics._score:
    gold nonempty + retrieved empty -> 0/0/0 (real miss, included);
    gold empty + retrieved empty -> None (vacuous, excluded);
    gold empty + retrieved nonempty -> precision=0.0 (every retrieved item
    is an FP against empty gold), recall=None; else standard P/R/F1."""
    tp = len(gold_set & retrieved_set)
    gold_empty = not gold_set
    retrieved_empty = not retrieved_set
    if gold_empty and retrieved_empty:
        return {"precision": None, "recall": None, "true_positives": 0,
                "false_positives": 0, "case": "vacuous"}
    if not gold_empty and retrieved_empty:
        return {"precision": 0.0, "recall": 0.0, "true_positives": 0,
                "false_positives": 0, "case": "miss"}
    if gold_empty and not retrieved_empty:
        return {"precision": 0.0, "recall": None, "true_positives": 0,
                "false_positives": len(retrieved_set), "case": "over_answer"}
    precision = tp / len(retrieved_set)
    recall = tp / len(gold_set)
    return {"precision": precision, "recall": recall, "true_positives": tp,
            "false_positives": len(retrieved_set) - tp, "case": "normal"}


def extract_retrieved_violation_ids(result: dict) -> set:
    """Every retrieved Violation-node id, matched or not — this is the set
    that must appear in the causal precision denominator so unmatched
    Violation nodes count as false positives instead of being dropped
    silently (see module docstring)."""
    if not result:
        return set()
    context = result.get("retrieval_context")
    sources = [result] + ([context] if isinstance(context, dict) else [])
    ids = set()
    for src in sources:
        for node in (src.get("evidence") or []) + (src.get("graph_evidence") or []):
            if node.get("node_label") == "Violation" and node.get("id"):
                ids.add(node["id"])
    return ids


def _retrieved_paths(result: dict) -> set:
    if not result:
        return set()
    context = result.get("retrieval_context")
    sources = [result] + ([context] if isinstance(context, dict) else [])
    paths = set()
    for src in sources:
        for path in src.get("reasoning_paths") or []:
            paths.add(tuple(path["path"]))
    return paths


def _adjacency_asserted(result: dict, room_a: str, room_b: str) -> bool:
    """Whether the retrieved evidence asserts room_a/room_b are adjacent
    (either direction) — used to score `absent_adjacency` negative facts."""
    a, b = f"Room:{room_a}", f"Room:{room_b}"
    for path in _retrieved_paths(result):
        for i in range(0, len(path) - 2, 2):
            if path[i + 1] != "ADJACENT_TO":
                continue
            if {path[i], path[i + 2]} == {a, b}:
                return True
    return False


def score_negative_facts(gold_negative_facts: list[dict], result: dict,
                         retrieved_violation_ids: set,
                         gold_causal_node_ids: set) -> dict:
    """Heuristic scoring of typed negative facts. The retrieval pipeline
    does not emit explicit "I checked and this is false" claims, so there
    is no independent retrieved-negative-claims set to compare against —
    precision and recall here both measure "did the system avoid asserting
    the negated fact as true", which collapses precision==recall by
    construction. This is a known limitation (documented in
    docs/heldout_evaluation_protocol.md-adjacent evaluation docs) rather
    than a full negative-fact retrieval evaluation."""
    if not gold_negative_facts:
        return {"precision": None, "recall": None, "n": 0}
    correct = 0
    for nf in gold_negative_facts:
        nf_type = nf.get("type")
        if nf_type in ("absent_adjacency", "absent_connection"):
            asserted = _adjacency_asserted(result, nf.get("room_a"), nf.get("room_b"))
            if not asserted:
                correct += 1
        elif nf_type == "checked_all_violations":
            # Valid-layout case: correct iff no Violation node beyond the
            # (empty) gold causal set was retrieved.
            spurious = retrieved_violation_ids - gold_causal_node_ids
            if not spurious:
                correct += 1
        else:
            # Unknown negative-fact type: cannot score, don't silently pass.
            continue
    n = len(gold_negative_facts)
    rate = round(correct / n, 4) if n else None
    return {"precision": rate, "recall": rate, "n": n}


def compute_causal_metrics(question: dict, result: dict) -> dict:
    """Per-question causal metrics. Fields absent from `question` (no
    gold_causal_nodes/paths/negative_facts) score as None/vacuous rather
    than 0, matching the additive/optional nature of the schema."""
    gold_nodes = set(question.get("gold_causal_nodes", []))
    gold_paths = {canonical_path(tuple(p)) for p in question.get("gold_causal_paths", [])}
    gold_negative_facts = question.get("gold_negative_facts", [])

    retrieved_violation_ids = extract_retrieved_violation_ids(result)
    retrieved_paths = {canonical_path(p) for p in _retrieved_paths(result)}

    node_scored = _score(gold_nodes, retrieved_violation_ids)
    path_scored = _score(gold_paths, retrieved_paths)
    neg_scored = score_negative_facts(
        gold_negative_facts, result, retrieved_violation_ids, gold_nodes
    )

    expected_decision = question.get("expected_decision")
    confidence = result.get("retrieval_confidence") or (
        result.get("retrieval_context", {}).get("retrieval_confidence")
        if isinstance(result.get("retrieval_context"), dict) else None
    )
    actual_decision = confidence.get("decision") if confidence else None
    decision_accuracy = (
        1.0 if (expected_decision and actual_decision == expected_decision)
        else (0.0 if expected_decision else None)
    )

    is_valid_case = any(
        nf.get("type") == "checked_all_violations" for nf in gold_negative_facts
    )
    # Explanation coverage: for causally-relevant questions (gold causal
    # nodes or paths present), did the system surface ANY causal evidence
    # at all (not necessarily an exact match) — a softer "did it even try
    # to explain causally" signal distinct from strict precision/recall.
    is_causal_question = bool(gold_nodes or gold_paths)
    explanation_coverage = None
    if is_causal_question:
        explanation_coverage = 1.0 if (retrieved_violation_ids or retrieved_paths) else 0.0

    return {
        "causal_node_precision": node_scored["precision"],
        "causal_node_recall": node_scored["recall"],
        "causal_node_false_positives": node_scored["false_positives"],
        "causal_path_precision": path_scored["precision"],
        "causal_path_recall": path_scored["recall"],
        "negative_fact_precision": neg_scored["precision"],
        "negative_fact_recall": neg_scored["recall"],
        "decision_accuracy": decision_accuracy,
        "is_valid_case": is_valid_case,
        "valid_case_supported": (
            (neg_scored["precision"] == 1.0) if is_valid_case and neg_scored["n"] else None
        ),
        "causal_explanation_coverage": explanation_coverage,
        "is_causal_question": is_causal_question,
    }


def _avg(values):
    vals = [float(v) for v in values if v is not None]
    return round(sum(vals) / len(vals), 4) if vals else None


def aggregate_causal_metrics(per_question_causal: list[dict]) -> dict:
    """Aggregate per-question compute_causal_metrics() records into the
    Phase 4E causal summary table."""
    valid_cases = [r for r in per_question_causal if r.get("is_valid_case")]
    supported = [r for r in valid_cases if r.get("valid_case_supported") is not None]
    return {
        "causal_node_precision": _avg(r["causal_node_precision"] for r in per_question_causal),
        "causal_node_recall": _avg(r["causal_node_recall"] for r in per_question_causal),
        "causal_path_precision": _avg(r["causal_path_precision"] for r in per_question_causal),
        "causal_path_recall": _avg(r["causal_path_recall"] for r in per_question_causal),
        "negative_fact_precision": _avg(r["negative_fact_precision"] for r in per_question_causal),
        "negative_fact_recall": _avg(r["negative_fact_recall"] for r in per_question_causal),
        "decision_accuracy": _avg(r["decision_accuracy"] for r in per_question_causal),
        "valid_case_support_rate": (
            round(sum(1 for r in supported if r["valid_case_supported"]) / len(supported), 4)
            if supported else None
        ),
        "causal_explanation_coverage": _avg(
            r["causal_explanation_coverage"] for r in per_question_causal
        ),
        "n_causal_questions": sum(1 for r in per_question_causal if r.get("is_causal_question")),
        "n_valid_cases": len(valid_cases),
        "n_total": len(per_question_causal),
    }
