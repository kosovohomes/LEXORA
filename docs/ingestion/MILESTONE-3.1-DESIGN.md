# Milestone 3.1 — Document Ingestion Foundation: Design Note

Status: implemented and tested on PostgreSQL 16.2 (see `docs/milestones/MILESTONE-3.1-REPORT.md`).
Scope: registration, immutable storage, extraction, Arabic normalization, segmentation,
processing observability, internal ingestion API. Out of scope: connectors, OCR engines,
RAG, public APIs, frontends.

## 1. Pipeline architecture

```
register -> receive -> validate -> sniff -> sha256 -> dedup check
        -> immutable storage -> extraction (PDF | HTML | OCR gate)
        -> normalization (separate representation) -> segmentation
        -> processing status + errors
```

- Each stage is an independent module under `app/ingestion/` (storage in
  `app/storage/`, extraction in `ingestion/extraction/`, normalization in
  `ingestion/normalization/`, segmentation in `ingestion/segmentation/`).
- The pipeline is synchronous in this milestone. Celery/Redis integration is the
  automation milestone; jobs/errors tables already carry the state a worker
  coordinator needs (status, attempt, timestamps, stage detail).
- Extraction providers are selected by SNIFFED content type, never by user-declared
  MIME or filename. Adding DOCX later means adding a provider, not touching the pipeline.

## 2. Storage design

- `ObjectStorage` (abstract) exposes ONLY: `put_immutable`, `get_bytes`, `exists`,
  `stat`. There is no delete/overwrite/update operation anywhere in the interface.
- `LocalObjectStorage`: atomic writes (temp file + `os.replace` + fsync), sidecar
  metadata (`<key>.meta.json`) with sha256/size/content-type, and checksum
  re-verification on every read.
- Keys are `documents/{legal_document_id}/{document_file_id}.{ext}` — internal UUIDs
  only. The user-supplied filename is stored for provenance and is never part of a
  path. Key validation rejects traversal, absolute paths and backslashes.
- S3-compatible backend: implement the same four-method protocol; no pipeline changes.

## 3. Database schema decisions (provenance-relevant)

| Decision | Rationale |
|---|---|
| `legal_documents.source_id NOT NULL` | Provenance enforced at schema level: a registered document must name its source record. |
| Dates nullable + `*_date_verified` flags | "Never invent legal metadata": a date exists only with explicit verification; NULL means unknown. |
| `legal_status` default `unknown` | The pipeline NEVER sets legal status. `in_force` requires authoritative evidence via a documented process (later milestones). |
| `verification_status` vocabulary = policy states | Directly mirrors `docs/LEGAL_DATA_POLICY.md`; pipeline only moves `discovered -> parsed`. |
| `document_files` UNIQUE(storage_key) + UNIQUE(legal_document_id, sha256_hex) | Duplicate detection per document; identical bytes across documents are allowed (one gazette PDF can evidence two instruments) and indexed for global dedup. |
| `document_versions` separate from files | Logical renditions (as-published / consolidated / translation) vs physical artifacts. `is_current` is never set automatically; a partial unique index (`uq_document_versions_one_current_per_document`) allows at most one current rendition. Amendments will be separate `legal_documents` rows, never in-place overwrites. |
| `document_extractions.text_original` written once + `text_sha256` | Extraction output is immutable; retries create new rows. |
| `document_normalizations` separate table | Arabic normalization is a SEPARATE representation, keyed to its extraction, versioned by profile, explicitly lossy, with per-step transform counts. |
| `document_segments.char_start/char_end` | Offsets into `text_original` enable exact pinpoint citations and lossless reconstruction; page numbers derive from extractor page ranges. |
| All FKs `ON DELETE RESTRICT` | Legal data is never deleted implicitly (withdrawal preserves history). |
| VARCHAR status columns, not PG enums | Jurisdiction-specific vocabularies will evolve; enum ALTERs are destructive and slow. Registries live in `app/domain/enums.py`. |
| Constraint names ≤ 63 bytes | PostgreSQL identifier limit; compact convention (`fk_<table>_<column>`, explicit `ck_...` names). |

## 4. Extraction capabilities and limits

- PDF (PyMuPDF): page-boundary preservation, global char offsets, Arabic Unicode
  preserved as-is, heuristic scanned detection (pages below 32 visible chars are
  low-text; >50% low-text => `requires_ocr`), confidence heuristic
  (text-page ratio + density). Confidence is a processing-quality signal, never a
  legal-reliability signal.
- HTML (BeautifulSoup + stdlib parser): script/style/noscript/template/iframe
  stripped (never executed), charset detection (BOM -> meta -> UTF-8 -> windows-1256
  fallback with warnings), frame/image-content warnings instead of silent loss.
- OCR: detection-only in this milestone. `NullOcrProvider` raises the stable code
  `OCR_UNAVAILABLE`; scanned documents keep their original file and get pipeline
  status `requires_ocr`. PaddleOCR (Arabic-capable) can be added as an `OcrProvider`
  without schema changes.

## 5. Arabic handling

`normalize_arabic` (profile `arabic_search_v1` v1.0.0, lossy):
NFKC decomposition -> tatweel removal -> diacritics removal -> alef unification ->
alef maksura / taa marbuta folding -> Arabic-Indic/Persian digit mapping -> Latin
case folding -> whitespace collapse. Arabic punctuation is preserved in v1.
Every step's replacement count is stored (`transform_counts`), and the normalized
text carries its own sha256. The original extraction is never modified.

Segmentation (`segmentation/segmenter.py`): line-anchored Arabic/English patterns
(المادة / Article, الباب/القسم/الفصل / Chapter/Part, numbered paragraphs), Arabic
ordinal-word mapping (الأولى..العشرون, مكرر variants), hierarchy via level stack,
monotonicity heuristic for article numbers, per-segment confidence + `needs_review`
flag. Known limits: ordinal words outside the table are flagged, not guessed;
repeated-article variants ("مكرر") mark numbers with `+repeated`; complex compound
ordinals (e.g. الثالثة والعشرون) are captured as-printed with low confidence.

## 6. Risks and known limitations

1. Synchronous processing in-request (fine for dev volumes; Celery planned).
2. Scanned-PDF OCR is not implemented (explicit gate, no fabricated text).
3. Segmentation is heuristic and deliberately review-flagging; article numbers are
   captured as printed, never inferred.
4. Bidi quirks: some PDF generators emit neutral punctuation at visual line edges;
   segmentation is line-anchored and unaffected, but display layer work is pending.
5. Orphan objects: a crash mid-processing can leave a stored object without DB rows
   (immutable + unreachable); a reconciliation sweep is future work.
6. No authentication on ingestion endpoints yet (development milestone); auth/RBAC
   is a later milestone before any non-local deployment.
