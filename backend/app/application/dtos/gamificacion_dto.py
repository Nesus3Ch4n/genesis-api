"""DTOs de XP, tienda de avatares y acceso (spec 003)."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictStr


class AvatarItemView(BaseModel):
    """Vista del catálogo con propiedad y equipamiento del usuario autenticado."""

    model_config = ConfigDict(populate_by_name=True)

    id: UUID
    name: str
    category: str
    price_xp: int = Field(alias="priceXp")
    image_url: str = Field(alias="imageUrl")
    owned: bool = False
    equipped: bool = False


class PurchaseResponse(BaseModel):
    """Respuesta de una compra confirmada; el precio viene de la base de datos."""

    model_config = ConfigDict(populate_by_name=True)

    inventory_id: UUID = Field(alias="inventoryId")
    item_id: UUID = Field(alias="itemId")
    price_xp: int = Field(alias="priceXp")
    balance_xp: int = Field(alias="balanceXp")
    purchased_at: datetime = Field(alias="purchasedAt")


class EquipResponse(BaseModel):
    """Respuesta del equipamiento; no modifica el saldo de XP."""

    model_config = ConfigDict(populate_by_name=True)

    inventory_id: UUID = Field(alias="inventoryId")
    item_id: UUID = Field(alias="itemId")
    equipped_at: datetime = Field(alias="equippedAt")
    balance_xp: int = Field(alias="balanceXp")


class RedeemRequest(BaseModel):
    """Cuerpo de redención; el código nunca se registra ni se devuelve."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    code: StrictStr = Field(min_length=1)


class AccessView(BaseModel):
    """Estado de acceso sin exponer códigos ni datos de terceros."""

    model_config = ConfigDict(populate_by_name=True)

    access_type: str | None = Field(default=None, alias="accessType")
    access_expires_at: datetime | None = Field(default=None, alias="accessExpiresAt")
    is_active: bool = Field(alias="isActive")
    reason: str | None = None
