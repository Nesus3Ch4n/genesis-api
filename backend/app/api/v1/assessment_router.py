"""Router v1 de evaluaciones (Parte A, spec 001-auth-arquetipo).

Identidad y validación se resuelven en el servidor; el repositorio se inyecta
para poder sustituirlo por el fake en memoria durante las pruebas.
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from app.api.dependencies import get_current_user_id
from app.application.dtos.assessment_dto import (
    AssessmentCreateRequest,
    AssessmentHistoryDTO,
    AssessmentResultDTO,
)
from app.application.use_cases.calculate_assessment import CalculateAssessment
from app.infrastructure.repositories.assessment_repository import (
    AssessmentRepository,
    SupabaseAssessmentRepository,
)
from app.infrastructure.supabase_client import create_supabase_client
from fastapi import APIRouter, Depends

router = APIRouter(prefix="/assessments", tags=["assessments"])


def get_assessment_repository() -> AssessmentRepository:
    """Repositorio real por defecto; los tests lo sobrescriben con el fake."""
    return SupabaseAssessmentRepository(create_supabase_client())


def get_calculate_assessment_use_case(
    repository: Annotated[AssessmentRepository, Depends(get_assessment_repository)],
) -> CalculateAssessment:
    """Construye el caso de uso con el repositorio resuelto por FastAPI."""
    return CalculateAssessment(repository)


@router.post("", response_model=AssessmentResultDTO)
def create_assessment(
    request: AssessmentCreateRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    use_case: Annotated[
        CalculateAssessment, Depends(get_calculate_assessment_use_case)
    ],
) -> AssessmentResultDTO:
    """Valida nueve puntajes, calcula el arquetipo y persiste el resultado.

    El `user_id` se deriva del JWT validado y sobrescribe el del cuerpo (REQ-GN-125).
    """
    return use_case.execute(request.model_copy(update={"user_id": user_id}))


@router.get("/me", response_model=list[AssessmentHistoryDTO])
def list_my_assessments(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    use_case: Annotated[
        CalculateAssessment, Depends(get_calculate_assessment_use_case)
    ],
) -> list[AssessmentHistoryDTO]:
    """Devuelve únicamente el historial del usuario del token (sin IDOR)."""
    return use_case.list_for_user(user_id)
