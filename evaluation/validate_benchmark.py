"""Benchmark validator (Phase 4B-0 scientific audit).

Statically checks evaluation/benchmark_questions.json against the graph
definitions in kg_builder/ (layout_dataset.py, sample_data.py) and the
document corpus (kg_builder/document_ingestion.py) — no Neo4j connection
required, so this can run in CI on every change to the benchmark.

Usage:
    python evaluation/validate_benchmark.py

Exits nonzero if any CRITICAL check fails.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from kg_builder.document_ingestion import CORPUS_PATH, parse_clauses  # noqa: E402
from kg_builder.layout_dataset import (  # noqa: E402
    LAYOUTS,
    SHARED_CLAUSES,
    SHARED_REQUIREMENTS,
    SHARED_SUPPORTED_BY,
)
from kg_builder.sample_data import NODES as _LEGACY_NODES  # noqa: E402
from kg_builder.sample_data import RELATIONSHIPS as _LEGACY_RELS  # noqa: E402

BENCHMARK_PATH = ROOT / "evaluation" / "benchmark_questions.json"

REQUIRED_FIELDS = ["question_id", "question", "question_type", "gold_evidence"]
VALID_SPLITS = {"dev", "test", "stress", "diagnostic"}

# Phase 4E: repo-wide flag that the `test` split is currently retired/empty
# (Q069-Q080 were moved to `diagnostic` after Phase 4D found they'd been
# inspected and had influenced routing/code changes — see
# docs/heldout_evaluation_protocol.md). While this is True, ANY question
# with split="test" is a CRITICAL failure: it would silently reintroduce a
# "held-out" set that was never actually held out from development. Flip
# this to False only when a genuinely fresh, never-inspected test split has
# been authored (see the protocol doc for the authoring rules).
TEST_SPLIT_PENDING = True

CAUSAL_FIELDS = ["gold_causal_nodes", "gold_causal_paths", "gold_negative_facts"]
NEGATIVE_FACT_TYPES = {"absent_adjacency", "absent_connection", "checked_all_violations"}
EXPECTED_DECISIONS = {"answer", "partial_answer", "insufficient_evidence"}


class Report:
    def __init__(self):
        self.critical: list[str] = []
        self.warnings: list[str] = []

    def crit(self, msg: str) -> None:
        self.critical.append(msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)


# ---------------------------------------------------------------------------
# Build a static index of valid ids/edges per layout from kg_builder/.
# ---------------------------------------------------------------------------

def _violation_edges(violations: list[dict]) -> set:
    edges = set()
    for v in violations:
        edges.add(("Room", v["room_id"], "VIOLATES", "Requirement", v["requirement_id"]))
        # Phase 4B-2 additive causal-evidence edges (Violation nodes).
        edges.add(("Room", v["room_id"], "HAS_VIOLATION", "Violation", v["violation_id"]))
        edges.add(("Violation", v["violation_id"], "VIOLATES", "Requirement", v["requirement_id"]))
        if v.get("causal_fact_room_id"):
            edges.add((
                "Violation", v["violation_id"], "SUPPORTED_BY_FACT",
                "Room", v["causal_fact_room_id"],
            ))
    return edges


def _legacy_layout_index(violations: list[dict]) -> dict:
    rooms = {p["id"] for label, p in _LEGACY_NODES if label == "Room"}
    edges = set()
    for rel, from_label, from_id, to_label, to_id in _LEGACY_RELS:
        if rel in ("ADJACENT_TO", "CONNECTED_TO"):
            edges.add((from_label, from_id, rel, to_label, to_id))
            edges.add((to_label, to_id, rel, from_label, from_id))
        else:
            edges.add((from_label, from_id, rel, to_label, to_id))
    edges |= _violation_edges(violations)
    return {"rooms": rooms, "edges": edges}


def _layout_index(layout_id: str) -> dict:
    spec = LAYOUTS[layout_id]
    if spec.get("legacy"):
        return _legacy_layout_index(spec.get("violations", []))

    rooms = {rid for rid, *_ in spec["rooms"]}
    edges = set()
    for a, b in spec["adjacent"]:
        edges.add(("Room", a, "ADJACENT_TO", "Room", b))
        edges.add(("Room", b, "ADJACENT_TO", "Room", a))
    for a, b in spec["connected"]:
        edges.add(("Room", a, "CONNECTED_TO", "Room", b))
        edges.add(("Room", b, "CONNECTED_TO", "Room", a))
    edges |= _violation_edges(spec["violations"])
    return {"rooms": rooms, "edges": edges}


def build_graph_index() -> dict:
    requirement_ids = {"REQ1", "REQ2", "REQ3"} | {r["id"] for r in SHARED_REQUIREMENTS}
    clause_ids = {"CL1"} | {c["id"] for c in SHARED_CLAUSES}
    supported_by = {("REQ1", "CL1")} | set(SHARED_SUPPORTED_BY)

    layouts = {layout_id: _layout_index(layout_id) for layout_id in LAYOUTS}
    # Add SUPPORTED_BY edges (layout-independent — shared Requirement/Clause
    # graph) to every layout's edge set so path validation can use one index.
    supported_edges = {
        ("Requirement", req_id, "SUPPORTED_BY", "RegulationClause", clause_id)
        for req_id, clause_id in supported_by
    }
    for layout in layouts.values():
        layout["edges"] |= supported_edges

    chunk_ids = {c["chunk_id"] for c in parse_clauses(CORPUS_PATH.read_text(encoding="utf-8"))}

    return {
        "layouts": layouts,
        "requirement_ids": requirement_ids,
        "clause_ids": clause_ids,
        "chunk_ids": chunk_ids,
    }


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------

def _parse_path_node(token: str) -> tuple[str, str]:
    label, _, node_id = token.partition(":")
    return label, node_id


def check_question(q: dict, index: dict, report: Report, seen_ids: set) -> None:
    qid = q.get("question_id", "<missing id>")

    missing = [f for f in REQUIRED_FIELDS if f not in q]
    if missing:
        report.crit(f"{qid}: missing required field(s) {missing}")
        return

    if qid in seen_ids:
        report.crit(f"{qid}: duplicate question_id")
    seen_ids.add(qid)

    split = q.get("split")
    if split is not None and split not in VALID_SPLITS:
        report.crit(f"{qid}: invalid split '{split}' (must be one of {sorted(VALID_SPLITS)})")
    elif split is None:
        report.warn(f"{qid}: no 'split' field assigned")

    # Phase 4E: the `test` split must stay empty/pending (docs/
    # heldout_evaluation_protocol.md) until an external, untouched benchmark
    # file is supplied. A `test`-tagged question appearing while
    # TEST_SPLIT_PENDING is True means either fabricated held-out data or a
    # forgotten flag flip — both are CRITICAL.
    if split == "test" and TEST_SPLIT_PENDING:
        report.crit(
            f"{qid}: split='test' but TEST_SPLIT_PENDING is True — the held-out "
            "test split must stay empty until an external benchmark file is "
            "supplied (docs/heldout_evaluation_protocol.md). Either this "
            "question should not be split='test', or TEST_SPLIT_PENDING needs "
            "to be deliberately flipped by someone who has confirmed the split "
            "is genuinely externally sourced."
        )

    # Phase 4E: diagnostic questions must carry retirement provenance so it's
    # structurally obvious (not just documentation) that they were pulled out
    # of held-out treatment because they were inspected/used to change code.
    if split == "diagnostic" and not q.get("test_paraphrase_of") and not q.get("diagnostic_reason"):
        report.warn(
            f"{qid}: split='diagnostic' but has no 'test_paraphrase_of' or "
            "'diagnostic_reason' provenance field explaining why it was "
            "retired from held-out treatment"
        )

    layout_id = q.get("layout_id")
    from kg_builder.layout_dataset import DEFAULT_LAYOUT_ID
    effective_layout = layout_id or DEFAULT_LAYOUT_ID
    if effective_layout not in index["layouts"]:
        report.crit(f"{qid}: layout_id '{effective_layout}' does not exist")
        return
    layout_idx = index["layouts"][effective_layout]

    gold = q.get("gold_evidence", {})

    for room_id in gold.get("rooms", []):
        if room_id not in layout_idx["rooms"]:
            report.crit(
                f"{qid}: gold room '{room_id}' does not exist in layout "
                f"'{effective_layout}'"
            )
    for req_id in gold.get("requirements", []):
        if req_id not in index["requirement_ids"]:
            report.crit(f"{qid}: gold requirement '{req_id}' does not exist")
    for clause_id in gold.get("regulation_clauses", []):
        if clause_id not in index["clause_ids"]:
            report.crit(f"{qid}: gold regulation clause '{clause_id}' does not exist")
    for chunk_id in gold.get("document_chunks", []):
        if chunk_id not in index["chunk_ids"]:
            report.crit(f"{qid}: gold document chunk '{chunk_id}' does not exist")

    # Cross-layout room contamination: every room referenced anywhere in
    # this question's gold evidence (including inside reasoning paths) must
    # belong to the question's own layout.
    all_room_refs = set(gold.get("rooms", []))
    for path in gold.get("reasoning_paths", []):
        for i in range(0, len(path), 2):
            label, node_id = _parse_path_node(path[i])
            if label == "Room":
                all_room_refs.add(node_id)
    contaminated = all_room_refs - layout_idx["rooms"]
    if contaminated:
        report.crit(
            f"{qid}: rooms {sorted(contaminated)} referenced in gold evidence "
            f"do not belong to layout '{effective_layout}' (cross-layout "
            "contamination)"
        )

    # Reasoning paths correspond to real graph edges.
    for path in gold.get("reasoning_paths", []):
        if len(path) < 3 or len(path) % 2 == 0:
            report.crit(f"{qid}: malformed reasoning path {path}")
            continue
        for i in range(0, len(path) - 2, 2):
            from_label, from_id = _parse_path_node(path[i])
            rel = path[i + 1]
            to_label, to_id = _parse_path_node(path[i + 2])
            edge = (from_label, from_id, rel, to_label, to_id)
            if edge not in layout_idx["edges"]:
                report.crit(
                    f"{qid}: reasoning path edge {edge} does not exist in "
                    f"layout '{effective_layout}'"
                )

    # Unanswerable questions must have empty gold evidence.
    is_unanswerable = q.get("question_type") == "insufficient_evidence"
    gold_categories_empty = not any(
        gold.get(cat) for cat in
        ("rooms", "requirements", "regulation_clauses", "document_chunks", "reasoning_paths")
    )
    if is_unanswerable and not gold_categories_empty:
        report.crit(f"{qid}: question_type=insufficient_evidence but gold_evidence is nonempty")

    # Phase 4E: unanswerable questions must carry an explicit machine-readable
    # reason, not just empty gold evidence — a validator/reader shouldn't have
    # to guess WHY a question is unanswerable from the absence of data alone.
    if is_unanswerable and not q.get("unanswerable_reason"):
        report.crit(
            f"{qid}: question_type=insufficient_evidence but no "
            "'unanswerable_reason' field (e.g. 'no_matching_layout', "
            "'requirement_not_in_corpus', 'ambiguous_room_reference')"
        )
    if not is_unanswerable and q.get("unanswerable_reason"):
        report.warn(
            f"{qid}: has 'unanswerable_reason' but question_type is not "
            "insufficient_evidence — field looks misplaced"
        )

    # Answerable + empty gold must be explicit negative-evidence/closed-world.
    if not is_unanswerable and gold_categories_empty:
        if not gold.get("negative_evidence"):
            report.crit(
                f"{qid}: answerable question has empty gold_evidence but no "
                "'negative_evidence' marker — either mark it "
                "question_type=insufficient_evidence or add "
                "gold_evidence.negative_evidence explaining the closed-world "
                "expectation"
            )

    # ------------------------------------------------------------------
    # Phase 4E: structural validation of the optional causal gold fields.
    # These are additive to gold_evidence — most questions won't have them.
    # ------------------------------------------------------------------
    gold_causal_nodes = q.get("gold_causal_nodes")
    if gold_causal_nodes is not None:
        if not isinstance(gold_causal_nodes, list):
            report.crit(f"{qid}: gold_causal_nodes must be a list")
        else:
            violation_ids = {
                v["violation_id"]
                for layout_idx_id, spec in LAYOUTS.items()
                for v in spec.get("violations", [])
            }
            for vid in gold_causal_nodes:
                if vid not in violation_ids:
                    report.crit(
                        f"{qid}: gold_causal_nodes references unknown "
                        f"Violation id '{vid}'"
                    )

    gold_causal_paths = q.get("gold_causal_paths")
    if gold_causal_paths is not None:
        if not isinstance(gold_causal_paths, list):
            report.crit(f"{qid}: gold_causal_paths must be a list")
        else:
            for path in gold_causal_paths:
                if not isinstance(path, list) or len(path) < 3 or len(path) % 2 == 0:
                    report.crit(f"{qid}: malformed gold_causal_path {path}")
                    continue
                for i in range(0, len(path) - 2, 2):
                    from_label, from_id = _parse_path_node(path[i])
                    rel = path[i + 1]
                    to_label, to_id = _parse_path_node(path[i + 2])
                    edge = (from_label, from_id, rel, to_label, to_id)
                    if edge not in layout_idx["edges"]:
                        report.crit(
                            f"{qid}: gold_causal_path edge {edge} does not "
                            f"exist in layout '{effective_layout}'"
                        )
                if not any(tok.startswith("Violation:") for tok in path[0::2]):
                    report.crit(
                        f"{qid}: gold_causal_path {path} does not pass "
                        "through any Violation: node — causal paths must "
                        "involve the violation-evidence layer, otherwise "
                        "use gold_evidence.reasoning_paths instead"
                    )

    gold_negative_facts = q.get("gold_negative_facts")
    if gold_negative_facts is not None:
        if not isinstance(gold_negative_facts, list):
            report.crit(f"{qid}: gold_negative_facts must be a list")
        else:
            for nf in gold_negative_facts:
                if not isinstance(nf, dict) or "type" not in nf:
                    report.crit(f"{qid}: malformed gold_negative_facts entry {nf}")
                    continue
                if nf["type"] not in NEGATIVE_FACT_TYPES:
                    report.crit(
                        f"{qid}: gold_negative_facts entry has unknown type "
                        f"'{nf['type']}' (expected one of {sorted(NEGATIVE_FACT_TYPES)})"
                    )
                elif nf["type"] in ("absent_adjacency", "absent_connection"):
                    if "room_a" not in nf or "room_b" not in nf:
                        report.crit(
                            f"{qid}: {nf['type']} negative fact missing "
                            "room_a/room_b"
                        )
                    else:
                        for rid in (nf["room_a"], nf["room_b"]):
                            if rid not in layout_idx["rooms"]:
                                report.crit(
                                    f"{qid}: gold_negative_facts room "
                                    f"'{rid}' does not exist in layout "
                                    f"'{effective_layout}'"
                                )

    expected_decision = q.get("expected_decision")
    if expected_decision is not None and expected_decision not in EXPECTED_DECISIONS:
        report.crit(
            f"{qid}: expected_decision '{expected_decision}' not one of "
            f"{sorted(EXPECTED_DECISIONS)}"
        )


# ---------------------------------------------------------------------------
# Split-overlap / leakage detection (Phase 4B-1)
# ---------------------------------------------------------------------------

import re as _re

# Room/layout vocabulary normalized to a placeholder so template reuse across
# different wording ("bedroom" vs "sleeping area" is NOT caught here — that's
# intentionally a paraphrase, not a template duplicate) is still detected
# when the SAME surface words are reused across splits.
_PLACEHOLDER_TERMS = [
    "bedroom", "kitchen", "living room", "bathroom", "entrance", "storage",
    "layout", "apartment", "requirement", "adjacent", "adjacency",
]
_PUNCT_RE = _re.compile(r"[^\w\s]")
_WS_RE = _re.compile(r"\s+")
_STOPWORDS = {
    "the", "a", "an", "is", "are", "to", "of", "and", "or", "in", "on",
    "with", "for", "it", "its", "this", "that", "by", "at", "be", "as",
    "does", "do", "what", "which", "if", "any",
}


def _normalize_text(text: str) -> str:
    text = _PUNCT_RE.sub("", text.lower())
    text = _WS_RE.sub(" ", text).strip()
    return text


def _template_tokens(text: str) -> frozenset:
    """Token set for template-similarity comparison: normalized text with
    stopwords removed and room/layout vocabulary collapsed to a placeholder,
    so 'Is the kitchen adjacent to the living room?' and 'Is the bathroom
    adjacent to the bedroom?' land close together (same template, different
    entities) without conflating genuinely different phrasing."""
    norm = _normalize_text(text)
    for term in _PLACEHOLDER_TERMS:
        norm = norm.replace(term, "SLOT")
    tokens = {t for t in norm.split() if t and t not in _STOPWORDS}
    return frozenset(tokens)


def _jaccard(a: frozenset, b: frozenset) -> float:
    if not a and not b:
        return 0.0
    return len(a & b) / len(a | b)


def check_split_overlap(questions: list[dict], report: Report,
                        template_threshold: float = 0.6) -> dict:
    """Detect exact-text duplicates and template-level overlap across all
    splits present (dev/test/stress/diagnostic). Exact duplicates between
    dev and test are CRITICAL (direct leakage into the held-out set);
    everything else — including dev/diagnostic template overlap, which is
    expected by design since `diagnostic` questions are paraphrases of dev
    templates (see `test_paraphrase_of` in benchmark_questions.json) — is a
    WARNING the report lists for human review, not a failure."""
    by_split: dict[str, list[dict]] = {}
    for q in questions:
        by_split.setdefault(q.get("split", "unassigned"), []).append(q)

    exact_pairs = []
    template_pairs = []
    split_names = [s for s in by_split if s != "unassigned"]
    for i, split_a in enumerate(split_names):
        for split_b in split_names[i + 1:]:
            for qa in by_split[split_a]:
                norm_a = _normalize_text(qa["question"])
                tokens_a = _template_tokens(qa["question"])
                for qb in by_split[split_b]:
                    norm_b = _normalize_text(qb["question"])
                    if norm_a == norm_b:
                        exact_pairs.append((qa["question_id"], qb["question_id"],
                                           split_a, split_b, qa["question"]))
                        continue
                    tokens_b = _template_tokens(qb["question"])
                    sim = _jaccard(tokens_a, tokens_b)
                    if sim >= template_threshold:
                        template_pairs.append(
                            (qa["question_id"], qb["question_id"], split_a,
                             split_b, round(sim, 2))
                        )

    for qa_id, qb_id, split_a, split_b, text in exact_pairs:
        if {split_a, split_b} == {"dev", "test"}:
            report.crit(
                f"exact duplicate question text across dev/test: {qa_id} "
                f"({split_a}) == {qb_id} ({split_b}): {text!r}"
            )
        else:
            report.warn(
                f"exact duplicate question text across {split_a}/{split_b}: "
                f"{qa_id} == {qb_id}: {text!r}"
            )

    for qa_id, qb_id, split_a, split_b, sim in template_pairs:
        report.warn(
            f"suspected template overlap ({split_a} {qa_id} ~ {split_b} "
            f"{qb_id}, token-jaccard={sim})"
        )

    return {
        "exact_duplicate_count": len(exact_pairs),
        "template_overlap_count": len(template_pairs),
        "suspicious_pairs": [
            {"a": a, "b": b, "split_a": sa, "split_b": sb}
            for a, b, sa, sb, *_ in exact_pairs + template_pairs
        ],
    }


def validate(benchmark: dict, index: dict) -> Report:
    report = Report()
    seen_ids: set = set()
    questions = benchmark.get("questions", [])
    if not questions:
        report.crit("benchmark has no questions")
        return report
    for q in questions:
        check_question(q, index, report, seen_ids)
    check_split_overlap(questions, report)
    return report


def main() -> None:
    with open(BENCHMARK_PATH, encoding="utf-8") as f:
        benchmark = json.load(f)
    index = build_graph_index()
    report = validate(benchmark, index)

    n = len(benchmark.get("questions", []))
    splits = {}
    for q in benchmark.get("questions", []):
        splits[q.get("split", "unassigned")] = splits.get(q.get("split", "unassigned"), 0) + 1

    overlap = check_split_overlap(benchmark.get("questions", []), Report())

    print(f"Validated {n} questions from {BENCHMARK_PATH.relative_to(ROOT)}.")
    print(f"Split counts: {dict(sorted(splits.items()))}")
    print(f"Exact duplicate question text across splits: {overlap['exact_duplicate_count']}")
    print(f"Suspected template overlap across splits: {overlap['template_overlap_count']}")
    if overlap["suspicious_pairs"]:
        print("Suspicious pairs:")
        for pair in overlap["suspicious_pairs"]:
            print(f"  - {pair['a']} ({pair['split_a']}) ~ {pair['b']} ({pair['split_b']})")
    print()

    if report.warnings:
        print(f"WARNINGS ({len(report.warnings)}):")
        for w in report.warnings:
            print(f"  - {w}")
        print()

    if report.critical:
        print(f"CRITICAL ERRORS ({len(report.critical)}):")
        for c in report.critical:
            print(f"  - {c}")
        print()
        print("Benchmark validation FAILED.")
        sys.exit(1)

    print("Benchmark validation PASSED (no critical errors).")


if __name__ == "__main__":
    main()
