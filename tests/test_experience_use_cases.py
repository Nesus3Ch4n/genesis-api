"""Casos de uso de asignación y finalización con repositorio fake."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

import pytest
from app.application.dtos.experience_dto import CompleteExperienceRequest
from app.application.errors import DomainError
from app.application.use_cases.assign_experience import AssignExperience
from app.application.use_cases.complete_experience import CompleteExperience
from app.infrastructure.repositories.experience_repository import (
    ExperienceRecord,
    InMemoryExperienceRepository,
)
from app.infrastructure.repositories.gamificacion_repository import (
    InMemoryGamificacionRepository,
)

ARQUETIPO = "EJECUTOR_RIGIDO"
OTRO_ARQUETIPO = "ANALISTA_PARALIZADO"


def experiencia(
    identificador: UUID,
    *,
    arquetipo: str = ARQUETIPO,
    activa: bool = True,
    creada: datetime | None = None,
) -> ExperienceRecord:
    return ExperienceRecord(
        id=identificador,
        title="Experiencia de prueba",
        description="Contenido de prueba no clínico.",
        target_archetype=arquetipo,
        target_capability="direction",
        is_active=activa,
        created_at=creada or datetime(2026, 11, 30, 10, 0, tzinfo=UTC),
    )


def repositorio_con_catalogo() -> InMemoryExperienceRepository:
    repo = InMemoryExperienceRepository()
    repo.set_profile_archetype(UUID(int=1), ARQUETIPO)
    repo.add_experience(experiencia(UUID(int=10)))
    return repo


def solicitud(
    *, submission_id: UUID | None = None, rating: int = 4, journal: str | None = None
) -> CompleteExperienceRequest:
    return CompleteExperienceRequest(
        submissionId=submission_id or UUID(int=99),
        reflectionRating=rating,
        journalEntry=journal,
    )


def codigo(error: DomainError) -> str:
    return str(error.code)


def test_asignacion_selecciona_solo_experiencia_activa_del_arquetipo() -> None:
    repo = repositorio_con_catalogo()
    repo.add_experience(experiencia(UUID(int=11), activa=False))
    repo.add_experience(experiencia(UUID(int=12), arquetipo=OTRO_ARQUETIPO))
    user_id = UUID(int=1)

    resultado = AssignExperience(repo).execute(user_id)

    assert resultado.experience_id == UUID(int=10)
    assert resultado.status == "LOCKED_INTERFACE"
    assert resultado.target_archetype == ARQUETIPO


def test_asignacion_usa_orden_determinista_creado_y_id() -> None:
    repo = repositorio_con_catalogo()
    repo.add_experience(experiencia(UUID(int=13)))
    user_id = UUID(int=1)

    resultado = AssignExperience(repo).execute(user_id)

    assert resultado.experience_id == UUID(int=10)


def test_asignacion_sin_arquetipo_responde_409_sin_crear_fila() -> None:
    repo = InMemoryExperienceRepository()
    user_id = UUID(int=1)

    with pytest.raises(DomainError) as error:
        AssignExperience(repo).execute(user_id)

    assert codigo(error.value) == "ARCHETYPE_REQUIRED"
    assert error.value.status_code == 409
    assert repo.get_active(user_id) is None


def test_asignacion_sin_catalogo_responde_503_sin_crear_fila() -> None:
    repo = InMemoryExperienceRepository()
    user_id = UUID(int=1)
    repo.set_profile_archetype(user_id, ARQUETIPO)

    with pytest.raises(DomainError) as error:
        AssignExperience(repo).execute(user_id)

    assert codigo(error.value) == "EXPERIENCE_CATALOG_UNAVAILABLE"
    assert error.value.status_code == 503
    assert repo.get_active(user_id) is None


def test_asignacion_con_experiencia_activa_responde_409() -> None:
    repo = repositorio_con_catalogo()
    user_id = UUID(int=1)
    AssignExperience(repo).execute(user_id)

    with pytest.raises(DomainError) as error:
        AssignExperience(repo).execute(user_id)

    assert codigo(error.value) == "EXPERIENCE_ALREADY_ACTIVE"
    assert error.value.status_code == 409
    assert repo.get_active(user_id) is not None


def test_finalizacion_valida_completa_y_consulta_ultima() -> None:
    repo = repositorio_con_catalogo()
    user_id = UUID(int=1)
    asignada = AssignExperience(repo).execute(user_id)

    resultado = CompleteExperience(repo).execute(
        user_id, asignada.id, solicitud(journal="Reflexión de prueba.")
    )

    assert resultado.status == "COMPLETED"
    assert resultado.journal_entry == "Reflexión de prueba."
    assert resultado.reflection_rating == 4
    assert resultado.completed_at is not None
    assert repo.get_active(user_id) is None
    assert repo.get_latest(user_id) is not None


def test_finalizacion_permite_journal_opcional() -> None:
    repo = repositorio_con_catalogo()
    user_id = UUID(int=1)
    asignada = AssignExperience(repo).execute(user_id)

    resultado = CompleteExperience(repo).execute(user_id, asignada.id, solicitud())

    assert resultado.status == "COMPLETED"
    assert resultado.journal_entry is None


def test_no_permite_completar_dos_veces_con_otro_submission_id() -> None:
    repo = repositorio_con_catalogo()
    user_id = UUID(int=1)
    asignada = AssignExperience(repo).execute(user_id)
    use_case = CompleteExperience(repo)
    use_case.execute(user_id, asignada.id, solicitud())

    with pytest.raises(DomainError) as error:
        use_case.execute(user_id, asignada.id, solicitud(submission_id=UUID(int=100)))

    assert codigo(error.value) == "EXPERIENCE_ALREADY_COMPLETED"
    assert error.value.status_code == 409


def test_reintento_identico_es_idempotente() -> None:
    repo = repositorio_con_catalogo()
    user_id = UUID(int=1)
    asignada = AssignExperience(repo).execute(user_id)
    use_case = CompleteExperience(repo)
    request = solicitud(journal="Mismo contenido.")

    primero = use_case.execute(user_id, asignada.id, request)
    segundo = use_case.execute(user_id, asignada.id, request)

    assert primero.id == segundo.id
    assert primero.completed_at == segundo.completed_at


def test_reutilizar_submission_con_otro_contenido_responde_409() -> None:
    repo = repositorio_con_catalogo()
    user_id = UUID(int=1)
    asignada = AssignExperience(repo).execute(user_id)
    use_case = CompleteExperience(repo)
    use_case.execute(user_id, asignada.id, solicitud(rating=4))

    with pytest.raises(DomainError) as error:
        use_case.execute(user_id, asignada.id, solicitud(rating=5))

    assert codigo(error.value) == "IDEMPOTENCY_CONFLICT"
    assert error.value.status_code == 409


def test_experiencia_ajena_no_se_revela() -> None:
    repo = repositorio_con_catalogo()
    dueno = UUID(int=1)
    otra_persona = UUID(int=2)
    asignada = AssignExperience(repo).execute(dueno)

    with pytest.raises(DomainError) as error:
        CompleteExperience(repo).execute(otra_persona, asignada.id, solicitud())

    assert codigo(error.value) == "EXPERIENCE_NOT_FOUND"
    assert error.value.status_code == 404


def test_emocion_no_aprobada_se_rechaza_sin_persistir() -> None:
    repo = repositorio_con_catalogo()
    user_id = UUID(int=1)
    asignada = AssignExperience(repo).execute(user_id)
    request = CompleteExperienceRequest(
        submissionId=UUID(int=99),
        reflectionRating=4,
        selectedEmotion="tristeza",
    )

    with pytest.raises(DomainError) as error:
        CompleteExperience(repo).execute(user_id, asignada.id, request)

    assert codigo(error.value) == "EMOTION_NOT_ALLOWED"
    assert error.value.status_code == 422
    assert repo.get_latest(user_id).status == "LOCKED_INTERFACE"


def test_emocion_de_taxonomia_cerrada_se_acepta() -> None:
    from app.application.dtos.experience_dto import CompleteExperienceRequest as CER

    repo = repositorio_con_catalogo()
    user_id = UUID(int=1)
    asignada = AssignExperience(repo).execute(user_id)
    request = CER(
        submissionId=UUID(int=99),
        reflectionRating=4,
        journalEntry="Reflexion de prueba.",
        selectedEmotion="En calma",
    )

    resultado = CompleteExperience(repo).execute(user_id, asignada.id, request)

    assert resultado.reflection_rating == 4
    assert resultado.selected_emotion == "En calma"


def test_completar_otorga_xp_al_usuario() -> None:
    from app.application.dtos.experience_dto import CompleteExperienceRequest as CER2

    repo = repositorio_con_catalogo()
    gami = InMemoryGamificacionRepository()
    user_id = UUID(int=7)
    repo.set_profile_archetype(user_id, ARQUETIPO)
    asignada = AssignExperience(repo).execute(user_id)
    ux_id = repo.list_by_user(user_id)[0].id
    assert ux_id == asignada.id
    gami.add_experience_reward(ux_id, user_id, 50)
    caso = CompleteExperience(repo, gami)

    caso.execute(
        user_id,
        asignada.id,
        CER2(submissionId=UUID(int=98), reflectionRating=5),
    )

    assert gami.get_balance(user_id) == 50
    assert len(gami.list_ledger(user_id)) == 1
