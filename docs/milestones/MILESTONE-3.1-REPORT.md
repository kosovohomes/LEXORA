# Milestone 3.1 Report — Legal Document Ingestion Foundation

Branch: `feature/milestone-3.1-ingestion-foundation`
Verified on: Python 3.12, PostgreSQL 16.2 (embedded pgserver), Linux sandbox.

## 1. Files created

- `pyproject.toml` — Ruff + pytest/coverage configuration
- `backend/requirements-dev.txt` — dev/CI tooling (ruff, pytest-cov, pgserver for Docker-less CI)
- `backend/app/domain/enums.py` — closed vocabularies for all legal-data statuses + error codes
- `backend/app/db/base.py`, `backend/app/db/engine.py` — declarative base (naming conventions), engine/session/`get_db`
- `backend/app/models/reference.py` — Jurisdiction, Source (rights gate fields)
- `backend/app/models/document.py` — LegalDocument, DocumentFile, DocumentVersion, DocumentExtraction, DocumentNormalization, DocumentSegment
- `backend/app/models/processing.py` — DocumentProcessingJob, DocumentProcessingError
- `backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/script.py.mako`
- `backend/alembic/versions/0001_base_reference.py`, `backend/alembic/versions/0002_document_ingestion.py`
- `backend/app/storage/base.py` (immutable ObjectStorage contract), `backend/app/storage/local.py` (atomic, checksum-verified)
- `backend/app/ingestion/extraction/base.py` (interface + sniffer), `pdf_provider.py`, `html_provider.py`, `ocr.py` (adapter + stub), `selector.py`
- `backend/app/ingestion/normalization/arabic.py` (profile arabic_search_v1)
- `backend/app/ingestion/segmentation/segmenter.py`
- `backend/app/ingestion/pipeline.py` (orchestrator, jobs, errors)
- `backend/app/schemas/ingestion.py`
- `backend/app/api/deps.py`, `backend/app/api/routes/ingestion.py`
- `backend/scripts/verify_migration.py` (one-shot migration verification)
- `backend/scripts/shorten_fk_names.py` (constraint-name fix utility)
- `backend/tests/conftest.py`, `tests/synthetic/make_docs.py`, plus test modules:
  `test_storage.py`, `test_sniffing.py`, `test_extraction.py`, `test_arabic_normalization.py`,
  `test_segmentation.py`, `test_pipeline.py`, `test_db_relationships.py`,
  `test_api_ingestion.py`, `test_migrations.py`
- `docs/ingestion/MILESTONE-3.1-DESIGN.md`, `docs/milestones/MILESTONE-3.1-REPORT.md`

## 2. Files modified

- `backend/requirements.txt` (SQLAlchemy, Alembic, PyMuPDF, BeautifulSoup4, python-multipart)
- `backend/app/config.py` (storage settings), `backend/app/main.py` (router + version)
- `backend/tests/test_api.py` (kept; original assertions unchanged)
- `README.md`, `docs/DEVELOPMENT_ROADMAP.md`, `docs/AGENT_TASKS.md`
- `.env.example`, `.gitignore`

## 3. Database tables and migrations

Migration chain (fresh; nothing previously applied was modified):
- `0001_base_reference`: `jurisdictions`, `sources` (+ configuration seed of 7 jurisdiction scope identifiers; no legal content) — rights gate defaults closed.
- `0002_document_ingestion`: `legal_documents`, `document_files`, `document_versions`, `document_extractions`, `document_normalizations`, `document_segments`, `document_processing_jobs`, `document_processing_errors`; FKs RESTRICT, CHECK constraints, partial unique index for one-current-version, JSONB columns, indexes for status/number/year/checksum lookups.

## 4. API endpoints implemented (prefix `/v1/ingestion`)

- `POST /documents` — register metadata (provenance mandatory)
- `POST /documents/{id}/files` — upload original + run pipeline
- `GET /documents` — list (filters: pipeline_status, jurisdiction_id)
- `GET /documents/{id}` — metadata, files, jobs, errors
- `GET /documents/{id}/extractions` — extraction metadata
- `GET /extractions/{id}` — exact extracted text (+sha256)
- `GET /extractions/{id}/normalizations` — normalized representations + counts
- `GET /extractions/{id}/segments` — structural segments (filters)
- `GET /files/{file_id}` — exact original bytes (checksum-verified, `X-Checksum-SHA256`)

## 5. Extraction capabilities implemented

