"""Pipeline tests: registration, reception, processing, errors, statuses."""

import hashlib

import pytest

from app.domain.enums import (
    ErrorCode,
    ExtractionStatus,
    PipelineStatus,
    VerificationStatus,
)
from app.ingestion.pipeline import IngestionError
from app.models.document import (
    DocumentExtraction,
    DocumentFile,
)
from app.models.processing import DocumentProcessingError
from tests.synthetic.make_docs import (
    make_fake_pdf_bytes,
    make_garbage_bytes,
    make_html_arabic_bytes,
    make_pdf_en_bytes,
    make_scanned_pdf_bytes,
)


def _register(pipeline, db_session, jurisdiction_and_source, **overrides):
    jurisdiction, source = jurisdiction_and_source
    payload = dict(
        jurisdiction_id=jurisdiction.id,
        source_id=source.id,
        document_type="law",
        title_en="Test Law (synthetic)",
        title_ar="نظام اختبار (اصطناعي)",
    )
    payload.update(overrides)
    return pipeline.register_document(db_session, **payload)


class TestRegistration:
    def test_register_sets_policy_defaults(self, pipeline, db_session, jurisdiction_and_source):
        document = _register(pipeline, db_session, jurisdiction_and_source)
        assert document.pipeline_status == PipelineStatus.REGISTERED
        assert document.verification_status == VerificationStatus.DISCOVERED
        assert document.legal_status == "unknown"
        assert document.publication_date is None  # no invented dates
        assert document.effective_date is None

    def test_register_requires_title(self, pipeline, db_session, jurisdiction_and_source):
        with pytest.raises(IngestionError) as excinfo:
            _register(pipeline, db_session, jurisdiction_and_source, title_ar=None, title_en=None)
        assert excinfo.value.code == ErrorCode.INVALID_METADATA

    def test_register_validates_foreign_keys(self, pipeline, db_session, jurisdiction_and_source):
        import uuid

        with pytest.raises(IngestionError):
            _register(pipeline, db_session, jurisdiction_and_source, source_id=uuid.uuid4())
        with pytest.raises(IngestionError):
            _register(pipeline, db_session, jurisdiction_and_source, jurisdiction_id=uuid.uuid4())

    def test_registration_job_recorded(self, pipeline, db_session, jurisdiction_and_source):
        document = _register(pipeline, db_session, jurisdiction_and_source)
        jobs = [j for j in document.jobs if j.job_type == "register"]
        assert len(jobs) == 1
        assert jobs[0].status == "succeeded"


