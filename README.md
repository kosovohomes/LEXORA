# LEXORA — Multicountry Legal Intelligence Platform

LEXORA is a proposed legal-data and legal-research platform. This repository is the **initial development scaffold**, not a production-ready legal database or legal-advice system.

## Current status

- FastAPI backend with health, country metadata, and **internal document-ingestion APIs** (Milestone 3.1)
- **Milestone 3.1.1 hardening**: fail-closed API-key authentication with admin/operator/reviewer roles on all ingestion endpoints; processing-failure observability fixed (error rows and statuses now persist); error messages sanitized (no filesystem paths); see `docs/audits/MILESTONE-3.1.1-SECURITY-AND-QA-AUDIT.md`
- PostgreSQL + pgvector development service
- SQLAlchemy models + Alembic migrations for jurisdictions, sources, legal documents, files, versions, extractions, normalizations, segments, jobs and errors
- Immutable object storage (local backend), PDF/HTML extraction, Arabic normalization, legal-structure segmentation
- Jordan source research register (`docs/sources/jordan-source-register.md`) — rights review pending; all connectors disabled
- Environment-variable configuration, legal-data policies, agent operating instructions

## Initial objective

Build a verified Jordanian legal corpus and a multilingual retrieval/API foundation, while keeping the architecture extensible to other jurisdictions (UAE, Kuwait, and beyond).

## Prerequisites

- Git
- Python 3.11+
- Docker Desktop / Docker Engine with Compose
- An AI coding agent such as OpenCode (optional)

## Start locally

1. Copy `.env.example` to `.env`.
2. **Configure authentication (required):** generate three long random tokens (admin / operator / reviewer) and set `LEXORA_API_KEYS` in `.env` as `key_id:role:token` entries. Without it the ingestion API returns 503 (fail-closed). PowerShell token generator:

   ```powershell
   -join ((48..57)+(97..122) | Get-Random -Count 40 | % {[char]$_})
   ```

3. Start PostgreSQL:

   ```bash
   docker compose up -d db
   ```

4. Create a virtual environment and install dependencies:

   ```bash
   python -m venv .venv
   # Windows PowerShell:
   .venv\Scripts\Activate.ps1
   # macOS/Linux:
   source .venv/bin/activate

   pip install -r backend/requirements.txt
   ```

5. Apply database migrations (from the repo root):

   ```bash
   alembic -c backend/alembic.ini upgrade head
   ```

6. Start the API (run from the repo root so `STORAGE_ROOT` resolves):

   ```bash
   uvicorn app.main:app --app-dir backend --reload
   ```

7. Open:
   - API health: http://127.0.0.1:8000/health
   - API docs: http://127.0.0.1:8000/docs
   - Countries: http://127.0.0.1:8000/v1/countries
   - Ingestion endpoints: `/v1/ingestion/documents` (see `/docs`; authentication required)

## Document ingestion (Milestone 3.1, hardened in 3.1.1)

Internal pipeline for registering legal documents and ingesting their original
files. No connector is enabled; nothing connects to any website; all content
must be provided by an operator. **All `/v1/ingestion` endpoints require
authentication** (`Authorization: Bearer <token>` or `X-API-Key`); roles:
`admin` (everything), `operator` (register + upload + read), `reviewer`
(read-only). Failed processing attempts are recorded in the database with
structured error codes; original files remain stored and retrievable even
when extraction fails.

1. Register a document (metadata + provenance):

   ```bash
   curl -X POST http://127.0.0.1:8000/v1/ingestion/documents \
     -H "Content-Type: application/json" \
     -H "Authorization: Bearer $OPERATOR_TOKEN" \
     -d '{"jurisdiction_id": "<uuid>", "source_id": "<uuid>", "document_type": "law", "title_en": "Test (synthetic)"}'
   ```

   Jurisdiction ids are seeded by migration 0001 (e.g. `JO-NATIONAL`); a
   matching `sources` row must exist (insert one via SQL for now — source
   administration arrives with a later milestone).

2. Upload the original file (multipart). The pipeline validates the content
   (sniffed, not declared), stores it immutably with a SHA-256 checksum,
   extracts text, creates the Arabic-normalized representation, and segments
   the legal structure:

   ```bash
   curl -X POST http://127.0.0.1:8000/v1/ingestion/documents/<doc-id>/files \
     -H "Authorization: Bearer $OPERATOR_TOKEN" \
     -F "file=@document.pdf" \
     -F "source_url=https://example.invalid/document.pdf"
   ```

