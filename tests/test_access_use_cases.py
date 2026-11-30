"""Casos de uso de redención y validación de acceso, sin red ni Base de Datos."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

import pytest
from app.api.dependencies import get_current_user_id
from app.api.errors import install_error_handlers
from app.application.dtos.gamificacion_dto import AccessView
from app.application.errors import DomainError
from app.application.use_cases.check_access import CheckAccess
from app.application.use_cases.redeem_access_code import RedeemAccessCode
from app.domain.gamificacion import AccessType
from app.infrastructure.repositories.access_repository import (
    AccessCodeRecord,
    InMemoryAccessRepository,
)
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

USUARIO = UUID(int=1)
CODIGO = "codigo-de-prueba-no-real"
AHORA = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
VIGENTE = datetime(2026, 12, 31, 12, 0, tzinfo=UTC)
VENCIDO = datetime(2020, 1, 1, 12, 0, tzinfo=UTC)


class Reloj:
    def __init__(self) -> None:
        self.actual = AHORA

    def __call__(self) -> datetime:
        return self.actual


def codigo_error(error: DomainError) -> str:
    return str(error.code)


def test_redimir_codigo_valido_marca_redencion_y_otorga_acceso() -> None:
    repo = InMemoryAccessRepository()
    repo.add_code(AccessCodeRecord(code=CODIGO, expires_at=VIGENTE))
    caso = RedeemAccessCode(repo, clock=Reloj())

    vista = caso.execute(USUARIO, CODIGO)

    fila = repo.get_code(CODIGO)
    assert fila is not None
    assert fila.redeemed_by == USUARIO
    assert fila.redeemed_at == AHORA
    assert vista.access_type == AccessType.EBOOK_CODE.value
    assert vista.access_expires_at == VIGENTE
    assert vista.is_active is True
    perfil = repo.get_profile_access(USUARIO)
    assert perfil is not None
    assert perfil.access_type == AccessType.EBOOK_CODE.value


def test_redimir_codigo_inexistente_responde_404() -> None:
    repo = InMemoryAccessRepository()

    with pytest.raises(DomainError) as error:
        RedeemAccessCode(repo, clock=Reloj()).execute(USUARIO, CODIGO)

    assert codigo_error(error.value) == "ACCESS_CODE_NOT_FOUND"
    assert error.value.status_code == 404


def test_redimir_codigo_expirado_responde_410() -> None:
    repo = InMemoryAccessRepository()
    repo.add_code(AccessCodeRecord(code=CODIGO, expires_at=VENCIDO))

    with pytest.raises(DomainError) as error:
        RedeemAccessCode(repo, clock=Reloj()).execute(USUARIO, CODIGO)

    assert codigo_error(error.value) == "ACCESS_CODE_EXPIRED"
    assert error.value.status_code == 410
    fila = repo.get_code(CODIGO)
    assert fila is not None
    assert fila.redeemed_by is None


def test_redimir_codigo_ya_redimido_responde_409() -> None:
    repo = InMemoryAccessRepository()
    repo.add_code(AccessCodeRecord(code=CODIGO, expires_at=VIGENTE))
    caso = RedeemAccessCode(repo, clock=Reloj())
    caso.execute(USUARIO, CODIGO)

    with pytest.raises(DomainError) as error:
        caso.execute(USUARIO, CODIGO)

    assert codigo_error(error.value) == "ACCESS_CODE_ALREADY_REDEEMED"
    assert error.value.status_code == 409


@pytest.mark.parametrize(
    ("tipo", "vencimiento", "activo"),
    [
        (AccessType.EBOOK_CODE.value, VIGENTE, True),
        (AccessType.EBOOK_CODE.value, VENCIDO, False),
        (AccessType.EBOOK_CODE.value, None, False),
        ("EBOOK", VIGENTE, True),
        (AccessType.SUBSCRIPTION.value, VIGENTE, True),
        (AccessType.SUBSCRIPTION.value, None, False),
        ("DESCONOCIDO", VIGENTE, False),
        (None, VIGENTE, False),
    ],
)
def test_check_access_clasifica_el_estado_segun_tipo_y_vencimiento(
    tipo: str | None, vencimiento: datetime | None, activo: bool
) -> None:
    repo = InMemoryAccessRepository()
    repo.set_profile_access(USUARIO, tipo, vencimiento)

    vista = CheckAccess(repo, clock=Reloj()).execute(USUARIO)

    assert vista.is_active is activo
    if not activo:
        assert vista.reason
        assert isinstance(vista.reason, str)


def test_acceso_vencido_deniega_la_operacion_con_403() -> None:
    repo = InMemoryAccessRepository()
    repo.set_profile_access(USUARIO, AccessType.EBOOK_CODE.value, VENCIDO)
    caso = CheckAccess(repo, clock=Reloj())

    with pytest.raises(DomainError) as error:
        caso.require_active_access(USUARIO)

    assert codigo_error(error.value) == "ACCESS_INACTIVE"
    assert error.value.status_code == 403


def test_sin_perfil_la_operacion_protegida_falla_en_cerrado() -> None:
    caso = CheckAccess(InMemoryAccessRepository(), clock=Reloj())

    with pytest.raises(DomainError) as error:
        caso.require_active_access(USUARIO)

    assert codigo_error(error.value) == "ACCESS_INACTIVE"


def test_dependencia_de_acceso_activo_devuelve_403_en_la_api() -> None:
    app = FastAPI()
    install_error_handlers(app)
    repo = InMemoryAccessRepository()
    repo.set_profile_access(USUARIO, AccessType.EBOOK_CODE.value, VENCIDO)
    caso = CheckAccess(repo, clock=Reloj())

    def verificar(
        user_id: UUID = Depends(get_current_user_id),  # noqa: B008 - FastAPI DI
    ) -> UUID:
        return caso.require_active_access(user_id)

    @app.get("/protegido")
    def protegido(
        user_id: UUID = Depends(verificar),  # noqa: B008 - FastAPI DI
    ) -> dict[str, str]:
        return {"userId": str(user_id)}

    app.dependency_overrides[get_current_user_id] = lambda: USUARIO

    respuesta = TestClient(app, raise_server_exceptions=False).get("/protegido")

    assert respuesta.status_code == 403, respuesta.text
    assert respuesta.json()["error"]["code"] == "ACCESS_INACTIVE"
    assert CODIGO not in respuesta.text


def test_vista_de_acceso_no_expone_el_codigo() -> None:
    vista = CheckAccess(InMemoryAccessRepository(), clock=Reloj()).execute(USUARIO)

    assert isinstance(vista, AccessView)
    assert CODIGO not in str(vista.model_dump())
