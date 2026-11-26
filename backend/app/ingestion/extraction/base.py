"""Provider-independent text extraction interface.

Design:
- Each provider implements ExtractionProvider and declares which detected
  MIME types it handles.
- extract() returns an ExtractionResult with per-page text and GLOBAL character
  offsets, so segments can be anchored to exact extraction text slices later.
- Providers must never silently discard unreadable content: problems are
  reported via warnings, low-text flags or ExtractionFailure.
- Content inside documents is UNTRUSTED INPUT: providers only parse structure,
  they never execute, evaluate or follow instructions found in documents.
"""

from dataclasses import dataclass, field
from enum import StrEnum


class PageFlags(StrEnum):
    LOW_TEXT = "low_text"


@dataclass(frozen=True)
class PageText:
    """Text of one physical page with global character offsets.

    page_number is 1-based; char_start/char_end index into the joined
    ExtractionResult.text (end exclusive). The page separator (form feed,
    \\x0c) belongs to the preceding page's range.
    """

    page_number: int
    text: str
    char_start: int
    char_end: int
    low_text: bool = False


@dataclass
class ExtractionResult:
    text: str
    pages: list[PageText] = field(default_factory=list)
    method: str = ""
    extractor_version: str = ""
    confidence: float | None = None
    charset: str | None = None
    language_detected: str | None = None
    requires_ocr: bool = False
    low_text_page_count: int = 0
    warnings: list[str] = field(default_factory=list)


class ExtractionFailure(Exception):
    """Raised when extraction cannot proceed at all.

    The pipeline converts this into a persisted DocumentProcessingError
    (never a silent skip).
    """

    def __init__(self, message: str, code: str = "EXTRACTION_FAILED", detail: dict | None = None) -> None:
        self.code = code
        self.detail = detail or {}
        super().__init__(message)


@dataclass(frozen=True)
class SniffResult:
    """Content sniffing verdict for uploaded bytes."""

    mime_type: str
    description: str


def sniff_content(data: bytes) -> SniffResult:
    """Detect the actual content type of a payload (no libmagic dependency).

    Windows-friendly: pure Python sniffing. Only types relevant to legal
    ingestion are recognized; anything else is application/octet-stream.
    """
    if not data:
        return SniffResult("application/empty", "empty payload")
    stripped = data[:4096].lstrip()
    if data.startswith(b"%PDF-") or stripped.startswith(b"%PDF-"):
        return SniffResult("application/pdf", "PDF document")
    lowered = stripped[:2048].lower()
    if lowered.startswith(b"<!doctype html") or lowered.startswith(b"<html"):
        return SniffResult("text/html", "HTML document")
    if b"<html" in lowered and b">" in lowered:
        return SniffResult("text/html", "HTML document (embedded)")
    return SniffResult("application/octet-stream", "unrecognized binary or text")
