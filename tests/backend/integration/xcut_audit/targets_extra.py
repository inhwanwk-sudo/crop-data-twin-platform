"""Correction / cancellation routes OUTSIDE the 23-endpoint catalogue (WO-501 step 2; PPM-W5 assumption 9).

Found by the route inventory (``reports/w5_route_inventory.json``): every PATCH / PUT / cancel / end / reject route of a
business record whose API spec row says ``reason(필수)``. They get the same four checks (reason required, audit
before/after, closed period 409, state 409) as ``TARGETS``; their cases are added to ``test_cases.csv`` with the
``[보강:<TAG>]`` title form so the binding is data-driven. Runs as FARM_OWNER unless ``roles`` says otherwise.
"""
from __future__ import annotations

import datetime as dt
import uuid

from targets import REASON, D, Made, Target, _cancel_row, _cancelled

OWNER = ("FARM_OWNER",)


def x_cost(env, role):
    c = env.cycle()
    row = env.rf.insert("cost_log", crop_cycle_id=c["crop_cycle_id"], cost_category="ETC", cost_origin="DIRECT",
                        amount=1000, recognition_basis="MANAGEMENT", incurred_date=D)
    return Made(f"/api/v1/cost-logs/{row['cost_log_id']}", row["cost_log_id"], c["crop_cycle_id"])


def x_harvest(env, role):
    c = env.cycle()
    row = env.rf.insert("harvest_log", crop_cycle_id=c["crop_cycle_id"], harvest_date=D, raw_harvest_qty=1200,
                        marketable_qty=1000, moisture_percent=20, created_by=env.uid(role), user_id=env.uid(role))
    return Made(f"/api/v1/harvest-logs/{row['harvest_log_id']}", row["harvest_log_id"], c["crop_cycle_id"])


def _sale(env, role, status="PENDING"):
    c = env.cycle()
    env.rf.insert("harvest_log", crop_cycle_id=c["crop_cycle_id"], harvest_date=D, raw_harvest_qty=1200,
                  marketable_qty=1000, moisture_percent=20)
    sale = env.rf.insert("sales_log", crop_cycle_id=c["crop_cycle_id"], sold_qty=100, unit_price_amount=2500,
                         sales_amount=250000, sold_at=D, approval_status=status, created_by=env.uid(role))
    return c, sale


def x_sale(env, role):
    c, s = _sale(env, role)
    return Made(f"/api/v1/sales-logs/{s['sales_log_id']}", s["sales_log_id"], c["crop_cycle_id"])


def x_settlement(env, role):
    c, s = _sale(env, role, "CONFIRMED")
    st = env.rf.insert("settlement_log", sales_log_id=s["sales_log_id"], settlement_amount=250000,
                       approval_status="CONFIRMED", created_by=env.uid(role))
    return Made(f"/api/v1/settlements/{st['settlement_log_id']}", st["settlement_log_id"], c["crop_cycle_id"])


def x_payment(env, role):
    c, s = _sale(env, role, "CONFIRMED")
    st = env.rf.insert("settlement_log", sales_log_id=s["sales_log_id"], settlement_amount=250000,
                       approval_status="CONFIRMED")
    pay = env.rf.insert("payment_log", settlement_log_id=st["settlement_log_id"], paid_amount=1000,
                        paid_at=D, created_by=env.uid("FARM_OWNER"))
    return Made(f"/api/v1/payments/{pay['payment_log_id']}", pay["payment_log_id"], c["crop_cycle_id"],
                extra={"settlement": st["settlement_log_id"]})


def tok_sale(env, m, role):
    return env.one("SELECT updated_at AS t FROM sales_log WHERE sales_log_id = %s", (m.pk,))["t"].isoformat()


def tok_payment(env, m, role):
    """The lock value of a payment is its ``updated_at`` column (DDL 29, ADR-0178 section 5; WO-436 / QA-D-091 replaced the
    earlier derivation from the audit trail)."""
    return env.one("SELECT updated_at AS t FROM payment_log WHERE payment_log_id = %s", (m.pk,))["t"].isoformat()


def x_work_log(env, role):
    c = env.cycle()
    row = env.rf.insert("work_log", crop_cycle_id=c["crop_cycle_id"], log_date=D, created_by=env.uid(role),
                        user_id=env.uid(role), details="기존 내용")
    return Made(f"/api/v1/work-logs/{row['work_log_id']}", row["work_log_id"], c["crop_cycle_id"])


