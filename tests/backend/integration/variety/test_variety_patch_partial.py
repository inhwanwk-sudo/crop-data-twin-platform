"""Corrected PATCH case TC-FR-MASTER-02-05 (PATCH /varieties/{id}; qa 2026-11-19, PD-07 / ADR-0166; WO-106c).

@trace FR-MASTER-02
"""
from __future__ import annotations

import pytest
from factories.wo106c_patch_cases import check_patch_case
from var_tcmark import tcs

API = "/api/v1"


@pytest.fixture()
def crop(client, hdr, rows, track, uniq):
    cat = rows("""SELECT d.detail_id FROM code_detail d JOIN code_category c USING (category_id)
                   WHERE c.category_group = 'CROP_CATEGORY' AND d.detail_code = 'GRAIN'""")[0]["detail_id"]
    r = client.post(f"{API}/crops", json={"crop_code": "V" + uniq, "category_detail_id": str(cat), "name": "품종시험"},
                    headers=hdr["SYS_ADMIN"])
    assert r.status_code == 201, r.text
    track("crop_master", "crop_id", r.json()["crop_id"])
    return r.json()


# @trace FR-MASTER-02
@tcs("TC-FR-MASTER-02-05-IT")
def test_patch_variety_omission_violation_and_null(tc, client, hdr, rows, crop, track, uniq):
    def make(i):
        r = client.post(f"{API}/crops/{crop['crop_id']}/varieties",
                        json={"variety_code": f"V{uniq}{i}", "variety_name": "시험품종", "confidence_level": "B",
                              "review_status": "DRAFT", "attributes": {"maturity": "중생"}}, headers=hdr["SYS_ADMIN"])
        assert r.status_code == 201, r.text
        track("crop_variety", "variety_id", r.json()["variety_id"])
        return r.json()

    check_patch_case(
        client, hdr["FARM_OWNER"], make=make,
        url=lambda r: f"{API}/varieties/{r['variety_id']}",
        normal=lambda i: {"variety_code": f"V{uniq}Z{i}", "confidence_level": "A", "review_status": "REVIEWED",
                          "attributes": {"maturity": "만생"}},
        bad={"variety_code": "", "confidence_level": "", "review_status": "", "attributes": "x"},
        snapshot=lambda r: rows("SELECT * FROM crop_variety WHERE variety_id = %s", (r["variety_id"],)),
    )
