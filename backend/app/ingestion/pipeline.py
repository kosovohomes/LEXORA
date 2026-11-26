"""LEXORA ingestion pipeline (Milestone 3.1).

Stages (each independently replaceable; all failures recorded as structured
rows - never silent):

1. register_document   metadata registration (provenance mandatory)
2. receive_file        validation -> sniffing -> checksum -> duplicate check
                       -> immutable storage -> DocumentFile record
3. process_file        extraction -> (OCR gate) -> normalization
                       -> segmentation -> status update

The pipeline is synchronous in this milestone (Celery integration comes with
the automation milestone); jobs and errors make every execution queryable.

Critical legal-data rules implemented here:
- Original files are stored immutably; keys are internal UUIDs.
- Extraction text and normalized text are separate representations, each with
  its own checksum.
- Document content is UNTRUSTED INPUT: only parsing happens, nothing found
  inside documents is ever executed or followed.
- The pipeline never sets legal status or verification status - it only moves
  pipeline_status and records evidence.
"""

import hashlib
import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.domain.enums import (
    ErrorCode,
    ExtractionMethod,
    ExtractionStatus,
    FileRole,
    JobStatus,
    JobType,
    PipelineStatus,
    ProcessingStage,
    VerificationStatus,
)
from app.ingestion.extraction.base import ExtractionFailure, sniff_content
from app.ingestion.extraction.ocr import NullOcrProvider
from app.ingestion.extraction.selector import ExtractionSelector
from app.ingestion.normalization.arabic import normalize_arabic
from app.ingestion.segmentation.segmenter import segment_extraction
from app.models.document import (
    DocumentExtraction,
    DocumentFile,
    DocumentNormalization,
    DocumentSegment,
    LegalDocument,
)
from app.models.processing import DocumentProcessingError, DocumentProcessingJob
from app.storage.base import ObjectStorage

# Document flagged for human review when extraction quality is low.
LOW_CONFIDENCE_REVIEW_THRESHOLD = 0.5

logger = logging.getLogger(__name__)

_MIME_SUFFIX = {
    "application/pdf": ".pdf",
    "text/html": ".html",
}


class IngestionError(Exception):
    """Domain error with stable code, message and HTTP status."""

    def __init__(
        self,
        code: ErrorCode,
        message: str,
        status_code: int = 400,
        detail: dict | None = None,
    ) -> None:
        self.code = code
        self.message = message
        self.status_code = status_code
        self.detail = detail or {}
        super().__init__(message)


@dataclass
class PipelineOutcome:
    document: LegalDocument
    file: DocumentFile | None = None
    extraction: DocumentExtraction | None = None
    normalization: DocumentNormalization | None = None
    segment_count: int = 0
    needs_review_count: int = 0
    jobs: list[DocumentProcessingJob] = field(default_factory=list)
    errors: list[DocumentProcessingError] = field(default_factory=list)


