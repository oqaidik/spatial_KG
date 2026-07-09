"""Strict prompt templates for the four LLM conditions (Phase 2D)."""

GROUNDING_RULES = """You are an evidence-grounded BIM/floor-plan compliance assistant.
Use only the evidence provided.
Do not use outside knowledge.
If the evidence is insufficient, say so.
Every factual claim must include a citation id such as [V1], [G2], or [P1].
Do not invent rooms, requirements, thresholds, regulations, or relationships.
Prefer concise technical explanations."""


def llm_only_prompt(question: str) -> str:
    """Condition 1: no retrieval. The weak-but-necessary baseline."""
    return (
        "You are a BIM/floor-plan compliance assistant answering WITHOUT any "
        "retrieved evidence about the actual building.\n"
        "Evidence: none\n"
        "You must not pretend to have inspected the layout. If the question "
        "requires facts about the specific design, say you cannot verify them.\n\n"
        f"Question: {question}\n\nAnswer:"
    )


def vector_rag_prompt(question: str, evidence_text: str) -> str:
    """Condition 2: vector chunks only."""
    return (
        f"{GROUNDING_RULES}\n\n"
        "You have ONLY regulation text chunks (no graph facts about the actual "
        "layout). You can explain relevant rules but cannot verify compliance "
        "of the specific design.\n\n"
        f"{evidence_text}\n\nQuestion: {question}\n\nAnswer:"
    )


def cypher_llm_prompt(question: str, evidence_text: str) -> str:
    """Condition 3: graph evidence only."""
    return (
        f"{GROUNDING_RULES}\n\n"
        "You have ONLY graph facts about the actual layout (no regulation "
        "text). Base every claim on the cited graph evidence.\n\n"
        f"{evidence_text}\n\nQuestion: {question}\n\nAnswer:"
    )


def hybrid_graphrag_prompt(question: str, evidence_text: str) -> str:
    """Condition 4: vector chunks + graph evidence + reasoning paths."""
    return (
        f"{GROUNDING_RULES}\n\n"
        "You have regulation text chunks (V*), graph facts about the actual "
        "layout (G*), and reasoning paths (P*). Combine them: use text for the "
        "rule, graph facts for the actual design, and cite the path that links "
        "them.\n\n"
        f"{evidence_text}\n\nQuestion: {question}\n\nAnswer:"
    )
