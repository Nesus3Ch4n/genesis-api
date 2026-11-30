"""Estados puros de una experiencia asignada."""

from __future__ import annotations

from enum import Enum


class ExperienceStatus(str, Enum):
    """Estados persistidos; COMPLETED es terminal para esta spec."""

    LOCKED_INTERFACE = "LOCKED_INTERFACE"
    COMPLETED = "COMPLETED"
