"""POST /auth/signup (FR-AUTH-26): public, no login. Creates the user account only (ADR-0092 section 4)."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request
from sqlalchemy.engine import Connection

from app.modules.auth.clock import Clock
from app.modules.auth.deps import auth_db, get_clock
from app.modules.auth.service import normalize_ip
from app.modules.signup import service
from app.modules.signup.schemas import SignupRequest

router = APIRouter(tags=["signup"])


# @trace FR-AUTH-26
@router.post("/auth/signup", status_code=201)
def signup(
    body: SignupRequest, request: Request, conn: Connection = Depends(auth_db), clock: Clock = Depends(get_clock)
) -> dict[str, Any]:
    ip = normalize_ip(request.client.host if request.client else None)
    return service.signup(conn, now=clock.now(), body=body, client_ip=ip)
