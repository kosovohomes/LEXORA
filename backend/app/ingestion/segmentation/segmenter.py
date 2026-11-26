"""Legal-structure segmentation (articles, sections/chapters, paragraphs).

Approach:
- Line-anchored regex patterns for Arabic and English legal numbering
  (line-start anchoring prevents false splits on in-text cross references
  such as "وفق المادة 5").
- Arabic ordinal words (المادة الأولى ...) are mapped via a table; unknown
  ordinal shapes are captured but flagged needs_review.
- Hierarchy is built with a level stack: chapter/section > article > paragraph.
- Every segment stores exact char_start/char_end offsets into the extraction
  text plus page attribution derived from extractor page ranges.

This module is heuristic BY DESIGN and reports per-segment confidence; it is
an aid for reviewers and retrieval, never a source of legal truth. Article
numbers are captured AS PRINTED (segment_number), never invented.
"""

import re
from dataclasses import dataclass, field

from app.domain.enums import SegmentType
from app.ingestion.extraction.base import ExtractionResult

NEEDS_REVIEW_THRESHOLD = 0.7

# --- Arabic ordinal tables (as commonly printed in instruments) ---
AR_ARTICLE_ORDINALS = {
    "الأولى": "1", "الثانية": "2", "الثالثة": "3", "الرابعة": "4",
    "الخامسة": "5", "السادسة": "6", "السابعة": "7", "الثامنة": "8",
    "التاسعة": "9", "العاشرة": "10",
    "الحادية عشرة": "11", "الثانية عشرة": "12", "الثالثة عشرة": "13",
    "الرابعة عشرة": "14", "الخامسة عشرة": "15", "السادسة عشرة": "16",
    "السابعة عشرة": "17", "الثامنة عشرة": "18", "التاسعة عشرة": "19",
    "العشرون": "20", "الثلاثون": "30", "الأربعون": "40", "الخمسون": "50",
}
AR_SECTION_ORDINALS = {
    "الأول": "1", "الثاني": "2", "الثالث": "3", "الرابع": "4",
    "الخامس": "5", "السادس": "6", "السابع": "7", "الثامن": "8",
    "التاسع": "9", "العاشر": "10", "الأخير": None,
}
AR_REPEATED = ("مكرر", "مكررا", "مكررًا")

AR_NUM = r"[0-9\u0660-\u0669]{1,4}"
AR_WORD_SEQ = r"[\u0621-\u064A]{2,}(?:\s+[\u0621-\u064A]{2,}){0,3}"

RE_ARTICLE_AR = re.compile(
    rf"^\s*المادة\s+(?P<num>\(?({AR_NUM}|{AR_WORD_SEQ})\)?)\s*(?P<sep>[:\-–—])?\s*(?P<rest>\S.*)?$"
)
RE_ARTICLE_EN = re.compile(
    r"^\s*Article\s+(?P<num>\(?[0-9]{1,4}\)?)\s*(?P<sep>[:\-–—])?\s*(?P<rest>\S.*)?$",
    re.IGNORECASE,
)
RE_SECTION_AR = re.compile(
    rf"^\s*(?P<word>الباب|القسم|الفصل)\s+(?P<num>\(?({AR_NUM}|{AR_WORD_SEQ})\)?)\s*(?P<rest>\S.*)?$"
)
RE_SECTION_EN = re.compile(
    r"^\s*(?P<word>Chapter|Part)\s+(?P<num>[0-9]{1,3}|[IVXLCivxlc]{1,6}|[A-Z])\b\.?\s*(?P<rest>\S.*)?$"
)
RE_PARAGRAPH_AR = re.compile(rf"^\s*(?P<num>\(?({AR_NUM})\)?)\s*[\.\)\-–]\s+\S")
RE_PARAGRAPH_EN = re.compile(r"^\s*(?P<num>\(?[0-9]{1,2}\)?)\s*[\.\)\-–]\s+\S")


@dataclass
class RawSegment:
    segment_type: str
    ordinal: int
    char_start: int
    char_end: int
    segment_number: str | None = None
    number_is_mapped: bool = False  # ordinal words mapped to a number
    heading: str | None = None
    confidence: float = 1.0
    needs_review: bool = False
    parent: "RawSegment | None" = None
    page_start: int | None = None
    page_end: int | None = None
    language: str | None = None
    children: list["RawSegment"] = field(default_factory=list)


@dataclass
class SegmentationOutput:
    root: RawSegment | None
    segments: list[RawSegment]
    needs_review_count: int
    page_count: int


def _detect_language(text: str) -> str | None:
    arabic = sum(1 for ch in text if "\u0600" <= ch <= "\u06FF")
    latin = sum(1 for ch in text if ch.isascii() and ch.isalpha())
    if arabic == 0 and latin == 0:
        return None
    if arabic > latin:
        return "ar"
    if latin > arabic:
        return "en"
    return "mixed"


def _page_for_offset(pages, offset: int) -> int | None:
    """Map a global char offset to its 1-based page number.

    The last page's range is treated as extending to end-of-text so offsets
    on the final page resolve correctly even when its char_end is exact.
    """
    if not pages:
        return None
    for page in pages:
        if page.char_start <= offset < page.char_end:
            return page.page_number
    return pages[-1].page_number


