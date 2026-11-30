"""Caso de uso: validar, calcular el arquetipo y persistir la evaluación.

Orquesta dominio puro + repositorio inyectado. Sin I/O directa ni secretos.
"""

from __future__ import annotations

from collections.abc import Callable
from uuid import UUID

from app.application.dtos.assessment_dto import (
    VERSION_TBD,
    AssessmentCreateRequest,
    AssessmentHistoryDTO,
    AssessmentResultDTO,
)
from app.domain.archetype import assign_archetype
from app.infrastructure.repositories.assessment_repository import (
    AssessmentRecord,
    AssessmentRepository,
)

# TBD: exponer la versión aprobada del motor (REQ-GN-157 / D-06).
ENGINE_VERSION = VERSION_TBD

Motor = Callable[[dict[str, float]], str]


class CalculateAssessment:
    """Ejecuta el flujo de evaluación con dependencias sustituibles."""

    def __init__(
        self,
        repository: AssessmentRepository,
        engine: Motor = assign_archetype,
    ) -> None:
        self._repository = repository
        self._engine = engine

    def execute(
        self, request: AssessmentCreateRequest, email: str | None = None
    ) -> AssessmentResultDTO:
        """Calcula el arquetipo en el servidor y lo persiste con la evaluación.

        Si llega `email` (derivado del JWT, nunca del cliente), garantiza el
        perfil antes de guardar para no violar la FK profiles.id.
        """
        if email:
            self._repository.ensure_profile(request.user_id, email)
        puntajes = request.scores.to_domain_dict()
        arquetipo = self._engine(puntajes)
        registro = AssessmentRecord(
            user_id=request.user_id,
            scores=puntajes,
            assigned_archetype=arquetipo,
            instrument_version=request.instrument_version,
            engine_version=ENGINE_VERSION,
            submission_id=request.submission_id,
        )
        guardado = self._repository.save(registro)
        return AssessmentResultDTO(
            assessment_id=guardado.id,
            archetype=guardado.assigned_archetype,
            instrument_version=guardado.instrument_version,
            engine_version=guardado.engine_version,
            created_at=guardado.created_at,
        )

    def list_for_user(self, user_id: UUID) -> list[AssessmentHistoryDTO]:
        """Historial propio; la autoría del identificador se resuelve en la API."""
        return [
            registro.to_history_dto()
            for registro in self._repository.list_by_user(user_id)
        ]
