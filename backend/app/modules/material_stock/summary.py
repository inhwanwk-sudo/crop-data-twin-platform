"""Material cost summary of one crop cycle (FR-MATERIAL-03; ADR-0012, ADR-0097, ADR-0098, ADR-0110).

Both bases come from the cycle's own ``cost_log`` rows (cancelled rows left out), so the summary can never disagree with
the cost domain:
* management basis = usage cost rows (``source_table='input_usage'``, MANAGEMENT), month = usage day, split by the price
  source of the usage (ACTUAL deal price / STANDARD price / UNKNOWN when no price was ever entered) and by class;
* cash basis = purchase cost rows (``source_table='material_stock_txn'``, CASH), month = purchase day.
``source_check`` compares the management total with the usages' own totals (``input_usage.total_cost_amount``).

There is no standard-price table in the DDL: a STANDARD usage carries the standard price its writer entered
(``unit_price_type = 'STANDARD'``, RESULT-WO-205 B-4); this module reports it, it does not look prices up.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import audit
from app.modules.material_stock import rules

_ZERO = Decimal(0)


def cost_summary(conn: Connection, crop_cycle_id: str) -> dict[str, Any]:
    usage_rows = conn.execute(
        text(
            """SELECT c.amount, c.incurred_date, iu.unit_price_type, iu.unit_price_amount, iu.material_type
                 FROM cost_log c LEFT JOIN input_usage iu ON iu.input_usage_id = c.source_id
                WHERE c.crop_cycle_id = :c AND c.recognition_basis = 'MANAGEMENT' AND c.source_table = 'input_usage'
                  AND c.cancelled_at IS NULL"""
        ),
        {"c": crop_cycle_id},
    ).mappings().all()
    purchase_rows = conn.execute(
        text(
            """SELECT amount, incurred_date FROM cost_log
                WHERE crop_cycle_id = :c AND recognition_basis = 'CASH' AND source_table = 'material_stock_txn'
                  AND cancelled_at IS NULL"""
        ),
        {"c": crop_cycle_id},
    ).mappings().all()
    events = [rules.CostEvent("USAGE", r["incurred_date"], r["amount"]) for r in usage_rows]
    events += [rules.CostEvent("PURCHASE", r["incurred_date"], r["amount"]) for r in purchase_rows]
    summary = rules.summarize_cost(events)
    by_source: dict[str, dict[str, Any]] = {}
    by_type: dict[str, Decimal] = {}
    for r in usage_rows:
        price = r["unit_price_amount"]
        choice = rules.resolve_unit_price(
            actual=price if r["unit_price_type"] == "ACTUAL" else None,
            standard=price if r["unit_price_type"] == "STANDARD" else None,
        )
        slot = by_source.setdefault(choice.source, {"amount": _ZERO, "count": 0})
        slot["amount"] += r["amount"]
        slot["count"] += 1
        mt = r["material_type"] or "OTHER"
        by_type[mt] = by_type.get(mt, _ZERO) + r["amount"]
    usage_total = conn.execute(
        text(
            """SELECT COALESCE(SUM(iu.total_cost_amount), 0) FROM input_usage iu
                 JOIN work_log w ON w.work_log_id = iu.work_log_id
                WHERE w.crop_cycle_id = :c AND iu.quantity <> 0"""
        ),
        {"c": crop_cycle_id},
    ).scalar_one()
    return audit.to_jsonable({
        "crop_cycle_id": crop_cycle_id,
        "management_basis": {
            "total_amount": summary.management.total, "usage_count": len(usage_rows),
            "by_price_source": by_source, "by_material_type": by_type, "by_month": summary.management.by_month,
            "source_check": {
                "cost_log_total": summary.management.total, "input_usage_total": usage_total,
                "matches": summary.management.total == usage_total,
            },
        },
        "cash_basis": {
            "total_amount": summary.cash.total, "purchase_count": len(purchase_rows), "by_month": summary.cash.by_month,
        },
    })
