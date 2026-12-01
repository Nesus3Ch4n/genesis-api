"""Router v1 de experiencias asignadas (spec 002)."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from app.api.dependencies import get_current_user_id
from app.application.dtos.experience_dto import (
    CompleteExperienceRequest,
    ExperienceView,
)
from app.application.errors import DomainError
from app.application.use_cases.assign_experience import AssignExperience
from app.application.use_cases.complete_experience import CompleteExperience
from app.infrastructure.repositories.experience_repository import (
    ExperienceRepository,
    SupabaseExperienceRepository,
)
from app.infrastructure.repositories.gamificacion_repository import (
    GamificacionRepository,
    SupabaseGamificacionRepository,
)
from app.infrastructure.supabase_client import create_supabase_client
from fastapi import APIRouter, Depends

router = APIRouter(prefix="/experiences", tags=["experiences"])


def get_experience_repository() -> ExperienceRepository:
    """Repositorio real por defecto; las pruebas lo sustituyen por el fake."""
    return SupabaseExperienceRepository(create_supabase_client())


def get_assign_experience_use_case(
    repository: Annotated[ExperienceRepository, Depends(get_experience_repository)],
) -> AssignExperience:
    return AssignExperience(repository)


def get_gamificacion_repository() -> GamificacionRepository:
    return SupabaseGamificacionRepository(create_supabase_client())


def get_complete_experience_use_case(
    repository: Annotated[ExperienceRepository, Depends(get_experience_repository)],
    gamificacion: Annotated[
        GamificacionRepository, Depends(get_gamificacion_repository)
    ],
) -> CompleteExperience:
    return CompleteExperience(repository, gamificacion)


@router.post("/assign", response_model=ExperienceView, status_code=201)
def assign_experience(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    use_case: Annotated[AssignExperience, Depends(get_assign_experience_use_case)],
) -> ExperienceView:
    """Asigna una experiencia activa; si ya existe, responde 409."""
    return use_case.execute(user_id)


@router.get("/active", response_model=ExperienceView)
def get_active_experience(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[ExperienceRepository, Depends(get_experience_repository)],
) -> ExperienceView:
    """Devuelve solamente la experiencia activa propia."""
    actual = repository.get_active(user_id)
    if actual is None:
        raise DomainError(
            "NO_ACTIVE_EXPERIENCE",
            "No tienes una experiencia activa.",
            404,
        )
    experiencia = repository.get_catalog_experience(actual.experience_id)
    if experiencia is None:
        raise DomainError(
            "EXPERIENCE_CATALOG_UNAVAILABLE",
            "El catálogo de experiencias no está disponible.",
            503,
            retryable=True,
        )
    return actual.to_view(experiencia)


@router.get("/latest", response_model=ExperienceView)
def get_latest_experience(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[ExperienceRepository, Depends(get_experience_repository)],
) -> ExperienceView:
    """Devuelve solamente la experiencia propia más reciente."""
    actual = repository.get_latest(user_id)
    if actual is None:
        raise DomainError(
            "NO_ACTIVE_EXPERIENCE",
            "Aún no tienes experiencias asignadas.",
            404,
        )
    experiencia = repository.get_catalog_experience(actual.experience_id)
    if experiencia is None:
        raise DomainError(
            "EXPERIENCE_CATALOG_UNAVAILABLE",
            "El catálogo de experiencias no está disponible.",
            503,
            retryable=True,
        )
    return actual.to_view(experiencia)


@router.post("/{user_experience_id}/complete", response_model=ExperienceView)
def complete_experience(
    user_experience_id: UUID,
    request: CompleteExperienceRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    use_case: Annotated[CompleteExperience, Depends(get_complete_experience_use_case)],
) -> ExperienceView:
    """Valida pertenencia, idempotencia y estado antes de completar."""
    return use_case.execute(user_id, user_experience_id, request)