3. Retrieve: metadata/status (`GET /v1/ingestion/documents/{id}`), extraction
   text (`GET /v1/ingestion/extractions/{id}`), normalized text
   (`GET /v1/ingestion/extractions/{id}/normalizations`), segments
   (`GET /v1/ingestion/extractions/{id}/segments`), and the exact original file
   (`GET /v1/ingestion/files/{file_id}`, checksum-verified).

Response discipline: every content-bearing response exposes
`verification_status` and `pipeline_status`. Automated processing never marks
content verified, authoritative, or legally in force.

## Storage configuration

- `STORAGE_BACKEND=local` (only backend implemented; S3-compatible later)
- `STORAGE_ROOT=data/storage` — originals are stored under
  `documents/<document-id>/<file-id>.<ext>` with sidecar metadata; originals are
  never overwritten or deleted through the API.
- `MAX_UPLOAD_SIZE_MB=100`

## Deploying to Vercel (development preview)

The API can be deployed to Vercel's Python runtime. The root `pyproject.toml`
declares `[tool.vercel] entrypoint = "main:app"`; the root `main.py` wrapper
places `backend/` on `sys.path` and exposes the FastAPI instance, and
`[project] dependencies` lists the runtime packages Vercel installs with
`uv`. The Python version is pinned to 3.12 via `.python-version`.

Required environment variables (set in the Vercel project settings):

| Variable | Value on Vercel | Notes |
| --- | --- | --- |
| `DATABASE_URL` | `postgresql+psycopg://<user>:<password>@<host>/<db>?sslmode=require` | Externally hosted PostgreSQL 16 (e.g. Neon, Supabase, Vercel Postgres). The scheme must be `postgresql+psycopg://` (SQLAlchemy 2 + psycopg 3). The default points to `localhost`, which does not exist on Vercel. |
| `STORAGE_ROOT` | `/tmp/lexora/storage` | Serverless filesystems are read-only except `/tmp`. |
| `APP_ENV` | `production` | Echoed by `/health`. |
| `MAX_UPLOAD_SIZE_MB` | `100` (optional) | Upload size cap. |

Note: hosted provider integrations (e.g. Vercel's Neon) inject plain
`postgresql://` URLs. `app.config` automatically upgrades that scheme to
`postgresql+psycopg://`, so either form works as `DATABASE_URL`.

Database migrations are NOT run during the Vercel build. Apply them once per
release from a machine that can reach the database:

```bash
DATABASE_URL="postgresql+psycopg://..." alembic -c backend/alembic.ini upgrade head
```

For Neon, run migrations with the **direct (non-pooling)** connection string;
the application can use the pooled one.

Honest limitations of this deployment model:

- `/tmp` is ephemeral and not shared between function instances: uploaded
  original files and extracted artifacts do NOT survive redeploys or cold
  starts. The immutable local storage backend is a development-grade
  implementation; durable deployment requires the planned S3-compatible
  storage backend.
- Ingestion runs synchronously inside the request. Large documents can hit
  the serverless function timeout; background processing (e.g. Celery/Redis)
  is proposed for Milestone 3.2.
- `/v1/ingestion` endpoints are internal pipeline APIs. Security hardening
  delivered on the `feature/milestone-3.1.1-hardening` branch adds fail-closed
  API-key authentication (`LEXORA_API_KEYS`, admin/operator/reviewer roles);
  merge it before exposing a public deployment.

## Tests and linting

```bash
# from the repo root
pytest backend/
ruff check backend/
```

Tests require PostgreSQL AND `LEXORA_API_KEYS` to be set (the API fails
closed otherwise). With Docker Compose running (`docker compose up -d db`)
set `DATABASE_URL` accordingly; in Docker-less CI containers
`backend/requirements-dev.txt` provides `pgserver` (embedded PostgreSQL, Linux/macOS).

On Windows PowerShell:

```powershell
$env:DATABASE_URL = "postgresql+psycopg://lexora:lexora_dev_only@localhost:5432/lexora"
$env:LEXORA_API_KEYS = "dev-admin:admin:<token1>,dev-operator:operator:<token2>,dev-reviewer:reviewer:<token3>"
pytest backend/
ruff check backend/
```

## Security

- Ingestion endpoints: API-key authentication with roles (`admin`,
  `operator`, `reviewer`); missing/empty `LEXORA_API_KEYS` closes the API
  (503). Secrets come from the environment only; tokens are never logged or
  echoed.
- Error responses never disclose filesystem paths or internal details;
  full exceptions appear in server logs only.
- Uploaded documents are untrusted input: parsed only, never executed.
- Development-stage authentication limitations and pre-production
  requirements are documented in
  `docs/audits/MILESTONE-3.1.1-SECURITY-AND-QA-AUDIT.md` (section 7).
- Source collection requires the rights gate in
  `docs/sources/jordan-source-register.md`; all connectors disabled.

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
