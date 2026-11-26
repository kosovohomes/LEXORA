"""Migration reversibility test on a scratch database (real PostgreSQL)."""

import os

import pytest
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

from alembic import command
from tests.conftest import BACKEND_DIR, PGDATA

pytestmark = pytest.mark.requires_postgres


@pytest.fixture(scope="module")
def scratch_database(pg_server):
    name = "lexora_migration_test"
    exists = name in pg_server.psql(
        f"select datname from pg_database where datname='{name}'"
    )
    if not exists:
        pg_server.psql(f"CREATE DATABASE {name}")
    else:
        pg_server.psql(f"DROP DATABASE {name} WITH (FORCE)")
        pg_server.psql(f"CREATE DATABASE {name}")
    url = f"postgresql+psycopg://postgres@/{name}?host={PGDATA}"
    old_url = os.environ.get("DATABASE_URL")
    yield url
    if old_url is not None:
        os.environ["DATABASE_URL"] = old_url
    pg_server.psql(f"DROP DATABASE {name} WITH (FORCE)")


def _config(url: str) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    os.environ["DATABASE_URL"] = url
    return cfg


def test_migration_upgrade_downgrade_upgrade(scratch_database):
    url = scratch_database
    cfg = _config(url)
    engine = create_engine(url)

    command.upgrade(cfg, "head")
    tables = set(inspect(engine).get_table_names())
    for required in (
        "jurisdictions", "sources", "legal_documents", "document_files",
        "document_versions", "document_extractions", "document_normalizations",
        "document_segments", "document_processing_jobs", "document_processing_errors",
    ):
        assert required in tables, required

    with engine.connect() as conn:
        version = conn.execute(text("select version_num from alembic_version")).scalar()
        assert version == "0002_document_ingestion"
        seeded = conn.execute(
            text("select count(*) from jurisdictions")
        ).scalar()
        assert seeded >= 7  # configuration metadata seed

    command.downgrade(cfg, "base")
    remaining = set(inspect(engine).get_table_names()) - {"alembic_version"}
    assert remaining == set(), remaining

    command.upgrade(cfg, "head")
    assert "legal_documents" in inspect(engine).get_table_names()
