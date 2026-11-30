"""Contrato de errores de la API (spec 001, REQ-GN-185/186/193).

Las respuestas de error no incluyen valores de entrada, stack traces, SQL,
secretos ni datos personales. Los mensajes son genéricos y en español.
"""

from __future__ import annotations

from uuid import uuid4

from app.application.errors import DomainError
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

_MENSAJE_VALIDACION = "Revisa los campos señalados."
_MENSAJE_INTERNO = "No se pudo completar la operación. Inténtalo de nuevo."


def _motivo_espanol(tipo: str) -> str:
    """Convierte el tipo de error a un mensaje seguro, sin repetir el valor."""
    if tipo == "missing":
        return "Campo obligatorio."
    if tipo == "extra_forbidden":
        return "Campo no permitido."
    if tipo in {"int_parsing", "int_type"}:
        return "Debe ser un número entero."
    if tipo in {"string_type", "string_too_short"}:
        return "Debe ser texto válido."
    if tipo in {"uuid_parsing", "uuid_type"}:
        return "Identificador inválido."
    if tipo in {
        "greater_than",
        "greater_than_equal",
        "less_than",
        "less_than_equal",
    }:
        return "Valor fuera del rango permitido."
    return "Valor inválido."


def _detalles_validacion(exc: RequestValidationError) -> list[dict[str, str]]:
    """Expone solo rutas de campo y motivos; nunca `input` ni `ctx`."""
    detalles: list[dict[str, str]] = []
    for error in exc.errors():
        partes = [str(p) for p in error.get("loc", ()) if p != "body"]
        campo = ".".join(partes) or "body"
        tipo = str(error.get("type", "invalid"))
        detalles.append({"field": campo, "reason": _motivo_espanol(tipo)})
    return detalles


def error_payload(
    code: str,
    message: str,
    *,
    retryable: bool = False,
    details: list[dict[str, str]] | None = None,
) -> dict[str, object]:
    """Construye el sobre común de error con un correlationId no personal."""
    return {
        "error": {
            "code": code,
            "message": message,
            "correlationId": f"req_{uuid4().hex}",
            "retryable": retryable,
            "details": details or [],
        }
    }


def install_error_handlers(app: FastAPI) -> None:
    """Registra handlers de validación y error interno sin filtrar detalles."""

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content=error_payload(
                "VALIDATION_ERROR",
                _MENSAJE_VALIDACION,
                details=_detalles_validacion(exc),
            ),
        )

    @app.exception_handler(DomainError)
    async def domain_exception_handler(
        _request: Request, exc: DomainError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=error_payload(
                exc.code,
                exc.message,
                retryable=exc.retryable,
                details=exc.details,
            ),
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        _request: Request, _exc: Exception
    ) -> JSONResponse:
        return JSONResponse(
            status_code=500,
            content=error_payload("INTERNAL_ERROR", _MENSAJE_INTERNO),
        )
