"""API Génesis (FastAPI, serverless Vercel). Punto de entrada mínimo."""

from fastapi import FastAPI

app = FastAPI(title="Genesis API", version="0.1.0")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "genesis-api"}
