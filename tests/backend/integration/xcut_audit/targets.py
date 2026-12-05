"""The 23 catalogued correction / cancellation endpoints as data (WO-501 table; FR-AUTH-25).

Rows are put in place with the row factory (fixed states, no side effects) and the endpoint under test is then called
through the real application. ``test_catalog_binding`` ties this table to ``docs/traceability/test_cases.csv`` both ways:
an endpoint here without cases, or a case without an endpoint here, fails the build.
"""
from __future__ import annotations

import datetime as dt
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

D = dt.date(2027, 5, 10)  # the month every date-bearing row lives in; locks use "2027-05"
REASON = "정정 사유 테스트"


@dataclass
class Made:
    path: str
    pk: Any
    cycle: str | None = None
    lock: str | None = "month"  # "month" | "season" | None (no closing concept for this record)
    month: str = "2027-05"
    extra: dict = field(default_factory=dict)


@dataclass
class Target:
    n: int
    method: str
    tpl: str
    perm: str
    kind: str  # PATCH | CANCEL
    table: str
    pk_col: str
    entity: str  # audit_log.entity_type
    make: Callable[[Any, str], Made]
    body: Callable[[Made], dict]
    terminal: Callable[[Any, Made], bool] | None = None  # CANCEL: is the record in its end state
    changed: tuple[str, Any, Any] | None = None  # PATCH: (column, before, after)
    idem: bool = False
    actions: tuple[str, ...] = ("CANCEL",)
    needs_row: bool = True  # False: the audited key is not a row of ``table`` (allocation group)
    reason_field: str = "reason"
    roles: tuple[str, ...] | None = None  # None: every role the permission seed grants ``perm`` to
    tags: tuple[str, ...] = ()  # WO-501 addition cases: VALID AUDIT STATE CLOSED PERM PATCH_CANCELLED
    cancelled_state: Callable[[Any, Made], None] | None = None  # PATCH: put the row into a cancelled state
    format_violations: tuple[dict, ...] = ()
    audit_entity_key: str = "pk"
    token: Callable[[Any, Made, str], str] | None = None  # optimistic-lock value the API itself hands out
    global_resource: bool = False  # master data shared by every account: "other farm" does not apply (CODE_MASTER_MANAGE)


def _cancelled(table: str, pk_col: str):
    return lambda env, m: env.one(f"SELECT cancelled_at, cancelled_by, cancel_reason FROM {table} WHERE {pk_col} = %s",
                                  (m.pk,))["cancelled_at"] is not None


def _reason_body(_m: Made) -> dict:
    return {"reason": REASON}


# ---- makers ----------------------------------------------------------------------------------------------------------

def mk_disaster(env, role):
    c = env.cycle()
    row = env.rf.insert("disaster_log", crop_cycle_id=c["crop_cycle_id"], start_date=D, damaged_area_m2=1200,
                        disaster_detail_id=env.code("DISASTER_TYPE", "TYPHOON"), created_by=env.uid(role))
    return Made(f"/api/v1/disaster-logs/{row['disaster_log_id']}", row["disaster_log_id"], c["crop_cycle_id"])


def mk_growth(env, role):
    c = env.cycle()
    row = env.rf.insert("growth_observation", crop_cycle_id=c["crop_cycle_id"], observed_date=D, plant_height_cm=75.5,
                        growth_stage_detail_id=env.code("GROWTH_STAGE", "RICE-STAGE-ROOTING"), created_by=env.uid(role))
    return Made(f"/api/v1/growth-observations/{row['observation_id']}", row["observation_id"], c["crop_cycle_id"])


def mk_market(env, role):
    c = env.cycle()
    src = env.rf.insert("data_source_registry", review_status="APPROVED", source_name="시세 " + uuid.uuid4().hex[:6])
    crop = env.rf.insert("crop_master")
    row = env.rf.insert("market_risk_log", farm_business_id=env.fid, crop_cycle_id=c["crop_cycle_id"],
                        crop_id=crop["crop_id"], observed_date=D, market_price=2100, price_source="수기 입력",
                        price_source_id=src["source_id"], risk_type="PRICE_DROP", risk_level="MEDIUM",
                        decision_action="SELL_NOW", note="기존 메모", created_by=env.uid(role))
    return Made(f"/api/v1/market-risks/{row['risk_id']}", row["risk_id"], c["crop_cycle_id"])


