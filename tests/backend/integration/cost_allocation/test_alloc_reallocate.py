"""PUT /cost-logs/allocations/{allocation_group_id}: re-allocation of a whole group in one transaction (FR-COST-09;
ADR-0054 pattern B', ADR-0059).

@trace FR-COST-09
"""
from __future__ import annotations

from decimal import Decimal

import pytest
from alloc_tcmark import NOBODY, field_errors, has_field_error, tc

REFUSED = ["FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]


def _put(j: dict, cs: list[dict], **over) -> dict:
    """A valid PUT body for the group ``j`` (all targets, 1,200,000 by area, the version just read)."""
    b = {"amount": 1200000, "allocation_basis": "AREA", "target_crop_cycle_ids": [c["crop_cycle_id"] for c in cs],
         "reason": "총액 정정", "expected_updated_at": j["updated_at"]}
    b.update(over)
    return {k: v for k, v in b.items() if v != "__omit__"}


def _amounts(group_rows, gid) -> dict[str, Decimal]:
    return {r["crop_cycle_id"]: r["amount"] for r in group_rows(gid)}


# @trace FR-COST-09
@tc("TC-FR-COST-09-06-IT", "TC-FR-COST-09-16-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER"])
def test_reallocation_recomputes_every_row_of_the_group(tc, role, made, put_alloc, group_rows, rows):
    j, cs = made(2000, 3000)
    gid = j["allocation_group_id"]
    r = put_alloc(gid, _put(j, cs), role=role)
    assert r.status_code == 200, r.text
    assert r.json()["allocation_group_id"] == gid and float(r.json()["amount"]) == 1200000
    assert r.json()["updated_at"] != j["updated_at"]
    assert _amounts(group_rows, gid) == {cs[0]["crop_cycle_id"]: Decimal(480000), cs[1]["crop_cycle_id"]: Decimal(720000)}
    assert {str(x["incurred_date"]) for x in group_rows(gid)} == {"2027-05-10"}  # the date of the group is kept


# @trace FR-COST-09
@tc("TC-FR-COST-09-16-IT")
def test_dropped_cycle_keeps_a_zero_row_and_a_new_cycle_gets_a_row(tc, made, put_alloc, cycles, group_rows, rows):
    j, (a, b) = made(2000, 3000)
    gid = j["allocation_group_id"]
    r = put_alloc(gid, _put(j, [a]))  # only A: B drops out
    assert r.status_code == 200, r.text
    got = _amounts(group_rows, gid)
    assert got == {a["crop_cycle_id"]: Decimal(1200000), b["crop_cycle_id"]: Decimal(0)}  # B stays, with amount 0
    assert all(x["cancelled_at"] is None for x in group_rows(gid))  # kept live, never deleted
    (c,) = cycles(5000)
    r2 = put_alloc(gid, _put(r.json(), [a, c], amount=1500000))  # C joins (A 2000 : C 5000), B still listed with 0
    assert r2.status_code == 200, r2.text
    got = _amounts(group_rows, gid)
    assert len(got) == 3 and got[b["crop_cycle_id"]] == 0
    assert got[a["crop_cycle_id"]] + got[c["crop_cycle_id"]] == Decimal(1500000)
    r3 = put_alloc(gid, _put(r2.json(), [a, b]))  # B comes back: its old row is reused, not duplicated
    assert r3.status_code == 200, r3.text
    got = _amounts(group_rows, gid)
    assert len(got) == 3 and got[c["crop_cycle_id"]] == 0 and got[b["crop_cycle_id"]] > 0
    assert sum(got.values()) == Decimal(1200000)


# @trace FR-COST-09
@tc("TC-FR-COST-09-16-IT")
def test_basis_and_explicit_amounts_can_change_and_targets_default_to_the_current_ones(tc, made, put_alloc, group_rows):
    j, (a, b) = made(2000, 3000)
    gid = j["allocation_group_id"]
    amounts = [{"crop_cycle_id": a["crop_cycle_id"], "amount": 100000}, {"crop_cycle_id": b["crop_cycle_id"], "amount": 900000}]
    r = put_alloc(gid, {"amount": 1000000, "allocation_basis": "USAGE", "allocated_amounts": amounts,
                        "reason": "사용량 기준", "expected_updated_at": j["updated_at"]})
    assert r.status_code == 200, r.text  # no target list: the current targets stay
    assert _amounts(group_rows, gid) == {a["crop_cycle_id"]: Decimal(100000), b["crop_cycle_id"]: Decimal(900000)}
    assert {x["allocation_basis"] for x in group_rows(gid)} == {"USAGE"}
    bad = put_alloc(gid, {"amount": 1000000, "allocation_basis": "USAGE", "reason": "x",
                          "expected_updated_at": r.json()["updated_at"]})
    assert bad.status_code == 422 and "allocated_amounts" in field_errors(bad)  # usage needs the figures


