"""Registry mapping method names to callables (Phase 3A).

Every method is a callable `question: str -> result: dict`, so the unified
runner can iterate methods without per-method scripts. Retrieval-only
results carry `answer`; LLM results carry `generated_answer` — use
`answer_of()` to read either.
"""


def run_cypher_method(question: str) -> dict:
    from retrieval.cypher_retrieval import answer_sample_question

    return answer_sample_question(question)


def run_vector_method(question: str) -> dict:
    from retrieval.vector_rag import answer_with_vector_context

    return answer_with_vector_context(question, top_k=3)


def run_hybrid_method(question: str) -> dict:
    from retrieval.hybrid_graphrag import answer_with_hybrid_graphrag

    return answer_with_hybrid_graphrag(question, top_k=3)


def run_llm_only(question: str) -> dict:
    from llm.answer_generation import answer_llm_only

    return answer_llm_only(question)


def run_vector_llm(question: str) -> dict:
    from llm.answer_generation import answer_with_vector_llm

    return answer_with_vector_llm(question, top_k=3)


def run_cypher_llm(question: str) -> dict:
    from llm.answer_generation import answer_with_cypher_llm

    return answer_with_cypher_llm(question)


def run_hybrid_llm(question: str) -> dict:
    from llm.answer_generation import answer_with_hybrid_llm

    return answer_with_hybrid_llm(question, top_k=3)


METHODS = {
    "cypher_only_retrieval": run_cypher_method,
    "vector_only_retrieval": run_vector_method,
    "hybrid_graphrag_retrieval": run_hybrid_method,
    "llm_only": run_llm_only,
    "vector_rag_llm": run_vector_llm,
    "cypher_llm": run_cypher_llm,
    "hybrid_graphrag_llm": run_hybrid_llm,
}

# Methods whose results include retrieval evidence to score.
RETRIEVAL_METHODS = {
    "cypher_only_retrieval",
    "vector_only_retrieval",
    "hybrid_graphrag_retrieval",
    "vector_rag_llm",
    "cypher_llm",
    "hybrid_graphrag_llm",
}

# Methods that generate an answer via the LLM layer (have citations map).
LLM_METHODS = {"llm_only", "vector_rag_llm", "cypher_llm", "hybrid_graphrag_llm"}


def answer_of(result: dict) -> str:
    return result.get("generated_answer") or result.get("answer") or ""
