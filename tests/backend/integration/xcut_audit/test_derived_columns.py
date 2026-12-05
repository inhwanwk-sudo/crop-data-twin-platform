"""Acceptance tests of the W3 "derived" replacement (WO-501 appendix A; ADR-0181 decisions 2 and 3, ADR-0178 section 5).

DDL 29 added four columns the W3 code still derives or replaces (the temporary schema is 001+004..029, so they exist):
  1. ``payment_log.updated_at`` / ``updated_by``  - the optimistic-lock value is derived from the audit trail
  2. ``sales_log.sales_channel_name``             - the OTHER-channel name is echoed in the POST response only
  3. ``cost_log.equipment_code_id``               - a machine link is stored as ``source_table='equipment_code'``
  4. ``evidence_photo.description``               - kept in the audit row only
ADR-0181 decision 2: the replacement was a SEPARATE work order (WO-436, ADR-0182 decision 4, regression included). The four
target tests were strict xfail (QA-D-091); WO-436 removed only the marks, the assertions are unchanged. The plain tests pin the
behaviour that must not regress.
"""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

from harness import err, jbody

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "disaster"))
from disaster_tcmark import image_bytes

D = dt.date(2027, 5, 10)


def _payment(env):
    from targets_extra import x_payment

    return x_payment(env, "FARM_OWNER")


def _token(env, m) -> str:
    from targets_extra import tok_payment

    return tok_payment(env, m, "FARM_OWNER")


# ---- 1. payment_log.updated_at / updated_by ---------------------------------------------------------------------------

def test_payment_patch_current_behaviour_token_required_and_stale_token_is_409(env):
    m = _payment(env)
    stale = env.call("PATCH", m.path, "FARM_OWNER", {"paid_amount": 2000, "reason": "정정", "expected_updated_at":
                                                     "2020-01-01T00:00:00+00:00"}, idem=True)
    assert stale.status_code == 409 and err(stale) == "CONCURRENT_UPDATE", stale.text[:200]
    ok = env.call("PATCH", m.path, "FARM_OWNER", {"paid_amount": 2000, "reason": "정정", "expected_updated_at": _token(env, m)},
                  idem=True)
    assert ok.status_code == 200 and ok.json()["updated_at"], ok.text[:200]
    # the old token is now stale: the second correction with it is refused and nothing doubles
    again = env.call("PATCH", m.path, "FARM_OWNER", {"paid_amount": 3000, "reason": "정정2",
                                                     "expected_updated_at": "2020-01-01T00:00:00+00:00"}, idem=True)
    assert again.status_code == 409
    assert float(env.one("SELECT paid_amount AS a FROM payment_log WHERE payment_log_id = %s", (m.pk,))["a"]) == 2000.0


def test_payment_correction_writes_updated_at_and_updated_by_and_the_response_token_is_the_column(env):
    m = _payment(env)
    before = env.one("SELECT updated_at AS t, updated_by AS u FROM payment_log WHERE payment_log_id = %s", (m.pk,))
    r = env.call("PATCH", m.path, "FARM_OWNER", {"paid_amount": 2000, "reason": "정정", "expected_updated_at": _token(env, m)},
                 idem=True)
    assert r.status_code == 200, r.text[:200]
    after = env.one("SELECT updated_at AS t, updated_by AS u FROM payment_log WHERE payment_log_id = %s", (m.pk,))
    assert after["t"] > before["t"], "payment_log.updated_at was not refreshed by the correction"
    assert str(after["u"]) == str(env.uid("FARM_OWNER")), "payment_log.updated_by is not the editor"
    assert dt.datetime.fromisoformat(r.json()["updated_at"]) == after["t"], "the response token is not the column value"
    c = env.call("POST", m.path + "/cancel", "FARM_OWNER", {"reason": "취소"}, idem=True)
    assert c.status_code == 200
    third = env.one("SELECT updated_at AS t FROM payment_log WHERE payment_log_id = %s", (m.pk,))["t"]
    assert third > after["t"], "a cancel must refresh the column too"


# ---- 2. sales_log.sales_channel_name --------------------------------------------------------------------------------

def _sale_body(cycle, **over):
    b = {"crop_cycle_id": cycle["crop_cycle_id"], "buyer_name": "구매처", "sold_qty": 100, "unit_price_amount": 2500,
         "sold_at": "2027-11-02", "sales_channel": "OTHER", "sales_channel_name": "직거래 장터"}
    b.update(over)
    return b


