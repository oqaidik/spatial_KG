"""Lightweight automatic answer metrics (Phase 3A).

LIMITATIONS — stated deliberately:
- These are surface-level checks (citations, keyword overlap, insufficiency
  phrasing), NOT a semantic evaluator. Keyword overlap rewards lexical
  similarity, not correctness; citation validity checks id bookkeeping, not
  whether the cited item actually supports the claim.
- Paper-facing results additionally require claim-level faithfulness scoring
  (LLM-as-judge validated against human labels) — TODO Phase 3B.
"""

import re
import string

CITATION_RE = re.compile(r"\[([VGP]\d+)\]")

_INSUFFICIENCY_MARKERS = [
    "insufficient", "cannot verify", "cannot state", "cannot know",
    "no evidence", "not found", "not present", "does not exist",
    "unable to", "no relevant", "not covered", "found no",
]

_STOPWORDS = {
    "the", "a", "an", "is", "are", "to", "of", "and", "or", "in", "on",
    "with", "for", "it", "its", "this", "that", "by", "at", "be", "as",
}


def _tokens(text: str) -> set:
    text = text.lower().translate(str.maketrans("", "", string.punctuation))
    return {t for t in text.split() if t and t not in _STOPWORDS}


def compute_answer_metrics(answer: str, citations: dict, question: dict) -> dict:
    """Automatic answer metrics for one question/method pair.

    `citations` is the citation map ({} for retrieval-only or LLM-only
    methods); `question` is the benchmark item (for expected_answer_short
    and question_type).
    """
    answer = answer or ""
    cited = CITATION_RE.findall(answer)
    cited_set = set(cited)
    known = set(citations or {})
    unknown = cited_set - known

    expects_insufficiency = question.get("question_type") == "insufficient_evidence"
    admits = any(m in answer.lower() for m in _INSUFFICIENCY_MARKERS)

    expected = question.get("expected_answer_short") or question.get("expected_answer") or ""
    expected_tokens = _tokens(expected)
    overlap = (
        len(expected_tokens & _tokens(answer)) / len(expected_tokens)
        if expected_tokens else None
    )

    return {
        "citation_validity": (
            len(cited_set - unknown) / len(cited_set) if cited_set else None
        ),
        "has_required_citations": bool(cited_set) if known else None,
        "evidence_coverage": (
            len(cited_set & known) / len(known) if known else None
        ),
        "admits_insufficient_evidence_when_needed": (
            admits if expects_insufficiency else None
        ),
        "keyword_overlap": round(overlap, 4) if overlap is not None else None,
        "unsupported_citation_count": len(unknown),
        "unknown_citation_count": len(unknown),
        "cited_ids": sorted(cited_set),
    }
