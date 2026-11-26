# LEXORA — Multicountry Legal Intelligence Platform

LEXORA is a proposed legal-data and legal-research platform. This repository is the **initial development scaffold**, not a production-ready legal database or legal-advice system.

## Initial objective

Build a verified Jordanian legal corpus and a multilingual retrieval/API foundation, while keeping the architecture extensible to other jurisdictions (UAE, Kuwait, and beyond).

## Current scaffold contents

- FastAPI backend with health and country endpoints
- PostgreSQL + pgvector development service
- Environment-variable configuration
- Initial project requirements and architecture documents
- Agent operating instructions and task breakdown
- Legal source provenance and validation policy

## Prerequisites

- Git
- Python 3.11+
- Docker Desktop / Docker Engine with Compose
- An AI coding agent such as OpenCode (optional)

## Start locally

1. Copy `.env.example` to `.env`.
2. Start PostgreSQL:

   ```bash
   docker compose up -d db
   ```

3. Create a virtual environment and install dependencies:

   ```bash
   python -m venv .venv
   # Windows PowerShell:
   .venv\Scripts\Activate.ps1
   # macOS/Linux:
   source .venv/bin/activate

   pip install -r backend/requirements.txt
   ```

4. Start the API:

   ```bash
   uvicorn app.main:app --app-dir backend --reload
   ```

5. Open:
   - API health: http://127.0.0.1:8000/health
   - API docs: http://127.0.0.1:8000/docs
   - Countries: http://127.0.0.1:8000/v1/countries

## Important

The initial country endpoint is configuration metadata only. No legal texts are bundled. Do not populate the system with unverified scraped content. Before collecting or redistributing material, check source terms, copyright/database rights, access restrictions, and jurisdiction-specific requirements.

## Development principles

1. Preserve the original source document and its provenance.
2. Never silently overwrite legal versions.
3. Distinguish publication date, commencement/effective date, and ingestion date.
4. Cite the precise source and article/paragraph for legal answers.
5. Abstain when retrieval evidence is insufficient or conflicting.
6. Treat each jurisdiction's legal hierarchy and source rules separately.
7. Require tests and review before merging agent-generated code.
