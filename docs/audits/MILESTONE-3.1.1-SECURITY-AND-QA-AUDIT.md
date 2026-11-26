# Milestone 3.1.1 — Independent Security & QA Audit

Audited milestone: Milestone 3.1 — Legal Document Ingestion Foundation
Branch under review: `feature/milestone-3.1-ingestion-foundation` @ `4aea745`
Hardening branch: `feature/milestone-3.1.1-hardening` (this branch; `main` untouched)
Environment: Python 3.12.16, FastAPI 0.128.0, SQLAlchemy 2.x, PostgreSQL 16.2 (embedded pgserver), Ruff 0.17.6, Debian 13 sandbox (no Docker available in CI sandbox; pg16 image `pgvector/pgvector:pg16` is the documented Windows path)

## 1. Executive summary

Milestone 3.1 was independently re-verified at commit `4aea745`. The core
data-integrity architecture is sound: immutable object storage with
checksum verification, checksummed extractions, separate Arabic
normalization, char-anchored segments, RESTRICT FKs and unique/duplicate
constraints all hold under direct probing. 118/118 tests reproduced,
migrations verified reversible on a clean PostgreSQL 16, Ruff clean.

However, independent probing of the REAL request/transaction stack (the
unit suite overrides `get_db`, so this layer had never been exercised)
found **two critical defects**, **one high defect** confirmed, and the
known authentication gap:

- **C1 (critical):** failed uploads lost ALL error observability —
  FastAPI ≥ 0.106 throws the endpoint exception into the `get_db`
  dependency generator, whose `except Exception → rollback` discarded
  error rows, pipeline-status updates, DocumentFile and
  DocumentExtraction rows. The API returned 4xx while recording nothing,
  contradicting legal-data rule ⑩ (record processing errors) and the
  M3.1 claim "extraction failures are recorded" (true only for direct
  pipeline calls).
- **C2 (critical):** failed uploads left an uncontrolled orphan object —
  the original was stored on disk, then the DB transaction rolled back,
  leaving bytes with no database record.
- **H1 (high):** all ingestion endpoints were anonymously accessible.
- **H2 (high):** download/storage error responses could leak absolute
  filesystem paths.

All four were fixed on this branch with regression tests (suite now
154 passed, Ruff clean). The source registry (`docs/sources/jordan-source-register.md`)
was created with all rights unknowns explicitly marked `UNVERIFIED`; all
connectors remain disabled pending the documented two-person approval
workflow.

## 2. Verification methodology and exact commands

All commands were executed in the sandbox against PostgreSQL 16.2
(pgserver embedded). "Before" = as-found commit `4aea745`; "after" =
this hardening branch.

| # | Command | Stage | Result |
|---|---|---|---|
| 1 | `python3 -m pytest backend/` | before | 118 passed, 0 failed, 0 errors (3.61s) |
| 2 | `python3 -m ruff check backend/` | before | All checks passed |
| 3 | `python3 scripts/verify_migration.py` (from `backend/`) | before | upgrade head → schema+seeds verified → downgrade base → no tables → upgrade head → **MIGRATION VERIFICATION PASSED** |
| 4 | SQL probes: `pg_constraint`, `information_schema`, insert-violation attempts | before | 16/16 document FKs ON DELETE RESTRICT; bad-jurisdiction insert blocked; `UNIQUE(legal_document_id, sha256_hex)` enforced; `uq_document_versions_one_current_per_document` exists AND enforced (second `is_current=true` rejected with IntegrityError); jurisdiction seeds present (`JO-NATIONAL` among 7); source rights gate defaults closed (`not_reviewed`, `false`) |
| 5 | Real-stack probes (TestClient with real `get_db`/storage, no overrides) | before | **C1 confirmed** (errors=[], status stayed `registered`, file_rows=0 after 422/415/409); **C2 confirmed** (orphan `documents/<uuid>/<uuid>.pdf`); **H1 confirmed** (anonymous register → 201); **H2 confirmed** (500 detail contained absolute path); DB-down → generic 500, no URL/credential leak |
| 6 | `python3 -m pytest backend/` | after | **154 passed, 0 failed, 0 errors** |
| 7 | `python3 -m ruff check backend/` | after | All checks passed |
| 8 | `python3 scripts/verify_migration.py` | after | **MIGRATION VERIFICATION PASSED** |
| 9 | Autogenerate drift check (`alembic.autogenerate.compare_metadata`) | after | no behavioral drift (see §5 notes) |
| 10 | Post-fix real-stack probes | after | all PASS: anonymous access blocked (401), failed upload persists `INVALID_PDF` error row + `extraction_failed` status + file row, disk objects == DB rows (no orphans), duplicate persists `DUPLICATE_FILE` + failed receive job, download error sanitized, reviewer role cannot register (403), success path 201+`processed` intact |

