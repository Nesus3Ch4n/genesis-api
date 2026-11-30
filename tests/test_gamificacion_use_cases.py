"""Casos de uso de XP y tienda de avatares con repositorio fake en memoria."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from uuid import UUID, uuid4

import pytest
from app.application.errors import DomainError
from app.application.use_cases.award_xp import AwardXp
from app.application.use_cases.equip_item import EquipItem
from app.application.use_cases.purchase_item import PurchaseItem
from app.domain.gamificacion import STREAK_XP_BONUS, XpEventType
from app.infrastructure.repositories.gamificacion_repository import (
    AvatarItemRecord,
    InMemoryGamificacionRepository,
)

USUARIO = UUID(int=1)
EXPERIENCIA = UUID(int=10)
LOG_369 = UUID(int=11)
ITEM_A = UUID(int=20)
ITEM_B = UUID(int=21)


def item(identificador: UUID, precio: int) -> AvatarItemRecord:
    return AvatarItemRecord(
        id=identificador,
        name="Avatar de prueba",
        category="Aventura",
        price_xp=precio,
        image_url="https://ejemplo.invalid/avatar.png",
    )


def codigo(error: DomainError) -> str:
    return str(error.code)


def test_otorgar_xp_por_experiencia_suma_el_reward_del_catalogo() -> None:
    repo = InMemoryGamificacionRepository()
    repo.set_balance(USUARIO, 10)
    repo.add_experience_reward(EXPERIENCIA, USUARIO, 50)

    resultado = AwardXp(repo).for_experience(USUARIO, EXPERIENCIA)

    assert resultado.created is True
    assert resultado.amount == 50
    assert resultado.balance_xp == 60
    assert repo.get_balance(USUARIO) == 60


def test_reintentar_el_mismo_evento_no_duplica_el_xp() -> None:
    repo = InMemoryGamificacionRepository()
    repo.add_experience_reward(EXPERIENCIA, USUARIO, 50)
    caso = AwardXp(repo)

    primero = caso.for_experience(USUARIO, EXPERIENCIA)
    segundo = caso.for_experience(USUARIO, EXPERIENCIA)

    assert primero.created is True
    assert segundo.created is False
    assert repo.get_balance(USUARIO) == 50
    assert len(repo.list_ledger(USUARIO)) == 1


def test_bono_de_racha_usa_la_constante_tbd_y_es_idempotente() -> None:
    repo = InMemoryGamificacionRepository()
    caso = AwardXp(repo)

    primero = caso.for_streak_day(USUARIO, LOG_369)
    segundo = caso.for_streak_day(USUARIO, LOG_369)

    assert STREAK_XP_BONUS == 25
    assert primero.amount == STREAK_XP_BONUS
    assert segundo.created is False
    assert repo.get_balance(USUARIO) == STREAK_XP_BONUS
    assert repo.list_ledger(USUARIO)[0].event_type == XpEventType.TESLA369_DAY_COMPLETED


def test_el_monto_de_racha_no_acepta_un_valor_del_cliente() -> None:
    repo = InMemoryGamificacionRepository()

    resultado = AwardXp(repo).execute(
        USUARIO,
        XpEventType.TESLA369_DAY_COMPLETED,
        LOG_369,
        xp_reward=999999,
    )

    assert resultado.amount == STREAK_XP_BONUS


def test_un_reward_invalido_no_otorga_xp() -> None:
    repo = InMemoryGamificacionRepository()
    repo.add_experience_reward(EXPERIENCIA, USUARIO, -5)

    with pytest.raises(DomainError) as error:
        AwardXp(repo).for_experience(USUARIO, EXPERIENCIA)

    assert codigo(error.value) == "XP_POLICY_UNAVAILABLE"
    assert error.value.status_code == 503
    assert repo.get_balance(USUARIO) == 0
    assert repo.list_ledger(USUARIO) == []


def test_compra_descuenta_xp_y_crea_inventario_sin_equipar() -> None:
    repo = InMemoryGamificacionRepository()
    repo.set_balance(USUARIO, 100)
    repo.add_item(item(ITEM_A, 40))

    resultado = PurchaseItem(repo).execute(USUARIO, ITEM_A)

    assert resultado.created is True
    assert resultado.price_xp == 40
    assert resultado.balance_xp == 60
    inventario = repo.get_inventory(USUARIO, ITEM_A)
    assert inventario is not None
    assert inventario.is_equipped is False
    movimientos = repo.list_ledger(USUARIO)
    assert len(movimientos) == 1
    assert movimientos[0].amount == -40
    assert movimientos[0].event_type == XpEventType.AVATAR_PURCHASE


def test_compra_sin_saldo_no_crea_inventario_ni_movimiento() -> None:
    repo = InMemoryGamificacionRepository()
    repo.set_balance(USUARIO, 10)
    repo.add_item(item(ITEM_A, 40))

    with pytest.raises(DomainError) as error:
        PurchaseItem(repo).execute(USUARIO, ITEM_A)

    assert codigo(error.value) == "INSUFFICIENT_XP"
    assert error.value.status_code == 409
    assert repo.get_balance(USUARIO) == 10
    assert repo.get_inventory(USUARIO, ITEM_A) is None
    assert repo.list_ledger(USUARIO) == []


def test_compra_de_item_duplicado_responde_409_sin_descontar() -> None:
    repo = InMemoryGamificacionRepository()
    repo.set_balance(USUARIO, 100)
    repo.add_item(item(ITEM_A, 40))
    caso = PurchaseItem(repo)
    caso.execute(USUARIO, ITEM_A)

    with pytest.raises(DomainError) as error:
        caso.execute(USUARIO, ITEM_A)

    assert codigo(error.value) == "ITEM_ALREADY_OWNED"
    assert error.value.status_code == 409
    assert repo.get_balance(USUARIO) == 60
    assert len(repo.list_ledger(USUARIO)) == 1


def test_compras_concurrentes_del_mismo_item_solo_una_descuenta() -> None:
    repo = InMemoryGamificacionRepository()
    repo.set_balance(USUARIO, 100)
    repo.add_item(item(ITEM_A, 40))
    caso = PurchaseItem(repo)

    with ThreadPoolExecutor(max_workers=2) as pool:
        futuros = [pool.submit(caso.execute, USUARIO, ITEM_A) for _ in range(2)]
        resultados = [futuro.result() for futuro in futuros[:1]]
        errores = []
        for futuro in futuros[1:]:
            with pytest.raises(DomainError) as error:
                futuro.result()
            errores.append(error.value)

    assert len(resultados) == 1
    assert codigo(errores[0]) == "ITEM_ALREADY_OWNED"
    assert repo.get_balance(USUARIO) == 60
    assert len(repo.list_ledger(USUARIO)) == 1


def test_equipar_reemplaza_el_avatar_anterior_sin_tocar_el_saldo() -> None:
    repo = InMemoryGamificacionRepository()
    repo.set_balance(USUARIO, 200)
    repo.add_item(item(ITEM_A, 40))
    repo.add_item(item(ITEM_B, 60))
    caso_compra = PurchaseItem(repo)
    caso_compra.execute(USUARIO, ITEM_A)
    caso_compra.execute(USUARIO, ITEM_B)
    caso_equipo = EquipItem(repo)

    caso_equipo.execute(USUARIO, ITEM_A)
    resultado = caso_equipo.execute(USUARIO, ITEM_B)

    assert repo.get_inventory(USUARIO, ITEM_A).is_equipped is False
    assert repo.get_inventory(USUARIO, ITEM_B).is_equipped is True
    assert resultado.balance_xp == 100
    assert len(repo.list_ledger(USUARIO)) == 2


def test_equipar_item_no_poseido_responde_404() -> None:
    repo = InMemoryGamificacionRepository()
    repo.add_item(item(ITEM_A, 40))

    with pytest.raises(DomainError) as error:
        EquipItem(repo).execute(USUARIO, ITEM_A)

    assert codigo(error.value) == "AVATAR_NOT_OWNED"
    assert error.value.status_code == 404


def test_ledger_aisla_por_usuario_misma_fuente_otorga_a_cada_uno() -> None:
    repo = InMemoryGamificacionRepository()
    usuario_a, usuario_b = uuid4(), uuid4()
    fuente = uuid4()
    repo.add_experience_reward(fuente, usuario_a, 50)
    repo.add_experience_reward(fuente, usuario_b, 50)
    caso = AwardXp(repo)

    ra = caso.for_experience(usuario_a, fuente)
    rb = caso.for_experience(usuario_b, fuente)

    assert ra.created is True and rb.created is True
    assert repo.get_balance(usuario_a) == 50
    assert repo.get_balance(usuario_b) == 50
    assert len(repo.list_ledger(usuario_a)) == 1
    assert len(repo.list_ledger(usuario_b)) == 1
