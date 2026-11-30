"""Persistencia de experiencias: protocolo inyectable, fake y adaptador Supabase."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from threading import RLock
from typing import TYPE_CHECKING, Protocol
from uuid import UUID, uuid4

from app.application.dtos.experience_dto import ExperienceView
from app.application.errors import DomainError
from app.domain.experience import ExperienceStatus

if TYPE_CHECKING:
    from supabase import Client


@dataclass(slots=True)
class ExperienceRecord:
    """Fila del catálogo público de experiencias."""

    id: UUID
    title: str
    description: str
    target_archetype: str
    target_capability: str
    is_active: bool = True
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(slots=True)
class UserExperienceRecord:
    """Asignación y resultado personal de una experiencia."""

    id: UUID
    user_id: UUID
    experience_id: UUID
    status: ExperienceStatus = ExperienceStatus.LOCKED_INTERFACE
    selected_emotion: str | None = None
    journal_entry: str | None = None
    reflection_rating: int | None = None
    completion_submission_id: UUID | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    completed_at: datetime | None = None

    def to_view(self, experience: ExperienceRecord) -> ExperienceView:
        """Serializa solamente la vista propia permitida por el contrato."""
        return ExperienceView(
            id=self.id,
            experienceId=self.experience_id,
            title=experience.title,
            description=experience.description,
            targetArchetype=experience.target_archetype,
            targetCapability=experience.target_capability,
            status=self.status,
            selectedEmotion=self.selected_emotion,
            journalEntry=self.journal_entry,
            reflectionRating=self.reflection_rating,
            createdAt=self.created_at,
            completedAt=self.completed_at,
        )


class ExperienceRepository(Protocol):
    """Contrato mínimo del repositorio para los casos de uso de experiencias."""

    def get_profile_archetype(self, user_id: UUID) -> str | None: ...

    def list_active_catalog(self, archetype: str) -> list[ExperienceRecord]: ...

    def get_catalog_experience(self, experience_id: UUID) -> ExperienceRecord | None: ...

    def get_active(self, user_id: UUID) -> UserExperienceRecord | None: ...

    def get_latest(self, user_id: UUID) -> UserExperienceRecord | None: ...

    def get_by_id(
        self, user_experience_id: UUID, user_id: UUID
    ) -> UserExperienceRecord | None: ...

    def create_assignment(
        self, user_id: UUID, experience_id: UUID
    ) -> UserExperienceRecord: ...

    def complete_if_locked(
        self,
        user_experience_id: UUID,
        user_id: UUID,
        *,
        submission_id: UUID,
        journal_entry: str | None,
        reflection_rating: int,
        selected_emotion: str | None,
        completed_at: datetime,
    ) -> UserExperienceRecord | None: ...


class InMemoryExperienceRepository:
    """Fake thread-safe para probar el flujo sin red ni base de datos."""

    def __init__(self) -> None:
        self._catalog: dict[UUID, ExperienceRecord] = {}
        self._assignments: dict[UUID, UserExperienceRecord] = {}
        self._profile_archetypes: dict[UUID, str] = {}
        self._lock = RLock()

    def set_profile_archetype(self, user_id: UUID, archetype: str) -> None:
        """Utilidad de prueba para preparar el perfil sin auth ni DB real."""
        with self._lock:
            self._profile_archetypes[user_id] = archetype

    def add_experience(self, record: ExperienceRecord) -> None:
        """Utilidad de prueba para cargar catálogo sintético."""
        with self._lock:
            self._catalog[record.id] = record

    def get_profile_archetype(self, user_id: UUID) -> str | None:
        with self._lock:
            return self._profile_archetypes.get(user_id)

    def list_active_catalog(self, archetype: str) -> list[ExperienceRecord]:
        with self._lock:
            return [
                record
                for record in self._catalog.values()
                if record.is_active and record.target_archetype == archetype
            ]

    def get_catalog_experience(self, experience_id: UUID) -> ExperienceRecord | None:
        with self._lock:
            return self._catalog.get(experience_id)

    def get_active(self, user_id: UUID) -> UserExperienceRecord | None:
        with self._lock:
            activas = [
                record
                for record in self._assignments.values()
                if record.user_id == user_id
                and record.status == ExperienceStatus.LOCKED_INTERFACE
            ]
            return max(activas, key=lambda item: (item.created_at, item.id), default=None)

    def get_latest(self, user_id: UUID) -> UserExperienceRecord | None:
        with self._lock:
            propias = [
                record for record in self._assignments.values() if record.user_id == user_id
            ]
            return max(propias, key=lambda item: (item.created_at, item.id), default=None)

    def get_by_id(
        self, user_experience_id: UUID, user_id: UUID
    ) -> UserExperienceRecord | None:
        with self._lock:
            record = self._assignments.get(user_experience_id)
            if record is None or record.user_id != user_id:
                return None
            return record

    def create_assignment(
        self, user_id: UUID, experience_id: UUID
    ) -> UserExperienceRecord:
        with self._lock:
            if self.get_active(user_id) is not None:
                raise DomainError(
                    "EXPERIENCE_ALREADY_ACTIVE",
                    "Ya existe una experiencia activa.",
                    409,
                )
            if experience_id not in self._catalog:
                raise DomainError(
                    "EXPERIENCE_CATALOG_UNAVAILABLE",
                    "El catálogo de experiencias no está disponible.",
                    503,
                    retryable=True,
                )
            record = UserExperienceRecord(
                id=uuid4(),
                user_id=user_id,
                experience_id=experience_id,
            )
            self._assignments[record.id] = record
            return record

    def complete_if_locked(
        self,
        user_experience_id: UUID,
        user_id: UUID,
        *,
        submission_id: UUID,
        journal_entry: str | None,
        reflection_rating: int,
        selected_emotion: str | None,
        completed_at: datetime,
    ) -> UserExperienceRecord | None:
        with self._lock:
            record = self._assignments.get(user_experience_id)
            if (
                record is None
                or record.user_id != user_id
                or record.status != ExperienceStatus.LOCKED_INTERFACE
                or record.completion_submission_id is not None
            ):
                return None
            actualizado = replace(
                record,
                status=ExperienceStatus.COMPLETED,
                selected_emotion=selected_emotion,
                journal_entry=journal_entry,
                reflection_rating=reflection_rating,
                completion_submission_id=submission_id,
                completed_at=completed_at,
            )
            self._assignments[user_experience_id] = actualizado
            return actualizado


class SupabaseExperienceRepository:
    """Adaptador de service role.

    Requiere la migración de endurecimiento 005 para `completion_submission_id`
    y el índice único parcial de experiencias activas. Las pruebas usan el fake.
    """

    def __init__(self, client: Client) -> None:
        self._client = client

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
        value = respuesta.data.get("current_archetype")
        return str(value) if value is not None else None

    def list_active_catalog(self, archetype: str) -> list[ExperienceRecord]:
        respuesta = (
            self._client.table("experiences")
            .select("*")
            .eq("target_archetype", archetype)
            .eq("is_active", True)
            .order("created_at", desc=False)
            .order("id", desc=False)
            .execute()
        )
        return [self._de_catalogo(fila) for fila in respuesta.data]

    def get_catalog_experience(self, experience_id: UUID) -> ExperienceRecord | None:
        respuesta = (
            self._client.table("experiences")
            .select("*")
            .eq("id", str(experience_id))
            .maybe_single()
            .execute()
        )
        return self._de_catalogo(respuesta.data) if respuesta is not None else None

    def get_active(self, user_id: UUID) -> UserExperienceRecord | None:
        respuesta = (
            self._client.table("user_experiences")
            .select("*")
            .eq("user_id", str(user_id))
            .eq("status", ExperienceStatus.LOCKED_INTERFACE.value)
            .order("created_at", desc=True)
            .limit(1)
            .maybe_single()
            .execute()
        )
        return self._de_asignacion(respuesta.data) if respuesta is not None else None

    def get_latest(self, user_id: UUID) -> UserExperienceRecord | None:
        respuesta = (
            self._client.table("user_experiences")
            .select("*")
            .eq("user_id", str(user_id))
            .order("created_at", desc=True)
            .order("id", desc=True)
            .limit(1)
            .maybe_single()
            .execute()
        )
        return self._de_asignacion(respuesta.data) if respuesta is not None else None

    def get_by_id(
        self, user_experience_id: UUID, user_id: UUID
    ) -> UserExperienceRecord | None:
        respuesta = (
            self._client.table("user_experiences")
            .select("*")
            .eq("id", str(user_experience_id))
            .eq("user_id", str(user_id))
            .maybe_single()
            .execute()
        )
        return self._de_asignacion(respuesta.data) if respuesta is not None else None

    def create_assignment(
        self, user_id: UUID, experience_id: UUID
    ) -> UserExperienceRecord:
        fila: dict[str, object] = {
            "user_id": str(user_id),
            "experience_id": str(experience_id),
            "status": ExperienceStatus.LOCKED_INTERFACE.value,
        }
        try:
            respuesta = (
                self._client.table("user_experiences").insert(fila).execute()
            )
        except Exception:
            if self.get_active(user_id) is not None:
                raise DomainError(
                    "EXPERIENCE_ALREADY_ACTIVE",
                    "Ya existe una experiencia activa.",
                    409,
                ) from None
            raise
        return self._de_asignacion(respuesta.data[0])

    def complete_if_locked(
        self,
        user_experience_id: UUID,
        user_id: UUID,
        *,
        submission_id: UUID,
        journal_entry: str | None,
        reflection_rating: int,
        selected_emotion: str | None,
        completed_at: datetime,
    ) -> UserExperienceRecord | None:
        fila: dict[str, object] = {
            "status": ExperienceStatus.COMPLETED.value,
            "selected_emotion": selected_emotion,
            "journal_entry": journal_entry,
            "reflection_rating": reflection_rating,
            "completion_submission_id": str(submission_id),
            "completed_at": completed_at.isoformat(),
        }
        respuesta = (
            self._client.table("user_experiences")
            .update(fila)
            .eq("id", str(user_experience_id))
            .eq("user_id", str(user_id))
            .eq("status", ExperienceStatus.LOCKED_INTERFACE.value)
            .execute()
        )
        if not respuesta.data:
            return None
        return self._de_asignacion(respuesta.data[0])

    @staticmethod
    def _de_catalogo(fila: dict[str, object]) -> ExperienceRecord:
        return ExperienceRecord(
            id=UUID(str(fila["id"])),
            title=str(fila["title"]),
            description=str(fila["description"]),
            target_archetype=str(fila["target_archetype"]),
            target_capability=str(fila["target_capability"]),
            is_active=bool(fila.get("is_active", True)),
            created_at=datetime.fromisoformat(str(fila["created_at"])),
        )

    @staticmethod
    def _de_asignacion(fila: dict[str, object]) -> UserExperienceRecord:
        submission = fila.get("completion_submission_id")
        completed = fila.get("completed_at")
        rating = fila.get("reflection_rating")
        return UserExperienceRecord(
            id=UUID(str(fila["id"])),
            user_id=UUID(str(fila["user_id"])),
            experience_id=UUID(str(fila["experience_id"])),
            status=ExperienceStatus(str(fila["status"])),
            selected_emotion=(
                str(fila["selected_emotion"])
                if fila.get("selected_emotion") is not None
                else None
            ),
            journal_entry=(
                str(fila["journal_entry"]) if fila.get("journal_entry") is not None else None
            ),
            reflection_rating=int(rating) if rating is not None else None,
            completion_submission_id=UUID(str(submission)) if submission else None,
            created_at=datetime.fromisoformat(str(fila["created_at"])),
            completed_at=(
                datetime.fromisoformat(str(completed)) if completed is not None else None
            ),
        )
