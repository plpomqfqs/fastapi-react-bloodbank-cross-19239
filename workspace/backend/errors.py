"""Typed API errors with stable machine readable codes.

Staff facing clients render the human message, while automated clients key
off the code. Every refusal raised by the catalog service therefore carries
both, and the exception handler renders one consistent envelope:
{"detail": {"code": ..., "message": ...}} with the matching HTTP status.
"""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class ApiError(Exception):
    """An error that maps directly onto an HTTP response."""

    def __init__(self, status_code: int, code: str, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message

    def payload(self) -> dict:
        return {"detail": {"code": self.code, "message": self.message}}


def unit_not_found(unit_id: str) -> ApiError:
    return ApiError(404, "UNIT_NOT_FOUND", "Unknown blood unit " + unit_id)


def ward_not_found(ward_id: str) -> ApiError:
    return ApiError(404, "WARD_NOT_FOUND", "Unknown ward " + ward_id)


def invalid_filter(field: str, value: str, allowed: tuple) -> ApiError:
    return ApiError(
        422,
        "INVALID_FILTER",
        "Filter " + field + " does not accept " + repr(value)
        + "; allowed values are " + ", ".join(allowed),
    )


def register_error_handlers(app: FastAPI) -> None:
    """Attach the ApiError renderer to an application instance."""

    @app.exception_handler(ApiError)
    async def handle_api_error(request: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=exc.payload())
