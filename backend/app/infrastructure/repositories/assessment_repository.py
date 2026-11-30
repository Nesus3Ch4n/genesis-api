"""Persistencia de evaluaciones: contrato inyectable y adaptadores.

El caso de uso depende del `Protocol`, nunca de Supabase. El fake en memoria
permite ejecutar las pruebas sin red ni base de datos real.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Protocol
from uuid import UUID, uuid4

from app.application.dtos.assessment_dto import (
    VERSION_TBD,
    AssessmentHistoryDTO,
)
from app.domain.archetype import CAPACITIES

if TYPE_CHECKING:
    from supabase import Client

COLUMNAS_PUNTAJE = {cap: f"{cap}_score" for cap in CAPACITIES}


@dataclass(slots=True)
class AssessmentRecord:
    """Registro de dominio de persistencia, independiente del transporte."""

    user_id: UUID
    scores: dict[str, int]
    assigned_archetype: str
    instrument_version: str = VERSION_TBD
    engine_version: str = VERSION_TBD
    id: UUID = field(default_factory=uuid4)
    submission_id: UUID | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def to_history_dto(self) -> AssessmentHistoryDTO:
        """Serializa al contrato de respuesta sin exponer campos administrados."""
        return AssessmentHistoryDTO(
            assessment_id=self.id,
            user_id=self.user_id,
            scores=self.scores,
            assigned_archetype=self.assigned_archetype,
            instrument_version=self.instrument_version,
            engine_version=self.engine_version,
            created_at=self.created_at,
        )


class AssessmentRepository(Protocol):
    """Contrato mínimo que debe cumplir cualquier adaptador de persistencia."""

    def ensure_profile(self, user_id: UUID, email: str) -> None: ...

    def save(self, record: AssessmentRecord) -> AssessmentRecord: ...

    def list_by_user(self, user_id: UUID) -> list[AssessmentRecord]: ...

    def get_profile_archetype(self, user_id: UUID) -> str | None: ...


class InMemoryAssessmentRepository:
    """Fake en memoria: evalúa el flujo completo sin I/O externo."""

    def __init__(self) -> None:
        self._assessments: dict[UUID, list[AssessmentRecord]] = {}
        self._profile_archetypes: dict[UUID, str] = {}
        self._profiles: dict[UUID, str] = {}

    def ensure_profile(self, user_id: UUID, email: str) -> None:
        """Crea el perfil si falta (idempotente); nombre provisional = local-part."""
        if user_id not in self._profiles:
            self._profiles[user_id] = email.split("@")[0] if "@" in email else "usuario"

    def save(self, record: AssessmentRecord) -> AssessmentRecord:
        self._assessments.setdefault(record.user_id, []).append(record)
        self._profile_archetypes[record.user_id] = record.assigned_archetype
        return record

    def list_by_user(self, user_id: UUID) -> list[AssessmentRecord]:
        return list(self._assessments.get(user_id, []))

    def get_profile_archetype(self, user_id: UUID) -> str | None:
        return self._profile_archetypes.get(user_id)

    def usuarios_con_evaluacion(self) -> set[UUID]:
        """Utilidad de prueba: usuarios con al menos una evaluación guardada."""
        return set(self._assessments)


class SupabaseAssessmentRepository:
    """Adaptador real con el cliente de service role.

    TBD: REQ-GN-136 exige atomicidad entre la evaluación y el perfil; el plan
    D-04 prevé un camino transaccional con `DATABASE_URL` + `psycopg`. Esta
    implementación encadena dos llamadas y queda marcada como pendiente para
    producción. Requiere la migración 005 para las columnas
    `submission_id`, `instrument_version` y `engine_version`. No se utiliza en
    las pruebas.
    """

    def __init__(self, client: Client) -> None:
        self._client = client

    def ensure_profile(self, user_id: UUID, email: str) -> None:
        """Crea el perfil si falta (upsert idempotente por id)."""
        nombre = email.split("@")[0] if "@" in email else "usuario"
        self._client.table("profiles").upsert(
            {"id": str(user_id), "email": email, "full_name": nombre},
            on_conflict="id",
        ).execute()

    def save(self, record: AssessmentRecord) -> AssessmentRecord:
        fila: dict[str, object] = {
            "id": str(record.id),
            "user_id": str(record.user_id),
            "assigned_archetype": record.assigned_archetype,
            "instrument_version": record.instrument_version,
            "engine_version": record.engine_version,
            "created_at": record.created_at.isoformat(),
        }
        if record.submission_id is not None:
            fila["submission_id"] = str(record.submission_id)
        for cap, columna in COLUMNAS_PUNTAJE.items():
            fila[columna] = record.scores[cap]

        self._client.table("capability_assessments").insert(fila).execute()
        self._client.table("profiles").update(
            {"current_archetype": record.assigned_archetype}
        ).eq("id", str(record.user_id)).execute()
        return record

    def list_by_user(self, user_id: UUID) -> list[AssessmentRecord]:
        respuesta = (
            self._client.table("capability_assessments")
            .select("*")
            .eq("user_id", str(user_id))
            .order("created_at", desc=True)
            .execute()
        )
        return [self._de_fila(fila) for fila in respuesta.data]

    def get_profile_archetype(self, user_id: UUID) -> str | None:
        respuesta = (
            self._client.table("profiles")
            .select("current_archetype")
            .eq("id", str(user_id))
            .maybe_single()
            .execute()
        )
        if respuesta is None or not respuesta.data:
            return None
        arquetipo = respuesta.data.get("current_archetype")
        return str(arquetipo) if arquetipo is not None else None

    @staticmethod
    def _de_fila(fila: dict[str, object]) -> AssessmentRecord:
        scores = {cap: int(fila[columna]) for cap, columna in COLUMNAS_PUNTAJE.items()}
        submission = fila.get("submission_id")
        return AssessmentRecord(
            id=UUID(str(fila["id"])),
            user_id=UUID(str(fila["user_id"])),
            scores=scores,
            assigned_archetype=str(fila["assigned_archetype"]),
            instrument_version=str(fila.get("instrument_version", VERSION_TBD)),
            engine_version=str(fila.get("engine_version", VERSION_TBD)),
            submission_id=UUID(str(submission)) if submission else None,
            created_at=datetime.fromisoformat(str(fila["created_at"])),
        )
