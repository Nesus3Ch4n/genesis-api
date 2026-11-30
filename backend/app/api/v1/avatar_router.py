"""Router v1 de la tienda de avatares (spec 003)."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from app.api.dependencies import get_current_user_id
from app.application.dtos.gamificacion_dto import (
    AvatarItemView,
    EquipResponse,
    PurchaseResponse,
)
from app.application.use_cases.equip_item import EquipItem
from app.application.use_cases.purchase_item import PurchaseItem
from app.infrastructure.repositories.gamificacion_repository import (
    GamificacionRepository,
    SupabaseGamificacionRepository,
)
from app.infrastructure.supabase_client import create_supabase_client
from fastapi import APIRouter, Depends

router = APIRouter(prefix="/avatar", tags=["avatar"])


def get_gamificacion_repository() -> GamificacionRepository:
    """Repositorio real por defecto; las pruebas usan el fake en memoria."""
    return SupabaseGamificacionRepository(create_supabase_client())


def get_purchase_item_use_case(
    repository: Annotated[GamificacionRepository, Depends(get_gamificacion_repository)],
) -> PurchaseItem:
    return PurchaseItem(repository)


def get_equip_item_use_case(
    repository: Annotated[GamificacionRepository, Depends(get_gamificacion_repository)],
) -> EquipItem:
    return EquipItem(repository)


@router.get("/items", response_model=list[AvatarItemView])
def list_items(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    repository: Annotated[GamificacionRepository, Depends(get_gamificacion_repository)],
) -> list[AvatarItemView]:
    """Catálogo con propiedad y equipamiento del usuario autenticado."""
    return repository.list_items(user_id)


@router.post(
    "/items/{item_id}/purchase",
    response_model=PurchaseResponse,
    status_code=201,
)
def purchase_item(
    item_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    use_case: Annotated[PurchaseItem, Depends(get_purchase_item_use_case)],
) -> PurchaseResponse:
    """El precio se deriva del catálogo; nunca se acepta del cliente."""
    return use_case.execute(user_id, item_id)


@router.post("/items/{item_id}/equip", response_model=EquipResponse)
def equip_item(
    item_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    use_case: Annotated[EquipItem, Depends(get_equip_item_use_case)],
) -> EquipResponse:
    """Equipa un avatar propio sin tocar el saldo de XP."""
    return use_case.execute(user_id, item_id)
