"""Persistencia de la rutina 3-6-9 con unicidad diaria e idempotencia."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime
from threading import RLock
from typing import TYPE_CHECKING, Protocol
from uuid import UUID, uuid4

from app.application.dtos.tesla369_dto import (
    Tesla369Entries,
    Tesla369EntryView,
    Tesla369View,
)
from app.application.errors import DomainError
from app.domain.tesla_369 import PERIOD_LIMITS, RoutinePeriod, is_day_completed

if TYPE_CHECKING:
    from supabase import Client


@dataclass(slots=True)
class TeslaEntryRecord:
    """Entrada almacenada en un array JSONB del período."""

    entry_id: UUID
    recorded_at: datetime

    def to_view(self) -> Tesla369EntryView:
        return Tesla369EntryView(entryId=self.entry_id, recordedAt=self.recorded_at)

    def to_payload(self) -> dict[str, str]:
        return {
            "entryId": str(self.entry_id),
            "recordedAt": self.recorded_at.isoformat(),
        }


@dataclass(slots=True)
class Tesla369Record:
    """Fila diaria propia de la rutina."""

    id: UUID
    user_id: UUID
    affirmation_statement: str
    log_date: date
    morning_entries: list[TeslaEntryRecord] = field(default_factory=list)
    afternoon_entries: list[TeslaEntryRecord] = field(default_factory=list)
    night_entries: list[TeslaEntryRecord] = field(default_factory=list)
    is_completed: bool = False
    completed_at: datetime | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def entries(self, period: RoutinePeriod) -> list[TeslaEntryRecord]:
        if period == "morning":
            return self.morning_entries
        if period == "afternoon":
            return self.afternoon_entries
        return self.night_entries

    def count(self, period: RoutinePeriod) -> int:
        return len(self.entries(period))

    def counts(self) -> dict[str, int]:
        return {period: self.count(period) for period in PERIOD_LIMITS}

    def to_view(self) -> Tesla369View:
        return Tesla369View(
            logDate=self.log_date,
            affirmationStatement=self.affirmation_statement,
            counts=self.counts(),
            entries=Tesla369Entries(
                morning=[entry.to_view() for entry in self.morning_entries],
                afternoon=[entry.to_view() for entry in self.afternoon_entries],
                night=[entry.to_view() for entry in self.night_entries],
            ),
            isCompleted=self.is_completed,
            completedAt=self.completed_at,
        )

    def arrays_payload(self) -> dict[str, list[dict[str, str]]]:
        return {
            "morning_entries": [entry.to_payload() for entry in self.morning_entries],
            "afternoon_entries": [
                entry.to_payload() for entry in self.afternoon_entries
            ],
            "night_entries": [entry.to_payload() for entry in self.night_entries],
        }


@dataclass(frozen=True, slots=True)
class TeslaEntryWriteResult:
    """Resultado de una escritura, con flags para los códigos HTTP 201/200."""

    record: Tesla369Record
    entry_created: bool
    day_created: bool


class Tesla369Repository(Protocol):
    """Contrato mínimo del repositorio diario de la rutina."""

    def get_by_user_and_date(
        self, user_id: UUID, log_date: date
    ) -> Tesla369Record | None: ...

    def create_day(
        self, user_id: UUID, log_date: date, affirmation_statement: str
    ) -> Tesla369Record: ...

    def append_entry(
        self,
        user_id: UUID,
        log_date: date,
        *,
        entry_id: UUID,
        period: RoutinePeriod,
        affirmation_statement: str,
        recorded_at: datetime,
    ) -> TeslaEntryWriteResult: ...


def _aplicar_entrada(
    record: Tesla369Record,
    *,
    entry_id: UUID,
    period: RoutinePeriod,
    affirmation_statement: str,
    recorded_at: datetime,
) -> tuple[Tesla369Record, bool]:
    """Aplica la regla pura de idempotencia, afirmación y límites."""
    for periodo_actual in PERIOD_LIMITS:
        if any(entry.entry_id == entry_id for entry in record.entries(periodo_actual)):
            if (
                periodo_actual == period
                and record.affirmation_statement == affirmation_statement
            ):
                return record, False
            raise DomainError(
                "IDEMPOTENCY_CONFLICT",
                "El identificador de entrada ya se usó con otro contenido.",
                409,
            )

    if record.is_completed:
        raise DomainError(
            "369_ALREADY_COMPLETED",
            "La rutina de hoy ya está completada.",
            409,
        )
    if record.affirmation_statement != affirmation_statement:
        raise DomainError(
            "AFFIRMATION_MISMATCH",
            "La afirmación de hoy ya está definida.",
            409,
        )
    if record.count(period) >= PERIOD_LIMITS[period]:
        raise DomainError(
            "369_PERIOD_LIMIT_REACHED",
            "El período ya alcanzó su límite.",
            409,
        )

    entrada = TeslaEntryRecord(entry_id=entry_id, recorded_at=recorded_at)
    cambios: dict[str, object] = {}
    if period == "morning":
        cambios["morning_entries"] = [*record.morning_entries, entrada]
    elif period == "afternoon":
        cambios["afternoon_entries"] = [*record.afternoon_entries, entrada]
    else:
        cambios["night_entries"] = [*record.night_entries, entrada]

    actualizado = replace(record, **cambios)
    completa = is_day_completed(actualizado.counts())
    actualizado = replace(
        actualizado,
        is_completed=completa,
        completed_at=recorded_at if completa else None,
    )
    return actualizado, True


class InMemoryTesla369Repository:
    """Fake thread-safe; serializa las escrituras del mismo usuario y fecha."""

    def __init__(self) -> None:
        self._days: dict[tuple[UUID, date], Tesla369Record] = {}
        self._lock = RLock()

    def get_by_user_and_date(
        self, user_id: UUID, log_date: date
    ) -> Tesla369Record | None:
        with self._lock:
            return self._days.get((user_id, log_date))

    def create_day(
        self, user_id: UUID, log_date: date, affirmation_statement: str
    ) -> Tesla369Record:
        with self._lock:
            clave = (user_id, log_date)
            if clave in self._days:
                raise DomainError(
                    "TESLA369_DAY_EXISTS",
                    "Ya existe un registro para este usuario y fecha.",
                    409,
                )
            record = Tesla369Record(
                id=uuid4(),
                user_id=user_id,
                affirmation_statement=affirmation_statement,
                log_date=log_date,
            )
            self._days[clave] = record
            return record

    def append_entry(
        self,
        user_id: UUID,
        log_date: date,
        *,
        entry_id: UUID,
        period: RoutinePeriod,
        affirmation_statement: str,
        recorded_at: datetime,
    ) -> TeslaEntryWriteResult:
        with self._lock:
            clave = (user_id, log_date)
            actual = self._days.get(clave)
            dia_creado = actual is None
            if actual is None:
                actual = Tesla369Record(
                    id=uuid4(),
                    user_id=user_id,
                    affirmation_statement=affirmation_statement,
                    log_date=log_date,
                )
            actualizado, entrada_creada = _aplicar_entrada(
                actual,
                entry_id=entry_id,
                period=period,
                affirmation_statement=affirmation_statement,
                recorded_at=recorded_at,
            )
            self._days[clave] = actualizado
            return TeslaEntryWriteResult(
                record=actualizado,
                entry_created=entrada_creada,
                day_created=dia_creado,
            )


class SupabaseTesla369Repository:
    """Adaptador Supabase con actualización optimista de los arrays JSONB.

    Requiere `completed_at` de la migración 005. Ante una colisión de escritura,
    reintenta la operación completa; nunca escribe una fecha recibida del cliente.
    """

    def __init__(self, client: Client) -> None:
        self._client = client

    def get_by_user_and_date(
        self, user_id: UUID, log_date: date
    ) -> Tesla369Record | None:
        respuesta = (
            self._client.table("tesla_369_logs")
            .select("*")
            .eq("user_id", str(user_id))
            .eq("log_date", log_date.isoformat())
            .maybe_single()
            .execute()
        )
        return self._de_fila(respuesta.data) if respuesta is not None else None

    def create_day(
        self, user_id: UUID, log_date: date, affirmation_statement: str
    ) -> Tesla369Record:
        fila: dict[str, object] = {
            "user_id": str(user_id),
            "affirmation_statement": affirmation_statement,
            "morning_entries": [],
            "afternoon_entries": [],
            "night_entries": [],
            "is_completed": False,
            "log_date": log_date.isoformat(),
        }
        try:
            respuesta = (
                self._client.table("tesla_369_logs").insert(fila).execute()
            )
        except Exception:
            if self.get_by_user_and_date(user_id, log_date) is not None:
                raise DomainError(
                    "TESLA369_DAY_EXISTS",
                    "Ya existe un registro para este usuario y fecha.",
                    409,
                ) from None
            raise
        return self._de_fila(respuesta.data[0])

    def append_entry(
        self,
        user_id: UUID,
        log_date: date,
        *,
        entry_id: UUID,
        period: RoutinePeriod,
        affirmation_statement: str,
        recorded_at: datetime,
    ) -> TeslaEntryWriteResult:
        for _intento in range(5):
            actual = self.get_by_user_and_date(user_id, log_date)
            if actual is None:
                nuevo = Tesla369Record(
                    id=uuid4(),
                    user_id=user_id,
                    affirmation_statement=affirmation_statement,
                    log_date=log_date,
                )
                actualizado, entrada_creada = _aplicar_entrada(
                    nuevo,
                    entry_id=entry_id,
                    period=period,
                    affirmation_statement=affirmation_statement,
                    recorded_at=recorded_at,
                )
                fila: dict[str, object] = {
                    "id": str(actualizado.id),
                    "user_id": str(user_id),
                    "affirmation_statement": actualizado.affirmation_statement,
                    "log_date": log_date.isoformat(),
                    **actualizado.arrays_payload(),
                    "is_completed": actualizado.is_completed,
                    "completed_at": (
                        actualizado.completed_at.isoformat()
                        if actualizado.completed_at
                        else None
                    ),
                }
                try:
                    respuesta = (
                        self._client.table("tesla_369_logs").insert(fila).execute()
                    )
                except Exception:
                    if self.get_by_user_and_date(user_id, log_date) is not None:
                        continue
                    raise
                return TeslaEntryWriteResult(
                    record=self._de_fila(respuesta.data[0]),
                    entry_created=entrada_creada,
                    day_created=True,
                )

            actualizado, entrada_creada = _aplicar_entrada(
                actual,
                entry_id=entry_id,
                period=period,
                affirmation_statement=affirmation_statement,
                recorded_at=recorded_at,
            )
            if not entrada_creada:
                return TeslaEntryWriteResult(
                    record=actualizado,
                    entry_created=False,
                    day_created=False,
                )
            cambios: dict[str, object] = {
                **actualizado.arrays_payload(),
                "is_completed": actualizado.is_completed,
                "completed_at": (
                    actualizado.completed_at.isoformat()
                    if actualizado.completed_at
                    else None
                ),
            }
            respuesta = (
                self._client.table("tesla_369_logs")
                .update(cambios)
                .eq("id", str(actual.id))
                .eq("user_id", str(user_id))
                .eq("morning_entries", actual.arrays_payload()["morning_entries"])
                .eq("afternoon_entries", actual.arrays_payload()["afternoon_entries"])
                .eq("night_entries", actual.arrays_payload()["night_entries"])
                .execute()
            )
            if respuesta.data:
                return TeslaEntryWriteResult(
                    record=self._de_fila(respuesta.data[0]),
                    entry_created=True,
                    day_created=False,
                )

        raise DomainError(
            "DEPENDENCY_UNAVAILABLE",
            "No se pudo registrar la entrada. Inténtalo de nuevo.",
            503,
            retryable=True,
        )

    @staticmethod
    def _de_fila(fila: dict[str, object]) -> Tesla369Record:
        completed = fila.get("completed_at")
        return Tesla369Record(
            id=UUID(str(fila["id"])),
            user_id=UUID(str(fila["user_id"])),
            affirmation_statement=str(fila["affirmation_statement"]),
            log_date=date.fromisoformat(str(fila["log_date"])),
            morning_entries=SupabaseTesla369Repository._de_entradas(
                fila.get("morning_entries", [])
            ),
            afternoon_entries=SupabaseTesla369Repository._de_entradas(
                fila.get("afternoon_entries", [])
            ),
            night_entries=SupabaseTesla369Repository._de_entradas(
                fila.get("night_entries", [])
            ),
            is_completed=bool(fila.get("is_completed", False)),
            completed_at=(
                datetime.fromisoformat(str(completed)) if completed is not None else None
            ),
            created_at=datetime.fromisoformat(str(fila["created_at"])),
        )

    @staticmethod
    def _de_entradas(valor: object) -> list[TeslaEntryRecord]:
        if not isinstance(valor, list):
            return []
        entradas: list[TeslaEntryRecord] = []
        for item in valor:
            if not isinstance(item, dict):
                continue
            entry_id = item.get("entryId", item.get("entry_id"))
            recorded_at = item.get("recordedAt", item.get("recorded_at"))
            if entry_id is None or recorded_at is None:
                continue
            entradas.append(
                TeslaEntryRecord(
                    entry_id=UUID(str(entry_id)),
                    recorded_at=datetime.fromisoformat(str(recorded_at)),
                )
            )
        return entradas
