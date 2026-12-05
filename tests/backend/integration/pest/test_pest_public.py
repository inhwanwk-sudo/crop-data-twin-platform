"""Public service functions of the pest module for WO-403 (FR-PEST-01; ADR-0103, PD-33) and the pure rules.

``pest_context_for_ai`` returns only values the AI request may carry (ADR-0103 section 1): crop, growth stage (filled by
the caller from the growth module, so ``None`` here), pest code, severity, month of occurrence and the damaged area. No
field identifier, coordinate, action text, photo or user key.

@trace FR-PEST-01
"""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

import pytest

ALLOWED_KEYS = {"crop_code", "growth_stage_code", "pest_code", "severity_level", "occurred_month", "damaged_area_m2"}


# ---- pure rules -----------------------------------------------------------------------------------------------------------

def test_ai_context_whitelist_keeps_only_the_six_allowed_keys():
    from app.modules.pest import rules

    facts = {
        "crop_code": "RICE", "pest_code": "BLAST", "severity_level": "HIGH", "occurred_date": date(2027, 5, 10),
        "damaged_area_m2": Decimal("500.50"),
        # everything below must never leave
        "field_id": uuid.uuid4(), "crop_cycle_id": "2027-F1-RICE-V1-TRANSPLANT_GENERAL-0001", "action_taken": "약제",
        "created_by": uuid.uuid4(), "work_log_id": uuid.uuid4(), "photos": ["a.jpg"], "location": (1.0, 2.0),
        "farm_business_id": uuid.uuid4(), "pest_log_id": uuid.uuid4(),
    }
    out = rules.build_ai_context(facts)
    assert set(out) == ALLOWED_KEYS
    assert out == {"crop_code": "RICE", "growth_stage_code": None, "pest_code": "BLAST", "severity_level": "HIGH",
                   "occurred_month": "2027-05", "damaged_area_m2": 500.5}
    assert set(rules.build_ai_context({})) == ALLOWED_KEYS  # a missing value is None, never a missing key


@pytest.mark.parametrize("area", [None, 0, Decimal(0), Decimal("12.5")])
def test_ai_context_area_is_a_plain_number_or_none(area):
    from app.modules.pest import rules

    out = rules.build_ai_context({"damaged_area_m2": area})["damaged_area_m2"]
    assert out is None if area is None else isinstance(out, float | int)


def test_rules_parse_helpers():
    from app.modules.pest import rules

    assert rules.SEVERITY_LEVELS == ("LOW", "MEDIUM", "HIGH")
    assert rules.MAX_PHOTOS == 5 and rules.MAX_PC_PHOTOS == 3 and rules.CHANNELS == ("MOBILE", "PC")


# ---- public functions ---------------------------------------------------------------------------------------------------------

def test_public_names_are_exported():
    from app.modules import pest

    for name in ("get_pest_log", "pest_context_for_ai", "link_ai_response", "register_ai_summary_provider",
                 "register_observation_target_check"):
        assert name in pest.__all__ and callable(getattr(pest, name))


def test_pest_context_for_ai_reads_the_stored_log_and_leaks_nothing(scene, mk_log, engine, add_photo):
    from app.modules.pest import pest_context_for_ai

    cycle = scene()
    log = mk_log(cycle, severity_level="HIGH", damaged_area_m2=320, occurred_date="2027-06-03")
    add_photo(log["pest_log_id"])
    with engine.connect() as conn:
        ctx = pest_context_for_ai(conn, log["pest_log_id"])
    assert set(ctx) == ALLOWED_KEYS
    assert ctx["pest_code"] == "BLAST" and ctx["severity_level"] == "HIGH" and ctx["occurred_month"] == "2027-06"
    assert ctx["damaged_area_m2"] == 320 and ctx["growth_stage_code"] is None and ctx["crop_code"]
    blob = repr(ctx)
    for forbidden in (cycle["crop_cycle_id"], str(cycle["field_id"]), log["pest_log_id"], "약제 살포", "jpg"):
        assert forbidden not in blob


def test_pest_context_for_ai_unknown_or_cancelled_log(scene, mk_log, cancel_p, engine):
    from app.core.errors import AppError
    from app.modules.pest import pest_context_for_ai

    log = mk_log(scene())
    assert cancel_p(log["pest_log_id"], {"reason": "오기록"}).status_code == 200
    with engine.connect() as conn:
        with pytest.raises(AppError) as cancelled:
            pest_context_for_ai(conn, log["pest_log_id"])
        assert cancelled.value.error_code == "INVALID_STATE_TRANSITION"
        with pytest.raises(AppError) as unknown:
            pest_context_for_ai(conn, str(uuid.uuid4()))
        assert unknown.value.error_code == "NOT_FOUND"
        with pytest.raises(AppError) as bad:
            pest_context_for_ai(conn, "not-a-uuid")
        assert bad.value.error_code == "NOT_FOUND"


