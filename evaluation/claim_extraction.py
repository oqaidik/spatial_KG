"""Lightweight deterministic claim extraction (Phase 3C).

Splits a generated answer into atomic-ish claims at sentence boundaries,
preserving citation markers. Deliberately simple — a first step toward
claim-level faithfulness, not a semantic claim decomposer.
"""

import re

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
_CITATION_RE = re.compile(r"\[([VGP]\d+)\]")


def extract_claims(answer: str) -> list[dict]:
    """Split an answer into claims with ids and their citation markers."""
    claims = []
    for i, sentence in enumerate(
        (s.strip() for s in _SENTENCE_SPLIT_RE.split(answer or "")), start=1
    ):
        if not sentence:
            continue
        claims.append(
            {
                "claim_id": f"C{len(claims) + 1}",
                "text": sentence,
                "citations": sorted(set(_CITATION_RE.findall(sentence))),
            }
        )
    return claims
