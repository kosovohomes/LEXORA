# Development Roadmap

## Milestone 0 — Repository and local environment
- [x] Initial repository scaffold
- [x] FastAPI health endpoint
- [x] Initial country metadata endpoint
- [x] Docker PostgreSQL/pgvector service definition
- [x] Backend quality foundation: Ruff + pytest configuration, typed response models (M3.1 work)
- [ ] Confirm developer environment and run scaffold locally (owner: developer)
- [ ] Add CI workflow file (tooling is configured; pipeline pending)

## Milestone 1 — Jordan source registry
- [ ] Catalogue official Jordanian sources
- [ ] Record terms/access/reuse review
- [ ] Implement one permitted source connector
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
- [ ] Search and document endpoints
- [ ] Ask endpoint
- [ ] API authentication and rate limits
- [ ] Developer documentation
- [ ] Public legal research UI

## Milestone 6 — Production readiness
- [ ] Security review (incl. ingestion endpoint auth before any shared deployment)
- [ ] Backup/restore tests
- [ ] Monitoring and incident response
- [ ] Source coverage audit
- [ ] Legal review of publication and reuse terms
- [ ] Controlled pilot launch

## Milestone 7 — Country expansion
- [ ] UAE federal and emirate-level source mapping
- [ ] Kuwait source mapping
- [ ] Country-specific legal taxonomies and validation
