"""Caso de uso: equipar un avatar propio, desequipando el anterior."""

from __future__ import annotations

from uuid import UUID

from app.application.errors import DomainError
from app.infrastructure.repositories.gamificacion_repository import (
    EquipResult,
    GamificacionRepository,
)


class EquipItem:
    """Equipa solo avatares del inventario propio; no descuenta XP."""

    def __init__(self, repository: GamificacionRepository) -> None:
        self._repository = repository

    def execute(self, user_id: UUID, item_id: UUID) -> EquipResult:
        if self._repository.get_inventory(user_id, item_id) is None:
            raise DomainError(
                "AVATAR_NOT_OWNED",
                "Ese avatar no pertenece a tu inventario.",
                404,
            )
        return self._repository.equip(user_id, item_id)
