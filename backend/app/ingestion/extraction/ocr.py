"""OCR adapter interface.

Deliberately minimal in this milestone: scanned documents are DETECTED and
CLASSIFIED as requiring OCR, but no OCR engine is bundled. The adapter below
makes the required behavior explicit and lets a PaddleOCR-based provider be
added later without changing the pipeline or the database contract.

Requirements for a future implementation (documented contract):
- Input: original file bytes + detected MIME type.
- Output: the same ExtractionResult structure (pages with global char offsets,
  confidence per result, warnings).
- Arabic-capable engine required (e.g. PaddleOCR with Arabic model).
- OCR output is a DERIVED representation: it must be stored like any other
  extraction (never overwriting the original file), with its own checksum and
  confidence, and flagged as OCR-derived for human review.
"""

from app.ingestion.extraction.base import ExtractionFailure, ExtractionResult


class OcrProvider:
    """Protocol-style base class for OCR backends."""

    name = "ocr_base"
    supported_mime = "application/pdf"

    @property
    def version(self) -> str:  # pragma: no cover - overridden by implementations
        return "0"

    def extract(self, data: bytes, mime_type: str) -> ExtractionResult:
        raise NotImplementedError


class OcrUnavailableError(ExtractionFailure):
    """Raised when OCR is required but no OCR backend is configured."""

    def __init__(self) -> None:
        super().__init__(
            "document requires OCR but no OCR engine is configured; "
            "the original file is preserved and the document is flagged "
            "requires_ocr for manual review",
            code="OCR_UNAVAILABLE",
        )


class NullOcrProvider(OcrProvider):
    """Placeholder OCR adapter: always reports that OCR is unavailable.

    This makes the missing capability explicit and queryable (error code
    OCR_UNAVAILABLE) instead of silently skipping scanned documents.
    """

    name = "null_ocr"
    version = "null-1.0"

    def extract(self, data: bytes, mime_type: str) -> ExtractionResult:
        raise OcrUnavailableError()
