"""PyMuPDF-based text-PDF extraction provider.

Capabilities:
- Preserves page boundaries (per-page text with global char offsets).
- Preserves Arabic/English Unicode text as stored in the PDF text layer.
- Detects scanned PDFs: pages with very little text are flagged low_text and,
  if the majority of pages are low-text, the result requires_ocr=True.
- Records warnings instead of discarding unreadable content.

Scanned detection is heuristic: it flags PDFs whose text layer is missing or
sparse. A PDF with both images and a text layer is treated as a text PDF.
"""

import fitz  # PyMuPDF

from app.ingestion.extraction.base import (
    ExtractionFailure,
    ExtractionResult,
    PageText,
)

PAGE_SEPARATOR = "\x0c"
LOW_TEXT_THRESHOLD_CHARS = 32  # pages with fewer visible chars are low-text
REQUIRES_OCR_LOW_TEXT_RATIO = 0.5


class PyMuPDFExtractionProvider:
    name = "pymupdf_text"
    supported_mime = "application/pdf"

    def __init__(
        self,
        low_text_threshold: int = LOW_TEXT_THRESHOLD_CHARS,
        requires_ocr_ratio: float = REQUIRES_OCR_LOW_TEXT_RATIO,
    ) -> None:
        self.low_text_threshold = low_text_threshold
        self.requires_ocr_ratio = requires_ocr_ratio

    @property
    def version(self) -> str:
        return f"pymupdf-{fitz.version[0]}"

    def extract(self, data: bytes, mime_type: str) -> ExtractionResult:
        if not data.startswith(b"%PDF-") and not data.lstrip().startswith(b"%PDF-"):
            raise ExtractionFailure(
                "payload is not a PDF (missing %PDF- header)",
                code="INVALID_PDF",
            )
        try:
            doc = fitz.open(stream=data, filetype="pdf")
        except Exception as exc:  # untrusted input: any parser error is contained
            raise ExtractionFailure(
                f"PDF could not be opened: {exc}", code="INVALID_PDF"
            ) from exc

        warnings: list[str] = []
        pages: list[PageText] = []
        text_parts: list[str] = []
        cursor = 0
        low_text_pages = 0
        total_chars = 0
        arabic_chars = 0

        try:
            page_count = doc.page_count
            for i in range(page_count):
                try:
                    page = doc.load_page(i)
                    page_text = page.get_text("text")
                except Exception as exc:
                    warnings.append(f"page {i + 1}: extraction error: {exc}")
                    page_text = ""

                if text_parts:
                    # The separator belongs to the previous page's range.
                    text_parts.append(PAGE_SEPARATOR)
                    cursor += len(PAGE_SEPARATOR)

                start = cursor
                text_parts.append(page_text)
                cursor += len(page_text)

                visible = len(page_text.strip())
                low = visible < self.low_text_threshold
                if low:
                    low_text_pages += 1
                total_chars += visible
                arabic_chars += sum(1 for ch in page_text if "\u0600" <= ch <= "\u06FF")
                pages.append(
                    PageText(
                        page_number=i + 1,
                        text=page_text,
                        char_start=start,
                        char_end=cursor,
                        low_text=low,
                    )
                )
        finally:
            doc.close()

        full_text = "".join(text_parts)
        if page_count == 0:
            raise ExtractionFailure("PDF contains no pages", code="INVALID_PDF")

        text_pages = page_count - low_text_pages
        text_ratio = text_pages / page_count
        requires_ocr = text_ratio < self.requires_ocr_ratio
        if requires_ocr:
            warnings.append(
                f"{low_text_pages}/{page_count} pages have little or no text layer; "
                "document classified as scanned and requires OCR"
            )

        confidence = self._estimate_confidence(text_ratio, total_chars, arabic_chars, page_count)
        language = self._detect_language(arabic_chars, total_chars)

        return ExtractionResult(
            text=full_text,
            pages=pages,
            method=self.name,
            extractor_version=self.version,
            confidence=confidence,
            language_detected=language,
            requires_ocr=requires_ocr,
            low_text_page_count=low_text_pages,
            warnings=warnings,
        )

    @staticmethod
    def _estimate_confidence(
        text_ratio: float, total_chars: int, arabic_chars: int, page_count: int
    ) -> float:
        """Heuristic extraction confidence in [0, 1].

        It expresses how likely the extraction is complete/readable - it is
        NOT a legal-reliability measure and is always recorded as such.
        """
        if page_count == 0 or total_chars == 0:
            return 0.0
        ratio_score = text_ratio
        density = min(total_chars / (page_count * 300), 1.0)  # 300 chars/page nominal
        return round(min(0.4 * ratio_score + 0.6 * density, 1.0), 4)

    @staticmethod
    def _detect_language(arabic_chars: int, total_chars: int) -> str | None:
        if total_chars == 0:
            return None
        if arabic_chars > total_chars * 0.25:
            return "ar"
        if arabic_chars > 0:
            return "mixed"
        return "en"
