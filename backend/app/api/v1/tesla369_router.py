"""Router v1 de la rutina diaria Tesla 3-6-9 (spec 002)."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from app.api.dependencies import get_current_user_id
from app.application.dtos.tesla369_dto import Tesla369EntryRequest, Tesla369View
from app.application.use_cases.log_369_day import Log369Day
from app.infrastructure.repositories.tesla369_repository import (
    SupabaseTesla369Repository,
    Tesla369Repository,
)
from app.infrastructure.supabase_client import create_supabase_client
from fastapi import APIRouter, Depends
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

router = APIRouter(prefix="/tesla-369", tags=["tesla-369"])


def get_tesla369_repository() -> Tesla369Repository:
    """Repositorio real por defecto; las pruebas usan el fake en memoria."""
    return SupabaseTesla369Repository(create_supabase_client())


def get_log_369_day_use_case(
    repository: Annotated[Tesla369Repository, Depends(get_tesla369_repository)],
) -> Log369Day:
    return Log369Day(repository)


@router.get("/today", response_model=Tesla369View)
def get_today(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    use_case: Annotated[Log369Day, Depends(get_log_369_day_use_case)],
) -> Tesla369View:
    """Consulta el estado del día sin crear una fila."""
    return use_case.get_today(user_id)


@router.post("/entries", response_model=Tesla369View)
def create_entry(
    request: Tesla369EntryRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    use_case: Annotated[Log369Day, Depends(get_log_369_day_use_case)],
) -> JSONResponse:
    """Registra una entrada; 201 si es nueva y 200 si es un reintento idempotente."""
    vista, entrada_creada = use_case.execute(user_id, request)
    return JSONResponse(
        status_code=201 if entrada_creada else 200,
        content=jsonable_encoder(vista),
    )
