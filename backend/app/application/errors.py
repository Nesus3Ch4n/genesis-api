"""Errores de aplicación con contrato estable y mensajes sin datos personales."""

from __future__ import annotations


class DomainError(Exception):
    """Error de dominio o dependencia que la API puede traducir sin filtrar PII."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int,
        *,
        retryable: bool = False,
        details: list[dict[str, str]] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.retryable = retryable
        self.details = details or []
