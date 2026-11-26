"""Alembic environment for LEXORA.

The database URL always comes from application settings (DATABASE_URL env var
or .env), never from alembic.ini, so credentials stay out of committed files.
The engine is constructed directly from the settings URL (not via
engine_from_config) to avoid ConfigParser %-escaping issues with URLs that
contain encoded characters (e.g. socket paths).
"""

import os
from logging.config import fileConfig

from sqlalchemy import create_engine, pool

from alembic import context
from app.config import settings
from app.db.base import Base
from app.db.engine import import_all_models

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)


def _database_url() -> str:
    """Resolve the URL at call time: env var wins over cached settings.

    Alembic loads env.py once per command, so this stays correct for tools
    (tests, scripts) that switch DATABASE_URL between invocations.
    """
    return os.environ.get("DATABASE_URL") or settings.database_url


import_all_models()
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode (emit SQL without a DB connection)."""
    context.configure(
        url=_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode with a real connection."""
    connectable = create_engine(_database_url(), poolclass=pool.NullPool, future=True)

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