- Text PDF via PyMuPDF: page boundaries with global char offsets, Arabic/English Unicode, scanned detection (low-text ratio → `requires_ocr`), extraction confidence, per-page warnings.
- HTML via BeautifulSoup: script/style/iframe stripping (never executed), charset detection (BOM → meta → UTF-8 → windows-1256), frames/images warnings, exact Arabic preservation.
- Content sniffing (no libmagic — Windows-safe); declared MIME never trusted.
- OCR: adapter interface + explicit unavailable stub; scanned docs preserved and flagged, never textually fabricated.

## 6. Arabic-handling capabilities implemented

- Original Unicode preserved exactly in `text_original` (diacritics, tatweel, Arabic-Indic digits).
- Separate lossy normalization (`arabic_search_v1`): NFKC, tatweel/diacritics removal, alef unification, alef maksura/taa marbuta folding, Arabic-Indic+Persian digit mapping, Latin case folding, whitespace collapse; Arabic punctuation preserved in v1; per-step counts + normalized sha256 stored.
- Line-anchored Arabic legal segmentation: المادة (numeric + ordinal words incl. مكرر), الباب/القسم/الفصل, Arabic-Indic numerals; cross-reference lines never split; review flags on uncertain captures.
- windows-1256 legacy Arabic HTML supported.

## 7. Tests executed and exact results

- `python3 -m pytest tests/` → **118 passed, 0 failed, 0 errors** (4 deprecation warnings from third-party libs, none from LEXORA code).
- `python3 scripts/verify_migration.py` → upgrade head → schema inspected (10 app tables + alembic_version) → seeds verified → downgrade base → no tables left → upgrade head → **MIGRATION VERIFICATION PASSED**.
- `python3 -m ruff check backend/` → **All checks passed!**
- Tests run against real PostgreSQL 16.2 (embedded pgserver); migration test uses a scratch database with forced drop/recreate.

## 8. Known limitations

1. Synchronous in-request processing (Celery integration deferred to automation milestone).
2. No OCR engine bundled — scanned documents gated as `requires_ocr`.
3. Segmentation is heuristic (confidence + needs_review flags); not a legal interpretation.
4. No authentication/RBAC on ingestion endpoints yet — development-only; must precede any shared deployment.
5. Only local storage backend implemented (S3 interface ready).
6. Compound Arabic ordinals beyond the mapped table are captured as-printed with low confidence (flagged).
7. Crash mid-processing can orphan a stored object (immutable, unreachable); reconciliation sweep future work.

## 9. Security and legal-data risks

- Document content is treated as untrusted input: parsing only, scripts/objects stripped, nothing from documents is executed or followed (covered by tests).
- No scraping/connectors anywhere in this milestone; `sources` rights gate defaults closed (`not_reviewed`, `is_connection_approved=false`).
- Legal status is never set by the pipeline; verification vocabulary matches policy; responses always expose verification state.
- Storage path traversal and overwrite are structurally blocked (tested).
- Risks to manage next: endpoint authentication before shared deployment; PDF parser CVE surface (keep PyMuPDF updated); orphan-object reconciliation; backup strategy for `data/storage` alongside DB.

## 10. Running and testing on Windows 11

```powershell
# prerequisites: Git, Python 3.11+, Docker Desktop
copy .env.example .env
docker compose up -d db
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
alembic -c backend/alembic.ini upgrade head
uvicorn app.main:app --app-dir backend --reload
# open http://127.0.0.1:8000/docs

# tests + lint (from repo root)
$env:DATABASE_URL = "postgresql+psycopg://lexora:lexora_dev_only@localhost:5432/lexora"
pytest backend/
ruff check backend/
```

Notes: no libmagic dependency (pure-Python sniffing); storage root `data/storage` is created automatically; set an absolute `STORAGE_ROOT` in `.env` if you run uvicorn from another directory.

## 11. What remains before Milestone 3.2

1. Jordan source register (`docs/sources/jordan-source-register.md`) + rights review — mandatory gate (Task 4).
2. Admin/review workflow to move documents through verification states.
3. OCR engine decision (Arabic-capable, e.g. PaddleOCR) behind the existing adapter.
4. Async job execution for large documents.
5. Instruments/provisions/amendments modeling (DATABASE_SCHEMA.md remainder) and amendment-link semantics.
6. Connector interface + permitted source connector (only after the rights gate).
7. CI workflow file and endpoint authentication.
