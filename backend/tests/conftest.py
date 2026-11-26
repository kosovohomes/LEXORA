"""Pytest configuration.

Boots an embedded PostgreSQL (pgserver) for the whole test session, applies
migrations, and provides per-test sessions with clean tables.

Environment variables are set BEFORE importing app modules because
app.config.Settings reads DATABASE_URL at import time.
"""

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]  # backend/tests -> backend? -> repo
BACKEND_DIR = Path(__file__).resolve().parents[1]
PGDATA = "/home/z/.pgsrv/lexora-pytest"
DB_NAME = "lexora_test"
DATABASE_URL = f"postgresql+psycopg://postgres@/{DB_NAME}?host={PGDATA}"

os.environ["DATABASE_URL"] = DATABASE_URL
os.environ.setdefault("APP_ENV", "test")

import pytest  # noqa: E402
from alembic.config import Config  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402

from alembic import command  # noqa: E402
from app.ingestion.pipeline import IngestionPipeline  # noqa: E402
from app.storage.local import LocalObjectStorage  # noqa: E402

TABLES = [
    "document_processing_errors",
    "document_processing_jobs",
    "document_segments",
    "document_normalizations",
    "document_extractions",
    "document_versions",
    "document_files",
    "legal_documents",
    "sources",
    "jurisdictions",
]


@pytest.fixture(scope="session")
def pg_server():
    import pgserver

    server = pgserver.get_server(PGDATA)
    exists = DB_NAME in server.psql(
        f"select datname from pg_database where datname='{DB_NAME}'"
    )
    if not exists:
        server.psql(f"CREATE DATABASE {DB_NAME}")
    # Apply migrations to the test database.
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    os.environ["DATABASE_URL"] = DATABASE_URL
    command.upgrade(cfg, "head")
    yield server


@pytest.fixture(scope="session")
def engine(pg_server):
    return create_engine(DATABASE_URL, future=True)


@pytest.fixture()
def db_session(engine) -> Session:
    factory = sessionmaker(bind=engine, expire_on_commit=False, future=True)
    session = factory()
    try:
        yield session
    finally:
        session.rollback()
        session.close()
        # Clean slate for the next test (test data is synthetic only).
        with engine.begin() as conn:
            conn.execute(text(f"TRUNCATE {', '.join(TABLES)} CASCADE"))


@pytest.fixture()
def storage(tmp_path) -> LocalObjectStorage:
    return LocalObjectStorage(tmp_path / "storage")


@pytest.fixture()
def pipeline(storage) -> IngestionPipeline:
    return IngestionPipeline(storage)


@pytest.fixture()
def jurisdiction_and_source(db_session):
    """Create a jurisdiction + source pair for registration tests."""
    from uuid import uuid4

    from app.models.reference import Jurisdiction, Source

    jurisdiction = Jurisdiction(
        id=uuid4(),
        country_code="JO",
        jurisdiction_code="JO-TEST",
        name="Test Jurisdiction",
        is_active=True,
    )
    source = Source(
        id=uuid4(),
        jurisdiction_id=jurisdiction.id,
        authority_name="Test Authority",
        source_name="Test Source",
        source_type="official_gazette",
        access_method="manual_upload",
    )
    db_session.add(jurisdiction)
    db_session.add(source)
    db_session.flush()
    return jurisdiction, source


@pytest.fixture()
def client(db_session, storage):
    """TestClient with the app's DB and storage dependencies overridden."""
    from fastapi.testclient import TestClient

    from app.api.deps import get_db, get_storage
    from app.main import app

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_storage] = lambda: storage
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()
