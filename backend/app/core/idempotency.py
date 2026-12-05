"""Idempotency-Key handling for money/approval APIs (ADR-0157 section 1, API spec Core v1.26 section 0.5.3, DDL 19).

Rules implemented:
* the normalized query string (parameters sorted, percent-decoded) is part of the compared request: the same key with
  another query is a different request -> 409 (ADR-0163 section 2, QA-D-014). It is folded into ``request_hash``;
  the DDL 19 unique constraint stays ``(user, key, method, path)`` so the conflict is detected, not bypassed;
* a replay returns the stored response and does NOT re-evaluate permissions: the permission was checked when the
  request first ran; a permission revoked within the next 48 h can still replay that stored response (accepted
  risk, ADR-0163 section 2);
* header ``Idempotency-Key`` is required (missing/blank/over 128 chars -> 400 VALIDATION_FAILED);
* record scope is ``(app_user_id, key, http_method, request_path)`` (DDL 19 unique constraint);
* same key + same body -> the first stored response is returned unchanged; same key + different body, or a duplicate
  while the first request is still running (``response_status IS NULL``) -> 409 IDEMPOTENCY_CONFLICT;
* only 2xx responses and ``409 CLOSED_PERIOD`` are stored. Every other response (4xx, 5xx, exceptions) leaves no row, so
  the client may fix the request and resend it with the same key;
* ``request_hash`` = SHA-256 of the canonical JSON body (sorted keys, no whitespace, UTF-8); with a non-empty query the
  hash input is ``body + b"?" + normalized query`` (an empty query leaves the body-only hash unchanged);
* a row is valid until ``expires_at`` (created + 48 h). A row that never completed (process crash) is therefore invalid
  after 48 h as well (assumption recorded in RESULT-WO-006); ``sweep`` deletes expired rows (ADR-0019 exception).

The record is written in its own short transactions on the engine, separate from the request's business transaction, so
an in-flight row is visible to a concurrent duplicate. ``INSERT ... ON CONFLICT`` decides the race in the database.

Use ``IdempotentRoute`` as the ``route_class`` of the router that holds the money/approval endpoints.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any
from urllib.parse import parse_qsl, urlencode
from uuid import UUID

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine
from starlette.concurrency import run_in_threadpool

from app.core import errors
from app.core.db import get_engine
from app.core.errors import AppError, FieldError
from app.core.middleware import correlation_id_of, new_correlation_id
from app.modules.auth.deps import AuthUser, current_user, get_clock

HEADER = "Idempotency-Key"
MAX_KEY_LENGTH = 128
RETENTION = timedelta(hours=48)
METHODS = frozenset({"POST", "PATCH", "PUT"})  # DDL 19 CHECK


def canonical_json(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def normalize_query(query_string: str | bytes) -> str:
    """Parameters percent-decoded, sorted by (name, value) and re-encoded; blank values are kept. '' when empty."""
    raw = query_string.decode("latin-1") if isinstance(query_string, bytes) else query_string
    return urlencode(sorted(parse_qsl(raw, keep_blank_values=True)))


def request_hash(raw_body: bytes, query_string: str | bytes = "") -> str:
    """SHA-256 over the canonical JSON of the body (+ the normalized query when there is one). An empty body hashes the
    empty byte string; a body that is not valid JSON hashes its raw bytes (the endpoint will reject it with 400 and no
    row is kept)."""
    if not raw_body:
        data = b""
    else:
        try:
            data = canonical_json(json.loads(raw_body))
        except ValueError:
            data = raw_body
    query = normalize_query(query_string)
    if query:
        data += b"?" + query.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def validate_key(value: str | None) -> str:
    if value is None or not value.strip():
        raise AppError(
            errors.VALIDATION_FAILED,
            "Idempotency-Key header is required",
            field_errors=[FieldError(HEADER, "required", "Idempotency-Key header is required")],
        )
    if len(value) > MAX_KEY_LENGTH:
        raise AppError(
            errors.VALIDATION_FAILED,
            f"Idempotency-Key must be at most {MAX_KEY_LENGTH} characters",
            field_errors=[FieldError(HEADER, "too_long", f"at most {MAX_KEY_LENGTH} characters")],
        )
    return value


def is_storable(status: int, error_code: str | None) -> bool:
    """2xx and 409 CLOSED_PERIOD are stored; nothing else is."""
    return 200 <= status < 300 or (status == 409 and error_code == errors.CLOSED_PERIOD)


@dataclass(frozen=True)
class Begin:
    kind: str  # "new" | "replay" | "conflict"
    record_id: UUID | None = None
    status: int | None = None
    body: Any = None


_INSERT = text(
    """
    INSERT INTO idempotency_key
        (key_value, app_user_id, http_method, request_path, request_hash, created_at, expires_at)
    VALUES (:k, :u, :m, :p, :h, :now, :exp)
    ON CONFLICT ON CONSTRAINT uq_idempotency_key DO UPDATE
       SET request_hash = EXCLUDED.request_hash, response_status = NULL, response_body = NULL,
           created_at = EXCLUDED.created_at, expires_at = EXCLUDED.expires_at
     WHERE idempotency_key.expires_at <= EXCLUDED.created_at
    RETURNING idempotency_key_id
    """
)
_SELECT = text(
    """
    SELECT request_hash, response_status, response_body FROM idempotency_key
     WHERE app_user_id = :u AND key_value = :k AND http_method = :m AND request_path = :p
    """
)


class IdempotencyStore:
    """Persistence of idempotency records. Every method runs in its own short transaction on *engine*."""

    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def begin(self, user_id: UUID, key: str, method: str, path: str, req_hash: str, now: datetime) -> Begin:
        params = {"k": key, "u": str(user_id), "m": method, "p": path}
        for _ in range(3):  # the competing row may be deleted between INSERT and SELECT (abandoned request)
            with self.engine.begin() as conn:
                row = conn.execute(_INSERT, {**params, "h": req_hash, "now": now, "exp": now + RETENTION}).first()
                if row is not None:
                    return Begin("new", record_id=row[0])
                existing = conn.execute(_SELECT, params).mappings().first()
            if existing is None:
                continue
            if existing["request_hash"] != req_hash or existing["response_status"] is None:
                return Begin("conflict")
            return Begin("replay", status=existing["response_status"], body=existing["response_body"])
        return Begin("conflict")

    def complete(self, record_id: UUID, status: int, body: Any) -> None:
        with self.engine.begin() as conn:
            conn.execute(
                text(
                    "UPDATE idempotency_key SET response_status = :s, response_body = CAST(:b AS JSONB) "
                    "WHERE idempotency_key_id = :id"
                ),
                {"s": status, "b": None if body is None else json.dumps(body, ensure_ascii=False),
                    "id": str(record_id)},
            )

    def abandon(self, record_id: UUID) -> None:
        """Remove the in-flight row of a request whose response must not be stored."""
        with self.engine.begin() as conn:
            conn.execute(
                text("DELETE FROM idempotency_key WHERE idempotency_key_id = :id AND response_status IS NULL"),
                {"id": str(record_id)},
            )


def sweep(conn: Connection, now: datetime) -> int:
    """Delete rows with ``expires_at < now`` and return the count. The caller commits (worker job, WO-007).

    ``idempotency_key`` is the one table where physical delete is allowed (ADR-0157, exception to ADR-0019)."""
    result = conn.execute(text("DELETE FROM idempotency_key WHERE expires_at < :now"), {"now": now})
    return int(result.rowcount or 0)


def _authenticate(request: Request) -> AuthUser:
    with get_engine(request).connect() as conn:
        return current_user(request, conn, get_clock(request))


def _json_or_none(raw: bytes) -> Any:
    if not raw:
        return None
    try:
        return json.loads(raw)
    except ValueError:
        return None


class IdempotentRoute(APIRoute):
    """Route class that applies the Idempotency-Key rules to POST/PATCH/PUT endpoints.

    Order: authentication (401 first) -> key check (400) -> reservation -> endpoint (permission, close-period, business
    rules run inside) -> store or discard the response. The endpoint's own ``current_user`` dependency runs again.
    """

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        original = super().get_route_handler()

        async def handler(request: Request) -> Response:
            if request.method not in METHODS:
                return await original(request)
            user = await run_in_threadpool(_authenticate, request)
            key = validate_key(request.headers.get(HEADER))
            raw = await request.body()
            store = IdempotencyStore(get_engine(request))
            now = get_clock(request).now()
            begun = await run_in_threadpool(
                store.begin, user.app_user_id, key, request.method, request.url.path,
                request_hash(raw, request.url.query), now,
            )
            cid = correlation_id_of(dict(request.scope)) or new_correlation_id()
            if begun.kind == "conflict":
                raise AppError(
                    errors.IDEMPOTENCY_CONFLICT,
                    "same Idempotency-Key was used with a different body or is still being processed",
                )
            if begun.kind == "replay":
                if begun.body is None:
                    return Response(status_code=int(begun.status or 200))
                return JSONResponse(status_code=int(begun.status or 200), content=begun.body)

            record_id = begun.record_id
            assert record_id is not None
            try:
                response = await original(request)
            except AppError as exc:
                if exc.error_code == errors.CLOSED_PERIOD:
                    body = errors.error_body(exc.error_code, exc.message, cid, exc.field_errors)
                    store.complete(record_id, exc.status_code, body)
                    return JSONResponse(status_code=exc.status_code, content=body)
                store.abandon(record_id)
                raise
            except BaseException:
                store.abandon(record_id)
                raise

            raw_body = getattr(response, "body", None)
            parsed = _json_or_none(bytes(raw_body)) if isinstance(raw_body, (bytes, bytearray)) else None
            code = parsed.get("error_code") if isinstance(parsed, dict) else None
            if raw_body is not None and is_storable(response.status_code, code):
                await run_in_threadpool(store.complete, record_id, response.status_code, parsed)
            else:
                await run_in_threadpool(store.abandon, record_id)
            return response

        return handler
