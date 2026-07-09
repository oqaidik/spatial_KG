"""Export layout graphs from Neo4j into GNN-ready datasets (Phase 4 — placeholder).

TODO:
- Query LayoutCandidate subgraphs from Neo4j
- Convert to networkx / PyTorch Geometric Data objects
- Node features: room type (one-hot), area; edge features: relation type
- Labels: layout validity (valid / invalid)
Heavy GNN dependencies (torch, torch-geometric) are intentionally NOT
in requirements.txt yet.
"""


def build_dataset(output_dir: str) -> None:
    raise NotImplementedError("GNN dataset export is planned for Phase 4.")
