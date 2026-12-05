"""Material stock logic: purchase / inbound / adjustment, balance view, cash purchase cost, shortage alert
(FR-MATERIAL-04, FR-MATERIAL-08; ADR-0014, ADR-0054, ADR-0066, ADR-0077, ADR-0097, ADR-0110).

The ledger ``material_stock_txn`` is append-only here: a stock error is corrected by a signed ADJUSTMENT row, a wrong
usage by the usage correction of WO-205 (which updates its own USAGE_DEDUCTION row in place). Nothing is deleted.

Assumptions (RESULT-WO-206 section 5, auto-approved conservative defaults):
* S1 Purchase/inbound quantity is positive; ADJUSTMENT is signed and needs a ``reason`` (stored in ``note`` + audit);
  DISPOSAL is refused 422 (API spec 0.0.x E: only ``POST /storage-lots/{id}/disposals``); USAGE_DEDUCTION is written by
  the usage API only (422 when posted).
* S2 ``unit`` is required (API spec 0.0.x E) and balances never mix units; ``txn_date`` defaults to today (Asia/Seoul).
* S3 A purchase may name ``crop_cycle_id`` (ADR-0097 #3): then one CASH ``cost_log`` row is written on the purchase day
  (amount = quantity x unit price, 0 and a warning without a price). Without a cycle there is no cost row (``cost_log``
  needs a cycle; the shared-cost allocation is the cost domain, WO-209/W3) and the response warns
  ``COST_NOT_ATTRIBUTED``.
* S4 Negative balance is allowed with a ``NEGATIVE_STOCK`` warning (same as the usage side).
* S5 Every manual entry is checked against the monthly close by ``txn_date`` (and the season close of the named cycle).
"""
from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import audit, close_guard
from app.core.errors import (
    PERMISSION_DENIED,
    UNPROCESSABLE,
    VALIDATION_FAILED,
    AppError,
    FieldError,
)
from app.core.permissions import AuthzContext
from app.modules.crop_cycle import get_cycle_scope
from app.modules.material_stock import rules, schemas
from app.modules.material_usage import MATERIAL_TYPES, material_name_key

SEOUL = ZoneInfo("Asia/Seoul")
_ZERO = Decimal(0)
_ROLE_ORDER = (
    "FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "ACCOUNT_MANAGER", "SALES_MANAGER", "CONSULTANT", "SYS_ADMIN",
)
_COST_DETAIL = {
    "SEED": "SEED_COST", "FERTILIZER": "FERTILIZER_COST", "PESTICIDE": "PESTICIDE_COST", "OTHER": "MATERIAL",
}
HISTORY_LIMIT = 200
_DENIED = "접근 권한이 없습니다"


def bad(field: str, code: str, message: str) -> AppError:
    return AppError(VALIDATION_FAILED, message, field_errors=[FieldError(field, code, message)])


def today_seoul(now: datetime | None = None) -> date:
    return (now or datetime.now(UTC)).astimezone(SEOUL).date()


def actor_role(ctx: AuthzContext) -> str | None:
    return next((r for r in _ROLE_ORDER if r in ctx.roles), None)


def check_material_type(value: str) -> str:
    """API spec: a class outside the four fixed values is 422 (ADR-0077)."""
    if value not in MATERIAL_TYPES:
        raise AppError(
            UNPROCESSABLE, "material_type must be one of " + ", ".join(MATERIAL_TYPES),
            field_errors=[
                FieldError("material_type", "invalid_value", "SEED·FERTILIZER·PESTICIDE·OTHER 중 하나여야 합니다")
            ],
        )
    return value


# ---- reads ----------------------------------------------------------------------------------------------------------

_GROUP_SQL = """
    SELECT COALESCE(t.material_type, iu.material_type) AS mtype, t.material_name, t.material_name_key AS stored_key,
           t.unit, t.txn_type, SUM(t.txn_qty) AS qty, MAX(t.txn_date) AS last_day, MAX(t.created_at) AS last_at
      FROM material_stock_txn t LEFT JOIN input_usage iu ON iu.input_usage_id = t.related_input_usage_id
     WHERE t.farm_business_id = :f {extra}
     GROUP BY 1, 2, 3, 4, 5"""


