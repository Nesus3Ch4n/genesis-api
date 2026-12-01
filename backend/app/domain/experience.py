"""Estados puros de una experiencia asignada."""

from __future__ import annotations

from enum import Enum


class ExperienceStatus(str, Enum):
    """Estados persistidos; COMPLETED es terminal para esta spec."""

    LOCKED_INTERFACE = "LOCKED_INTERFACE"
    COMPLETED = "COMPLETED"


#: Taxonomía cerrada de emociones para el registro (spec 002 + UI v0).
#: Cualquier otro valor se rechaza con 422; ampliarla requiere spec.
EXPERIENCE_EMOTIONS: frozenset = frozenset(
    {"En calma", "Tenso", "Disperso", "Motivado", "Cansado"}
)
