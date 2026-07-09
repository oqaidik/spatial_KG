"""Load the sample floor-plan graph into Neo4j.

Usage:
    python -m kg_builder.load_to_neo4j

Reads connection settings from environment variables (see .env.example):
NEO4J_URI, NEO4J_USERNAME, NEO4J_PASSWORD, NEO4J_DATABASE.
"""

import os

from dotenv import load_dotenv
from neo4j import GraphDatabase

from kg_builder.graph_schema import UNIQUE_ID_LABELS
from kg_builder.sample_data import get_sample_graph


def get_driver():
    load_dotenv()
    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    user = os.getenv("NEO4J_USERNAME", "neo4j")
    password = os.getenv("NEO4J_PASSWORD", "password12345")
    return GraphDatabase.driver(uri, auth=(user, password))


def create_constraints(session) -> None:
    for label in UNIQUE_ID_LABELS:
        session.run(
            f"CREATE CONSTRAINT IF NOT EXISTS "
            f"FOR (n:{label}) REQUIRE n.id IS UNIQUE"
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
    database = os.getenv("NEO4J_DATABASE", "neo4j")
    graph = get_sample_graph()
    driver = get_driver()
    try:
        with driver.session(database=database) as session:
            create_constraints(session)
            load_graph(session, graph)
        print(
            f"Loaded sample graph into Neo4j: "
            f"{len(graph['nodes'])} nodes, {len(graph['relationships'])} relationships."
        )
    finally:
        driver.close()

    # TODO (Phase 2): create vector index on DocumentChunk.embedding
    # TODO (Phase 2): ingest regulation text as DocumentChunk nodes with MENTIONS edges


if __name__ == "__main__":
    main()
