"""Ingest regulation clauses as DocumentChunk nodes with embeddings (Phase 2B).

Usage:
    python -m kg_builder.document_ingestion

Reads data/raw/regulation_clauses/sample_building_requirements.md, splits it
into one chunk per clause section, embeds each chunk, creates DocumentChunk
nodes in Neo4j, links them to existing Requirement nodes via MENTIONS using
deterministic keyword mapping, and creates a vector index on
DocumentChunk.embedding.

TODO (Phase 2C+): LLM-based requirement extraction from clause text instead
of keyword mapping; MENTIONS edges to Room/Building entities; multi-document
corpora with per-source provenance.
"""

import os
import re
from pathlib import Path

from dotenv import load_dotenv
from neo4j import GraphDatabase

from retrieval.embedding_utils import EMBEDDING_DIM, embed_texts

CORPUS_PATH = (
    Path(__file__).resolve().parent.parent
    / "data" / "raw" / "regulation_clauses" / "sample_building_requirements.md"
)
SOURCE_NAME = "sample_building_requirements.md"
VECTOR_INDEX_NAME = "document_chunk_embedding"

# Deterministic keyword -> Requirement.id mapping (Requirements loaded by
# kg_builder/load_to_neo4j.py). Keys are matched against lowercased chunk text.
# Phase 4B-0 audit: the multi-layout requirements (REQ_WETROOM, REQ_PRIVACY,
# REQ_DOOR_WIDTH) added in Phase 4A were absent here, so their regulation
# chunks never linked via MENTIONS — silently degrading hybrid retrieval for
# those violation types. Also broadened REQ1-3 coverage (daylight, storage,
# accessibility, kitchen adjacency wording variants).
REQUIREMENT_KEYWORDS = {
    "REQ1": ["sleeping", "bedroom area", "minimum floor area of 9"],
    "REQ2": ["kitchen", "adjacent to, or openly connected with, the living",
             "kitchen adjacency"],
    "REQ3": ["passage room", "crossing a bedroom"],
    "REQ_WETROOM": ["wet room", "wet-room", "plumbing", "service shaft",
                     "grouped horizontally"],
    "REQ_PRIVACY": ["privacy", "passage room", "separated from the entrance",
                     "circulation space"],
    "REQ_DOOR_WIDTH": ["door", "clear opening width", "accessibility"],
}

# Section-title keyword -> category tag for chunk metadata.
CATEGORY_KEYWORDS = [
    ("area", "space_dimensions"),
    ("adjacency", "adjacency"),
    ("plumbing", "services"),
    ("daylight", "daylight"),
    ("entrance", "circulation"),
    ("privacy", "privacy"),
    ("door", "accessibility"),
    ("storage", "storage"),
    ("circulation", "accessibility"),
    ("wet-room", "services"),
]


def parse_clauses(markdown_text: str) -> list[dict]:
    """Split the corpus into one chunk per '## <section> <title>' clause."""
    chunks = []
    sections = re.split(r"^## ", markdown_text, flags=re.MULTILINE)[1:]
    for i, section in enumerate(sections, start=1):
        title_line, _, body = section.partition("\n")
        section_id = title_line.split()[0]
        title = title_line[len(section_id):].strip()
        text = f"{title_line.strip()}. {' '.join(body.split())}"
        lowered_title = title.lower()
        category = next(
            (cat for kw, cat in CATEGORY_KEYWORDS if kw in lowered_title), "general"
        )
        chunks.append(
            {
                "chunk_id": f"CHUNK_{i:02d}",
                "source": SOURCE_NAME,
                "section": section_id,
                "title": title,
                "text": text,
                "category": category,
            }
        )
    return chunks


def map_requirements(chunk_text: str) -> list[str]:
    """Return Requirement ids mentioned by a chunk (keyword-based)."""
    lowered = chunk_text.lower()
    return [
        req_id
        for req_id, keywords in REQUIREMENT_KEYWORDS.items()
        if any(kw in lowered for kw in keywords)
    ]


def get_driver():
    load_dotenv()
    return GraphDatabase.driver(
        os.getenv("NEO4J_URI", "bolt://localhost:7687"),
        auth=(
            os.getenv("NEO4J_USERNAME", "neo4j"),
            os.getenv("NEO4J_PASSWORD", "password12345"),
        ),
    )


def create_vector_index(session) -> bool:
    """Create the vector index on DocumentChunk.embedding (Neo4j >= 5.13).

    Returns True on success, False (with a warning) on older servers.
    """
    try:
        session.run(
            f"""
            CREATE VECTOR INDEX {VECTOR_INDEX_NAME} IF NOT EXISTS
            FOR (c:DocumentChunk) ON (c.embedding)
            OPTIONS {{indexConfig: {{
                `vector.dimensions`: {EMBEDDING_DIM},
                `vector.similarity_function`: 'cosine'
            }}}}
            """
        )
        return True
    except Exception as exc:
        print(
            f"WARNING: could not create vector index ({type(exc).__name__}: {exc}). "
            "Neo4j >= 5.13 is required for vector indexes; vector_rag.py will "
            "fall back to client-side similarity."
        )
        return False


def ingest(session, chunks: list[dict]) -> int:
    embeddings = embed_texts([c["text"] for c in chunks])
    mentions_count = 0
    for chunk, embedding in zip(chunks, embeddings):
        session.run(
            """
            MERGE (c:DocumentChunk {id: $chunk_id})
            SET c.source = $source, c.section = $section, c.title = $title,
                c.text = $text, c.category = $category, c.embedding = $embedding
            """,
            chunk_id=chunk["chunk_id"],
            source=chunk["source"],
            section=chunk["section"],
            title=chunk["title"],
            text=chunk["text"],
            category=chunk["category"],
            embedding=embedding,
        )
        for req_id in map_requirements(chunk["text"]):
            result = session.run(
                """
                MATCH (c:DocumentChunk {id: $chunk_id}), (r:Requirement {id: $req_id})
                MERGE (c)-[:MENTIONS]->(r)
                RETURN count(*) AS n
                """,
                chunk_id=chunk["chunk_id"],
                req_id=req_id,
            )
            mentions_count += result.single()["n"]
    return mentions_count


def main() -> None:
    markdown_text = CORPUS_PATH.read_text(encoding="utf-8")
    chunks = parse_clauses(markdown_text)
    print(f"Parsed {len(chunks)} clause chunks from {SOURCE_NAME}.")

    database = os.getenv("NEO4J_DATABASE", "neo4j")
    driver = get_driver()
    try:
        with driver.session(database=database) as session:
            session.run(
                "CREATE CONSTRAINT IF NOT EXISTS "
                "FOR (c:DocumentChunk) REQUIRE c.id IS UNIQUE"
            )
            index_ok = create_vector_index(session)
            mentions = ingest(session, chunks)
        print(
            f"Ingested {len(chunks)} DocumentChunk nodes "
            f"({EMBEDDING_DIM}-dim embeddings), {mentions} MENTIONS relationships."
        )
        print(f"Vector index '{VECTOR_INDEX_NAME}': {'created' if index_ok else 'NOT created'}.")
    finally:
        driver.close()


if __name__ == "__main__":
    main()