def _groups(conn: Connection, farm: uuid.UUID, *, unit: str | None = None, only_unit: bool = False) -> dict[
    tuple[str | None, str, str | None], dict[str, Any]
]:
    """Ledger sums per (class, item key, unit), with the per-transaction-type split. Key = stored key or derived."""
    extra = "AND t.unit IS NOT DISTINCT FROM :u" if only_unit else ""
    params: dict[str, Any] = {"f": farm}
    if only_unit:
        params["u"] = unit
    out: dict[tuple[str | None, str, str | None], dict[str, Any]] = {}
    for r in conn.execute(text(_GROUP_SQL.format(extra=extra)), params).mappings():
        key = r["stored_key"] or material_name_key(r["material_name"])
        g = out.setdefault(
            (r["mtype"], key, r["unit"]),
            {"balance": _ZERO, "by_type": defaultdict(lambda: _ZERO), "name": r["material_name"],
             "last_at": r["last_at"], "last_day": r["last_day"]},
        )
        g["balance"] += r["qty"]
        g["by_type"][r["txn_type"]] += r["qty"]
        if r["last_at"] > g["last_at"]:
            g["last_at"], g["name"] = r["last_at"], r["material_name"]
        if r["last_day"] > g["last_day"]:
            g["last_day"] = r["last_day"]
    return out


def get_stock_balance(
    conn: Connection, farm_business_id: uuid.UUID, material_type: str, material_name: str, unit: str
) -> Decimal:
    """Public: balance of one item (class + normalised name + unit) in one account; 0 when it was never stocked."""
    key = material_name_key(material_name)
    groups = _groups(conn, farm_business_id, unit=unit, only_unit=True)
    return groups.get((material_type, key, unit), {"balance": _ZERO})["balance"]


def effective_baselines(
    conn: Connection, farm: uuid.UUID, today: date
) -> dict[tuple[str | None, str], list[tuple[uuid.UUID, rules.Baseline]]]:
    """Baselines in force today per (class, item key): [(row id, Baseline)]."""
    out: dict[tuple[str | None, str], list[tuple[uuid.UUID, rules.Baseline]]] = defaultdict(list)
    for r in conn.execute(
        text(
            """SELECT material_safety_stock_id, material_type, material_name, material_name_key, unit, min_qty,
                      effective_start_date, effective_end_date
                 FROM material_safety_stock WHERE farm_business_id = :f"""
        ),
        {"f": farm},
    ).mappings():
        if not rules.is_effective(r["effective_start_date"], r["effective_end_date"], today):
            continue
        key = r["material_name_key"] or material_name_key(r["material_name"])
        out[(r["material_type"], key)].append(
            (uuid.UUID(str(r["material_safety_stock_id"])), rules.Baseline(r["unit"], r["min_qty"]))
        )
    return out


def _baselines_for(
    base: dict[tuple[str | None, str], list[tuple[uuid.UUID, rules.Baseline]]], mtype: str | None, key: str
) -> list[tuple[uuid.UUID, rules.Baseline]]:
    return base.get((mtype, key), []) + (base.get((None, key), []) if mtype is not None else [])


