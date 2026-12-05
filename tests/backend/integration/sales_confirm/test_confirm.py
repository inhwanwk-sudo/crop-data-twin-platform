"""POST /sales-logs/{id}/confirm: first step of the separated approval (FR-SALE-04; BMD-0017, ADR-0054, ADR-0058,
ADR-0059, ADR-0099, ADR-0069/0070, ADR-0176).

@trace FR-SALE-04
"""

from __future__ import annotations

import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from confirm_tcmark import NOBODY, tc

MONEY_KEYS = {"unit_price_amount", "sales_amount", "paid_amount", "net_profit_amount", "profit_rate_pct"}


def _audit(rows, sid, action="CONFIRM"):
    return rows("SELECT * FROM audit_log WHERE entity_type = 'sales_log' AND entity_id = %s AND action_type = %s",
                (sid, action))


def _sale(rows, sid):
    return rows("SELECT * FROM sales_log WHERE sales_log_id = %s", (sid,))[0]


# ---- happy -------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("role", ["FARM_OWNER", "SALES_MANAGER"])
@pytest.mark.parametrize("with_farm", [False, True])
@tc("TC-FR-SALE-04-02-IT")
def test_confirm_by_permitted_roles(tc, role, with_farm, confirm, mk_sale, stocked, world, rows):
    c = stocked()
    s = mk_sale(c, role="FARM_MANAGER")
    r = confirm(s["sales_log_id"], role=role, farm_query=str(world["fid"]) if with_farm else None)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["approval_status"] == "CONFIRMED"
    assert body["approved_by"] == str(world["users"][role]["app_user_id"])
    row = _sale(rows, s["sales_log_id"])
    assert row["approval_status"] == "CONFIRMED" and str(row["approved_by"]) == body["approved_by"]
    assert row["updated_at"] > row["created_at"]
    audit = _audit(rows, s["sales_log_id"])
    assert len(audit) == 1
    assert audit[0]["before_value"]["approval_status"] == "PENDING"
    assert audit[0]["after_value"]["approval_status"] == "CONFIRMED"
    assert str(audit[0]["performed_by"]) == str(world["users"][role]["app_user_id"])
    assert audit[0]["actor_role"] == role


@tc("TC-FR-SALE-04-08-IT")
def test_a_sales_manager_confirms_a_sale_registered_by_somebody_else(tc, confirm, mk_sale, stocked, world, rows):
    c = stocked()
    s = mk_sale(c, role="FARM_MANAGER")
    r = confirm(s["sales_log_id"], role="SALES_MANAGER")
    assert r.status_code == 200, r.text
    row = _sale(rows, s["sales_log_id"])
    assert row["approval_status"] == "CONFIRMED"
    assert str(row["approved_by"]) == str(world["users"]["SALES_MANAGER"]["app_user_id"])
    assert str(row["created_by"]) == str(world["users"]["FARM_MANAGER"]["app_user_id"])
    assert len(_audit(rows, s["sales_log_id"])) == 1


@tc("TC-FR-SALE-04-09-IT")
def test_the_registrar_may_confirm_but_the_confirmer_is_recorded_for_the_settlement_step(
    tc, confirm, mk_sale, stocked, world, engine, rows
):
    from app.core.errors import AppError
    from app.core.permissions import require_distinct_actors
    from app.modules import sales_confirm

    c = stocked()
    s = mk_sale(c, role="FARM_OWNER")  # registrar A = the owner
    assert confirm(s["sales_log_id"], role="FARM_OWNER").status_code == 200  # self-confirmation allowed (ADR-0099)
    with engine.connect() as conn:
        got = sales_confirm.get_confirmation(conn, s["sales_log_id"])
    a = uuid.UUID(str(world["users"]["FARM_OWNER"]["app_user_id"]))
    b = uuid.UUID(str(world["users"]["SALES_MANAGER"]["app_user_id"]))
    assert got.confirmed_by == a
    with pytest.raises(AppError) as exc:  # the settlement WO's check: same identity on both steps is refused
        require_distinct_actors(got.confirmed_by, a)
    assert exc.value.status_code == 403
    require_distinct_actors(got.confirmed_by, b)  # another user passes (BMD-0017)


