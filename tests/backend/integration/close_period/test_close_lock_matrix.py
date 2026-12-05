"""Full lock matrix: entity x action x lock kind (FR-AUTH-20 acceptance TC-08, FR-AUTH-21 TC-06, FR-WORK-09 TC-01).

After ``close-monthly`` of 2027-03 every write of that month is 409 CLOSED_PERIOD with the reopen guidance, for work logs,
material/labor/equipment usage, cost, harvest, sales (register, correct, cancel, confirm), settlement (confirm, cancel) and
payments (register, correct, cancel) of EVERY crop cycle of the farm; April stays writable. After ``close-season`` the same
cells are locked for that cycle only, whatever the date, while another cycle of the farm still takes them. Rows are made
before the lock through the real APIs (or the row factory) and the data of a rejected call must not change.

@trace FR-AUTH-20, FR-AUTH-21, FR-WORK-09
"""
from __future__ import annotations

import itertools
import uuid
from datetime import date

import pytest
from confirm_tcmark import tc

_SEQ = itertools.count(1)
MARCH, APRIL, SEASON_DAY = "2027-03-10", "2027-04-10", "2027-05-10"  # May: no month of this module is closed

CELLS = [
    ("work_log", "create"), ("work_log", "patch"), ("work_log", "cancel"),
    ("material", "create"), ("material", "patch"),
    ("labor", "create"), ("labor", "patch"),
    ("equipment", "create"), ("equipment", "patch"),
    ("cost", "create"), ("cost", "patch"), ("cost", "cancel"),
    ("harvest", "create"), ("harvest", "patch"), ("harvest", "cancel"),
    ("sale", "create"), ("sale", "patch"), ("sale", "cancel"), ("sale", "confirm"),
    ("settlement", "create"), ("settlement", "cancel"),
    ("payment", "create"), ("payment", "patch"), ("payment", "cancel"),
]


@pytest.fixture(autouse=True)
def no_close_periods_left_over():
    """Override of the world fixture: the scenarios of this module keep their locks for the whole module."""
    yield