def list_stock(
    conn: Connection, farm: uuid.UUID, material_type: str | None, name_key: str | None, today: date
) -> dict[str, Any]:
    """Public: the balance view (per item and unit, with the safety status) and the transaction history."""
    if material_type is not None:
        check_material_type(material_type)
    key_filter = material_name_key(name_key) if name_key else None
    base = effective_baselines(conn, farm, today)
    items = []
    ordered = sorted(_groups(conn, farm).items(), key=lambda kv: (kv[0][0] or "", kv[0][1], kv[0][2] or ""))
    for (mtype, key, unit), g in ordered:
        if (material_type and mtype != material_type) or (key_filter and key != key_filter):
            continue
        found = _baselines_for(base, mtype, key)
        status = rules.safety_status(g["balance"], unit, [b for _i, b in found])
        same = next((b for _i, b in found if unit is not None and b.unit == unit), None)
        items.append(audit.to_jsonable({
            "material_type": mtype, "material_name": g["name"], "material_name_key": key, "unit": unit,
            "balance_qty": g["balance"], "qty_by_txn_type": dict(g["by_type"]),
            "safety_status": status, "min_qty": None if same is None else same.min_qty, "last_txn_date": g["last_day"],
        }))
    txns = []
    rows = conn.execute(
        text(
            """SELECT t.stock_txn_id, COALESCE(t.material_type, iu.material_type) AS mtype, t.material_name,
                      t.material_name_key AS stored_key, t.txn_type, t.txn_qty, t.unit, t.unit_price_amount,
                      t.txn_date, t.related_input_usage_id, t.note, t.created_at
                 FROM material_stock_txn t LEFT JOIN input_usage iu ON iu.input_usage_id = t.related_input_usage_id
                WHERE t.farm_business_id = :f ORDER BY t.txn_date DESC, t.created_at DESC, t.stock_txn_id"""
        ),
        {"f": farm},
    ).mappings()
    for r in rows:
        key = r["stored_key"] or material_name_key(r["material_name"])
        if (material_type and r["mtype"] != material_type) or (key_filter and key != key_filter):
            continue
        txns.append(audit.to_jsonable({
            "stock_txn_id": r["stock_txn_id"], "material_type": r["mtype"], "material_name": r["material_name"],
            "material_name_key": key, "txn_type": r["txn_type"], "txn_qty": r["txn_qty"], "unit": r["unit"],
            "unit_price_amount": r["unit_price_amount"], "txn_date": r["txn_date"],
            "related_input_usage_id": r["related_input_usage_id"], "note": r["note"], "created_at": r["created_at"],
        }))
        if len(txns) >= HISTORY_LIMIT:
            break
    return {"items": items, "transactions": txns}


# ---- shortage alert (ADR-0066 #4) -----------------------------------------------------------------------------------

def _recipients(conn: Connection, farm: uuid.UUID) -> list[uuid.UUID]:
    return [
        uuid.UUID(str(r.user_id))
        for r in conn.execute(
            text(
                """SELECT DISTINCT ur.user_id FROM user_farm_role ur
                     JOIN user_farm_business ub ON ub.user_id = ur.user_id AND ub.farm_business_id = ur.farm_business_id
                                               AND ub.status = 'ACTIVE'
                     JOIN app_user u ON u.app_user_id = ur.user_id AND u.is_active
                    WHERE ur.farm_business_id = :f AND ur.revoked_at IS NULL
                      AND ur.role_code IN ('FARM_OWNER', 'FARM_MANAGER')"""
            ),
            {"f": farm},
        )
    ]