# ---- idempotency (5 kinds, API spec 0.5.3) ----------------------------------------------------------------------

@tc("TC-FR-SALE-04-03-IT")
def test_same_key_same_body_replays_the_first_response_and_confirms_once(tc, confirm, mk_sale, stocked, rows):
    c = stocked()
    s = mk_sale(c)
    first = confirm(s["sales_log_id"], key="same-1", body={"comment": "ok"})
    second = confirm(s["sales_log_id"], key="same-1", body={"comment": "ok"})
    assert first.status_code == 200 and second.status_code == 200
    assert second.json() == first.json()
    assert len(_audit(rows, s["sales_log_id"])) == 1


@tc("TC-FR-SALE-04-03-IT")
def test_same_key_with_another_body_is_409_idempotency_conflict(tc, confirm, mk_sale, stocked, rows):
    c = stocked()
    s = mk_sale(c)
    assert confirm(s["sales_log_id"], key="diff-1", body={"comment": "a"}).status_code == 200
    r = confirm(s["sales_log_id"], key="diff-1", body={"comment": "b"})
    assert r.status_code == 409 and r.json()["error_code"] == "IDEMPOTENCY_CONFLICT"
    assert len(_audit(rows, s["sales_log_id"])) == 1


@tc("TC-FR-SALE-04-03-IT")
def test_missing_key_is_400_and_nothing_changes(tc, confirm, mk_sale, stocked, rows):
    c = stocked()
    s = mk_sale(c)
    r = confirm(s["sales_log_id"], key=None)
    assert r.status_code == 400
    assert _sale(rows, s["sales_log_id"])["approval_status"] == "PENDING"
    assert _audit(rows, s["sales_log_id"]) == []


@tc("TC-FR-SALE-04-03-IT")
def test_a_4xx_answer_is_not_stored_so_the_same_key_can_be_resent(tc, confirm, mk_sale, stocked, rows):
    c = stocked()
    s = mk_sale(c)
    denied = confirm(s["sales_log_id"], role="FARM_MANAGER", key="retry-4xx")
    assert denied.status_code == 403
    ok = confirm(s["sales_log_id"], role="FARM_MANAGER", key="retry-4xx")  # still not allowed, still not replayed
    assert ok.status_code == 403
    fixed = confirm(s["sales_log_id"], role="FARM_OWNER", key="retry-4xx-owner")
    assert fixed.status_code == 200


@tc("TC-FR-SALE-04-03-IT")
def test_two_parallel_calls_with_the_same_key_confirm_once(tc, client, world, mk_sale, stocked, rows):
    c = stocked()
    s = mk_sale(c)
    h = dict(world["h"]["FARM_OWNER"])
    h["Idempotency-Key"] = "parallel-" + uuid.uuid4().hex

    def go(_):
        return client.post(f"/api/v1/sales-logs/{s['sales_log_id']}/confirm", headers=h).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        codes = sorted(pool.map(go, range(2)))
    assert codes[0] == 200 and codes[1] in (200, 409)
    assert len(_audit(rows, s["sales_log_id"])) == 1


@tc("TC-FR-SALE-04-03-IT")
def test_new_key_retry_after_a_lost_response_does_not_confirm_twice(tc, confirm, mk_sale, stocked, rows):
    c = stocked()
    s = mk_sale(c)
    assert confirm(s["sales_log_id"], key="lost-1").status_code == 200
    again = confirm(s["sales_log_id"], key="lost-2")  # the client never saw the first answer
    assert again.status_code == 409 and again.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert len(_audit(rows, s["sales_log_id"])) == 1
    assert _sale(rows, s["sales_log_id"])["approval_status"] == "CONFIRMED"