class Scene:
    """Rows of one crop cycle on one day, made before any lock; ``act`` runs one matrix cell against them."""

    def __init__(self, env, cycle: dict, day: str):
        self.e, self.cycle, self.day = env, cycle, day
        e = env
        self.cid = cycle["crop_cycle_id"]
        owner = e.world["users"]["FARM_OWNER"]["app_user_id"]
        self.log = e.rf.insert("work_log", crop_cycle_id=self.cid, user_id=owner, log_date=day)
        lid = self.log["work_log_id"]
        self.log2 = e.rf.insert("work_log", crop_cycle_id=self.cid, user_id=owner, log_date=day)
        self.mat = e.rf.insert("input_usage", work_log_id=lid, material_type="SEED", quantity=1, unit="kg")
        self.lab = e.rf.insert("labor_usage", work_log_id=lid, labor_type="SELF", paid_yn=False, work_days=1)
        self.eq = e.rf.insert("equipment_usage", work_log_id=lid, equipment_name="트랙터", ownership_type="OWNED",
                              usage_hours=1)
        e.rf.insert("harvest_log", crop_cycle_id=self.cid, harvest_date=day, raw_harvest_qty=200000.0,
                    marketable_qty=100000, moisture_percent=20)  # stock for the sales of this scene
        self.harvest = e.rf.insert("harvest_log", crop_cycle_id=self.cid, harvest_date=day, raw_harvest_qty=1000.0,
                                   marketable_qty=800, moisture_percent=20)
        self.harvest2 = e.rf.insert("harvest_log", crop_cycle_id=self.cid, harvest_date=day, raw_harvest_qty=1000.0,
                                    marketable_qty=800, moisture_percent=20)
        self.cost = self._ok(e.call("POST", "/api/v1/cost-logs", self._cost(day, 100001), money=True), 201)
        self.cost2 = self._ok(e.call("POST", "/api/v1/cost-logs", self._cost(day, 100002), money=True), 201)
        self.s_patch = self._sale()
        self.s_cancel = self._sale()
        self.s_confirm = self._sale()
        self.s_settle = self._sale(confirm="SALES_MANAGER")  # confirmed by another identity, settled in the cell
        sale_for_cancel = self._sale(confirm="SALES_MANAGER")
        self.st_cancel = self._settle(sale_for_cancel)
        sale_for_pay = self._sale(confirm="SALES_MANAGER")
        self.st_pay = self._settle(sale_for_pay)
        self.pay_patch = self._pay()
        self.pay_cancel = self._pay(amount=50000)

    def _ok(self, r, status):
        assert r.status_code == status, r.text
        return r.json()

    def _cost(self, day, amount=100000):  # distinct amounts: the same category/amount/day is a duplicate (409)
        return {"crop_cycle_id": self.cid, "cost_category": "ETC", "cost_detail_code_id": self.e.other_cost,
                "amount": amount, "incurred_date": day}

    def _sale(self, confirm: str | None = None):
        e = self.e
        s = self._ok(e.call("POST", "/api/v1/sales-logs", {
            "crop_cycle_id": self.cid, "buyer_name": f"구매처{next(_SEQ)}", "sold_qty": 100, "unit_price_amount": 2500,
            "sold_at": self.day, "sales_channel": "AUCTION_MARKET"}, money=True), 201)
        if confirm:
            s = self._ok(e.call("POST", f"/api/v1/sales-logs/{s['sales_log_id']}/confirm", None, money=True,
                                role=confirm), 200)
        return s

    def _settle(self, sale):
        return self._ok(self.e.call("POST", f"/api/v1/sales-logs/{sale['sales_log_id']}/settlement", {
            "commission_amount": 1000, "transport_cost_amount": 1000, "other_deduction_amount": 0}, money=True), 201)

    def _pay(self, amount=100000):
        return self._ok(self.e.call("POST", f"/api/v1/settlements/{self.st_pay['settlement_log_id']}/payments", {
            "paid_amount": amount, "paid_at": self.day, "payment_method": "계좌이체"}, money=True), 201)

    # ---- the cells --------------------------------------------------------------------------------------------
    def act(self, entity: str, action: str):
        e, d = self.e, self.day
        c = e.call
        lid = self.log["work_log_id"]
        if (entity, action) == ("work_log", "create"):
            return c("POST", "/api/v1/work-logs", {"crop_cycle_id": self.cid, "work_code_id": e.work_code,
                                                   "log_date": d})
        if (entity, action) == ("work_log", "patch"):
            return c("PATCH", f"/api/v1/work-logs/{self.log2['work_log_id']}", {"details": "정정", "reason": "정정 사유"})
        if (entity, action) == ("work_log", "cancel"):
            return c("POST", f"/api/v1/work-logs/{self.log2['work_log_id']}/cancel", {"reason": "취소 사유"})
        if (entity, action) == ("material", "create"):
            return c("POST", f"/api/v1/work-logs/{lid}/materials", {
                "material_type": "FERTILIZER", "material_name": "요소비료", "quantity": 20, "unit": "kg",
                "unit_price_type": "ACTUAL", "unit_price_amount": 1500})
        if (entity, action) == ("material", "patch"):
            return c("PATCH", f"/api/v1/material-usages/{self.mat['input_usage_id']}", {"quantity": 2, "reason": "정정"})
        if (entity, action) == ("labor", "create"):
            return c("POST", f"/api/v1/work-logs/{lid}/labor", {
                "labor_type": "HIRED", "paid_yn": True, "work_days": 2, "unit_rate_amount": 150000})
        if (entity, action) == ("labor", "patch"):
            return c("PATCH", f"/api/v1/labor-usages/{self.lab['labor_usage_id']}", {"work_days": 2, "reason": "정정"})
        if (entity, action) == ("equipment", "create"):
            return c("POST", f"/api/v1/work-logs/{lid}/equipment", {
                "equipment_code_id": e.tractor, "ownership_type": "RENTED", "usage_hours": 3, "usage_area_m2": 1000,
                "rate_basis": "HOUR", "unit_rate_amount": 30000})
        if (entity, action) == ("equipment", "patch"):
            return c("PATCH", f"/api/v1/equipment-usages/{self.eq['equipment_usage_id']}",
                     {"usage_hours": 2, "reason": "정정"})
        if (entity, action) == ("cost", "create"):
            return c("POST", "/api/v1/cost-logs", self._cost(d), money=True)
        if (entity, action) == ("cost", "patch"):
            return c("PATCH", f"/api/v1/cost-logs/{self.cost['cost_log_id']}", {
                "amount": 5000, "reason": "정정", "expected_updated_at": self.cost["updated_at"]}, money=True)
        if (entity, action) == ("cost", "cancel"):
            return c("POST", f"/api/v1/cost-logs/{self.cost2['cost_log_id']}/cancel", {"reason": "취소"}, money=True)
        if (entity, action) == ("harvest", "create"):
            return c("POST", "/api/v1/harvest-logs", {"crop_cycle_id": self.cid, "harvest_date": d,
                                                      "raw_harvest_qty": 100.0, "moisture_percent": 20.5})
        if (entity, action) == ("harvest", "patch"):
            return c("PATCH", f"/api/v1/harvest-logs/{self.harvest['harvest_log_id']}",
                     {"moisture_percent": 19, "reason": "정정"})
        if (entity, action) == ("harvest", "cancel"):
            return c("POST", f"/api/v1/harvest-logs/{self.harvest2['harvest_log_id']}/cancel", {"reason": "취소"})
        if (entity, action) == ("sale", "create"):
            return c("POST", "/api/v1/sales-logs", {
                "crop_cycle_id": self.cid, "buyer_name": "행동구매처", "sold_qty": 10, "unit_price_amount": 2500,
                "sold_at": d, "sales_channel": "AUCTION_MARKET"}, money=True)
        if (entity, action) == ("sale", "patch"):
            return c("PATCH", f"/api/v1/sales-logs/{self.s_patch['sales_log_id']}", {
                "expected_updated_at": self.s_patch["updated_at"], "reason": "정정", "unit_price_amount": 2600},
                money=True)
        if (entity, action) == ("sale", "cancel"):
            return c("POST", f"/api/v1/sales-logs/{self.s_cancel['sales_log_id']}/cancel", {"reason": "취소"},
                     money=True)
        if (entity, action) == ("sale", "confirm"):
            return c("POST", f"/api/v1/sales-logs/{self.s_confirm['sales_log_id']}/confirm", None, money=True)
        if (entity, action) == ("settlement", "create"):
            return c("POST", f"/api/v1/sales-logs/{self.s_settle['sales_log_id']}/settlement", {
                "commission_amount": 1000, "transport_cost_amount": 1000, "other_deduction_amount": 0}, money=True)
        if (entity, action) == ("settlement", "cancel"):
            return c("POST", f"/api/v1/settlements/{self.st_cancel['settlement_log_id']}/cancel", {"reason": "취소"},
                     money=True)
        if (entity, action) == ("payment", "create"):
            return c("POST", f"/api/v1/settlements/{self.st_pay['settlement_log_id']}/payments", {
                "paid_amount": 7000, "paid_at": d, "payment_method": "현금"}, money=True)
        if (entity, action) == ("payment", "patch"):
            return c("PATCH", f"/api/v1/payments/{self.pay_patch['payment_log_id']}", {
                "paid_amount": 90000, "reason": "정정", "expected_updated_at": self.pay_patch["updated_at"]},
                money=True)
        if (entity, action) == ("payment", "cancel"):
            return c("POST", f"/api/v1/payments/{self.pay_cancel['payment_log_id']}/cancel", {"reason": "취소"})
        raise AssertionError((entity, action))

    def counts(self) -> dict:
        r = self.e.rows
        cid = self.cid
        return {
            "work_log": r("SELECT count(*) n, count(cancelled_at) c FROM work_log WHERE crop_cycle_id = %s", (cid,))[0],
            "cost": r("SELECT count(*) n, count(cancelled_at) c, sum(amount) s FROM cost_log WHERE crop_cycle_id = %s",
                      (cid,))[0],
            "harvest": r("SELECT count(*) n, count(cancelled_at) c FROM harvest_log WHERE crop_cycle_id = %s", (cid,))[0],
            "sales": r("SELECT count(*) n, sum(unit_price_amount) s, count(*) FILTER (WHERE approval_status = 'CONFIRMED')"
                       " k, count(*) FILTER (WHERE approval_status = 'CANCELLED') x FROM sales_log WHERE crop_cycle_id = %s",
                       (cid,))[0],
            "settlement": r("SELECT count(*) n, count(*) FILTER (WHERE s.approval_status = 'CANCELLED') x FROM settlement_log"
                            " s JOIN sales_log l ON l.sales_log_id = s.sales_log_id WHERE l.crop_cycle_id = %s", (cid,))[0],
            "payment": r("SELECT count(*) n, count(p.cancelled_at) c, sum(p.paid_amount) s FROM payment_log p JOIN"
                         " settlement_log s ON s.settlement_log_id = p.settlement_log_id JOIN sales_log l ON"
                         " l.sales_log_id = s.sales_log_id WHERE l.crop_cycle_id = %s", (cid,))[0],
            "usage": r("SELECT (SELECT count(*) FROM input_usage u JOIN work_log w ON w.work_log_id = u.work_log_id"
                       " WHERE w.crop_cycle_id = %(c)s) m, (SELECT count(*) FROM labor_usage u JOIN work_log w ON"
                       " w.work_log_id = u.work_log_id WHERE w.crop_cycle_id = %(c)s) l, (SELECT count(*) FROM"
                       " equipment_usage u JOIN work_log w ON w.work_log_id = u.work_log_id WHERE w.crop_cycle_id ="
                       " %(c)s) e", {"c": cid})[0],
        }


