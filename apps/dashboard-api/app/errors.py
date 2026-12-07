from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


def _payload(code: str, message: str, retryable: bool = False) -> dict[str, Any]:
    return {"error": {"code": code, "message": message, "retryable": retryable}}


def register_exception_handlers(app: FastAPI) -> None:
    """Safe error foundation. No stack traces, no internals leaked to clients."""

    @app.exception_handler(StarletteHTTPException)
    async def _http_exception(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        # 4xx detail is safe to surface; never leak internals for 5xx.
        message = exc.detail if isinstance(exc.detail, str) and exc.status_code < 500 else "Request failed"
        if exc.status_code >= 500:
            message = "Internal server error"
        code = "http_error" if exc.status_code < 500 else "internal_error"
        return JSONResponse(status_code=exc.status_code, content=_payload(code, message))

    @app.exception_handler(RequestValidationError)
    async def _validation_exception(_: Request, _exc: RequestValidationError) -> JSONResponse:
        # Do not echo raw internals; provide a generic safe message.
        return JSONResponse(status_code=422, content=_payload("validation_error", "Invalid request payload"))

    @app.exception_handler(Exception)
    async def _unhandled_exception(_: Request, _exc: Exception) -> JSONResponse:
        # Fail closed; no detail/stack to client; safe generic 500.
        return JSONResponse(status_code=500, content=_payload("internal_error", "Internal server error"))
