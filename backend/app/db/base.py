"""Declarative base with deterministic constraint naming conventions.

Deterministic names are required for reversible Alembic migrations:
downgrade operations must be able to reference constraints by stable names.
"""

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    # Check constraints are always explicitly named ("ck_<table>_<desc>"),
    # so the convention passes them through unchanged; the %(constraint_name)s
    # token must NOT be prefixed again or names double and exceed 63 bytes.
    "ck": "%(constraint_name)s",
    # Compact form: PostgreSQL limits identifiers to 63 bytes and the full
    # form (table+column+referred table) exceeds it for ingestion tables.
    "fk": "fk_%(table_name)s_%(column_0_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