class Env:
    def __init__(self, client, world, rf, rows):
        self.client, self.world, self.rf, self.rows = client, world, rf, rows
        self.other_cost = str(rows("SELECT detail_id FROM code_detail WHERE detail_code = 'OTHER_COST'")[0]["detail_id"])
        self.tractor = str(rows(
            """SELECT cd.detail_id FROM code_detail cd JOIN code_category cc ON cc.category_id = cd.category_id
                WHERE cc.category_group = 'EQUIPMENT_TYPE' AND cd.detail_code = 'TRACTOR'""")[0]["detail_id"])
        self.work_code = str(rf.insert("work_code")["work_code_id"])

    def call(self, method: str, path: str, body, money: bool = False, role: str = "FARM_OWNER"):
        h = dict(self.world["h"][role])
        if money:
            h["Idempotency-Key"] = "m-" + uuid.uuid4().hex
        kw = {} if body is None else {"json": body}
        return self.client.request(method, path, headers=h, **kw)

    def cycle(self):
        f = self.rf.insert("field", farm_business_id=self.world["fid"])
        return self.rf.insert("crop_cycle", farm_business_id=self.world["fid"], field_id=f["field_id"],
                              status="IN_PROGRESS")


@pytest.fixture(scope="module")
def env(client, world, rf, rows):
    e = Env(client, world, rf, rows)
    yield e
    rows("DELETE FROM close_period WHERE farm_business_id = %s", (world["fid"],))


