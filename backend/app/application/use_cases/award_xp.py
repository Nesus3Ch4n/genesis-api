"""Caso de uso: otorgar XP por experiencia o por día 3-6-9 completado."""

from __future__ import annotations

from uuid import UUID

from app.application.errors import DomainError
from app.domain.gamificacion import XpEventType, grant_amount
from app.infrastructure.repositories.gamificacion_repository import (
    GamificacionRepository,
    XpGrantResult,
)


class AwardXp:
    """Otorga XP una sola vez por evento de origen, con monto del servidor."""

    def __init__(self, repository: GamificacionRepository) -> None:
        self._repository = repository

    def execute(
        self,
        user_id: UUID,
        event_type: XpEventType,
        source_id: UUID,
        *,
        xp_reward: int | None = None,
    ) -> XpGrantResult:
        anterior = self._repository.get_ledger_entry(event_type, source_id)
        if anterior is not None:
            return XpGrantResult(
                created=False,
                amount=anterior.amount,
                balance_xp=self._repository.get_balance(user_id),
            )
        try:
            monto = grant_amount(event_type, xp_reward)
        except ValueError:
            raise DomainError(
                "XP_POLICY_UNAVAILABLE",
                "No se pudo otorgar XP; la política no está disponible.",
                503,
                retryable=True,
            ) from None
        return self._repository.grant_xp(
            user_id, event_type, source_id, amount=monto
        )

    def for_experience(self, user_id: UUID, user_experience_id: UUID) -> XpGrantResult:
        """Deriva `xp_reward` del catálogo, nunca del cuerpo de la petición."""
        if (
            self._repository.get_ledger_entry(
                XpEventType.EXPERIENCE_COMPLETED, user_experience_id
            )
            is not None
        ):
            return self.execute(
                user_id, XpEventType.EXPERIENCE_COMPLETED, user_experience_id
            )
        recompensa = self._repository.get_experience_reward(
            user_experience_id, user_id
        )
        if recompensa is None:
            raise DomainError(
                "XP_POLICY_UNAVAILABLE",
                "No se pudo otorgar XP; la política no está disponible.",
                503,
                retryable=True,
            )
        return self.execute(
            user_id,
            XpEventType.EXPERIENCE_COMPLETED,
            user_experience_id,
            xp_reward=recompensa,
        )

    def for_streak_day(self, user_id: UUID, log_id: UUID) -> XpGrantResult:
        """Otorga el bono de racha; ignora cualquier monto enviado por el cliente."""
        return self.execute(user_id, XpEventType.TESLA369_DAY_COMPLETED, log_id)
