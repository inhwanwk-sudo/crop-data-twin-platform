"""Standard error body (API spec Core v1.26 section 0.5.2, ADR-0058). WO-002 foundation tests; no TC ids."""
from __future__ import annotations

import re

import pytest
from app.core import errors
from app.core.errors import AppError, FieldError
from fastapi import APIRouter
from pydantic import BaseModel

BODY_KEYS = {"error_code", "message", "field_errors", "correlation_id"}


def _client_with(make_client, router: APIRouter, **kw):
    return make_client(extra_routers=[router], **kw)


def test_known_error_codes_and_statuses():
    expected = {
        "VALIDATION_FAILED": 400,
        "PERMISSION_DENIED": 403,
        "NOT_FOUND": 404,
        "CLOSED_PERIOD": 409,
        "INVALID_STATE_TRANSITION": 409,
        "CONCURRENT_UPDATE": 409,
        "IDEMPOTENCY_CONFLICT": 409,
        "INVALID_QUERY": 400,
    }
    assert errors.SPEC_ERROR_STATUS == expected
    for code, status in expected.items():
        assert getattr(errors, code) == code
        assert errors.status_for(code) == status


def test_app_error_serialises_to_spec_body(make_client):
    r = APIRouter()

    @r.get("/boom")
    def boom():
        raise AppError(
            errors.VALIDATION_FAILED,
            "bad input",
            field_errors=[FieldError(field="qty", code="MIN_VALUE", message="must be > 0")],
        )

    resp = _client_with(make_client, r).get("/api/v1/boom")
    assert resp.status_code == 400
    body = resp.json()
    assert set(body) == BODY_KEYS
    assert body["error_code"] == "VALIDATION_FAILED"
    assert body["message"] == "bad input"
    assert body["field_errors"] == [{"field": "qty", "code": "MIN_VALUE", "message": "must be > 0"}]
    assert body["correlation_id"] == resp.headers["X-Correlation-ID"]


@pytest.mark.parametrize(
    "code,status",
    [
        ("PERMISSION_DENIED", 403),
        ("NOT_FOUND", 404),
        ("CLOSED_PERIOD", 409),
        ("INVALID_STATE_TRANSITION", 409),
        ("CONCURRENT_UPDATE", 409),
        ("IDEMPOTENCY_CONFLICT", 409),
        ("INVALID_QUERY", 400),
    ],
)
def test_each_spec_code_returns_its_status_with_empty_field_errors(make_client, code, status):
    r = APIRouter()

    @r.get("/e")
    def e():
        raise AppError(code, "m")

    resp = _client_with(make_client, r).get("/api/v1/e")
    assert resp.status_code == status
    assert resp.json()["error_code"] == code
    assert resp.json()["field_errors"] == []


def test_app_error_rejects_unregistered_code():
    with pytest.raises(ValueError):
        AppError("MADE_UP_CODE", "x")


class Item(BaseModel):
    name: str
    qty: int


def test_fastapi_validation_422_becomes_400_validation_failed(make_client):
    r = APIRouter()

    @r.post("/items")
    def create(item: Item):
        return {"ok": True}

    resp = _client_with(make_client, r).post("/api/v1/items", json={"name": "a", "qty": "not-a-number"})
    assert resp.status_code == 400
    body = resp.json()
    assert set(body) == BODY_KEYS
    assert body["error_code"] == "VALIDATION_FAILED"
    fields = {fe["field"] for fe in body["field_errors"]}
    assert "qty" in fields
    for fe in body["field_errors"]:
        assert set(fe) == {"field", "code", "message"}
    # submitted values must not be echoed back (may be sensitive)
    assert "not-a-number" not in resp.text


def test_missing_query_param_is_validation_failed(make_client):
    r = APIRouter()

    @r.get("/q")
    def q(page: int):
        return {}

    resp = _client_with(make_client, r).get("/api/v1/q")
    assert resp.status_code == 400
    assert resp.json()["field_errors"][0]["field"] == "page"


def test_unknown_route_is_not_found_in_standard_body(make_client):
    resp = make_client().get("/api/v1/nope")
    assert resp.status_code == 404
    body = resp.json()
    assert set(body) == BODY_KEYS
    assert body["error_code"] == "NOT_FOUND"


def test_unhandled_exception_is_500_standard_body_without_details(make_client):
    r = APIRouter()

    @r.get("/crash")
    def crash():
        raise RuntimeError("secret internal detail")

    resp = _client_with(make_client, r, raise_server_exceptions=False).get("/api/v1/crash")
    assert resp.status_code == 500
    body = resp.json()
    assert set(body) == BODY_KEYS
    assert body["error_code"] == errors.INTERNAL_ERROR
    assert "secret internal detail" not in resp.text
    assert re.fullmatch(r"[0-9a-f]{32}", body["correlation_id"])
    assert resp.headers["X-Correlation-ID"] == body["correlation_id"]