def mk_pest(env, role):
    c = env.cycle()
    row = env.rf.insert("pest_disease_log", crop_cycle_id=c["crop_cycle_id"], occurred_date=D,
                        pest_detail_id=env.code("PEST_TYPE", "BLAST"), action_taken="기존 조치", created_by=env.uid(role))
    return Made(f"/api/v1/pest-logs/{row['pest_log_id']}", row["pest_log_id"], c["crop_cycle_id"])


def mk_quality(env, role):
    c = env.cycle()
    row = env.rf.insert("quality_test", crop_cycle_id=c["crop_cycle_id"], test_date=D, moisture_percent=14)
    return Made(f"/api/v1/quality-tests/{row['quality_test_id']}", row["quality_test_id"], c["crop_cycle_id"])


def mk_lot(env, role):
    c = env.cycle()
    row = env.rf.insert("storage_lot", crop_cycle_id=c["crop_cycle_id"], lot_code="L-" + uuid.uuid4().hex[:8],
                        location="창고 A", initial_qty=100, unit="kg", stored_at=D, created_by=env.uid(role))
    return Made(f"/api/v1/storage-lots/{row['storage_lot_id']}", row["storage_lot_id"], c["crop_cycle_id"])


def mk_cost(env, role):
    c = env.cycle()
    row = env.rf.insert("cost_log", crop_cycle_id=c["crop_cycle_id"], cost_category="ETC", cost_origin="DIRECT",
                        amount=1000, recognition_basis="MANAGEMENT", incurred_date=D)
    return Made(f"/api/v1/cost-logs/{row['cost_log_id']}", row["cost_log_id"], c["crop_cycle_id"])


def mk_alloc(env, role):
    gid = uuid.uuid4()
    cycles = [env.cycle(), env.cycle()]
    for c in cycles:
        env.rf.insert("cost_log", crop_cycle_id=c["crop_cycle_id"], cost_category="ETC", cost_origin="ALLOCATED",
                      allocation_basis="AREA", allocation_group_id=gid, amount=500, recognition_basis="MANAGEMENT",
                      incurred_date=D)
    return Made(f"/api/v1/cost-logs/allocations/{gid}", gid, cycles[0]["crop_cycle_id"])


def mk_crop(env, role):
    row = env.rf.insert("crop_master")
    return Made(f"/api/v1/crops/{row['crop_id']}", row["crop_id"], None, lock=None)


def mk_field(env, role):
    row = env.rf.insert("field", farm_business_id=env.fid)
    return Made(f"/api/v1/fields/{row['field_id']}", row["field_id"], None, lock=None)


def mk_harvest(env, role):
    c = env.cycle()
    row = env.rf.insert("harvest_log", crop_cycle_id=c["crop_cycle_id"], harvest_date=D, raw_harvest_qty=1200,
                        marketable_qty=1000, moisture_percent=20, created_by=env.uid(role), user_id=env.uid(role))
    return Made(f"/api/v1/harvest-logs/{row['harvest_log_id']}", row["harvest_log_id"], c["crop_cycle_id"])


_RATE_DAY = [0]


def mk_rate(env, role):
    _RATE_DAY[0] += 1  # (farm, labor_type, start date) is unique
    row = env.rf.insert("labor_rate_standard", farm_business_id=env.fid, standard_daily_rate=100000,
                        effective_start_date=dt.date(2020, 1, 1) + dt.timedelta(days=_RATE_DAY[0]),
                        created_by=env.uid(role))
    return Made(f"/api/v1/labor/standard-rates/{row['labor_rate_id']}", row["labor_rate_id"], None, lock=None)


def mk_lease(env, role):
    f = env.rf.insert("field", farm_business_id=env.fid)
    row = env.rf.insert("field_lease_contract", field_id=f["field_id"], created_by=env.uid(role))
    return Made(f"/api/v1/lease-contracts/{row['lease_contract_id']}", row["lease_contract_id"], None, lock=None)


def mk_payment(env, role):
    c = env.cycle()
    sale = env.rf.insert("sales_log", crop_cycle_id=c["crop_cycle_id"], sold_qty=100, unit_price_amount=2500,
                         sales_amount=250000, sold_at=dt.date(2027, 11, 2), approval_status="CONFIRMED")
    st = env.rf.insert("settlement_log", sales_log_id=sale["sales_log_id"], settlement_amount=250000,
                       approval_status="CONFIRMED")
    pay = env.rf.insert("payment_log", settlement_log_id=st["settlement_log_id"], paid_amount=1000,
                        paid_at=dt.date(2027, 11, 5), created_by=env.uid("FARM_OWNER"))
    return Made(f"/api/v1/payments/{pay['payment_log_id']}", pay["payment_log_id"], c["crop_cycle_id"],
                month="2027-11")


