"""Vercel deployment entrypoint for the LEXORA API (repository root).

Vercel's Python runtime imports this module with the repository root on
``sys.path``. The application package lives under ``backend/`` and is
imported everywhere else in the project as ``app.*`` (uvicorn runs with
``--app-dir backend``; pytest is configured with ``pythonpath = ["backend"]``),
so this wrapper inserts ``backend/`` into ``sys.path`` before importing the
FastAPI instance.

This file is NOT used for local development: run the API as documented in
the README (``uvicorn app.main:app --app-dir backend``).
"""

import sys
from pathlib import Path

_BACKEND_DIR = str(Path(__file__).resolve().parent / "backend")
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from app.main import app  # noqa: E402  (sys.path bootstrap must run first)

__all__ = ["app"]
