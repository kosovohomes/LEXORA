"""Database relationship and constraint tests (real PostgreSQL)."""

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models.document import (
    DocumentFile,
    DocumentSegment,
    DocumentVersion,
    LegalDocument,
)
from app.models.reference import Source


@pytest.fixture()
def registered_document(pipeline, db_session, jurisdiction_and_source):
    jurisdiction, source = jurisdiction_and_source
    document = pipeline.register_document(
        db_session,
        jurisdiction_id=jurisdiction.id,
        source_id=source.id,
        document_type="law",
        title_en="Constraint Test Law (synthetic)",
    )
    db_session.flush()
    return document


class TestForeignKeys:
    def test_file_requires_existing_document(self, db_session):
        file = DocumentFile(
            legal_document_id=uuid.uuid4(),  # nonexistent
            storage_key="documents/x/y.pdf",
            mime_type_detected="application/pdf",
            file_size_bytes=10,
            sha256_hex="a" * 64,
        )
        db_session.add(file)
        with pytest.raises(IntegrityError):
            db_session.flush()

    def test_document_requires_existing_source(self, db_session, jurisdiction_and_source):
        jurisdiction, _source = jurisdiction_and_source
        document = LegalDocument(
            jurisdiction_id=jurisdiction.id,
            source_id=uuid.uuid4(),  # nonexistent
            document_type="law",
            title_en="Orphan (must fail)",
        )
        db_session.add(document)
        with pytest.raises(IntegrityError):
            db_session.flush()

    def test_document_requires_existing_jurisdiction(self, db_session, jurisdiction_and_source):
        _jurisdiction, source = jurisdiction_and_source
        document = LegalDocument(
            jurisdiction_id=uuid.uuid4(),  # nonexistent
            source_id=source.id,
            document_type="law",
            title_en="Orphan (must fail)",
        )
        db_session.add(document)
        with pytest.raises(IntegrityError):
            db_session.flush()

    def test_on_delete_restrict_document_with_file(
        self, pipeline, db_session, registered_document
    ):
        document = registered_document
        pipeline.receive_file(db_session, document, data=make_pdf_en_bytes_helper())
        db_session.flush()
        # RESTRICT: deleting a document with files must fail.
        db_session.delete(document)
        with pytest.raises(IntegrityError):
            db_session.flush()


def make_pdf_en_bytes_helper():
    from tests.synthetic.make_docs import make_pdf_en_bytes

    return make_pdf_en_bytes()


class TestUniqueConstraints:
    def test_duplicate_sha256_same_document_blocked(self, db_session, registered_document):
        file1 = DocumentFile(
            legal_document_id=registered_document.id,
            storage_key="documents/a/1.pdf",
            mime_type_detected="application/pdf",
            file_size_bytes=10,
            sha256_hex="b" * 64,
        )
        file2 = DocumentFile(
            legal_document_id=registered_document.id,  # same document
            storage_key="documents/a/2.pdf",
            mime_type_detected="application/pdf",
            file_size_bytes=10,
            sha256_hex="b" * 64,  # same checksum
        )
        db_session.add(file1)
        db_session.flush()
        db_session.add(file2)
        with pytest.raises(IntegrityError):
            db_session.flush()

    def test_storage_key_unique(self, db_session, registered_document):
        doc2 = LegalDocument(
            jurisdiction_id=registered_document.jurisdiction_id,
            source_id=registered_document.source_id,
            document_type="law",
            title_en="Second (same key must fail)",
        )
        db_session.add(doc2)
        db_session.flush()
        f1 = DocumentFile(
            legal_document_id=registered_document.id,
            storage_key="documents/shared/key.pdf",
            mime_type_detected="application/pdf",
            file_size_bytes=10,
            sha256_hex="c" * 64,
        )
        f2 = DocumentFile(
            legal_document_id=doc2.id,
            storage_key="documents/shared/key.pdf",  # duplicate key
            mime_type_detected="application/pdf",
            file_size_bytes=10,
            sha256_hex="d" * 64,
        )
        db_session.add(f1)
        db_session.flush()
        db_session.add(f2)
        with pytest.raises(IntegrityError):
            db_session.flush()

    def test_version_label_unique_per_document(self, db_session, registered_document):
        db_session.add(
            DocumentVersion(
                legal_document_id=registered_document.id, version_label="as-published 2020"
            )
        )
        db_session.flush()
        db_session.add(
            DocumentVersion(
                legal_document_id=registered_document.id, version_label="as-published 2020"
            )
        )
        with pytest.raises(IntegrityError):
            db_session.flush()

    def test_same_label_allowed_across_documents(self, db_session, jurisdiction_and_source, registered_document):
        jurisdiction, source = jurisdiction_and_source
        doc2 = LegalDocument(
            jurisdiction_id=jurisdiction.id,
            source_id=source.id,
            document_type="law",
            title_en="Doc Two",
        )
        db_session.add(doc2)
        db_session.flush()
        db_session.add(
            DocumentVersion(
                legal_document_id=registered_document.id, version_label="as-published 2020"
            )
        )
        db_session.add(
            DocumentVersion(legal_document_id=doc2.id, version_label="as-published 2020")
        )
        db_session.flush()  # no error

    def test_segment_ordinal_unique_per_extraction(
        self, pipeline, db_session, registered_document
    ):
        document = registered_document
        outcome = pipeline.receive_file(
            db_session, document, data=make_pdf_en_bytes_helper()
        )
        db_session.flush()
        duplicate = DocumentSegment(
            document_extraction_id=outcome.extraction.id,
            segment_type="other",
            ordinal=1,  # already taken by the root segment
            char_start=0,
            char_end=1,
        )
        db_session.add(duplicate)
        with pytest.raises(IntegrityError):
            db_session.flush()

    def test_only_one_current_version_per_document(
        self, pipeline, db_session, registered_document
    ):
        """Partial unique index: at most one is_current version per document."""
        document = registered_document
        db_session.flush()
        v1 = DocumentVersion(
            legal_document_id=document.id, version_label="v1", is_current=True
        )
        db_session.add(v1)
        db_session.flush()
        v2 = DocumentVersion(
            legal_document_id=document.id, version_label="v2", is_current=True
        )
        db_session.add(v2)
        with pytest.raises(IntegrityError):
            db_session.flush()


