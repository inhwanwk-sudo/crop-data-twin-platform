"""AI pest-advice endpoints (API spec Extended v1.10 section 2, DOM-11; FR-PEST-02, FR-PEST-03; WO-403).

* ``POST  /pest-logs/{id}/ai-advice``              PEST_DISEASE_CREATE (asks the model; 201, or 200
when the earlier advice is reused)
* ``GET   /ai-responses/{id}``                     PEST_DISEASE_VIEW
* ``PATCH /ai-responses/{id}/review``              PEST_DISEASE_APPROVE (FARM_OWNER, FARM_MANAGER; not the requester)
* ``GET   /ai-responses/{id}/review-history``      PEST_DISEASE_VIEW (rebuilt from audit_log)
* ``POST  /ai-responses/{id}/feedback``            PEST_DISEASE_VIEW (the spec says "own login
only"; narrowed, RESULT-WO-403)

Online only (ADR-0065: no ``sync``). None of these is an API spec 0.5.3 money/approval endpoint, so
no ``IdempotentRoute``;
the double-click protection is a business rule (reuse inside a minute, 409 while a request is in flight). A failed model
call is 503 and never touches the pest record. This module has no ``from __future__ import annotations``: FastAPI must
see real annotations.
"""
import uuid
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy.engine import Connection

from app.core.permissions import AuthzContext
from app.integrations.llm import get_llm_client
from app.modules.auth.deps import auth_db
from app.modules.pest_ai import gates, rules, schemas, service

router = APIRouter(tags=["pest-ai"])

_db = Depends(auth_db)
_ask = Depends(gates.pest_log_gate("PEST_DISEASE_CREATE"))
_view = Depends(gates.response_gate("PEST_DISEASE_VIEW"))
_approve = Depends(gates.response_gate("PEST_DISEASE_APPROVE"))


# @trace FR-PEST-02
@router.post("/pest-logs/{pest_log_id}/ai-advice")
def post_ai_advice(
    request: Request, pest_log_id: str, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _ask,
    conn: Connection = _db,
) -> Any:
    advice, reused = service.request_advice(conn, ctx, pest_log_id, get_llm_client(request.app.state))
    return JSONResponse(jsonable_encoder(advice), status_code=200 if reused else 201)


# @trace FR-PEST-02, FR-PEST-03
@router.get("/ai-responses/{response_id}")
def get_ai_response(
    response_id: str, farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _view, conn: Connection = _db
) -> Any:
    return service.get_response(conn, response_id)


# @trace FR-PEST-03
@router.patch("/ai-responses/{response_id}/review")
def patch_review(
    response_id: str, body: schemas.ReviewBody, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _approve, conn: Connection = _db,
) -> Any:
    result = service.review_response(conn, ctx, response_id, body)
    conn.commit()
    return result


# @trace FR-PEST-03
@router.get("/ai-responses/{response_id}/review-history")
def get_review_history(
    response_id: str, limit: int = Query(rules.DEFAULT_LIMIT, ge=1, le=rules.MAX_LIMIT), offset: int = Query(0, ge=0),
    farm_business_id: uuid.UUID | None = None, ctx: AuthzContext = _view, conn: Connection = _db,
) -> Any:
    return service.review_history(conn, response_id, limit=limit, offset=offset)


# @trace FR-PEST-02
@router.post("/ai-responses/{response_id}/feedback", status_code=201)
def post_feedback(
    response_id: str, body: schemas.FeedbackBody, farm_business_id: uuid.UUID | None = None,
    ctx: AuthzContext = _view, conn: Connection = _db,
) -> Any:
    result = service.add_feedback(conn, ctx, response_id, body)
    conn.commit()
    return result
