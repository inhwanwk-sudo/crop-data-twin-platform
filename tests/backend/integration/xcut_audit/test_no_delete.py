"""FR-AUTH-05 — no physical delete (WO-501; ADR-0019, ADR-0057, ADR-0086, FR-AUTH-05).

Written against the live application object: the route table is read from ``client.app`` (route linter), so a DELETE route
added later fails here even if nobody updates a list. The one allowed exception is a device releasing its OWN push
subscription (``is_active = FALSE``, TC-FR-AUTH-05-04 text); everything else must answer 404/405 and leave the rows alone.
"""
from __future__ import annotations

import uuid

import pytest
from targets import TARGETS
from targets_extra import EXTRA

ZERO = "00000000-0000-0000-0000-000000000000"
SKIP_TABLES = ("access_log", "auth_refresh_token", "idempotency_key")  # written by logins, not by a DELETE probe


def _routes(client):
    import route_lint as L

    return L.iter_routes(client.app)


def _tables(env) -> list[str]:
    return [r["table_name"] for r in env.rows(
        "SELECT table_name FROM information_schema.tables WHERE table_schema = current_schema() "
        "AND table_type = 'BASE TABLE' ORDER BY 1") if r["table_name"] not in SKIP_TABLES and r["table_name"] != "spatial_ref_sys"]


def _counts(env) -> dict[str, int]:
    return {t: env.count(t) for t in _tables(env)}


@pytest.mark.trace("TC-FR-AUTH-05-01(IT)", "FR-AUTH-05")
@pytest.mark.parametrize("tc", ["TC-FR-AUTH-05-01(IT)"])
def test_the_only_delete_route_is_the_own_push_subscription_release(client, tc):
    import route_lint as L

    deletes = sorted((r.method, r.npath) for r in _routes(client) if r.method == "DELETE")
    assert deletes == sorted(L.DELETE_ALLOWED), f"DELETE routes: {deletes}"
    # a correction exists for the business records instead (cancel / end / revoke / deactivate), one per catalogued target
    cancels = [r for r in _routes(client) if r.method in ("POST", "PATCH") and r.npath.rsplit("/", 1)[-1] in
               ("cancel", "end", "revoke", "deactivate")]
    assert len(cancels) >= 23


@pytest.mark.trace("TC-FR-AUTH-05-04(IT)", "FR-AUTH-05")
@pytest.mark.parametrize("tc", ["TC-FR-AUTH-05-04(IT)"])
def test_delete_on_a_business_record_is_405_or_404_and_the_row_stays(env, tc):
    for t in TARGETS + EXTRA:
        m = t.make(env, "FARM_OWNER")
        before = env.count(t.table)
        for path in (m.path, m.path + "/cancel"):
            r = env.call("DELETE", path, "FARM_OWNER")
            assert r.status_code in (404, 405), f"{t.tpl} DELETE {path}: {r.status_code} {r.text[:120]}"
        assert env.count(t.table) == before
        assert env.one(f"SELECT 1 AS x FROM {t.table} WHERE {t.pk_col} = %s", (m.pk,)) is not None


@pytest.mark.trace("TC-FR-AUTH-05-05(IT)", "FR-AUTH-05")
@pytest.mark.parametrize("tc", ["TC-FR-AUTH-05-05(IT)"])
def test_push_subscription_release_keeps_the_row_and_only_the_owner_can_do_it(env, rf, tc):
    sub = rf.insert("push_subscription", user_id=env.uid("FARM_MANAGER"), endpoint="https://push.example.test/" + uuid.uuid4().hex,
                    is_active=True)
    sid = sub["subscription_id"]
    foreign = env.call("DELETE", f"/api/v1/me/push-subscriptions/{sid}", "FARM_OWNER")
    assert foreign.status_code == 404, foreign.text[:200]
    assert env.one("SELECT is_active FROM push_subscription WHERE subscription_id = %s", (sid,))["is_active"] is True
    before = env.count("push_subscription")
    own = env.call("DELETE", f"/api/v1/me/push-subscriptions/{sid}", "FARM_MANAGER")
    assert own.status_code in (200, 204), own.text[:200]
    row = env.one("SELECT is_active FROM push_subscription WHERE subscription_id = %s", (sid,))
    assert row is not None and row["is_active"] is False, "released subscription must stay as an inactive row"
    assert env.count("push_subscription") == before


@pytest.mark.trace("TC-FR-AUTH-05-06(IT)", "FR-AUTH-05")
@pytest.mark.parametrize("tc", ["TC-FR-AUTH-05-06(IT)"])
def test_delete_on_every_route_path_is_405_or_404_and_no_table_changes(client, env, tc):
    import route_lint as L

    paths = sorted({r.path for r in _routes(client)} )
    before = _counts(env)
    probed = 0
    for p in paths:
        if L.norm(p) == "/api/v1/me/push-subscriptions/{}":
            continue
        url = p
        for name in __import__("re").findall(r"\{([^}]+)\}", p):
            url = url.replace("{" + name + "}", ZERO)
        r = env.call("DELETE", url, "FARM_OWNER")
        assert r.status_code in (404, 405), f"DELETE {url}: {r.status_code} {r.text[:120]}"
        probed += 1
    assert probed >= 150, probed
    assert _counts(env) == before, "a DELETE probe changed a table"
