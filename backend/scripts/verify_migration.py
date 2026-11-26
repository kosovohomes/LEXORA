"""One-shot migration verification against a real embedded PostgreSQL 16.

Runs: upgrade head -> inspect schema -> downgrade base -> upgrade head again.
This proves the chain is applied correctly AND reversible.

NOTE: the DATABASE_URL env var must be set; alembic/env.py reads it via
app.config settings (alembic.ini contains no credentials).

Run from backend/:
    DATABASE_URL="postgresql+psycopg://postgres@/lexora?host=<socket_dir>" \
        python scripts/verify_migration.py
"""

import os
import sys

from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

from alembic import command


def main() -> int:
    # Start the embedded PostgreSQL (keeps running for this process lifetime).
    pgdata = "/home/z/.pgsrv/lexora-test"
    import pgserver

    server = pgserver.get_server(pgdata)
    socket_dir = pgdata
    database_url = f"postgresql+psycopg://postgres@/lexora?host={socket_dir}"
    os.environ["DATABASE_URL"] = database_url

    # Ensure the target database exists.
    server.psql("CREATE DATABASE lexora") if "lexora" not in server.psql(
        "select datname from pg_database where datname='lexora'"
    ) else None
    engine = create_engine(database_url)

    cfg = Config("alembic.ini")

    print("== upgrade head ==")
    command.upgrade(cfg, "head")

    insp = inspect(engine)
    tables = sorted(insp.get_table_names())
    expected = {
        "alembic_version",
        "document_extractions",
        "document_files",
        "document_normalizations",
        "document_processing_errors",
        "document_processing_jobs",
        "document_segments",
        "document_versions",
        "jurisdictions",
        "legal_documents",
        "sources",
    }
    missing = expected - set(tables)
    assert not missing, f"missing tables after upgrade: {missing}"
    print("tables:", tables)

    with engine.connect() as conn:
        codes = [r[0] for r in conn.execute(
            text("select jurisdiction_code from jurisdictions order by jurisdiction_code")
        )]
        print("seeded jurisdictions:", codes)
        assert "JO-NATIONAL" in codes
        version = conn.execute(text("select version_num from alembic_version")).scalar()
        print("alembic version:", version)

    print("== downgrade base ==")
    command.downgrade(cfg, "base")
    insp = inspect(engine)
    remaining = [t for t in insp.get_table_names() if t != "alembic_version"]
    assert remaining == [], f"downgrade left tables behind: {remaining}"
    print("all ingestion/reference tables removed")

    print("== upgrade head (again) ==")
    command.upgrade(cfg, "head")
    insp = inspect(engine)
    assert expected.issubset(set(insp.get_table_names()))
    print("re-applied successfully")

    print("MIGRATION VERIFICATION PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
