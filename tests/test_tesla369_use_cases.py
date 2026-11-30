"""Casos de uso de la rutina 3-6-9 con repositorio fake en memoria."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from uuid import UUID

import pytest
from app.application.dtos.tesla369_dto import Tesla369EntryRequest
from app.application.errors import DomainError
from app.application.use_cases.log_369_day import Log369Day
from app.infrastructure.repositories.tesla369_repository import (
    InMemoryTesla369Repository,
)

AFIRMACION = "Afirmación de prueba."
FECHA = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)


class Reloj:
    def __init__(self) -> None:
        self.actual = FECHA

    def __call__(self) -> datetime:
        return self.actual


def solicitud(
    entry_id: int,
    *,
    period: str = "morning",
    affirmation: str = AFIRMACION,
) -> Tesla369EntryRequest:
    return Tesla369EntryRequest(
        entryId=UUID(int=entry_id),
        affirmationStatement=affirmation,
        period=period,
    )


def registrar_todo(
    use_case: Log369Day, user_id: UUID, *, desde: int = 1
) -> None:
    entry_id = desde
    for period, cantidad in (("morning", 3), ("afternoon", 6), ("night", 9)):
        for _ in range(cantidad):
            use_case.execute(user_id, solicitud(entry_id, period=period))
            entry_id += 1


def test_primera_entrada_crea_fila_y_contadores() -> None:
    repo = InMemoryTesla369Repository()
    user_id = UUID(int=1)

    vista, creada = Log369Day(repo, clock=Reloj()).execute(
        user_id, solicitud(1)
    )

    assert creada is True
    assert vista.log_date == FECHA.date()
    assert vista.affirmation_statement == AFIRMACION
    assert vista.counts.morning == 1
    assert vista.counts.afternoon == 0
    assert vista.counts.night == 0
    assert vista.limits.morning == 3
    assert vista.limits.afternoon == 6
    assert vista.limits.night == 9
    assert vista.is_completed is False
    assert vista.streak.status == "UNAVAILABLE"


def test_get_today_vacio_no_crea_registros() -> None:
    repo = InMemoryTesla369Repository()
    user_id = UUID(int=1)

    vista = Log369Day(repo, clock=Reloj()).get_today(user_id)

    assert vista.counts.morning == 0
    assert vista.counts.afternoon == 0
    assert vista.counts.night == 0
    assert vista.affirmation_statement is None
    assert repo.get_by_user_and_date(user_id, FECHA.date()) is None


def test_limite_de_cada_periodo_es_exacto() -> None:
    repo = InMemoryTesla369Repository()
    user_id = UUID(int=1)
    use_case = Log369Day(repo, clock=Reloj())
    for entry_id in range(1, 4):
        use_case.execute(user_id, solicitud(entry_id))

    with pytest.raises(DomainError) as error:
        use_case.execute(user_id, solicitud(4))

    assert str(error.value.code) == "369_PERIOD_LIMIT_REACHED"
    assert error.value.status_code == 409
    registro = repo.get_by_user_and_date(user_id, FECHA.date())
    assert registro is not None
    assert registro.morning_entries


def test_completa_solo_con_3_6_9() -> None:
    repo = InMemoryTesla369Repository()
    user_id = UUID(int=1)
    use_case = Log369Day(repo, clock=Reloj())

    registrar_todo(use_case, user_id)
    vista = use_case.get_today(user_id)

    assert vista.counts.morning == 3
    assert vista.counts.afternoon == 6
    assert vista.counts.night == 9
    assert vista.is_completed is True
    assert vista.completed_at == FECHA


def test_rutina_completada_rechaza_entradas_nuevas() -> None:
    repo = InMemoryTesla369Repository()
    user_id = UUID(int=1)
    use_case = Log369Day(repo, clock=Reloj())
    registrar_todo(use_case, user_id)

    with pytest.raises(DomainError) as error:
        use_case.execute(user_id, solicitud(19))

    assert str(error.value.code) == "369_ALREADY_COMPLETED"
    assert error.value.status_code == 409


def test_reintento_identico_no_duplica_entrada() -> None:
    repo = InMemoryTesla369Repository()
    user_id = UUID(int=1)
    use_case = Log369Day(repo, clock=Reloj())
    request = solicitud(1)

    _, primera_es_nueva = use_case.execute(user_id, request)
    vista, segunda_es_nueva = use_case.execute(user_id, request)

    assert primera_es_nueva is True
    assert segunda_es_nueva is False
    assert vista.counts.morning == 1


def test_entry_id_reutilizado_con_otro_contenido_responde_409() -> None:
    repo = InMemoryTesla369Repository()
    user_id = UUID(int=1)
    use_case = Log369Day(repo, clock=Reloj())
    use_case.execute(user_id, solicitud(1))

    with pytest.raises(DomainError) as error:
        use_case.execute(user_id, solicitud(1, period="afternoon"))

    assert str(error.value.code) == "IDEMPOTENCY_CONFLICT"
    assert error.value.status_code == 409


def test_afirmacion_del_dia_es_inmutable() -> None:
    repo = InMemoryTesla369Repository()
    user_id = UUID(int=1)
    use_case = Log369Day(repo, clock=Reloj())
    use_case.execute(user_id, solicitud(1))

    with pytest.raises(DomainError) as error:
        use_case.execute(user_id, solicitud(2, affirmation="Otra afirmación."))

    assert str(error.value.code) == "AFFIRMATION_MISMATCH"
    assert error.value.status_code == 409


def test_creacion_diaria_duplicada_responde_409() -> None:
    repo = InMemoryTesla369Repository()
    user_id = UUID(int=1)
    repo.create_day(user_id, FECHA.date(), AFIRMACION)

    with pytest.raises(DomainError) as error:
        repo.create_day(user_id, FECHA.date(), AFIRMACION)

    assert str(error.value.code) == "TESLA369_DAY_EXISTS"
    assert error.value.status_code == 409


def test_cambio_de_fecha_separa_las_entradas() -> None:
    repo = InMemoryTesla369Repository()
    user_id = UUID(int=1)
    reloj = Reloj()
    use_case = Log369Day(repo, clock=reloj)
    use_case.execute(user_id, solicitud(1))
    reloj.actual = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)

    vista, creada = use_case.execute(user_id, solicitud(2))

    assert creada is True
    assert vista.log_date == reloj.actual.date()
    assert vista.counts.morning == 1
    assert repo.get_by_user_and_date(user_id, FECHA.date()).count("morning") == 1


def test_entradas_concurrentes_no_pierden_escrituras() -> None:
    repo = InMemoryTesla369Repository()
    user_id = UUID(int=1)
    use_case = Log369Day(repo, clock=Reloj())

    with ThreadPoolExecutor(max_workers=9) as pool:
        futuros = [
            pool.submit(use_case.execute, user_id, solicitud(entry_id, period="night"))
            for entry_id in range(1, 10)
        ]
        for futuro in futuros:
            futuro.result()

    vista = use_case.get_today(user_id)
    assert vista.counts.night == 9
    assert vista.is_completed is False
