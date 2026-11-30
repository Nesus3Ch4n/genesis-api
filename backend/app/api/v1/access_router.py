"""Router v1 de redención y estado de acceso (spec 003)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from app.api.dependencies import get_current_user_id
from app.application.dtos.gamificacion_dto import AccessView, RedeemRequest
from app.application.use_cases.check_access import CheckAccess
from app.application.use_cases.redeem_access_code import RedeemAccessCode
from app.infrastructure.repositories.access_repository import (
    AccessRepository,
    SupabaseAccessRepository,
)
from app.infrastructure.supabase_client import create_supabase_client
from fastapi import APIRouter, Depends

router = APIRouter(prefix="/access", tags=["access"])


def get_access_repository() -> AccessRepository:
    """Repositorio real por defecto; las pruebas usan el fake en memoria."""
    return SupabaseAccessRepository(create_supabase_client())


def get_access_clock() -> Callable[[], datetime]:
    """Reloj inyectable; las pruebas fijan la fecha sin depender del sistema."""
    return lambda: datetime.now(UTC)


def get_check_access_use_case(
    repository: Annotated[AccessRepository, Depends(get_access_repository)],
    clock: Annotated[Callable[[], datetime], Depends(get_access_clock)],
) -> CheckAccess:
    return CheckAccess(repository, clock=clock)


def get_redeem_access_code_use_case(
    repository: Annotated[AccessRepository, Depends(get_access_repository)],
    clock: Annotated[Callable[[], datetime], Depends(get_access_clock)],
) -> RedeemAccessCode:
    return RedeemAccessCode(repository, clock=clock)


@router.post("/redeem", response_model=AccessView)
def redeem_access_code(
    request: RedeemRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    use_case: Annotated[RedeemAccessCode, Depends(get_redeem_access_code_use_case)],
) -> AccessView:
    """Redime el código sin devolverlo ni registrarlo en logs."""
    return use_case.execute(user_id, request.code)


@router.get("/status", response_model=AccessView)
def access_status(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    use_case: Annotated[CheckAccess, Depends(get_check_access_use_case)],
) -> AccessView:
    """Devuelve tipo, vigencia, estado activo y razón en español."""
    return use_case.execute(user_id)
