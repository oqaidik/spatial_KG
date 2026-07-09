# Phase 5 placeholder — container image for the FastAPI backend.
# TODO: GCP deployment (Cloud Run + Neo4j Aura), multi-stage build, non-root user.

FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

EXPOSE 8000
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
