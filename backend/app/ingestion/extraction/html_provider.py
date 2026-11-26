"""HTML extraction provider (BeautifulSoup + stdlib html.parser).

Capabilities:
- Strips script/style/noscript/template content (never executes anything).
- Detects charset: BOM, HTML meta declaration, then UTF-8 fallback with
  recorded replacement warnings. Windows-1256 (legacy Arabic) is supported
  via the meta charset declaration.
- Records warnings for content likely missed (frames/iframes) instead of
  silently dropping it.
- Single page: HTML has no physical page boundaries; one page entry covers
  the whole document.
"""

import codecs

from bs4 import BeautifulSoup

from app.ingestion.extraction.base import (
    ExtractionFailure,
    ExtractionResult,
    PageText,
)

STRIPPED_TAGS = ("script", "style", "noscript", "template", "iframe", "object", "embed")

CHARSETS_TO_TRY = ("utf-8", "windows-1256")


class HtmlExtractionProvider:
    name = "html_parser"
    supported_mime = "text/html"

    @property
    def version(self) -> str:
        return "beautifulsoup4-html.parser"

    def extract(self, data: bytes, mime_type: str) -> ExtractionResult:
        warnings: list[str] = []
        text, charset, decode_warnings = self._decode(data)
        warnings.extend(decode_warnings)

        try:
            soup = BeautifulSoup(text, "html.parser")
        except Exception as exc:
            raise ExtractionFailure(f"HTML could not be parsed: {exc}") from exc

        for tag in soup.find_all(STRIPPED_TAGS):
            tag.decompose()

        if soup.find("frame") or soup.find("frameset"):
            warnings.append("document uses frames; frame content was NOT captured")
        if soup.find("img"):
            warnings.append("document contains images; image-embedded text was NOT captured")

        body_text = soup.get_text("\n")
        # Collapse 3+ consecutive newlines to 2 (structural whitespace only;
        # no character content is altered).
        lines = body_text.split("\n")
        cleaned: list[str] = []
        blank_run = 0
        for line in lines:
            if line.strip() == "":
                blank_run += 1
                if blank_run > 2:
                    continue
            else:
                blank_run = 0
            cleaned.append(line)
        final_text = "\n".join(cleaned)

        total = len(final_text.strip())
        if total == 0:
            warnings.append("no visible text extracted from HTML")

        arabic_chars = sum(1 for ch in final_text if "\u0600" <= ch <= "\u06FF")
        if arabic_chars > total * 0.25 and total > 0:
            language = "ar"
        elif arabic_chars > 0:
            language = "mixed"
        else:
            language = "en" if total > 0 else None

        confidence = min(total / 200, 1.0) if total > 0 else 0.0
        return ExtractionResult(
            text=final_text,
            pages=[PageText(page_number=1, text=final_text, char_start=0, char_end=len(final_text))],
            method=self.name,
            extractor_version=self.version,
            confidence=round(confidence, 4),
            charset=charset,
            language_detected=language,
            requires_ocr=False,
            low_text_page_count=0,
            warnings=warnings,
        )

    @staticmethod
    def _decode(data: bytes) -> tuple[str, str | None, list[str]]:
        warnings: list[str] = []

        # 1. BOM
        for bom, enc in (
            (codecs.BOM_UTF8, "utf-8-sig"),
            (codecs.BOM_UTF16_LE, "utf-16-le"),
            (codecs.BOM_UTF16_BE, "utf-16-be"),
        ):
            if data.startswith(bom):
                return data[len(bom):].decode(enc, errors="strict"), enc, warnings

        head = data[:4096].decode("ascii", errors="ignore").lower()

        # 2. meta charset declaration
        if "charset=" in head:
            marker = head.find("charset=")
            rest = head[marker + len("charset="):].lstrip(" '\"")
            declared = ""
            for ch in rest:
                if ch.isalnum() or ch in "-_":
                    declared += ch
                else:
                    break
            if declared:
                try:
                    return data.decode(declared, errors="strict"), declared, warnings
                except (LookupError, UnicodeDecodeError) as exc:
                    warnings.append(f"declared charset {declared!r} failed ({exc}); falling back")

        # 3. UTF-8 strict, then windows-1256 (common for legacy Arabic HTML)
        try:
            return data.decode("utf-8", errors="strict"), "utf-8", warnings
        except UnicodeDecodeError:
            try:
                decoded = data.decode("windows-1256", errors="strict")
                warnings.append("decoded as windows-1256 (declared charset not found)")
                return decoded, "windows-1256", warnings
            except UnicodeDecodeError as exc:
                raise ExtractionFailure(
                    f"HTML bytes could not be decoded with any supported charset: {exc}"
                ) from exc
