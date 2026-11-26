"""Object-storage abstraction for immutable original documents.

Contract (critical legal-data rules):
- put_immutable() is the ONLY write path and never overwrites: it raises
  ImmutableObjectError if the key already exists.
- There is no delete or overwrite operation in the interface at all.
- Keys are generated from internal identifiers by the caller (pipeline);
  user-supplied filenames must never be used as keys or path components.
- Retrieval verifies the stored SHA-256 checksum before returning bytes.

The local filesystem backend is implemented for development; an S3-compatible
backend can implement the same protocol later without touching the pipeline.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import PurePosixPath


class StorageError(Exception):
    """Base class for storage errors."""


class ImmutableObjectError(StorageError):
    """Raised when a write would overwrite an existing immutable object."""

    def __init__(self, key: str) -> None:
        self.key = key
        super().__init__(f"immutable object already exists: {key}")


class ObjectNotFoundError(StorageError):
    """Raised when an object does not exist."""


class ChecksumMismatchError(StorageError):
    """Raised when retrieved bytes do not match the stored checksum."""

    def __init__(self, key: str, expected: str, actual: str) -> None:
        self.key = key
        self.expected = expected
        self.actual = actual
        super().__init__(f"checksum mismatch for {key}: expected {expected}, got {actual}")


class InvalidKeyError(StorageError):
    """Raised for malformed or unsafe storage keys."""


@dataclass(frozen=True)
class StoredObject:
    """Metadata of a stored immutable object."""

    key: str
    backend: str
    size_bytes: int
    sha256_hex: str
    content_type: str
    created_at: datetime


def validate_key(key: str) -> None:
    """Validate an internal storage key.

    Keys must be relative POSIX-style paths without traversal components.
    This is defense-in-depth: keys are generated internally, but validation
    guarantees no accidental path escape.
    """
    if not key or key.startswith("/"):
        raise InvalidKeyError(f"key must be a non-empty relative path: {key!r}")
    pure = PurePosixPath(key)
    if any(part in ("..", "") for part in pure.parts) or "\\" in key:
        raise InvalidKeyError(f"unsafe storage key: {key!r}")


class ObjectStorage(ABC):
    """Abstract immutable object store."""

    backend_name: str = "abstract"

    @abstractmethod
    def put_immutable(
        self, key: str, data: bytes, content_type: str = "application/octet-stream"
    ) -> StoredObject:
        """Store bytes atomically; fail if the key already exists."""

    @abstractmethod
    def get_bytes(self, key: str, verify_checksum: bool = True) -> bytes:
        """Return the exact stored bytes; verify checksum integrity by default."""

    @abstractmethod
    def exists(self, key: str) -> bool: ...

    @abstractmethod
    def stat(self, key: str) -> StoredObject:
        """Return metadata for an existing object."""


def now_utc() -> datetime:
    return datetime.now(UTC)
