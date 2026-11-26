"""Import all model modules so Base.metadata is complete (Alembic, tests)."""

from app.models.document import (
    DocumentExtraction,
    DocumentFile,
    DocumentNormalization,
    DocumentSegment,
    DocumentVersion,
    LegalDocument,
)
from app.models.processing import DocumentProcessingError, DocumentProcessingJob
from app.models.reference import Jurisdiction, Source

__all__ = [
    "DocumentExtraction",
    "DocumentFile",
    "DocumentNormalization",
    "DocumentProcessingError",
    "DocumentProcessingJob",
    "DocumentSegment",
    "DocumentVersion",
    "Jurisdiction",
    "LegalDocument",
    "Source",
]