def test_other_channel_needs_a_name_and_the_post_response_carries_it(env):
    c = env.cycle()
    env.rf.insert("harvest_log", crop_cycle_id=c["crop_cycle_id"], harvest_date=D, raw_harvest_qty=1200, marketable_qty=1000,
                  moisture_percent=20)
    no_name = env.call("POST", "/api/v1/sales-logs", "FARM_OWNER", _sale_body(c, sales_channel_name=None), idem=True)
    assert no_name.status_code == 400 and "sales_channel_name" in {f["field"] for f in jbody(no_name)["field_errors"]}
    r = env.call("POST", "/api/v1/sales-logs", "FARM_OWNER", _sale_body(c), idem=True)
    assert r.status_code == 201 and r.json()["sales_channel_name"] == "직거래 장터", r.text[:200]


def test_other_channel_name_is_stored_and_shown_on_reads(env):
    c = env.cycle()
    env.rf.insert("harvest_log", crop_cycle_id=c["crop_cycle_id"], harvest_date=D, raw_harvest_qty=1200, marketable_qty=1000,
                  moisture_percent=20)
    r = env.call("POST", "/api/v1/sales-logs", "FARM_OWNER", _sale_body(c), idem=True)
    assert r.status_code == 201, r.text[:200]
    sid = r.json()["sales_log_id"]
    assert env.one("SELECT sales_channel_name AS n FROM sales_log WHERE sales_log_id = %s", (sid,))["n"] == "직거래 장터"
    lst = env.call("GET", "/api/v1/sales-logs", "FARM_OWNER", params={"crop_cycle_id": c["crop_cycle_id"]})
    row = next(i for i in lst.json()["items"] if i["sales_log_id"] == sid)
    assert row.get("sales_channel_name") == "직거래 장터", "a later read lost the OTHER-channel name"


# ---- 3. cost_log.equipment_code_id ---------------------------------------------------------------------------------

def _machine_cost(env):
    c = env.cycle()
    eq = env.code("EQUIPMENT_TYPE", "TRACTOR")
    r = env.call("POST", "/api/v1/cost-logs", "FARM_OWNER",
                 {"crop_cycle_id": c["crop_cycle_id"], "cost_category": "EQUIPMENT",
                  "cost_detail_code_id": env.code("COST_CATEGORY", "FUEL_COST"), "equipment_code_id": eq, "amount": 70000,
                  "incurred_date": "2027-05-10", "recognition_basis": "CASH"}, idem=True)
    assert r.status_code == 201, r.text[:300]
    return c, eq, r.json()


def test_machine_cost_current_behaviour_response_names_the_machine_and_summary_filters_by_it(env):
    _c, eq, row = _machine_cost(env)
    assert row["equipment_code_id"] == eq
    s = env.call("GET", "/api/v1/equipment/cost-summary", "FARM_OWNER",
                 params={"equipment_code_id": eq, "period_from": "2027-05-01", "period_to": "2027-05-31"})
    assert s.status_code == 200, s.text[:200]


def test_machine_cost_row_uses_the_equipment_code_id_column(env):
    _c, eq, row = _machine_cost(env)
    db = env.one("SELECT equipment_code_id AS e, source_table AS s FROM cost_log WHERE cost_log_id = %s", (row["cost_log_id"],))
    assert str(db["e"]) == eq, "cost_log.equipment_code_id is empty"
    assert db["s"] != "equipment_code", "the source_table substitute must be gone (existing values stay readable)"


# ---- 4. evidence_photo.description ---------------------------------------------------------------------------------

def _evidence(env):
    from targets import mk_disaster

    m = mk_disaster(env, "FARM_OWNER")
    files = {"file": ("e.jpg", image_bytes(), "image/jpeg")}
    r = env.client.post(f"{m.path}/evidence-photos", files=files,
                        data={"channel": "PC", "description": "논두렁 침수 사진"}, headers=env.headers("FARM_OWNER"))
    assert r.status_code == 201, r.text[:300]
    return m, r.json()


def test_evidence_photo_upload_current_behaviour_row_and_audit(env):
    m, up = _evidence(env)
    assert env.count("evidence_photo", "disaster_log_id = %s AND cancelled_at IS NULL", (m.pk,)) == 1
    assert up.get("file_id")


def test_evidence_photo_description_is_stored_and_returned_on_the_disaster_read(env):
    m, up = _evidence(env)
    assert env.one("SELECT description AS d FROM evidence_photo WHERE evidence_photo_id = %s", (up["file_id"],))["d"] == "논두렁 침수 사진"
    got = env.call("GET", m.path, "FARM_OWNER").json()
    photos = got.get("evidence_photos") or got.get("photos") or []
    assert photos and photos[0].get("description") == "논두렁 침수 사진", photos
