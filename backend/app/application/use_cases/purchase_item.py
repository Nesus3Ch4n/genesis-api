"""Caso de uso: comprar un avatar con XP del saldo propio."""

from __future__ import annotations

from uuid import UUID

from app.application.errors import DomainError
from app.infrastructure.repositories.gamificacion_repository import (
    GamificacionRepository,
    PurchaseResult,
)


class PurchaseItem:
    """Valida propiedad y saldo antes de delegar la transacción al repositorio."""

    def __init__(self, repository: GamificacionRepository) -> None:
        self._repository = repository

    def execute(self, user_id: UUID, item_id: UUID) -> PurchaseResult:
        item = self._repository.get_item(item_id)
        if item is None:
            raise DomainError(
                "ITEM_NOT_FOUND", "No se encontró el avatar solicitado.", 404
            )
        if self._repository.get_inventory(user_id, item_id) is not None:
            raise DomainError(
                "ITEM_ALREADY_OWNED", "Ese avatar ya está en tu inventario.", 409
            )
        if self._repository.get_balance(user_id) < item.price_xp:
            raise DomainError(
                "INSUFFICIENT_XP", "No tienes XP suficiente para ese avatar.", 409
            )
        return self._repository.purchase(user_id, item_id)
