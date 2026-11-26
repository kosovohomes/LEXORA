"""Reference entities: jurisdictions and sources.

These materialize the logical model documented in docs/DATABASE_SCHEMA.md
("jurisdictions", "sources"). They are configuration/reference data, not legal
content. `sources` carries the rights-review gate fields required by
docs/LEGAL_DATA_POLICY.md before any collection from a source may occur.
"""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.domain.enums import (
    SourceHealthStatus,
    SourceType,
    TermsReviewStatus,
)


class Jurisdiction(Base):
    """A jurisdiction (country or subnational scope).

    jurisdiction_code examples: JO-NATIONAL, AE-FEDERAL, AE-DU.
    Subnational instruments (e.g. emirate-level) must reference their own
    jurisdiction row; country-wide applicability is never assumed.
    """

    __tablename__ = "jurisdictions"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    country_code: Mapped[str] = mapped_column(String(2), nullable=False, index=True)
    jurisdiction_code: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    name_ar: Mapped[str | None] = mapped_column(String(200), nullable=True)
    parent_jurisdiction_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("jurisdictions.id", name="fk_jurisdictions_parent_jurisdiction_id", ondelete="RESTRICT"),
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    sources: Mapped[list["Source"]] = relationship(back_populates="jurisdiction")

    def __repr__(self) -> str:
        return f"<Jurisdiction {self.jurisdiction_code}>"


class Source(Base):
    """An official source of legal material.

    Rights gate: no automated collection from a source is permitted unless
    terms_review_status in (approved, approved_with_conditions) AND
    is_connection_approved is true. Both flags default to the closed state.
    """

    __tablename__ = "sources"
    __table_args__ = (
        UniqueConstraint("jurisdiction_id", "source_name", name="uq_sources_jurisdiction_id_source_name"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    jurisdiction_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("jurisdictions.id", name="fk_sources_jurisdiction_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    authority_name: Mapped[str] = mapped_column(String(255), nullable=False)
    source_name: Mapped[str] = mapped_column(String(255), nullable=False)
    canonical_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    source_type: Mapped[str] = mapped_column(
        String(50), nullable=False, default=SourceType.OTHER, server_default=SourceType.OTHER
    )
    access_method: Mapped[str] = mapped_column(
        String(50), nullable=False, server_default="manual_upload"
    )
    terms_review_status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default=TermsReviewStatus.NOT_REVIEWED,
        server_default=TermsReviewStatus.NOT_REVIEWED,
    )
    is_connection_approved: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    check_frequency: Mapped[str | None] = mapped_column(String(50), nullable=True)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_successful_check_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    health_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=SourceHealthStatus.UNKNOWN,
        server_default=SourceHealthStatus.UNKNOWN,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    jurisdiction: Mapped[Jurisdiction] = relationship(back_populates="sources")

    def __repr__(self) -> str:
        return f"<Source {self.source_name!r}>"
