"""Cliente Supabase: credenciales solo desde variables de entorno.

Sin valores quemados. El rol de servicio se mantiene exclusivamente en el
backend (REQ-GN-127) y nunca se registra su valor en logs.
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from supabase import Client

_MENSAJE_CREDENCIALES_FALTANTES = (
    "SUPABASE_URL y SUPABASE_SERVICE_ROLE_KEY son obligatorias; "
    "configúralas en el entorno del backend."
)


def get_supabase_credentials() -> tuple[str, str]:
    """Lee y valida la configuración sin imprimir ni devolver secretos de más."""
    url = os.environ.get("SUPABASE_URL", "").strip()
    key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if not url or not key:
        raise RuntimeError(_MENSAJE_CREDENCIALES_FALTANTES)
    return url, key


def create_supabase_client() -> Client:
    """Construye el cliente con service role.

    La importación es local para que las pruebas que usan el repositorio fake
    no necesiten instalar ni contactar la librería de Supabase.
    """
    url, key = get_supabase_credentials()

    from supabase import create_client

    return create_client(url, key)
