"""Lightweight automatic faithfulness checks for generated answers (Phase 2D).

First automatic evaluation layer for RQ4 — deliberately simple:
- does the answer contain citation markers ([V1], [G2], [P1])?
- do all cited ids exist in the citation map?
- LLM-only answers must not pretend to cite evidence;
- answers with available evidence but no citations are flagged.

TODO (Phase 3): claim-level faithfulness — split the answer into claims and
verify each against the cited evidence (LLM-as-judge + human validation).
"""

import re

CITATION_RE = re.compile(r"\[([VGP]\d+)\]")


def check_faithfulness(answer: str, citations: dict, method: str) -> dict:
    cited_ids = CITATION_RE.findall(answer or "")
    known_ids = set(citations or {})
    unknown_ids = sorted(set(cited_ids) - known_ids)

    notes = []
    unsupported = False

    if method == "llm_only":
        if cited_ids:
            unsupported = True
            notes.append(
                "LLM-only answer cites evidence ids but no evidence was provided."
            )
    else:
        if unknown_ids:
            unsupported = True
            notes.append(f"Answer cites unknown evidence ids: {unknown_ids}.")
        if known_ids and not cited_ids:
            unsupported = True
            notes.append(
                "Retrieval evidence was available but the answer cites nothing."
            )

    return {
        "has_citations": bool(cited_ids),
        "cited_ids": sorted(set(cited_ids)),
        "unknown_ids": unknown_ids,
        "unsupported_claims_detected": unsupported,
        "notes": notes,
    }
