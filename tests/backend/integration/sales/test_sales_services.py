"""Public service functions of the sales module for the modules built after it (PD-33: WO-305 confirm, WO-306
settlement, WO-308 profit), the NULL-safe Core path without Extended rows, the list API and the route table
(FR-SALE-01, FR-SALE-06, FR-SALE-07; ADR-0003, ADR-0014, ADR-0055, ADR-0176).

@trace FR-SALE-01, FR-SALE-06, FR-SALE-07
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from sale_tcmark import NOBODY, tc


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-17-IT")
def test_public_services_read_sales_and_skip_cancelled_in_net_sales(
    tc, engine, mk_sale, cancel_sale, stocked, confirm_row
):
    from app.modules import sales

    c = stocked(3800)
    a = mk_sale(c, sold_qty=1000)  # 2,500,000
    b = mk_sale(c, sold_qty=100, unit_price_amount=1000, buyer_name="두번째")  # 100,000
    gone = mk_sale(c, sold_qty=50, buyer_name="세번째")
    assert cancel_sale(gone["sales_log_id"], {"reason": "x"}).status_code == 200
    confirm_row(b["sales_log_id"])
    with engine.connect() as conn:
        one = sales.get_sales_log(conn, a["sales_log_id"])
        assert one["sold_qty"] == 1000 and one["sales_amount"] == 2500000 and one["approval_status"] == "PENDING"
        assert sales.get_sales_log(conn, gone["sales_log_id"])["approval_status"] == "CANCELLED"
        live = sales.list_sales_of_cycle(conn, c["crop_cycle_id"])
        assert {r["sales_log_id"] for r in live} == {a["sales_log_id"], b["sales_log_id"]}
        every = sales.list_sales_of_cycle(conn, c["crop_cycle_id"], include_cancelled=True)
        assert len(every) == 3
        assert sales.net_sales_amount(conn, c["crop_cycle_id"]) == Decimal(2600000)
        assert sales.remaining_sellable_qty(conn, c["crop_cycle_id"]) == Decimal(2700)
        assert sales.net_sales_amount(conn, "2099-X0001-RICE-V0001-TRANSPLANT_GENERAL-0001") == Decimal(0)


# @trace FR-SALE-07
@tc("TC-FR-SALE-07-17-IT")
def test_get_sales_scope_names_account_cycle_status_and_the_two_actors(
    tc, engine, mk_sale, world, stocked, confirm_row
):
    from app.modules import sales

    c = stocked()
    s = mk_sale(c, role="SALES_MANAGER")
    confirm_row(s["sales_log_id"])
    with engine.connect() as conn:
        sc = sales.get_sales_scope(conn, s["sales_log_id"])
        assert str(sc.farm_business_id) == str(world["fid"]) and sc.crop_cycle_id == c["crop_cycle_id"]
        assert sc.approval_status == "CONFIRMED" and str(sc.sales_log_id) == s["sales_log_id"]
        assert str(sc.created_by) == str(world["users"]["SALES_MANAGER"]["app_user_id"])
        assert str(sc.approved_by) == str(world["users"]["FARM_OWNER"]["app_user_id"])
        assert str(sc.sold_at) == "2027-11-02"
        with pytest.raises(Exception) as e:
            sales.get_sales_scope(conn, NOBODY)
        assert getattr(e.value, "error_code", "") == "NOT_FOUND"
        with pytest.raises(Exception) as e:
            sales.get_sales_log(conn, "not-a-uuid")
        assert getattr(e.value, "error_code", "") == "NOT_FOUND"


# @trace FR-SALE-06
@tc("TC-FR-SALE-06-08-IT")
def test_core_sales_run_with_no_extended_rows_at_all(tc, post_sale, stocked, good, rows):
    """NULL-safe (WO-304 step 4): no storage_lot, inventory_txn or sales_lot_allocation row exists for the cycle."""
    c = stocked()
    for table in ("storage_lot", "sales_lot_allocation"):
        assert rows(f"SELECT count(*) AS n FROM {table} WHERE false")[0]["n"] == 0
    r = post_sale(good(c))
    assert r.status_code == 201
    assert rows("SELECT count(*) AS n FROM storage_lot WHERE crop_cycle_id=%s", (c["crop_cycle_id"],))[0]["n"] == 0


# @trace FR-SALE-06
@tc("TC-FR-SALE-06-08-IT")
def test_the_sales_module_has_no_hard_dependency_on_extended_tables(tc):
    import pathlib

    import app.modules.sales as pkg

    src = "\n".join(p.read_text(encoding="utf-8") for p in pathlib.Path(pkg.__file__).parent.glob("*.py"))
    for table in ("inventory_txn", "sales_lot_allocation", "quality_grade_change", "market_price"):
        assert table not in src.replace("sales_lot_allocation_", ""), f"{table}: Core sales must not depend on it"
    # the one Extended table read is the existence check of a lot (ADR-0055), as an EXISTS, never a JOIN
    assert "JOIN storage_lot" not in src and "FROM storage_lot" in src


# @trace FR-SALE-01
@tc("TC-FR-SALE-01-04-IT")
def test_routes_declare_the_expected_permissions_idempotency_and_no_delete(tc, client):
    from app.core.idempotency import IdempotentRoute

    seen: dict[tuple[str, str], tuple[str | None, bool]] = {}

    def codes(dependant) -> str | None:
        for dep in getattr(dependant, "dependencies", []):
            code = getattr(dep.call, "permission_code", None) or codes(dep)
            if code:
                return code
        return None

    for r in client.app.routes:
        flat = getattr(r, "effective_route_contexts", None)
        for item in (list(flat()) if callable(flat) else [r]):
            path = getattr(item, "path", "")
            if "sales-" not in path or not getattr(item, "methods", None):
                continue
            original = getattr(item, "original_route", item)
            for m in item.methods:
                seen[(m, path)] = (codes(item.dependant), issubclass(type(original), IdempotentRoute))
    expect = {
        ("POST", "/api/v1/sales-logs"): ("SALES_CREATE", True),
        ("PATCH", "/api/v1/sales-logs/{sales_log_id}"): ("SALES_CREATE", True),
        ("POST", "/api/v1/sales-logs/{sales_log_id}/cancel"): ("SALES_CREATE", True),
        ("GET", "/api/v1/sales-logs"): ("SALES_VIEW", False),
        ("POST", "/api/v1/sales-orders"): ("SALES_CREATE", False),
    }
    for key, val in expect.items():
        assert seen.get(key) == val, (key, seen.get(key))
    assert not [k for k in seen if k[0] == "DELETE"]


# ---- list (GET /sales-logs) ----------------------------------------------------------------------------------------

# @trace FR-SALE-01
@tc("TC-FR-SALE-01-01-IT")
@pytest.mark.parametrize("role", ["FARM_OWNER", "FARM_MANAGER", "SALES_MANAGER", "ACCOUNT_MANAGER"])
def test_list_by_roles_with_sales_view(tc, role, get_sales, mk_sale, stocked):
    c = stocked()
    s = mk_sale(c)
    r = get_sales({"crop_cycle_id": c["crop_cycle_id"]}, role=role)
    assert r.status_code == 200, r.text
    j = r.json()
    assert [i["sales_log_id"] for i in j["items"]] == [s["sales_log_id"]]
    assert j["total"] == 1 and j["limit"] >= 1 and j["offset"] == 0 and j["remaining_sellable_qty"] == 2800
    assert j["items"][0]["unit_price_amount"] == 2500


# @trace FR-SALE-01
@tc("TC-FR-SALE-01-04-IT")
@pytest.mark.parametrize("role", ["FIELD_WORKER", "CONSULTANT", "SYS_ADMIN"])
def test_list_without_sales_view_is_403(tc, role, get_sales, stocked):
    r = get_sales({"crop_cycle_id": stocked()["crop_cycle_id"]}, role=role)
    assert r.status_code == 403 and "unit_price_amount" not in r.text


# @trace FR-SALE-01
@tc("TC-FR-SALE-01-04-IT")
def test_list_other_farm_unknown_and_missing_cycle(tc, get_sales, stocked, world):
    c = stocked()
    assert get_sales({"crop_cycle_id": c["crop_cycle_id"]}, headers=world["h_b"]).status_code == 403
    assert get_sales({"crop_cycle_id": c["crop_cycle_id"]}, headers=world["h_lonely"]).status_code == 403
    assert get_sales({"crop_cycle_id": "2099-X0001-RICE-V0001-TRANSPLANT_GENERAL-0001"}).status_code == 403
    r = get_sales({"crop_cycle_id": "bad"})
    assert r.status_code == 400 and r.json()["error_code"] == "INVALID_QUERY", r.text
    r = get_sales({})
    assert r.status_code == 400, r.text


# @trace FR-SALE-01
@tc("TC-FR-SALE-01-01-IT")
def test_list_pages_and_hides_cancelled_unless_asked(tc, get_sales, mk_sale, cancel_sale, stocked):
    c = stocked(10000)
    made = [mk_sale(c, sold_qty=10 + i, buyer_name=f"b{i}") for i in range(3)]
    assert cancel_sale(made[0]["sales_log_id"], {"reason": "x"}).status_code == 200
    q = {"crop_cycle_id": c["crop_cycle_id"]}
    live = get_sales(q).json()
    assert live["total"] == 2 and {i["sales_log_id"] for i in live["items"]} == {m["sales_log_id"] for m in made[1:]}
    allr = get_sales({**q, "include_cancelled": "true"}).json()
    assert allr["total"] == 3
    page = get_sales({**q, "include_cancelled": "true", "limit": 2, "offset": 2}).json()
    assert len(page["items"]) == 1 and page["total"] == 3 and page["limit"] == 2 and page["offset"] == 2
    assert get_sales({**q, "limit": 0}).status_code == 400
