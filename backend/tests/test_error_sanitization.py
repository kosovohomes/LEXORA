"""Pipeline-level error sanitization tests (Milestone 3.1.1, finding H2).

Storage failures can carry absolute filesystem paths inside exception text.
Messages persisted to document_processing_errors (and returned through the
API in status responses) must be sanitized; full detail stays in server logs.
"""

import pytest

from app.domain.enums import ErrorCode
from app.ingestion.pipeline import IngestionError, IngestionPipeline
from app.models.processing import DocumentProcessingError
from app.storage.base import ObjectStorage
from tests.synthetic.make_docs import make_pdf_en_bytes

SECRET_ABS_PATH = "/secret/lexora-storage/abs/path"


class PathLeakingStorage(ObjectStorage):
    """A storage backend whose failures embed an absolute filesystem path,
    mimicking real OSError behavior."""

    backend_name = "leaky"

    def put_immutable(self, key, data, content_type="application/octet-stream"):
        raise PermissionError(13, "Permission denied", SECRET_ABS_PATH)

    def get_bytes(self, key, verify_checksum=True):
        raise NotImplementedError

    def exists(self, key):
        return False

    def stat(self, key):
        raise NotImplementedError


def _register(pipeline, db_session, jurisdiction_and_source):
    jurisdiction, source = jurisdiction_and_source
    return pipeline.register_document(
        db_session,
        jurisdiction_id=jurisdiction.id,
        source_id=source.id,
        document_type="law",
        title_en="Sanitization Test Law (synthetic)",
        title_ar="نظام اختبار التعقيم",
    )


class TestStorageFailureSanitization:
    def test_error_message_contains_no_path(self, db_session, jurisdiction_and_source):
        pipeline = IngestionPipeline(PathLeakingStorage())
        document = _register(pipeline, db_session, jurisdiction_and_source)
        with pytest.raises(IngestionError) as excinfo:
            pipeline.receive_file(db_session, document, data=make_pdf_en_bytes())
        assert excinfo.value.code == ErrorCode.STORAGE_WRITE_FAILED
        assert SECRET_ABS_PATH not in excinfo.value.message
        assert "PermissionError" in excinfo.value.message  # type name is kept

    def test_persisted_error_row_contains_no_path(self, db_session, jurisdiction_and_source):
        pipeline = IngestionPipeline(PathLeakingStorage())
        document = _register(pipeline, db_session, jurisdiction_and_source)
        with pytest.raises(IngestionError):
            pipeline.receive_file(db_session, document, data=make_pdf_en_bytes())
        db_session.flush()
        error = (
            db_session.query(DocumentProcessingError)
            .filter_by(legal_document_id=document.id)
            .one()
        )
        assert error.error_code == ErrorCode.STORAGE_WRITE_FAILED
        assert SECRET_ABS_PATH not in error.message
        assert error.detail["exception_type"] == "PermissionError"
        # The storage key (internal UUID path, not a filesystem path) is kept
        # for operator diagnostics.
        assert "storage_key" in error.detail

    def test_document_status_set_to_error(self, db_session, jurisdiction_and_source):
        from app.domain.enums import PipelineStatus

        pipeline = IngestionPipeline(PathLeakingStorage())
        document = _register(pipeline, db_session, jurisdiction_and_source)
        with pytest.raises(IngestionError):
            pipeline.receive_file(db_session, document, data=make_pdf_en_bytes())
        assert document.pipeline_status == PipelineStatus.ERROR
