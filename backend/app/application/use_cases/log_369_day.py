"""Caso de uso: registrar y consultar la rutina diaria Tesla 3-6-9."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from uuid import UUID

from app.application.dtos.tesla369_dto import (
    Tesla369Counts,
    Tesla369Entries,
    Tesla369EntryRequest,
    Tesla369View,
)
from app.infrastructure.repositories.tesla369_repository import Tesla369Repository

# TBD-GN2-06: UTC es un valor provisional hasta aprobar la zona horaria de la
# aplicación. El reloj es inyectable para cambiar la política sin tocar la API.
ZONA_HORARIA_TBD = UTC


def _ahora_utc() -> datetime:
    return datetime.now(ZONA_HORARIA_TBD)


class Log369Day:
    """Deriva la fecha en el servidor y delega la escritura transaccional."""

    def __init__(
        self,
        repository: Tesla369Repository,
        clock: Callable[[], datetime] = _ahora_utc,
    ) -> None:
        self._repository = repository
        self._clock = clock

    def execute(
        self, user_id: UUID, request: Tesla369EntryRequest
    ) -> tuple[Tesla369View, bool]:
        ahora = self._clock()
        fecha = ahora.date()
        resultado = self._repository.append_entry(
            user_id,
            fecha,
            entry_id=request.entry_id,
            period=request.period,
            affirmation_statement=request.affirmation_statement,
            recorded_at=ahora,
        )
        return resultado.record.to_view(), resultado.entry_created

    def get_today(self, user_id: UUID) -> Tesla369View:
        fecha = self._clock().date()
        actual = self._repository.get_by_user_and_date(user_id, fecha)
        if actual is not None:
            return actual.to_view()
        return Tesla369View(
            logDate=fecha,
            affirmationStatement=None,
            counts=Tesla369Counts(morning=0, afternoon=0, night=0),
            entries=Tesla369Entries(),
            isCompleted=False,
        )
