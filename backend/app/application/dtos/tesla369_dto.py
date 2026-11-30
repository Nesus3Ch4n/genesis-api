"""DTOs de la rutina diaria Tesla 3-6-9 (spec 002)."""

from __future__ import annotations

from datetime import date, datetime
from uuid import UUID

from app.domain.tesla_369 import PERIOD_LIMITS, RoutinePeriod
from pydantic import BaseModel, ConfigDict, Field, field_validator


class Tesla369EntryRequest(BaseModel):
    """Una entrada idempotente; la fecha siempre deriva del servidor."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    entry_id: UUID = Field(alias="entryId")
    affirmation_statement: str = Field(alias="affirmationStatement")
    period: RoutinePeriod

    @field_validator("affirmation_statement")
    @classmethod
    def afirmacion_no_vacia(cls, value: str) -> str:
        """Rechaza texto vacío sin inventar una longitud máxima pendiente."""
        if not value.strip():
            raise ValueError("La afirmación no puede estar vacía.")
        return value


class Tesla369EntryView(BaseModel):
    """Entrada almacenada en uno de los arrays JSONB."""

    model_config = ConfigDict(populate_by_name=True)

    entry_id: UUID = Field(alias="entryId")
    recorded_at: datetime = Field(alias="recordedAt")


class Tesla369Counts(BaseModel):
    morning: int
    afternoon: int
    night: int


class Tesla369Limits(BaseModel):
    morning: int = PERIOD_LIMITS["morning"]
    afternoon: int = PERIOD_LIMITS["afternoon"]
    night: int = PERIOD_LIMITS["night"]


class Tesla369Streak(BaseModel):
    """La política de racha no está aprobada; no se presenta un valor vigente."""

    status: str = "UNAVAILABLE"
    days: int | None = None
    policy_version: str | None = Field(default=None, alias="policyVersion")


class Tesla369Entries(BaseModel):
    morning: list[Tesla369EntryView] = Field(default_factory=list)
    afternoon: list[Tesla369EntryView] = Field(default_factory=list)
    night: list[Tesla369EntryView] = Field(default_factory=list)


class Tesla369View(BaseModel):
    """Estado del día servido por la API."""

    model_config = ConfigDict(populate_by_name=True)

    log_date: date = Field(alias="logDate")
    affirmation_statement: str | None = Field(alias="affirmationStatement")
    counts: Tesla369Counts
    limits: Tesla369Limits = Field(default_factory=Tesla369Limits)
    entries: Tesla369Entries = Field(default_factory=Tesla369Entries)
    is_completed: bool = Field(alias="isCompleted")
    completed_at: datetime | None = Field(default=None, alias="completedAt")
    streak: Tesla369Streak = Field(default_factory=Tesla369Streak)