def _classify_line(line: str) -> tuple[str, str | None, bool, float, str | None] | None:
    """Return (kind, number, number_is_mapped, confidence, heading) or None."""
    m = RE_ARTICLE_AR.match(line)
    if m:
        num = m.group("num").strip("()")
        mapped = False
        confidence = 0.9
        number: str | None = num
        if not re.fullmatch(AR_NUM, num):
            base = num
            repeated = False
            for suffix in AR_REPEATED:
                if base.endswith(" " + suffix) or base.endswith(suffix):
                    repeated = True
                    base = base[: -len(suffix)].strip()
                    break
            if base in AR_ARTICLE_ORDINALS:
                mapped_number = AR_ARTICLE_ORDINALS[base]
                if mapped_number is not None:
                    number = mapped_number + ("+repeated" if repeated else "")
                    mapped = True
                    confidence = 0.7
            else:
                number = num
                confidence = 0.5
        heading = m.group("rest").strip() if m.group("rest") else None
        return SegmentType.ARTICLE, number, mapped, confidence, heading

    m = RE_ARTICLE_EN.match(line)
    if m:
        number = m.group("num").strip("()")
        heading = m.group("rest").strip() if m.group("rest") else None
        return SegmentType.ARTICLE, number, False, 0.9, heading

    m = RE_SECTION_AR.match(line)
    if m:
        num = m.group("num").strip("()")
        mapped = False
        confidence = 0.9
        number: str | None = num
        if not re.fullmatch(AR_NUM, num):
            if num in AR_SECTION_ORDINALS:
                mapped = True
                confidence = 0.7
            else:
                confidence = 0.5
        heading = m.group("rest").strip() if m.group("rest") else None
        return SegmentType.SECTION, number, mapped, confidence, heading

    m = RE_SECTION_EN.match(line)
    if m:
        heading = m.group("rest").strip() if m.group("rest") else None
        return SegmentType.SECTION, m.group("num"), False, 0.9, heading

    m = RE_PARAGRAPH_AR.match(line) or RE_PARAGRAPH_EN.match(line)
    if m:
        number = m.group("num").strip("()")
        return SegmentType.PARAGRAPH, number, False, 0.85, None

    return None


_LEVELS = {
    SegmentType.SECTION: 1,
    SegmentType.ARTICLE: 2,
    SegmentType.PARAGRAPH: 3,
}


def segment_extraction(result: ExtractionResult) -> SegmentationOutput:
    """Segment extraction text into a hierarchy of legal-structure segments."""
    text = result.text
    pages = result.pages

    # Collect structural markers with line offsets.
    markers: list[tuple[int, int, str, str | None, bool, float, str | None]] = []
    cursor = 0
    for line in text.splitlines(keepends=True):
        line_stripped = line.rstrip("\n\r")
        classification = _classify_line(line_stripped)
        if classification is not None:
            kind, number, mapped, confidence, heading = classification
            markers.append((cursor, cursor + len(line_stripped), kind, number, mapped, confidence, heading))
        cursor += len(line)

    segments: list[RawSegment] = []
    ordinal = 0
    needs_review_count = 0

    # Root segment spanning the whole extraction.
    ordinal += 1
    root = RawSegment(
        segment_type=SegmentType.DOCUMENT,
        ordinal=ordinal,
        char_start=0,
        char_end=len(text),
        confidence=1.0,
        language=_detect_language(text),
    )
    if pages:
        root.page_start = pages[0].page_number
        root.page_end = pages[-1].page_number
    segments.append(root)

    stack: list[RawSegment] = []
    prev_article_number: int | None = None

    for i, (start, _end, kind, number, mapped, confidence, heading) in enumerate(markers):
        seg_end = markers[i + 1][0] if i + 1 < len(markers) else len(text)
        ordinal += 1
        seg = RawSegment(
            segment_type=kind,
            ordinal=ordinal,
            char_start=start,
            char_end=seg_end,
            segment_number=number,
            number_is_mapped=mapped,
            heading=heading,
            confidence=confidence,
            language=_detect_language(text[start:seg_end]),
        )
        if pages:
            seg.page_start = _page_for_offset(pages, start)
            seg.page_end = _page_for_offset(pages, max(start, seg_end - 1))

        # Monotonicity heuristic for numeric article numbers.
        if kind == SegmentType.ARTICLE and number is not None and not mapped:
            try:
                n = int(number)
            except ValueError:
                n = None
            if n is not None:
                if prev_article_number is not None and n < prev_article_number:
                    seg.confidence = min(seg.confidence, 0.5)
                prev_article_number = n

        if seg.confidence < NEEDS_REVIEW_THRESHOLD:
            needs_review_count += 1
            seg.needs_review = True

        # Attach into hierarchy via level stack.
        level = _LEVELS.get(kind, 4)
        while stack and _LEVELS.get(stack[-1].segment_type, 4) >= level:
            stack.pop()
        if stack:
            seg.parent = stack[-1]
            stack[-1].children.append(seg)
        else:
            seg.parent = root
            root.children.append(seg)
        stack.append(seg)
        segments.append(seg)

    return SegmentationOutput(
        root=root,
        segments=segments,
        needs_review_count=needs_review_count,
        page_count=len(pages),
    )
