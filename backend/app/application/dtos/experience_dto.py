"""DTOs de experiencias asignadas y de finalización (spec 002)."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from app.domain.experience import ExperienceStatus
from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator


class ExperienceView(BaseModel):
    """Vista propia de una experiencia, sin identificadores de otras personas."""

    model_config = ConfigDict(populate_by_name=True)

    id: UUID
    experience_id: UUID = Field(alias="experienceId")
    title: str
    description: str
    target_archetype: str = Field(alias="targetArchetype")
    target_capability: str = Field(alias="targetCapability")
    status: ExperienceStatus
    selected_emotion: str | None = Field(default=None, alias="selectedEmotion")
    journal_entry: str | None = Field(default=None, alias="journalEntry")
    reflection_rating: int | None = Field(default=None, alias="reflectionRating")
    created_at: datetime = Field(alias="createdAt")
    completed_at: datetime | None = Field(default=None, alias="completedAt")


class CompleteExperienceRequest(BaseModel):
    """Cuerpo de finalización.

    La tarea directa permite `journalEntry` opcional. El rating es estrictamente
    entero y quedan prohibidos los campos administrados por el servidor.
    """

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    submission_id: UUID = Field(alias="submissionId")
    journal_entry: str | None = Field(default=None, alias="journalEntry")
    reflection_rating: StrictInt = Field(ge=1, le=5, alias="reflectionRating")
    selected_emotion: str | None = Field(default=None, alias="selectedEmotion")

    @field_validator("journal_entry")
    @classmethod
    def journal_presente_no_blanco(cls, value: str | None) -> str | None:
        """Opcional según la tarea, pero no admite texto vacío si se envía."""
        if value is not None and not value.strip():
            raise ValueError("El journaling no puede estar en blanco.")
        return value