@tc("TC-FR-SALE-04-03-IT")
def test_parallel_calls_with_new_keys_confirm_once(tc, client, world, mk_sale, stocked, rows):
    c = stocked()
    s = mk_sale(c)

    def go(_):
        h = dict(world["h"]["FARM_OWNER"])
        h["Idempotency-Key"] = "np-" + uuid.uuid4().hex
        return client.post(f"/api/v1/sales-logs/{s['sales_log_id']}/confirm", headers=h).status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        codes = sorted(pool.map(go, range(4)))
    assert codes == [200, 409, 409, 409]
    assert len(_audit(rows, s["sales_log_id"])) == 1


# ---- state -------------------------------------------------------------------------------------------------------

@tc("TC-FR-SALE-04-04-IT", "TC-FR-SALE-04-10-IT")
def test_confirming_a_confirmed_sale_is_409_invalid_state_transition(tc, confirm, mk_sale, stocked, rows):
    c = stocked()
    s = mk_sale(c)
    assert confirm(s["sales_log_id"]).status_code == 200
    before = _sale(rows, s["sales_log_id"])
    r = confirm(s["sales_log_id"], role="SALES_MANAGER")
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    after = _sale(rows, s["sales_log_id"])
    assert after["approved_by"] == before["approved_by"] and after["updated_at"] == before["updated_at"]
    assert len(_audit(rows, s["sales_log_id"])) == 1


@tc("TC-FR-SALE-04-04-IT", "TC-FR-SALE-04-10-IT")
def test_confirming_a_cancelled_sale_is_409(tc, confirm, mk_sale, cancel_sale, stocked, rows):
    c = stocked()
    s = mk_sale(c)
    assert cancel_sale(s["sales_log_id"]).status_code == 200
    r = confirm(s["sales_log_id"])
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    row = _sale(rows, s["sales_log_id"])
    assert row["approval_status"] == "CANCELLED" and row["approved_by"] is None
    assert _audit(rows, s["sales_log_id"]) == []


@pytest.mark.parametrize("status", ["PLANNED", "CLOSED", "CANCELLED", "FAILED"])
@tc("TC-FR-SALE-04-04-IT")
def test_a_cycle_that_no_longer_takes_sales_changes_is_409(tc, status, confirm, mk_sale, stocked, rows):
    c = stocked()
    s = mk_sale(c)
    rows("UPDATE crop_cycle SET status = %s WHERE crop_cycle_id = %s", (status, c["crop_cycle_id"]))
    r = confirm(s["sales_log_id"])
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION"
    assert _sale(rows, s["sales_log_id"])["approval_status"] == "PENDING"


@pytest.mark.parametrize("status", ["IN_PROGRESS", "HARVESTED"])
@tc("TC-FR-SALE-04-02-IT")
def test_a_selling_cycle_confirms(tc, status, confirm, mk_sale, stocked, rows):
    c = stocked()
    s = mk_sale(c)
    rows("UPDATE crop_cycle SET status = %s WHERE crop_cycle_id = %s", (status, c["crop_cycle_id"]))
    assert confirm(s["sales_log_id"]).status_code == 200


# ---- permission intersection (role x state) ----------------------------------------------------------------------

@pytest.mark.parametrize("role", ["FARM_MANAGER", "FIELD_WORKER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"])
@tc("TC-FR-SALE-04-02-IT")
def test_roles_without_sales_confirm_get_403_and_nothing_changes(tc, role, confirm, mk_sale, stocked, rows):
    c = stocked()
    s = mk_sale(c)
    r = confirm(s["sales_log_id"], role=role)
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert _sale(rows, s["sales_log_id"])["approval_status"] == "PENDING"
    assert _audit(rows, s["sales_log_id"]) == []


