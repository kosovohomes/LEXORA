"""FastAPI dependency providers for the ingestion API.

The pipeline/storage are provided as dependencies so tests (and later
alternative backends) can inject replacements without monkey-patching.

Authentication (Milestone 3.1.1):
- `get_current_principal` authenticates the caller via the environment-
  configured API-key store and FAILS CLOSED (HTTP 503) when authentication
  is not configured - a missing/misconfigured deployment must never open
  the API anonymously.
- `require_permission(...)` separates authorization from authentication:
  endpoints declare the permission they need; the role matrix decides.
- Presented tokens are never logged and never echoed in responses.
"""

import logging
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.auth.api_keys import (
    ApiKeyStore,
    Permission,
    Principal,
    parse_api_key_spec,
)
from app.config import settings
from app.db.engine import get_db
from app.ingestion.pipeline import IngestionPipeline
from app.storage.base import ObjectStorage
from app.storage.local import LocalObjectStorage

logger = logging.getLogger(__name__)

_storage: ObjectStorage | None = None
_api_key_store: ApiKeyStore | None = None

_BEARED_SCHEME = "bearer"


def get_storage() -> ObjectStorage:
    global _storage
    if _storage is None:
        if settings.storage_backend != "local":
            raise RuntimeError(
                f"unsupported storage backend {settings.storage_backend!r}; "
                "only 'local' is implemented in this milestone"
            )
        _storage = LocalObjectStorage(settings.storage_root)
    return _storage


def get_api_key_store() -> ApiKeyStore:
    """Build (once) the API-key store from settings/environment.

    Malformed configuration is surfaced as HTTP 503 (fail closed, never
    fail open): a broken LEXORA_API_KEYS must not disable authentication.
    """
    global _api_key_store
    if _api_key_store is None:
        try:
            _api_key_store = parse_api_key_spec(settings.api_keys_spec)
        except Exception as exc:  # ApiKeyConfigError or any unexpected config failure
            logger.error("API key configuration is invalid: %s", type(exc).__name__)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={
                    "error_code": "AUTH_NOT_CONFIGURED",
                    "message": "authentication configuration is invalid; "
                    "the API is closed until LEXORA_API_KEYS is fixed",
                },
            ) from exc
    return _api_key_store


def _extract_presented_token(request: Request) -> str | None:
    """Extract the presented credential WITHOUT logging or echoing it.

    Supported: "Authorization: Bearer <token>" and "X-API-Key: <token>".
    """
    api_key = request.headers.get("x-api-key")
    if api_key:
        return api_key.strip()
    authorization = request.headers.get("authorization")
    if not authorization:
        return None
    scheme, _, value = authorization.partition(" ")
    if scheme.lower() != _BEARED_SCHEME or not value.strip():
        return None
    return value.strip()


def get_current_principal(request: Request, store: ApiKeyStore = Depends(get_api_key_store)) -> Principal:
    """Authenticate the request (AUTHENTICATION ONLY - no authorization here)."""
    if store.is_empty():
        # Fail closed: authentication is not configured. Do NOT fall back to
        # anonymous access; operators must configure LEXORA_API_KEYS.
        logger.error("authentication is not configured (LEXORA_API_KEYS empty); denying request")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "error_code": "AUTH_NOT_CONFIGURED",
                "message": "authentication is not configured on this deployment; "
                "the API is closed until LEXORA_API_KEYS is set",
            },
        )
    token = _extract_presented_token(request)
    if token is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            headers={"WWW-Authenticate": "Bearer"},
            detail={
                "error_code": "UNAUTHORIZED",
                "message": "missing credentials; authenticate with 'Authorization: Bearer <token>'",
            },
        )
    principal = store.authenticate(token)
    if principal is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            headers={"WWW-Authenticate": "Bearer"},
            detail={
                "error_code": "UNAUTHORIZED",
                "message": "invalid or unknown credentials",
            },
        )
    logger.info("authenticated request: key_id=%s role=%s", principal.key_id, principal.role.value)
    return principal


def require_permission(permission: Permission):
    """Authorization dependency factory (separate from authentication).

    Usage: `principal: Principal = Depends(require_permission(Permission.DOCUMENT_UPLOAD))`
    """
    def _check(principal: Principal = Depends(get_current_principal)) -> Principal:
        from app.auth.api_keys import ROLE_PERMISSIONS

        if permission not in ROLE_PERMISSIONS[principal.role]:
            logger.warning(
                "authorization denied: key_id=%s role=%s needs=%s",
                principal.key_id, principal.role.value, permission.value,
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "error_code": "FORBIDDEN",
                    "message": "insufficient permissions for this operation",
                },
            )
        return principal

    return _check


AuthenticatedPrincipal = Annotated[Principal, Depends(get_current_principal)]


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
    """Test helper: clear cached dependency state (storage and auth store)."""
    global _storage, _api_key_store
    _storage = None
    _api_key_store = None


__all__ = [
    "AuthenticatedPrincipal",
    "get_api_key_store",
    "get_current_principal",
    "get_db",
    "get_pipeline",
    "get_storage",
    "override_storage",
    "require_permission",
    "reset_dependencies",
]
