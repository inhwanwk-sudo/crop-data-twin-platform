"""GET /me/notifications and PATCH /me/notifications/{id}/read (FR-PLAN-06; ADR-0052, API spec Core v1.26 section 15).

The inbox is the caller's own rows only (no Permission code, spec: "본인 것만"). Internal retry columns are not exposed.

@trace FR-PLAN-06
"""
from __future__ import annotations

import pytest
from notif_tcmark import API, NOBODY, tc

OWN_ROLES = ("FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT")


# @trace FR-PLAN-06
@tc("TC-FR-PLAN-06-01-IT")
@pytest.mark.parametrize("role", OWN_ROLES)
def test_inbox_lists_the_callers_own_notifications(tc, role, client, world, mk_notification):
    me = world["users"][role]
    mine = mk_notification(me, "내 알림")
    r = client.get(f"{API}/me/notifications", headers=world["h"][role])
    assert r.status_code == 200, r.text
    items = r.json()["items"]
    assert str(mine["notification_id"]) in {i["notification_id"] for i in items}
    row = next(i for i in items if i["notification_id"] == str(mine["notification_id"]))
    assert set(row) >= {"notification_id", "trigger_domain", "notification_type", "related_entity_type",
                        "related_entity_id", "message", "occurred_at", "delivery_status", "read_at", "is_read"}
    assert not ({"attempt_count", "next_attempt_at", "last_error", "recipient_user_id"} & set(row))
    assert row["is_read"] is False


# @trace FR-PLAN-06
@tc("TC-FR-PLAN-06-05-IT")
def test_inbox_never_contains_another_users_rows(tc, client, world, mk_notification):
    other = mk_notification(world["users"]["FARM_MANAGER"], "남의 알림")
    mine = mk_notification(world["users"]["FIELD_WORKER"], "내 알림")
    ids = {i["notification_id"] for i in client.get(f"{API}/me/notifications", headers=world["h"]["FIELD_WORKER"]).json()["items"]}
    assert str(mine["notification_id"]) in ids and str(other["notification_id"]) not in ids
    # a user of another farm / without any membership gets only own rows too (empty), never a 403 leak or foreign rows
    for key in ("h_b", "h_lonely"):
        r = client.get(f"{API}/me/notifications", headers=world[key])
        assert r.status_code == 200
        assert str(other["notification_id"]) not in {i["notification_id"] for i in r.json()["items"]}


# @trace FR-PLAN-06
@tc("TC-FR-PLAN-06-05-IT")
def test_inbox_requires_authentication(tc, client):
    for call in (client.get(f"{API}/me/notifications"),
                 client.patch(f"{API}/me/notifications/{NOBODY}/read"),
                 client.get(f"{API}/me/push-config"),
                 client.get(f"{API}/me/push-subscriptions")):
        assert call.status_code == 401
        assert call.json()["error_code"] in ("AUTH_REQUIRED", "TOKEN_EXPIRED")


# @trace FR-PLAN-06
def test_inbox_is_newest_first_and_filters_unread(client, world, mk_notification, rows):
    me = world["users"]["ACCOUNT_MANAGER"]
    rows("DELETE FROM notification_log WHERE recipient_user_id = %s", (me["app_user_id"],))
    old = mk_notification(me, "오래된", occurred_at="2026-01-01T00:00:00+00:00")
    new = mk_notification(me, "최근", occurred_at="2026-02-01T00:00:00+00:00")
    h = world["h"]["ACCOUNT_MANAGER"]
    items = client.get(f"{API}/me/notifications", headers=h).json()["items"]
    assert [i["notification_id"] for i in items] == [str(new["notification_id"]), str(old["notification_id"])]
    assert client.patch(f"{API}/me/notifications/{new['notification_id']}/read", headers=h).status_code == 200
    unread = client.get(f"{API}/me/notifications", params={"unread_only": "true"}, headers=h).json()["items"]
    assert [i["notification_id"] for i in unread] == [str(old["notification_id"])]
    page = client.get(f"{API}/me/notifications", params={"limit": 1, "offset": 1}, headers=h).json()["items"]
    assert [i["notification_id"] for i in page] == [str(old["notification_id"])]


# @trace FR-PLAN-06
@pytest.mark.parametrize("bad", [{"limit": 0}, {"limit": 1000}, {"offset": -1}, {"unread_only": "maybe"}])
def test_inbox_rejects_bad_query(bad, client, world):
    r = client.get(f"{API}/me/notifications", params=bad, headers=world["h"]["FARM_OWNER"])
    assert r.status_code in (400, 422)
    assert r.status_code == 400 and r.json()["error_code"] in ("INVALID_QUERY", "VALIDATION_FAILED")


# @trace FR-PLAN-06
@tc("TC-FR-PLAN-06-04-IT")
@pytest.mark.parametrize("role", OWN_ROLES)
def test_mark_read_sets_status_and_read_at(tc, role, client, world, mk_notification, rows):
    n = mk_notification(world["users"][role], "읽을 알림")
    r = client.patch(f"{API}/me/notifications/{n['notification_id']}/read", headers=world["h"][role])
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["delivery_status"] == "READ" and body["is_read"] is True and body["read_at"]
    db = rows("SELECT delivery_status, read_at FROM notification_log WHERE notification_id = %s", (n["notification_id"],))[0]
    assert db["delivery_status"] == "READ" and db["read_at"] is not None


# @trace FR-PLAN-06
@tc("TC-FR-PLAN-06-04-IT")
def test_mark_read_twice_keeps_the_first_read_time(tc, client, world, mk_notification, rows):
    n = mk_notification(world["users"]["FARM_OWNER"])
    h = world["h"]["FARM_OWNER"]
    first = client.patch(f"{API}/me/notifications/{n['notification_id']}/read", headers=h).json()
    second = client.patch(f"{API}/me/notifications/{n['notification_id']}/read", headers=h)
    assert second.status_code == 200 and second.json()["read_at"] == first["read_at"]


# @trace FR-PLAN-06
@tc("TC-FR-PLAN-06-05-IT")
def test_mark_read_of_another_users_or_unknown_row_is_the_same_404(tc, client, world, mk_notification, rows):
    other = mk_notification(world["users"]["FARM_MANAGER"])
    h = world["h"]["FIELD_WORKER"]
    a = client.patch(f"{API}/me/notifications/{other['notification_id']}/read", headers=h)
    b = client.patch(f"{API}/me/notifications/{NOBODY}/read", headers=h)
    c = client.patch(f"{API}/me/notifications/not-a-uuid/read", headers=h)
    assert a.status_code == b.status_code == c.status_code == 404
    assert a.json()["error_code"] == b.json()["error_code"] == "NOT_FOUND"
    db = rows("SELECT delivery_status, read_at FROM notification_log WHERE notification_id = %s", (other["notification_id"],))[0]
    assert db["delivery_status"] == "PENDING" and db["read_at"] is None  # no data change