class TestCheckConstraints:
    def test_title_required(self, db_session, jurisdiction_and_source):
        jurisdiction, source = jurisdiction_and_source
        document = LegalDocument(
            jurisdiction_id=jurisdiction.id,
            source_id=source.id,
            document_type="law",
            title_ar=None,
            title_en=None,
        )
        db_session.add(document)
        with pytest.raises(IntegrityError):
            db_session.flush()

    def test_document_year_range(self, db_session, jurisdiction_and_source):
        jurisdiction, source = jurisdiction_and_source
        document = LegalDocument(
            jurisdiction_id=jurisdiction.id,
            source_id=source.id,
            document_type="law",
            title_en="Bad year",
            document_year=1700,  # below 1800
        )
        db_session.add(document)
        with pytest.raises(IntegrityError):
            db_session.flush()

    def test_file_size_positive(self, db_session, registered_document):
        file = DocumentFile(
            legal_document_id=registered_document.id,
            storage_key="documents/x/empty.pdf",
            mime_type_detected="application/pdf",
            file_size_bytes=0,
            sha256_hex="e" * 64,
        )
        db_session.add(file)
        with pytest.raises(IntegrityError):
            db_session.flush()

    def test_segment_char_range_valid(
        self, pipeline, db_session, registered_document
    ):
        document = registered_document
        outcome = pipeline.receive_file(
            db_session, document, data=make_pdf_en_bytes_helper()
        )
        db_session.flush()
        bad = DocumentSegment(
            document_extraction_id=outcome.extraction.id,
            segment_type="other",
            ordinal=999,
            char_start=50,
            char_end=10,  # invalid
        )
        db_session.add(bad)
        with pytest.raises(IntegrityError):
            db_session.flush()


class TestRelationshipNavigation:
    def test_document_to_files_and_extractions(
        self, pipeline, db_session, registered_document
    ):
        document = registered_document
        outcome = pipeline.receive_file(
            db_session, document, data=make_pdf_en_bytes_helper()
        )
        db_session.flush()
        reloaded = db_session.get(LegalDocument, document.id)
        assert len(reloaded.files) == 1
        assert reloaded.files[0].id == outcome.file.id
        assert len(reloaded.files[0].extractions) == 1
        assert reloaded.files[0].extractions[0].id == outcome.extraction.id

    def test_source_relationship(self, db_session, registered_document):
        reloaded = db_session.get(LegalDocument, registered_document.id)
        assert reloaded.source is not None
        assert reloaded.source.authority_name == "Test Authority"
        assert reloaded.jurisdiction.jurisdiction_code == "JO-TEST"

    def test_extraction_to_normalization_traceability(
        self, pipeline, db_session, registered_document
    ):
        document = registered_document
        pipeline.receive_file(db_session, document, data=make_pdf_en_bytes_helper())
        db_session.flush()
        reloaded = db_session.get(LegalDocument, document.id)
        extraction = reloaded.files[0].extractions[0]
        assert len(extraction.normalizations) == 1
        norm = extraction.normalizations[0]
        assert norm.document_extraction_id == extraction.id
        assert norm.profile_name == "arabic_search_v1"

    def test_segments_link_to_extraction(self, pipeline, db_session, registered_document):
        document = registered_document
        outcome = pipeline.receive_file(
            db_session, document, data=make_pdf_en_bytes_helper()
        )
        db_session.flush()
        segments = db_session.execute(
            select(DocumentSegment).where(
                DocumentSegment.document_extraction_id == outcome.extraction.id
            )
        ).scalars().all()
        assert len(segments) >= 5
        types = {s.segment_type for s in segments}
        # English "Chapter" headings map to segment_type "section".
        assert {"document", "section", "article", "paragraph"} <= types

    def test_source_rights_gate_defaults_closed(self, db_session, jurisdiction_and_source):
        _jurisdiction, source = jurisdiction_and_source
        reloaded = db_session.get(Source, source.id)
        assert reloaded.terms_review_status == "not_reviewed"
        assert reloaded.is_connection_approved is False
