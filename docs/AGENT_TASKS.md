# Initial AI Agent Task Board

Use separate branches/worktrees. Assign one task at a time and require tests plus a concise implementation report.

## Task 1 — Repository review
Owner: Architecture agent
- Review all docs.
- Identify contradictions, missing requirements, and architecture risks.
- Do not modify application code.
Deliverable: `docs/ARCHITECTURE_REVIEW.md`.
Status: NOT STARTED (no `docs/ARCHITECTURE_REVIEW.md` exists in the repo).

## Task 2 — Backend quality foundation
Owner: Backend agent
- Add Ruff, pytest configuration, typed response models, and CI workflow.
- Keep existing endpoints working.
Deliverable: tested PR.
Status: PARTIALLY DONE by Milestone 3.1 (Ruff + pytest configured and enforced; CI workflow file still pending).

## Task 3 — Database migrations
Owner: Database agent
- Propose initial SQLAlchemy/Alembic models and migrations for jurisdictions, sources, instruments, provisions, versions, source checks, and audit events.
- Do not add fabricated legal records.
Deliverable: migration and model tests.
Status: PARTIALLY DONE by Milestone 3.1 (jurisdictions + sources + ingestion entities migrated and tested; instruments/provisions/amendments, source checks and audit events still pending).

## Task 4 — Jordan source research
Owner: Legal data research agent
- Identify official Jordanian legal sources and their coverage.
- For each source, record authority, URL, material types, access method, terms/reuse concerns, and last checked date.
- Do not scrape or download at scale until access and reuse conditions are reviewed.
Deliverable: `docs/sources/jordan-source-register.md` with evidence links.
Status: IN PROGRESS by Milestone 3.1.1 (register created with five Jordanian entries;
all rights fields UNVERIFIED, review status `not_reviewed`, reviewer UNASSIGNED.
Formal terms review + approval workflow still required before any connector work —
this remains the mandatory gate).

## Task 5 — Document ingestion design
Owner: Data engineering agent
- Design a connector interface and immutable raw-document storage contract.
- Include checksum, retrieval timestamp, source URL, and retry/failure semantics.
Deliverable: design note and interface proposal.
Status: DONE for storage/processing contract by Milestone 3.1
(`docs/ingestion/MILESTONE-3.1-DESIGN.md`); connector interface itself remains open.

## Task 6 — Independent review
Owner: QA/security agent
- Review tasks 1–5 for security, data integrity, legal provenance, and testability.
- Do not approve production readiness based on scaffold alone.
Deliverable: prioritized findings.
Status: DONE by Milestone 3.1.1 — independent audit executed against commit
`4aea745`: two critical data-integrity defects (lost failure observability,
orphan objects), one high security defect (path leakage) and the
authentication gap found, fixed and regression-tested. Deliverable:
`docs/audits/MILESTONE-3.1.1-SECURITY-AND-QA-AUDIT.md` (154 tests, Ruff clean,
migrations re-verified).

## Task 7 — Milestone 3.1: Document ingestion foundation (COMPLETED)
Owner: Data engineering agent. Branch: `feature/milestone-3.1-ingestion-foundation`.
- Modular ingestion pipeline (register -> receive -> validate -> checksum ->
  immutable storage -> extraction -> OCR gate -> Arabic normalization ->
  segmentation) with job/error observability.
- Object-storage abstraction (local backend; immutable-only interface).
- Migration chain `0001_base_reference` + `0002_document_ingestion` (verified
  upgrade -> downgrade -> upgrade on PostgreSQL 16.2).
- Internal ingestion API under `/v1/ingestion` (no auth yet — development only).
- Extraction: PyMuPDF (text PDFs, scanned detection), BeautifulSoup HTML
  (charset detection incl. windows-1256), OCR adapter stub with stable
  `OCR_UNAVAILABLE` error.
- Arabic normalization profile `arabic_search_v1` (lossy, counted, separate rows).
- Segmentation: Arabic/English article/section/paragraph patterns with char/page
  anchors and review flags.
- 118 automated tests passing (`pytest backend/`), Ruff clean
  (`ruff check backend/`).
Deliverable: `docs/milestones/MILESTONE-3.1-REPORT.md`.
Next: Task 3 remainder (instruments/amendments), Task 4 (Jordan source register),
OCR engine evaluation, then search/RAG per roadmap.
Note: subsequent independent audit (Milestone 3.1.1) confirmed the test/lint
claims, fixed two critical transaction/orphan defects and added authentication —
see `docs/audits/MILESTONE-3.1.1-SECURITY-AND-QA-AUDIT.md` and Task 8.

## Task 8 — Milestone 3.1.1: Independent QA, security hardening and acceptance (COMPLETED)
Owner: QA/security agent. Branch: `feature/milestone-3.1.1-hardening` (main untouched).
- Independent re-verification of all Milestone 3.1 claims on PostgreSQL 16.2.
- Fixed: failed-upload observability loss (C1), orphan objects (C2), anonymous
  access (H1 — fail-closed API-key auth with admin/operator/reviewer roles),
  filesystem path leakage in error responses (H2), plus low-severity issues
  (L1–L4).
- Created: `docs/sources/jordan-source-register.md` (rights unknowns marked
  UNVERIFIED; two-person approval workflow; connectors disabled) and
  `docs/audits/MILESTONE-3.1.1-SECURITY-AND-QA-AUDIT.md`.
- 154 automated tests passing (`pytest backend/`), Ruff clean, migrations
  re-verified (upgrade → downgrade → upgrade on PostgreSQL 16.2).
Deliverable: `docs/audits/MILESTONE-3.1.1-SECURITY-AND-QA-AUDIT.md`.
Deferred to next milestone: concurrent duplicate handling, crash-recovery
reconciliation sweep, async job runner, `registered_by` provenance columns,
per-user identities (OIDC), rate limits.
