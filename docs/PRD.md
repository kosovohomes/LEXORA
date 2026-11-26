# Product Requirements Document

## 1. Product
LEXORA is a multicountry legal intelligence platform that collects, versions, indexes, searches, and exposes legally sourced materials through a web portal and APIs.

## 2. Target users
- Lawyers and legal researchers
- Compliance and risk teams
- Banks and regulated businesses
- HR, accounting, and business-software providers
- Developers and AI application providers
- Public users seeking legal information

## 3. Initial scope (Jordan MVP)
1. Official-source registry for Jordan.
2. Law and regulation document catalogue.
3. Original-document storage and provenance.
4. Arabic-first extraction with OCR fallback.
5. Article/paragraph-aware text segmentation.
6. Keyword and semantic search.
7. RAG answers with pinpoint citations and an as-of date.
8. REST API for search and document retrieval.
9. Admin review queue for uncertain documents and changes.
10. Daily source checks with monitoring and failure reporting.

## 4. Explicitly out of scope for MVP
- Claiming exhaustive coverage before it is measured.
- Automatically declaring legal status without authoritative evidence.
- Automated legal advice or legal representation.
- Unreviewed cross-country legal equivalence.
- Bulk redistribution where source rights are unclear.
- Fully automated amendment consolidation without validation.

## 5. Core user stories
- As a researcher, I can search Jordanian laws by title, number, year, article, and topic.
- As a user, I can ask a question and receive an answer grounded in retrieved official materials.
- As a user, I can open the original source and see the cited article or page.
- As a developer, I can retrieve documents and search results through authenticated APIs.
- As an administrator, I can see which sources were checked, what changed, and what failed.
- As a researcher, I can distinguish historical text from text applicable on a specified date.

## 6. Acceptance criteria
- No generated legal answer without retrievable source evidence.
- Every indexed chunk links to a document and pinpoint location where available.
- Original source file checksum is stored.
- Publication date, effective date, and ingestion date are separate fields.
- Source-check failures are visible and never represented as "no legal changes".
- API responses identify jurisdiction, source, version/as-of date, and verification state.
- Automated tests cover ingestion, versioning, retrieval, and API behavior before production.
