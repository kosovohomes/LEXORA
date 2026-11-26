"""Authentication layer (Milestone 3.1.1).

See app/auth/api_keys.py for the design and security properties, and
docs/audits/MILESTONE-3.1.1-SECURITY-AND-QA-AUDIT.md for documented
limitations before production.
"""

from app.auth.api_keys import (
    ROLE_PERMISSIONS,
    ApiKeyConfigError,
    ApiKeyStore,
    Permission,
    Principal,
    Role,
    parse_api_key_spec,
)

__all__ = [
    "ROLE_PERMISSIONS",
    "ApiKeyConfigError",
    "ApiKeyStore",
    "Permission",
    "Principal",
    "Role",
    "parse_api_key_spec",
]
