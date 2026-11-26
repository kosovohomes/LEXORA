"""Configuration normalization tests (hosted-database compatibility).

The Neon integration on Vercel (and several other hosted Postgres
providers) inject plain ``postgresql://`` URLs. SQLAlchemy loads the
installed psycopg 3 driver only through ``postgresql+psycopg://``, so the
settings layer must upgrade the scheme automatically.
"""

from app.config import Settings


def test_bare_postgresql_scheme_is_upgraded_to_psycopg3():
    settings = Settings(database_url="postgresql://user:pass@ep-host/db?sslmode=require")
    assert settings.database_url == "postgresql+psycopg://user:pass@ep-host/db?sslmode=require"


def test_legacy_postgres_scheme_is_upgraded_to_psycopg3():
    settings = Settings(database_url="postgres://user:pass@ep-host/db")
    assert settings.database_url == "postgresql+psycopg://user:pass@ep-host/db"


def test_explicit_psycopg3_scheme_is_untouched():
    url = "postgresql+psycopg://user:pass@ep-host/db?sslmode=require"
    assert Settings(database_url=url).database_url == url


def test_other_dialects_are_untouched():
    url = "sqlite:///tmp/lexora-test.db"
    assert Settings(database_url=url).database_url == url


def test_default_url_keeps_psycopg3_dialect():
    assert Settings().database_url.startswith("postgresql+psycopg://")
