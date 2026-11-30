"""Tests Parte A: DTO, caso de uso y API de evaluación.

Sin red, sin DB real: se inyecta un repositorio fake en memoria y se usa el
transporte ASGI en proceso de TestClient.
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

import pytest
from app.api.dependencies import CurrentUser, get_current_user
from app.api.errors import install_error_handlers
from app.api.v1.assessment_router import get_assessment_repository
from app.application.dtos.assessment_dto import (
    AssessmentCreateRequest,
    AssessmentScores,
)
from app.application.use_cases.calculate_assessment import CalculateAssessment
from app.domain.archetype import ARCHETYPE_VECTORS, CAPACITIES
from app.infrastructure.repositories.assessment_repository import (
    InMemoryAssessmentRepository,
)
from app.infrastructure.supabase_client import (
    create_supabase_client,
    get_supabase_credentials,
)
from app.main import app
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError


def scores_del_arquetipo(nombre: str) -> dict[str, int]:
    """Puntajes enteros que coinciden exactamente con un vector del dominio."""
    return {cap: int(ARCHETYPE_VECTORS[nombre][cap]) for cap in CAPACITIES}


def payload(user_id: UUID, nombre: str = "EJECUTOR_RIGIDO") -> dict[str, object]:
    return {
        "userId": str(user_id),
        "instrumentVersion": "TBD",
        "scores": scores_del_arquetipo(nombre),
    }


# --- DTO: validación de rango y estructura ---------------------------------


def test_dto_acepta_limites_del_rango():
    scores = scores_del_arquetipo("BUSCADOR_EQUILIBRADO")
    scores["presence"] = -50
    scores["rest"] = 50
    dto = AssessmentScores(**scores)
    assert dto.presence == -50
    assert dto.rest == 50


@pytest.mark.parametrize("valor", [51, -51, 1000])
def test_dto_rechaza_puntaje_fuera_de_rango(valor: int):
    scores = scores_del_arquetipo("EJECUTOR_RIGIDO")
    scores["direction"] = valor
    with pytest.raises(ValidationError):
        AssessmentScores(**scores)


def test_dto_rechaza_booleano_como_puntaje():
    scores = scores_del_arquetipo("EJECUTOR_RIGIDO")
    scores["presence"] = True  # type: ignore[assignment]
    with pytest.raises(ValidationError):
        AssessmentScores(**scores)


@pytest.mark.parametrize("valor", [3.0, "3", float("nan"), float("inf")])
def test_dto_rechaza_puntaje_no_entero_o_no_finito(valor: object):
    scores = scores_del_arquetipo("EJECUTOR_RIGIDO")
    scores["presence"] = valor  # type: ignore[assignment]
    with pytest.raises(ValidationError):
        AssessmentScores(**scores)


def test_dto_rechaza_capacidad_faltante_y_sobrante():
    scores = scores_del_arquetipo("EJECUTOR_RIGIDO")
    with pytest.raises(ValidationError):
        AssessmentScores(**{k: v for k, v in scores.items() if k != "rest"})
    with pytest.raises(ValidationError):
        AssessmentScores(**{**scores, "extra_cap": 0})


def test_dto_exige_user_id_uuid_valido():
    scores = scores_del_arquetipo("EJECUTOR_RIGIDO")
    with pytest.raises(ValidationError):
        AssessmentCreateRequest(userId="no-es-un-uuid", scores=scores)
    req = AssessmentCreateRequest(userId=str(uuid4()), scores=scores)
    assert isinstance(req.user_id, UUID)


# --- Caso de uso: arquetipo + persistencia con fake -------------------------


def test_caso_de_uso_asigna_arquetipo_y_actualiza_perfil():
    repo = InMemoryAssessmentRepository()
    use_case = CalculateAssessment(repo)
    user_id = uuid4()
    request = AssessmentCreateRequest(
        userId=user_id, scores=scores_del_arquetipo("EJECUTOR_RIGIDO")
    )

    result = use_case.execute(request)

    assert result.archetype == "EJECUTOR_RIGIDO"
    assert result.instrument_version == "TBD"
    assert result.engine_version == "TBD"
    guardados = repo.list_by_user(user_id)
    assert len(guardados) == 1
    assert guardados[0].assigned_archetype == "EJECUTOR_RIGIDO"
    assert repo.get_profile_archetype(user_id) == "EJECUTOR_RIGIDO"
    assert isinstance(result.created_at, datetime)


def test_caso_de_uso_no_persiste_si_el_motor_rechaza_los_puntajes():
    repo = InMemoryAssessmentRepository()
    request = AssessmentCreateRequest(
        userId=uuid4(), scores=scores_del_arquetipo("EJECUTOR_RIGIDO")
    )

    def motor_que_falla(scores: dict[str, float]) -> str:
        raise ValueError("puntaje fuera de rango")

    use_case = CalculateAssessment(repo, engine=motor_que_falla)
    with pytest.raises(ValueError):
        use_case.execute(request)
    assert request.user_id not in repo.usuarios_con_evaluacion()


# --- API: endpoints con repositorio inyectado -------------------------------


@pytest.fixture()
def client_con_fake():
    repo = InMemoryAssessmentRepository()
    token_id = uuid4()
    app.dependency_overrides[get_assessment_repository] = lambda: repo
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        id=token_id, email="test@example.com"
    )
    try:
        yield TestClient(app), repo, token_id
    finally:
        app.dependency_overrides.clear()


def test_post_assessments_devuelve_arquetipo_y_persiste(client_con_fake):
    client, repo, token_id = client_con_fake
    user_id = uuid4()

    response = client.post(
        "/api/v1/assessments", json=payload(user_id, "SONADOR_DESCONECTADO")
    )

    assert response.status_code == 200
    data = response.json()
    assert data["archetype"] == "SONADOR_DESCONECTADO"
    assert UUID(data["assessmentId"])
    assert data["instrumentVersion"] == "TBD"
    assert data["engineVersion"] == "TBD"
    assert repo.get_profile_archetype(token_id) == "SONADOR_DESCONECTADO"
    assert repo.get_profile_archetype(user_id) is None


def test_post_assessments_rechaza_rango_invalido_sin_persistir(client_con_fake):
    client, repo, _token_id = client_con_fake
    user_id = uuid4()
    body = payload(user_id)
    body["scores"]["presence"] = 99  # type: ignore[index]

    response = client.post("/api/v1/assessments", json=body)

    assert response.status_code == 422
    assert repo.list_by_user(user_id) == []
    assert repo.get_profile_archetype(user_id) is None


@pytest.mark.parametrize("valor", [3.0, "3"])
def test_post_assessments_rechaza_puntaje_no_entero_sin_persistir(
    client_con_fake, valor: object
):
    client, repo, _token_id = client_con_fake
    user_id = uuid4()
    body = payload(user_id)
    body["scores"]["presence"] = valor  # type: ignore[index]

    response = client.post("/api/v1/assessments", json=body)

    assert response.status_code == 422
    assert repo.list_by_user(user_id) == []


def test_post_assessments_rechaza_arquetipo_enviado_por_cliente(client_con_fake):
    client, repo, _token_id = client_con_fake
    user_id = uuid4()
    body = payload(user_id)
    body["assignedArchetype"] = "CONSTRUCTOR_SIN_ESTRUCTURA"

    response = client.post("/api/v1/assessments", json=body)

    assert response.status_code == 422
    assert repo.list_by_user(user_id) == []


def test_api_validacion_usa_contrato_sin_eco_de_datos(client_con_fake):
    client, repo, _token_id = client_con_fake
    user_id = uuid4()
    body = payload(user_id)
    body["scores"]["presence"] = 99  # type: ignore[index]

    response = client.post("/api/v1/assessments", json=body)

    assert response.status_code == 422
    data = response.json()
    assert set(data) == {"error"}
    error = data["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert error["message"] == "Revisa los campos señalados."
    assert error["correlationId"].startswith("req_")
    assert error["retryable"] is False
    assert isinstance(error["details"], list) and error["details"]
    assert str(user_id) not in response.text
    assert '"input"' not in response.text
    assert '"ctx"' not in response.text
    assert repo.list_by_user(user_id) == []


def test_error_interno_no_filtra_detalles_tecnicos():
    app_error = FastAPI()
    install_error_handlers(app_error)

    @app_error.get("/fallo")
    def fallo() -> None:
        raise RuntimeError("secreto-sensible-no-exponer")

    response = TestClient(app_error, raise_server_exceptions=False).get("/fallo")

    assert response.status_code == 500
    data = response.json()
    assert data["error"]["code"] == "INTERNAL_ERROR"
    assert data["error"]["retryable"] is False
    assert "secreto-sensible-no-exponer" not in response.text
    assert "Traceback" not in response.text


def test_get_assessments_me_devuelve_solo_historial_propio(client_con_fake):
    client, repo, token_id = client_con_fake
    client.post("/api/v1/assessments", json=payload(uuid4(), "EJECUTOR_RIGIDO"))
    client.post("/api/v1/assessments", json=payload(uuid4(), "ANALISTA_PARALIZADO"))
    # Siembra directa de otro usuario (vía caso de uso, sin pasar por el token).
    otro = uuid4()
    CalculateAssessment(repo).execute(
        AssessmentCreateRequest(
            userId=otro, scores=scores_del_arquetipo("BUSCADOR_EQUILIBRADO")
        )
    )

    response = client.get("/api/v1/assessments/me")

    assert response.status_code == 200
    historial = response.json()
    assert len(historial) == 2
    assert all(item["userId"] == str(token_id) for item in historial)
    assert {item["assignedArchetype"] for item in historial} == {
        "EJECUTOR_RIGIDO",
        "ANALISTA_PARALIZADO",
    }


def test_post_ignora_user_id_del_cuerpo_y_usa_el_del_token(client_con_fake):
    client, repo, token_id = client_con_fake
    otro = uuid4()

    response = client.post("/api/v1/assessments", json=payload(otro, "EJECUTOR_RIGIDO"))

    assert response.status_code == 200
    assert repo.get_profile_archetype(token_id) == "EJECUTOR_RIGIDO"
    assert repo.get_profile_archetype(otro) is None


# --- Cliente Supabase: configuración desde entorno, sin secretos quemados ---


def test_credenciales_supabase_vienen_del_entorno(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://ejemplo.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "valor-de-prueba-no-real")

    assert get_supabase_credentials() == (
        "https://ejemplo.supabase.co",
        "valor-de-prueba-no-real",
    )


def test_credenciales_supabase_faltan_fallan_sin_filtrar_valores(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY", raising=False)

    with pytest.raises(RuntimeError, match="SUPABASE_URL") as excinfo:
        get_supabase_credentials()
    mensaje = str(excinfo.value)
    assert "valor-de-prueba-no-real" not in mensaje
    assert (
        "service_role" not in mensaje.lower() or "SUPABASE_SERVICE_ROLE_KEY" in mensaje
    )


def test_cliente_supabase_sin_config_falla_antes_de_importar_la_libreria(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY", raising=False)

    with pytest.raises(RuntimeError, match="SUPABASE_URL"):
        create_supabase_client()


def test_post_crea_perfil_si_no_existe_y_no_duplica(client_con_fake):
    client, repo, token_id = client_con_fake
    assert token_id not in repo._profiles

    response = client.post(
        "/api/v1/assessments", json=payload(uuid4(), "EJECUTOR_RIGIDO")
    )

    assert response.status_code == 200
    assert token_id in repo._profiles
    assert repo._profiles[token_id] == "test"

    response2 = client.post(
        "/api/v1/assessments", json=payload(uuid4(), "EJECUTOR_RIGIDO")
    )
    assert response2.status_code == 200
    assert list(repo._profiles).count(token_id) == 1
