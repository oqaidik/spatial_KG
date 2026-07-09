# cloud

Phase 5: deployment artifacts.

- `Dockerfile` — containerizes the FastAPI backend (build from repo root: `docker build -f cloud/Dockerfile .`).
- Planned: GCP deployment via Cloud Run, Neo4j Aura (or GCE-hosted Neo4j), Secret Manager for credentials, CI/CD.
