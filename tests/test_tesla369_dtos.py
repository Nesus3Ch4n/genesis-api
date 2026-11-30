"""Validación de DTOs de la rutina 3-6-9."""

from __future__ import annotations

from uuid import uuid4

import pytest
from app.application.dtos.tesla369_dto import Tesla369EntryRequest
from pydantic import ValidationError


def payload_valido() -> dict[str, object]:
    return {
        "entryId": str(uuid4()),
        "affirmationStatement": "Afirmación de prueba.",
        "period": "morning",
    }


@pytest.mark.parametrize("period", ["morning", "afternoon", "night"])
def test_periodo_acepta_los_tres_valores(period: str) -> None:
    request = Tesla369EntryRequest(**{**payload_valido(), "period": period})

    assert request.period == period


@pytest.mark.parametrize("period", ["madrugada", "MORNING", "", None])
def test_periodo_rechaza_valores_invalidos(period: object) -> None:
    with pytest.raises(ValidationError):
        Tesla369EntryRequest(**{**payload_valido(), "period": period})


@pytest.mark.parametrize("afirmacion", ["", "   ", None])
def test_afirmacion_rechaza_texto_vacio(afirmacion: object) -> None:
    with pytest.raises(ValidationError):
        Tesla369EntryRequest(
            **{**payload_valido(), "affirmationStatement": afirmacion}
        )


def test_dto_no_acepta_fecha_del_cliente() -> None:
    with pytest.raises(ValidationError):
        Tesla369EntryRequest(
            **{**payload_valido(), "logDate": "2026-11-30"}
        )
