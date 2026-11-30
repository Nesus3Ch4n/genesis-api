"""Reglas puras de la rutina Tesla 3-6-9."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal

RoutinePeriod = Literal["morning", "afternoon", "night"]

PERIOD_LIMITS: dict[RoutinePeriod, int] = {
    "morning": 3,
    "afternoon": 6,
    "night": 9,
}


def is_day_completed(counts: Mapping[str, int]) -> bool:
    """La compleción exige exactamente 3, 6 y 9 entradas."""
    return all(counts.get(period) == limit for period, limit in PERIOD_LIMITS.items())
