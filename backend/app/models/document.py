"""Core legal-document ingestion entities (Milestone 3.1).

Provenance invariants enforced here:
- legal_documents.source_id is NOT NULL: every registered document must name
  its authoritative source record.
- document_files are immutable originals; storage keys are internal UUID paths,
  never user-supplied filenames. Duplicates are rejected per document via
  UNIQUE(legal_document_id, sha256_hex).
- document_versions are logical renditions; nothing auto-marks a version
  current, and an amendment is always a separate legal document elsewhere.
- Extracted text (document_extractions.text_original) and normalized text
  (document_normalizations) are separate representations, each checksummed.
- Segments carry char/page anchors for future pinpoint citations.
"""

from datetime import date, datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import (
    CHAR,
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.domain.enums import (
    ExtractionMethod,
    ExtractionStatus,
    FileRole,
    LegalDocumentType,
    LegalStatus,
    PipelineStatus,
    RenditionType,
    StorageBackend,
    VerificationStatus,
)

# JSON column: JSONB on PostgreSQL (queryable), portable JSON elsewhere.
JSONVariant = JSONB().with_variant(JSON(), "sqlite")

if TYPE_CHECKING:
    from app.models.processing import DocumentProcessingJob


class LegalDocument(Base):
    """The abstract legal instrument as registered (not a physical file)."""

    __tablename__ = "legal_documents"
    __table_args__ = (
        CheckConstraint(
            "title_ar IS NOT NULL OR title_en IS NOT NULL",
            name="ck_legal_documents_title_present",
        ),
        CheckConstraint(
            "document_year IS NULL OR (document_year BETWEEN 1800 AND 2100)",
            name="ck_legal_documents_document_year_range",
        ),
        Index("ix_legal_documents_jurisdiction_type", "jurisdiction_id", "document_type"),
        Index(
            "ix_legal_documents_number_year",
            "jurisdiction_id",
            "document_number",
            "document_year",
        ),
        Index("ix_legal_documents_pipeline_status", "pipeline_status"),
    )

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )
    jurisdiction_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("jurisdictions.id", name="fk_legal_documents_jurisdiction_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    # Provenance is mandatory: a document must trace to its source record.
    source_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("sources.id", name="fk_legal_documents_source_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    document_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default=LegalDocumentType.OTHER,
        server_default=LegalDocumentType.OTHER,
    )

    # Titles: at least one of ar/en required (CHECK constraint above).
    title_ar: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    title_en: Mapped[str | None] = mapped_column(String(1000), nullable=True)

    document_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # SmallInteger matches migration 0002 (audit finding L1: model/DDL type alignment).
    document_year: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    issuing_authority: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Dates are populated ONLY when verified evidence exists (schema decision:
    # each date has an explicit *_date_verified flag; NULL means unknown).
    publication_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    publication_date_verified: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    effective_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    effective_date_verified: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    repeal_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    repeal_date_verified: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )

    # Legal status defaults to unknown and is NEVER inferred by the pipeline.
    legal_status: Mapped[str] = mapped_column(
        String(30), nullable=False, default=LegalStatus.UNKNOWN, server_default=LegalStatus.UNKNOWN
    )
    language: Mapped[str] = mapped_column(String(10), nullable=False, server_default="ar")

    # Policy verification states (docs/LEGAL_DATA_POLICY.md).
    verification_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default=VerificationStatus.DISCOVERED,
        server_default=VerificationStatus.DISCOVERED,
        index=True,
    )
    # Denormalized ingestion pipeline state.
    pipeline_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default=PipelineStatus.REGISTERED,
        server_default=PipelineStatus.REGISTERED,
    )

    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    jurisdiction = relationship("Jurisdiction")
    source = relationship("Source")
    files: Mapped[list["DocumentFile"]] = relationship(back_populates="legal_document")
    versions: Mapped[list["DocumentVersion"]] = relationship(back_populates="legal_document")
    jobs: Mapped[list["DocumentProcessingJob"]] = relationship(back_populates="legal_document")

    def __repr__(self) -> str:
        return f"<LegalDocument {self.id} {self.document_type}>"