@pytest.fixture(scope="module")
def month_scene(env, close_month):
    """Rows of March (and April) of one cycle; March closed through the API afterwards."""
    cycle = env.cycle()
    march, april = Scene(env, cycle, MARCH), Scene(env, cycle, APRIL)
    other = Scene(env, env.cycle(), MARCH)  # another cycle of the same farm: closing is farm level
    r = close_month("2027-03")
    assert r.status_code == 201, r.text
    return march, april, other


@pytest.fixture(scope="module")
def season_scene(env, close_season, rows):
    closing, open_ = env.cycle(), env.cycle()
    s_closed, s_open = Scene(env, closing, SEASON_DAY), Scene(env, open_, SEASON_DAY)
    rows("UPDATE crop_cycle SET status = 'SETTLED' WHERE crop_cycle_id = %s", (closing["crop_cycle_id"],))
    r = close_season(closing)
    assert r.status_code == 201, r.text
    return s_closed, s_open


def _closed(r) -> bool:
    return r.status_code == 409 and r.json().get("error_code") == "CLOSED_PERIOD"


@tc("TC-FR-AUTH-20-08-IT", "TC-FR-WORK-09-01-IT")
@pytest.mark.parametrize("entity,action", CELLS, ids=[f"{e}-{a}" for e, a in CELLS])
def test_every_write_of_a_closed_month_is_409_closed_period_on_every_cycle(tc, entity, action, month_scene):
    march, _, other = month_scene
    for scene in (march, other):  # the closed cycle and another cycle of the farm
        before = scene.counts()
        r = scene.act(entity, action)
        assert _closed(r), (entity, action, r.status_code, r.text)
        assert "재오픈" in r.json()["message"]
        assert scene.counts() == before, "a rejected write must not change data"


@tc("TC-FR-AUTH-20-08-IT")
@pytest.mark.parametrize("entity,action", CELLS, ids=[f"{e}-{a}" for e, a in CELLS])
def test_the_next_month_stays_writable(tc, entity, action, month_scene):
    _, april, _ = month_scene
    r = april.act(entity, action)
    assert not _closed(r), (entity, action, r.text)
    assert r.status_code < 300, (entity, action, r.status_code, r.text)


@tc("TC-FR-AUTH-21-06-IT", "TC-FR-WORK-09-01-IT")
@pytest.mark.parametrize("entity,action", CELLS, ids=[f"{e}-{a}" for e, a in CELLS])
def test_every_write_of_a_season_closed_cycle_is_409_closed_period(tc, entity, action, season_scene):
    closed, _ = season_scene
    before = closed.counts()
    r = closed.act(entity, action)
    assert _closed(r), (entity, action, r.status_code, r.text)
    assert "재오픈" in r.json()["message"]
    assert closed.counts() == before


@tc("TC-FR-AUTH-21-06-IT")
@pytest.mark.parametrize("entity,action", CELLS, ids=[f"{e}-{a}" for e, a in CELLS])
def test_another_cycle_of_the_farm_is_unaffected_by_a_season_close(tc, entity, action, season_scene):
    _, open_ = season_scene
    r = open_.act(entity, action)
    assert not _closed(r), (entity, action, r.text)
    assert r.status_code < 300, (entity, action, r.status_code, r.text)


def test_the_matrix_covers_every_close_guarded_entity():
    entities = {e for e, _ in CELLS}
    assert entities == {"work_log", "material", "labor", "equipment", "cost", "harvest", "sale", "settlement", "payment"}
    assert len(CELLS) == 24 and date(2027, 3, 10).month == 3
