"""Caso de uso: asignar una experiencia activa según el arquetipo del perfil."""

from __future__ import annotations

from uuid import UUID

from app.application.dtos.experience_dto import ExperienceView
from app.application.errors import DomainError
from app.infrastructure.repositories.experience_repository import (
    ExperienceRepository,
    UserExperienceRecord,
)


class AssignExperience:
    """Selecciona el catálogo activo y crea una única asignación bloqueada."""

    def __init__(self, repository: ExperienceRepository) -> None:
        self._repository = repository

    def execute(self, user_id: UUID) -> ExperienceView:
        activa = self._repository.get_active(user_id)
        if activa is not None:
            raise DomainError(
                "EXPERIENCE_ALREADY_ACTIVE",
                "Ya existe una experiencia activa.",
                409,
            )

        arquetipo = self._repository.get_profile_archetype(user_id)
        if not arquetipo:
            raise DomainError(
                "ARCHETYPE_REQUIRED",
                "Necesitas completar la evaluación de arquetipo.",
                409,
            )

        candidatas = [
            experiencia
            for experiencia in self._repository.list_active_catalog(arquetipo)
            if experiencia.is_active
            and experiencia.target_archetype == arquetipo
        ]
        if not candidatas:
            raise DomainError(
                "EXPERIENCE_CATALOG_UNAVAILABLE",
                "El catálogo de experiencias no está disponible.",
                503,
                retryable=True,
            )

        # Criterio propuesto por el diseño, pendiente de aprobación (TBD-GN2-03).
        seleccionada = min(
            candidatas,
            key=lambda experiencia: (experiencia.created_at, experiencia.id),
        )
        asignada = self._repository.create_assignment(user_id, seleccionada.id)
        return self._vista(asignada)

    def _vista(self, asignada: UserExperienceRecord) -> ExperienceView:
        experiencia = self._repository.get_catalog_experience(asignada.experience_id)
        if experiencia is None:
            raise DomainError(
                "EXPERIENCE_CATALOG_UNAVAILABLE",
                "El catálogo de experiencias no está disponible.",
                503,
                retryable=True,
            )
        return asignada.to_view(experiencia)