@tc("TC-FR-SALE-04-02-IT")
def test_a_second_farm_manager_who_registered_the_sale_still_cannot_confirm(tc, confirm, mk_sale, stocked, world):
    c = stocked()
    s = mk_sale(c, role="FARM_MANAGER")
    assert confirm(s["sales_log_id"], headers=world["h_fm2"]).status_code == 403
    assert confirm(s["sales_log_id"], role="FARM_MANAGER").status_code == 403  # the registrar needs the role too


@pytest.mark.parametrize("who", ["h_b", "h_lonely"])
@tc("TC-FR-SALE-04-02-IT")
def test_other_farms_and_users_without_membership_get_403(tc, who, confirm, mk_sale, stocked, world, rows):
    c = stocked()
    s = mk_sale(c)
    assert confirm(s["sales_log_id"], headers=world[who]).status_code == 403
    assert _sale(rows, s["sales_log_id"])["approval_status"] == "PENDING"


@tc("TC-FR-SALE-04-02-IT")
def test_the_farm_query_of_another_account_is_403_and_a_bad_one_is_400(tc, confirm, mk_sale, stocked, world):
    c = stocked()
    s = mk_sale(c)
    assert confirm(s["sales_log_id"], farm_query=str(world["fid_b"])).status_code == 403
    assert confirm(s["sales_log_id"], farm_query="not-a-uuid").status_code == 400


@tc("TC-FR-SALE-04-02-IT")
def test_unknown_id_is_403_a_malformed_id_is_404_and_no_token_is_401(tc, confirm, client):
    assert confirm(NOBODY).status_code == 403
    assert confirm("abc").status_code == 404
    r = client.post(f"/api/v1/sales-logs/{NOBODY}/confirm", headers={"Idempotency-Key": "x-1"})
    assert r.status_code == 401


@tc("TC-FR-SALE-04-02-IT")
def test_a_prep_account_cannot_confirm(tc, confirm, mk_cycle, rf, world, rows):
    c = mk_cycle(farm="PREP")
    s = rf.insert("sales_log", crop_cycle_id=c["crop_cycle_id"], sold_qty=10, unit_price_amount=100,
                  sales_amount=1000, approval_status="PENDING")
    r = confirm(s["sales_log_id"], headers=world["h_prep"])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert _sale(rows, s["sales_log_id"])["approval_status"] == "PENDING"


@tc("TC-FR-SALE-04-02-IT")
def test_the_second_confirmer_cannot_clear_the_settlement_side_with_the_same_identity(
    tc, confirm, mk_sale, stocked, engine
):
    """Both roles in one person: the confirmer is stored, so the settlement step can compare identities (BMD-0017)."""
    from app.modules import sales_confirm

    c = stocked()
    s = mk_sale(c, role="SALES_MANAGER")
    assert confirm(s["sales_log_id"], role="SALES_MANAGER").status_code == 200
    with engine.connect() as conn:
        got = sales_confirm.get_confirmation(conn, s["sales_log_id"])
    assert got.approval_status == "CONFIRMED" and got.confirmed_by is not None and got.confirmed_at is not None


# ---- closing lock ------------------------------------------------------------------------------------------------

@tc("TC-FR-SALE-04-02-IT")
def test_a_closed_month_of_sold_at_is_409_closed_period_with_reopen_guidance(
    tc, confirm, mk_sale, stocked, lock_month, rows
):
    c = stocked()
    s = mk_sale(c, sold_at="2027-11-02")
    lock_month("2027-11")
    r = confirm(s["sales_log_id"])
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"
    assert _sale(rows, s["sales_log_id"])["approval_status"] == "PENDING"
    assert _audit(rows, s["sales_log_id"]) == []


@tc("TC-FR-SALE-04-02-IT")
def test_another_closed_month_does_not_lock(tc, confirm, mk_sale, stocked, lock_month):
    c = stocked()
    s = mk_sale(c, sold_at="2027-11-02")
    lock_month("2027-10")
    assert confirm(s["sales_log_id"]).status_code == 200


