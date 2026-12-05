"""Fixtures of the profit tests (WO-308; FR-PROFIT-01, 02, 04, 06, 07, 08, 09). Built on the worlds of
``confirm_fixtures`` / ``settle_fixtures`` / ``pay_fixtures``: real PostgreSQL in a throwaway schema ``test_<hex>``,
farm_db ``public`` never touched. Sales, settlements and payments come from their APIs; cost rows, subsidies and labor
usages are inserted with the row factory (the profit module only reads them)."""

from __future__ import annotations

import pytest

VIEWERS = ["FARM_OWNER", "FARM_MANAGER", "SALES_MANAGER", "ACCOUNT_MANAGER"]  # PROFIT_VIEW (Permission map v1.12)
DENIED = ["FIELD_WORKER", "CONSULTANT", "SYS_ADMIN"]
NOBODY_CYCLE = "2027-NOSUCH-RICE-V1-TRANSPLANT_GENERAL-0001"


@pytest.fixture(scope="session")
def get_profit(client, world):
    """get_profit(cycle_id, role='FARM_OWNER', params=None, farm_query=None, headers=None) -> response."""

    def _g(cid, role: str = "FARM_OWNER", params: dict | None = None, farm_query: str | None = None,
           headers: dict | None = None):
        q = dict(params or {})
        if farm_query:
            q["farm_business_id"] = farm_query
        return client.get(f"/api/v1/crop-cycles/{cid}/profit-summary", params=q or None,
                          headers=headers if headers is not None else world["h"][role])

    return _g


@pytest.fixture(scope="session")
def recalc(client, world):
    """recalc(cycle_id, role='FARM_OWNER', farm_query=None, headers=None, body=None) -> response."""

    def _r(cid, role: str = "FARM_OWNER", farm_query: str | None = None, headers: dict | None = None, body=None):
        params = {"farm_business_id": farm_query} if farm_query else None
        kw = {} if body is None else {"json": body}
        return client.post(f"/api/v1/crop-cycles/{cid}/profit-summary/recalculate", params=params,
                           headers=headers if headers is not None else world["h"][role], **kw)

    return _r


@pytest.fixture(scope="session")
def mk_cost(rf):
    """mk_cost(cycle, amount, basis='MANAGEMENT', category='ETC', cancelled=False, **over) -> a manual cost_log row."""

    def _c(cycle: dict, amount, basis: str = "MANAGEMENT", category: str = "ETC", cancelled: bool = False, **over):
        extra = {"cancelled_at": "2027-05-11 10:00+09", "cancel_reason": "테스트"} if cancelled else {}
        return rf.insert("cost_log", crop_cycle_id=cycle["crop_cycle_id"], cost_category=category,
                         cost_origin="DIRECT", amount=amount, recognition_basis=basis, incurred_date="2027-05-10",
                         **extra, **over)

    return _c


@pytest.fixture(scope="session")
def mk_subsidy(rf):
    """mk_subsidy(cycle, type_code, amount, cancelled=False) -> a subsidy row (it is in neither cost total)."""

    def _s(cycle: dict, type_code: str, amount, cancelled: bool = False):
        extra = {"cancelled_at": "2027-05-11 10:00+09", "cancel_reason": "테스트"} if cancelled else {}
        return rf.insert("cost_log", crop_cycle_id=cycle["crop_cycle_id"], cost_category="ETC", cost_origin="DIRECT",
                         amount=amount, subsidy_type_code=type_code, subsidy_name="보조금",
                         recognition_basis="MANAGEMENT", incurred_date="2027-05-10", **extra)

    return _s


@pytest.fixture(scope="session")
def mk_labor(rf):
    """mk_labor(cycle, cash, management, labor_type='HIRED') -> (work_log, labor_usage): one usage, one cost_log row
    (MANAGEMENT, source labor_usage) as the labor module writes them; the cash figure lives on the usage only."""

    def _l(cycle: dict, cash, management, labor_type: str = "HIRED", cancelled_log: bool = False):
        extra = {"cancelled_at": "2027-05-11 10:00+09", "cancel_reason": "테스트"} if cancelled_log else {}
        log = rf.insert("work_log", crop_cycle_id=cycle["crop_cycle_id"], **extra)
        usage = rf.insert("labor_usage", work_log_id=log["work_log_id"], labor_type=labor_type, work_days=1,
                          cash_cost_amount=cash, management_cost_amount=management)
        rf.insert("cost_log", crop_cycle_id=cycle["crop_cycle_id"], cost_category="LABOR", cost_origin="DIRECT",
                  amount=management, recognition_basis="MANAGEMENT", source_table="labor_usage",
                  source_id=usage["labor_usage_id"], incurred_date="2027-05-10", **extra)
        return log, usage

    return _l


@pytest.fixture(scope="session")
def set_targets(rows):
    """set_targets(cycle, harvest_qty=None, revenue=None) writes the targets of CYCLE-02 on the cycle row."""

    def _t(cycle: dict, harvest_qty=None, revenue=None):
        rows("UPDATE crop_cycle SET target_harvest_qty = %s, target_revenue_amount = %s WHERE crop_cycle_id = %s",
             (harvest_qty, revenue, cycle["crop_cycle_id"]))

    return _t


@pytest.fixture(scope="session")
def stored(rows):
    """stored(cycle_id) -> {basis: profit_summary row}."""

    def _s(cid: str) -> dict:
        return {r["profit_basis"]: r for r in rows("SELECT * FROM profit_summary WHERE crop_cycle_id = %s", (cid,))}

    return _s

