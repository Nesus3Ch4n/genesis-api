"""Contrato HTTP de experiencias con dependencias sustituidas en memoria."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

import pytest
from app.api.dependencies import get_current_user_id
from app.api.v1.experience_router import (
    get_experience_repository,
    get_gamificacion_repository,
)
from app.infrastructure.repositories.experience_repository import (
    ExperienceRecord,
    InMemoryExperienceRepository,
)
from app.infrastructure.repositories.gamificacion_repository import (
    InMemoryGamificacionRepository,
)
from app.main import app
from fastapi.testclient import TestClient

ARQUETIPO = "EJECUTOR_RIGIDO"


@pytest.fixture()
def client_con_fake():
    user_id = UUID(int=1)
    repo = InMemoryExperienceRepository()
    repo.set_profile_archetype(user_id, ARQUETIPO)
    repo.add_experience(
        ExperienceRecord(
            id=UUID(int=10),
            title="Experiencia de prueba",
            description="Contenido de prueba no clínico.",
            target_archetype=ARQUETIPO,
            target_capability="direction",
            created_at=datetime(2026, 11, 30, 10, 0, tzinfo=UTC),
        )
    )
    app.dependency_overrides[get_experience_repository] = lambda: repo
    app.dependency_overrides[get_current_user_id] = lambda: user_id
    app.dependency_overrides[get_gamificacion_repository] = lambda: InMemoryGamificacionRepository()
    try:
        yield TestClient(app), repo, user_id
    finally:
        app.dependency_overrides.clear()


def payload_completo(submission_id: int = 99) -> dict[str, object]:
    return {
        "submissionId": str(UUID(int=submission_id)),
        "journalEntry": "Reflexión privada de prueba.",
        "reflectionRating": 4,
    }


def test_post_assign_crea_experiencia_y_get_active_latest_la_devuelven(
    client_con_fake,
) -> None:
    client, _repo, _user_id = client_con_fake

    asignacion = client.post("/api/v1/experiences/assign")

    assert asignacion.status_code == 201
    data = asignacion.json()
    assert data["status"] == "LOCKED_INTERFACE"
    assert data["targetArchetype"] == ARQUETIPO
    assert client.get("/api/v1/experiences/active").json()["id"] == data["id"]
    assert client.get("/api/v1/experiences/latest").json()["id"] == data["id"]


def test_post_assign_con_activa_responde_409(client_con_fake) -> None:
    client, _repo, _user_id = client_con_fake
    client.post("/api/v1/experiences/assign")

    respuesta = client.post("/api/v1/experiences/assign")

    assert respuesta.status_code == 409
    assert respuesta.json()["error"]["code"] == "EXPERIENCE_ALREADY_ACTIVE"


def test_complete_valido_devuelve_estado_completed(client_con_fake) -> None:
    client, _repo, _user_id = client_con_fake
    asignada = client.post("/api/v1/experiences/assign").json()

    respuesta = client.post(
        f"/api/v1/experiences/{asignada['id']}/complete",
        json=payload_completo(),
    )

    assert respuesta.status_code == 200
    assert respuesta.json()["status"] == "COMPLETED"
    assert respuesta.json()["reflectionRating"] == 4


def test_rating_invalido_devuelve_422_sin_persistir_ni_eco_de_pii(
    client_con_fake,
) -> None:
    client, repo, user_id = client_con_fake
    asignada = client.post("/api/v1/experiences/assign").json()
    cuerpo = payload_completo()
    cuerpo["reflectionRating"] = 6

    respuesta = client.post(
        f"/api/v1/experiences/{asignada['id']}/complete", json=cuerpo
    )

    assert respuesta.status_code == 422
    assert respuesta.json()["error"]["code"] == "VALIDATION_ERROR"
    assert "Reflexión privada de prueba." not in respuesta.text
    assert repo.get_latest(user_id).status == "LOCKED_INTERFACE"


def test_complete_de_experiencia_ajena_responde_404(client_con_fake) -> None:
    client, _repo, _user_id = client_con_fake
    asignada = client.post("/api/v1/experiences/assign").json()
    app.dependency_overrides[get_current_user_id] = lambda: UUID(int=2)

    respuesta = client.post(
        f"/api/v1/experiences/{asignada['id']}/complete",
        json=payload_completo(),
    )

    assert respuesta.status_code == 404
    assert respuesta.json()["error"]["code"] == "EXPERIENCE_NOT_FOUND"


def test_endpoints_sin_bearer_responden_401(client_con_fake) -> None:
    client, _repo, _user_id = client_con_fake
    app.dependency_overrides.pop(get_current_user_id)

    respuesta = client.post("/api/v1/experiences/assign")

    assert respuesta.status_code == 401
    assert respuesta.json()["error"]["code"] == "AUTH_REQUIRED"


def test_active_y_latest_sin_asignacion_responen_404(client_con_fake) -> None:
    client, _repo, _user_id = client_con_fake

    activa = client.get("/api/v1/experiences/active")
    ultima = client.get("/api/v1/experiences/latest")

    assert activa.status_code == 404
    assert ultima.status_code == 404
    assert activa.json()["error"]["code"] == "NO_ACTIVE_EXPERIENCE"
    assert ultima.json()["error"]["code"] == "NO_ACTIVE_EXPERIENCE"
