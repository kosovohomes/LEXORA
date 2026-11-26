# Legal Data, Provenance & Verification Policy

## Source hierarchy
1. Primary official publication or official gazette.
2. Official legislation portal or issuing authority.
3. Official court or regulator publication.
4. Secondary legal publisher (clearly labelled secondary).

## Collection rules
- Record the exact source URL, retrieval timestamp, file checksum, and source identity.
- Review terms of use, copyright, database rights, robots/access policies, and reuse permissions.
- Do not bypass access controls, CAPTCHAs, paywalls, or technical restrictions.
- Store original documents separately from OCR output and normalized text.
- If a source is unavailable, record the failure; do not infer that no updates occurred.

## Processing failure recording (Milestone 3.1.1)
- Every failed ingestion attempt MUST leave a queryable record: a structured
  error row (stable `error_code`, stage, message), the updated pipeline
  status, and — when a file was received before the failure — the immutable
  file row referencing the stored object.
- Failure records must survive the request transaction: returning an HTTP
  error to the caller may never roll back the failure observability state.
- Error messages visible through the API or stored in the database must not
  disclose filesystem paths, credentials, or internal implementation detail;
  full exceptions belong in server-side operator logs only.
- A crash or restart during processing may leave an unreferenced stored
  object; such events are documented limitations until a reconciliation
  sweep exists (roadmap Milestone 2/3.2).

## Verification states
- discovered: identified but not yet retrieved/checked
- retrieved: source file acquired, provenance recorded
- parsed: text extracted, not yet legally verified
- official_source_verified: official origin confirmed
- content_reviewed: metadata and extraction checked
- published: eligible for search/API under policy
- disputed_or_uncertain: conflicting or incomplete evidence
- withdrawn: removed from active publication while preserving audit history

## Legal status
Legal status is temporal and jurisdiction-specific. Never infer "in force" from the absence of a repeal notice. Store the evidence and date basis for each status determination.

## Access control and presentation
- The internal ingestion API requires authentication (fail-closed when
  authentication is not configured) and role-based authorization; no
  anonymous access to document registration, upload, processing, or file
  retrieval is permitted.
- Automated processing never sets `verification_status` beyond `parsed` and
  never sets `legal_status`; only a documented human verification workflow
  may move content toward `published`.
- Source activation requires the two-person approval workflow documented in
  `docs/sources/jordan-source-register.md`; unknown rights stay `UNVERIFIED`.

## AI answer policy
- Cite source instrument and provision, not just a generic homepage.
- Identify jurisdiction and as-of date.
- Distinguish source text from AI explanation.
- Flag incomplete, conflicting, or unverified material.
- Abstain when the retrieved material cannot support the answer.
- Do not claim that similar provisions in two countries are legally equivalent.