def mk_role(env, role):
    from factories.memberships import add_membership
    from factories.users import create_user

    u = create_user(env.admin, role="FARM_MANAGER")
    rid = add_membership(env.admin, u, env.fid, "FARM_MANAGER")
    return Made(f"/api/v1/users/{u['app_user_id']}/roles/{rid}", rid, None, lock=None)


def mk_work_log(env, role):
    c = env.cycle()
    row = env.rf.insert("work_log", crop_cycle_id=c["crop_cycle_id"], log_date=D, created_by=env.uid(role),
                        user_id=env.uid(role))
    return Made(f"/api/v1/work-logs/{row['work_log_id']}", row["work_log_id"], c["crop_cycle_id"])


def mk_work_plan(env, role):
    c = env.cycle()
    row = env.rf.insert("work_plan", crop_cycle_id=c["crop_cycle_id"], planned_date=D, status="PLANNED",
                        created_by=env.uid(role))
    return Made(f"/api/v1/work-plans/{row['work_plan_id']}", row["work_plan_id"], c["crop_cycle_id"], lock="season")


def cancel_t(n, tpl, perm, table, pk_col, entity, make, **kw) -> Target:
    return Target(n, "POST", tpl, perm, "CANCEL", table, pk_col, entity, make,
                  kw.pop("body", _reason_body), kw.pop("terminal", None) or _cancelled(table, pk_col), **kw)


def full_path(t: Target, m: Made) -> str:
    """The row path plus the action segment of the template (``/cancel``, ``/end``, ``/revoke``, ``/deactivate``)."""
    last = t.tpl.rsplit("/", 1)[1]
    return m.path + ("" if last.startswith("{") else "/" + last)


