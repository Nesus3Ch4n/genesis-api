"""Caso de uso: redimir un código Ebook sin reimplementar la spec 001."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from uuid import UUID

from app.application.dtos.gamificacion_dto import AccessView
from app.domain.gamificacion import inactive_reason, is_access_active
from app.infrastructure.repositories.access_repository import AccessRepository


def _ahora_utc() -> datetime:
    return datetime.now(UTC)


class RedeemAccessCode:
    """Marca el código como redimido y devuelve el estado sin eco del código."""

    def __init__(
        self,
        repository: AccessRepository,
        clock: Callable[[], datetime] = _ahora_utc,
    ) -> None:
        self._repository = repository
        self._clock = clock

    def execute(self, user_id: UUID, code: str) -> AccessView:
        ahora = self._clock()
        resultado = self._repository.redeem_code(code, user_id, now=ahora)
        activo = is_access_active(
            resultado.access_type, resultado.access_expires_at, ahora
        )
        return AccessView(
            accessType=resultado.access_type,
            accessExpiresAt=resultado.access_expires_at,
            isActive=activo,
            reason=(
                None
                if activo
                else inactive_reason(
                    resultado.access_type, resultado.access_expires_at, ahora
                )
            ),
        )
