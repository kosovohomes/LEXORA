"""Request/response schemas for the internal ingestion API.

Every response that carries document content exposes verification_status and
pipeline_status; the API never presents content as legally authoritative
(verification is a separate human/admin process).
"""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, Field


# --- requests --------------------------------------------------------------
class RegisterDocumentRequest(BaseModel):
    jurisdiction_id: UUID
    source_id: UUID
    document_type: str = Field(default="other", max_length=50)
    title_ar: str | None = Field(default=None, max_length=1000)
    title_en: str | None = Field(default=None, max_length=1000)
    document_number: str | None = Field(default=None, max_length=100)
    document_year: int | None = Field(default=None, ge=1800, le=2100)
    issuing_authority: str | None = Field(default=None, max_length=255)
    language: str = Field(default="ar", max_length=10)
    notes: str | None = Field(default=None, max_length=5000)


class FileUploadMetadata(BaseModel):
    source_url: str | None = Field(default=None, max_length=2048)
    retrieved_at: datetime | None = None
    file_role: str = Field(default="original", max_length=20)


# --- responses -------------------------------------------------------------
class ErrorInfo(BaseModel):
    model_config = {"from_attributes": True}

    error_code: str
    message: str
    detail: dict | None = None


class ProcessingErrorOut(ErrorInfo):
    id: UUID
    stage: str
    is_recoverable: bool
    created_at: datetime


class ProcessingJobOut(BaseModel):
    model_config = {"from_attributes": True}

    id: UUID
    job_type: str
    status: str
    started_at: datetime | None = None
    finished_at: datetime | None = None
    detail: dict | None = None


class LegalDocumentOut(BaseModel):
    id: UUID
    jurisdiction_id: UUID
    source_id: UUID
    document_type: str
    title_ar: str | None = None
    title_en: str | None = None
    document_number: str | None = None
    document_year: int | None = None
    issuing_authority: str | None = None
    publication_date: date | None = None
    publication_date_verified: bool = False
    effective_date: date | None = None
    effective_date_verified: bool = False
    repeal_date: date | None = None
    repeal_date_verified: bool = False
    legal_status: str
    language: str
    verification_status: str
    pipeline_status: str
    created_at: datetime
    updated_at: datetime
    file_count: int | None = None

    model_config = {"from_attributes": True}


class DocumentFileOut(BaseModel):
    id: UUID
    legal_document_id: UUID
    file_role: str
    storage_backend: str
    storage_key: str
    original_filename: str | None = None
    mime_type_detected: str
    mime_type_declared: str | None = None
    file_size_bytes: int
    sha256_hex: str
    checksum_algorithm: str
    source_url: str | None = None
    retrieved_at: datetime | None = None
    received_at: datetime
    is_immutable: bool

    model_config = {"from_attributes": True}


class ExtractionOut(BaseModel):
    id: UUID
    document_file_id: UUID
    extraction_method: str
    extractor_version: str
    status: str
    confidence: float | None = None
    charset: str | None = None
    language_detected: str | None = None
    page_count: int | None = None
    low_text_page_count: int | None = None
    text_original: str | None = None
    text_sha256: str | None = None
    error_summary: str | None = None
    warnings: list | dict | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class NormalizationOut(BaseModel):
    id: UUID
    document_extraction_id: UUID
    profile_name: str
    profile_version: str
    is_lossy: bool
    text_normalized_sha256: str
    transform_counts: dict | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class NormalizationDetailOut(NormalizationOut):
    text_normalized: str


class SegmentOut(BaseModel):
    id: UUID
    document_extraction_id: UUID
    document_version_id: UUID | None = None
    parent_segment_id: UUID | None = None
    segment_type: str
    segment_number: str | None = None
    ordinal: int
    heading: str | None = None
    text_original: str | None = None
    text_normalized: str | None = None
    char_start: int
    char_end: int
    page_start: int | None = None
    page_end: int | None = None
    match_confidence: float | None = None
    needs_review: bool
    language: str | None = None

    model_config = {"from_attributes": True}


class RegisterDocumentResponse(BaseModel):
    document: LegalDocumentOut


class UploadFileResponse(BaseModel):
    document: LegalDocumentOut
    file: DocumentFileOut
    extraction: ExtractionOut | None = None
    normalization: NormalizationOut | None = None
    segment_count: int = 0
    needs_review_segment_count: int = 0
    processing_errors: list[ProcessingErrorOut] = []


class DocumentStatusResponse(BaseModel):
    document: LegalDocumentOut
    files: list[DocumentFileOut] = []
    jobs: list[ProcessingJobOut] = []
    errors: list[ProcessingErrorOut] = []
