"""Segmentation tests: legal structure patterns, hierarchy, page/char anchors."""

from app.domain.enums import SegmentType
from app.ingestion.extraction.base import ExtractionResult, PageText
from app.ingestion.extraction.pdf_provider import PyMuPDFExtractionProvider
from app.ingestion.segmentation.segmenter import (
    NEEDS_REVIEW_THRESHOLD,
    segment_extraction,
)
from tests.synthetic.make_docs import make_pdf_arabic_bytes, make_pdf_en_bytes


def _extract_en():
    return PyMuPDFExtractionProvider().extract(make_pdf_en_bytes(), "application/pdf")


def _extract_ar():
    return PyMuPDFExtractionProvider().extract(make_pdf_arabic_bytes(), "application/pdf")


class TestEnglishSegmentation:
    def test_document_root_created(self):
        result = _extract_en()
        out = segment_extraction(result)
        assert out.segments[0].segment_type == SegmentType.DOCUMENT
        root = out.root
        assert root.char_start == 0
        assert root.char_end == len(result.text)

    def test_articles_and_paragraphs_detected(self):
        out = segment_extraction(_extract_en())
        articles = [s for s in out.segments if s.segment_type == SegmentType.ARTICLE]
        paragraphs = [s for s in out.segments if s.segment_type == SegmentType.PARAGRAPH]
        assert len(articles) == 3
        assert [a.segment_number for a in articles] == ["1", "2", "3"]
        assert len(paragraphs) == 2
        assert [p.segment_number for p in paragraphs] == ["1", "2"]

    def test_chapter_detected(self):
        out = segment_extraction(_extract_en())
        sections = [s for s in out.segments if s.segment_type == SegmentType.SECTION]
        assert len(sections) == 2
        assert {s.segment_number for s in sections} == {"1", "2"}

    def test_hierarchy_paragraphs_belong_to_article(self):
        out = segment_extraction(_extract_en())
        articles = {s.segment_number: s for s in out.segments if s.segment_type == SegmentType.ARTICLE}
        paragraphs = [s for s in out.segments if s.segment_type == SegmentType.PARAGRAPH]
        for p in paragraphs:
            assert p.parent is not None
            assert p.parent.segment_type == SegmentType.ARTICLE
            assert p.parent is articles["1"]

    def test_char_offsets_slice_back_to_exact_text(self):
        result = _extract_en()
        out = segment_extraction(result)
        for seg in out.segments:
            assert result.text[seg.char_start:seg.char_end]  # non-empty range
            # Article heading line is at the start of its range.
            first_line = result.text[seg.char_start:seg.char_end].split("\n")[0]
            if seg.segment_type == SegmentType.ARTICLE:
                assert first_line.strip().startswith("Article")

    def test_page_attribution(self):
        result = _extract_en()
        out = segment_extraction(result)
        articles = {s.segment_number: s for s in out.segments if s.segment_type == SegmentType.ARTICLE}
        assert articles["1"].page_start == 1
        assert articles["3"].page_start == 2
        assert articles["1"].page_end == 1 or articles["1"].page_end == 2


class TestArabicSegmentation:
    def test_arabic_articles_detected(self):
        out = segment_extraction(_extract_ar())
        articles = [s for s in out.segments if s.segment_type == SegmentType.ARTICLE]
        # المادة الأولى (mapped), المادة الثانية (mapped), المادة ٣ (numeric)
        assert len(articles) == 3
        assert articles[0].segment_number == "1"
        assert articles[0].number_is_mapped is True
        assert articles[1].segment_number == "2"
        assert articles[1].number_is_mapped is True
        assert articles[2].segment_number == "٣"
        assert articles[2].number_is_mapped is False

    def test_arabic_text_slices_preserve_original(self):
        result = _extract_ar()
        out = segment_extraction(result)
        art1 = next(
            s for s in out.segments
            if s.segment_type == SegmentType.ARTICLE and s.segment_number == "1"
        )
        text = result.text[art1.char_start:art1.char_end]
        assert "المادة الأولى" in text
        assert "نص تجريبي لا يمثل أي قانون حقيقي" in text

    def test_language_detection_arabic(self):
        out = segment_extraction(_extract_ar())
        assert out.root.language == "ar"


class TestSafetyAndConfidence:
    def test_cross_reference_not_segmented(self):
        """In-text references like 'وفقاً للمادة 5' must not create articles."""
        text = (
            "This is body text.\n"
            "وفقاً لأحكام المادة ٥ من القانون الاختباري\n"
            "More body text.\n"
            "Article 2: Real article.\n"
        )
        result = ExtractionResult(
            text=text,
            pages=[PageText(1, text, 0, len(text))],
            method="manual",
            extractor_version="test",
        )
        out = segment_extraction(result)
        articles = [s for s in out.segments if s.segment_type == SegmentType.ARTICLE]
        assert len(articles) == 1
        assert articles[0].segment_number == "2"

    def test_low_confidence_segments_flagged(self):
        text = "المادة العاشرة والخمسون: unknown ordinal shape\n"
        result = ExtractionResult(
            text=text,
            pages=[PageText(1, text, 0, len(text))],
            method="manual",
            extractor_version="test",
        )
        out = segment_extraction(result)
        flagged = [s for s in out.segments if s.needs_review]
        assert len(flagged) >= 1
        assert all(s.confidence < NEEDS_REVIEW_THRESHOLD for s in flagged)

    def test_ordinal_map_for_known_words(self):
        text = "المادة العاشرة: نص اختبار\n"
        result = ExtractionResult(
            text=text,
            pages=[PageText(1, text, 0, len(text))],
            method="manual",
            extractor_version="test",
        )
        out = segment_extraction(result)
        articles = [s for s in out.segments if s.segment_type == SegmentType.ARTICLE]
        assert articles[0].segment_number == "10"
        assert articles[0].number_is_mapped is True
        assert not articles[0].needs_review

    def test_ordinal_uniqueness(self):
        out = segment_extraction(_extract_en())
        ordinals = [s.ordinal for s in out.segments]
        assert len(ordinals) == len(set(ordinals))
        assert ordinals == sorted(ordinals)
