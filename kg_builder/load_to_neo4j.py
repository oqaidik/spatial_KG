"""Load floor-plan layouts into Neo4j (multi-layout since Phase 4A).

Usage:
    python -m kg_builder.load_to_neo4j                       # default layout
    python -m kg_builder.load_to_neo4j --layout <layout_id>
    python -m kg_builder.load_to_neo4j --all-layouts
    python -m kg_builder.load_to_neo4j --clear --all-layouts

--clear removes Building/Floor/Room/LayoutCandidate nodes (and their
relationships) before loading; shared Requirement/RegulationClause and
DocumentChunk nodes are preserved so vector ingestion survives.

Reads connection settings from environment variables (see .env.example):
NEO4J_URI, NEO4J_USERNAME, NEO4J_PASSWORD, NEO4J_DATABASE.
"""

import argparse
import os

from dotenv import load_dotenv
from neo4j import GraphDatabase

from kg_builder.graph_schema import UNIQUE_ID_LABELS
from kg_builder.layout_dataset import (
    DEFAULT_LAYOUT_ID,
    LAYOUTS,
    get_layout_graph,
    get_shared_graph,
)


def get_driver():
    load_dotenv()
    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    user = os.getenv("NEO4J_USERNAME", "neo4j")
    password = os.getenv("NEO4J_PASSWORD", "password12345")
    return GraphDatabase.driver(uri, auth=(user, password))


def create_constraints(session) -> None:
    for label in UNIQUE_ID_LABELS + ["LayoutCandidate"]:
        session.run(
            f"CREATE CONSTRAINT IF NOT EXISTS "
            f"FOR (n:{label}) REQUIRE n.id IS UNIQUE"
        )


def clear_layouts(session) -> None:
    session.run(
        "MATCH (n) WHERE n:Building OR n:Floor OR n:Room OR n:LayoutCandidate "
        "OR n:Violation "
        "DETACH DELETE n"
    )


def load_graph(session, graph: dict) -> None:
    for label, props in graph["nodes"]:
        session.run(
            f"MERGE (n:{label} {{id: $id}}) SET n += $props",
            id=props["id"],
            props={k: v for k, v in props.items() if v is not None},
        )
    for rel_type, from_label, from_id, to_label, to_id in graph["relationships"]:
        session.run(
            f"MATCH (a:{from_label} {{id: $from_id}}), (b:{to_label} {{id: $to_id}}) "
            f"MERGE (a)-[:{rel_type}]->(b)",
            from_id=from_id,
            to_id=to_id,
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--layout", help="Load one layout by id.")
    parser.add_argument("--all-layouts", action="store_true",
                        help="Load every layout in the dataset.")
    parser.add_argument("--clear", action="store_true",
                        help="Remove existing layout nodes before loading.")
    args = parser.parse_args()

    if args.layout and args.layout not in LAYOUTS:
        parser.error(
            f"Unknown layout '{args.layout}'. Available: {', '.join(LAYOUTS)}"
        )
    layout_ids = (
        list(LAYOUTS) if args.all_layouts
        else [args.layout or DEFAULT_LAYOUT_ID]
    )

    database = os.getenv("NEO4J_DATABASE", "neo4j")
    driver = get_driver()
    total_nodes = total_rels = 0
    try:
        with driver.session(database=database) as session:
            create_constraints(session)
            if args.clear:
                clear_layouts(session)
                print("Cleared existing layout nodes.")
            shared = get_shared_graph()
            load_graph(session, shared)
            for layout_id in layout_ids:
                graph = get_layout_graph(layout_id)
                load_graph(session, graph)
                total_nodes += len(graph["nodes"])
                total_rels += len(graph["relationships"])
                print(f"Loaded {layout_id}: {len(graph['nodes'])} nodes, "
                      f"{len(graph['relationships'])} relationships.")
        print(
            f"Done: {len(layout_ids)} layout(s), {total_nodes} layout nodes, "
            f"{total_rels} relationships (+ {len(shared['nodes'])} shared nodes)."
        )
    finally:
        driver.close()


if __name__ == "__main__":
    main()