class DocumentFile(Base):
    """An immutable physical file (original scan/PDF/HTML payload).

    storage_key is generated from internal identifiers only. original_filename
    is provenance metadata and is NEVER used to build storage paths.
    """

    __tablename__ = "document_files"
    __table_args__ = (
        # Duplicate detection: identical bytes for the same document rejected.
        UniqueConstraint(
            "legal_document_id", "sha256_hex", name="uq_document_files_legal_document_id_sha256_hex"
        ),
        CheckConstraint("file_size_bytes > 0", name="ck_document_files_file_size_positive"),
        Index("ix_document_files_sha256", "sha256_hex"),
    )

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )
    legal_document_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("legal_documents.id", name="fk_document_files_legal_document_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    file_role: Mapped[str] = mapped_column(
        String(20), nullable=False, default=FileRole.ORIGINAL, server_default=FileRole.ORIGINAL
    )
    storage_backend: Mapped[str] = mapped_column(
        String(20), nullable=False, default=StorageBackend.LOCAL, server_default=StorageBackend.LOCAL
    )
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False, unique=True)
    original_filename: Mapped[str | None] = mapped_column(String(500), nullable=True)

    mime_type_detected: Mapped[str] = mapped_column(String(100), nullable=False)
    mime_type_declared: Mapped[str | None] = mapped_column(String(100), nullable=True)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256_hex: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    checksum_algorithm: Mapped[str] = mapped_column(String(20), nullable=False, server_default="sha256")

    # Provenance of the retrieval, recorded by the operator/connector.
    source_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    retrieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    # All originals are immutable; no update/delete path exists in the API.
    is_immutable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    legal_document: Mapped[LegalDocument] = relationship(back_populates="files")
    extractions: Mapped[list["DocumentExtraction"]] = relationship(back_populates="document_file")

    def __repr__(self) -> str:
        return f"<DocumentFile {self.id} {self.mime_type_detected}>"


