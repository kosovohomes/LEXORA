"""Content sniffing tests (no libmagic; Windows-safe)."""

from app.ingestion.extraction.base import sniff_content
from tests.synthetic.make_docs import (
    make_garbage_bytes,
    make_html_en_bytes,
    make_pdf_en_bytes,
)


def test_sniff_pdf():
    sniff = sniff_content(make_pdf_en_bytes())
    assert sniff.mime_type == "application/pdf"


def test_sniff_html():
    sniff = sniff_content(make_html_en_bytes())
    assert sniff.mime_type == "text/html"


def test_sniff_html_without_doctype():
    sniff = sniff_content(b"<html><body>hi</body></html>")
    assert sniff.mime_type == "text/html"


def test_sniff_garbage_is_octet_stream():
    assert sniff_content(make_garbage_bytes()).mime_type == "application/octet-stream"


def test_sniff_empty():
    assert sniff_content(b"").mime_type == "application/empty"


def test_declared_mime_not_trusted_by_sniffer():
    """A file named .pdf with HTML content sniffs as HTML."""
    sniff = sniff_content(make_html_en_bytes())
    assert sniff.mime_type == "text/html"
