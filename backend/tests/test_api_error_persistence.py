"""Regression tests for Milestone 3.1.1 audit findings C1, C2 and H2.

These tests run the REAL get_db lifecycle (commit on success, rollback on
unhandled exceptions) - exactly the gap in which finding C1 existed: failed
uploads silently lost every error row, pipeline-status update and file row
(the API returned 4xx while recording nothing), and finding C2: the stored
original was left on disk with no database record (uncontrolled orphan).
"""

from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.models.document import DocumentExtraction, DocumentFile, LegalDocument
from app.models.processing import DocumentProcessingError, DocumentProcessingJob
from tests.synthetic.make_docs import (
    make_fake_pdf_bytes,
    make_garbage_bytes,
    make_pdf_en_bytes,
)

pytestmark = pytest.mark.requires_postgres


@pytest.fixture()
def session_factory(engine):
    return sessionmaker(bind=engine, expire_on_commit=False, future=True)


@pytest.fixture()
def seeded_ids(engine, clean_tables):
    """Commit a jurisdiction + source pair so real get_db sessions see them."""
    from uuid import uuid4

    from app.models.reference import Jurisdiction, Source

    factory = sessionmaker(bind=engine, expire_on_commit=False, future=True)
    with factory() as session:
        jurisdiction = Jurisdiction(
            id=uuid4(),
            country_code="JO",
            jurisdiction_code="JO-ERRPERSIST",
            name="Error-Persistence Test Jurisdiction",
            is_active=True,
        )
        source = Source(
            id=uuid4(),
            jurisdiction_id=jurisdiction.id,
            authority_name="Error-Persistence Authority",
            source_name="Error-Persistence Source",
            source_type="official_gazette",
            access_method="manual_upload",
        )
        session.add_all([jurisdiction, source])
        session.commit()
        return jurisdiction.id, source.id