class DocumentVersion(Base):
    """A logical rendition of a document's content.

    `is_current` is never set by the ingestion pipeline; only an explicit
    human action may mark one rendition current per document (partial unique
    index created in the migration).
    """

    __tablename__ = "document_versions"
    __table_args__ = (
        UniqueConstraint(
            "legal_document_id", "version_label", name="uq_document_versions_legal_document_id_version_label"
        ),
    )

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )
    legal_document_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("legal_documents.id", name="fk_document_versions_legal_document_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    version_label: Mapped[str] = mapped_column(String(100), nullable=False)
    rendition_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default=RenditionType.AS_PUBLISHED,
        server_default=RenditionType.AS_PUBLISHED,
    )
    source_document_file_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("document_files.id", name="fk_document_versions_source_document_file_id", ondelete="RESTRICT"),
        nullable=True,
    )
    is_current: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    valid_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    valid_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    language: Mapped[str | None] = mapped_column(String(10), nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="unverified",
        server_default="unverified",
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    legal_document: Mapped[LegalDocument] = relationship(back_populates="versions")
    source_document_file = relationship("DocumentFile")
    segments: Mapped[list["DocumentSegment"]] = relationship(back_populates="document_version")

    def __repr__(self) -> str:
        return f"<DocumentVersion {self.id} {self.version_label!r}>"


class DocumentExtraction(Base):
    """The result of extracting text from one physical file.

    text_original is the exact extractor output and is written once; retries
    create new rows rather than overwriting. text_sha256 pins the content.
    """

    __tablename__ = "document_extractions"
    __table_args__ = (
        CheckConstraint(
            "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
            name="ck_document_extractions_confidence_range",
        ),
        CheckConstraint("page_count IS NULL OR page_count >= 0", name="ck_document_extractions_page_count_nonnegative"),
        Index("ix_document_extractions_file_status", "document_file_id", "status"),
    )

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )
    document_file_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("document_files.id", name="fk_document_extractions_document_file_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    extraction_method: Mapped[str] = mapped_column(
        String(30), nullable=False, default=ExtractionMethod.PYMUPDF_TEXT
    )
    extractor_version: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default=ExtractionStatus.SUCCEEDED
    )
    confidence: Mapped[float | None] = mapped_column(nullable=True)
    charset: Mapped[str | None] = mapped_column(String(50), nullable=True)
    language_detected: Mapped[str | None] = mapped_column(String(10), nullable=True)
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    low_text_page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)

    text_original: Mapped[str | None] = mapped_column(Text, nullable=True)
    text_sha256: Mapped[str | None] = mapped_column(CHAR(64), nullable=True)

    error_summary: Mapped[str | None] = mapped_column(String(500), nullable=True)
    warnings: Mapped[dict | list | None] = mapped_column(JSONVariant, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    document_file: Mapped[DocumentFile] = relationship(back_populates="extractions")
    normalizations: Mapped[list["DocumentNormalization"]] = relationship(back_populates="extraction")
    segments: Mapped[list["DocumentSegment"]] = relationship(back_populates="extraction")

    def __repr__(self) -> str:
        return f"<DocumentExtraction {self.id} {self.status}>"


class DocumentNormalization(Base):
    """A normalized text representation derived from one extraction.

    Critical rule: normalization NEVER modifies text_original; each normalized
    representation records the profile that produced it and per-step counts.
    """

    __tablename__ = "document_normalizations"
    __table_args__ = (
        UniqueConstraint(
            "document_extraction_id",
            "profile_name",
            "profile_version",
            name="uq_document_normalizations_extraction_profile",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )
    document_extraction_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(
            "document_extractions.id",
            name="fk_document_normalizations_document_extraction_id",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )
    profile_name: Mapped[str] = mapped_column(String(50), nullable=False)
    profile_version: Mapped[str] = mapped_column(String(20), nullable=False)
    is_lossy: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    text_normalized: Mapped[str] = mapped_column(Text, nullable=False)
    text_normalized_sha256: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    transform_counts: Mapped[dict | None] = mapped_column(JSONVariant, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    extraction: Mapped[DocumentExtraction] = relationship(back_populates="normalizations")

    def __repr__(self) -> str:
        return f"<DocumentNormalization {self.id} {self.profile_name}>"


class DocumentSegment(Base):
    """A structural segment (chapter/section/article/paragraph/...).

    char_start/char_end are offsets into document_extractions.text_original,
    enabling exact pinpoint citations and lossless reconstruction.
    """

    __tablename__ = "document_segments"
    __table_args__ = (
        CheckConstraint(
            "char_end >= char_start", name="ck_document_segments_char_range_valid"
        ),
        CheckConstraint(
            "match_confidence IS NULL OR (match_confidence >= 0 AND match_confidence <= 1)",
            name="ck_document_segments_confidence_range",
        ),
        UniqueConstraint("document_extraction_id", "ordinal", name="uq_document_segments_extraction_ordinal"),
        Index("ix_document_segments_extraction_type", "document_extraction_id", "segment_type"),
        Index("ix_document_segments_parent", "parent_segment_id"),
    )

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )
    document_extraction_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(
            "document_extractions.id",
            name="fk_document_segments_document_extraction_id",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )
    document_version_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("document_versions.id", name="fk_document_segments_document_version_id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    parent_segment_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("document_segments.id", name="fk_document_segments_parent_segment_id", ondelete="RESTRICT"),
        nullable=True,
    )
    segment_type: Mapped[str] = mapped_column(String(30), nullable=False)
    segment_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False)
    heading: Mapped[str | None] = mapped_column(String(500), nullable=True)
    text_original: Mapped[str | None] = mapped_column(Text, nullable=True)
    text_normalized: Mapped[str | None] = mapped_column(Text, nullable=True)
    char_start: Mapped[int] = mapped_column(Integer, nullable=False)
    char_end: Mapped[int] = mapped_column(Integer, nullable=False)
    page_start: Mapped[int | None] = mapped_column(Integer, nullable=True)
    page_end: Mapped[int | None] = mapped_column(Integer, nullable=True)
    match_confidence: Mapped[float | None] = mapped_column(nullable=True)
    needs_review: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    language: Mapped[str | None] = mapped_column(String(10), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    extraction: Mapped[DocumentExtraction] = relationship(back_populates="segments")
    document_version = relationship("DocumentVersion", back_populates="segments")
    parent = relationship("DocumentSegment", remote_side=[id])

    def __repr__(self) -> str:
        return f"<DocumentSegment {self.id} {self.segment_type}#{self.ordinal}>"
