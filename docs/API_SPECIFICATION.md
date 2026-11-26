# API Specification — Initial Design

Base path: `/v1`

## Initial endpoints
- `GET /countries` — configured jurisdictions and coverage state
- `GET /sources` — source catalogue (public fields only)
- `GET /laws` — filter/search instruments
- `GET /laws/{instrument_id}` — instrument metadata and source references
- `GET /laws/{instrument_id}/articles` — provision list
- `GET /articles/{provision_id}` — provision text and version metadata
- `POST /search` — hybrid lexical/semantic search
- `POST /ask` — RAG question answering with citations
- `GET /legal-updates` — published changes and notices
- `GET /history/{instrument_id}` — available historical versions

## Example ask request (design only)
```json
{
  "country": "JO",
  "jurisdiction": "JO-NATIONAL",
  "question": "What are the statutory annual leave entitlements?",
  "language": "en",
  "as_of": "2026-11-26"
}
```

## Response requirements
- answer
- country and jurisdiction
- as_of date
- citations with instrument title, number/year, provision, source URL, and pinpoint location
- source verification state
- limitations or uncertainty
- request ID

All endpoints above are planned; only `/health` and the initial `/countries` metadata endpoint are implemented in the starter scaffold.
