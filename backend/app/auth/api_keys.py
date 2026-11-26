"""Authentication and authorization foundation (Milestone 3.1.1).

DESIGN (development-stage, fail-closed):

- Authentication (who you are) and authorization (what you may do) are
  separated: the FastAPI dependency authenticates an API key and returns a
  `Principal`; `require_permission(...)` authorizes a `Principal` against a
  permission.
- API keys are configured ONLY through the environment variable
  ``LEXORA_API_KEYS`` (comma-separated ``key_id:role:token`` entries).
  Nothing is hardcoded. If the variable is missing or empty, the store is
  empty and EVERY authenticated request fails closed with HTTP 503 - a
  misconfigured deployment must never silently open the API.
- Presented tokens are hashed (SHA-256) and looked up by digest, so no
  timing oracle on token bytes exists and plaintext tokens are never stored
  or logged. Responses never echo the presented token; logs record key_id
  only.
- Roles establish the foundation for future RBAC (administrator,
  ingestion operator, read-only reviewer). Additional roles are added by
  extending `Role` and `ROLE_PERMISSIONS` - endpoint code depends only on
  `Permission`.

KNOWN LIMITATIONS (documented in docs/audits/MILESTONE-3.1.1-SECURITY-AND-QA-AUDIT.md):
- Static keys in a single global config: no per-user identity, no expiry,
  no rotation endpoint, no revocation list. Rotation = redeploy with new env.
- No rate limiting and no HTTPS enforcement at the application layer; the
  API must be deployed behind a TLS-terminating reverse proxy.
- Keys live in plaintext in the process environment; protect the .env file
  and process environment accordingly.
- This is an internal development boundary, NOT a production identity
  platform. Production requires a proper identity provider (e.g. OIDC),
  per-user identities, audit trails and key management.
"""

import hashlib
import logging
from dataclasses import dataclass
from enum import StrEnum

logger = logging.getLogger(__name__)

MIN_TOKEN_LENGTH = 16


class Role(StrEnum):
    """Roles for the internal API. Extensible in later milestones."""

    ADMIN = "admin"
    OPERATOR = "operator"
    REVIEWER = "reviewer"


class Permission(StrEnum):
    """Capabilities checked by endpoints (authorization)."""

    DOCUMENT_REGISTER = "document:register"
    DOCUMENT_UPLOAD = "document:upload"
    DOCUMENT_READ = "document:read"


# Authorization matrix. New roles must be added here; endpoints only
# reference Permission values, never Role names directly.
ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.ADMIN: frozenset(Permission),  # all permissions
    Role.OPERATOR: frozenset(
        {Permission.DOCUMENT_REGISTER, Permission.DOCUMENT_UPLOAD, Permission.DOCUMENT_READ}
    ),
    Role.REVIEWER: frozenset({Permission.DOCUMENT_READ}),
}


@dataclass(frozen=True)
class Principal:
    """An authenticated caller (authentication result)."""

    key_id: str
    role: Role


class ApiKeyConfigError(Exception):
    """Raised when LEXORA_API_KEYS is malformed (deployment misconfiguration)."""


class ApiKeyStore:
    """Holds API-key entries indexed by token digest (never plaintext)."""

    def __init__(self, entries: list[tuple[str, Role, str]]) -> None:
        self._by_digest: dict[str, Principal] = {}
        seen_ids: set[str] = set()
        seen_digests: set[str] = set()
        for key_id, role, token in entries:
            if key_id in seen_ids:
                raise ApiKeyConfigError(f"duplicate key_id {key_id!r} in API key configuration")
            digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
            if digest in seen_digests:
                raise ApiKeyConfigError(f"duplicate token for key_id {key_id!r}")
            seen_ids.add(key_id)
            seen_digests.add(digest)
            self._by_digest[digest] = Principal(key_id=key_id, role=role)

    def __len__(self) -> int:
        return len(self._by_digest)

    def is_empty(self) -> bool:
        return not self._by_digest

    def authenticate(self, presented_token: str) -> Principal | None:
        """Return the Principal for a presented token, or None.

        Lookup happens on the SHA-256 digest of the presented token, so the
        store never holds plaintext tokens and byte-level timing of the
        comparison cannot be exploited.
        """
        if not presented_token:
            return None
        digest = hashlib.sha256(presented_token.encode("utf-8")).hexdigest()
        return self._by_digest.get(digest)


def parse_api_key_spec(spec: str | None) -> ApiKeyStore:
    """Parse the LEXORA_API_KEYS environment specification.

    Format: comma-separated entries of ``key_id:role:token``.
    Example::

        LEXORA_API_KEYS="ops-admin:admin:<long-random-token>,uploader:operator:<token>"

    An empty/missing spec yields an EMPTY store (fail-closed at request time).
    Malformed entries raise ApiKeyConfigError at startup/first use.
    """
    if not spec or not spec.strip():
        return ApiKeyStore([])
    entries: list[tuple[str, Role, str]] = []
    for raw_entry in spec.split(","):
        entry = raw_entry.strip()
        if not entry:
            continue
        parts = entry.split(":", 2)
        if len(parts) != 3:
            raise ApiKeyConfigError(
                "LEXORA_API_KEYS entry must be key_id:role:token "
                f"(got {len(parts)} part(s) in an entry)"
            )
        key_id, role_raw, token = parts[0].strip(), parts[1].strip(), parts[2].strip()
        if not key_id or not role_raw or not token:
            raise ApiKeyConfigError("LEXORA_API_KEYS entry has an empty key_id, role or token")
        if len(token) < MIN_TOKEN_LENGTH:
            raise ApiKeyConfigError(
                f"LEXORA_API_KEYS token for {key_id!r} is too short "
                f"(minimum {MIN_TOKEN_LENGTH} characters)"
            )
        try:
            role = Role(role_raw)
        except ValueError as exc:
            valid = ", ".join(r.value for r in Role)
            raise ApiKeyConfigError(
                f"LEXORA_API_KEYS entry {key_id!r} has unknown role {role_raw!r} (valid: {valid})"
            ) from exc
        entries.append((key_id, role, token))
    return ApiKeyStore(entries)
