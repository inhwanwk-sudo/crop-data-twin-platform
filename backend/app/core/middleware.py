"""correlation_id + access logging (pure ASGI, WO-002).

The access log records method, path (no query string), status, duration and correlation_id only.
Request/response bodies, headers and query strings are never logged (secrets / personal data).
"""
from __future__ import annotations

import logging
import re
import time
import uuid
from typing import Any

CORRELATION_HEADER = "X-Correlation-ID"
_SAFE_ID = re.compile(r"^[A-Za-z0-9_-]{8,64}$")
access_logger = logging.getLogger("app.access")


def new_correlation_id() -> str:
    return uuid.uuid4().hex


def correlation_id_of(scope: dict[str, Any]) -> str:
    return str(scope.get("state", {}).get("correlation_id") or "")


class CorrelationIdMiddleware:
    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        incoming = ""
        for k, v in scope.get("headers", []):
            if k.lower() == CORRELATION_HEADER.lower().encode():
                incoming = v.decode("latin-1")
                break
        cid = incoming if _SAFE_ID.fullmatch(incoming) else new_correlation_id()
        scope.setdefault("state", {})["correlation_id"] = cid
        status = {"code": 500}
        started = time.perf_counter()

        async def send_wrapper(message: Any) -> None:
            if message["type"] == "http.response.start":
                status["code"] = message["status"]
                headers = [(k, v) for k, v in message.get("headers", []) if k.lower() != b"x-correlation-id"]
                headers.append((CORRELATION_HEADER.lower().encode(), cid.encode("latin-1")))
                message = {**message, "headers": headers}
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            access_logger.info(
                "%s %s -> %s %.1fms correlation_id=%s",
                scope.get("method", "-"),
                scope.get("path", "-"),
                status["code"],
                (time.perf_counter() - started) * 1000,
                cid,
            )