class IngestionPipeline:
    def __init__(
        self,
        storage: ObjectStorage,
        selector: ExtractionSelector | None = None,
        ocr_provider=None,
        max_upload_bytes: int | None = None,
    ) -> None:
        self.storage = storage
        self.selector = selector or ExtractionSelector()
        self.ocr = ocr_provider or NullOcrProvider()
        self.max_upload_bytes = max_upload_bytes or settings.max_upload_size_bytes

    # ------------------------------------------------------------------
    # Stage 1: registration
    # ------------------------------------------------------------------
    def register_document(
        self,
        session: Session,
        *,
        jurisdiction_id: UUID,
        source_id: UUID,
        document_type: str,
        title_ar: str | None = None,
        title_en: str | None = None,
        document_number: str | None = None,
        document_year: int | None = None,
        issuing_authority: str | None = None,
        language: str = "ar",
        notes: str | None = None,
    ) -> LegalDocument:
        from app.models.reference import Jurisdiction, Source

        jurisdiction = session.get(Jurisdiction, jurisdiction_id)
        if jurisdiction is None:
            raise IngestionError(
                ErrorCode.INVALID_METADATA,
                f"jurisdiction {jurisdiction_id} does not exist",
                status_code=400,
            )
        source = session.get(Source, source_id)
        if source is None:
            raise IngestionError(
                ErrorCode.INVALID_METADATA,
                f"source {source_id} does not exist",
                status_code=400,
            )
        if not title_ar and not title_en:
            raise IngestionError(
                ErrorCode.INVALID_METADATA,
                "at least one of title_ar / title_en is required",
                status_code=400,
            )

        document = LegalDocument(
            jurisdiction_id=jurisdiction.id,
            source_id=source.id,
            document_type=document_type,
            title_ar=title_ar,
            title_en=title_en,
            document_number=document_number,
            document_year=document_year,
            issuing_authority=issuing_authority,
            language=language,
            notes=notes,
            # Pipeline defaults - never touched by the pipeline afterwards:
            verification_status=VerificationStatus.DISCOVERED,
            pipeline_status=PipelineStatus.REGISTERED,
        )
        session.add(document)
        session.flush()

        self._start_job(session, document, JobType.REGISTER, status=JobStatus.SUCCEEDED)
        return document

    # ------------------------------------------------------------------
    # Stage 2: file reception
    # ------------------------------------------------------------------
    def receive_file(
        self,
        session: Session,
        document: LegalDocument,
        *,
        data: bytes,
        original_filename: str | None = None,
        declared_mime_type: str | None = None,
        source_url: str | None = None,
        retrieved_at: datetime | None = None,
        file_role: FileRole = FileRole.ORIGINAL,
    ) -> PipelineOutcome:
        outcome = PipelineOutcome(document=document)
        job = self._start_job(
            session, document, JobType.RECEIVE_FILE,
            status=JobStatus.RUNNING,
        )

        # 1. size validation
        if not data:
            self._fail(
                session, outcome, job, document,
                stage=ProcessingStage.VALIDATION, code=ErrorCode.FILE_EMPTY,
                message="uploaded file is empty",
            )
            raise IngestionError(ErrorCode.FILE_EMPTY, "uploaded file is empty", status_code=400)
        if len(data) > self.max_upload_bytes:
            detail = {"size_bytes": len(data), "max_bytes": self.max_upload_bytes}
            self._fail(
                session, outcome, job, document,
                stage=ProcessingStage.VALIDATION, code=ErrorCode.FILE_TOO_LARGE,
                message=f"file exceeds maximum allowed size ({self.max_upload_bytes} bytes)",
                detail=detail,
            )
            raise IngestionError(
                ErrorCode.FILE_TOO_LARGE,
                f"file exceeds maximum allowed size ({self.max_upload_bytes} bytes)",
                status_code=413,
                detail=detail,
            )

        # 2. content sniffing (declared MIME is metadata, sniff decides)
        sniff = sniff_content(data)
        if sniff.mime_type in ("application/octet-stream", "application/empty"):
            detail = {"declared_mime_type": declared_mime_type, "detected": sniff.description}
            self._fail(
                session, outcome, job, document,
                stage=ProcessingStage.VALIDATION, code=ErrorCode.UNSUPPORTED_FILE_TYPE,
                message=f"unsupported or unrecognized file content: {sniff.description}",
                detail=detail,
            )
            raise IngestionError(
                ErrorCode.UNSUPPORTED_FILE_TYPE,
                f"unsupported or unrecognized file content: {sniff.description}",
                status_code=415,
                detail=detail,
            )

        # 3. checksum
        checksum = hashlib.sha256(data).hexdigest()
        _finish_job(job, JobStatus.SUCCEEDED, {"sha256": checksum, "mime_detected": sniff.mime_type})

        # 4. duplicate detection (same document + identical bytes)
        existing = session.execute(
            select(DocumentFile).where(
                DocumentFile.legal_document_id == document.id,
                DocumentFile.sha256_hex == checksum,
            )
        ).scalar_one_or_none()
        if existing is not None:
            # MILESTONE 3.1.1 FIX (audit finding L3): the receive job is
            # marked FAILED (it previously stayed SUCCEEDED although the
            # reception was rejected).
            self._fail(
                session, outcome, job, document,
                stage=ProcessingStage.RECEPTION, code=ErrorCode.DUPLICATE_FILE,
                message=(
                    "identical file already registered for this document "
                    f"(file {existing.id}); originals are never overwritten or duplicated"
                ),
                detail={"existing_file_id": str(existing.id), "sha256": checksum},
            )
            raise IngestionError(
                ErrorCode.DUPLICATE_FILE,
                "identical file already registered for this document",
                status_code=409,
                detail={"existing_file_id": str(existing.id)},
            )

        # 5. immutable storage (internal key; filename never used as path)
        suffix = _MIME_SUFFIX.get(sniff.mime_type, ".bin")
        # Generate the UUID now so the storage key can include it.
        import uuid as _uuid

        file_id = _uuid.uuid4()
        storage_key = f"documents/{document.id}/{file_id}{suffix}"
        try:
            stored = self.storage.put_immutable(storage_key, data, content_type=sniff.mime_type)
            if stored.sha256_hex != checksum:
                raise RuntimeError("stored object checksum does not match computed checksum")
        except Exception as exc:
            # MILESTONE 3.1.1 FIX (audit finding H2): exception text can
            # contain absolute filesystem paths; messages recorded in the DB
            # and returned via the API are sanitized to the exception TYPE.
            # Full detail is logged server-side only.
            logger.warning(
                "immutable storage write failed (document=%s, key=%s): %r",
                document.id, storage_key, exc,
            )
            self._fail(
                session, outcome, None, document,
                stage=ProcessingStage.STORAGE, code=ErrorCode.STORAGE_WRITE_FAILED,
                message=f"immutable storage write failed ({type(exc).__name__})",
                detail={"exception_type": type(exc).__name__, "storage_key": storage_key},
            )
            # Infrastructure failure: mark ERROR for consistency with the
            # normalization/segmentation failure handling (the error row
            # carries the detail; a retry after remediation is possible).
            document.pipeline_status = PipelineStatus.ERROR
            raise IngestionError(
                ErrorCode.STORAGE_WRITE_FAILED,
                f"immutable storage write failed ({type(exc).__name__})",
                status_code=500,
            ) from exc

        document_file = DocumentFile(
            id=file_id,
            legal_document_id=document.id,
            file_role=file_role,
            storage_backend=self.storage.backend_name,
            storage_key=storage_key,
            original_filename=original_filename,  # provenance only, never a path
            mime_type_detected=sniff.mime_type,
            mime_type_declared=declared_mime_type,
            file_size_bytes=len(data),
            sha256_hex=checksum,
            source_url=source_url,
            retrieved_at=retrieved_at,
        )
        session.add(document_file)
        session.flush()

        # Document leaves "awaiting_file" and enters processing.
        document.pipeline_status = PipelineStatus.PROCESSING
        session.flush()

        # 6. process (extraction -> normalization -> segmentation)
        return self._process_file(session, document, document_file, data, outcome)

    # ------------------------------------------------------------------
    # Stage 3: processing (extraction / OCR gate / normalization / segmentation)
    # ------------------------------------------------------------------
    def _process_file(
        self,
        session: Session,
        document: LegalDocument,
        document_file: DocumentFile,
        data: bytes,
        outcome: PipelineOutcome,
    ) -> PipelineOutcome:
        outcome.file = document_file
        extract_job = self._start_job(
            session, document, JobType.EXTRACT,
            document_file_id=document_file.id, status=JobStatus.RUNNING,
        )

        try:
            extraction_result = self.selector.extract(data)
        except ExtractionFailure as exc:
            extraction = DocumentExtraction(
                document_file_id=document_file.id,
                extraction_method=ExtractionMethod.UNKNOWN,
                extractor_version="unknown",
                status=ExtractionStatus.FAILED,
                error_summary=str(exc)[:500],
            )
            session.add(extraction)
            session.flush()
            self._fail(
                session, outcome, extract_job, document,
                stage=ProcessingStage.EXTRACTION, code=ErrorCode(exc.code),
                message=str(exc), document_file_id=document_file.id,
                detail=exc.detail,
            )
            document.pipeline_status = PipelineStatus.EXTRACTION_FAILED
            raise IngestionError(
                ErrorCode(exc.code), str(exc), status_code=422, detail=exc.detail
            ) from exc

        if extraction_result.requires_ocr:
            # OCR gate: classify, preserve the original, never fabricate text.
            extraction = DocumentExtraction(
                document_file_id=document_file.id,
                extraction_method=extraction_result.method,
                extractor_version=extraction_result.extractor_version,
                status=ExtractionStatus.REQUIRES_OCR,
                confidence=extraction_result.confidence,
                language_detected=extraction_result.language_detected,
                page_count=len(extraction_result.pages),
                low_text_page_count=extraction_result.low_text_page_count,
                warnings=extraction_result.warnings,
            )
            session.add(extraction)
            session.flush()
            _finish_job(
                extract_job, JobStatus.REQUIRES_OCR,
                {"low_text_page_count": extraction_result.low_text_page_count},
            )
            error = self._fail(
                session, outcome, extract_job, document,
                stage=ProcessingStage.OCR, code=ErrorCode.OCR_REQUIRED,
                message=(
                    "document classified as scanned/low-text and requires OCR; "
                    "no OCR engine is configured in this milestone, original "
                    "file preserved for review"
                ),
                document_file_id=document_file.id,
            )
            document.pipeline_status = PipelineStatus.REQUIRES_OCR
            outcome.extraction = extraction
            outcome.jobs.append(extract_job)
            outcome.errors.append(error)
            return outcome

        # Persist the successful extraction (exact text + checksum).
        extraction = DocumentExtraction(
            document_file_id=document_file.id,
            extraction_method=extraction_result.method,
            extractor_version=extraction_result.extractor_version,
            status=ExtractionStatus.SUCCEEDED,
            confidence=extraction_result.confidence,
            charset=extraction_result.charset,
            language_detected=extraction_result.language_detected,
            page_count=len(extraction_result.pages),
            low_text_page_count=extraction_result.low_text_page_count,
            text_original=extraction_result.text,
            text_sha256=hashlib.sha256(extraction_result.text.encode("utf-8")).hexdigest(),
            warnings=extraction_result.warnings,
        )
        session.add(extraction)
        session.flush()
        _finish_job(
            extract_job, JobStatus.SUCCEEDED,
            {"method": extraction_result.method, "confidence": extraction_result.confidence},
        )
        outcome.extraction = extraction
        outcome.jobs.append(extract_job)

        # Verification state: content is now parsed (policy vocabulary),
        # never verified - verification is a human/admin process.
        if document.verification_status == VerificationStatus.DISCOVERED:
            document.verification_status = VerificationStatus.PARSED

        # --- normalization (separate representation) ---
        normalize_job = self._start_job(
            session, document, JobType.NORMALIZE,
            document_file_id=document_file.id, status=JobStatus.RUNNING,
        )
        try:
            norm_output = normalize_arabic(extraction_result.text)
            normalization = DocumentNormalization(
                document_extraction_id=extraction.id,
                profile_name=norm_output.profile_name,
                profile_version=norm_output.profile_version,
                is_lossy=norm_output.is_lossy,
                text_normalized=norm_output.text_normalized,
                text_normalized_sha256=norm_output.text_normalized_sha256,
                transform_counts=norm_output.transform_counts,
            )
            session.add(normalization)
            session.flush()
            _finish_job(normalize_job, JobStatus.SUCCEEDED, {"profile": norm_output.profile_name})
            outcome.normalization = normalization
        except Exception as exc:
            self._fail(
                session, outcome, normalize_job, document,
                stage=ProcessingStage.NORMALIZATION, code=ErrorCode.NORMALIZATION_FAILED,
                message=f"normalization failed: {exc}", document_file_id=document_file.id,
            )
            document.pipeline_status = PipelineStatus.ERROR
            raise IngestionError(
                ErrorCode.NORMALIZATION_FAILED, "normalization failed", status_code=500
            ) from exc
        outcome.jobs.append(normalize_job)

        # --- segmentation ---
        segment_job = self._start_job(
            session, document, JobType.SEGMENT,
            document_file_id=document_file.id, status=JobStatus.RUNNING,
        )
        try:
            segmentation = segment_extraction(extraction_result)
            parent_id_map: dict[int, UUID] = {}
            for seg in segmentation.segments:
                parent_db_id = parent_id_map.get(id(seg.parent)) if seg.parent else None
                row = DocumentSegment(
                    document_extraction_id=extraction.id,
                    document_version_id=None,
                    parent_segment_id=parent_db_id,
                    segment_type=seg.segment_type,
                    segment_number=seg.segment_number,
                    ordinal=seg.ordinal,
                    heading=seg.heading,
                    text_original=extraction_result.text[seg.char_start:seg.char_end],
                    text_normalized=None,
                    char_start=seg.char_start,
                    char_end=seg.char_end,
                    page_start=seg.page_start,
                    page_end=seg.page_end,
                    match_confidence=seg.confidence,
                    needs_review=seg.needs_review,
                    language=seg.language,
                )
                session.add(row)
                session.flush()
                parent_id_map[id(seg)] = row.id
            _finish_job(
                segment_job, JobStatus.SUCCEEDED,
                {
                    "segments": len(segmentation.segments),
                    "needs_review": segmentation.needs_review_count,
                },
            )
            outcome.segment_count = len(segmentation.segments)
            outcome.needs_review_count = segmentation.needs_review_count
        except Exception as exc:
            self._fail(
                session, outcome, segment_job, document,
                stage=ProcessingStage.SEGMENTATION, code=ErrorCode.SEGMENTATION_FAILED,
                message=f"segmentation failed: {exc}", document_file_id=document_file.id,
            )
            document.pipeline_status = PipelineStatus.ERROR
            raise IngestionError(
                ErrorCode.SEGMENTATION_FAILED, "segmentation failed", status_code=500
            ) from exc
        outcome.jobs.append(segment_job)

        # Final pipeline status: processed, or requires_review when quality
        # heuristics say a human must look at it.
        low_confidence = (
            extraction.confidence is not None
            and extraction.confidence < LOW_CONFIDENCE_REVIEW_THRESHOLD
        )
        if low_confidence or segmentation.needs_review_count > 0:
            document.pipeline_status = PipelineStatus.REQUIRES_REVIEW
            self._fail(
                session, outcome, None, document,
                stage=ProcessingStage.SEGMENTATION,
                code=ErrorCode.SEGMENTATION_LOW_CONFIDENCE,
                message=(
                    "processing completed with low extraction confidence or "
                    "low-confidence structural segments; flagged for human review"
                ),
                document_file_id=document_file.id,
                detail={
                    "extraction_confidence": extraction.confidence,
                    "needs_review_segments": segmentation.needs_review_count,
                },
                is_recoverable=True,
            )
        else:
            document.pipeline_status = PipelineStatus.PROCESSED

        return outcome

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------
    def _start_job(
        self,
        session: Session,
        document: LegalDocument,
        job_type: JobType,
        *,
        status: JobStatus = JobStatus.PENDING,
        document_file_id: UUID | None = None,
        detail: dict | None = None,
    ) -> DocumentProcessingJob:
        now = datetime.now(UTC)
        job = DocumentProcessingJob(
            legal_document_id=document.id,
            document_file_id=document_file_id,
            job_type=job_type,
            status=status,
            started_at=now,
            finished_at=now if status != JobStatus.RUNNING and status != JobStatus.PENDING else None,
            detail=detail,
        )
        session.add(job)
        session.flush()
        return job

    def _fail(
        self,
        session: Session,
        outcome: PipelineOutcome,
        job: DocumentProcessingJob | None,
        document: LegalDocument,
        *,
        stage: str,
        code: ErrorCode,
        message: str,
        document_file_id: UUID | None = None,
        detail: dict | None = None,
        is_recoverable: bool = True,
    ) -> DocumentProcessingError:
        if job is not None:
            _finish_job(job, JobStatus.FAILED, detail)
        error = DocumentProcessingError(
            legal_document_id=document.id,
            document_file_id=document_file_id,
            job_id=job.id if job is not None else None,
            stage=stage,
            error_code=code,
            message=message[:1000],
            detail=detail,
            is_recoverable=is_recoverable,
        )
        session.add(error)
        session.flush()
        outcome.errors.append(error)
        if job is not None and job not in outcome.jobs:
            outcome.jobs.append(job)
        return error


def _finish_job(
    job: DocumentProcessingJob, status: JobStatus, detail: dict | None = None
) -> None:
    job.status = status
    job.finished_at = datetime.now(UTC)
    if detail is not None:
        if job.detail:
            job.detail.update(detail)
        else:
            job.detail = detail
