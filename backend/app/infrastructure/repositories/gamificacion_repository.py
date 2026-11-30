"""Persistencia de XP y avatar: protocolo inyectable, fake y adaptador Supabase."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from threading import RLock
from typing import TYPE_CHECKING, Protocol
from uuid import UUID, uuid4

from app.application.dtos.gamificacion_dto import AvatarItemView
from app.application.errors import DomainError
from app.domain.gamificacion import XpEventType

if TYPE_CHECKING:
    from supabase import Client


@dataclass(slots=True)
class AvatarItemRecord:
    """Fila del catálogo de avatares; el precio se derive siempre de la BD."""

    id: UUID
    name: str
    category: str
    price_xp: int
    image_url: str


@dataclass(slots=True)
class InventoryRecord:
    """Fila de propiedad de un avatar por usuario."""

    id: UUID
    user_id: UUID
    item_id: UUID
    is_equipped: bool = False
    purchased_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(frozen=True, slots=True)
class XpLedgerEntry:
    """Movimiento append-only del ledger de XP."""

    id: UUID
    user_id: UUID
    event_type: XpEventType
    source_id: UUID
    amount: int
    created_at: datetime


@dataclass(frozen=True, slots=True)
class XpGrantResult:
    """Resultado de un otorgamiento, con flag de creación para idempotencia."""

    created: bool
    amount: int
    balance_xp: int


@dataclass(frozen=True, slots=True)
class PurchaseResult:
    """Resultado de una compra confirmada."""

    created: bool
    inventory_id: UUID
    item_id: UUID
    price_xp: int
    balance_xp: int
    purchased_at: datetime


@dataclass(frozen=True, slots=True)
class EquipResult:
    """Resultado de un equipamiento; el saldo se devuelve sin cambios."""

    inventory_id: UUID
    item_id: UUID
    equipped_at: datetime
    balance_xp: int


class GamificacionRepository(Protocol):
    """Contrato mínimo para XP y economía de avatares."""

    def get_ledger_entry(
        self, user_id: UUID, event_type: XpEventType, source_id: UUID
    ) -> XpLedgerEntry | None: ...

    def list_ledger(self, user_id: UUID) -> list[XpLedgerEntry]: ...

    def get_balance(self, user_id: UUID) -> int: ...

    def get_experience_reward(
        self, user_experience_id: UUID, user_id: UUID
    ) -> int | None: ...

    def grant_xp(
        self, user_id: UUID, event_type: XpEventType, source_id: UUID, *, amount: int
    ) -> XpGrantResult: ...

    def list_items(self, user_id: UUID) -> list[AvatarItemView]: ...

    def get_item(self, item_id: UUID) -> AvatarItemRecord | None: ...

    def get_inventory(self, user_id: UUID, item_id: UUID) -> InventoryRecord | None: ...

    def purchase(self, user_id: UUID, item_id: UUID) -> PurchaseResult: ...

    def equip(self, user_id: UUID, item_id: UUID) -> EquipResult: ...


class InMemoryGamificacionRepository:
    """Fake thread-safe: serializa XP e inventario en una sola cerradura."""

    def __init__(self) -> None:
        self._items: dict[UUID, AvatarItemRecord] = {}
        self._inventory: dict[tuple[UUID, UUID], InventoryRecord] = {}
        self._ledger: dict[tuple[UUID, XpEventType, UUID], XpLedgerEntry] = {}
        self._balances: dict[UUID, int] = {}
        self._rewards: dict[tuple[UUID, UUID], int] = {}
        self._lock = RLock()

    # Utilidades de prueba: preparan el estado sin red ni base de datos.
    def set_balance(self, user_id: UUID, amount: int) -> None:
        with self._lock:
            self._balances[user_id] = amount

    def add_item(self, record: AvatarItemRecord) -> None:
        with self._lock:
            self._items[record.id] = record

    def add_experience_reward(
        self, user_experience_id: UUID, user_id: UUID, reward: int
    ) -> None:
        with self._lock:
            self._rewards[(user_experience_id, user_id)] = reward

    def get_ledger_entry(
        self, user_id: UUID, event_type: XpEventType, source_id: UUID
    ) -> XpLedgerEntry | None:
        with self._lock:
            return self._ledger.get((user_id, event_type, source_id))

    def list_ledger(self, user_id: UUID) -> list[XpLedgerEntry]:
        with self._lock:
            return [e for e in self._ledger.values() if e.user_id == user_id]

    def get_balance(self, user_id: UUID) -> int:
        with self._lock:
            return self._balances.get(user_id, 0)

    def get_experience_reward(
        self, user_experience_id: UUID, user_id: UUID
    ) -> int | None:
        with self._lock:
            return self._rewards.get((user_experience_id, user_id))

    def grant_xp(
        self, user_id: UUID, event_type: XpEventType, source_id: UUID, *, amount: int
    ) -> XpGrantResult:
        with self._lock:
            clave = (user_id, event_type, source_id)
            existente = self._ledger.get(clave)
            if existente is not None:
                return XpGrantResult(
                    created=False,
                    amount=existente.amount,
                    balance_xp=self._balances.get(user_id, 0),
                )
            movimiento = XpLedgerEntry(
                id=uuid4(),
                user_id=user_id,
                event_type=event_type,
                source_id=source_id,
                amount=amount,
                created_at=datetime.now(UTC),
            )
            self._ledger[clave] = movimiento
            saldo = self._balances.get(user_id, 0) + amount
            self._balances[user_id] = saldo
            return XpGrantResult(created=True, amount=amount, balance_xp=saldo)

    def list_items(self, user_id: UUID) -> list[AvatarItemView]:
        with self._lock:
            propios = {
                inv.item_id: inv
                for inv in self._inventory.values()
                if inv.user_id == user_id
            }
            return [
                AvatarItemView(
                    id=item.id,
                    name=item.name,
                    category=item.category,
                    priceXp=item.price_xp,
                    imageUrl=item.image_url,
                    owned=item.id in propios,
                    equipped=propios[item.id].is_equipped
                    if item.id in propios
                    else False,
                )
                for item in self._items.values()
            ]

    def get_item(self, item_id: UUID) -> AvatarItemRecord | None:
        with self._lock:
            return self._items.get(item_id)

    def get_inventory(self, user_id: UUID, item_id: UUID) -> InventoryRecord | None:
        with self._lock:
            return self._inventory.get((user_id, item_id))

    def purchase(self, user_id: UUID, item_id: UUID) -> PurchaseResult:
        with self._lock:
            item = self._items.get(item_id)
            if item is None:
                raise DomainError(
                    "ITEM_NOT_FOUND", "No se encontró el avatar solicitado.", 404
                )
            if (user_id, item_id) in self._inventory:
                raise DomainError(
                    "ITEM_ALREADY_OWNED",
                    "Ese avatar ya está en tu inventario.",
                    409,
                )
            if item.price_xp < 0:
                raise DomainError(
                    "VALIDATION_ERROR", "El precio del avatar no es válido.", 422
                )
            saldo = self._balances.get(user_id, 0)
            if saldo < item.price_xp:
                raise DomainError(
                    "INSUFFICIENT_XP",
                    "No tienes XP suficiente para ese avatar.",
                    409,
                )
            comprado_en = datetime.now(UTC)
            inventario = InventoryRecord(
                id=uuid4(),
                user_id=user_id,
                item_id=item_id,
                is_equipped=False,
                purchased_at=comprado_en,
            )
            self._inventory[(user_id, item_id)] = inventario
            movimiento = XpLedgerEntry(
                id=uuid4(),
                user_id=user_id,
                event_type=XpEventType.AVATAR_PURCHASE,
                source_id=inventario.id,
                amount=-item.price_xp,
                created_at=comprado_en,
            )
            self._ledger[(XpEventType.AVATAR_PURCHASE, inventario.id)] = movimiento
            saldo -= item.price_xp
            self._balances[user_id] = saldo
            return PurchaseResult(
                created=True,
                inventory_id=inventario.id,
                item_id=item_id,
                price_xp=item.price_xp,
                balance_xp=saldo,
                purchased_at=comprado_en,
            )

    def equip(self, user_id: UUID, item_id: UUID) -> EquipResult:
        with self._lock:
            objetivo = self._inventory.get((user_id, item_id))
            if objetivo is not None and not objetivo.is_equipped:
                actualizados: dict[tuple[UUID, UUID], InventoryRecord] = {}
                for clave, fila in self._inventory.items():
                    if fila.user_id == user_id and fila.is_equipped:
                        actualizados[clave] = _desequipar(fila)
                self._inventory.update(actualizados)
                objetivo = _equipar(objetivo)
                self._inventory[(user_id, item_id)] = objetivo
            if objetivo is None:
                raise DomainError(
                    "AVATAR_NOT_OWNED",
                    "Ese avatar no pertenece a tu inventario.",
                    404,
                )
            return EquipResult(
                inventory_id=objetivo.id,
                item_id=item_id,
                equipped_at=datetime.now(UTC),
                balance_xp=self._balances.get(user_id, 0),
            )


def _desequipar(fila: InventoryRecord) -> InventoryRecord:
    return replace(fila, is_equipped=False)


def _equipar(fila: InventoryRecord) -> InventoryRecord:
    return replace(fila, is_equipped=True)


class SupabaseGamificacionRepository:
    """Adaptador de service role; requiere la migración 004 aplicada."""

    def __init__(self, client: Client) -> None:
        self._client = client

    def get_ledger_entry(
        self, user_id: UUID, event_type: XpEventType, source_id: UUID
    ) -> XpLedgerEntry | None:
        respuesta = (
            self._client.table("xp_ledger")
            .select("*")
            .eq("user_id", str(user_id))
            .eq("event_type", event_type.value)
            .eq("source_id", str(source_id))
            .maybe_single()
            .execute()
        )
        return self._de_ledger(respuesta.data) if respuesta is not None else None

    def list_ledger(self, user_id: UUID) -> list[XpLedgerEntry]:
        respuesta = (
            self._client.table("xp_ledger")
            .select("*")
            .eq("user_id", str(user_id))
            .execute()
        )
        return [self._de_ledger(fila) for fila in respuesta.data]

    def get_balance(self, user_id: UUID) -> int:
        respuesta = (
            self._client.table("profiles")
            .select("xp_points")
            .eq("id", str(user_id))
            .maybe_single()
            .execute()
        )
        if respuesta is None or not respuesta.data:
            return 0
        return int(respuesta.data.get("xp_points") or 0)

    def get_experience_reward(
        self, user_experience_id: UUID, user_id: UUID
    ) -> int | None:
        asignacion = (
            self._client.table("user_experiences")
            .select("experience_id")
            .eq("id", str(user_experience_id))
            .eq("user_id", str(user_id))
            .maybe_single()
            .execute()
        )
        if asignacion is None or not asignacion.data:
            return None
        experiencia = (
            self._client.table("experiences")
            .select("xp_reward")
            .eq("id", str(asignacion.data["experience_id"]))
            .maybe_single()
            .execute()
        )
        if experiencia is None or not experiencia.data:
            return None
        return int(experiencia.data["xp_reward"])

    def grant_xp(
        self, user_id: UUID, event_type: XpEventType, source_id: UUID, *, amount: int
    ) -> XpGrantResult:
        existente = self.get_ledger_entry(user_id, event_type, source_id)
        if existente is not None:
            return XpGrantResult(
                created=False,
                amount=existente.amount,
                balance_xp=self.get_balance(user_id),
            )
        fila: dict[str, object] = {
            "user_id": str(user_id),
            "event_type": event_type.value,
            "source_id": str(source_id),
            "amount": amount,
        }
        try:
            self._client.table("xp_ledger").insert(fila).execute()
        except Exception:
            ganado = self.get_ledger_entry(user_id, event_type, source_id)
            if ganado is not None:
                return XpGrantResult(
                    created=False,
                    amount=ganado.amount,
                    balance_xp=self.get_balance(user_id),
                )
            raise
        saldo = self.get_balance(user_id) + amount
        self._client.table("profiles").update({"xp_points": saldo}).eq(
            "id", str(user_id)
        ).execute()
        return XpGrantResult(created=True, amount=amount, balance_xp=saldo)

    def list_items(self, user_id: UUID) -> list[AvatarItemView]:
        catalogo = self._client.table("avatar_items").select("*").execute()
        propio = (
            self._client.table("user_avatar_inventory")
            .select("item_id,is_equipped")
            .eq("user_id", str(user_id))
            .execute()
        )
        por_item = {
            UUID(str(fila["item_id"])): bool(fila.get("is_equipped", False))
            for fila in propio.data
        }
        return [
            AvatarItemView(
                id=UUID(str(fila["id"])),
                name=str(fila["name"]),
                category=str(fila["category"]),
                priceXp=int(fila["price_xp"]),
                imageUrl=str(fila["image_url"]),
                owned=UUID(str(fila["id"])) in por_item,
                equipped=por_item.get(UUID(str(fila["id"])), False),
            )
            for fila in catalogo.data
        ]

    def get_item(self, item_id: UUID) -> AvatarItemRecord | None:
        respuesta = (
            self._client.table("avatar_items")
            .select("*")
            .eq("id", str(item_id))
            .maybe_single()
            .execute()
        )
        if respuesta is None or not respuesta.data:
            return None
        fila = respuesta.data
        return AvatarItemRecord(
            id=UUID(str(fila["id"])),
            name=str(fila["name"]),
            category=str(fila["category"]),
            price_xp=int(fila["price_xp"]),
            image_url=str(fila["image_url"]),
        )

    def get_inventory(self, user_id: UUID, item_id: UUID) -> InventoryRecord | None:
        respuesta = (
            self._client.table("user_avatar_inventory")
            .select("*")
            .eq("user_id", str(user_id))
            .eq("item_id", str(item_id))
            .maybe_single()
            .execute()
        )
        return self._de_inventario(respuesta.data) if respuesta is not None else None

    def purchase(self, user_id: UUID, item_id: UUID) -> PurchaseResult:
        item = self.get_item(item_id)
        if item is None:
            raise DomainError(
                "ITEM_NOT_FOUND", "No se encontró el avatar solicitado.", 404
            )
        if self.get_inventory(user_id, item_id) is not None:
            raise DomainError(
                "ITEM_ALREADY_OWNED", "Ese avatar ya está en tu inventario.", 409
            )
        if item.price_xp < 0:
            raise DomainError(
                "VALIDATION_ERROR", "El precio del avatar no es válido.", 422
            )
        saldo = self.get_balance(user_id)
        if saldo < item.price_xp:
            raise DomainError(
                "INSUFFICIENT_XP", "No tienes XP suficiente para ese avatar.", 409
            )
        comprado_en = datetime.now(UTC)
        inventario_id = uuid4()
        try:
            self._client.table("user_avatar_inventory").insert(
                {
                    "id": str(inventario_id),
                    "user_id": str(user_id),
                    "item_id": str(item_id),
                    "is_equipped": False,
                    "purchased_at": comprado_en.isoformat(),
                }
            ).execute()
        except Exception:
            if self.get_inventory(user_id, item_id) is not None:
                raise DomainError(
                    "ITEM_ALREADY_OWNED", "Ese avatar ya está en tu inventario.", 409
                ) from None
            raise
        self._client.table("xp_ledger").insert(
            {
                "user_id": str(user_id),
                "event_type": XpEventType.AVATAR_PURCHASE.value,
                "source_id": str(inventario_id),
                "amount": -item.price_xp,
            }
        ).execute()
        saldo -= item.price_xp
        self._client.table("profiles").update({"xp_points": saldo}).eq(
            "id", str(user_id)
        ).execute()
        return PurchaseResult(
            created=True,
            inventory_id=inventario_id,
            item_id=item_id,
            price_xp=item.price_xp,
            balance_xp=saldo,
            purchased_at=comprado_en,
        )

    def equip(self, user_id: UUID, item_id: UUID) -> EquipResult:
        objetivo = self.get_inventory(user_id, item_id)
        if objetivo is None:
            raise DomainError(
                "AVATAR_NOT_OWNED",
                "Ese avatar no pertenece a tu inventario.",
                404,
            )
        self._client.table("user_avatar_inventory").update({"is_equipped": False}).eq(
            "user_id", str(user_id)
        ).eq("is_equipped", True).execute()
        self._client.table("user_avatar_inventory").update({"is_equipped": True}).eq(
            "id", str(objetivo.id)
        ).eq("user_id", str(user_id)).execute()
        return EquipResult(
            inventory_id=objetivo.id,
            item_id=item_id,
            equipped_at=datetime.now(UTC),
            balance_xp=self.get_balance(user_id),
        )

    @staticmethod
    def _de_ledger(fila: dict[str, object]) -> XpLedgerEntry:
        return XpLedgerEntry(
            id=UUID(str(fila["id"])),
            user_id=UUID(str(fila["user_id"])),
            event_type=XpEventType(str(fila["event_type"])),
            source_id=UUID(str(fila["source_id"])),
            amount=int(fila["amount"]),
            created_at=datetime.fromisoformat(str(fila["created_at"])),
        )

    @staticmethod
    def _de_inventario(fila: dict[str, object]) -> InventoryRecord:
        return InventoryRecord(
            id=UUID(str(fila["id"])),
            user_id=UUID(str(fila["user_id"])),
            item_id=UUID(str(fila["item_id"])),
            is_equipped=bool(fila.get("is_equipped", False)),
            purchased_at=datetime.fromisoformat(str(fila["purchased_at"])),
        )