def x_plan(env, role):
    c = env.cycle()
    row = env.rf.insert("work_plan", crop_cycle_id=c["crop_cycle_id"], planned_date=D, status="PLANNED",
                        created_by=env.uid(role), assignee_id=env.uid("FARM_MANAGER"))
    return Made(f"/api/v1/work-plans/{row['work_plan_id']}", row["work_plan_id"], c["crop_cycle_id"], lock="season",
                extra={"assignee": env.uid("FIELD_WORKER")})


def x_plot(env, role):
    f = env.rf.insert("field", farm_business_id=env.fid, area_m2=1000)
    row = env.rf.insert("field_plot", field_id=f["field_id"], plot_code="P" + uuid.uuid4().hex[:6], area_m2=100,
                        plot_name="기존 구획")
    return Made(f"/api/v1/plots/{row['plot_id']}", row["plot_id"], None, lock=None)


def x_variety(env, role):
    crop = env.rf.insert("crop_master")
    row = env.rf.insert("crop_variety", crop_id=crop["crop_id"])
    return Made(f"/api/v1/varieties/{row['variety_id']}", row["variety_id"], None, lock=None)


def x_assignment(env, role):
    c = env.cycle()
    u = env.user("FARM_MANAGER")
    row = env.rf.insert("field_assignment", crop_cycle_id=c["crop_cycle_id"], user_id=u["app_user_id"])
    return Made(f"/api/v1/field-assignments/{row['field_assignment_id']}", row["field_assignment_id"], None, lock=None)


def x_invitation(env, role):
    row = env.rf.insert("farm_business_invitation", farm_business_id=env.fid, invited_by=env.uid("FARM_OWNER"),
                        status="PENDING")
    return Made(f"/api/v1/invitations/{row['invitation_id']}", row["invitation_id"], None, lock=None)


def x_nav(env, role):
    row = env.rf.insert("nav_menu", menu_key="m" + uuid.uuid4().hex[:8], sort_order=900)
    return Made(f"/api/v1/nav-menu-items/{row['nav_menu_id']}", row["nav_menu_id"], None, lock=None)


def x_lease(env, role):
    f = env.rf.insert("field", farm_business_id=env.fid)
    row = env.rf.insert("field_lease_contract", field_id=f["field_id"], created_by=env.uid(role),
                        contract_start_date=dt.date(2027, 1, 1), is_renewed=False)
    return Made(f"/api/v1/lease-contracts/{row['lease_contract_id']}", row["lease_contract_id"], None, lock=None)


def x_cycle_plan(env, role):
    c = env.cycle(status="PLANNED")
    return Made(f"/api/v1/crop-cycles/{c['crop_cycle_id']}", c["crop_cycle_id"], c["crop_cycle_id"])


def x_field(env, role):
    f = env.rf.insert("field", farm_business_id=env.fid)
    return Made(f"/api/v1/fields/{f['field_id']}", f["field_id"], None, lock=None)


def x_eq_usage(env, role):
    log = x_work_log(env, "FARM_OWNER")
    r = env.call("POST", f"/api/v1/work-logs/{log.pk}/equipment", "FARM_OWNER",
                 {"equipment_code_id": env.code("EQUIPMENT_TYPE", "TRACTOR"), "ownership_type": "RENTED", "usage_hours": 3,
                  "rate_basis": "HOUR", "unit_rate_amount": 30000})
    assert r.status_code == 201, r.text[:300]
    uid = r.json()["equipment_usage_id"]
    return Made(f"/api/v1/equipment-usages/{uid}", uid, log.cycle)


def x_labor_usage(env, role):
    log = x_work_log(env, "FARM_OWNER")
    r = env.call("POST", f"/api/v1/work-logs/{log.pk}/labor", "FARM_OWNER",
                 {"labor_type": "SELF", "paid_yn": False, "work_hours": 4})
    assert r.status_code == 201, r.text[:300]
    uid = r.json()["labor_usage_id"]
    return Made(f"/api/v1/labor-usages/{uid}", uid, log.cycle)


def _t(n, method, tpl, perm, kind, table, pk, entity, make, body, tags, **kw) -> Target:
    return Target(n, method, tpl, perm, kind, table, pk, entity, make, body, tags=tags, roles=kw.pop("roles", OWNER), **kw)


VAL = ("VALID", "AUDIT", "PERM")


def _sale_cancelled(env, m):
    env.rows("UPDATE sales_log SET approval_status = 'CANCELLED' WHERE sales_log_id = %s", (m.pk,))


