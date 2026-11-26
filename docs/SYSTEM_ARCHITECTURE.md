# System Architecture

## Principles
- API-first, country-aware, source-traceable, versioned, multilingual.
- Shared platform services with country-specific source connectors and legal metadata rules.
- Keep ingestion, document processing, legal validation, indexing, and answer generation as separate stages.

## Logical components

1. Source registry: official domains, source type, access method, check schedule, rights/terms notes, owner, last successful check.
2. Connectors: permitted APIs, feeds, downloadable publications, and carefully governed web collection.
3. Raw document store: immutable original files, checksums, retrieval timestamps, source URL.
4. Processing: text extraction, OCR, language detection, layout preservation, normalization.
5. Legal structure: instruments, articles, paragraphs, amendments, repeals, relationships, and temporal validity.
6. Search: exact/keyword retrieval plus multilingual vector retrieval and metadata filters.
7. RAG: retrieve, rerank, generate, cite, validate citations, abstain if evidence is insufficient.
8. API: authentication, quotas, audit logs, versioned endpoints, webhooks.
9. Admin: source health, review queue, ingestion history, correction workflow.
10. Observability: logs, metrics, traces, alerts, backup and restore tests.

## Initial technology choices
- Backend: Python + FastAPI
- Relational store: PostgreSQL
- Vector search: pgvector initially
- Later/optional search: OpenSearch for larger-scale hybrid retrieval
- Object storage: S3-compatible storage
- Frontend: Next.js
- Background jobs: Celery + Redis (or equivalent)
- Deployment: Docker; managed cloud services for production

## Legal document lifecycle
Discovered -> Retrieved -> Parsed -> Metadata extracted -> Human/automated checks -> Verified or flagged -> Indexed -> Published -> Monitored for change.

A newly discovered amendment is a separate instrument linked to the affected base instrument. It must not silently overwrite the historical source or consolidated text.

## Multi-jurisdiction model
Use ISO country codes plus jurisdiction identifiers. UAE requires federal and emirate-level scopes. Do not assume every country has the same hierarchy, legal instrument types, or effective-date rules.
