"""correlation_id generation and propagation, logging hygiene. WO-002 foundation tests; no TC ids."""
from __future__ import annotations

import logging
import re

from fastapi import APIRouter


def test_each_request_gets_a_new_correlation_id_header(make_client):
    c = make_client()
    a = c.get("/api/v1/health").headers["X-Correlation-ID"]
    b = c.get("/api/v1/health").headers["X-Correlation-ID"]
    assert re.fullmatch(r"[0-9a-f]{32}", a)
    assert a != b


def test_valid_incoming_correlation_id_is_propagated(make_client):
    resp = make_client().get("/api/v1/health", headers={"X-Correlation-ID": "client-req-0001"})
    assert resp.headers["X-Correlation-ID"] == "client-req-0001"


def test_unsafe_incoming_correlation_id_is_replaced(make_client):
    resp = make_client().get("/api/v1/health", headers={"X-Correlation-ID": "bad id with spaces!!"})
    assert re.fullmatch(r"[0-9a-f]{32}", resp.headers["X-Correlation-ID"])


def test_error_body_correlation_id_matches_header_and_incoming(make_client):
    resp = make_client().get("/api/v1/missing", headers={"X-Correlation-ID": "trace-abcdef12"})
    assert resp.json()["correlation_id"] == "trace-abcdef12" == resp.headers["X-Correlation-ID"]


def test_access_log_has_correlation_id_and_no_body_or_query(make_client, caplog):
    r = APIRouter()

    @r.post("/echo")
    def echo(payload: dict):
        return {}

    c = make_client(extra_routers=[r])
    with caplog.at_level(logging.INFO, logger="app.access"):
        c.post("/api/v1/echo?token=QUERYSECRET", json={"password": "BODYSECRET"})
    text = " ".join(rec.getMessage() for rec in caplog.records)
    assert "POST" in text and "/api/v1/echo" in text and "200" in text
    assert re.search(r"[0-9a-f]{32}", text)
    assert "BODYSECRET" not in text
    assert "QUERYSECRET" not in text
