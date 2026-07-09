"""Evidence-grounded LLM answer generation for the four conditions (Phase 2D).

Each function retrieves (except LLM-only), formats evidence with citation
ids, generates an answer through the configured provider (mock by default),
and runs lightweight automatic faithfulness checks.

TODO (Phase 3): score generated answers against gold answers/evidence;
TODO (Phase 4): GNN-based evidence reranking before generation.
"""

from evaluation.faithfulness_checks import check_faithfulness
from llm.evidence_formatter import (
    format_graph_evidence,
    format_hybrid_evidence,
    format_vector_chunks,
)
from llm.prompt_templates import (
    cypher_llm_prompt,
    hybrid_abstention_prompt,
    hybrid_graphrag_prompt,
    llm_only_prompt,
    vector_rag_prompt,
)
from llm.providers import get_llm_provider


def _package(question, method, answer, retrieval_context, citations, provider,
             limitations) -> dict:
    return {
        "question": question,
        "method": method,
        "generated_answer": answer,
        "retrieval_context": retrieval_context,
        "citations": citations,
        "provider": provider.name,
        "faithfulness_checks": check_faithfulness(
            answer, citations, method=method
        ),
        "limitations": limitations,
    }


def answer_llm_only(question: str) -> dict:
    """Condition 1: no retrieval at all."""
    provider = get_llm_provider()
    answer = provider.generate(llm_only_prompt(question))
    return _package(
        question, "llm_only", answer,
        retrieval_context=None, citations={}, provider=provider,
        limitations=[
            "No retrieval: the model cannot know the actual layout.",
            "Any specific claim about the design would be a hallucination.",
        ],
    )


def answer_with_vector_llm(question: str, top_k: int = 3) -> dict:
    """Condition 2: vector-only RAG + LLM."""
    from retrieval.vector_rag import retrieve_relevant_chunks

    provider = get_llm_provider()
    chunks = retrieve_relevant_chunks(question, top_k=top_k)
    evidence_text, citations = format_vector_chunks(chunks)
    answer = provider.generate(
        vector_rag_prompt(question, evidence_text or "Evidence: none")
    )
    return _package(
        question, "vector_rag_llm", answer,
        retrieval_context={"chunks": chunks}, citations=citations,
        provider=provider,
        limitations=[
            "Evidence is regulation text only; instance facts are unavailable.",
            "The model can explain rules but cannot verify the layout.",
        ],
    )


def answer_with_cypher_llm(question: str, layout_id: str | None = None) -> dict:
    """Condition 3: Cypher-only retrieval + LLM (layout-aware since 4A)."""
    from retrieval.cypher_retrieval import answer_sample_question

    provider = get_llm_provider()
    retrieval = answer_sample_question(question, layout_id=layout_id)
    evidence_text, citations = format_graph_evidence(
        retrieval.get("evidence", [])
    )
    answer = provider.generate(
        cypher_llm_prompt(question, evidence_text or "Evidence: none")
    )
    return _package(
        question, "cypher_llm", answer,
        retrieval_context=retrieval, citations=citations, provider=provider,
        limitations=[
            "Evidence is graph facts only; regulation text is unavailable.",
            "Keyword-routed retrieval limits question coverage.",
        ],
    )


def answer_with_hybrid_llm(question: str, top_k: int = 3,
                           layout_id: str | None = None) -> dict:
    """Condition 4: hybrid GraphRAG + LLM — the proposed method."""
    from retrieval.hybrid_graphrag import answer_with_hybrid_graphrag

    provider = get_llm_provider()
    retrieval = answer_with_hybrid_graphrag(question, top_k=top_k,
                                            layout_id=layout_id)
    evidence_text, citations = format_hybrid_evidence(retrieval)

    # Calibrated abstention (Phase 3B): when retrieval abstained, the LLM
    # must not attempt an answer — it explains the insufficiency instead.
    if retrieval.get("answer_type") == "insufficient_evidence":
        confidence = retrieval.get("retrieval_confidence", {})
        answer = provider.generate(
            hybrid_abstention_prompt(
                question, evidence_text, confidence.get("score", 0.0)
            )
        )
        result = _package(
            question, "hybrid_graphrag_llm", answer,
            retrieval_context=retrieval, citations=citations,
            provider=provider,
            limitations=[
                "Retrieval abstained (confidence below threshold); the LLM "
                "was instructed not to answer.",
                "Weak vector chunks are cited only as what was retrieved.",
            ],
        )
        result["abstained"] = True
        return result

    answer = provider.generate(hybrid_graphrag_prompt(question, evidence_text))
    result = _package(
        question, "hybrid_graphrag_llm", answer,
        retrieval_context=retrieval, citations=citations, provider=provider,
        limitations=[
            "Answer quality depends on retrieval coverage (keyword anchoring).",
            "Mock provider by default; real-LLM results pending (Phase 3).",
        ],
    )
    result["abstained"] = False
    return result