def test_link_ai_response_sets_the_link_and_detail_shows_it(scene, mk_log, engine, rf, get_p, rows, monkeypatch):
    from app.modules.pest import link_ai_response, service

    # WO-403 registers its summary provider at application start; this test is about the state before one exists
    monkeypatch.setattr(service, "_ai_summary_provider", None)

    log = mk_log(scene())
    resp = rf.insert("ai_response_log", feature_code="PEST_ADVICE")
    updated_before = rows("SELECT updated_at FROM pest_disease_log WHERE pest_log_id = %s", (log["pest_log_id"],))[0]
    with engine.begin() as conn:
        link_ai_response(conn, log["pest_log_id"], resp["response_id"])
    d = get_p(f"/{log['pest_log_id']}").json()
    assert d["ai_response_id"] == str(resp["response_id"]) and d["ai_advice"] is None  # no provider registered yet
    # linking the advice is not a user correction: the optimistic-lock token stays
    assert rows("SELECT updated_at FROM pest_disease_log WHERE pest_log_id = %s",
                (log["pest_log_id"],))[0] == updated_before


def test_link_ai_response_rules(scene, mk_log, cancel_p, engine, rf):
    from app.core.errors import AppError
    from app.modules.pest import link_ai_response

    log = mk_log(scene())
    resp = rf.insert("ai_response_log", feature_code="PEST_ADVICE")
    with engine.begin() as conn:
        with pytest.raises(AppError) as unknown_resp:
            link_ai_response(conn, log["pest_log_id"], uuid.uuid4())
        assert unknown_resp.value.error_code == "UNPROCESSABLE"
        with pytest.raises(AppError) as unknown_log:
            link_ai_response(conn, uuid.uuid4(), resp["response_id"])
        assert unknown_log.value.error_code == "NOT_FOUND"
    assert cancel_p(log["pest_log_id"], {"reason": "오기록"}).status_code == 200
    with engine.begin() as conn:
        with pytest.raises(AppError) as cancelled:
            link_ai_response(conn, log["pest_log_id"], resp["response_id"])
        assert cancelled.value.error_code == "INVALID_STATE_TRANSITION"


def test_ai_summary_provider_fills_the_detail_and_only_for_a_linked_log(scene, mk_log, engine, rf, get_p):
    from app.modules import pest
    from app.modules.pest import service

    log = mk_log(scene())
    plain = mk_log(scene())
    resp = rf.insert("ai_response_log", feature_code="PEST_ADVICE")
    with engine.begin() as conn:
        pest.link_ai_response(conn, log["pest_log_id"], resp["response_id"])
    calls: list = []
    registered_at_start = service._ai_summary_provider  # WO-403's provider; put back at the end
    service._ai_summary_provider = None

    def provider(conn, response_id):
        calls.append(response_id)
        return {"response_id": str(response_id), "review_status": "DRAFT"}

    pest.register_ai_summary_provider(provider)
    try:
        d = get_p(f"/{log['pest_log_id']}").json()
        assert d["ai_advice"] == {"response_id": str(resp["response_id"]), "review_status": "DRAFT"}
        assert get_p(f"/{plain['pest_log_id']}").json()["ai_advice"] is None
        assert calls == [resp["response_id"]] or [str(c) for c in calls] == [str(resp["response_id"])]
        with pytest.raises(ValueError):
            pest.register_ai_summary_provider(provider)  # one provider
    finally:
        service._ai_summary_provider = None
    assert get_p(f"/{log['pest_log_id']}").json()["ai_advice"] is None
    service._ai_summary_provider = registered_at_start


def test_get_pest_log_checks_access_for_the_caller(scene, mk_log, engine, world):
    from app.core.errors import AppError
    from app.core.permissions import authorize
    from app.modules.pest import get_pest_log

    log = mk_log(scene())
    fid = uuid.UUID(str(world["fid"]))
    with engine.connect() as conn:
        ctx = authorize(conn, uuid.UUID(str(world["users"]["FARM_MANAGER"]["app_user_id"])), "PEST_DISEASE_VIEW", fid)
        assert get_pest_log(conn, ctx, log["pest_log_id"])["pest_log_id"] == log["pest_log_id"]
        ctx_fw2 = authorize(conn, uuid.UUID(str(world["fw2"]["app_user_id"])), "PEST_DISEASE_VIEW", fid)
        with pytest.raises(AppError) as denied:
            get_pest_log(conn, ctx_fw2, log["pest_log_id"])  # a worker without an assignment on the cycle
        assert denied.value.error_code == "PERMISSION_DENIED"
