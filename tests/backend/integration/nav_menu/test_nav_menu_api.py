"""nav_menu API (WO-009; FR-MENU-01, ADR-0144, ADR-0019/0057; API spec Core v1.26 section 14.2).

TC-FR-MENU-01-10 was redefined by QA-WO-009 (PD-07 / ADR-0155 section 2): the original "GET 403 for all 7 roles"
contradicted spec 14.2 ("전체 공개") and TC-14. The redefined case (anonymous GET 401; POST/PATCH/deactivate 403 for
FM/FW/SM/AM/CO with data and audit_log unchanged) is implemented below as TC-FR-MENU-01-10-IT.
"""
from __future__ import annotations

import uuid

import pytest
from nav_tcmark import login, tc

BASE = "/api/v1/nav-menu-items"
ROLES = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]
ALLOWED = ["FARM_OWNER", "SYS_ADMIN"]
DENIED = [r for r in ROLES if r not in ALLOWED]


def _nm() -> str:
    return "T" + uuid.uuid4().hex[:8]


@pytest.fixture()
def owner(client, member, farm):
    return login(client, member("FARM_OWNER", farm))


@pytest.fixture()
def mk(client, owner, cleanup):
    """mk(**fields) -> created item (cleaned up after the test). Defaults to a new group."""

    def _mk(**kw):
        body = {"menu_key": _nm(), "sort_order": 900, **({"icon": "x"} if "parent_id" not in kw else {})} | kw
        r = client.post(BASE, json=body, headers=owner)
        assert r.status_code == 201, r.text
        cleanup.append(r.json()["nav_menu_id"])
        return r.json()

    return _mk


def _count(rows) -> int:
    return rows("SELECT count(*) AS n FROM nav_menu")[0]["n"]


# @trace FR-MENU-01
@tc("TC-FR-MENU-01-01-IT")
def test_get_returns_active_tree_and_seed(tc, client, owner, rows):
    r = client.get(BASE, headers=owner)
    assert r.status_code == 200
    items = r.json()["items"]
    assert len(items) == 7 and all(g["parent_id"] is None for g in items)
    children = [c for g in items for c in g["children"]]
    assert len(children) == 26  # DDL 12 seed 25 + DDL 17 (SCR-MASTER-05)
    assert all(c["parent_id"] and c["screen_prefix"] for c in children)
    assert [g["sort_order"] for g in items] == sorted(g["sort_order"] for g in items)
    for g in items:
        assert [c["sort_order"] for c in g["children"]] == sorted(c["sort_order"] for c in g["children"])
    assert any(c["screen_prefix"] == "SCR-MASTER-05" for c in children)


# @trace FR-MENU-01
@tc("TC-FR-MENU-01-02-IT")
def test_patch_updates_fields_and_ignores_nothing_else(tc, client, owner, mk, rows):
    g = mk()
    r = client.patch(f"{BASE}/{g['nav_menu_id']}", json={"menu_key": "수정" + _nm(), "sort_order": 901,
                                                         "permission_code": "FIELD_VIEW"}, headers=owner)
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["sort_order"] == 901 and b["permission_code"] == "FIELD_VIEW" and b["menu_key"].startswith("수정")
    assert rows("SELECT count(*) AS n FROM audit_log WHERE entity_id = %s AND action_type = 'UPDATE'",
                (g["nav_menu_id"],))[0]["n"] == 1
    # empty body is a valid no-op (case example body {})
    assert client.patch(f"{BASE}/{g['nav_menu_id']}", json={}, headers=owner).status_code == 200


# @trace FR-MENU-01
@tc("TC-FR-MENU-01-03-IT")
@pytest.mark.parametrize("bad", [{"menu_key": ""}, {"icon": ""}, {"screen_prefix": ""}, {"sort_order": ""},
                                 {"sort_order": "1"}, {"parent_id": str(uuid.uuid4())}])
def test_patch_validation_400_and_no_change(tc, client, owner, mk, rows, bad):
    g = mk()
    before = rows("SELECT * FROM nav_menu WHERE nav_menu_id = %s", (g["nav_menu_id"],))
    r = client.patch(f"{BASE}/{g['nav_menu_id']}", json=bad, headers=owner)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"
    assert r.json()["field_errors"]
    assert rows("SELECT * FROM nav_menu WHERE nav_menu_id = %s", (g["nav_menu_id"],)) == before


