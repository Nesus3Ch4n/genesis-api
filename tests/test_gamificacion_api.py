"""Contrato HTTP de la tienda de avatares con dependencias sustituidas."""

from __future__ import annotations

from uuid import UUID

import pytest
from app.api.dependencies import get_current_user_id
from app.api.v1.avatar_router import get_gamificacion_repository
from app.infrastructure.repositories.gamificacion_repository import (
    AvatarItemRecord,
    InMemoryGamificacionRepository,
)
from app.main import app
from fastapi.testclient import TestClient

USUARIO = UUID(int=1)
ITEM_A = UUID(int=20)
ITEM_B = UUID(int=21)


@pytest.fixture()
def cliente_con_fake():
    repo = InMemoryGamificacionRepository()
    repo.set_balance(USUARIO, 100)
    repo.add_item(
        AvatarItemRecord(
            id=ITEM_A,
            name="Avatar de prueba",
            category="Aventura",
            price_xp=40,
            image_url="https://ejemplo.invalid/avatar.png",
        )
    )
    repo.add_item(
        AvatarItemRecord(
            id=ITEM_B,
            name="Otro avatar",
            category="Calma",
            price_xp=60,
            image_url="https://ejemplo.invalid/otro.png",
        )
    )
    app.dependency_overrides[get_gamificacion_repository] = lambda: repo
    app.dependency_overrides[get_current_user_id] = lambda: USUARIO
    try:
        yield TestClient(app), repo
    finally:
        app.dependency_overrides.clear()


def test_get_items_devuelve_catalogo_con_estado_propio(cliente_con_fake) -> None:
    client, repo = cliente_con_fake
    repo.purchase(USUARIO, ITEM_A)
    repo.equip(USUARIO, ITEM_A)

    respuesta = client.get("/api/v1/avatar/items")

    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert len(datos) == 2
    propio = next(item for item in datos if item["id"] == str(ITEM_A))
    ajeno = next(item for item in datos if item["id"] == str(ITEM_B))
    assert propio["priceXp"] == 40
    assert propio["owned"] is True
    assert propio["equipped"] is True
    assert ajeno["owned"] is False
    assert ajeno["equipped"] is False


def test_post_purchase_devuelve_201_y_nuevo_saldo(cliente_con_fake) -> None:
    client, _repo = cliente_con_fake

    respuesta = client.post(f"/api/v1/avatar/items/{ITEM_A}/purchase")

    assert respuesta.status_code == 201
    datos = respuesta.json()
    assert datos["itemId"] == str(ITEM_A)
    assert datos["priceXp"] == 40
    assert datos["balanceXp"] == 60


def test_post_purchase_sin_saldo_devuelve_409_sin_eco_de_datos(
    cliente_con_fake,
) -> None:
    client, repo = cliente_con_fake
    repo.set_balance(USUARIO, 5)

    respuesta = client.post(f"/api/v1/avatar/items/{ITEM_A}/purchase")

    assert respuesta.status_code == 409
    assert respuesta.json()["error"]["code"] == "INSUFFICIENT_XP"
    assert repo.get_inventory(USUARIO, ITEM_A) is None
    assert repo.get_balance(USUARIO) == 5


def test_post_purchase_duplicado_devuelve_409(cliente_con_fake) -> None:
    client, _repo = cliente_con_fake
    client.post(f"/api/v1/avatar/items/{ITEM_A}/purchase")

    respuesta = client.post(f"/api/v1/avatar/items/{ITEM_A}/purchase")

    assert respuesta.status_code == 409
    assert respuesta.json()["error"]["code"] == "ITEM_ALREADY_OWNED"


def test_post_equip_devuelve_200_y_no_modifica_el_saldo(cliente_con_fake) -> None:
    client, repo = cliente_con_fake
    client.post(f"/api/v1/avatar/items/{ITEM_A}/purchase")

    respuesta = client.post(f"/api/v1/avatar/items/{ITEM_A}/equip")

    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert datos["itemId"] == str(ITEM_A)
    assert datos["balanceXp"] == 60
    assert repo.get_inventory(USUARIO, ITEM_A).is_equipped is True


def test_equip_no_poseido_devuelve_404(cliente_con_fake) -> None:
    client, _repo = cliente_con_fake

    respuesta = client.post(f"/api/v1/avatar/items/{ITEM_A}/equip")

    assert respuesta.status_code == 404
    assert respuesta.json()["error"]["code"] == "AVATAR_NOT_OWNED"


def test_item_inexistente_devuelve_404(cliente_con_fake) -> None:
    client, _repo = cliente_con_fake

    respuesta = client.post(f"/api/v1/avatar/items/{UUID(int=999)}/purchase")

    assert respuesta.status_code == 404
    assert respuesta.json()["error"]["code"] == "ITEM_NOT_FOUND"


def test_endpoint_sin_bearer_devuelve_401(cliente_con_fake) -> None:
    client, _repo = cliente_con_fake
    app.dependency_overrides.pop(get_current_user_id)

    respuesta = client.get("/api/v1/avatar/items")

    assert respuesta.status_code == 401
    assert respuesta.json()["error"]["code"] == "AUTH_REQUIRED"
