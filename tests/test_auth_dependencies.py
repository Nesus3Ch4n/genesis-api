"""Verificación del Bearer con clientes simulados, sin red real."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Annotated
from uuid import UUID

import pytest
from app.api.dependencies import (
    SupabaseTokenVerifier,
    get_current_user_id,
    get_token_verifier,
)
from app.api.errors import install_error_handlers
from app.application.errors import DomainError
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

USER_ID = UUID(int=7)
TOKEN_SECRETO = "token-de-prueba-no-real"


class AuthFalso:
    def __init__(self, resultado: object | None = None, error: Exception | None = None):
        self.resultado = resultado
        self.error = error
        self.token_recibido: str | None = None

    def get_user(self, token: str) -> object:
        self.token_recibido = token
        if self.error is not None:
            raise self.error
        return self.resultado


def test_verificador_acepta_id_uuid_y_pasa_el_token_a_auth() -> None:
    auth = AuthFalso(SimpleNamespace(user=SimpleNamespace(id=str(USER_ID))))
    verifier = SupabaseTokenVerifier(lambda: SimpleNamespace(auth=auth))

    assert verifier(TOKEN_SECRETO) == USER_ID
    assert auth.token_recibido == TOKEN_SECRETO


def test_verificador_rechaza_token_manipulado_sin_eco_del_valor() -> None:
    auth = AuthFalso(error=RuntimeError(f"firma inválida para {TOKEN_SECRETO}"))
    verifier = SupabaseTokenVerifier(lambda: SimpleNamespace(auth=auth))

    with pytest.raises(DomainError) as error:
        verifier(TOKEN_SECRETO)

    assert error.value.code == "AUTH_INVALID"
    assert error.value.status_code == 401
    assert TOKEN_SECRETO not in str(error.value)


@pytest.mark.parametrize("raw_id", ["", None, "no-es-un-uuid"])
def test_verificador_rechaza_identificador_invalido(raw_id: object) -> None:
    auth = AuthFalso(SimpleNamespace(user=SimpleNamespace(id=raw_id)))
    verifier = SupabaseTokenVerifier(lambda: SimpleNamespace(auth=auth))

    with pytest.raises(DomainError) as error:
        verifier(TOKEN_SECRETO)

    assert error.value.code == "AUTH_INVALID"


def test_endpoint_acepta_bearer_valido_con_verificador_inyectado() -> None:
    app = FastAPI()
    install_error_handlers(app)
    auth = AuthFalso(SimpleNamespace(user=SimpleNamespace(id=str(USER_ID))))

    def verifier_falso() -> SupabaseTokenVerifier:
        return SupabaseTokenVerifier(lambda: SimpleNamespace(auth=auth))

    app.dependency_overrides[get_token_verifier] = verifier_falso

    @app.get("/quien-soy")
    def quien_soy(
        user_id: Annotated[UUID, Depends(get_current_user_id)],
    ) -> dict[str, str]:
        return {"userId": str(user_id)}

    respuesta = TestClient(app).get(
        "/quien-soy", headers={"Authorization": f"Bearer {TOKEN_SECRETO}"}
    )

    assert respuesta.status_code == 200
    assert respuesta.json() == {"userId": str(USER_ID)}
    assert TOKEN_SECRETO not in respuesta.text