# @trace FR-MENU-01
@tc("TC-FR-MENU-01-04-IT")
def test_deactivate_sets_columns_and_hides_from_tree(tc, client, owner, mk, rows):
    g = mk()
    r = client.patch(f"{BASE}/{g['nav_menu_id']}/deactivate", json={"reason": "테스트 사유"}, headers=owner)
    assert r.status_code == 200, r.text
    row = rows("SELECT * FROM nav_menu WHERE nav_menu_id = %s", (g["nav_menu_id"],))[0]  # not deleted
    assert row["deactivated_at"] and row["deactivated_by"] and row["deactivate_reason"] == "테스트 사유"
    assert row["is_active"] is False
    ids = [x["nav_menu_id"] for x in client.get(BASE, headers=owner).json()["items"]]
    assert g["nav_menu_id"] not in ids


# @trace FR-MENU-01
@tc("TC-FR-MENU-01-05-IT")
@pytest.mark.parametrize("bad", [{}, {"reason": ""}, {"reason": "   "}, {"reason": None}])
def test_deactivate_validation_400_and_no_change(tc, client, owner, mk, rows, bad):
    g = mk()
    r = client.patch(f"{BASE}/{g['nav_menu_id']}/deactivate", json=bad, headers=owner)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"
    assert any(f["field"] == "reason" for f in r.json()["field_errors"])
    assert rows("SELECT deactivated_at FROM nav_menu WHERE nav_menu_id = %s", (g["nav_menu_id"],))[0][
        "deactivated_at"] is None


# @trace FR-MENU-01
@tc("TC-FR-MENU-01-06-IT")
def test_deactivate_twice_is_409(tc, client, owner, mk, rows):
    g = mk()
    url = f"{BASE}/{g['nav_menu_id']}/deactivate"
    assert client.patch(url, json={"reason": "첫 번째"}, headers=owner).status_code == 200
    snap = rows("SELECT * FROM nav_menu WHERE nav_menu_id = %s", (g["nav_menu_id"],))
    r = client.patch(url, json={"reason": "두 번째"}, headers=owner)
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert rows("SELECT * FROM nav_menu WHERE nav_menu_id = %s", (g["nav_menu_id"],)) == snap
    # a deactivated item cannot be edited either
    r2 = client.patch(f"{BASE}/{g['nav_menu_id']}", json={"sort_order": 5}, headers=owner)
    assert r2.status_code == 409 and r2.json()["error_code"] == "INVALID_STATE_TRANSITION"


# @trace FR-MENU-01
@tc("TC-FR-MENU-01-07-IT")
def test_deactivate_audit_has_actor_role_reason_before_after(tc, client, member, farm, mk, rows):
    h = login(client, sa := member("SYS_ADMIN", farm))
    g = mk()
    url = f"{BASE}/{g['nav_menu_id']}/deactivate"
    assert client.patch(url, json={}, headers=h).status_code == 400
    assert rows("SELECT count(*) AS n FROM audit_log WHERE entity_id = %s", (g["nav_menu_id"],))[0]["n"] == 1  # create
    assert client.patch(url, json={"reason": "구조 개편"}, headers=h).status_code == 200
    a = rows("SELECT * FROM audit_log WHERE entity_id = %s AND action_type = 'CANCEL'", (g["nav_menu_id"],))
    assert len(a) == 1
    a = a[0]
    assert a["reason"] == "구조 개편" and a["actor_role"] == "SYS_ADMIN" and str(a["performed_by"]) == str(
        sa["app_user_id"])
    assert a["entity_type"] == "nav_menu"
    assert a["before_value"]["deactivated_at"] is None and a["after_value"]["deactivated_at"] is not None
    assert a["after_value"]["deactivate_reason"] == "구조 개편"


