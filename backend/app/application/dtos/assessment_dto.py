"""DTOs de la evaluación de capacidades (Parte A, spec 001-auth-arquetipo)."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from app.domain.archetype import CAPACITIES
from pydantic import BaseModel, ConfigDict, Field

RANGO_MINIMO = -50
RANGO_MAXIMO = 50
VERSION_TBD = "TBD"


class AssessmentScores(BaseModel):
    """Nueve puntajes enteros en [-50, 50].

    `strict=True` rechaza booleanos, decimales y cadenas; `extra="forbid"`
    rechaza capacidades sobrantes. Las nueve capacidades son obligatorias.
    """

    model_config = ConfigDict(extra="forbid", strict=True)

    presence: int = Field(ge=RANGO_MINIMO, le=RANGO_MAXIMO)
    self_worth: int = Field(ge=RANGO_MINIMO, le=RANGO_MAXIMO)
    security: int = Field(ge=RANGO_MINIMO, le=RANGO_MAXIMO)
    direction: int = Field(ge=RANGO_MINIMO, le=RANGO_MAXIMO)
    flexibility: int = Field(ge=RANGO_MINIMO, le=RANGO_MAXIMO)
    bonds: int = Field(ge=RANGO_MINIMO, le=RANGO_MAXIMO)
    purpose: int = Field(ge=RANGO_MINIMO, le=RANGO_MAXIMO)
    rest: int = Field(ge=RANGO_MINIMO, le=RANGO_MAXIMO)
    enjoyment: int = Field(ge=RANGO_MINIMO, le=RANGO_MAXIMO)

    def to_domain_dict(self) -> dict[str, int]:
        """Entrega los puntajes en el orden canónico del dominio."""
        return {cap: getattr(self, cap) for cap in CAPACITIES}


class AssessmentCreateRequest(BaseModel):
    """Cuerpo de `POST /assessments`.

    TBD: `user_id` debe derivarse del JWT validado (REQ-GN-125) en vez del
    cuerpo: el router lo sobrescribe con el id del token antes de ejecutar.
    Se conserva el campo para compatibilidad del contrato.
    cuerpo. En Parte A se recibe explícitamente porque el módulo de autenticación
    aún no existe en este repositorio; la capa API es el único punto de entrada.
    TBD: la idempotencia por `submission_id` (REQ-GN-137/138) no se implementa en
    esta parte; el campo se conserva para el contrato y la persistencia.
    """

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    user_id: UUID = Field(alias="userId")
    scores: AssessmentScores
    submission_id: UUID | None = Field(default=None, alias="submissionId")
    instrument_version: str = Field(default=VERSION_TBD, alias="instrumentVersion")


class AssessmentResultDTO(BaseModel):
    """Respuesta de `POST /assessments` (lenguaje de autoconocimiento)."""

    model_config = ConfigDict(populate_by_name=True)

    assessment_id: UUID = Field(alias="assessmentId")
    archetype: str
    instrument_version: str = Field(default=VERSION_TBD, alias="instrumentVersion")
    engine_version: str = Field(default=VERSION_TBD, alias="engineVersion")
    created_at: datetime = Field(alias="createdAt")


class AssessmentHistoryDTO(BaseModel):
    """Elemento del historial propio devuelto por `GET /assessments/me`."""

    model_config = ConfigDict(populate_by_name=True)

    assessment_id: UUID = Field(alias="assessmentId")
    user_id: UUID = Field(alias="userId")
    scores: AssessmentScores
    assigned_archetype: str = Field(alias="assignedArchetype")
    instrument_version: str = Field(default=VERSION_TBD, alias="instrumentVersion")
    engine_version: str = Field(default=VERSION_TBD, alias="engineVersion")
    created_at: datetime = Field(alias="createdAt")
