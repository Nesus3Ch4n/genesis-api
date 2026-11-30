"""Tests del motor de arquetipos (dominio puro, sin I/O)."""

import pytest

from app.domain.archetype import ARCHETYPE_VECTORS, CAPACITIES, assign_archetype


def test_asigna_vector_exacto_con_pesos_uniformes():
    mu = ARCHETYPE_VECTORS["EJECUTOR_RIGIDO"]
    assert assign_archetype(dict(mu)) == "EJECUTOR_RIGIDO"


def test_rechaza_fuera_de_rango():
    bad = {cap: 0.0 for cap in CAPACITIES}
    bad["presence"] = 51
    with pytest.raises(ValueError):
        assign_archetype(bad)


def test_rechaza_capacidad_faltante():
    with pytest.raises(ValueError):
        assign_archetype({"presence": 0.0})


def test_pesos_influyen_en_asignacion():
    scores = dict(ARCHETYPE_VECTORS["SONADOR_DESCONECTADO"])
    scores["direction"] = 35  # tira hacia ejecutor
    w = {cap: 1.0 for cap in CAPACITIES}
    w["direction"] = 10.0
    assert assign_archetype(scores, w) == "EJECUTOR_RIGIDO"
