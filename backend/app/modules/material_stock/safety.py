"""Safety-stock baselines (FR-MATERIAL-08; ADR-0066, ADR-0077, ADR-0054 pattern C).

A baseline is keyed by account + class + normalised item key + unit. It is never edited: a new row replaces the open
one and the old row is closed the day before the new one starts. The API spec has no cancel endpoint for baselines.

Assumptions (RESULT-WO-206 section 5):
* B1 ``effective_start_date`` defaults to today (Asia/Seoul). A new start on or before the open row's start is 409
  (history is not rewritten); the same start for the same key is 409 CONFLICT (API spec).
* B2 PATCH starts the replacing row today, but never on the day of the row it replaces: a row that began today
  (or later) is replaced from the next day (``rules.next_start``). Only the open row can be replaced (409 otherwise).
* B3 "Effective rows" of the GET list = rows still open, plus rows whose period contains today (closed history is not
  listed). The shortage judgement uses only rows in force today.
"""
from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import IntegrityError

from app.core import audit
from app.core.errors import (
    CONFLICT,
    INVALID_STATE_TRANSITION,
    NOT_FOUND,
    AppError,
)
from app.core.permissions import AuthzContext
from app.modules.material_stock import rules, schemas
from app.modules.material_stock.service import actor_role, check_material_type, today_seoul
from app.modules.material_usage import material_name_key

_COLS = """material_safety_stock_id, farm_business_id, material_type, material_name, material_name_key, unit, min_qty,
           effective_start_date, effective_end_date, reason, created_at, created_by"""


def _present(r: Any) -> dict[str, Any]:
    d = dict(r)
    d["material_name_key"] = d["material_name_key"] or material_name_key(d["material_name"])
    return audit.to_jsonable(d)


def get_safety_stock_farm(conn: Connection, row_id: uuid.UUID) -> uuid.UUID:
    """Public: the account of a baseline row (404 when unknown)."""
    farm = conn.execute(
        text("SELECT farm_business_id FROM material_safety_stock WHERE material_safety_stock_id = :i"), {"i": row_id}
    ).scalar()
    if farm is None:
        raise AppError(NOT_FOUND, "resource not found")
    return uuid.UUID(str(farm))


def list_safety_stocks(
    conn: Connection, farm: uuid.UUID, material_type: str | None, today: date
) -> dict[str, Any]:
    if material_type is not None:
        check_material_type(material_type)
    rows = conn.execute(
        text(
            f"""SELECT {_COLS} FROM material_safety_stock
                 WHERE farm_business_id = :f AND (CAST(:t AS text) IS NULL OR material_type = :t)
                 ORDER BY material_type, material_name, unit, effective_start_date"""
        ),
        {"f": farm, "t": material_type},
    ).mappings()
    items = [
        _present(r) for r in rows
        if r["effective_end_date"] is None
        or rules.is_effective(r["effective_start_date"], r["effective_end_date"], today)
    ]
    return {"items": items}


def _same_key_rows(conn: Connection, farm: uuid.UUID, mtype: str, key: str, unit: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        text(
            f"""SELECT {_COLS} FROM material_safety_stock
                 WHERE farm_business_id = :f AND unit = :u AND material_type = :t FOR UPDATE"""
        ),
        {"f": farm, "u": unit, "t": mtype},
    ).mappings()
    return [dict(r) for r in rows if (r["material_name_key"] or material_name_key(r["material_name"])) == key]


def _conflict(message: str) -> AppError:
    return AppError(CONFLICT, message)


