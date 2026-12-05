"""Exception handlers that render the standard error body (API spec 0.5.2)."""
from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core import errors
from app.core.errors import AppError, FieldError
from app.core.middleware import CORRELATION_HEADER, correlation_id_of, new_correlation_id


def _cid(request: Request) -> str:
    return correlation_id_of(dict(request.scope)) or new_correlation_id()


def _response(request: Request, status: int, body: dict[str, Any], cid: str) -> JSONResponse:
    return JSONResponse(status_code=status, content=body, headers={CORRELATION_HEADER: cid})


async def app_error_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, AppError)
    cid = _cid(request)
    body = errors.error_body(exc.error_code, exc.message, cid, exc.field_errors)
    return _response(request, exc.status_code, body, cid)


async def validation_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    cid = _cid(request)
    fields: list[FieldError] = []
    for err in exc.errors():
        loc = [str(p) for p in err.get("loc", ()) if p not in ("body", "query", "path", "header", "cookie")]
        # input values are deliberately not echoed back
        code, msg = str(err.get("type", "invalid")), str(err.get("msg", ""))
        fields.append(FieldError(field=".".join(loc), code=code, message=msg))
    body = errors.error_body(errors.VALIDATION_FAILED, "request validation failed", cid, fields)
    return _response(request, 400, body, cid)


async def http_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, StarletteHTTPException)
    cid = _cid(request)
    if exc.status_code == 404:
        body = errors.error_body(errors.NOT_FOUND, "resource not found", cid)
    else:
        body = errors.error_body(errors.HTTP_ERROR, "request could not be processed", cid)
    return _response(request, exc.status_code, body, cid)


async def unhandled_handler(request: Request, exc: Exception) -> JSONResponse:
    cid = _cid(request)
    return _response(request, 500, errors.error_body(errors.INTERNAL_ERROR, "internal server error", cid), cid)


def install(app: FastAPI) -> None:
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(RequestValidationError, validation_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(Exception, unhandled_handler)
