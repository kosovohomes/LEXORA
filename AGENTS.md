# LEXORA Agent Instructions

## Mission
Build a reliable, auditable, multilingual legal-information platform. This is legal information infrastructure, not an automated substitute for qualified legal advice.

## Non-negotiable rules
- Do not invent laws, article numbers, dates, official sources, legal status, or citations.
- Never mark a document "in force" unless supported by an authoritative source and a documented verification process.
- Keep original files immutable. Store extracted text and normalized versions separately.
- Preserve jurisdiction, issuing authority, document type, publication date, effective date, source URL, retrieval time, checksum, language, and verification status.
- Distinguish an amendment instrument from a consolidated/current text.
- Do not infer that a law applies across an entire country where subnational jurisdictions exist (for example, UAE emirate-level instruments).
- Do not bypass authentication, CAPTCHAs, robots restrictions, paywalls, or source access controls.
- Do not redistribute source material unless reuse rights are established.
- Do not send secrets, API keys, or personal data to model providers unnecessarily.

## Engineering workflow
1. Read `docs/PRD.md`, `docs/SYSTEM_ARCHITECTURE.md`, and relevant policies before coding.
2. Work only on the assigned issue and owned files.
3. Prefer small, reviewable changes.
4. Add tests for every meaningful behavior.
5. Run tests and report exact commands/results.
6. Do not merge or deploy without human approval.
7. If requirements conflict or source evidence is unclear, stop and raise the issue.

## Legal-data quality
Every ingested item must have:
- a stable internal identifier;
- a jurisdiction and issuing authority;
- a document type and title;
- an authoritative source record;
- a retrieval timestamp and content hash;
- a processing status;
- a verification status;
- a traceable link from extracted chunks back to page/article/paragraph where possible.

## RAG answer behavior
- Retrieve before generating.
- Prefer exact lexical retrieval for law numbers, article numbers, titles, and defined terms.
- Use semantic retrieval as a complementary method.
- Return citations to source documents and pinpoint locations.
- State the "as of" date used.
- Explain uncertainty and abstain if authoritative evidence is missing.
- Never fabricate legal equivalence between countries.
