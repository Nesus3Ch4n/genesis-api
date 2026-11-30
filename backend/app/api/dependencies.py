"""Dependencias de identidad; el usuario siempre deriva de un Bearer validado."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Any, Protocol
from uuid import UUID

from app.application.errors import DomainError
from app.infrastructure.supabase_client import create_supabase_client
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer


class TokenVerifier(Protocol):
    """Verificador sustituible para pruebas o el adaptador de Supabase Auth."""

    def __call__(self, token: str) -> UUID: ...


class SupabaseTokenVerifier:
    """Valida el access token contra Supabase Auth sin registrar su valor."""

    def __init__(
        self, client_factory: Callable[[], Any] = create_supabase_client
    ) -> None:
        self._client_factory = client_factory

    def __call__(self, token: str) -> UUID:
        try:
            client = self._client_factory()
            respuesta = client.auth.get_user(token)
        except Exception:  # noqa: BLE001 - frontera externa de Auth sin PII
            raise DomainError(
                "AUTH_INVALID",
                "No se pudo validar la sesión.",
                401,
            ) from None
        user = getattr(respuesta, "user", None)
        raw_id = getattr(user, "id", None)
        if not raw_id:
            raise DomainError(
                "AUTH_INVALID",
                "No se pudo validar la sesión.",
                401,
            )
        try:
            return UUID(str(raw_id))
        except ValueError:
            raise DomainError(
                "AUTH_INVALID",
                "No se pudo validar la sesión.",
                401,
            ) from None


_bearer = HTTPBearer(auto_error=False)


def get_token_verifier() -> TokenVerifier:
    """Adaptador real por defecto; las pruebas sustituyen la dependencia."""
    return SupabaseTokenVerifier()


def get_current_user_id(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    verifier: Annotated[TokenVerifier, Depends(get_token_verifier)],
) -> UUID:
    """Rechaza ausencia de token y deriva el identificador del JWT validado."""
    if credentials is None:
        raise DomainError(
            "AUTH_REQUIRED",
            "Debes iniciar sesión para continuar.",
            401,
        )
    return verifier(credentials.credentials)
