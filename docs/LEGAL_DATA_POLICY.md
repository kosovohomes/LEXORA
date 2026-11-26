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

## AI answer policy
- Cite source instrument and provision, not just a generic homepage.
- Identify jurisdiction and as-of date.
- Distinguish source text from AI explanation.
- Flag incomplete, conflicting, or unverified material.
- Abstain when the retrieved material cannot support the answer.
- Do not claim that similar provisions in two countries are legally equivalent.
