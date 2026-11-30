"""Dominio puro Génesis: arquetipos por distancia euclidiana ponderada.

Sin I/O, sin red, sin secretos. scores en [-50, +50].
A* = argmin_k Σ w_i · (S_i - mu_k,i)^2
"""

from __future__ import annotations

CAPACITIES = (
    "presence",
    "self_worth",
    "security",
    "direction",
    "flexibility",
    "bonds",
    "purpose",
    "rest",
    "enjoyment",
)

ARCHETYPE_VECTORS: dict[str, dict[str, float]] = {
    # Vectores iniciales TBD — calibración con piloto (R6). No inventar validez clínica.
    "CONSTRUCTOR_SIN_ESTRUCTURA": {
        "presence": 0, "self_worth": 10, "security": 0, "direction": 35,
        "flexibility": -40, "bonds": 0, "purpose": -30, "rest": -10, "enjoyment": 0,
    },
    "ANALISTA_PARALIZADO": {
        "presence": -20, "self_worth": -25, "security": -10, "direction": -35,
        "flexibility": -10, "bonds": -10, "purpose": 10, "rest": -20, "enjoyment": -10,
    },
    "EJECUTOR_RIGIDO": {
        "presence": -10, "self_worth": 15, "security": 20, "direction": 35,
        "flexibility": -35, "bonds": -15, "purpose": 5, "rest": -25, "enjoyment": -20,
    },
    "SONADOR_DESCONECTADO": {
        "presence": -30, "self_worth": 0, "security": -20, "direction": -30,
        "flexibility": 15, "bonds": -25, "purpose": 30, "rest": 0, "enjoyment": 10,
    },
    "BUSCADOR_EQUILIBRADO": {
        "presence": 5, "self_worth": 5, "security": 5, "direction": 5,
        "flexibility": 5, "bonds": 5, "purpose": 10, "rest": 5, "enjoyment": 5,
    },
}


def assign_archetype(
    scores: dict[str, float],
    weights: dict[str, float] | None = None,
) -> str:
    """Asigna arquetipo. Valida rango [-50, 50]; pesos por defecto uniformes."""
    for cap in CAPACITIES:
        if cap not in scores:
            raise ValueError(f"falta capacidad: {cap}")
        s = scores[cap]
        if not isinstance(s, (int, float)) or not -50 <= s <= 50:
            raise ValueError(f"puntaje fuera de rango [-50, 50]: {cap}")
    w = weights or {cap: 1.0 for cap in CAPACITIES}
    best, best_cost = "", float("inf")
    for name, mu in ARCHETYPE_VECTORS.items():
        cost = sum(w[cap] * (scores[cap] - mu[cap]) ** 2 for cap in CAPACITIES)
        if cost < best_cost:
            best, best_cost = name, cost
    return best