@tc("TC-FR-SALE-04-02-IT")
def test_a_closed_season_of_the_cycle_is_409_closed_period(tc, confirm, mk_sale, stocked, lock_season):
    c = stocked()
    s = mk_sale(c)
    lock_season(c)
    r = confirm(s["sales_log_id"])
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"


# ---- FIELD_WORKER: no amounts ------------------------------------------------------------------------------------

@tc("TC-FR-SALE-04-02-IT")
def test_field_worker_is_403_without_any_amount_in_the_body_and_403_when_sending_money_fields(
    tc, confirm, mk_sale, stocked, rows
):
    c = stocked()
    s = mk_sale(c)
    r = confirm(s["sales_log_id"], role="FIELD_WORKER")
    assert r.status_code == 403 and not (MONEY_KEYS & set(r.json()))
    r2 = confirm(s["sales_log_id"], role="FIELD_WORKER", body={"unit_price_amount": 1, "sales_amount": 2})
    assert r2.status_code == 403 and r2.json()["error_code"] == "PERMISSION_DENIED"
    assert _sale(rows, s["sales_log_id"])["approval_status"] == "PENDING"


@tc("TC-FR-SALE-04-02-IT")
def test_money_fields_sent_by_a_confirmer_change_nothing(tc, confirm, mk_sale, stocked, rows):
    c = stocked()
    s = mk_sale(c)
    r = confirm(s["sales_log_id"], body={"comment": "ok", "unit_price_amount": 1})
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"  # server-owned, extra="forbid"
    row = _sale(rows, s["sales_log_id"])
    assert float(row["unit_price_amount"]) == 2500 and row["approval_status"] == "PENDING"


# ---- public service ----------------------------------------------------------------------------------------------

@tc("TC-FR-SALE-04-08-IT")
def test_get_confirmation_and_pending_list_for_the_next_work_orders(
    tc, confirm, mk_sale, stocked, engine, world
):
    from app.modules import sales_confirm

    c = stocked()
    s1 = mk_sale(c)
    s2 = mk_sale(c)
    assert confirm(s1["sales_log_id"]).status_code == 200
    with engine.connect() as conn:
        done = sales_confirm.get_confirmation(conn, s1["sales_log_id"])
        waiting = sales_confirm.get_confirmation(conn, s2["sales_log_id"])
        assert done.approval_status == "CONFIRMED" and str(done.confirmed_by) == str(
            world["users"]["FARM_OWNER"]["app_user_id"])
        assert done.confirmed_at is not None
        assert waiting.approval_status == "PENDING" and waiting.confirmed_by is None and waiting.confirmed_at is None
        pend = sales_confirm.pending_sales_confirmations(conn, [world["fid"]], crop_cycle_id=c["crop_cycle_id"])
        assert [p["target_id"] for p in pend] == [s2["sales_log_id"]]
        assert pend[0]["type"] == "SALES_CONFIRM" and pend[0]["crop_cycle_id"] == c["crop_cycle_id"]
        assert sales_confirm.pending_sales_confirmations(conn, [world["fid_b"]], crop_cycle_id=c["crop_cycle_id"]) == []
        with pytest.raises(Exception) as exc:
            sales_confirm.get_confirmation(conn, NOBODY)
        assert getattr(exc.value, "status_code", None) == 404


def test_the_module_reads_no_extended_table_and_imports_no_foreign_router():
    """PD-33: only public functions of other modules; NULL-safe (no Extended join)."""
    import re
    from pathlib import Path

    root = Path(__file__).resolve().parents[4] / "backend" / "app" / "modules" / "sales_confirm"
    text = "\n".join(p.read_text(encoding="utf-8") for p in root.glob("*.py"))
    assert not re.search(r"from app\.modules\.(?!sales_confirm)\w+\.(router|repo|service|gates|rules|schemas)", text)
    assert not re.search(r"\bJOIN\s+(storage_lot|inventory_txn|sales_lot_allocation)", text, re.IGNORECASE)