# PATCH rows: (column changed, before, after) and the body that changes it.
TARGETS: list[Target] = [
    Target(1, "PATCH", "/disaster-logs/{id}", "DISASTER_CREATE", "PATCH", "disaster_log", "disaster_log_id",
           "disaster_log", mk_disaster, lambda m: {"end_date": "2027-05-20", "reason": REASON},
           changed=("end_date", None, "2027-05-20"), actions=("UPDATE",)),
    Target(2, "PATCH", "/growth-observations/{id}", "GROWTH_CREATE", "PATCH", "growth_observation", "observation_id",
           "growth_observation", mk_growth, lambda m: {"plant_height_cm": 80, "reason": REASON},
           changed=("plant_height_cm", 75.5, 80.0), actions=("UPDATE",)),
    Target(3, "PATCH", "/market-risks/{id}", "MARKET_RISK_CREATE", "PATCH", "market_risk_log", "risk_id",
           "market_risk_log", mk_market, lambda m: {"note": "수정한 메모", "reason": REASON},
           changed=("note", "기존 메모", "수정한 메모"), actions=("UPDATE",)),
    Target(4, "PATCH", "/pest-logs/{id}", "PEST_DISEASE_CREATE", "PATCH", "pest_disease_log", "pest_log_id",
           "pest_disease_log", mk_pest, lambda m: {"action_taken": "수정한 조치", "reason": REASON},
           changed=("action_taken", "기존 조치", "수정한 조치"), actions=("UPDATE",)),
    Target(5, "PATCH", "/quality-tests/{id}", "QUALITY_CREATE", "PATCH", "quality_test", "quality_test_id",
           "quality_test", mk_quality, lambda m: {"moisture_percent": 15, "reason": REASON},
           changed=("moisture_percent", 14.0, 15.0), actions=("UPDATE",)),
    Target(6, "PATCH", "/storage-lots/{id}", "STORAGE_CREATE", "PATCH", "storage_lot", "storage_lot_id",
           "storage_lot", mk_lot, lambda m: {"location": "창고 B", "reason": REASON},
           changed=("location", "창고 A", "창고 B"), actions=("UPDATE",)),
    cancel_t(7, "/cost-logs/allocations/{allocation_group_id}/cancel", "COST_CREATE", "cost_log", "allocation_group_id",
             "cost_log", mk_alloc, idem=True, terminal=lambda env, m: env.count(
                 "cost_log", "allocation_group_id = %s AND cancelled_at IS NULL", (m.pk,)) == 0, needs_row=False),
    cancel_t(8, "/cost-logs/{id}/cancel", "COST_CREATE", "cost_log", "cost_log_id", "cost_log", mk_cost, idem=True),
    cancel_t(9, "/crops/{id}/cancel", "CODE_MASTER_MANAGE", "crop_master", "crop_id", "crop_master", mk_crop,
             global_resource=True),
    cancel_t(10, "/disaster-logs/{id}/cancel", "DISASTER_CREATE", "disaster_log", "disaster_log_id", "disaster_log",
             mk_disaster),
    cancel_t(11, "/fields/{id}/cancel", "FIELD_UPDATE", "field", "field_id", "field", mk_field),
    cancel_t(12, "/growth-observations/{id}/cancel", "GROWTH_CREATE", "growth_observation", "observation_id",
             "growth_observation", mk_growth),
    cancel_t(13, "/harvest-logs/{id}/cancel", "HARVEST_CREATE", "harvest_log", "harvest_log_id", "harvest_log",
             mk_harvest),
    cancel_t(14, "/labor/standard-rates/{id}/end", "LABOR_MANAGE", "labor_rate_standard", "labor_rate_id",
             "labor_rate_standard", mk_rate, body=lambda m: {"end_date": "2027-06-30", "reason": REASON},
             terminal=lambda env, m: env.one("SELECT effective_end_date FROM labor_rate_standard WHERE labor_rate_id = %s",
                                             (m.pk,))["effective_end_date"] is not None, actions=("UPDATE",)),
    cancel_t(15, "/lease-contracts/{id}/cancel", "FIELD_LEASE_MANAGE", "field_lease_contract", "lease_contract_id",
             "field_lease_contract", mk_lease),
    cancel_t(16, "/market-risks/{id}/cancel", "MARKET_RISK_CREATE", "market_risk_log", "risk_id", "market_risk_log",
             mk_market),
    cancel_t(17, "/payments/{id}/cancel", "SETTLEMENT_CREATE", "payment_log", "payment_log_id", "payment_log",
             mk_payment, idem=True),
    cancel_t(18, "/pest-logs/{id}/cancel", "PEST_DISEASE_CREATE", "pest_disease_log", "pest_log_id",
             "pest_disease_log", mk_pest),
    cancel_t(19, "/quality-tests/{id}/cancel", "QUALITY_CREATE", "quality_test", "quality_test_id", "quality_test",
             mk_quality),
    cancel_t(20, "/storage-lots/{id}/cancel", "STORAGE_CREATE", "storage_lot", "storage_lot_id", "storage_lot", mk_lot),
    cancel_t(21, "/users/{id}/roles/{user_farm_role_id}/revoke", "AUTH_ROLE_GRANT", "user_farm_role",
             "user_farm_role_id", "user_farm_role", mk_role,
             terminal=lambda env, m: env.one("SELECT revoked_at FROM user_farm_role WHERE user_farm_role_id = %s",
                                             (m.pk,))["revoked_at"] is not None, actions=("REVOKE",)),
    cancel_t(22, "/work-logs/{id}/cancel", "WORK_LOG_UPDATE", "work_log", "work_log_id", "work_log", mk_work_log),
    cancel_t(23, "/work-plans/{id}/cancel", "WORK_PLAN_UPDATE", "work_plan", "work_plan_id", "work_plan", mk_work_plan,
             terminal=lambda env, m: env.one("SELECT status FROM work_plan WHERE work_plan_id = %s",
                                             (m.pk,))["status"] == "CANCELLED"),
]

BY_KEY = {(t.method, t.tpl): t for t in TARGETS}


# ---- tags of the catalogued targets (WO-501 additions) ------------------------------------------------------------------

for _t in TARGETS:
    _tags = []
    if _t.kind == "PATCH":
        _tags.append("PATCH_CANCELLED")
    if _t.n != 7:
        _tags.append("PERM" if _t.n != 1 else "")
    _tags = [x for x in _tags if x]
    _t.tags = tuple(_tags)
for _t in TARGETS:
    if _t.n in (1, 2, 4, 6, 10, 12, 13, 18, 20, 22):  # FIELD_WORKER holds the permission: own records only (API spec section 0)
        _t.tags += ("FW_OWN",)
_NO_CLOSE = {9, 11, 14, 15, 21}  # no month/season concept for these records
for _t in TARGETS:
    if _t.n != 7 and _t.n not in _NO_CLOSE:
        _t.tags += ("CLOSED",)

def _cancel_row(table: str, pk: str):
    def _f(env, m):
        env.rows(f"UPDATE {table} SET cancelled_at = now(), cancel_reason = 'x' WHERE {pk} = %s", (m.pk,))
    return _f


for _t in TARGETS:
    if _t.kind == "PATCH":
        _t.cancelled_state = _cancel_row(_t.table, _t.pk_col)
