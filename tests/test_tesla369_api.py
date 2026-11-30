"""Contrato HTTP de la rutina 3-6-9 sin red ni base de datos real."""

from __future__ import annotations

from uuid import UUID

import pytest
from app.api.dependencies import get_current_user_id
from app.api.v1.tesla369_router import get_tesla369_repository
from app.infrastructure.repositories.tesla369_repository import (
    InMemoryTesla369Repository,
)
from app.main import app
from fastapi.testclient import TestClient

AFIRMACION = "Afirmación privada de prueba."


@pytest.fixture()
def client_con_fake():
    user_id = UUID(int=1)
    repo = InMemoryTesla369Repository()
    app.dependency_overrides[get_tesla369_repository] = lambda: repo
    app.dependency_overrides[get_current_user_id] = lambda: user_id
    try:
        yield TestClient(app), repo, user_id
    finally:
        app.dependency_overrides.clear()


def payload(entry_id: int, *, period: str = "morning") -> dict[str, object]:
    return {
        "entryId": str(UUID(int=entry_id)),
        "affirmationStatement": AFIRMACION,
        "period": period,
    }


def test_get_today_vacio_devuelve_contadores_y_limites(client_con_fake) -> None:
    client, _repo, _user_id = client_con_fake

    respuesta = client.get("/api/v1/tesla-369/today")

    assert respuesta.status_code == 200
    data = respuesta.json()
    assert data["counts"] == {"morning": 0, "afternoon": 0, "night": 0}
    assert data["limits"] == {"morning": 3, "afternoon": 6, "night": 9}
    assert data["affirmationStatement"] is None
    assert data["streak"]["status"] == "UNAVAILABLE"


def test_post_entries_crea_y_reintento_identico_responde_200(
    client_con_fake,
) -> None:
    client, _repo, _user_id = client_con_fake
    cuerpo = payload(1)

    primera = client.post("/api/v1/tesla-369/entries", json=cuerpo)
    reintento = client.post("/api/v1/tesla-369/entries", json=cuerpo)

    assert primera.status_code == 201
    assert reintento.status_code == 200
    assert reintento.json()["counts"]["morning"] == 1
    assert AFIRMACION in reintento.text


def test_limite_morning_responde_409_sin_eco_de_afirmacion(
    client_con_fake,
) -> None:
    client, _repo, _user_id = client_con_fake
    for entry_id in range(1, 4):
        client.post("/api/v1/tesla-369/entries", json=payload(entry_id))

    respuesta = client.post("/api/v1/tesla-369/entries", json=payload(4))

    assert respuesta.status_code == 409
    assert respuesta.json()["error"]["code"] == "369_PERIOD_LIMIT_REACHED"
    assert AFIRMACION not in respuesta.text


def test_periodo_invalido_y_fecha_del_cliente_responden_422(
    client_con_fake,
) -> None:
    client, _repo, _user_id = client_con_fake
    periodo = client.post(
        "/api/v1/tesla-369/entries", json=payload(1, period="madrugada")
    )
    fecha = client.post(
        "/api/v1/tesla-369/entries", json={**payload(2), "logDate": "2026-11-30"}
    )

    assert periodo.status_code == 422
    assert fecha.status_code == 422
    assert periodo.json()["error"]["code"] == "VALIDATION_ERROR"
    assert fecha.json()["error"]["code"] == "VALIDATION_ERROR"
    assert AFIRMACION not in periodo.text
    assert AFIRMACION not in fecha.text


def test_rutina_sin_bearer_responde_401(client_con_fake) -> None:
    client, _repo, _user_id = client_con_fake
    app.dependency_overrides.pop(get_current_user_id)

    respuesta = client.get("/api/v1/tesla-369/today")

    assert respuesta.status_code == 401
    assert respuesta.json()["error"]["code"] == "AUTH_REQUIRED"