def create_safety_stock(
    conn: Connection, ctx: AuthzContext, body: schemas.SafetyCreate, today: date | None = None
) -> dict[str, Any]:
    farm = body.farm_business_id
    mtype = check_material_type(body.material_type)
    key = material_name_key(body.material_name)
    start = body.effective_start_date or today or today_seoul()
    try:
        with conn.begin_nested():
            same = _same_key_rows(conn, farm, mtype, key, body.unit)
            if any(r["effective_start_date"] == start for r in same):
                raise _conflict("같은 품목·단위의 기준이 같은 시작일에 이미 있습니다")
            open_row = next((r for r in same if r["effective_end_date"] is None), None)
            if open_row is not None and start <= open_row["effective_start_date"]:
                raise _conflict("현재 적용 중인 기준의 시작일보다 늦은 시작일만 등록할 수 있습니다")
            previous_id = None
            if open_row is not None:
                conn.execute(
                    text("UPDATE material_safety_stock SET effective_end_date = :e "
                         "WHERE material_safety_stock_id = :i"),
                    {"e": rules.closing_end(start), "i": open_row["material_safety_stock_id"]},
                )
                previous_id = open_row["material_safety_stock_id"]
            row = conn.execute(
                text(
                    f"""INSERT INTO material_safety_stock (farm_business_id, material_type, material_name,
                                                          material_name_key, unit, min_qty, effective_start_date,
                                                          created_by)
                        VALUES (:f, :t, :n, :k, :u, :q, :s, :c) RETURNING {_COLS}"""
                ),
                {"f": farm, "t": mtype, "n": body.material_name, "k": key, "u": body.unit, "q": body.min_qty,
                 "s": start, "c": ctx.user_id},
            ).mappings().one()
            out = _present(row)
            after = dict(out)
            after["previous_safety_stock_id"] = None if previous_id is None else str(previous_id)
            audit.record(conn, "material_safety_stock", row["material_safety_stock_id"], "CREATE", None, after, None,
                         ctx.user_id, actor_role(ctx))
    except IntegrityError:
        raise _conflict("같은 품목·단위의 기준이 같은 시작일에 이미 있습니다") from None
    out["previous_safety_stock_id"] = None if previous_id is None else str(previous_id)
    return out


def patch_safety_stock(
    conn: Connection, ctx: AuthzContext, row_id: uuid.UUID, body: schemas.SafetyPatch, today: date | None = None
) -> dict[str, Any]:
    day = today or today_seoul()
    try:
        with conn.begin_nested():
            old = conn.execute(
                text(f"SELECT {_COLS} FROM material_safety_stock WHERE material_safety_stock_id = :i FOR UPDATE"),
                {"i": row_id},
            ).mappings().first()
            if old is None:
                raise AppError(NOT_FOUND, "resource not found")
            if old["effective_end_date"] is not None:
                raise AppError(
                    INVALID_STATE_TRANSITION, "이미 종료된 기준은 변경할 수 없습니다. 현재 기준을 변경하세요."
                )
            start = rules.next_start(day, old_start=old["effective_start_date"])
            end = rules.closing_end(start)
            before = _present(old)
            conn.execute(
                text("UPDATE material_safety_stock SET effective_end_date = :e WHERE material_safety_stock_id = :i"),
                {"e": end, "i": row_id},
            )
            new = conn.execute(
                text(
                    f"""INSERT INTO material_safety_stock (farm_business_id, material_type, material_name,
                                                          material_name_key, unit, min_qty, effective_start_date,
                                                          reason, created_by)
                        VALUES (:f, :t, :n, :k, :u, :q, :s, :r, :c) RETURNING {_COLS}"""
                ),
                {"f": old["farm_business_id"], "t": old["material_type"], "n": old["material_name"],
                 "k": old["material_name_key"] or material_name_key(old["material_name"]), "u": old["unit"],
                 "q": body.min_qty, "s": start, "r": body.reason, "c": ctx.user_id},
            ).mappings().one()
            out = _present(new)
            after = {**out, "previous_effective_end_date": end.isoformat()}
            audit.record(conn, "material_safety_stock", row_id, "UPDATE", before, after, body.reason, ctx.user_id,
                         actor_role(ctx))
    except IntegrityError:
        raise _conflict("같은 품목·단위의 기준이 같은 시작일에 이미 있습니다") from None
    out["previous_safety_stock_id"] = str(row_id)
    return out
