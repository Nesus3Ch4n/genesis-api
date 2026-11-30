"""Caso de uso: validación centralizada y dependencia de acceso activo."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from uuid import UUID

from app.application.dtos.gamificacion_dto import AccessView
from app.application.errors import DomainError
from app.domain.gamificacion import inactive_reason, is_access_active
from app.infrastructure.repositories.access_repository import AccessRepository


def _ahora_utc() -> datetime:
    return datetime.now(UTC)


class CheckAccess:
    """Expone el estado y bloquea operaciones protegidas sin acceso vigente."""

    def __init__(
        self,
        repository: AccessRepository,
        clock: Callable[[], datetime] = _ahora_utc,
    ) -> None:
        self._repository = repository
        self._clock = clock

    def execute(self, user_id: UUID) -> AccessView:
        ahora = self._clock()
        perfil = self._repository.get_profile_access(user_id)
        tipo = perfil.access_type if perfil is not None else None
        vencimiento = perfil.access_expires_at if perfil is not None else None
        activo = is_access_active(tipo, vencimiento, ahora)
        return AccessView(
            accessType=tipo,
            accessExpiresAt=vencimiento,
            isActive=activo,
            reason=None if activo else inactive_reason(tipo, vencimiento, ahora),
        )

    def require_active_access(self, user_id: UUID) -> UUID:
        """Falla en cerrado con 403; no revela el código ni datos del perfil."""
        if not self.execute(user_id).is_active:
            raise DomainError(
                "ACCESS_INACTIVE",
                "Tu acceso no está activo. Revisa la vigencia en la sección de acceso.",
                403,
            )
        return user_id
