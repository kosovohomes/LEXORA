"""One-off: shorten explicit FK constraint names to fit PostgreSQL 63-byte limit."""

import re
from pathlib import Path

FILES = [
    "app/models/reference.py",
    "app/models/document.py",
    "app/models/processing.py",
    "alembic/versions/0001_base_reference.py",
    "alembic/versions/0002_document_ingestion.py",
]
SUFFIXES = [
    "_document_extractions",
    "_document_processing_jobs",
    "_legal_documents",
    "_document_files",
    "_document_versions",
    "_document_segments",
    "_document_normalizations",
    "_jurisdictions",
    "_sources",
]


def shorten(match: re.Match) -> str:
    name = match.group(1)
    for suffix in SUFFIXES:
        if name.endswith(suffix):
            return f'name="fk_{name[: -len(suffix)]}"'
    return match.group(0)


def main() -> None:
    total = 0
    for f in FILES:
        p = Path(f)
        text = p.read_text()
        new_text, n = re.subn(r'name="(fk_[a-z0-9_]+)"', shorten, text)
        if n:
            p.write_text(new_text)
            print(f"{f}: {n} fk names processed")
            total += n
    print(f"total: {total}")


if __name__ == "__main__":
    main()