def notify_after_decrease(
    conn: Connection, *, farm_business_id: uuid.UUID, material_type: str | None, material_name: str, unit: str,
    delta: Decimal, today: date | None = None,
) -> int:
    """Public: call after ANY ledger move that lowers an item's stock (usage deduction, adjustment down). ``delta`` is
    the signed quantity just booked (negative). Raises one PENDING notification per FARM_OWNER / FARM_MANAGER at the
    moment the balance falls below the baseline in the item's own unit; a stock-in, an already-short item, an item
    without baseline or with a baseline only in another unit alerts nobody. Returns the number of notifications.
    Same transaction as the caller; never commits. The body carries no money term (FR-AUTH-04)."""
    if delta >= 0:
        return 0
    from app.modules.notification import create_notification  # public hook (PD-33)

    key = material_name_key(material_name)
    base = effective_baselines(conn, farm_business_id, today or today_seoul())
    same = [(i, b) for i, b in _baselines_for(base, material_type, key) if b.unit == unit]
    if not same:
        return 0
    after = get_stock_balance(conn, farm_business_id, material_type or "OTHER", material_name, unit)
    sent = 0
    for sid, b in same:
        if not rules.crossed_below(after - delta, after, b.min_qty):
            continue
        for user in _recipients(conn, farm_business_id):
            msg = f"자재 재고가 기준 수량 아래로 내려갔습니다: {material_name}"
            try:
                nid = create_notification(
                    conn, recipient_user_id=user, trigger_domain="OTHER", notification_type="MATERIAL_LOW_STOCK",
                    related_entity_type="material_safety_stock", related_entity_id=sid, message=msg,
                    related_data={"material_type": material_type, "material_name_key": key, "unit": unit},
                )
            except ValueError:  # the item name tripped the money-word guard: say it without the name
                nid = create_notification(
                    conn, recipient_user_id=user, trigger_domain="OTHER", notification_type="MATERIAL_LOW_STOCK",
                    related_entity_type="material_safety_stock", related_entity_id=sid,
                    message="재고가 기준 수량 아래로 내려간 자재가 있습니다.",
                    related_data={"material_type": material_type, "material_name_key": key, "unit": unit},
                )
            sent += 1 if nid is not None else 0
    return sent


# ---- create ---------------------------------------------------------------------------------------------------------

def _cost_detail_id(conn: Connection, material_type: str) -> uuid.UUID:
    row = conn.execute(
        text(
            """SELECT cd.detail_id FROM code_detail cd JOIN code_category cc ON cc.category_id = cd.category_id
                WHERE cc.category_group = 'COST_CATEGORY' AND cc.category_code = 'COST_CATEGORY'
                  AND cd.detail_code = :c"""
        ),
        {"c": _COST_DETAIL[material_type]},
    ).first()
    if row is None:  # a seed (DDL 18) problem, not a client error
        raise RuntimeError(f"cost detail code for {material_type} is missing in the COST_CATEGORY seed")
    return uuid.UUID(str(row.detail_id))


def _insert_cash_cost(
    conn: Connection, *, crop_cycle_id: str, material_type: str, amount: Decimal, stock_txn_id: uuid.UUID, day: date
) -> uuid.UUID:
    """The CASH cost row of a purchase (ADR-0097 #1, ADR-0110): recognised on the purchase day."""
    cid = conn.execute(
        text(
            """INSERT INTO cost_log (crop_cycle_id, cost_category, cost_detail_code_id, cost_origin, amount,
                                     source_table, source_id, incurred_date, recognition_basis)
               VALUES (:c, 'MATERIAL', :d, 'DIRECT', :a, 'material_stock_txn', :s, :i, 'CASH')
               RETURNING cost_log_id"""
        ),
        {"c": crop_cycle_id, "d": _cost_detail_id(conn, material_type), "a": amount, "s": stock_txn_id, "i": day},
    ).scalar_one()
    return uuid.UUID(str(cid))


