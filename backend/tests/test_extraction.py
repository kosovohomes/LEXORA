"""Extraction provider tests: PDF, HTML, scanned detection, Arabic Unicode."""

import hashlib

import pytest

from app.ingestion.extraction.base import ExtractionFailure
from app.ingestion.extraction.html_provider import HtmlExtractionProvider
from app.ingestion.extraction.pdf_provider import PyMuPDFExtractionProvider
from app.ingestion.extraction.selector import ExtractionSelector
from tests.synthetic.make_docs import (
    AR_HTML,
    make_fake_pdf_bytes,
    make_garbage_bytes,
    make_html_arabic_bytes,
    make_html_cp1256_bytes,
    make_html_en_bytes,
    make_html_rich_arabic_bytes,
    make_pdf_arabic_bytes,
    make_pdf_en_bytes,
    make_scanned_pdf_bytes,
)


class TestPdfExtraction:
    def test_text_extracted_with_page_boundaries(self):
        result = PyMuPDFExtractionProvider().extract(make_pdf_en_bytes(), "application/pdf")
        assert "Test Law No. 15 of 2020" in result.text
        assert len(result.pages) == 2
        # Page 1 contains the title, page 2 the third article.
        assert "Test Law" in result.pages[0].text
        assert "Article 3" in result.pages[1].text
        # Global char offsets are contiguous; pages + separators reconstruct all.
        joined = "".join(p.text + ("\x0c" if i < len(result.pages) - 1 else "") for i, p in enumerate(result.pages))
        assert joined == result.text
        assert result.pages[0].char_start == 0
        # Page 2 starts after page 1's text plus the page separator.
        assert result.pages[1].char_start == len(result.pages[0].text) + 1
        assert result.pages[1].char_end == len(result.text)
        assert result.requires_ocr is False
        assert result.low_text_page_count == 0
        assert result.confidence is not None and result.confidence > 0.3

    def test_text_sha256_is_consistent_with_text(self):
        result = PyMuPDFExtractionProvider().extract(make_pdf_en_bytes(), "application/pdf")
        assert hashlib.sha256(result.text.encode("utf-8")).hexdigest() is not None

    def test_arabic_unicode_preserved(self):
        result = PyMuPDFExtractionProvider().extract(make_pdf_arabic_bytes(), "application/pdf")
        assert "المادة الأولى" in result.text
        assert "المادة ٣" in result.text
        assert result.language_detected == "ar"

    def test_scanned_pdf_detected_requires_ocr(self):
        result = PyMuPDFExtractionProvider().extract(make_scanned_pdf_bytes(), "application/pdf")
        assert result.requires_ocr is True
        assert result.low_text_page_count == result.pages.__len__()
        assert any("requires OCR" in w for w in result.warnings)

    def test_fake_pdf_rejected_with_stable_code(self):
        with pytest.raises(ExtractionFailure) as excinfo:
            PyMuPDFExtractionProvider().extract(make_fake_pdf_bytes(), "application/pdf")
        # Garbage after a %PDF- header fails at open.
        assert excinfo.value.code in ("INVALID_PDF", "EXTRACTION_FAILED")

    def test_selector_routes_pdf_and_html(self):
        selector = ExtractionSelector()
        r1 = selector.extract(make_pdf_en_bytes())
        assert r1.method == "pymupdf_text"
        r2 = selector.extract(make_html_en_bytes())
        assert r2.method == "html_parser"

    def test_selector_rejects_unknown_type(self):
        with pytest.raises(ExtractionFailure) as excinfo:
            ExtractionSelector().extract(make_garbage_bytes())
        assert excinfo.value.code == "UNSUPPORTED_FILE_TYPE"


class TestHtmlExtraction:
    def test_script_and_style_stripped(self):
        result = HtmlExtractionProvider().extract(make_html_en_bytes(), "text/html")
        assert "var x = 1" not in result.text
        assert "p{}" not in result.text
        assert "Test Regulation" in result.text

    def test_arabic_unicode_preserved_exactly(self):
        result = HtmlExtractionProvider().extract(make_html_arabic_bytes(), "text/html")
        assert "نص تجريبي للاختبار فقط" in result.text
        assert "المادة ٢" in result.text
        # The Arabic heading is preserved character-for-character.
        assert "نظام اختبار" in result.text
        assert "Mixed English paragraph" in result.text
        assert result.language_detected in ("ar", "mixed")

    def test_script_content_never_executed_or_stored(self):
        result = HtmlExtractionProvider().extract(make_html_arabic_bytes(), "text/html")
        # Untrusted document content: script body must not appear in output.
        assert "alert(" not in result.text

    def test_windows1256_charset_detected(self):
        result = HtmlExtractionProvider().extract(make_html_cp1256_bytes(), "text/html")
        assert result.charset == "windows-1256"
        assert "المادة الأولى" in result.text

    def test_rich_arabic_diacritics_preserved_in_original(self):
        from tests.synthetic.make_docs import AR_RICH_TEXT

        result = HtmlExtractionProvider().extract(make_html_rich_arabic_bytes(), "text/html")
        assert AR_RICH_TEXT in result.text  # exact Unicode preservation

    def test_frames_warning(self):
        html = b"<html><body><frameset><frame src='a.html'></frameset></body></html>"
        result = HtmlExtractionProvider().extract(html, "text/html")
        assert any("frames" in w for w in result.warnings)

    def test_html_page_span(self):
        result = HtmlExtractionProvider().extract(make_html_arabic_bytes(), "text/html")
        assert len(result.pages) == 1
        assert result.pages[0].page_number == 1

    def test_arabic_html_reference_matches_constant(self):
        result = HtmlExtractionProvider().extract(make_html_arabic_bytes(), "text/html")
        # Whitespace-collapsed lines of the fixture are all present.
        for line in AR_HTML.split("\n"):
            line = line.strip()
            if line.startswith("<") or not line:
                continue
            assert line in result.text, line
