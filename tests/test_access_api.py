"""Contrato HTTP de redención y estado de acceso, sin red ni Base de Datos."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

import pytest
from app.api.dependencies import get_current_user_id
from app.api.v1.access_router import get_access_clock, get_access_repository
from app.infrastructure.repositories.access_repository import (
    AccessCodeRecord,
    InMemoryAccessRepository,
)
from app.main import app
from fastapi.testclient import TestClient

USUARIO = UUID(int=1)
CODIGO = "codigo-de-prueba-no-real"
AHORA = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
VIGENTE = datetime(2026, 12, 31, 12, 0, tzinfo=UTC)
VENCIDO = datetime(2020, 1, 1, 12, 0, tzinfo=UTC)


class Reloj:
    def __call__(self) -> datetime:
        return AHORA


@pytest.fixture()
def cliente_con_fake():
    repo = InMemoryAccessRepository()
    app.dependency_overrides[get_access_repository] = lambda: repo
    app.dependency_overrides[get_access_clock] = Reloj
    app.dependency_overrides[get_current_user_id] = lambda: USUARIO
    try:
        yield TestClient(app), repo
    finally:
        app.dependency_overrides.clear()


def test_post_redeem_valido_devuelve_acceso_sin_eco_del_codigo(
    cliente_con_fake,
) -> None:
    client, repo = cliente_con_fake
    repo.add_code(AccessCodeRecord(code=CODIGO, expires_at=VIGENTE))

    respuesta = client.post("/api/v1/access/redeem", json={"code": CODIGO})

    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert datos["accessType"] == "EBOOK_CODE"
    assert datos["isActive"] is True
    assert CODIGO not in respuesta.text


def test_post_redeem_expirado_devuelve_410(cliente_con_fake) -> None:
    client, repo = cliente_con_fake
    repo.add_code(AccessCodeRecord(code=CODIGO, expires_at=VENCIDO))

    respuesta = client.post("/api/v1/access/redeem", json={"code": CODIGO})

    assert respuesta.status_code == 410
    assert respuesta.json()["error"]["code"] == "ACCESS_CODE_EXPIRED"
    assert CODIGO not in respuesta.text


def test_post_redeem_ya_redimido_devuelve_409(cliente_con_fake) -> None:
    client, repo = cliente_con_fake
    repo.add_code(AccessCodeRecord(code=CODIGO, expires_at=VIGENTE))
    client.post("/api/v1/access/redeem", json={"code": CODIGO})

    respuesta = client.post("/api/v1/access/redeem", json={"code": CODIGO})

    assert respuesta.status_code == 409
    assert respuesta.json()["error"]["code"] == "ACCESS_CODE_ALREADY_REDEEMED"


def test_get_status_vigente_devuelve_razon_nula(cliente_con_fake) -> None:
    client, repo = cliente_con_fake
    repo.set_profile_access(USUARIO, "EBOOK_CODE", VIGENTE)

    respuesta = client.get("/api/v1/access/status")

    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert datos["isActive"] is True
    assert datos["reason"] is None


def test_get_status_vencido_devuelve_razon_en_espanol(cliente_con_fake) -> None:
    client, repo = cliente_con_fake
    repo.set_profile_access(USUARIO, "EBOOK_CODE", VENCIDO)

    respuesta = client.get("/api/v1/access/status")

    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert datos["isActive"] is False
    assert "venció" in datos["reason"]
    assert CODIGO not in respuesta.text


def test_endpoint_sin_bearer_devuelve_401(cliente_con_fake) -> None:
    client, _repo = cliente_con_fake
    app.dependency_overrides.pop(get_current_user_id)

    respuesta = client.get("/api/v1/access/status")

    assert respuesta.status_code == 401
    assert respuesta.json()["error"]["code"] == "AUTH_REQUIRED"
