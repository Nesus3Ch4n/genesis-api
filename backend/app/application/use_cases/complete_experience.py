"""Caso de uso: finalizar una experiencia de forma idempotente y exclusiva."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from uuid import UUID

from app.application.dtos.experience_dto import (
    CompleteExperienceRequest,
    ExperienceView,
)
from app.application.errors import DomainError
from app.application.use_cases.award_xp import AwardXp
from app.domain.experience import EXPERIENCE_EMOTIONS, ExperienceStatus
from app.infrastructure.repositories.experience_repository import (
    ExperienceRepository,
    UserExperienceRecord,
)
from app.infrastructure.repositories.gamificacion_repository import (
    GamificacionRepository,
)

logger = logging.getLogger(__name__)


class CompleteExperience:
    """Valida propiedad, estado y contenido antes de confirmar la compleción."""

    def __init__(
        self,
        repository: ExperienceRepository,
        gamificacion: GamificacionRepository | None = None,
    ) -> None:
        self._repository = repository
        self._gamificacion = gamificacion

    def execute(
        self,
        user_id: UUID,
        user_experience_id: UUID,
        request: CompleteExperienceRequest,
    ) -> ExperienceView:
        actual = self._repository.get_by_id(user_experience_id, user_id)
        if actual is None:
            raise DomainError(
                "EXPERIENCE_NOT_FOUND",
                "No se encontró la experiencia solicitada.",
                404,
            )

        if actual.completion_submission_id == request.submission_id:
            if self._mismo_contenido(actual, request):
                self._otorgar_xp(user_id, user_experience_id)
                return self._vista(actual)
            raise DomainError(
                "IDEMPOTENCY_CONFLICT",
                "El identificador de envío ya se usó con otro contenido.",
                409,
            )

        if actual.status == ExperienceStatus.COMPLETED:
            raise DomainError(
                "EXPERIENCE_ALREADY_COMPLETED",
                "La experiencia ya está completada.",
                409,
            )
        if actual.status != ExperienceStatus.LOCKED_INTERFACE:
            raise DomainError(
                "EXPERIENCE_NOT_LOCKED",
                "La experiencia no está disponible para completar.",
                409,
            )
        if (
            request.selected_emotion is not None
            and request.selected_emotion not in EXPERIENCE_EMOTIONS
        ):
            raise DomainError(
                "EMOTION_NOT_ALLOWED",
                "La taxonomía de emociones aún no está aprobada.",
                422,
            )

        completada = self._repository.complete_if_locked(
            user_experience_id,
            user_id,
            submission_id=request.submission_id,
            journal_entry=request.journal_entry,
            reflection_rating=request.reflection_rating,
            selected_emotion=request.selected_emotion,
            completed_at=datetime.now(UTC),
        )
        if completada is not None:
            self._otorgar_xp(user_id, user_experience_id)
            return self._vista(completada)

        # Otra escritura pudo ganar la carrera entre la lectura y el UPDATE.
        actual = self._repository.get_by_id(user_experience_id, user_id)
        if actual is None:
            raise DomainError(
                "EXPERIENCE_NOT_FOUND",
                "No se encontró la experiencia solicitada.",
                404,
            )
        if actual.completion_submission_id == request.submission_id:
            if self._mismo_contenido(actual, request):
                self._otorgar_xp(user_id, user_experience_id)
                return self._vista(actual)
            raise DomainError(
                "IDEMPOTENCY_CONFLICT",
                "El identificador de envío ya se usó con otro contenido.",
                409,
            )
        raise DomainError(
            "EXPERIENCE_ALREADY_COMPLETED",
            "La experiencia ya está completada.",
            409,
        )

    def _otorgar_xp(self, user_id: UUID, user_experience_id: UUID) -> None:
        """Otorga XP best-effort; nunca rompe la confirmación (reconciliación TBD)."""
        if self._gamificacion is None:
            return
        try:
            AwardXp(self._gamificacion).for_experience(user_id, user_experience_id)
        except Exception:  # noqa: BLE001 - XP best-effort; nunca rompe la confirmacion
            logger.warning("xp_no_otorgado user=%s", user_id)

    @staticmethod
    def _mismo_contenido(
        actual: UserExperienceRecord, request: CompleteExperienceRequest
    ) -> bool:
        return (
            actual.journal_entry == request.journal_entry
            and actual.reflection_rating == request.reflection_rating
            and actual.selected_emotion == request.selected_emotion
        )

    def _vista(self, actual: UserExperienceRecord) -> ExperienceView:
        experiencia = self._repository.get_catalog_experience(actual.experience_id)
        if experiencia is None:
            raise DomainError(
                "EXPERIENCE_CATALOG_UNAVAILABLE",
                "El catálogo de experiencias no está disponible.",
                503,
                retryable=True,
            )
        return actual.to_view(experiencia)