def _register_document(client_real_db, seeded_ids) -> str:
    jurisdiction_id, source_id = seeded_ids
    response = client_real_db.post(
        "/v1/ingestion/documents",
        json={
            "jurisdiction_id": str(jurisdiction_id),
            "source_id": str(source_id),
            "document_type": "law",
            "title_en": "Error Persistence Law (synthetic)",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["document"]["id"]


class TestFailedUploadPersistsObservability:
    """Finding C1: the pipeline state recorded on failure must survive the
    request transaction even though the endpoint returns an error status."""

    def test_extraction_failure_persists_error_rows_and_status(
        self, client_real_db, session_factory, seeded_ids
    ):
        document_id = _register_document(client_real_db, seeded_ids)
        response = client_real_db.post(
            f"/v1/ingestion/documents/{document_id}/files",
            files={"file": ("fake.pdf", make_fake_pdf_bytes(), "application/pdf")},
        )
        assert response.status_code == 422

        with session_factory() as session:
            doc = session.get(LegalDocument, document_id)
            assert doc is not None
            assert doc.pipeline_status == "extraction_failed"
            files = session.execute(
                select(DocumentFile).where(DocumentFile.legal_document_id == document_id)
            ).scalars().all()
            assert len(files) == 1  # DocumentFile row survived (references the object)
            errors = session.execute(
                select(DocumentProcessingError).where(
                    DocumentProcessingError.legal_document_id == document_id
                )
            ).scalars().all()
            assert any(e.error_code in ("INVALID_PDF", "EXTRACTION_FAILED") for e in errors)
            extraction = session.execute(
                select(DocumentExtraction).where(
                    DocumentExtraction.document_file_id == files[0].id
                )
            ).scalars().first()
            assert extraction is not None
            assert extraction.status == "failed"

    def test_unsupported_content_persists_error_row(
        self, client_real_db, session_factory, seeded_ids
    ):
        document_id = _register_document(client_real_db, seeded_ids)
        response = client_real_db.post(
            f"/v1/ingestion/documents/{document_id}/files",
            files={"file": ("junk.bin", make_garbage_bytes(), "application/octet-stream")},
        )
        assert response.status_code == 415

        with session_factory() as session:
            doc = session.get(LegalDocument, document_id)
            assert doc.pipeline_status == "registered"  # unchanged
            errors = session.execute(
                select(DocumentProcessingError).where(
                    DocumentProcessingError.legal_document_id == document_id
                )
            ).scalars().all()
            assert any(e.error_code == "UNSUPPORTED_FILE_TYPE" for e in errors)
            # Nothing was stored (sniffing rejects before storage).
            assert session.execute(select(DocumentFile)).scalars().all() == []

    def test_duplicate_upload_persists_error_row_and_fails_job(
        self, client_real_db, session_factory, seeded_ids
    ):
        document_id = _register_document(client_real_db, seeded_ids)
        data = make_pdf_en_bytes()
        first = client_real_db.post(
            f"/v1/ingestion/documents/{document_id}/files",
            files={"file": ("d.pdf", data, "application/pdf")},
        )
        assert first.status_code == 201
        second = client_real_db.post(
            f"/v1/ingestion/documents/{document_id}/files",
            files={"file": ("d-again.pdf", data, "application/pdf")},
        )
        assert second.status_code == 409

        with session_factory() as session:
            errors = session.execute(
                select(DocumentProcessingError).where(
                    DocumentProcessingError.legal_document_id == document_id,
                    DocumentProcessingError.error_code == "DUPLICATE_FILE",
                )
            ).scalars().all()
            assert len(errors) == 1
            jobs = session.execute(
                select(DocumentProcessingJob).where(
                    DocumentProcessingJob.legal_document_id == document_id,
                    DocumentProcessingJob.job_type == "receive_file",
                )
            ).scalars().all()
            assert {j.status for j in jobs} == {"succeeded", "failed"}


class TestNoUncontrolledOrphans:
    """Finding C2: a failed upload must not leave a stored object without a
    referencing database record."""

    def test_extraction_failure_object_is_referenced(
        self, client_real_db, session_factory, seeded_ids, storage
    ):
        document_id = _register_document(client_real_db, seeded_ids)
        response = client_real_db.post(
            f"/v1/ingestion/documents/{document_id}/files",
            files={"file": ("fake.pdf", make_fake_pdf_bytes(), "application/pdf")},
        )
        assert response.status_code == 422

        with session_factory() as session:
            db_keys = set(
                session.execute(select(DocumentFile.storage_key)).scalars().all()
            )
        disk_keys = {
            str(p.relative_to(storage.root))
            for p in Path(storage.root).rglob("*")
            if p.is_file() and not p.name.endswith(".meta.json")
        }
        assert disk_keys == db_keys, f"orphan objects: {disk_keys - db_keys}"
        assert len(db_keys) == 1

    def test_unsupported_upload_stores_nothing(
        self, client_real_db, session_factory, seeded_ids, storage
    ):
        document_id = _register_document(client_real_db, seeded_ids)
        response = client_real_db.post(
            f"/v1/ingestion/documents/{document_id}/files",
            files={"file": ("junk.bin", make_garbage_bytes(), "application/octet-stream")},
        )
        assert response.status_code == 415
        disk = [
            p for p in Path(storage.root).rglob("*")
            if p.is_file() and not p.name.endswith(".meta.json")
        ]
        assert disk == []

    def test_success_path_still_persists_everything(
        self, client_real_db, session_factory, seeded_ids, storage
    ):
        document_id = _register_document(client_real_db, seeded_ids)
        data = make_pdf_en_bytes()
        response = client_real_db.post(
            f"/v1/ingestion/documents/{document_id}/files",
            files={"file": ("ok.pdf", data, "application/pdf")},
        )
        assert response.status_code == 201
        with session_factory() as session:
            doc = session.get(LegalDocument, document_id)
            assert doc.pipeline_status == "processed"
            files = session.execute(
                select(DocumentFile).where(DocumentFile.legal_document_id == document_id)
            ).scalars().all()
            assert len(files) == 1
            assert files[0].sha256_hex == __import__("hashlib").sha256(data).hexdigest()
            obj = Path(storage.root) / files[0].storage_key
            assert obj.read_bytes() == data


class TestDownloadErrorSanitized:
    """Finding H2: storage errors must not leak absolute filesystem paths."""

    def test_download_error_message_is_generic(
        self, client_real_db, session_factory, seeded_ids, storage
    ):
        document_id = _register_document(client_real_db, seeded_ids)
        data = make_pdf_en_bytes()
        upload = client_real_db.post(
            f"/v1/ingestion/documents/{document_id}/files",
            files={"file": ("ok.pdf", data, "application/pdf")},
        )
        assert upload.status_code == 201
        file_id = upload.json()["file"]["id"]
        storage_key = upload.json()["file"]["storage_key"]

        # Force a filesystem-level failure: replace the object with a directory.
        obj = Path(storage.root) / storage_key
        obj.unlink()
        obj.mkdir()

        response = client_real_db.get(f"/v1/ingestion/files/{file_id}")
        assert response.status_code == 500
        body = response.text
        assert str(storage.root) not in body, "absolute storage root leaked in error response"
        assert str(obj) not in body, "absolute object path leaked in error response"
        assert "could not be retrieved" in body
