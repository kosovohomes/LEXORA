# Development Roadmap

## Milestone 3.1.1 — Independent QA, security hardening and acceptance (DONE)
- [x] Independent re-verification of Milestone 3.1 claims on PostgreSQL 16 (118 tests, migrations, Ruff reproduced)
- [x] Critical: failed uploads now persist error rows, pipeline status and file rows (transaction semantics fixed)
- [x] Critical: failed uploads no longer leave uncontrolled orphan objects
- [x] High: fail-closed API-key authentication with roles (admin/operator/reviewer) on all ingestion endpoints
- [x] High: error responses sanitized (no filesystem paths/secret disclosure)
- [x] Low fixes: SmallInteger alignment, N+1 count, duplicate job status, storage-failure status
- [x] Jordan source register created (`docs/sources/jordan-source-register.md`); connectors remain disabled
- [x] Audit document: `docs/audits/MILESTONE-3.1.1-SECURITY-AND-QA-AUDIT.md`
- Deferred to 3.2 (documented): concurrent duplicate-upload race handling, crash-recovery reconciliation sweep, async job execution, `registered_by` provenance columns, per-user identities (OIDC)

## Milestone 0 — Repository and local environment
- [x] Initial repository scaffold
- [x] FastAPI health endpoint
- [x] Initial country metadata endpoint
- [x] Docker PostgreSQL/pgvector service definition
- [x] Backend quality foundation: Ruff + pytest configuration, typed response models (M3.1 work)
- [ ] Confirm developer environment and run scaffold locally (owner: developer)
- [ ] Add CI workflow file (tooling is configured; pipeline pending)

## Milestone 1 — Jordan source registry
- [x] Jordan source research register created with UNVERIFIED rights fields (Milestone 3.1.1 — `docs/sources/jordan-source-register.md`)
- [ ] Formal rights review of registered sources (terms/copyright/redistribution) by an authorized reviewer
- [ ] Record terms/access/reuse review in the `sources` table (approval workflow)
- [ ] Implement one permitted source connector (ONLY after rights approval)
- [ ] Add source-check history and failure alerts

Note: the `sources` table now carries the rights gate
(`terms_review_status`, `is_connection_approved`, both closed by default).

## Milestone 2 — Document pipeline
- [x] Immutable raw storage and checksums (Milestone 3.1)
- [x] PDF/HTML extraction (Milestone 3.1)
- [x] Metadata registration + review queue foundations (pipeline status, errors, needs_review flags)
- [x] Article/paragraph segmentation (Milestone 3.1, heuristic + review flags)
- [ ] Arabic OCR fallback (detection + gating implemented; OCR engine itself pending)
- [ ] Async job execution (Celery) for large documents
- [ ] Storage/DB reconciliation sweep for crash-orphaned objects (Milestone 3.1.1 finding M3)
- [ ] Concurrent duplicate-upload race handling in the job runner (Milestone 3.1.1 finding M2)

## Milestone 3 — Legal data model
- [x] SQL migrations (Milestone 3.1: 0001_base_reference, 0002_document_ingestion; verified reversible)
- [x] Document/file/version/segment entities with provenance (Milestone 3.1)
- [ ] Instruments/provisions/amendments per docs/DATABASE_SCHEMA.md (versions groundwork done)
- [ ] Temporal validity and provenance workflows
- [ ] Admin correction/audit workflow

## Milestone 4 — Search and RAG
- [ ] Keyword retrieval
- [ ] Multilingual embeddings
- [ ] Hybrid retrieval and reranking
- [ ] Citation-grounded answer generation
- [ ] Abstention and evaluation test set

## Milestone 5 — API and portal
- [x] Internal ingestion endpoints (register, upload, status, extraction, segments, file download)
- [x] API authentication (fail-closed API keys + roles; Milestone 3.1.1)
- [ ] Search and document endpoints
- [ ] Ask endpoint
- [ ] API rate limits
- [ ] Developer documentation
- [ ] Public legal research UI

## Milestone 6 — Production readiness
- [x] Initial security review + QA audit (Milestone 3.1.1: authentication, transaction integrity, error sanitization; audit doc exists)
- [ ] Security review follow-ups: per-user identities (OIDC), rate limits, provenance audit columns
- [ ] Backup/restore tests
- [ ] Monitoring and incident response
- [ ] Source coverage audit
- [ ] Legal review of publication and reuse terms
- [ ] Controlled pilot launch

## Milestone 7 — Country expansion
- [ ] UAE federal and emirate-level source mapping
- [ ] Kuwait source mapping
- [ ] Country-specific legal taxonomies and validation