def create_stock_txn(
    conn: Connection, ctx: AuthzContext, body: schemas.StockCreate, today: date | None = None
) -> dict[str, Any]:
    """Public: book one manual stock entry (purchase, inbound or adjustment). ``ctx`` must hold MATERIAL_MANAGE for
    ``body.farm_business_id``. One unit of work; the caller commits."""
    farm = body.farm_business_id
    mtype = check_material_type(body.material_type)
    if body.txn_type in ("DISPOSAL", "USAGE_DEDUCTION"):
        raise AppError(
            UNPROCESSABLE, f"{body.txn_type} 은(는) 이 엔드포인트로 기록할 수 없습니다",
            field_errors=[FieldError(
                "txn_type", "not_allowed",
                "폐기는 POST /storage-lots/{id}/disposals, 사용 차감은 작업일지 자재 투입으로만 기록됩니다",
            )],
        )
    try:
        qty = rules.manual_txn_qty(body.txn_type, body.txn_qty)
    except ValueError as exc:
        raise bad("txn_qty", "invalid_quantity", str(exc)) from None
    if body.txn_type == "ADJUSTMENT" and not body.reason:
        raise bad("reason", "required", "재고 조정에는 사유(reason)가 필요합니다")
    if body.crop_cycle_id is not None and body.txn_type != "PURCHASE":
        raise bad("crop_cycle_id", "purchase_only", "작형은 구매(PURCHASE)에만 지정할 수 있습니다")
    if body.crop_cycle_id is not None:
        try:
            scope = get_cycle_scope(conn, body.crop_cycle_id)
        except AppError as exc:
            raise AppError(PERMISSION_DENIED, _DENIED) from exc
        if scope.farm_business_id != farm:
            raise AppError(PERMISSION_DENIED, _DENIED)
    day = body.txn_date or today or today_seoul()
    close_guard.assert_open(conn, farm, year_month=day, crop_cycle_id=body.crop_cycle_id)
    key = material_name_key(body.material_name)
    warnings: list[dict[str, Any]] = []
    with conn.begin_nested():
        sid = uuid.UUID(str(conn.execute(
            text(
                """INSERT INTO material_stock_txn (farm_business_id, material_name, txn_type, txn_qty, unit,
                                                   unit_price_amount, txn_date, note, created_by, material_type,
                                                   material_name_key)
                   VALUES (:f, :n, :t, :q, :u, :p, :d, :note, :a, :mt, :k) RETURNING stock_txn_id"""
            ),
            {"f": farm, "n": body.material_name, "t": body.txn_type, "q": qty, "u": body.unit,
             "p": body.unit_price_amount, "d": day, "note": body.reason, "a": ctx.user_id, "mt": mtype, "k": key},
        ).scalar_one()))
        cost_id: uuid.UUID | None = None
        cost_amount: Decimal | None = None
        if body.txn_type == "PURCHASE":
            if body.crop_cycle_id is None:
                warnings.append({"code": "COST_NOT_ATTRIBUTED",
                                 "message": "작형 미지정: 구매 비용이 기록되지 않았습니다(공동비용 배분 대상)."})
            else:
                cost_amount = rules.line_cost(qty, body.unit_price_amount)
                cost_id = _insert_cash_cost(
                    conn, crop_cycle_id=body.crop_cycle_id, material_type=mtype, amount=cost_amount,
                    stock_txn_id=sid, day=day,
                )
                if body.unit_price_amount is None:
                    warnings.append(
                        {"code": "UNIT_PRICE_MISSING", "message": "단가가 없어 구매 비용이 0으로 기록되었습니다."}
                    )
        after = {
            "stock_txn_id": sid, "farm_business_id": farm, "material_type": mtype, "material_name": body.material_name,
            "material_name_key": key, "txn_type": body.txn_type, "txn_qty": qty, "unit": body.unit,
            "unit_price_amount": body.unit_price_amount, "txn_date": day, "crop_cycle_id": body.crop_cycle_id,
            "cost_log_id": cost_id,
        }
        audit.record(conn, "material_stock_txn", sid, "CREATE", None, after, body.reason, ctx.user_id, actor_role(ctx))
        if qty < 0:
            notify_after_decrease(
                conn, farm_business_id=farm, material_type=mtype, material_name=body.material_name, unit=body.unit,
                delta=qty, today=today,
            )
    bal = get_stock_balance(conn, farm, mtype, body.material_name, body.unit)
    if bal < 0:
        warnings.append({"code": "NEGATIVE_STOCK", "message": "재고가 부족합니다(음수 재고).",
                         "balance_qty": float(bal), "unit": body.unit})
    base = effective_baselines(conn, farm, today or today_seoul())
    status = rules.safety_status(bal, body.unit, [b for _i, b in _baselines_for(base, mtype, key)])
    return audit.to_jsonable({
        **after, "cost_amount": cost_amount, "balance_qty": bal, "safety_status": status, "warnings": warnings,
        "created_by": ctx.user_id,
    })
