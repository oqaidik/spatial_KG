"""Claim-faithfulness edge cases (Phase 4B-0).

These heuristics are deterministic surface checks (citation bookkeeping,
entity-term detection) — they cannot verify semantic support. The tests
pin down exactly what they DO and DON'T catch so that limitation stays
explicit rather than being rediscovered later.
"""

from evaluation.claim_faithfulness import score_claims


def test_valid_citation_but_irrelevant_evidence_is_not_flagged():
    """A citation that exists in the citation map is scored 'low risk' even
    if the cited evidence doesn't actually support the claim — this
    heuristic checks bookkeeping, not semantic support."""
    citations = {"G1": {"node_label": "Room", "id": "R1"}}
    answer = "The bathroom door width is 0.9 m [G1]."
    result = score_claims(answer, citations)
    assert result["claims"][0]["all_citations_known"] is True
    assert result["claims"][0]["unsupported_claim_risk"] == "low"


def test_invented_property_with_valid_citation_id_not_flagged():
    """A fabricated numeric property, cited with a real (but unrelated) id,
    is not caught — known limitation of surface-level citation checking."""
    citations = {"G1": {"node_label": "Room", "id": "R4"}}
    answer = "The bedroom has an acoustic rating of 55 dB [G1]."
    result = score_claims(answer, citations)
    assert result["claims"][0]["claim_has_citation"] is True
    assert result["claims"][0]["all_citations_known"] is True


def test_unknown_citation_id_is_flagged_high_risk():
    citations = {"G1": {"node_label": "Room", "id": "R1"}}
    answer = "The bedroom violates the area requirement [G9]."
    result = score_claims(answer, citations)
    claim = result["claims"][0]
    assert claim["all_citations_known"] is False
    assert claim["unsupported_claim_risk"] == "high"
    assert result["unknown_citation_rate"] == 1.0


def test_uncited_numeric_domain_claim_with_evidence_available_is_high_risk():
    citations = {"G1": {"node_label": "Room", "id": "R4"}}
    answer = "The bedroom is 7.5 square metres, below the requirement."
    result = score_claims(answer, citations)
    claim = result["claims"][0]
    assert claim["claim_has_citation"] is False
    assert claim["unsupported_claim_risk"] == "high"


def test_abstention_claim_is_low_risk_even_uncited():
    result = score_claims(
        "The available evidence is insufficient to answer this question.", {}
    )
    claim = result["claims"][0]
    assert claim["abstention_claim_detected"] is True
    assert claim["unsupported_claim_risk"] == "low"


def test_no_claims_returns_none_rates():
    result = score_claims("", {})
    assert result["total_claims"] == 0
    assert result["cited_claim_rate"] is None
