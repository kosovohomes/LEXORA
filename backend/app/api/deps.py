"""FastAPI dependency providers for the ingestion API.

The pipeline/storage are provided as dependencies so tests (and later
alternative backends) can inject replacements without monkey-patching.
"""

from fastapi import Depends
from sqlalchemy.orm import Session

from app.db.engine import get_db
from app.ingestion.pipeline import IngestionPipeline
from app.storage.base import ObjectStorage
from app.storage.local import LocalObjectStorage

_storage: ObjectStorage | None = None


def get_storage() -> ObjectStorage:
    global _storage
    if _storage is None:
        from app.config import settings

        if settings.storage_backend != "local":
            raise RuntimeError(
                f"unsupported storage backend {settings.storage_backend!r}; "
                "only 'local' is implemented in this milestone"
            )
        _storage = LocalObjectStorage(settings.storage_root)
    return _storage


def get_pipeline(
    storage: ObjectStorage = Depends(get_storage),
    db: Session = Depends(get_db),
) -> IngestionPipeline:
    # db dependency is declared so pipeline calls run within the request's
    # session lifecycle; the pipeline receives the session per call.
    return IngestionPipeline(storage)


def override_storage(storage: ObjectStorage) -> None:
    """Test helper: replace the cached storage backend."""
    global _storage
    _storage = storage


def reset_dependencies() -> None:
    """Test helper: clear cached dependency state."""
    global _storage
    _storage = None


__all__ = [
    "get_db",
    "get_pipeline",
    "get_storage",
    "override_storage",
    "reset_dependencies",
]
