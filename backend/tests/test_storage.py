"""Storage abstraction tests: immutability, checksums, key safety."""

import hashlib
from pathlib import Path

import pytest

from app.storage.base import (
    ChecksumMismatchError,
    ImmutableObjectError,
    InvalidKeyError,
    ObjectNotFoundError,
)
from app.storage.local import LocalObjectStorage


def test_put_and_get_roundtrip(tmp_path):
    storage = LocalObjectStorage(tmp_path)
    data = b"original-bytes"
    stored = storage.put_immutable("documents/x/file1.pdf", data, content_type="application/pdf")
    assert stored.sha256_hex == hashlib.sha256(data).hexdigest()
    assert stored.size_bytes == len(data)
    assert storage.get_bytes("documents/x/file1.pdf") == data


def test_put_immutable_never_overwrites(tmp_path):
    storage = LocalObjectStorage(tmp_path)
    storage.put_immutable("documents/x/file1.pdf", b"first")
    with pytest.raises(ImmutableObjectError):
        storage.put_immutable("documents/x/file1.pdf", b"second")
    # Original content is intact.
    assert storage.get_bytes("documents/x/file1.pdf") == b"first"


def test_no_delete_or_overwrite_methods_exist():
    """The interface must not offer delete/overwrite operations at all."""
    for method in ("delete", "remove", "overwrite", "update_object"):
        assert not hasattr(LocalObjectStorage, method), method
        assert not hasattr(object, method) or True  # sanity
    import inspect

    from app.storage.base import ObjectStorage

    public = [m for m, _ in inspect.getmembers(ObjectStorage, predicate=inspect.isfunction) if not m.startswith("_")]
    assert set(public) == {"put_immutable", "get_bytes", "exists", "stat"}


def test_retrieval_verifies_checksum(tmp_path):
    storage = LocalObjectStorage(tmp_path)
    key = "documents/x/file1.pdf"
    storage.put_immutable(key, b"trusted content")
    # Simulate on-disk corruption (outside the API).
    target = storage.root / Path(key)
    target.write_bytes(b"corrupted!!")
    with pytest.raises(ChecksumMismatchError):
        storage.get_bytes(key)


def test_stat_and_exists(tmp_path):
    storage = LocalObjectStorage(tmp_path)
    key = "documents/x/file1.pdf"
    assert storage.exists(key) is False
    with pytest.raises(ObjectNotFoundError):
        storage.stat(key)
    storage.put_immutable(key, b"abc", content_type="application/pdf")
    assert storage.exists(key) is True
    meta = storage.stat(key)
    assert meta.content_type == "application/pdf"
    assert meta.size_bytes == 3


def test_key_validation_rejects_traversal_and_absolute(tmp_path):
    storage = LocalObjectStorage(tmp_path)
    for bad_key in ("../escape.bin", "/absolute/path.bin", "a\\b.bin", "", "a/../b.bin"):
        with pytest.raises(InvalidKeyError):
            storage.put_immutable(bad_key, b"data")


def test_sidecar_metadata_written(tmp_path):
    storage = LocalObjectStorage(tmp_path)
    storage.put_immutable("documents/x/file1.pdf", b"abc")
    meta_file = storage.root / "documents/x/file1.pdf.meta.json"
    assert meta_file.exists()
    import json

    meta = json.loads(meta_file.read_text())
    assert meta["sha256"] == hashlib.sha256(b"abc").hexdigest()
    assert meta["size_bytes"] == 3
    assert meta["content_type"] == "application/octet-stream"