# @trace FR-MENU-01
@tc("TC-FR-MENU-01-08-IT")
def test_post_creates_group_and_child(tc, client, owner, mk, rows):
    g = mk(icon="📁", sort_order=910)
    assert g["parent_id"] is None and g["icon"] == "📁" and g["is_active"] is True
    c = mk(parent_id=g["nav_menu_id"], screen_prefix="SCR-X", sort_order=1, permission_code="FIELD_VIEW")
    assert c["parent_id"] == g["nav_menu_id"] and c["screen_prefix"] == "SCR-X"
    tree = {x["nav_menu_id"]: x for x in client.get(BASE, headers=owner).json()["items"]}
    assert [x["nav_menu_id"] for x in tree[g["nav_menu_id"]]["children"]] == [c["nav_menu_id"]]
    assert rows("SELECT count(*) AS n FROM audit_log WHERE entity_id = %s AND action_type = 'CREATE'",
                (c["nav_menu_id"],))[0]["n"] == 1


# @trace FR-MENU-01
@tc("TC-FR-MENU-01-09-IT")
@pytest.mark.parametrize("bad", [
    {"sort_order": 1}, {"menu_key": "ok"}, {"menu_key": "", "sort_order": 1}, {"menu_key": "ok", "sort_order": ""},
    {"menu_key": "ok", "sort_order": "1"}, {"menu_key": "ok", "sort_order": 1, "screen_prefix": "SCR-G"},
    {"menu_key": "ok", "sort_order": 1, "parent_id": "not-a-uuid"},
    {"menu_key": "ok", "sort_order": 1, "parent_id": str(uuid.uuid4())},
])
def test_post_validation_400_and_no_row(tc, client, owner, rows, bad):
    n = _count(rows)
    r = client.post(BASE, json=bad, headers=owner)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert r.json()["field_errors"]
    assert _count(rows) == n


def test_post_child_shape_parent_and_duplicates_400(client, owner, mk, rows):
    g = mk()
    c = mk(parent_id=g["nav_menu_id"], screen_prefix="SCR-Y", sort_order=1)
    n = _count(rows)
    for bad in (
        {"menu_key": "k", "sort_order": 1, "parent_id": g["nav_menu_id"], "icon": "x"},  # child with icon
        {"menu_key": "k", "sort_order": 1, "parent_id": c["nav_menu_id"]},  # depth 3
        {"menu_key": g["menu_key"], "sort_order": 1, "icon": "x"},  # duplicate active group label
        {"menu_key": "k", "sort_order": 1, "permission_code": "lowercase"},
    ):
        r = client.post(BASE, json=bad, headers=owner)
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (bad, r.text)
    assert _count(rows) == n
    # a deactivated parent cannot take children; a deactivated label can be reused
    assert client.patch(f"{BASE}/{g['nav_menu_id']}/deactivate", json={"reason": "r"}, headers=owner).status_code == 200
    r = client.post(BASE, json={"menu_key": "k2", "sort_order": 1, "parent_id": g["nav_menu_id"]}, headers=owner)
    assert r.status_code == 400
    mk(menu_key=g["menu_key"])


def test_patch_shape_and_unknown_id(client, owner, mk):
    g = mk()
    c = mk(parent_id=g["nav_menu_id"], screen_prefix="SCR-Z", sort_order=1)
    assert client.patch(f"{BASE}/{g['nav_menu_id']}", json={"screen_prefix": "SCR-A"}, headers=owner).status_code == 400
    assert client.patch(f"{BASE}/{c['nav_menu_id']}", json={"icon": "x"}, headers=owner).status_code == 400
    r = client.patch(f"{BASE}/{uuid.uuid4()}", json={"sort_order": 1}, headers=owner)
    assert r.status_code == 404 and r.json()["error_code"] == "NOT_FOUND"
    r = client.patch(f"{BASE}/{uuid.uuid4()}/deactivate", json={"reason": "x"}, headers=owner)
    assert r.status_code == 404


def test_group_with_children_can_be_deactivated_and_children_remain(client, owner, mk, rows):
    g = mk()
    c = mk(parent_id=g["nav_menu_id"], screen_prefix="SCR-Q", sort_order=1)
    assert client.patch(f"{BASE}/{g['nav_menu_id']}/deactivate", json={"reason": "r"}, headers=owner).status_code == 200
    assert rows("SELECT deactivated_at FROM nav_menu WHERE nav_menu_id = %s", (c["nav_menu_id"],))[0][
        "deactivated_at"] is None  # not blocked, not cascaded (spec 14.2)


