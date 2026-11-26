"""Processing orchestration entities: jobs and errors.

Every pipeline stage records a job; every failure records a structured error
row with a stable machine-readable code. Source failures are never interpreted
as "no change" - they are explicit, queryable records.
"""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.domain.enums import JobStatus, JobType

JSONVariant = JSONB().with_variant(JSON(), "sqlite")


class DocumentProcessingJob(Base):
    """One execution of one pipeline stage for a document (or file)."""

    __tablename__ = "document_processing_jobs"
    __table_args__ = (
        CheckConstraint("attempt >= 1", name="ck_document_processing_jobs_attempt_positive"),
        Index("ix_document_processing_jobs_document_created", "legal_document_id", "created_at"),
        Index("ix_document_processing_jobs_status", "status"),
    )

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )
    legal_document_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("legal_documents.id", name="fk_document_processing_jobs_legal_document_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    document_file_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("document_files.id", name="fk_document_processing_jobs_document_file_id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    job_type: Mapped[str] = mapped_column(
        String(30), nullable=False, default=JobType.PIPELINE
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=JobStatus.PENDING, server_default=JobStatus.PENDING
    )
    attempt: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    detail: Mapped[dict | None] = mapped_column(JSONVariant, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    legal_document = relationship("LegalDocument", back_populates="jobs")
    errors: Mapped[list["DocumentProcessingError"]] = relationship(back_populates="job")

    def __repr__(self) -> str:
        return f"<DocumentProcessingJob {self.id} {self.job_type}:{self.status}>"


class DocumentProcessingError(Base):
    """A structured processing error with a stable machine-readable code."""

    __tablename__ = "document_processing_errors"
    __table_args__ = (
        Index("ix_document_processing_errors_document_created", "legal_document_id", "created_at"),
        Index("ix_document_processing_errors_code", "error_code"),
    )

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )
    legal_document_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(
            "legal_documents.id",
            name="fk_document_processing_errors_legal_document_id",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )
    document_file_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(
            "document_files.id",
            name="fk_document_processing_errors_document_file_id",
            ondelete="RESTRICT",
        ),
        nullable=True,
    )
    extraction_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(
            "document_extractions.id",
            name="fk_document_processing_errors_extraction_id",
            ondelete="RESTRICT",
        ),
        nullable=True,
    )
    job_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(
            "document_processing_jobs.id",
            name="fk_document_processing_errors_job_id",
            ondelete="RESTRICT",
        ),
        nullable=True,
        index=True,
    )
    stage: Mapped[str] = mapped_column(String(30), nullable=False)
    error_code: Mapped[str] = mapped_column(String(100), nullable=False)
    message: Mapped[str] = mapped_column(String(1000), nullable=False)
    detail: Mapped[dict | None] = mapped_column(JSONVariant, nullable=True)
    is_recoverable: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    job = relationship("DocumentProcessingJob", back_populates="errors")

    def __repr__(self) -> str:
        return f"<DocumentProcessingError {self.id} {self.error_code}>"
