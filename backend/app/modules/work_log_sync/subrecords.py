"""Sub-records of a sync item: materials, labor, equipment (ADR-0175, DDL 27; FR-WORK-03).

Parsing: each row is the body of its module's create call plus a mandatory ``client_temp_id`` (key
``(work_log_id, client_temp_id)``, unique per work log in DDL 27). Processing runs inside the item's transaction:

* key known (a cancelled / zeroed row keeps its key): the first row is returned, ``DUPLICATE``; sent values that
  differ from the stored ones are a ``CONFLICT`` and the stored row is not touched;
* key unknown: created through the module's public function (``material_usage.create_usage``,
  ``labor.create_labor_usage``, ``equipment.create_equipment_usage``) with all that module's rules, cost and stock
  cascades; the key is then written to the new row (``UPDATE ... SET client_temp_id``, no module change needed), and a
  material usage is followed by ``material_stock.notify_after_decrease`` (WO-206b rule).

Any failure raises ``AppError`` and the caller rolls the whole item back (log and every sub-record).
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any, cast

from pydantic import BaseModel, ValidationError
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import audit
from app.core.errors import FieldError
from app.core.permissions import AuthzContext, authorize
from app.modules.equipment import EquipmentCreate, create_equipment_usage, get_equipment_usage
from app.modules.labor import LaborCreate, create_labor_usage, get_labor_usage
from app.modules.material_stock import notify_after_decrease
from app.modules.material_usage import MaterialCreate, create_usage, get_usage

SUB_LIMIT = 50  # assumption: at most 50 sub-records per kind and item


@dataclass(frozen=True)
class SubSpec:
    kind: str
    table: str
    pk: str
    permission: str
    model: type[BaseModel]


SUB_SPECS = (
    SubSpec("materials", "input_usage", "input_usage_id", "MATERIAL_CREATE", MaterialCreate),
    SubSpec("labor", "labor_usage", "labor_usage_id", "LABOR_CREATE", LaborCreate),
    SubSpec("equipment", "equipment_usage", "equipment_usage_id", "EQUIPMENT_CREATE", EquipmentCreate),
)
SPEC = {sp.kind: sp for sp in SUB_SPECS}

SubRow = tuple[str, str, BaseModel]  # (kind, client_temp_id, validated body)


def parse_subs(raw: dict[str, Any], errors: list[FieldError]) -> list[SubRow]:
    out: list[SubRow] = []
    for sp in SUB_SPECS:
        if sp.kind not in raw:
            continue
        rows = raw[sp.kind]
        if not isinstance(rows, list) or len(rows) > SUB_LIMIT or not all(isinstance(r, dict) for r in rows):
            errors.append(FieldError(sp.kind, "invalid_value", f"객체 배열(최대 {SUB_LIMIT}건)이어야 합니다"))
            continue
        seen: set[str] = set()
        for i, row in enumerate(rows):
            name = f"{sp.kind}[{i}]"
            tid = row.get("client_temp_id")
            if not isinstance(tid, str) or not tid.strip() or len(tid.strip()) > 128:
                errors.append(FieldError(f"{name}.client_temp_id", "invalid_value", "1~128자 문자열이 필요합니다"))
                continue
            tid = tid.strip()
            if tid in seen:
                errors.append(FieldError(f"{name}.client_temp_id", "duplicate", "요청 안에서 중복된 임시 ID입니다"))
                continue
            seen.add(tid)
            try:
                body = sp.model.model_validate({k: v for k, v in row.items() if k != "client_temp_id"})
            except ValidationError as exc:
                for e in exc.errors():
                    loc = ".".join(str(x) for x in e["loc"])
                    errors.append(FieldError(f"{name}.{loc}" if loc else name, str(e["type"]), str(e["msg"])))
                continue
            out.append((sp.kind, tid, body))
    return out


def _eq(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None:
        return bool(a == b)
    try:
        return Decimal(str(a)) == Decimal(str(b))
    except InvalidOperation:
        return bool(str(a) == str(b))


def _diff(kind: str, tid: str, body: BaseModel, stored: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Sent fields that the stored API view also carries and whose values differ (nested detail objects and the
    server-filled ``equipment_name`` are not compared). Key: ``<kind>[<client_temp_id>].<field>``."""
    out: dict[str, dict[str, Any]] = {}
    for k, v in body.model_dump(mode="json", exclude_none=True).items():
        if k == "equipment_name" or isinstance(v, dict | list) or k not in stored:
            continue
        if not _eq(v, stored[k]):
            out[f"{kind}[{tid}].{k}"] = {"local": audit.to_jsonable(v), "server": audit.to_jsonable(stored[k])}
    return out


def process_sub(conn: Connection, ctx: AuthzContext, farm: uuid.UUID, log_id: uuid.UUID, row: SubRow
                ) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    """Returns ``(result, conflict_data)``; result = ``{client_temp_id, status, usage_id}``."""
    kind, tid, body = row
    sp = SPEC[kind]
    found = conn.execute(
        text(f"SELECT {sp.pk} FROM {sp.table} WHERE work_log_id = :w AND client_temp_id = :t"),  # noqa: S608
        {"w": log_id, "t": tid},
    ).first()
    if found is not None:
        uid = uuid.UUID(str(found[0]))
        getter = {"materials": get_usage, "labor": get_labor_usage, "equipment": get_equipment_usage}[kind]
        diff = _diff(kind, tid, body, getter(conn, uid))
        return {"client_temp_id": tid, "status": "CONFLICT" if diff else "DUPLICATE", "usage_id": str(uid)}, diff
    sub_ctx = authorize(conn, ctx.user_id, sp.permission, farm)
    if kind == "materials":
        mat = cast(MaterialCreate, body)
        made = create_usage(conn, sub_ctx, log_id, mat)
    elif kind == "labor":
        made = create_labor_usage(conn, sub_ctx, log_id, cast(LaborCreate, body))
    else:
        made = create_equipment_usage(conn, sub_ctx, log_id, cast(EquipmentCreate, body))
    uid = uuid.UUID(str(made[sp.pk]))
    conn.execute(
        text(f"UPDATE {sp.table} SET client_temp_id = :t WHERE {sp.pk} = :i"),  # noqa: S608
        {"t": tid, "i": uid},
    )
    if kind == "materials":  # WO-206b: shortage alert after any stock decrease, same transaction
        notify_after_decrease(
            conn, farm_business_id=farm, material_type=mat.material_type, material_name=mat.material_name,
            unit=mat.unit, delta=-mat.quantity,
        )
    return {"client_temp_id": tid, "status": "SYNCED", "usage_id": str(uid)}, {}