# @trace FR-MENU-01
@tc("TC-FR-MENU-01-10-IT")
def test_anonymous_get_401_and_roles_without_manage_get_403_on_changes(tc, client, member, farm, mk, rows):
    # 1. no token -> 401 AUTH_REQUIRED
    r = client.get(BASE)
    assert r.status_code == 401 and r.json()["error_code"] == "AUTH_REQUIRED"
    # 2. FM/FW/SM/AM/CO: every change API is 403 and nothing changes
    g = mk()
    snap = rows("SELECT * FROM nav_menu ORDER BY nav_menu_id")
    n_audit = rows("SELECT count(*) AS n FROM audit_log")[0]["n"]
    for role in ("FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT"):
        h = login(client, member(role, farm))
        for method, url, body in (
            ("post", BASE, {"menu_key": _nm(), "icon": "i", "sort_order": 1}),
            ("patch", f"{BASE}/{g['nav_menu_id']}", {"sort_order": 3, "menu_key": _nm()}),
            ("patch", f"{BASE}/{g['nav_menu_id']}/deactivate", {"reason": "r"}),
        ):
            r = getattr(client, method)(url, json=body, headers=h)
            assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, method, r.text)
    assert rows("SELECT * FROM nav_menu ORDER BY nav_menu_id") == snap  # row count and values unchanged
    assert rows("SELECT count(*) AS n FROM audit_log")[0]["n"] == n_audit
    # anonymous changes are 401 as well (authentication before authorization)
    for method, url in (("post", BASE), ("patch", f"{BASE}/{g['nav_menu_id']}"),
                        ("patch", f"{BASE}/{g['nav_menu_id']}/deactivate")):
        assert getattr(client, method)(url, json={}).status_code == 401


# QA-D-008: NOT NULL columns must not accept an explicit null
@pytest.mark.parametrize("bad", [{"menu_key": None}, {"sort_order": None}, {"menu_key": None, "sort_order": None}])
def test_patch_null_on_not_null_fields_is_400_not_500(client, owner, mk, rows, bad):
    g = mk()
    before = rows("SELECT * FROM nav_menu WHERE nav_menu_id = %s", (g["nav_menu_id"],))
    r = client.patch(f"{BASE}/{g['nav_menu_id']}", json=bad, headers=owner)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert {f["field"] for f in r.json()["field_errors"]} >= set(bad)
    assert rows("SELECT * FROM nav_menu WHERE nav_menu_id = %s", (g["nav_menu_id"],)) == before


# QA-D-009: the DB partial unique index is the last line of defence; its violation must be a 400 duplicate
def test_unique_violation_race_is_400_duplicate_not_500(client, owner, mk, rows, monkeypatch):
    from app.modules.nav_menu import router as nm

    g = mk()
    other = mk()
    monkeypatch.setattr(nm, "_check_unique", lambda *a, **k: None)  # simulate losing the race after the pre-check
    n = _count(rows)
    r = client.post(BASE, json={"menu_key": g["menu_key"], "icon": "x", "sort_order": 1}, headers=owner)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert any(f["field"] == "menu_key" and f["code"] == "duplicate" for f in r.json()["field_errors"])
    assert _count(rows) == n
    r = client.patch(f"{BASE}/{other['nav_menu_id']}", json={"menu_key": g["menu_key"]}, headers=owner)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", r.text
    assert rows("SELECT menu_key FROM nav_menu WHERE nav_menu_id = %s", (other["nav_menu_id"],))[0][
        "menu_key"] == other["menu_key"]


def test_concurrent_duplicate_create_never_500(client, owner, cleanup, rows):
    from concurrent.futures import ThreadPoolExecutor

    key = _nm()

    def go(_):
        return client.post(BASE, json={"menu_key": key, "icon": "x", "sort_order": 1}, headers=owner)

    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(go, range(6)))
    cleanup.extend(r.json()["nav_menu_id"] for r in res if r.status_code == 201)
    assert sorted({r.status_code for r in res} - {201, 400}) == [], [r.status_code for r in res]
    assert sum(r.status_code == 201 for r in res) == 1
    assert rows("SELECT count(*) AS n FROM nav_menu WHERE menu_key = %s AND deactivated_at IS NULL", (key,))[0]["n"] == 1


