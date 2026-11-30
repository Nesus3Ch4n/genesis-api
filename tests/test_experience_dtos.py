"""Validación de DTOs de experiencias, sin red ni base de datos."""

from __future__ import annotations

from uuid import uuid4

import pytest
from app.application.dtos.experience_dto import CompleteExperienceRequest
from pydantic import ValidationError


def payload_valido() -> dict[str, object]:
    return {
        "submissionId": str(uuid4()),
        "reflectionRating": 3,
    }


@pytest.mark.parametrize("rating", [1, 3, 5])
def test_rating_acepta_enteros_en_rango(rating: int) -> None:
    request = CompleteExperienceRequest(**{**payload_valido(), "reflectionRating": rating})

    assert request.reflection_rating == rating


@pytest.mark.parametrize(
    "rating",
    [0, 6, True, False, 3.0, "3", float("nan"), float("inf")],
)
def test_rating_rechaza_valores_no_enteros_o_fuera_de_rango(rating: object) -> None:
    with pytest.raises(ValidationError):
        CompleteExperienceRequest(**{**payload_valido(), "reflectionRating": rating})


def test_journal_entry_es_opcional_segun_alcance_directo() -> None:
    sin_journal = CompleteExperienceRequest(**payload_valido())
    con_journal_nulo = CompleteExperienceRequest(
        **{**payload_valido(), "journalEntry": None}
    )

    assert sin_journal.journal_entry is None
    assert con_journal_nulo.journal_entry is None


@pytest.mark.parametrize("journal", ["", "   "])
def test_journal_entry_presente_no_puede_estar_en_blanco(journal: str) -> None:
    with pytest.raises(ValidationError):
        CompleteExperienceRequest(**{**payload_valido(), "journalEntry": journal})


def test_dto_rechaza_campos_administrados_por_el_servidor() -> None:
    with pytest.raises(ValidationError):
        CompleteExperienceRequest(
            **{
                **payload_valido(),
                "userId": str(uuid4()),
                "status": "COMPLETED",
                "completedAt": "2026-11-30T12:00:00Z",
            }
        )


def test_dto_exige_submission_id_uuid_valido() -> None:
    with pytest.raises(ValidationError):
        CompleteExperienceRequest(
            **{**payload_valido(), "submissionId": "no-es-un-uuid"}
        )
