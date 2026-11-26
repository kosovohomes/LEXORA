# Initial AI Agent Task Board

Use separate branches/worktrees. Assign one task at a time and require tests plus a concise implementation report.

## Task 1 — Repository review
Owner: Architecture agent
- Review all docs.
- Identify contradictions, missing requirements, and architecture risks.
- Do not modify application code.
Deliverable: `docs/ARCHITECTURE_REVIEW.md`.

## Task 2 — Backend quality foundation
Owner: Backend agent
- Add Ruff, pytest configuration, typed response models, and CI workflow.
- Keep existing endpoints working.
Deliverable: tested PR.

## Task 3 — Database migrations
Owner: Database agent
- Propose initial SQLAlchemy/Alembic models and migrations for jurisdictions, sources, instruments, provisions, versions, source checks, and audit events.
- Do not add fabricated legal records.
Deliverable: migration and model tests.

## Task 4 — Jordan source research
Owner: Legal data research agent
- Identify official Jordanian legal sources and their coverage.
- For each source, record authority, URL, material types, access method, terms/reuse concerns, and last checked date.
- Do not scrape or download at scale until access and reuse conditions are reviewed.
Deliverable: `docs/sources/jordan-source-register.md` with evidence links.

## Task 5 — Document ingestion design
Owner: Data engineering agent
- Design a connector interface and immutable raw-document storage contract.
- Include checksum, retrieval timestamp, source URL, and retry/failure semantics.
Deliverable: design note and interface proposal.

## Task 6 — Independent review
Owner: QA/security agent
- Review tasks 1–5 for security, data integrity, legal provenance, and testability.
- Do not approve production readiness based on scaffold alone.
Deliverable: prioritized findings.
