"""Push endpoint host rules and the sender's second check (ADR-0176 section 1, QA-D-042; FR-PLAN-06).

@trace FR-PLAN-06
"""
from __future__ import annotations

import uuid

import pytest
from app.integrations.webpush import (
    PushTarget,
    PywebpushSender,
    VapidConfig,
    is_allowed_push_endpoint,
)

BLOCKED = [
    "http://push.example.test/x", "https://localhost/x", "https://localhost./x", "https://a.b.localhost/x",
    "https://127.0.0.1/x", "https://127.1/x", "https://0x7f.0.0.1/x", "https://2130706433/x", "https://10.1.2.3/x",
    "https://172.31.0.1/x", "https://192.168.0.1/x", "https://169.254.169.254/x", "https://[::1]/x",
    "https://[fe80::1]/x", "https://[fc00::1]/x", "https://8.8.8.8/x", "https://[2001:db8::1]/x", "https://intranet/x",
    "https://printer.local/x", "https://svc.internal/x", "https://svc.corp.local:8443/x", "https:///x", "https://",
    "ftp://push.example.test/x", "", "not a url", "https://user:pass@push.example.test/x",
]
ALLOWED = [
    "https://fcm.googleapis.com/fcm/send/x", "https://updates.push.services.mozilla.com/wpush/v2/x",
    "https://web.push.apple.com/x", "https://wns2-par02p.notify.windows.com/w/?token=x", "https://push.example.test/x",
    "https://push.example.test:8443/x",
]


@pytest.mark.parametrize("url", BLOCKED)
def test_blocked_endpoints(url):
    assert is_allowed_push_endpoint(url) is False


@pytest.mark.parametrize("url", ALLOWED)
def test_allowed_endpoints(url):
    assert is_allowed_push_endpoint(url) is True


def test_the_sender_checks_the_host_again_and_never_calls_the_push_function_for_a_blocked_one():
    calls = []
    sender = PywebpushSender(VapidConfig("priv", "pub", "mailto:ops@example.test"), webpush_fn=lambda **k: calls.append(k))
    bad = PushTarget(uuid.uuid4(), "https://10.0.0.5/x", "k", "a")
    out = sender.send(bad, {"title": "t"})
    assert out.status == "FAILED" and out.error == "ENDPOINT_BLOCKED" and calls == []
    good = PushTarget(uuid.uuid4(), "https://fcm.googleapis.com/fcm/send/x", "k", "a")
    assert sender.send(good, {"title": "t"}).status == "OK" and len(calls) == 1
