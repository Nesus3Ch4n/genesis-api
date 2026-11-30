"""Correlación de peticiones sin registrar datos personales."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.errors import install_error_handlers
from app.application.errors import DomainError


def test_correlation_id_es_el_mismo_en_header_y_cuerpo_de_error() -> None:
    app = FastAPI()
    install_error_handlers(app)

    @app.get("/fallo")
    def fallo() -> None:
        raise DomainError(
            "EXPERIENCE_ALREADY_ACTIVE",
            "Ya existe una experiencia activa.",
            409,
        )

    respuesta = TestClient(app, raise_server_exceptions=False).get("/fallo")

    assert respuesta.status_code == 409
    correlation = respuesta.json()["error"]["correlationId"]
    assert correlation.startswith("req_")
    assert respuesta.headers["x-correlation-id"] == correlation