# @trace FR-COST-09
@tc("TC-FR-COST-09-07-IT")
def test_required_and_format_violations_are_400_and_change_nothing(tc, made, put_alloc, group_rows):
    j, cs = made(2000, 3000)
    gid = j["allocation_group_id"]
    snapshot = _amounts(group_rows, gid)
    for key in ("amount", "allocation_basis", "reason", "expected_updated_at"):
        r = put_alloc(gid, _put(j, cs, **{key: "__omit__"}))
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (key, r.text)
        assert key in field_errors(r), (key, r.text)
    for key, value in [("amount", -1), ("amount", 0), ("amount", "abc"), ("amount", True), ("amount", "1.234"),
                       ("allocation_basis", ""), ("allocation_basis", 5), ("allocation_basis", "BY_MOOD"),
                       ("target_crop_cycle_ids", []), ("target_crop_cycle_ids", "x"), ("target_crop_cycle_ids", [5]),
                       ("target_crop_cycle_ids", [cs[0]["crop_cycle_id"]] * 2), ("reason", ""), ("reason", "   "),
                       ("expected_updated_at", "yesterday")]:
        r = put_alloc(gid, _put(j, cs, **{key: value}))
        assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED", (key, value, r.text)
        assert has_field_error(r, key), (key, value, r.text)
    assert put_alloc(gid, {**_put(j, cs), "cost_category": "ETC"}).status_code == 400  # not changeable here
    assert _amounts(group_rows, gid) == snapshot


# @trace FR-COST-09
@tc("TC-FR-COST-09-08-IT", "TC-FR-COST-09-17-IT")
def test_any_closed_target_rejects_the_whole_reallocation(tc, made, put_alloc, cycles, group_rows, world, rows):
    j, (a, b) = made(2000, 3000)
    gid = j["allocation_group_id"]
    snapshot = _amounts(group_rows, gid)
    (c,) = cycles(1000)
    rows("""INSERT INTO close_period (farm_business_id, close_type, crop_cycle_id, is_active)
            VALUES (%s, 'SEASON_CLOSE', %s, TRUE)""", (world["fid"], c["crop_cycle_id"]))
    r = put_alloc(gid, _put(j, [a, b, c]))  # a NEW target is season-closed
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD" and "재오픈" in r.json()["message"]
    rows("""INSERT INTO close_period (farm_business_id, close_type, crop_cycle_id, is_active)
            VALUES (%s, 'SEASON_CLOSE', %s, TRUE)""", (world["fid"], b["crop_cycle_id"]))
    r = put_alloc(gid, _put(j, [a]))  # an EXISTING target (b, dropped by this request) is season-closed
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"
    assert _amounts(group_rows, gid) == snapshot  # nothing changed, not even the open cycle
    # the month of the group closed: the same
    month = "2027-09" if tc.endswith("08-IT") else "2028-09"  # one month per case id: the closing is farm-wide
    j2, cs2 = made(1000, 1000, incurred_date=f"{month}-10")
    rows("""INSERT INTO close_period (farm_business_id, close_type, period_year_month, is_active)
            VALUES (%s, 'MONTHLY_CLOSE', %s, TRUE)""", (world["fid"], month))
    r = put_alloc(j2["allocation_group_id"], _put(j2, cs2))
    assert r.status_code == 409 and r.json()["error_code"] == "CLOSED_PERIOD"
    assert all(x["amount"] == Decimal(500000) for x in group_rows(j2["allocation_group_id"]))


# @trace FR-COST-09
@tc("TC-FR-COST-09-09-IT", "TC-FR-COST-09-18-IT")
def test_idempotency_replay_conflict_missing_key_and_new_key_retry(tc, made, put_alloc, group_rows, rows):
    j, cs = made(2000, 3000)
    gid = j["allocation_group_id"]
    b = _put(j, cs)
    first = put_alloc(gid, b, key="put-key-1")
    assert first.status_code == 200, first.text
    again = put_alloc(gid, b, key="put-key-1")  # the first answer, applied once
    assert again.status_code == 200 and again.json() == first.json()
    audits = rows("SELECT 1 FROM audit_log WHERE entity_type='cost_log' AND entity_id=%s AND action_type='UPDATE'", (gid,))
    assert len(audits) == 1
    other = put_alloc(gid, _put(j, cs, amount=5), key="put-key-1")
    assert other.status_code == 409 and other.json()["error_code"] == "IDEMPOTENCY_CONFLICT"
    none = put_alloc(gid, b, key=None)
    assert none.status_code == 400 and "Idempotency-Key" in field_errors(none)
    retry = put_alloc(gid, b, key="put-key-2")  # lost response, NEW key, the version it read is stale now
    assert retry.status_code == 409 and retry.json()["error_code"] == "CONCURRENT_UPDATE", retry.text
    assert len(rows("SELECT 1 FROM audit_log WHERE entity_type='cost_log' AND entity_id=%s AND action_type='UPDATE'",
                    (gid,))) == 1
    assert _amounts(group_rows, gid)[cs[0]["crop_cycle_id"]] == Decimal(480000)
    bad = put_alloc(gid, _put(first.json(), cs, amount=-5), key="put-key-3")  # 4xx is not stored: fix and resend
    assert bad.status_code == 400
    assert put_alloc(gid, _put(first.json(), cs, amount=2000000), key="put-key-3").status_code == 200


