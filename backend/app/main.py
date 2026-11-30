"""API Génesis (FastAPI, serverless Vercel). Punto de entrada mínimo."""

import os

from app.api.errors import install_error_handlers
from app.api.v1.access_router import router as access_router
from app.api.v1.assessment_router import router as assessment_router
from app.api.v1.avatar_router import router as avatar_router
from app.api.v1.experience_router import router as experience_router
from app.api.v1.tesla369_router import router as tesla369_router
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Genesis API", version="0.1.0")

# CORS para el frontend web (orígenes explícitos, sin comodines con credenciales).
# Configurable vía GENESIS_CORS_ORIGINS="https://a,https://b".
_CORS_DEFAULT = ",".join(
    [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "https://genesis-web-fawn.vercel.app",
    ]
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.environ.get("GENESIS_CORS_ORIGINS", _CORS_DEFAULT).split(",") if o.strip()],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
    max_age=600,
)

install_error_handlers(app)
app.include_router(assessment_router, prefix="/api/v1")
app.include_router(experience_router, prefix="/api/v1")
app.include_router(tesla369_router, prefix="/api/v1")
app.include_router(avatar_router, prefix="/api/v1")
app.include_router(access_router, prefix="/api/v1")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "genesis-api"}
