"""Persistencia de códigos de acceso y del perfil: protocolo, fake y Supabase."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from threading import RLock
from typing import TYPE_CHECKING, Protocol
from uuid import UUID

from app.application.errors import DomainError
from app.domain.gamificacion import AccessType, to_utc

if TYPE_CHECKING:
    from supabase import Client


@dataclass(slots=True)
class AccessCodeRecord:
    """Código de acceso; el valor completo nunca se registra ni se devuelve."""

    code: str
    expires_at: datetime
    redeemed_by: UUID | None = None
    redeemed_at: datetime | None = None


@dataclass(slots=True)
class ProfileAccessRecord:
    """Estado de acceso vigente en el perfil autenticado."""

    user_id: UUID
    access_type: str | None = None
    access_expires_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class RedemptionResult:
    """Resultado de una redención sin exponer el código."""

    access_type: str
    access_expires_at: datetime
    redeemed_at: datetime


class AccessRepository(Protocol):
    """Contrato mínimo para redimir y consultar el acceso."""

    def get_code(self, code: str) -> AccessCodeRecord | None: ...

    def redeem_code(
        self, code: str, user_id: UUID, *, now: datetime
    ) -> RedemptionResult: ...

    def get_profile_access(self, user_id: UUID) -> ProfileAccessRecord | None: ...

    def set_profile_access(
        self, user_id: UUID, access_type: str | None, access_expires_at: datetime | None
    ) -> ProfileAccessRecord: ...


class InMemoryAccessRepository:
    """Fake thread-safe: redención y perfil se actualizan bajo una cerradura."""

    def __init__(self) -> None:
        self._codes: dict[str, AccessCodeRecord] = {}
        self._profiles: dict[UUID, ProfileAccessRecord] = {}
        self._lock = RLock()

    def add_code(self, record: AccessCodeRecord) -> None:
        """Utilidad de prueba para cargar un código sintético."""
        with self._lock:
            self._codes[record.code] = record

    def get_code(self, code: str) -> AccessCodeRecord | None:
        with self._lock:
            return self._codes.get(code)

    def redeem_code(
        self, code: str, user_id: UUID, *, now: datetime
    ) -> RedemptionResult:
        with self._lock:
            registro = self._codes.get(code)
            if registro is None:
                raise DomainError(
                    "ACCESS_CODE_NOT_FOUND", "No se encontró el código.", 404
                )
            if to_utc(registro.expires_at) <= to_utc(now):
                raise DomainError(
                    "ACCESS_CODE_EXPIRED", "El código ya no está vigente.", 410
                )
            if registro.redeemed_by is not None or registro.redeemed_at is not None:
                raise DomainError(
                    "ACCESS_CODE_ALREADY_REDEEMED",
                    "El código ya fue redimido.",
                    409,
                )
            redimido = AccessCodeRecord(
                code=registro.code,
                expires_at=registro.expires_at,
                redeemed_by=user_id,
                redeemed_at=now,
            )
            self._codes[code] = redimido
            self._profiles[user_id] = ProfileAccessRecord(
                user_id=user_id,
                access_type=AccessType.EBOOK_CODE.value,
                access_expires_at=registro.expires_at,
            )
            return RedemptionResult(
                access_type=AccessType.EBOOK_CODE.value,
                access_expires_at=registro.expires_at,
                redeemed_at=now,
            )

    def get_profile_access(self, user_id: UUID) -> ProfileAccessRecord | None:
        with self._lock:
            return self._profiles.get(user_id)

    def set_profile_access(
        self, user_id: UUID, access_type: str | None, access_expires_at: datetime | None
    ) -> ProfileAccessRecord:
        with self._lock:
            registro = ProfileAccessRecord(
                user_id=user_id,
                access_type=access_type,
                access_expires_at=access_expires_at,
            )
            self._profiles[user_id] = registro
            return registro


class SupabaseAccessRepository:
    """Adaptador de service role: `access_codes` sin políticas públicas."""

    def __init__(self, client: Client) -> None:
        self._client = client

    def get_code(self, code: str) -> AccessCodeRecord | None:
        respuesta = (
            self._client.table("access_codes")
            .select("code,expires_at,redeemed_by,redeemed_at")
            .eq("code", code)
            .maybe_single()
            .execute()
        )
        return self._de_codigo(respuesta.data) if respuesta is not None else None

    def redeem_code(
        self, code: str, user_id: UUID, *, now: datetime
    ) -> RedemptionResult:
        registro = self.get_code(code)
        if registro is None:
            raise DomainError(
                "ACCESS_CODE_NOT_FOUND", "No se encontró el código.", 404
            )
        if registro.expires_at <= now:
            raise DomainError(
                "ACCESS_CODE_EXPIRED", "El código ya no está vigente.", 410
            )
        if registro.redeemed_by is not None or registro.redeemed_at is not None:
            raise DomainError(
                "ACCESS_CODE_ALREADY_REDEEMED", "El código ya fue redimido.", 409
            )
        try:
            respuesta = self._client.table("access_codes").update(
                {
                    "redeemed_by": str(user_id),
                    "redeemed_at": now.isoformat(),
                }
            ).eq("code", code).is_("redeemed_by", None).execute()
        except Exception:
            actual = self.get_code(code)
            if actual is not None and actual.redeemed_by is not None:
                raise DomainError(
                    "ACCESS_CODE_ALREADY_REDEEMED", "El código ya fue redimido.", 409
                ) from None
            raise
        if not respuesta.data:
            actual = self.get_code(code)
            if actual is None:
                raise DomainError(
                    "ACCESS_CODE_NOT_FOUND", "No se encontró el código.", 404
                )
            if to_utc(actual.expires_at) <= to_utc(now):
                raise DomainError(
                    "ACCESS_CODE_EXPIRED", "El código ya no está vigente.", 410
                )
            raise DomainError(
                "ACCESS_CODE_ALREADY_REDEEMED", "El código ya fue redimido.", 409
            )
        self._client.table("profiles").update(
            {
                "access_type": AccessType.EBOOK_CODE.value,
                "access_expires_at": registro.expires_at.isoformat(),
            }
        ).eq("id", str(user_id)).execute()
        return RedemptionResult(
            access_type=AccessType.EBOOK_CODE.value,
            access_expires_at=registro.expires_at,
            redeemed_at=now,
        )

    def get_profile_access(self, user_id: UUID) -> ProfileAccessRecord | None:
        respuesta = (
            self._client.table("profiles")
            .select("id,access_type,access_expires_at")
            .eq("id", str(user_id))
            .maybe_single()
            .execute()
        )
        return self._de_perfil(respuesta.data) if respuesta is not None else None

    def set_profile_access(
        self, user_id: UUID, access_type: str | None, access_expires_at: datetime | None
    ) -> ProfileAccessRecord:
        self._client.table("profiles").update(
            {
                "access_type": access_type,
                "access_expires_at": (
                    access_expires_at.isoformat() if access_expires_at is not None else None
                ),
            }
        ).eq("id", str(user_id)).execute()
        return ProfileAccessRecord(
            user_id=user_id,
            access_type=access_type,
            access_expires_at=access_expires_at,
        )

    @staticmethod
    def _de_codigo(fila: dict[str, object]) -> AccessCodeRecord:
        redimido = fila.get("redeemed_by")
        fecha_redencion = fila.get("redeemed_at")
        return AccessCodeRecord(
            code=str(fila["code"]),
            expires_at=datetime.fromisoformat(str(fila["expires_at"])),
            redeemed_by=UUID(str(redimido)) if redimido else None,
            redeemed_at=(
                datetime.fromisoformat(str(fecha_redencion))
                if fecha_redencion is not None
                else None
            ),
        )

    @staticmethod
    def _de_perfil(fila: dict[str, object]) -> ProfileAccessRecord:
        tipo = fila.get("access_type")
        vencimiento = fila.get("access_expires_at")
        return ProfileAccessRecord(
            user_id=UUID(str(fila["id"])),
            access_type=str(tipo) if tipo is not None else None,
            access_expires_at=(
                datetime.fromisoformat(str(vencimiento))
                if vencimiento is not None
                else None
            ),
        )
