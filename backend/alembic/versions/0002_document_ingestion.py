"""Document ingestion entities (Milestone 3.1).

Tables:
- legal_documents          abstract registered instrument (provenance mandatory)
- document_files           immutable physical originals (checksum, internal keys)
- document_versions        logical renditions (as-published / consolidated / translation)
- document_extractions     per-file extracted text (exact, checksummed)
- document_normalizations  normalized representations (separate, lossy-flagged)
- document_segments        structural segments with char/page anchors
- document_processing_jobs stage executions
- document_processing_errors structured errors with stable codes

Schema decisions affecting future versioning and legal provenance:
1. legal_documents.source_id is NOT NULL (provenance enforced at schema level).
2. Dates carry explicit *_date_verified flags; NULL = unknown, never guessed.
3. legal_status defaults to 'unknown'; the pipeline never sets legal status.
4. document_files has UNIQUE(storage_key) and UNIQUE(legal_document_id,
   sha256_hex) for duplicate detection; originals are append-only.
5. document_versions.is_current is never set automatically; a partial unique
   index guarantees at most one current rendition per document.
6. document_segments stores char_start/char_end offsets into the extraction
   text, so every future citation can be verified against the extraction.
7. All foreign keys are ON DELETE RESTRICT: legal data is never deleted
   implicitly (withdrawal preserves history per the legal-data policy).

Revision ID: 0002_document_ingestion
Revises: 0001_base_reference
Create Date: 2026-11-26
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

from alembic import op

revision: str = "0002_document_ingestion"
down_revision: str | None = "0001_base_reference"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

json_variant = JSONB().with_variant(sa.JSON(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "legal_documents",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("jurisdiction_id", UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("source_id", UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("document_type", sa.String(length=50), nullable=False, server_default="other"),
        sa.Column("title_ar", sa.String(length=1000), nullable=True),
        sa.Column("title_en", sa.String(length=1000), nullable=True),
        sa.Column("document_number", sa.String(length=100), nullable=True),
        sa.Column("document_year", sa.SmallInteger(), nullable=True),
        sa.Column("issuing_authority", sa.String(length=255), nullable=True),
        sa.Column("publication_date", sa.Date(), nullable=True),
        sa.Column("publication_date_verified", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("effective_date", sa.Date(), nullable=True),
        sa.Column("effective_date_verified", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("repeal_date", sa.Date(), nullable=True),
        sa.Column("repeal_date_verified", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("legal_status", sa.String(length=30), nullable=False, server_default="unknown"),
        sa.Column("language", sa.String(length=10), nullable=False, server_default="ar"),
        sa.Column("verification_status", sa.String(length=30), nullable=False, server_default="discovered", index=True),
        sa.Column("pipeline_status", sa.String(length=30), nullable=False, server_default="registered"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(
            ["jurisdiction_id"], ["jurisdictions.id"],
            name="fk_legal_documents_jurisdiction_id", ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"], ["sources.id"],
            name="fk_legal_documents_source_id", ondelete="RESTRICT",
        ),
        sa.CheckConstraint("title_ar IS NOT NULL OR title_en IS NOT NULL", name="ck_legal_documents_title_present"),
        sa.CheckConstraint(
            "document_year IS NULL OR (document_year BETWEEN 1800 AND 2100)",
            name="ck_legal_documents_document_year_range",
        ),
    )
    op.create_index(
        "ix_legal_documents_jurisdiction_type", "legal_documents", ["jurisdiction_id", "document_type"]
    )
    op.create_index(
        "ix_legal_documents_number_year",
        "legal_documents",
        ["jurisdiction_id", "document_number", "document_year"],
    )
    op.create_index("ix_legal_documents_pipeline_status", "legal_documents", ["pipeline_status"])

    op.create_table(
        "document_files",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("legal_document_id", UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("file_role", sa.String(length=20), nullable=False, server_default="original"),
        sa.Column("storage_backend", sa.String(length=20), nullable=False, server_default="local"),
        sa.Column("storage_key", sa.String(length=500), nullable=False),
        sa.Column("original_filename", sa.String(length=500), nullable=True),
        sa.Column("mime_type_detected", sa.String(length=100), nullable=False),
        sa.Column("mime_type_declared", sa.String(length=100), nullable=True),
        sa.Column("file_size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("sha256_hex", sa.String(length=64), nullable=False),
        sa.Column("checksum_algorithm", sa.String(length=20), nullable=False, server_default="sha256"),
        sa.Column("source_url", sa.String(length=2048), nullable=True),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("is_immutable", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(
            ["legal_document_id"], ["legal_documents.id"],
            name="fk_document_files_legal_document_id", ondelete="RESTRICT",
        ),
        sa.CheckConstraint("file_size_bytes > 0", name="ck_document_files_file_size_positive"),
        sa.UniqueConstraint("storage_key", name="uq_document_files_storage_key"),
        sa.UniqueConstraint("legal_document_id", "sha256_hex", name="uq_document_files_legal_document_id_sha256_hex"),
    )
    op.create_index("ix_document_files_sha256", "document_files", ["sha256_hex"])

    op.create_table(
        "document_versions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("legal_document_id", UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("version_label", sa.String(length=100), nullable=False),
        sa.Column("rendition_type", sa.String(length=30), nullable=False, server_default="as_published"),
        sa.Column("source_document_file_id", UUID(as_uuid=True), nullable=True),
        sa.Column("is_current", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("valid_from", sa.Date(), nullable=True),
        sa.Column("valid_to", sa.Date(), nullable=True),
        sa.Column("language", sa.String(length=10), nullable=True),
        sa.Column("verification_status", sa.String(length=30), nullable=False, server_default="unverified"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(
            ["legal_document_id"], ["legal_documents.id"],
            name="fk_document_versions_legal_document_id", ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["source_document_file_id"], ["document_files.id"],
            name="fk_document_versions_source_document_file_id", ondelete="RESTRICT",
        ),
        sa.UniqueConstraint(
            "legal_document_id", "version_label", name="uq_document_versions_legal_document_id_version_label"
        ),
    )
    # At most one "current" rendition per document (partial unique index).
    op.create_index(
        "uq_document_versions_one_current_per_document",
        "document_versions",
        ["legal_document_id"],
        unique=True,
        postgresql_where=sa.text("is_current"),
    )

    op.create_table(
        "document_extractions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("document_file_id", UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("extraction_method", sa.String(length=30), nullable=False),
        sa.Column("extractor_version", sa.String(length=50), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="succeeded"),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("charset", sa.String(length=50), nullable=True),
        sa.Column("language_detected", sa.String(length=10), nullable=True),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("low_text_page_count", sa.Integer(), nullable=True),
        sa.Column("text_original", sa.Text(), nullable=True),
        sa.Column("text_sha256", sa.String(length=64), nullable=True),
        sa.Column("error_summary", sa.String(length=500), nullable=True),
        sa.Column("warnings", json_variant, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(
            ["document_file_id"], ["document_files.id"],
            name="fk_document_extractions_document_file_id", ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
            name="ck_document_extractions_confidence_range",
        ),
        sa.CheckConstraint(
            "page_count IS NULL OR page_count >= 0", name="ck_document_extractions_page_count_nonnegative"
        ),
    )
    op.create_index("ix_document_extractions_file_status", "document_extractions", ["document_file_id", "status"])

    op.create_table(
        "document_normalizations",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("document_extraction_id", UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("profile_name", sa.String(length=50), nullable=False),
        sa.Column("profile_version", sa.String(length=20), nullable=False),
        sa.Column("is_lossy", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("text_normalized", sa.Text(), nullable=False),
        sa.Column("text_normalized_sha256", sa.String(length=64), nullable=False),
        sa.Column("transform_counts", json_variant, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(
            ["document_extraction_id"], ["document_extractions.id"],
            name="fk_document_normalizations_document_extraction_id", ondelete="RESTRICT",
        ),
        sa.UniqueConstraint(
            "document_extraction_id", "profile_name", "profile_version",
            name="uq_document_normalizations_extraction_profile",
        ),
    )

    op.create_table(
        "document_segments",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("document_extraction_id", UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("document_version_id", UUID(as_uuid=True), nullable=True, index=True),
        sa.Column("parent_segment_id", UUID(as_uuid=True), nullable=True, index=True),
        sa.Column("segment_type", sa.String(length=30), nullable=False),
        sa.Column("segment_number", sa.String(length=100), nullable=True),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("heading", sa.String(length=500), nullable=True),
        sa.Column("text_original", sa.Text(), nullable=True),
        sa.Column("text_normalized", sa.Text(), nullable=True),
        sa.Column("char_start", sa.Integer(), nullable=False),
        sa.Column("char_end", sa.Integer(), nullable=False),
        sa.Column("page_start", sa.Integer(), nullable=True),
        sa.Column("page_end", sa.Integer(), nullable=True),
        sa.Column("match_confidence", sa.Float(), nullable=True),
        sa.Column("needs_review", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("language", sa.String(length=10), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(
            ["document_extraction_id"], ["document_extractions.id"],
            name="fk_document_segments_document_extraction_id", ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["document_version_id"], ["document_versions.id"],
            name="fk_document_segments_document_version_id", ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["parent_segment_id"], ["document_segments.id"],
            name="fk_document_segments_parent_segment_id", ondelete="RESTRICT",
        ),
        sa.CheckConstraint("char_end >= char_start", name="ck_document_segments_char_range_valid"),
        sa.CheckConstraint(
            "match_confidence IS NULL OR (match_confidence >= 0 AND match_confidence <= 1)",
            name="ck_document_segments_confidence_range",
        ),
        sa.UniqueConstraint(
            "document_extraction_id", "ordinal", name="uq_document_segments_extraction_ordinal"
        ),
    )
    op.create_index(
        "ix_document_segments_extraction_type", "document_segments", ["document_extraction_id", "segment_type"]
    )
    op.create_index("ix_document_segments_parent", "document_segments", ["parent_segment_id"])

    op.create_table(
        "document_processing_jobs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("legal_document_id", UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("document_file_id", UUID(as_uuid=True), nullable=True, index=True),
        sa.Column("job_type", sa.String(length=30), nullable=False, server_default="pipeline"),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
        sa.Column("attempt", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("detail", json_variant, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(
            ["legal_document_id"], ["legal_documents.id"],
            name="fk_document_processing_jobs_legal_document_id", ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["document_file_id"], ["document_files.id"],
            name="fk_document_processing_jobs_document_file_id", ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "attempt >= 1", name="ck_document_processing_jobs_attempt_positive"
        ),
    )
    op.create_index(
        "ix_document_processing_jobs_document_created",
        "document_processing_jobs",
        ["legal_document_id", "created_at"],
    )
    op.create_index("ix_document_processing_jobs_status", "document_processing_jobs", ["status"])

    op.create_table(
        "document_processing_errors",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("legal_document_id", UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("document_file_id", UUID(as_uuid=True), nullable=True),
        sa.Column("extraction_id", UUID(as_uuid=True), nullable=True),
        sa.Column("job_id", UUID(as_uuid=True), nullable=True, index=True),
        sa.Column("stage", sa.String(length=30), nullable=False),
        sa.Column("error_code", sa.String(length=100), nullable=False),
        sa.Column("message", sa.String(length=1000), nullable=False),
        sa.Column("detail", json_variant, nullable=True),
        sa.Column("is_recoverable", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(
            ["legal_document_id"], ["legal_documents.id"],
            name="fk_document_processing_errors_legal_document_id", ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["document_file_id"], ["document_files.id"],
            name="fk_document_processing_errors_document_file_id", ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["extraction_id"], ["document_extractions.id"],
            name="fk_document_processing_errors_extraction_id", ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["job_id"], ["document_processing_jobs.id"],
            name="fk_document_processing_errors_job_id", ondelete="RESTRICT",
        ),
    )
    op.create_index(
        "ix_document_processing_errors_document_created",
        "document_processing_errors",
        ["legal_document_id", "created_at"],
    )
    op.create_index("ix_document_processing_errors_code", "document_processing_errors", ["error_code"])


def downgrade() -> None:
    op.drop_table("document_processing_errors")
    op.drop_table("document_processing_jobs")
    op.drop_table("document_segments")
    op.drop_table("document_normalizations")
    op.drop_table("document_extractions")
    op.drop_index("uq_document_versions_one_current_per_document", table_name="document_versions")
    op.drop_table("document_versions")
    op.drop_table("document_files")
    op.drop_table("legal_documents")