EXTRA: list[Target] = [
    _t(101, "PATCH", "/cost-logs/{id}", "COST_CREATE", "PATCH", "cost_log", "cost_log_id", "cost_log", x_cost,
       lambda m: {"amount": 1500, "reason": REASON}, VAL + ("CLOSED", "PATCH_CANCELLED"), changed=("amount", 1000.0, 1500.0),
       cancelled_state=_cancel_row("cost_log", "cost_log_id"),
       actions=("UPDATE",), idem=True, format_violations=({"amount": "abc"}, {"amount": -5})),
    _t(102, "PATCH", "/harvest-logs/{id}", "HARVEST_CREATE", "PATCH", "harvest_log", "harvest_log_id", "harvest_log",
       x_harvest, lambda m: {"raw_harvest_qty": 1300, "reason": REASON}, VAL + ("CLOSED", "PATCH_CANCELLED", "FW_OWN"),
       cancelled_state=_cancel_row("harvest_log", "harvest_log_id"),
       changed=("raw_harvest_qty", 1200.0, 1300.0), actions=("UPDATE",),
       format_violations=({"raw_harvest_qty": "abc"}, {"harvest_date": "not-a-date"})),
    _t(103, "PATCH", "/sales-logs/{id}", "SALES_CREATE", "PATCH", "sales_log", "sales_log_id", "sales_log", x_sale,
       lambda m: {"sold_qty": 90, "reason": REASON}, VAL + ("CLOSED", "PATCH_CANCELLED"), changed=("sold_qty", 100.0, 90.0),
       cancelled_state=_sale_cancelled,
       actions=("UPDATE",), idem=True, token=tok_sale,
       format_violations=({"sold_qty": "abc"}, {"sold_at": "not-a-date"})),
    _t(104, "POST", "/sales-logs/{id}/cancel", "SALES_CREATE", "CANCEL", "sales_log", "sales_log_id", "sales_log",
       x_sale, lambda m: {"reason": REASON}, VAL + ("STATE", "CLOSED"), idem=True,
       terminal=lambda env, m: env.one("SELECT approval_status FROM sales_log WHERE sales_log_id = %s",
                                       (m.pk,))["approval_status"] == "CANCELLED"),
    _t(105, "POST", "/settlements/{id}/cancel", "SETTLEMENT_CONFIRM", "CANCEL", "settlement_log", "settlement_log_id",
       "settlement_log", x_settlement, lambda m: {"reason": REASON}, VAL + ("STATE", "CLOSED"), idem=True,
       terminal=lambda env, m: env.one("SELECT approval_status FROM settlement_log WHERE settlement_log_id = %s",
                                       (m.pk,))["approval_status"] == "CANCELLED"),
    _t(106, "PATCH", "/payments/{id}", "SETTLEMENT_CREATE", "PATCH", "payment_log", "payment_log_id", "payment_log",
       x_payment, lambda m: {"paid_amount": 2000, "reason": REASON}, VAL + ("CLOSED", "PATCH_CANCELLED"),
       cancelled_state=_cancel_row("payment_log", "payment_log_id"),
       changed=("paid_amount", 1000.0, 2000.0), actions=("UPDATE",), idem=True, token=tok_payment,
       format_violations=({"paid_amount": "abc"}, {"paid_at": "not-a-date"})),
    _t(107, "PATCH", "/work-logs/{id}", "WORK_LOG_UPDATE", "PATCH", "work_log", "work_log_id", "work_log", x_work_log,
       lambda m: {"details": "수정한 내용", "change_reason": REASON}, VAL + ("CLOSED", "PATCH_CANCELLED", "FW_OWN"),
       cancelled_state=_cancel_row("work_log", "work_log_id"),
       changed=("details", "기존 내용", "수정한 내용"), actions=("UPDATE",), reason_field="change_reason",
       roles=("FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER"), format_violations=({"extra_data": "abc"},)),
    _t(115, "PATCH", "/equipment-usages/{id}", "EQUIPMENT_CREATE", "PATCH", "equipment_usage", "equipment_usage_id",
       "equipment_usage", x_eq_usage, lambda m: {"usage_hours": 5, "reason": REASON}, VAL + ("CLOSED",),
       changed=("usage_hours", 3.0, 5.0), actions=("UPDATE",), format_violations=({"usage_hours": "abc"},)),
    _t(116, "PATCH", "/labor-usages/{id}", "LABOR_CREATE", "PATCH", "labor_usage", "labor_usage_id", "labor_usage",
       x_labor_usage, lambda m: {"work_hours": 6, "reason": REASON}, VAL + ("CLOSED",),
       changed=("work_hours", 4.0, 6.0), actions=("UPDATE",), format_violations=({"work_hours": "abc"},)),
    _t(108, "POST", "/work-plans/{id}/reassign", "WORK_PLAN_REASSIGN", "CANCEL", "work_plan", "work_plan_id",
       "work_plan", x_plan, lambda m: {"new_assignee_id": str(m.extra["assignee"]), "reason": REASON},
       VAL + ("CLOSED",), actions=("UPDATE",),
       terminal=lambda env, m: str(env.one("SELECT assignee_id FROM work_plan WHERE work_plan_id = %s",
                                          (m.pk,))["assignee_id"]) == str(m.extra["assignee"])),
    _t(109, "PATCH", "/plots/{id}", "FIELD_UPDATE", "PATCH", "field_plot", "plot_id", "field_plot", x_plot,
       lambda m: {"plot_name": "수정 구획", "reason": REASON}, VAL + ("PATCH_CANCELLED",),
       cancelled_state=_cancel_row("field_plot", "plot_id"), changed=("plot_name", "기존 구획", "수정 구획"),
       actions=("UPDATE",), format_violations=({"area_m2": "abc"},)),
    _t(110, "POST", "/plots/{id}/cancel", "FIELD_UPDATE", "CANCEL", "field_plot", "plot_id", "field_plot", x_plot,
       lambda m: {"reason": REASON}, VAL + ("STATE",), terminal=_cancelled("field_plot", "plot_id")),
    _t(111, "POST", "/varieties/{id}/cancel", "CODE_MASTER_MANAGE", "CANCEL", "crop_variety", "variety_id",
       "crop_variety", x_variety, lambda m: {"reason": REASON}, VAL + ("STATE",), global_resource=True,
       terminal=lambda env, m: env.one("SELECT review_status, cancelled_at FROM crop_variety WHERE variety_id = %s",
                                       (m.pk,))["review_status"] == "DEPRECATED"),
    _t(112, "POST", "/field-assignments/{id}/end", "FIELD_ASSIGN", "CANCEL", "field_assignment",
       "field_assignment_id", "field_assignment", x_assignment, lambda m: {"reason": REASON}, VAL + ("STATE",),
       actions=("REVOKE",), terminal=lambda env, m: env.one(
           "SELECT revoked_at FROM field_assignment WHERE field_assignment_id = %s", (m.pk,))["revoked_at"] is not None),
    _t(113, "POST", "/invitations/{id}/cancel", "ACCOUNT_INVITE", "CANCEL", "farm_business_invitation",
       "invitation_id", "farm_business_invitation", x_invitation, lambda m: {"reason": REASON}, VAL + ("STATE",),
       terminal=lambda env, m: env.one("SELECT status FROM farm_business_invitation WHERE invitation_id = %s",
                                       (m.pk,))["status"] == "CANCELLED"),
    _t(114, "PATCH", "/nav-menu-items/{id}/deactivate", "NAV_MENU_MANAGE", "CANCEL", "nav_menu", "nav_menu_id",
       "nav_menu", x_nav, lambda m: {"reason": REASON}, VAL + ("STATE",), actions=("UPDATE", "CANCEL"), global_resource=True,
       terminal=lambda env, m: env.one("SELECT deactivated_at FROM nav_menu WHERE nav_menu_id = %s",
                                       (m.pk,))["deactivated_at"] is not None),
]

# Corrections whose API spec row lists NO reason (QA-D finding, PPM/user decision needed): current behaviour is pinned
# by a strict xfail in test_corrections_without_reason.py, never silently accepted.
NO_REASON_CORRECTIONS = [
    ("PATCH", "/lease-contracts/{id}", x_lease, {"is_renewed": True}, "field_lease_contract", "lease_contract_id"),
    ("PATCH", "/work-plans/{id}", x_plan, {"target_quantity": 7}, "work_plan", "work_plan_id"),
    ("PATCH", "/crop-cycles/{id}", x_cycle_plan, {"target_harvest_qty": 5000}, "crop_cycle", "crop_cycle_id"),
    ("PATCH", "/fields/{id}", x_field, {"name": "정정한 필지명"}, "field", "field_id"),
]
