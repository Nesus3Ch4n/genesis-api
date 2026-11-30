"""Reglas puras de XP y de acceso (spec 003, sin I/O ni datos personales)."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import Enum


class XpEventType(str, Enum):
    """Tipos de movimiento permitidos en `xp_ledger`."""

    EXPERIENCE_COMPLETED = "EXPERIENCE_COMPLETED"
    TESLA369_DAY_COMPLETED = "TESLA369_DAY_COMPLETED"
    AVATAR_PURCHASE = "AVATAR_PURCHASE"


class AccessType(str, Enum):
    """Tipos de acceso reconocidos por la validación centralizada."""

    EBOOK_CODE = "EBOOK_CODE"
    SUBSCRIPTION = "SUBSCRIPTION"


# TBD calibración: valor provisional entregado por la tarea Parte C. Requiere
# aprobación de producto (TBD-GN3-02) antes de producción; no se presenta como
# política aprobada en la respuesta de la API.
STREAK_XP_BONUS = 25


def validate_amount(amount: object) -> int:
    """Rechaza booleanos, fracciones, negativos, `NaN` e infinitos."""
    if isinstance(amount, bool) or not isinstance(amount, int) or amount < 0:
        raise ValueError("Monto de XP inválido.")
    return amount


def grant_amount(event_type: XpEventType, reward: int | None = None) -> int:
    """Deriva el monto del otorgamiento; nunca acepta un monto del cliente."""
    if event_type == XpEventType.EXPERIENCE_COMPLETED:
        if reward is None:
            raise ValueError("Falta el xp_reward del catálogo.")
        return validate_amount(reward)
    if event_type == XpEventType.TESLA369_DAY_COMPLETED:
        return STREAK_XP_BONUS
    raise ValueError("El evento no otorga XP.")


def _en_utc(value: datetime) -> datetime:
    """Normaliza fechas naivas a UTC para comparar sin ambigüedad."""
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def is_access_active(
    access_type: str | AccessType | None,
    access_expires_at: datetime | None,
    now: datetime,
) -> bool:
    """Un código Ebook exige vigencia; la suscripción vence solo si hay fecha."""
    try:
        tipo = AccessType(access_type)
    except ValueError:
        return False
    if access_expires_at is not None and _en_utc(access_expires_at) <= _en_utc(now):
        return False
    if tipo is AccessType.EBOOK_CODE:
        return access_expires_at is not None
    return True


def inactive_reason(
    access_type: str | AccessType | None,
    access_expires_at: datetime | None,
    now: datetime,
) -> str:
    """Razón en español y sin datos personales para un acceso inactivo."""
    try:
        tipo = AccessType(access_type)
    except ValueError:
        return "Tu acceso no está activo."
    if access_expires_at is not None and _en_utc(access_expires_at) <= _en_utc(now):
        return "Tu acceso venció. Consulta la fecha de vencimiento."
    if tipo is AccessType.EBOOK_CODE:
        return "Tu código Ebook no tiene una vigencia registrada."
    return "Tu acceso no está activo."
