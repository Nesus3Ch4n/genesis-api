"""Shim serverless (Vercel): expone la app FastAPI con `backend/` en sys.path.

Local se usa `uvicorn app.main:app --app-dir backend`; en Vercel el entrypoint
es `api.index:app` y este shim reproduce el mismo sys.path.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.main import app  # Después del ajuste de sys.path de arriba.

__all__ = ["app"]
