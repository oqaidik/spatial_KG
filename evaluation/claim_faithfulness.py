"""Claim-level faithfulness scoring (Phase 3C) — deterministic heuristics.

For each extracted claim:
- claim_has_citation: cites at least one evidence id
- all_citations_known: every cited id exists in the citation map
- claim_uses_evidence_when_available: cited when evidence was on offer
- abstention_claim_detected: the claim states insufficiency
- unsupported_claim_risk: high | medium | low (heuristic, documented below)

Risk heuristic:
- HIGH: uncited claim while evidence exists, or the claim names a domain
  entity (room, requirement, threshold, relationship) with no citation
- MEDIUM: vague hedging ("likely", "probably", "should be") without citation
- LOW: cited with known ids, or a pure abstention/meta claim

These are surface heuristics, not semantic verification (Phase 3C+ adds
LLM-as-judge validated against human labels).
"""

import re

from evaluation.answer_metrics import _INSUFFICIENCY_MARKERS
from evaluation.claim_extraction import extract_claims

_ENTITY_TERMS_RE = re.compile(
    r"\b(bedroom|kitchen|living room|bathroom|entrance|requirement|clause|"
    r"threshold|adjacent|violat\w*|m2|square metre)\b",
    re.IGNORECASE,
)
_HEDGE_RE = re.compile(r"\b(likely|probably|should be|might|may be|presumably)\b",
                       re.IGNORECASE)
_META_RE = re.compile(r"\(mock provider:.*\)", re.IGNORECASE)


def _classify_risk(claim: dict, known_ids: set, evidence_available: bool,
                   is_abstention: bool) -> str:
    citations = set(claim["citations"])
    if is_abstention or _META_RE.search(claim["text"]):
        return "low"
    if citations and citations <= known_ids:
        return "low"
    if citations and not citations <= known_ids:
        return "high"  # cites ids that don't exist
    # Uncited claim:
    if evidence_available and _ENTITY_TERMS_RE.search(claim["text"]):
        return "high"
    if evidence_available:
        return "high"
    if _HEDGE_RE.search(claim["text"]):
        return "medium"
    return "medium" if _ENTITY_TERMS_RE.search(claim["text"]) else "low"


def score_claims(answer: str, citations: dict) -> dict:
    """Per-claim checks and aggregate claim-level metrics for one answer."""
    known_ids = set(citations or {})
    evidence_available = bool(known_ids)
    claims = extract_claims(answer)

    per_claim = []
    for claim in claims:
        cited = set(claim["citations"])
        is_abst = any(m in claim["text"].lower() for m in _INSUFFICIENCY_MARKERS)
        per_claim.append(
            {
                **claim,
                "claim_has_citation": bool(cited),
                "all_citations_known": cited <= known_ids,
                "claim_uses_evidence_when_available": (
                    bool(cited) if evidence_available else None
                ),
                "abstention_claim_detected": is_abst,
                "unsupported_claim_risk": _classify_risk(
                    claim, known_ids, evidence_available, is_abst
                ),
            }
        )

    total = len(per_claim)

    def _rate(predicate):
        return round(sum(1 for c in per_claim if predicate(c)) / total, 4) if total else None

    return {
        "claims": per_claim,
        "total_claims": total,
        "cited_claim_rate": _rate(lambda c: c["claim_has_citation"]),
        "unknown_citation_rate": _rate(lambda c: not c["all_citations_known"]),
        "high_risk_claim_rate": _rate(lambda c: c["unsupported_claim_risk"] == "high"),
        "abstention_claim_rate": _rate(lambda c: c["abstention_claim_detected"]),
    }