Test database: scratch databases via pgserver (`lexora_test` for the suite,
separate scratch DBs for migration verification and probes); no mocks for
database or storage behavior in the persistence/auth tests — they run
against real PostgreSQL 16 and the real local object store.

## 3. Claim verification table (Milestone 3.1 report vs independent evidence)

| Claim (M3.1 report) | Verdict | Evidence |
|---|---|---|
| 118 tests pass on PostgreSQL 16.2 | **Verified** | reproduced exactly (command #1) |
| Ruff clean | **Verified** | reproduced (command #2) |
| Migration upgrade→downgrade→upgrade reversible on clean PG | **Verified** | reproduced (command #3, #8); `0002` downgrade leaves zero tables |
| FK RESTRICT integrity between jurisdictions/sources/documents | **Verified** | 16/16 RESTRICT; bad FK insert blocked |
| Unique constraints and indexes | **Verified** | all claimed constraints/indexes present and enforced; partial unique index enforced (probe F corrected — initial probe FAIL was a query artifact) |
| Duplicate documents handled consistently | **Verified with caveat** | sequential duplicates → 409 + constraint backstop; *concurrent* duplicate race was unhandled (→ M2, documented) |
| SHA-256 matches stored original; originals immutable; traversal prevented; filenames never used as paths | **Verified** | storage probes + existing tests; stored bytes == DB checksum; `put_immutable` refuses overwrite; keys are internal UUIDs |
| Failed processing leaves no uncontrolled orphans | **Failed (C2) → Fixed** | pre-fix: orphan confirmed via real-stack probe; post-fix: disk objects == DB rows on every failure path (crash mid-request remains, see §6) |
| Extraction failures recorded | **Failed via API (C1) → Fixed** | pre-fix: nothing persisted through the API; post-fix: error rows + statuses persist (regression-tested with real `get_db`) |
| PDF page boundaries preserved; char offsets correct | **Verified** | extraction/segment tests + probe B (segments slice back into extraction text) |
| HTML strips executable content | **Verified** | script/style/noscript/template/iframe/object/embed decomposed; hostile fixture tests pass |
| Scanned PDFs → requires_ocr | **Verified** | OCR_REQUIRED error row; no fabricated text |
| Arabic original preserved exactly; normalization separate and traceable | **Verified** | reload + checksum tests; normalization rows keyed to extraction with per-step counts |
| Nine endpoints behave as documented | **Verified after auth change** | all endpoints exercised pre/post-fix; behavior unchanged except: authentication now required (401/403/503 semantics added) |
| File downloads return correct content + checksum headers | **Verified** | `X-Checksum-SHA256` == sha256(bytes) on success |
| Processing status accurately represents state | **Failed (C1) → Fixed** | status now survives the request transaction on failures |
| Unverified content never presented as authoritative | **Verified** | every content response exposes `verification_status` (max `parsed` after processing) + `legal_status=unknown` |
| Error messages do not disclose secrets or filesystem paths | **Failed (H2) → Fixed** | pre-fix: absolute path in 500 detail; post-fix: generic messages, full detail server-side logs only |
| `docs/sources/jordan-source-register.md` missing | **Confirmed → Created** | register now exists; all rights unknowns marked `UNVERIFIED` |

**Unverified in this environment (honest gaps):** Windows 11 + Docker
Desktop behavior (sandbox has no Docker; instructions verified against
`docker-compose.yml` logic only); production load/concurrency behavior
(multi-worker deployments not load-tested); PyMuPDF CVE surface (pinned
`>=1.24,<1.27`; keep updated — noted as standing risk).

## 4. Findings and fixes (severity ordered)

| ID | Severity | Finding | Status |
|---|---|---|---|
| C1 | Critical | Failed uploads lost all error observability through the real `get_db` transaction (rollback of error rows, statuses, file/extraction rows) | **Fixed**: upload route commits the consistent post-failure state before raising `HTTPException`; regression-tested in `tests/test_api_error_persistence.py` (real `get_db` fixture `client_real_db`) |
| C2 | Critical | Failed uploads left uncontrolled orphan storage objects with no DB record | **Fixed** by C1 fix (object now referenced by persisted `DocumentFile`); verified: disk objects == DB rows; crash-mid-request case remains documented (§6) |
| H1 | High | Anonymous access to all ingestion endpoints | **Fixed**: fail-closed API-key auth (401/403/503) on every ingestion endpoint; `tests/test_auth.py` covers unauthorized/authorized/insufficient-permission |
| H2 | High | Error responses leaked absolute filesystem paths (`download_file`, `STORAGE_WRITE_FAILED` message) | **Fixed**: sanitized messages (exception type only) in responses and DB error rows; full exception detail logged server-side only; `tests/test_error_sanitization.py` + download regression test |
| M1 | Medium | API tests overrode `get_db` with a no-commit session, hiding real transaction behavior | **Fixed**: added `client_real_db` fixture exercising the real lifecycle; C1 class regression covered |
| M2 | Medium | Concurrent duplicate upload race → IntegrityError 500 + orphan (sequential duplicates correct) | **Documented, deferred**: pre-check + DB unique constraint are the current backstop; full fix belongs to the 3.2 job runner (per-request locking / reconciliation sweep) |
| M3 | Medium | Synchronous in-request processing: crash/restart mid-request can orphan an object (immutable, unreachable) | **Documented, deferred**: reconciliation sweep proposed for Milestone 3.2; no Celery/Redis introduced in this milestone |
| M4 | Medium | `document_processing_jobs.attempt` always 1 (no retry semantics implemented) | **Documented** — retry policy is a job-runner concern (3.2) |
| L1 | Low | Model `document_year` Integer vs migration `SmallInteger` (metadata drift) | **Fixed**: model now `SmallInteger` (matches applied DDL; no migration touched) |
| L2 | Low | `list_documents` N+1 file-count queries | **Fixed**: single grouped-count query |
| L3 | Low | `receive_file` job stayed `succeeded` when reception was rejected as duplicate | **Fixed**: job marked `failed`; tested |
| L4 | Low | Storage-failure branch left `pipeline_status` unchanged (inconsistent with normalization/segmentation `error` handling) | **Fixed**: marks `error` for infrastructure failures |

## 5. Database migration verification

- Fresh PostgreSQL 16 database: `upgrade head` creates all 10 application
  tables + `alembic_version`; `downgrade base` removes everything; re-upgrade
  succeeds. Executed twice (before and after hardening).
- **No migration was modified.** No schema changes were required by this
  milestone: authentication is environment-configured (no DB tables), and
  all fixes are code-level.
- Autogenerate drift check after the `SmallInteger` alignment shows only two
  pre-existing cosmetic mismatches inherited from 0001/0002 (documented,
  deliberately not "fixed" by touching applied migrations):
  1. `sha256_hex`-family columns: model `CHAR(64)` vs DDL `VARCHAR(64)` —
     behaviorally identical for fixed-length hex digests.
  2. Migration-only index/constraint names (`uq_document_versions_one_current_per_document`
     partial unique index; `ix_document_segments_parent`) are not expressed
     in model metadata, so **blind `alembic revision --autogenerate` would
     propose dropping them**. Reviewers must never autogenerate without
     audit; a future cosmetic migration may realign metadata.
- No migration risks data loss: all FKs RESTRICT, no destructive operations
  in the chain; future migrations must keep the reversible-verified pattern.

## 6. Operational reliability review

| Scenario | Current behavior | Assessment / plan |
|---|---|---|
| Database connection failure | engine `pool_pre_ping=True`; request → generic 500; response body leaks no URL/credentials (probed) | acceptable for development; health-check/alerting comes with production milestone |
| Storage unavailable / write failure | storage error recorded as `STORAGE_WRITE_FAILED` (sanitized) + document marked `error` + 500 | fixed in this milestone; orphans from half-completed storage operations remain a reconciliation-sweep item (3.2) |
| Invalid uploads | 400 (empty) / 413 (oversize) / 415 (unsupported) / 422 (invalid PDF) with structured `error_code`; failure rows persisted | fixed/verified |
| Interrupted processing (crash/restart mid-request) | DB transaction rolls back; a stored object may remain (immutable, unreachable); job rows lost with the transaction | inherent to synchronous in-request processing; **reconciliation sweep + async job runner proposed for Milestone 3.2** (no Celery/Redis added here — no defect required it) |
| Duplicate processing requests | sequential: 409 `DUPLICATE_FILE` + persisted error row + failed receive job; concurrent: race documented (M2) | sequential fixed/verified; concurrency deferred to 3.2 |
| Failed extraction | `DocumentExtraction(status=failed)` + error row + `extraction_failed` status, all persisted | fixed/verified |
| Orphaned files/records | none on any in-request failure path now; crash-mid-request remains possible | documented; reconciliation sweep (storage-vs-DB key diff) planned for 3.2 |

## 7. Authentication design and limitations

Design (implemented in `app/auth/api_keys.py` + `app/api/deps.py`):

- **Authentication** (`get_current_principal`) vs **authorization**
  (`require_permission(permission)`) are separate dependencies; endpoints
  declare permissions, never roles.
- API keys configured ONLY via `LEXORA_API_KEYS` env var, format
  `key_id:role:token` comma-separated (roles: `admin`, `operator`,
  `reviewer`). Tokens are stored only as SHA-256 digests (no plaintext in
  memory structures), looked up by digest (no timing oracle), never echoed
  in responses, never logged (logs record `key_id` only).
- **Fail-closed**: missing/empty/malformed `LEXORA_API_KEYS` → every
  ingestion request returns **503 `AUTH_NOT_CONFIGURED`**; the API can never
  silently fall back to anonymous access.
- Permission matrix: `admin` = all; `operator` = register + upload + read;
  `reviewer` = read-only. Roles form the foundation for future
  administrator / ingestion-operator / read-only-reviewer accounts.
- `Authorization: Bearer <token>` (primary) and `X-API-Key: <token>`
  accepted. 401 responses carry `WWW-Authenticate: Bearer` and never echo
  the presented token.
- `/health` and `/v1/countries` intentionally stay open: metadata-only,
  no legal content, used for infrastructure checks.

**Documented limitations (must change before production):**

1. Static shared keys in one environment variable — no per-user identity,
   expiry, rotation endpoint or revocation list. Rotation = redeploy with a
   new value.
2. No rate limiting, no HTTPS enforcement at the app layer — deploy behind
   a TLS-terminating reverse proxy and rate-limiting gateway.
3. Plaintext tokens in the process environment / `.env` — protect file
   permissions and secret delivery (secret manager in production).
4. No audit trail of *which* principal created which document (provenance
   `registered_by`/`created_by` columns) — recommended Milestone 3.2 item.
5. This is an internal development boundary, not an identity platform:
   production needs OIDC/IdP integration, per-user keys, and RBAC against
   the document verification workflow.

## 8. Source register findings and unresolved rights questions

`docs/sources/jordan-source-register.md` now registers five Jordanian
entries (Legislation and Opinion Bureau `lob.gov.jo`; Official
Gazette via Prime Ministry `pm.gov.jo`; opendata.gov.jo open-data portal;
MoIT gazette section; judiciary candidate). **Every rights-critical field
(terms of use, copyright/redistribution, attribution, programmatic access)
is `UNVERIFIED`; review status `not_reviewed`; reviewer `UNASSIGNED`.**

Observed (not asserted as permission): the Prime Ministry gazette page
returned an automated "Request Rejected" block page — recorded as evidence
of access restriction; LEXORA must not attempt automated collection there.
The open-data portal's "Jordanian Open Government Data License" is the
highest-priority follow-up (its text has NOT been reviewed).

All connectors remain disabled; the two-person approval workflow (terms
review → independent authorization decision → connector registration →
verification) is documented in the register.

## 9. Windows 11 verification instructions (updated)

Verified logically against `docker-compose.yml` (pg16 image) and the new
auth requirements; the sandbox cannot execute Windows-specific steps.

```powershell
# 1. clone
git clone https://github.com/kosovohomes/LEXORA.git
cd LEXORA

# 2. environment
copy .env.example .env
# REQUIRED: generate three long random tokens and put them into LEXORA_API_KEYS
# (admin / operator / reviewer), e.g. for each role:
#   -join ((48..57)+(97..122) | Get-Random -Count 40 | % {[char]$_})

# 3. database (Docker Desktop required)
docker compose up -d db

# 4. python env
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt -r backend/requirements-dev.txt

# 5. migrations
alembic -c backend/alembic.ini upgrade head

# 6. run (repo root so STORAGE_ROOT resolves)
uvicorn app.main:app --app-dir backend --reload
# /health and /v1/countries: open. /v1/ingestion/*: 401 without a token.

# 7. authenticated request (PowerShell)
$token = "<operator-token-from-.env>"
curl.exe -H "Authorization: Bearer $token" http://127.0.0.1:8000/v1/ingestion/documents

# 8. tests + lint (repo root)
$env:DATABASE_URL = "postgresql+psycopg://lexora:lexora_dev_only@localhost:5432/lexora"
$env:LEXORA_API_KEYS = "<same value as .env>"
pytest backend/
ruff check backend/
```

Note: without `LEXORA_API_KEYS` set, the ingestion API intentionally returns
503 (fail-closed); tests require the variable because the app must be
configured to pass its own authentication gate.

## 10. Remaining risks and blockers before Milestone 3.2

1. **Concurrent duplicate-upload race and crash-mid-request orphans** —
   require the async job runner + storage/DB reconciliation sweep (proposed
   as Milestone 3.2 items; no Celery/Redis introduced in this milestone).
2. **Provenance audit trail** — record the authenticating principal
   (`registered_by`) on documents/jobs (schema addition, next migration).
3. **Source rights review** — the Jordan register's open rights questions
   (§8) must be answered by an authorized reviewer before ANY connector
   work; opendata.gov.jo license review is the highest-priority item.
4. **PDF parser CVE surface** — PyMuPDF pinned; add scheduled dependency
   updates + CI (workflow file still pending from M0).
5. **Arabic OCR engine** — decision and adapter implementation (PaddleOCR
   candidate) behind the existing `OcrProvider` seam.
6. **Production identity** — replace static shared keys with per-user
   identities (OIDC) before any shared deployment.
7. **Windows/Docker execution** — the documented steps must be executed once
   on a real Windows 11 machine and any deviations recorded.

## 11. Acceptance status

| Acceptance criterion (M3.1.1 brief) | Status |
|---|---|
| Ingestion foundation independently tested | Done (§2, §3) |
| Critical data-integrity defects resolved | Done (C1, C2 fixed + regression tests) |
| Authentication gap addressed for the deployment boundary | Done (§7; limitations documented) |
| Source registry exists with unknown rights clearly marked | Done (§8) |
| Source connectors remain disabled pending approval | Done (rights gate defaults closed; register states it) |
| All automated tests and lint checks run | Done: 154 passed; Ruff clean; migrations re-verified |
| Windows 11 setup instructions accurate | Updated (§9); runtime execution on real Windows still pending |
| Security limitations documented | Done (§7) |
| All work committed on the isolated branch | Done: `feature/milestone-3.1.1-hardening` |
| `main` remains unchanged | Done: no commits to `main` from this milestone |
