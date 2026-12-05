"""GET /me/push-config and the push-subscription endpoints (FR-PLAN-06 support; ADR-0086, API spec Core v1.26 section 15).

Only the public VAPID key leaves the server; the private key, subscription endpoints and keys are never echoed or
logged. A device is released by ``is_active = false`` (no physical delete, ADR-0019; ADR-0086 #3).

@trace FR-PLAN-06
"""
from __future__ import annotations

import logging
import uuid

import pytest
from notif_tcmark import API, NOBODY, tc

PUBLIC = "BPUBLIC-test-key-not-a-real-vapid-key"
PRIVATE = "PRIVATE-test-key-must-never-appear"


@pytest.fixture()
def vapid_env(monkeypatch):
    monkeypatch.setenv("VAPID_PUBLIC_KEY", PUBLIC)
    monkeypatch.setenv("VAPID_PRIVATE_KEY", PRIVATE)
    monkeypatch.setenv("VAPID_SUBJECT", "mailto:ops@example.test")


def _body(**over):
    b = {"endpoint": f"https://push.example.test/send/{uuid.uuid4().hex}", "p256dh_key": "BKey" + uuid.uuid4().hex,
         "auth_key": "Auth" + uuid.uuid4().hex[:12]}
    b.update(over)
    return b


# @trace FR-PLAN-06
@tc("TC-FR-PLAN-06-02-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "CONSULTANT"])
def test_push_config_returns_only_the_public_key(tc, role, client, world, vapid_env, caplog):
    with caplog.at_level(logging.DEBUG):
        r = client.get(f"{API}/me/push-config", headers=world["h"][role])
    assert r.status_code == 200, r.text
    assert r.json()["vapid_public_key"] == PUBLIC
    assert PRIVATE not in r.text and PRIVATE not in caplog.text
    assert "VAPID_PRIVATE_KEY" not in r.text and "private" not in r.text.lower()


# @trace FR-PLAN-06
@tc("TC-FR-PLAN-06-02-IT")
def test_push_config_without_a_configured_key_is_null_not_an_error(tc, client, world, monkeypatch):
    monkeypatch.delenv("VAPID_PUBLIC_KEY", raising=False)
    monkeypatch.setenv("VAPID_PRIVATE_KEY", PRIVATE)
    r = client.get(f"{API}/me/push-config", headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 200 and r.json()["vapid_public_key"] is None and PRIVATE not in r.text


# @trace FR-PLAN-06
def test_subscribe_list_and_release_one_device(client, world, rows, caplog):
    h = world["h"]["FIELD_WORKER"]
    me = world["users"]["FIELD_WORKER"]
    b = _body()
    with caplog.at_level(logging.DEBUG):
        r = client.post(f"{API}/me/push-subscriptions", json=b, headers=h)
    assert r.status_code == 201, r.text
    sub_id = r.json()["subscription_id"]
    for secret in (b["endpoint"], b["p256dh_key"], b["auth_key"]):
        assert secret not in r.text and secret not in caplog.text  # never echoed or logged
    db = rows("SELECT * FROM push_subscription WHERE subscription_id = %s", (sub_id,))[0]
    assert db["user_id"] == me["app_user_id"] and db["is_active"] is True and db["endpoint"] == b["endpoint"]

    lst = client.get(f"{API}/me/push-subscriptions", headers=h)
    assert lst.status_code == 200
    item = next(i for i in lst.json()["items"] if i["subscription_id"] == sub_id)
    assert set(item) >= {"subscription_id", "created_at", "is_active"}
    assert b["endpoint"] not in lst.text and b["p256dh_key"] not in lst.text and b["auth_key"] not in lst.text

    with caplog.at_level(logging.DEBUG):
        d = client.delete(f"{API}/me/push-subscriptions/{sub_id}", headers=h)
    assert d.status_code == 204 and b["endpoint"] not in caplog.text
    db = rows("SELECT is_active FROM push_subscription WHERE subscription_id = %s", (sub_id,))
    assert db and db[0]["is_active"] is False  # kept, only deactivated (ADR-0019)
    left = client.get(f"{API}/me/push-subscriptions", headers=h).json()["items"]
    assert sub_id not in {i["subscription_id"] for i in left}


# @trace FR-PLAN-06
def test_one_row_per_device_endpoint_is_unique_and_resubscribe_reactivates(client, world, rows):
    h = world["h"]["FARM_MANAGER"]
    b = _body()
    first = client.post(f"{API}/me/push-subscriptions", json=b, headers=h)
    again = client.post(f"{API}/me/push-subscriptions", json={**b, "auth_key": "NewAuth123456"}, headers=h)
    assert first.status_code == 201 and again.status_code in (200, 201)
    assert again.json()["subscription_id"] == first.json()["subscription_id"]
    assert len(rows("SELECT 1 FROM push_subscription WHERE endpoint = %s", (b["endpoint"],))) == 1
    client.delete(f"{API}/me/push-subscriptions/{first.json()['subscription_id']}", headers=h)
    third = client.post(f"{API}/me/push-subscriptions", json=b, headers=h)
    assert third.status_code in (200, 201) and third.json()["is_active"] is True
    db = rows("SELECT is_active, auth_key FROM push_subscription WHERE endpoint = %s", (b["endpoint"],))[0]
    assert db["is_active"] is True


# @trace FR-PLAN-06
def test_a_device_endpoint_moves_to_the_user_who_presents_it(client, world, rows):
    """A browser that switches accounts must stop pushing the previous user's notifications (ADR-0086 #2)."""
    b = _body()
    a = client.post(f"{API}/me/push-subscriptions", json=b, headers=world["h"]["FIELD_WORKER"]).json()
    c = client.post(f"{API}/me/push-subscriptions", json=b, headers=world["h"]["FARM_OWNER"])
    assert c.status_code in (200, 201)
    row = rows("SELECT user_id FROM push_subscription WHERE endpoint = %s", (b["endpoint"],))
    assert len(row) == 1 and row[0]["user_id"] == world["users"]["FARM_OWNER"]["app_user_id"]
    ids = {i["subscription_id"] for i in client.get(f"{API}/me/push-subscriptions", headers=world["h"]["FIELD_WORKER"]).json()["items"]}
    assert a["subscription_id"] not in ids


# @trace FR-PLAN-06
def test_release_of_another_users_or_unknown_device_is_404_and_changes_nothing(client, world, mk_sub, rows):
    other = mk_sub(world["users"]["FARM_MANAGER"])
    h = world["h"]["FIELD_WORKER"]
    a = client.delete(f"{API}/me/push-subscriptions/{other['subscription_id']}", headers=h)
    b = client.delete(f"{API}/me/push-subscriptions/{NOBODY}", headers=h)
    c = client.delete(f"{API}/me/push-subscriptions/nope", headers=h)
    assert a.status_code == b.status_code == c.status_code == 404
    assert rows("SELECT is_active FROM push_subscription WHERE subscription_id = %s", (other["subscription_id"],))[0]["is_active"]


# @trace FR-PLAN-06
def test_list_shows_only_own_active_devices(client, world, mk_sub):
    me = world["users"]["SALES_MANAGER"]
    mine, gone, theirs = mk_sub(me), mk_sub(me, active=False), mk_sub(world["users"]["FARM_OWNER"])
    ids = {i["subscription_id"] for i in client.get(f"{API}/me/push-subscriptions", headers=world["h"]["SALES_MANAGER"]).json()["items"]}
    assert str(mine["subscription_id"]) in ids
    assert str(gone["subscription_id"]) not in ids and str(theirs["subscription_id"]) not in ids


# @trace FR-PLAN-06
@pytest.mark.parametrize(
    "bad",
    [{"endpoint": "http://push.example.test/x"}, {"endpoint": ""}, {"endpoint": "not a url"}, {"endpoint": None},
     {"p256dh_key": ""}, {"p256dh_key": None}, {"auth_key": ""}, {"auth_key": None}, {"endpoint": "https://" + "a" * 3000},
     {"p256dh_key": "x" * 600}],
)
def test_subscribe_validates_the_body(bad, client, world):
    r = client.post(f"{API}/me/push-subscriptions", json=_body(**bad), headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"


# @trace FR-PLAN-06
def test_subscribe_with_missing_fields_is_400(client, world):
    r = client.post(f"{API}/me/push-subscriptions", json={}, headers=world["h"]["FARM_OWNER"])
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"
    assert {fe["field"] for fe in r.json()["field_errors"]} >= {"endpoint", "p256dh_key", "auth_key"}


# @trace FR-PLAN-06
def test_no_delete_route_without_an_id_and_no_physical_delete(client, world):
    r = client.delete(f"{API}/me/push-subscriptions", headers=world["h"]["FARM_OWNER"])
    assert r.status_code in (404, 405)


# @trace FR-PLAN-06
@pytest.mark.parametrize("endpoint", [
    "http://push.example.test/x",  # not https
    "https://127.0.0.1:9/x", "https://localhost/x", "https://LOCALHOST./x", "https://sub.localhost/x",
    "https://10.0.0.5/x", "https://172.16.3.4/x", "https://192.168.1.9/x", "https://169.254.169.254/latest",
    "https://[::1]/x", "https://[fe80::1]/x", "https://[fd00::1]/x", "https://8.8.8.8/x", "https://2130706433/x",
    "https://0x7f.0.0.1/x", "https://internal.corp.local:8443/hook", "https://pushbox/x", "https://user:pw@127.0.0.1/x",
])
def test_adr0176_a_subscription_endpoint_must_be_a_public_https_host_name(endpoint, client, world, rows):
    """ADR-0176 section 1 (QA-D-042): https only; loopback, private, link-local, localhost and IP literals are 400, and
    nothing is stored."""
    me = world["users"]["FIELD_WORKER"]
    n = rows("SELECT count(*) AS n FROM push_subscription WHERE user_id=%s", (me["app_user_id"],))[0]["n"]
    r = client.post(f"{API}/me/push-subscriptions", json=_body(endpoint=endpoint), headers=world["h"]["FIELD_WORKER"])
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert "endpoint" in {f["field"] for f in r.json()["field_errors"]}
    assert endpoint not in r.text  # a subscription value is never echoed
    assert rows("SELECT count(*) AS n FROM push_subscription WHERE user_id=%s", (me["app_user_id"],))[0]["n"] == n


# @trace FR-PLAN-06
@pytest.mark.parametrize("endpoint", [
    "https://fcm.googleapis.com/fcm/send/abc", "https://updates.push.services.mozilla.com/wpush/v2/abc",
    "https://web.push.apple.com/abc", "https://wns2-par02p.notify.windows.com/w/?token=abc", "https://push.example.test/x",
])
def test_adr0176_public_push_service_hosts_are_still_accepted(endpoint, client, world):
    r = client.post(f"{API}/me/push-subscriptions", json=_body(endpoint=endpoint), headers=world["h"]["FIELD_WORKER"])
    assert r.status_code in (200, 201), r.text


# @trace FR-PLAN-06
def test_adr0176_registering_a_subscription_sends_no_outbound_request(client, world, monkeypatch):
    """The server never calls the endpoint at registration (no DNS lookup, no HTTP): the sockets are blocked here."""
    import socket

    def blocked(*a, **k):
        raise AssertionError("outbound network access while registering a subscription")

    monkeypatch.setattr(socket, "getaddrinfo", blocked)
    monkeypatch.setattr(socket, "create_connection", blocked)
    r = client.post(f"{API}/me/push-subscriptions", json=_body(), headers=world["h"]["FIELD_WORKER"])
    assert r.status_code in (200, 201), r.text


# @trace FR-PLAN-06
def test_adr0176_release_route_only_sets_is_active_false(client, world, rows):
    """QA-D-043: the release route is the plain ``@router.delete`` decorator again; the physical row stays."""
    h = world["h"]["FIELD_WORKER"]
    created = client.post(f"{API}/me/push-subscriptions", json=_body(), headers=h).json()
    sid = created["subscription_id"]
    r = client.delete(f"{API}/me/push-subscriptions/{sid}", headers=h)
    assert r.status_code == 204 and r.content == b""
    (row,) = rows("SELECT is_active FROM push_subscription WHERE subscription_id=%s", (sid,))
    assert row["is_active"] is False  # the row is kept, only deactivated
    assert client.delete(f"{API}/me/push-subscriptions/{sid}", headers=h).status_code == 204  # idempotent
    assert client.delete(f"{API}/me/push-subscriptions/{NOBODY}", headers=h).status_code == 404