# @trace FR-MENU-01
@tc("TC-FR-MENU-01-13-IT")
@pytest.mark.parametrize("role", ALLOWED)
def test_sysadmin_and_owner_register_edit_deactivate(tc, client, member, farm, rows, cleanup, role):
    h = login(client, member(role, farm))
    g = client.post(BASE, json={"menu_key": _nm(), "icon": "i", "sort_order": 920}, headers=h)
    assert g.status_code == 201, g.text
    gid = g.json()["nav_menu_id"]
    cleanup.append(gid)
    c = client.post(BASE, json={"parent_id": gid, "menu_key": _nm(), "screen_prefix": "SCR-A", "sort_order": 1},
                    headers=h)
    assert c.status_code == 201
    cid = c.json()["nav_menu_id"]
    cleanup.append(cid)
    assert client.patch(f"{BASE}/{cid}", json={"sort_order": 2}, headers=h).status_code == 200
    assert client.patch(f"{BASE}/{cid}/deactivate", json={}, headers=h).status_code == 400
    assert client.patch(f"{BASE}/{cid}/deactivate", json={"reason": "r"}, headers=h).status_code == 200
    assert client.patch(f"{BASE}/{cid}", json={"parent_id": gid}, headers=h).status_code == 400
    row = rows("SELECT * FROM nav_menu WHERE nav_menu_id = %s", (cid,))[0]  # a deactivation is not a delete
    assert row["deactivated_at"] and row["deactivated_by"] and row["deactivate_reason"] == "r"


# @trace FR-MENU-01
@tc("TC-FR-MENU-01-14-IT")
def test_other_roles_cannot_change_and_all_logged_in_users_can_read(tc, client, member, farm, make_user, mk, rows):
    g = mk()
    n = _count(rows)
    for role in DENIED:
        h = login(client, member(role, farm))
        for method, url, body in (
            ("post", BASE, {"menu_key": _nm(), "icon": "i", "sort_order": 1}),
            ("patch", f"{BASE}/{g['nav_menu_id']}", {"sort_order": 3}),
            ("patch", f"{BASE}/{g['nav_menu_id']}/deactivate", {"reason": "r"}),
        ):
            r = getattr(client, method)(url, json=body, headers=h)
            assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, method)
        assert client.get(BASE, headers=h).status_code == 200, role
    assert client.get(BASE, headers=login(client, make_user())).status_code == 200  # even without membership
    assert _count(rows) == n
    assert rows("SELECT sort_order, deactivated_at FROM nav_menu WHERE nav_menu_id = %s", (g["nav_menu_id"],))[0] == {
        "sort_order": 900, "deactivated_at": None}


# @trace FR-MENU-01
def test_wo007b_sys_admin_without_farm_membership_manages_menu(client, make_user, rows, cleanup):
    """QA-D-013 / ADR-0163: a platform operator (SYS_ADMIN, no farm) can create, edit and deactivate menu items."""
    h = login(client, make_user(role="SYS_ADMIN"))
    r = client.post(BASE, json={"menu_key": _nm(), "sort_order": 901, "icon": "x"}, headers=h)
    assert r.status_code == 201, r.text
    item = r.json()
    cleanup.append(item["nav_menu_id"])
    assert client.patch(f"{BASE}/{item['nav_menu_id']}", json={"sort_order": 902}, headers=h).status_code == 200
    d = client.patch(f"{BASE}/{item['nav_menu_id']}/deactivate", json={"reason": "operator"}, headers=h)
    assert d.status_code == 200, d.text
    audit = rows("SELECT actor_role FROM audit_log WHERE entity_type='nav_menu' AND entity_id=%s", (item["nav_menu_id"],))
    assert audit and {a["actor_role"] for a in audit} == {"SYS_ADMIN"}


# @trace FR-MENU-01
def test_wo007b_roles_without_membership_cannot_manage_menu(client, make_user, rows):
    n = _count(rows)
    for role in ("FARM_OWNER", "FARM_MANAGER", "CONSULTANT"):
        h = login(client, make_user(role=role))
        r = client.post(BASE, json={"menu_key": _nm(), "sort_order": 903, "icon": "x"}, headers=h)
        assert r.status_code == 403, (role, r.text)
    assert _count(rows) == n
