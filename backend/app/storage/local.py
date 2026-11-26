"""Local filesystem object storage (development backend).

Behavior:
- Objects are written atomically (temp file + os.replace) and fsynced, so a
  crash cannot leave a partially written "original" behind.
- A sidecar metadata file (<key>.meta.json) records sha256, size, content
  type and creation time; retrieval re-verifies the checksum.
- No mutation path exists: put_immutable refuses to overwrite existing keys.
"""

import hashlib
import json
import os
import tempfile
from datetime import datetime
from pathlib import Path, PurePosixPath

from app.storage.base import (
    ChecksumMismatchError,
    ImmutableObjectError,
    InvalidKeyError,
    ObjectNotFoundError,
    ObjectStorage,
    StoredObject,
    now_utc,
    validate_key,
)


class LocalObjectStorage(ObjectStorage):
    backend_name = "local"

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _resolve(self, key: str) -> Path:
        validate_key(key)
        path = (self.root / PurePosixPath(key)).resolve()
        # Path-traversal defense (validate_key already rejects '..'; this
        # guarantees containment even if future key builders change).
        if not str(path).startswith(str(self.root) + os.sep):
            raise InvalidKeyError(f"key escapes storage root: {key!r}")
        return path

    def _meta_path(self, key: str) -> Path:
        return self._resolve(key + ".meta.json")

    def put_immutable(
        self, key: str, data: bytes, content_type: str = "application/octet-stream"
    ) -> StoredObject:
        target = self._resolve(key)
        meta_target = self._meta_path(key)
        if target.exists() or meta_target.exists():
            raise ImmutableObjectError(key)

        target.parent.mkdir(parents=True, exist_ok=True)
        sha256 = hashlib.sha256(data).hexdigest()

        # Atomic write: never leave partial originals on disk.
        fd, tmp_path = tempfile.mkstemp(dir=target.parent, prefix=".tmp-", suffix=".bin")
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(data)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp_path, target)
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)

        meta = {
            "sha256": sha256,
            "size_bytes": len(data),
            "content_type": content_type,
            "backend": self.backend_name,
            "created_at": now_utc().isoformat(),
        }
        with open(meta_target, "w", encoding="utf-8") as fh:
            json.dump(meta, fh)
        # fsync the directory so rename+meta are durable.
        dir_fd = os.open(target.parent, os.O_RDONLY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)

        return StoredObject(
            key=key,
            backend=self.backend_name,
            size_bytes=len(data),
            sha256_hex=sha256,
            content_type=content_type,
            created_at=now_utc(),
        )

    def get_bytes(self, key: str, verify_checksum: bool = True) -> bytes:
        target = self._resolve(key)
        if not target.exists():
            raise ObjectNotFoundError(key)
        data = target.read_bytes()

        meta = self._read_meta(key)
        if verify_checksum and meta is not None:
            actual = hashlib.sha256(data).hexdigest()
            if actual != meta["sha256"]:
                raise ChecksumMismatchError(key, meta["sha256"], actual)
        return data

    def exists(self, key: str) -> bool:
        return self._resolve(key).exists()

    def stat(self, key: str) -> StoredObject:
        target = self._resolve(key)
        if not target.exists():
            raise ObjectNotFoundError(key)
        meta = self._read_meta(key)
        if meta is None:
            # Object exists without sidecar (written outside the API):
            # compute checksum now and report a warning-free fallback.
            data = target.read_bytes()
            return StoredObject(
                key=key,
                backend=self.backend_name,
                size_bytes=len(data),
                sha256_hex=hashlib.sha256(data).hexdigest(),
                content_type="application/octet-stream",
                created_at=datetime.fromtimestamp(target.stat().st_mtime, tz=now_utc().tzinfo),
            )
        return StoredObject(
            key=key,
            backend=self.backend_name,
            size_bytes=meta["size_bytes"],
            sha256_hex=meta["sha256"],
            content_type=meta["content_type"],
            created_at=datetime.fromisoformat(meta["created_at"]),
        )

    def _read_meta(self, key: str) -> dict | None:
        meta_target = self._meta_path(key)
        if not meta_target.exists():
            return None
        with open(meta_target, encoding="utf-8") as fh:
            return json.load(fh)