class TestFileReception:
    def test_happy_path_pdf(self, pipeline, db_session, jurisdiction_and_source):
        document = _register(pipeline, db_session, jurisdiction_and_source)
        data = make_pdf_en_bytes()
        outcome = pipeline.receive_file(
            db_session, document, data=data,
            original_filename="totally-user-provided-name.pdf",
            declared_mime_type="application/pdf",
            source_url="https://example.invalid/test-law-15.pdf",
        )
        db_session.flush()

        file = outcome.file
        assert file.sha256_hex == hashlib.sha256(data).hexdigest()
        assert file.file_size_bytes == len(data)
        assert file.mime_type_detected == "application/pdf"
        assert file.mime_type_declared == "application/pdf"
        assert file.original_filename == "totally-user-provided-name.pdf"
        assert file.is_immutable is True
        assert file.source_url == "https://example.invalid/test-law-15.pdf"
        # Storage key uses internal identifiers, NEVER the user filename.
        assert str(document.id) in file.storage_key
        assert str(file.id) in file.storage_key
        assert "totally-user-provided-name" not in file.storage_key
        assert file.storage_key.endswith(".pdf")

        # Extraction stored exactly, with checksum.
        extraction = outcome.extraction
        assert extraction.status == ExtractionStatus.SUCCEEDED
        assert "Test Law No. 15 of 2020" in extraction.text_original
        assert extraction.text_sha256 == hashlib.sha256(
            extraction.text_original.encode("utf-8")
        ).hexdigest()
        assert extraction.page_count == 2

        # Normalization stored as a separate representation.
        assert outcome.normalization.profile_name == "arabic_search_v1"
        assert outcome.normalization.is_lossy is True
        assert outcome.normalization.document_extraction_id == extraction.id

        # Segments persisted with hierarchy.
        assert outcome.segment_count >= 5  # root + 2 chapters + 3 articles + 2 paragraphs
        assert outcome.document.pipeline_status == PipelineStatus.PROCESSED
        assert outcome.document.verification_status == VerificationStatus.PARSED

    def test_duplicate_file_rejected_same_document(self, pipeline, db_session, jurisdiction_and_source):
        document = _register(pipeline, db_session, jurisdiction_and_source)
        data = make_pdf_en_bytes()
        pipeline.receive_file(db_session, document, data=data)
        with pytest.raises(IngestionError) as excinfo:
            pipeline.receive_file(db_session, document, data=data)
        assert excinfo.value.code == ErrorCode.DUPLICATE_FILE
        assert excinfo.value.status_code == 409
        db_session.flush()
        errors = db_session.query(DocumentProcessingError).filter_by(
            legal_document_id=document.id, error_code=ErrorCode.DUPLICATE_FILE
        ).all()
        assert len(errors) == 1

    def test_duplicate_marks_receive_job_failed(self, pipeline, db_session, jurisdiction_and_source):
        """Milestone 3.1.1 fix (finding L3): the receive job must be FAILED,
        not SUCCEEDED, when the reception is rejected as duplicate."""
        from app.models.processing import DocumentProcessingJob

        document = _register(pipeline, db_session, jurisdiction_and_source)
        data = make_pdf_en_bytes()
        pipeline.receive_file(db_session, document, data=data)
        with pytest.raises(IngestionError):
            pipeline.receive_file(db_session, document, data=data)
        db_session.flush()
        jobs = db_session.query(DocumentProcessingJob).filter_by(
            legal_document_id=document.id, job_type="receive_file"
        ).all()
        assert len(jobs) == 2
        assert {j.status for j in jobs} == {"succeeded", "failed"}

    def test_same_file_allowed_across_documents(self, pipeline, db_session, jurisdiction_and_source):
        doc1 = _register(pipeline, db_session, jurisdiction_and_source, title_en="Doc One")
        doc2 = _register(pipeline, db_session, jurisdiction_and_source, title_en="Doc Two")
        data = make_pdf_en_bytes()
        o1 = pipeline.receive_file(db_session, doc1, data=data)
        o2 = pipeline.receive_file(db_session, doc2, data=data)
        assert o1.file.sha256_hex == o2.file.sha256_hex  # indexed, not blocked

    def test_empty_file_rejected(self, pipeline, db_session, jurisdiction_and_source):
        document = _register(pipeline, db_session, jurisdiction_and_source)
        with pytest.raises(IngestionError) as excinfo:
            pipeline.receive_file(db_session, document, data=b"")
        assert excinfo.value.code == ErrorCode.FILE_EMPTY
        assert document.pipeline_status == PipelineStatus.REGISTERED  # unchanged

    def test_unknown_type_rejected(self, pipeline, db_session, jurisdiction_and_source):
        document = _register(pipeline, db_session, jurisdiction_and_source)
        with pytest.raises(IngestionError) as excinfo:
            pipeline.receive_file(db_session, document, data=make_garbage_bytes())
        assert excinfo.value.code == ErrorCode.UNSUPPORTED_FILE_TYPE
        db_session.flush()
        errors = db_session.query(DocumentProcessingError).filter_by(
            legal_document_id=document.id
        ).all()
        assert len(errors) == 1
        assert errors[0].stage == "validation"
        assert errors[0].is_recoverable is True

    def test_invalid_pdf_fails_extraction_with_error_row(self, pipeline, db_session, jurisdiction_and_source):
        document = _register(pipeline, db_session, jurisdiction_and_source)
        with pytest.raises(IngestionError) as excinfo:
            pipeline.receive_file(db_session, document, data=make_fake_pdf_bytes())
        assert excinfo.value.code in (ErrorCode.INVALID_PDF, ErrorCode.EXTRACTION_FAILED)
        assert excinfo.value.status_code == 422
        db_session.flush()
        assert document.pipeline_status == PipelineStatus.EXTRACTION_FAILED
        # A failed extraction row exists (nothing silently dropped).
        extraction = db_session.query(DocumentExtraction).filter_by(
            document_file_id=excinfo.value.detail.get("document_file_id")
        ).first() if excinfo.value.detail.get("document_file_id") else db_session.query(DocumentExtraction).join(
            DocumentFile, DocumentExtraction.document_file_id == DocumentFile.id
        ).filter(DocumentFile.legal_document_id == document.id).first()
        assert extraction is not None
        assert extraction.status == ExtractionStatus.FAILED
        errors = db_session.query(DocumentProcessingError).filter_by(
            legal_document_id=document.id
        ).all()
        assert any(e.error_code in (ErrorCode.INVALID_PDF, ErrorCode.EXTRACTION_FAILED) for e in errors)

    def test_scanned_pdf_flags_ocr_gate(self, pipeline, db_session, jurisdiction_and_source):
        document = _register(pipeline, db_session, jurisdiction_and_source)
        outcome = pipeline.receive_file(db_session, document, data=make_scanned_pdf_bytes())
        assert outcome.extraction.status == ExtractionStatus.REQUIRES_OCR
        assert outcome.document.pipeline_status == PipelineStatus.REQUIRES_OCR
        db_session.flush()
        codes = {e.error_code for e in db_session.query(DocumentProcessingError).filter_by(
            legal_document_id=document.id
        ).all()}
        assert ErrorCode.OCR_REQUIRED in codes
        # No text was fabricated for a scanned document.
        assert outcome.extraction.text_original is None

    def test_arabic_html_end_to_end_original_untouched(self, pipeline, db_session, jurisdiction_and_source):
        document = _register(pipeline, db_session, jurisdiction_and_source)
        data = make_html_arabic_bytes()
        outcome = pipeline.receive_file(db_session, document, data=data, original_filename="doc.html")
        extraction = outcome.extraction
        normalization = outcome.normalization
        # Original extraction preserves diacritics etc.
        assert "نص تجريبي للاختبار فقط" in extraction.text_original
        # Normalized representation differs and is traceable.
        assert normalization.document_extraction_id == extraction.id
        assert normalization.text_normalized != extraction.text_original
        # Re-load the extraction from DB: text_original unchanged after normalization.
        db_session.flush()
        reloaded = db_session.get(DocumentExtraction, extraction.id)
        assert reloaded.text_original == extraction.text_original
        assert reloaded.text_sha256 == hashlib.sha256(
            reloaded.text_original.encode("utf-8")
        ).hexdigest()

    def test_oversize_rejected(self, storage, db_session, jurisdiction_and_source):
        from app.ingestion.pipeline import IngestionPipeline

        pipeline = IngestionPipeline(storage, max_upload_bytes=1000)
        document = _register(pipeline, db_session, jurisdiction_and_source)
        with pytest.raises(IngestionError) as excinfo:
            pipeline.receive_file(db_session, document, data=b"x" * 2000)
        assert excinfo.value.code == ErrorCode.FILE_TOO_LARGE
        assert excinfo.value.status_code == 413


