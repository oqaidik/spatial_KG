"""Central settings, read from environment variables with safe defaults.

Thresholds govern the hybrid GraphRAG confidence scoring and calibrated
abstention (Phase 3B). Values in [0, 1].
"""

import os

from dotenv import load_dotenv

load_dotenv()


def _float_env(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except ValueError:
        return default


def _bool_env(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


# Overall confidence >= this -> decision "answer"
HYBRID_CONFIDENCE_THRESHOLD = _float_env("HYBRID_CONFIDENCE_THRESHOLD", 0.60)

# Overall confidence >= this (but < answer threshold) -> "partial_answer"
HYBRID_PARTIAL_THRESHOLD = _float_env("HYBRID_PARTIAL_THRESHOLD", 0.35)

# A vector chunk with similarity >= this counts as semantically relevant
VECTOR_SCORE_THRESHOLD = _float_env("VECTOR_SCORE_THRESHOLD", 0.70)

# Master switch for calibrated abstention in hybrid GraphRAG
ENABLE_HYBRID_ABSTENTION = _bool_env("ENABLE_HYBRID_ABSTENTION", True)
