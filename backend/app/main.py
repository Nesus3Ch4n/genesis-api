"""API Génesis (FastAPI, serverless Vercel). Punto de entrada mínimo."""

from app.api.errors import install_error_handlers
from app.api.v1.access_router import router as access_router
from app.api.v1.assessment_router import router as assessment_router
from app.api.v1.avatar_router import router as avatar_router
from app.api.v1.experience_router import router as experience_router
from app.api.v1.tesla369_router import router as tesla369_router
from fastapi import FastAPI

app = FastAPI(title="Genesis API", version="0.1.0")

install_error_handlers(app)
app.include_router(assessment_router, prefix="/api/v1")
app.include_router(experience_router, prefix="/api/v1")
app.include_router(tesla369_router, prefix="/api/v1")
app.include_router(avatar_router, prefix="/api/v1")
app.include_router(access_router, prefix="/api/v1")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "genesis-api"}