class TestProcessingJobsAndErrors:
    def test_jobs_recorded_per_stage(self, pipeline, db_session, jurisdiction_and_source):
        document = _register(pipeline, db_session, jurisdiction_and_source)
        pipeline.receive_file(db_session, document, data=make_pdf_en_bytes())
        db_session.flush()
        job_types = [j.job_type for j in document.jobs]
        assert job_types == ["register", "receive_file", "extract", "normalize", "segment"]
        statuses = {j.job_type: j.status for j in document.jobs}
        assert all(v == "succeeded" for v in statuses.values())

    def test_jobs_have_timestamps(self, pipeline, db_session, jurisdiction_and_source):
        document = _register(pipeline, db_session, jurisdiction_and_source)
        pipeline.receive_file(db_session, document, data=make_pdf_en_bytes())
        db_session.flush()
        for job in document.jobs:
            assert job.started_at is not None or job.job_type == "register"
            assert job.finished_at is not None

    def test_error_row_references_job(self, pipeline, db_session, jurisdiction_and_source):
        document = _register(pipeline, db_session, jurisdiction_and_source)
        with pytest.raises(IngestionError):
            pipeline.receive_file(db_session, document, data=make_garbage_bytes())
        db_session.flush()
        errors = db_session.query(DocumentProcessingError).filter_by(
            legal_document_id=document.id
        ).all()
        assert errors[0].job_id is not None


class TestImmutabilityGuarantees:
    def test_document_file_rows_never_updated_after_creation(self, pipeline, db_session, jurisdiction_and_source):
        document = _register(pipeline, db_session, jurisdiction_and_source)
        outcome = pipeline.receive_file(db_session, document, data=make_pdf_en_bytes())
        db_session.flush()
        before = {
            "sha256_hex": outcome.file.sha256_hex,
            "storage_key": outcome.file.storage_key,
            "file_size_bytes": outcome.file.file_size_bytes,
        }
        db_session.flush()
        reloaded = db_session.get(DocumentFile, outcome.file.id)
        assert reloaded.sha256_hex == before["sha256_hex"]
        assert reloaded.storage_key == before["storage_key"]
        assert reloaded.file_size_bytes == before["file_size_bytes"]

    def test_storage_double_write_blocked(self, pipeline, db_session, jurisdiction_and_source):
        from app.storage.base import ImmutableObjectError

        document = _register(pipeline, db_session, jurisdiction_and_source)
        outcome = pipeline.receive_file(db_session, document, data=make_pdf_en_bytes())
        with pytest.raises(ImmutableObjectError):
            pipeline.storage.put_immutable(outcome.file.storage_key, b"replacement bytes")