# @trace FR-COST-09
@tc("TC-FR-COST-09-10-IT", "TC-FR-COST-09-18-IT")
def test_stale_updated_at_is_409_concurrent_update(tc, made, put_alloc, group_rows):
    j, cs = made(2000, 3000)
    gid = j["allocation_group_id"]
    assert put_alloc(gid, _put(j, cs, amount=1100000), role="FARM_MANAGER").status_code == 200  # someone was first
    r = put_alloc(gid, _put(j, cs, amount=1300000))  # still holds the old version
    assert r.status_code == 409 and r.json()["error_code"] == "CONCURRENT_UPDATE", r.text
    assert sum(_amounts(group_rows, gid).values()) == Decimal(1100000)


# @trace FR-COST-09
@tc("TC-FR-COST-09-11-IT")
def test_reason_is_mandatory_and_one_audit_row_keeps_before_and_after(tc, made, put_alloc, rows):
    j, cs = made(2000, 3000)
    gid = j["allocation_group_id"]
    assert put_alloc(gid, _put(j, cs, reason="__omit__")).status_code == 400
    assert put_alloc(gid, _put(j, cs, reason="")).status_code == 400
    q = "SELECT * FROM audit_log WHERE entity_type='cost_log' AND entity_id=%s AND action_type='UPDATE'"
    assert rows(q, (gid,)) == []
    assert put_alloc(gid, _put(j, cs, reason="배분 총액 정정"), role="FARM_MANAGER").status_code == 200
    (a,) = rows(q, (gid,))
    assert a["reason"] == "배분 총액 정정" and a["actor_role"] == "FARM_MANAGER" and a["performed_by"]
    assert float(a["before_value"]["amount"]) == 1000000 and float(a["after_value"]["amount"]) == 1200000
    assert len(a["before_value"]["items"]) == 2 and len(a["after_value"]["items"]) == 2


# @trace FR-COST-09
@tc("TC-FR-COST-09-16-IT")
def test_a_failure_in_the_middle_rolls_the_whole_group_back(tc, made, put_alloc, cycles, group_rows, rows, monkeypatch):
    j, (a, _b) = made(2000, 3000)
    gid = j["allocation_group_id"]
    snapshot = {x["cost_log_id"]: (x["amount"], x["updated_at"]) for x in group_rows(gid)}
    (c,) = cycles(1000)
    from app.modules.cost_allocation import service

    def boom(*args, **kwargs):
        raise RuntimeError("injected failure after the rows were rewritten")

    monkeypatch.setattr(service.audit, "record", boom)
    r = put_alloc(gid, _put(j, [a, c]))  # changes both existing rows and adds a row
    assert r.status_code == 500
    monkeypatch.undo()
    assert {x["cost_log_id"]: (x["amount"], x["updated_at"]) for x in group_rows(gid)} == snapshot
    assert len(group_rows(gid)) == 2 and rows("SELECT 1 FROM cost_log WHERE crop_cycle_id = %s", (c["crop_cycle_id"],)) == []


# @trace FR-COST-09
@tc("TC-FR-COST-09-12-IT")
def test_put_permissions_and_group_scope(tc, made, put_alloc, world, rows, group_rows):
    j, cs = made(2000, 3000)
    gid = j["allocation_group_id"]
    snapshot = _amounts(group_rows, gid)
    for role in REFUSED:
        r = put_alloc(gid, _put(j, cs), role=role)
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED", (role, r.text)
    for fq in (str(world["fid_b"]),):
        assert put_alloc(gid, _put(j, cs), farm_query=fq).status_code == 403
    assert put_alloc(gid, _put(j, cs), headers=world["h_b"]).status_code == 403  # another account: no information
    assert put_alloc(NOBODY, _put(j, cs)).status_code == 403  # unknown id answers like a foreign one
    assert put_alloc("not-a-uuid", _put(j, cs)).status_code == 404
    assert _amounts(group_rows, gid) == snapshot


# @trace FR-COST-09
@tc("TC-FR-COST-09-18-IT")
def test_cancelled_group_and_foreign_target_cannot_be_reallocated(tc, made, put_alloc, cancel_alloc, mk_cycle, group_rows):
    j, cs = made(2000, 3000)
    gid = j["allocation_group_id"]
    foreign = mk_cycle(farm="B", area=1000)
    r = put_alloc(gid, _put(j, [cs[0], foreign]))
    assert r.status_code == 403
    assert cancel_alloc(gid, {"reason": "중복 입력"}).status_code == 200
    r = put_alloc(gid, _put(j, cs))
    assert r.status_code == 409 and r.json()["error_code"] == "INVALID_STATE_TRANSITION", r.text
