"""Corrected PATCH cases of the master-code endpoints (qa 2026-11-19, PD-07 / ADR-0166; WO-106c).

TC-FR-MASTER-01-05 (crops), 01-10 (work codes), 01-12 + 05-02 (code details), 07-03 (code categories):
omit fields one at a time -> 2xx and the field keeps its value; format violation -> 400; explicit null -> 400.
@trace FR-MASTER-01, FR-MASTER-05, FR-MASTER-07
"""
from __future__ import annotations

from factories.wo106c_patch_cases import check_patch_case
from helpers import API, detail_id, group_id, make_category, make_crop, make_detail
from mc_tcmark import tcs


# @trace FR-MASTER-01
@tcs("TC-FR-MASTER-01-05-IT")
def test_patch_crop_omission_violation_and_null(tc, client, hdr, rows, track, uniq):
    veg = detail_id(rows, "CROP_CATEGORY", "VEGETABLE")
    check_patch_case(
        client, hdr["FARM_OWNER"],
        make=lambda i: make_crop(client, hdr["SYS_ADMIN"], track, f"{uniq}{i}", rows=rows),
        url=lambda r: f"{API}/crops/{r['crop_id']}",
        normal=lambda i: {"crop_code": f"{uniq}Z{i}", "category_detail_id": veg, "name": f"새이름{i}"},
        bad={"crop_code": "", "category_detail_id": "not-a-uuid", "name": ""},
        snapshot=lambda r: rows("SELECT * FROM crop_master WHERE crop_id = %s", (r["crop_id"],)),
    )


# @trace FR-MASTER-01
@tcs("TC-FR-MASTER-01-10-IT")
def test_patch_work_code_omission_violation_and_null(tc, client, hdr, rows, track, uniq):
    area = detail_id(rows, "WORK_AREA", "WATER")
    other_area = str(rows("SELECT d.detail_id FROM code_detail d JOIN code_category c USING (category_id) "
                          "WHERE c.category_group = 'WORK_AREA' AND d.detail_id <> %s LIMIT 1", (area,))[0]["detail_id"])
    stage = detail_id(rows, "GROWTH_STAGE", "RICE-STAGE-SEED")
    other_stage = str(rows("SELECT d.detail_id FROM code_detail d JOIN code_category c USING (category_id) "
                           "WHERE c.category_group = 'GROWTH_STAGE' AND d.detail_id <> %s LIMIT 1",
                           (stage,))[0]["detail_id"])

    def make(i):
        r = client.post(f"{API}/work-codes", json={"work_code": f"RICE-{uniq}{i}", "work_area_detail_id": area,
                                                  "growth_stage_detail_id": stage, "work_name": "시험 작업"},
                        headers=hdr["SYS_ADMIN"])
        assert r.status_code == 201, r.text
        track("work_code", "work_code_id", r.json()["work_code_id"])
        return r.json()

    check_patch_case(
        client, hdr["FARM_OWNER"], make=make,
        url=lambda r: f"{API}/work-codes/{r['work_code_id']}",
        normal=lambda i: {"work_code": f"RICE-{uniq}Z{i}", "work_area_detail_id": other_area,
                          "growth_stage_detail_id": other_stage, "work_name": f"새 작업{i}"},
        bad={"work_code": "", "work_area_detail_id": "not-a-uuid", "growth_stage_detail_id": "not-a-uuid",
             "work_name": ""},
        snapshot=lambda r: rows("SELECT * FROM work_code WHERE work_code_id = %s", (r["work_code_id"],)),
    )


# @trace FR-MASTER-01, FR-MASTER-05
@tcs("TC-FR-MASTER-01-12-IT", "TC-FR-MASTER-05-02-IT")
def test_patch_code_detail_omission_violation_and_null(tc, client, hdr, rows, track, uniq):
    gid = group_id(rows, "UNIT_TYPE")
    check_patch_case(
        client, hdr["FARM_OWNER"],
        make=lambda i: make_detail(client, hdr["SYS_ADMIN"], track, gid, f"X{uniq}{i}"),
        url=lambda r: f"{API}/code-details/{r['detail_id']}",
        normal=lambda i: {"detail_name": f"새 이름{i}", "review_status": "REVIEWED", "is_active": True},
        bad={"detail_name": "", "review_status": "", "is_active": ""},
        snapshot=lambda r: rows("SELECT * FROM code_detail WHERE detail_id = %s", (r["detail_id"],)),
    )


# @trace FR-MASTER-07
@tcs("TC-FR-MASTER-07-03-IT")
def test_patch_code_category_omission_violation_and_null(tc, client, hdr, rows, track, uniq):
    check_patch_case(
        client, hdr["FARM_OWNER"],
        make=lambda i: make_category(client, hdr["SYS_ADMIN"], track, f"{uniq}{i}"),
        url=lambda r: f"{API}/code-categories/{r['category_id']}",
        normal=lambda i: {"category_name": f"새 이름{i}"},
        bad={"category_name": ""},
        snapshot=lambda r: rows("SELECT * FROM code_category WHERE category_id = %s", (r["category_id"],)),
    )


# @trace FR-MASTER-01
@tcs("TC-FR-MASTER-01-22-IT")
def test_crop_retirement_keeps_data_audits_the_reason_and_rejects_is_active_in_patch(tc, client, hdr, rows, track, uniq):
    """Corrected 01-22: PATCH body is_active is 400; cancel(reason) retires the crop (selectable list excludes it,
    default list and single read keep the data), reason + audit are recorded, nothing is physically deleted."""
    h = hdr["SYS_ADMIN"]
    c = make_crop(client, h, track, uniq, rows=rows)
    cid = c["crop_id"]
    r = client.patch(f"{API}/crops/{cid}", json={"is_active": False}, headers=h)
    assert r.status_code == 400 and r.json()["error_code"] == "VALIDATION_FAILED"
    assert rows("SELECT cancelled_at FROM crop_master WHERE crop_id = %s", (cid,))[0]["cancelled_at"] is None
    assert client.post(f"{API}/crops/{cid}/cancel", json={"reason": "비활성화 사유"}, headers=h).status_code == 200
    sel = {i["crop_id"] for i in client.get(f"{API}/crops?selectable=true", headers=h).json()["items"]}
    assert cid not in sel
    assert cid in {i["crop_id"] for i in client.get(f"{API}/crops", headers=h).json()["items"]}
    assert client.get(f"{API}/crops/{cid}", headers=h).json()["name"] == c["name"]
    row = rows("SELECT * FROM crop_master WHERE crop_id = %s", (cid,))[0]
    assert row["cancel_reason"] == "비활성화 사유" and row["cancelled_by"] and row["cancelled_at"]
    a = rows("SELECT * FROM audit_log WHERE entity_id = %s AND action_type = 'CANCEL'", (cid,))
    assert len(a) == 1 and a[0]["reason"] == "비활성화 사유"
