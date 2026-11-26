"""Synthetic test documents.

All documents here are FABRICATED FOR TESTS ONLY: they contain no real laws,
no real article numbers from real instruments, and no real legal texts.
Test content is deliberately generic ("Test Law", "Test article body").
"""

import fitz

ARABIC_FONT = "/usr/share/fonts/truetype/freefont/FreeSerif.ttf"

EN_PDF_TEXT_P1 = (
    "Test Law No. 15 of 2020\n"
    "\n"
    "Chapter 1 - General provisions\n"
    "\n"
    "Article 1: This is the first article of the test document.\n"
    "1. First numbered paragraph of article one.\n"
    "2. Second numbered paragraph of article one.\n"
    "Article 2: This is the second article of the test document.\n"
)
EN_PDF_TEXT_P2 = (
    "Chapter 2 - Special provisions\n"
    "\n"
    "Article 3: This is the third article, on page two.\n"
)

AR_HTML = """<!DOCTYPE html>
<html lang="ar">
<head>
<meta charset="utf-8">
<title>وثيقة اختبار</title>
<script>alert('never executed or stored');</script>
<style>body { color: red; }</style>
</head>
<body>
<h1>نظام اختبار</h1>
<p>المادة الأولى: هذا نص تجريبي للاختبار فقط.</p>
<p>المادة ٢: نص المادة الثانية مع تشكيل ومدّ.</p>
<p>Article 3: Mixed English paragraph.</p>
</body>
</html>
"""

# Arabic string with diacritics, tatweel, alef variants and Arabic-Indic digits.
AR_RICH_TEXT = "المَادَّةُ الأُولَى: تُعَدُّ هـــذه المُلاحَظات لأغراض الاختبار فقط، بأرقام مثل ١٢٣٤٥."
AR_EXPECTED_NORMALIZED_CORE = "المادة الاولى"


def make_pdf_en_bytes() -> bytes:
    doc = fitz.open()
    page1 = doc.new_page()
    page1.insert_text((72, 72), EN_PDF_TEXT_P1, fontsize=11, fontname="helv")
    page2 = doc.new_page()
    page2.insert_text((72, 72), EN_PDF_TEXT_P2, fontsize=11, fontname="helv")
    data = doc.tobytes()
    doc.close()
    return data


def make_pdf_arabic_bytes() -> bytes:
    """Synthetic Arabic text-layer PDF.

    PyMuPDF's insert_text applies bidi ordering: it writes glyphs in visual
    (left-to-right) order for RTL strings, so extraction returns the text in
    VISUAL order (reversed) when the logical string is inserted directly.
    Real official PDFs are produced by publishing software whose ToUnicode
    maps extract in LOGICAL order - which is what LEXORA must handle.
    To reproduce that with a synthetic fixture, each line is REVERSED before
    insertion; bidi then writes visual glyphs that extract back as the
    original logical string.
    NOTE: lines must not end in neutral punctuation (bidi relocates it), so
    fixture lines end with letters or ':' only.
    """
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    y = 72
    for line in (
        "نظام اختبار لأغراض الفحص فقط",
        "المادة الأولى: نص تجريبي لا يمثل أي قانون حقيقي",
        "المادة الثانية: نص تجريبي إضافي",
        "المادة ٣: نص تجريبي بأرقام عربية",
    ):
        page.insert_text(
            (60, y), line[::-1], fontsize=12, fontfile=ARABIC_FONT, fontname="freeserif"
        )
        y += 24
    data = doc.tobytes()
    doc.close()
    return data


def make_scanned_pdf_bytes() -> bytes:
    """A PDF whose pages are images only (no text layer)."""
    src = fitz.open()
    pix = src.new_page().get_pixmap(dpi=60)
    src.close()
    doc = fitz.open()
    page = doc.new_page(width=pix.width, height=pix.height)
    page.insert_image(page.rect, pixmap=pix)
    data = doc.tobytes()
    doc.close()
    return data


def make_html_en_bytes() -> bytes:
    html = (
        "<!DOCTYPE html><html><head><title>Test</title>"
        "<script>var x = 1;</script><style>p{}</style></head>"
        "<body><h1>Test Regulation</h1>"
        "<p>Article 1: Body of first article.</p>"
        "<p>1. First paragraph body.</p>"
        "<p>Article 2: Body of second article.</p>"
        "</body></html>"
    )
    return html.encode("utf-8")


def make_html_arabic_bytes() -> bytes:
    return AR_HTML.encode("utf-8")


def make_html_cp1256_bytes() -> bytes:
    html = (
        "<!DOCTYPE html><html><head>"
        '<meta http-equiv="Content-Type" content="text/html; charset=windows-1256">'
        "</head><body><p>المادة الأولى: نص تجريبي بترميز قديم</p></body></html>"
    )
    return html.encode("windows-1256")


def make_html_rich_arabic_bytes() -> bytes:
    return f"<html><body><p>{AR_RICH_TEXT}</p></body></html>".encode()


def make_garbage_bytes() -> bytes:
    return b"\x00\x01\x02not-a-document\x00\xff" * 10


def make_fake_pdf_bytes() -> bytes:
    """Claims to be a PDF by header but is not parseable."""
    return b"%PDF-1.7\nthis is not a real pdf body\x00\x00"
