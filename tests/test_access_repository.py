"""Pruebas de frontera del adaptador de acceso sin red ni base de datos real."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import UUID

import pytest
from app.application.errors import DomainError
from app.infrastructure.repositories.access_repository import (
    AccessCodeRecord,
    InMemoryAccessRepository,
    SupabaseAccessRepository,
)

CODIGO = "codigo-de-prueba-no-real"
USUARIO = UUID(int=1)
AHORA = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
VIGENTE = datetime(2026, 12, 31, 12, 0, tzinfo=UTC)


def fila_codigo(**cambios: object) -> dict[str, object]:
    base: dict[str, object] = {
        "code": CODIGO,
        "expires_at": VIGENTE.isoformat(),
        "redeemed_by": None,
        "redeemed_at": None,
    }
    base.update(cambios)
    return base


class ConsultaCodigos:
    def __init__(self, cliente: ClienteFalso) -> None:
        self._cliente = cliente

    def select(self, *_args: object) -> ConsultaCodigos:
        return self

    def eq(self, *_args: object) -> ConsultaCodigos:
        return self

    def is_(self, *_args: object) -> ConsultaCodigos:
        return self

    def maybe_single(self) -> ConsultaCodigos:
        return self

    def update(self, _valores: dict[str, object]) -> ConsultaCodigos:
        self._cliente.actualizacion_pendiente = True
        return self

    def execute(self) -> SimpleNamespace:
        if self._cliente.actualizacion_pendiente:
            self._cliente.actualizacion_pendiente = False
            return SimpleNamespace(data=self._cliente.respuestas_update.pop(0))
        return SimpleNamespace(data=self._cliente.respuestas_get.pop(0))


class ConsultaPerfil:
    def __init__(self, cliente: ClienteFalso) -> None:
        self._cliente = cliente

    def update(self, _valores: dict[str, object]) -> ConsultaPerfil:
        self._cliente.perfil_escrito = True
        return self

    def eq(self, *_args: object) -> ConsultaPerfil:
        return self

    def execute(self) -> SimpleNamespace:
        return SimpleNamespace(data=[])


class ClienteFalso:
    def __init__(
        self, respuestas_get: list[dict[str, object]], respuestas_update: list[list]
    ) -> None:
        self.respuestas_get = list(respuestas_get)
        self.respuestas_update = list(respuestas_update)
        self.actualizacion_pendiente = False
        self.perfil_escrito = False

    def table(self, nombre: str) -> object:
        if nombre == "access_codes":
            return ConsultaCodigos(self)
        return ConsultaPerfil(self)


def test_redencion_concurrente_no_escribe_perfil_si_otro_gano() -> None:
    cliente = ClienteFalso(
        respuestas_get=[
            fila_codigo(),
            fila_codigo(
                redeemed_by=str(UUID(int=2)),
                redeemed_at=AHORA.isoformat(),
            ),
        ],
        respuestas_update=[[]],
    )
    repo = SupabaseAccessRepository(cliente)  # type: ignore[arg-type]

    with pytest.raises(DomainError) as error:
        repo.redeem_code(CODIGO, USUARIO, now=AHORA)

    assert error.value.code == "ACCESS_CODE_ALREADY_REDEEMED"
    assert error.value.status_code == 409
    assert cliente.perfil_escrito is False


def test_redencion_actualiza_perfil_cuando_la_fila_afectada_existe() -> None:
    cliente = ClienteFalso(
        respuestas_get=[fila_codigo()],
        respuestas_update=[[fila_codigo(redeemed_by=str(USUARIO))]],
    )
    repo = SupabaseAccessRepository(cliente)  # type: ignore[arg-type]

    resultado = repo.redeem_code(CODIGO, USUARIO, now=AHORA)

    assert resultado.access_type == "EBOOK_CODE"
    assert cliente.perfil_escrito is True


def test_vencimiento_naive_se_compara_sin_error_de_zona_horaria() -> None:
    repo = InMemoryAccessRepository()
    repo.add_code(
        AccessCodeRecord(
            code=CODIGO,
            expires_at=datetime(2020, 1, 1, 12, 0),
        )
    )

    with pytest.raises(DomainError) as error:
        repo.redeem_code(CODIGO, USUARIO, now=AHORA)

    assert error.value.code == "ACCESS_CODE_EXPIRED"
    assert error.value.status_code == 410
