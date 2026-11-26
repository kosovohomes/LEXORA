"""Base reference tables: jurisdictions and sources.

Materializes the logical model in docs/DATABASE_SCHEMA.md. This migration
seeds jurisdiction CONFIGURATION rows only (ISO country codes + scope) - it
contains no legal texts, no instruments, and no legal-status claims.

The sources table includes the rights-review gate fields required by
docs/LEGAL_DATA_POLICY.md: no automated collection is permitted from a source
unless terms_review_status is approved and is_connection_approved is true.
Both default to the closed state.

Revision ID: 0001_base_reference
Revises:
Create Date: 2026-11-26
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

from alembic import op

revision: str = "0001_base_reference"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "jurisdictions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("country_code", sa.String(length=2), nullable=False, index=True),
        sa.Column("jurisdiction_code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("name_ar", sa.String(length=200), nullable=True),
        sa.Column(
            "parent_jurisdiction_id",
            UUID(as_uuid=True),
            sa.ForeignKey(
                "jurisdictions.id",
                name="fk_jurisdictions_parent_jurisdiction_id",
                ondelete="RESTRICT",
            ),
            nullable=True,
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("jurisdiction_code", name="uq_jurisdictions_jurisdiction_code"),
    )

    op.create_table(
        "sources",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("jurisdiction_id", UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("authority_name", sa.String(length=255), nullable=False),
        sa.Column("source_name", sa.String(length=255), nullable=False),
        sa.Column("canonical_url", sa.String(length=2048), nullable=True),
        sa.Column("source_type", sa.String(length=50), nullable=False, server_default="other"),
        sa.Column("access_method", sa.String(length=50), nullable=False, server_default="manual_upload"),
        sa.Column("terms_review_status", sa.String(length=50), nullable=False, server_default="not_reviewed"),
        sa.Column("is_connection_approved", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("check_frequency", sa.String(length=50), nullable=True),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_successful_check_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("health_status", sa.String(length=20), nullable=False, server_default="unknown"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(
            ["jurisdiction_id"],
            ["jurisdictions.id"],
            name="fk_sources_jurisdiction_id",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("jurisdiction_id", "source_name", name="uq_sources_jurisdiction_id_source_name"),
    )

    # --- Configuration seed: jurisdiction identifiers only. ---
    # These are scope identifiers, not coverage or legal-status claims.
    jurisdiction_table = sa.table(
        "jurisdictions",
        sa.column("id", UUID(as_uuid=True)),
        sa.column("country_code", sa.String),
        sa.column("jurisdiction_code", sa.String),
        sa.column("name", sa.String),
        sa.column("name_ar", sa.String),
        sa.column("is_active", sa.Boolean),
    )
    seeds = [
        ("JO", "JO-NATIONAL", "Jordan (national)", "الأردن"),
        ("AE", "AE-FEDERAL", "United Arab Emirates (federal)", "الإمارات العربية المتحدة"),
        ("AE", "AE-DU", "Dubai (emirate)", "دبي"),
        ("KW", "KW-NATIONAL", "Kuwait (national)", "الكويت"),
        ("SA", "SA-NATIONAL", "Saudi Arabia (national)", "المملكة العربية السعودية"),
        ("QA", "QA-NATIONAL", "Qatar (national)", "قطر"),
        ("BH", "BH-NATIONAL", "Bahrain (national)", "البحرين"),
    ]
    import uuid as _uuid

    for country, code, name, name_ar in seeds:
        op.execute(
            jurisdiction_table.insert().values(
                id=_uuid.uuid4(),
                country_code=country,
                jurisdiction_code=code,
                name=name,
                name_ar=name_ar,
                is_active=True,
            )
        )


def downgrade() -> None:
    op.drop_index("ix_sources_jurisdiction_id", table_name="sources")
    op.drop_table("sources")
    op.drop_table("jurisdictions")
