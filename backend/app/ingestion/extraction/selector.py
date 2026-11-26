"""Extraction provider registry and selection.

The pipeline asks the selector for a provider based on the SNIFFED content
type (never the user-declared MIME). Adding a new format later (e.g. DOCX)
means registering a new provider here - no pipeline changes.
"""

from app.ingestion.extraction.base import (
    ExtractionFailure,
    ExtractionResult,
    SniffResult,
    sniff_content,
)
from app.ingestion.extraction.html_provider import HtmlExtractionProvider
from app.ingestion.extraction.pdf_provider import PyMuPDFExtractionProvider


class ExtractionSelector:
    """Chooses an extraction provider by sniffed content type."""

    def __init__(self, providers: list | None = None) -> None:
        # Preference order = registration order.
        self._providers: list = providers if providers is not None else [
            PyMuPDFExtractionProvider(),
            HtmlExtractionProvider(),
        ]

    def select(self, sniff: SniffResult) -> object:
        for provider in self._providers:
            if getattr(provider, "supported_mime", None) == sniff.mime_type:
                return provider
        raise ExtractionFailure(
            f"no extraction provider for content type {sniff.mime_type} ({sniff.description})",
            code="UNSUPPORTED_FILE_TYPE",
        )

    def extract(self, data: bytes) -> ExtractionResult:
        """Sniff and extract in one step (the pipeline entry point)."""
        sniff = sniff_content(data)
        provider = self.select(sniff)
        return provider.extract(data, sniff.mime_type)
