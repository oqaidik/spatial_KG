"""Format retrieval outputs into compact, citable evidence blocks (Phase 2D).

Every evidence item gets a stable citation id:
  V1, V2, ... vector chunks
  G1, G2, ... graph nodes
  P1, P2, ... reasoning paths

Returns both the formatted evidence text (for the prompt) and a structured
citation map (for faithfulness checking).
"""


def _format_properties(props: dict) -> str:
    return ", ".join(f"{k}={v}" for k, v in props.items())


def format_vector_chunks(chunks: list[dict]) -> tuple[str, dict]:
    blocks, citations = [], {}
    for i, chunk in enumerate(chunks, start=1):
        cid = f"V{i}"
        citations[cid] = {
            "type": "vector_chunk",
            "chunk_id": chunk.get("chunk_id"),
            "section": chunk.get("section"),
            "score": chunk.get("score"),
        }
        blocks.append(
            f"[Vector Evidence {cid}]\n"
            f"section: {chunk.get('section')}\n"
            f"text: {chunk.get('text')}"
        )
    return "\n\n".join(blocks), citations


def format_graph_evidence(evidence: list[dict]) -> tuple[str, dict]:
    blocks, citations = [], {}
    for i, node in enumerate(evidence, start=1):
        cid = f"G{i}"
        citations[cid] = {
            "type": "graph_node",
            "node_label": node["node_label"],
            "id": node["id"],
        }
        blocks.append(
            f"[Graph Evidence {cid}]\n"
            f"label: {node['node_label']}\n"
            f"id: {node['id']}\n"
            f"properties: {_format_properties(node['properties'])}"
        )
    return "\n\n".join(blocks), citations


def format_reasoning_paths(paths: list[dict]) -> tuple[str, dict]:
    blocks, citations = [], {}
    for i, path in enumerate(paths, start=1):
        cid = f"P{i}"
        citations[cid] = {"type": "reasoning_path", "path": path["path"]}
        blocks.append(
            f"[Reasoning Path {cid}]\n" + " -> ".join(path["path"])
        )
    return "\n\n".join(blocks), citations


def format_hybrid_evidence(hybrid_result: dict) -> tuple[str, dict]:
    """Format a hybrid GraphRAG result (Phase 2C output) into one evidence
    block, returning (evidence_text, citation_map)."""
    vector_text, vector_map = format_vector_chunks(
        hybrid_result.get("vector_context", [])
    )
    graph_text, graph_map = format_graph_evidence(
        hybrid_result.get("graph_evidence", [])
    )
    path_text, path_map = format_reasoning_paths(
        hybrid_result.get("reasoning_paths", [])
    )
    text = "\n\n".join(t for t in (vector_text, graph_text, path_text) if t)
    return text or "Evidence: none", {**vector_map, **graph_map, **path_map}
