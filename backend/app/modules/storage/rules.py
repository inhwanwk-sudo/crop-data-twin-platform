"""Pure parsing and rules of the storage module (FR-STORE-01, 02, 03; ADR-0003, 0055, 0056).

No database here. Values arrive as JSON values (or text); every parser answers ``400 VALIDATION_FAILED`` with a
``field_errors`` entry of the field name.

Quantity convention (API spec Extended section 5, "sign" sentence): the stored ``txn_qty`` of INBOUND, OUTBOUND, LOSS,
and
DISPOSAL is the POSITIVE amount (the type gives the sign); ADJUSTMENT and TRANSFER are stored SIGNED (an adjustment is
plus or minus, a transfer is minus on the departure row and plus on the arrival row). The balance of a lot is the sum
of the signed effects; a DISPOSAL counts only when ``approval_status = 'APPROVED'`` (ADR-0056).
"""
from __future__ import annotations

import re
import uuid
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any
from zoneinfo import ZoneInfo

from app.core.errors import VALIDATION_FAILED, AppError, FieldError

SEOUL = ZoneInfo("Asia/Seoul")
CYCLE_ID_RE = re.compile(r"^[0-9]{4}-[^-/\s]+-[^-/\s]+-[^-/\s]+-[^-/\s]+-[0-9]{4}$")  # DDL 20 shape, path-safe
MIN_YEAR, MAX_YEAR = 2000, 2100
MAX_QTY = Decimal(10) ** 9  # kg, exclusive
MAX_CODE = 60
MAX_LOCATION = 200
MAX_UNIT = 20
MAX_REASON = 500
DEFAULT_UNIT = "kg"
DEFAULT_LIMIT = 100
MAX_LIMIT = 500

# the stock-event types a user may record through ``POST .../transactions`` (OUTBOUND is a sales allocation, DISPOSAL
# has its own endpoint (WO-408), TRANSFER has ``/transfers``)
USER_TXN_TYPES = ("INBOUND", "LOSS", "ADJUSTMENT")
OTHER_TXN_TYPES = ("OUTBOUND", "DISPOSAL", "TRANSFER")

# Money keys of this module's responses: removed for a FIELD_WORKER, a 403 when a FIELD_WORKER sends them (ADR-0176 #2).
MONEY_FIELDS: frozenset[str] = frozenset(
    {"storage_loss_amount", "unit_cost_per_kg", "disaster_estimated_loss_amount", "estimated_loss_amount"}
)

LOT_CREATE_FIELDS = frozenset({"crop_cycle_id", "lot_code", "location", "initial_qty", "unit", "stored_at"})
LOT_PATCH_FIELDS = frozenset({"lot_code", "location"})
LOT_PATCH_CONTROL = frozenset({"reason", "expected_updated_at"})
TXN_FIELDS = frozenset({"txn_type", "txn_qty", "txn_date", "reason"})
TRANSFER_FIELDS = frozenset({"target_storage_lot_id", "txn_qty", "txn_date", "reason"})

# sign of the stored quantity: +1 / -1 for the unsigned types, 0 = the value is stored signed already
SQL_BALANCE = """COALESCE(SUM(CASE t.txn_type
        WHEN 'INBOUND' THEN t.txn_qty
        WHEN 'OUTBOUND' THEN -t.txn_qty
        WHEN 'LOSS' THEN -t.txn_qty
        WHEN 'DISPOSAL' THEN CASE WHEN t.approval_status = 'APPROVED' THEN -t.txn_qty ELSE 0 END
        WHEN 'ADJUSTMENT' THEN t.txn_qty
        WHEN 'TRANSFER' THEN t.txn_qty
        ELSE 0 END), 0)"""


def bad(field: str, code: str, message: str) -> AppError:
    return AppError(VALIDATION_FAILED, message, field_errors=[FieldError(field, code, message)])


def missing(field: str, label: str) -> AppError:
    return bad(field, "required", f"{label}({field})은(는) 필수입니다")


def is_blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def fmt_qty(value: Decimal) -> str:
    """A quantity as plain text without trailing zeros (``0.5``, ``100``) for messages."""
    return format(value.normalize(), "f")


def parse_uuid(field: str, raw: Any) -> uuid.UUID:
    if isinstance(raw, str):
        try:
            return uuid.UUID(raw.strip())
        except ValueError:
            pass
    raise bad(field, "invalid_uuid", f"{field} 은(는) UUID 형식이어야 합니다")


def parse_cycle_id(field: str, raw: Any) -> str:
    if isinstance(raw, str) and CYCLE_ID_RE.match(raw.strip()):
        return raw.strip()
    raise bad(field, "invalid_value", f"{field} 형식이 올바르지 않습니다")


def parse_date(field: str, raw: Any) -> date:
    """``YYYY-MM-DD`` or an ISO date-time (the day it names in Korean time); anything else is a 400."""
    if isinstance(raw, str):
        text = raw.strip()
        value: date | None = None
        try:
            if len(text) == 10:
                value = date.fromisoformat(text)
            elif len(text) > 10:
                moment = datetime.fromisoformat(text)
                value = (moment.astimezone(SEOUL) if moment.tzinfo is not None else moment).date()
        except ValueError:
            value = None
        if value is not None and MIN_YEAR <= value.year <= MAX_YEAR:
            return value
    raise bad(field, "invalid_date", f"{field} 은(는) YYYY-MM-DD 날짜여야 합니다({MIN_YEAR}~{MAX_YEAR}년)")


def parse_qty(field: str, raw: Any, *, signed: bool = False) -> Decimal:
    """A quantity: a JSON number or numeric text, finite, below ``MAX_QTY``. Positive (> 0) unless ``signed`` (then
    non-zero, minus allowed). A boolean is not a number."""
    value: Decimal | None = None
    if isinstance(raw, bool):
        value = None
    elif isinstance(raw, int | float | Decimal):
        value = Decimal(str(raw))
    elif isinstance(raw, str):
        try:
            value = Decimal(raw.strip())
        except InvalidOperation:
            value = None
    if value is None or not value.is_finite():
        raise bad(field, "invalid_number", f"{field} 은(는) 숫자여야 합니다")
    if value == 0 or (value < 0 and not signed):
        raise bad(field, "out_of_range", f"{field} 은(는) {'0이 아닌 수' if signed else '0보다 큰 수'}여야 합니다")
    if abs(value) >= MAX_QTY:
        raise bad(field, "out_of_range", f"{field} 은(는) {MAX_QTY} 미만이어야 합니다")
    return value


def parse_text(field: str, raw: Any, maximum: int, label: str) -> str:
    """A text given on purpose: not blank, at most ``maximum`` characters."""
    if not isinstance(raw, str) or not raw.strip():
        raise bad(field, "blank", f"{label}({field})은(는) 비워 둘 수 없습니다")
    value = raw.strip()
    if len(value) > maximum:
        raise bad(field, "too_long", f"{label}({field})은(는) {maximum}자 이하여야 합니다")
    return value


def parse_reason(raw: Any) -> str:
    if is_blank(raw):
        raise missing("reason", "사유")
    return parse_text("reason", raw, MAX_REASON, "사유")


def parse_expected_updated_at(raw: Any) -> datetime:
    if isinstance(raw, str):
        try:
            value = datetime.fromisoformat(raw.strip())
        except ValueError:
            value = None
        if value is not None and value.tzinfo is not None:
            return value
    raise bad(
        "expected_updated_at", "invalid_datetime", "expected_updated_at 은(는) 시간대가 있는 ISO 시각이어야 합니다"
    )


def unknown_fields(given: Any, allowed: frozenset[str]) -> None:
    extra = sorted(str(k) for k in given if k not in allowed)
    if extra:
        raise AppError(
            VALIDATION_FAILED, "알 수 없는 필드가 있습니다",
            field_errors=[
                FieldError(k, "unknown_field", f"{k} 은(는) 이 요청에서 쓸 수 없는 필드입니다") for k in extra
            ],
        )


def q2(value: Decimal) -> Decimal:
    """Money rounding of the profit module (two decimals, half up)."""
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def auto_lot_code(stored_at: date, seq: int) -> str:
    return f"LOT-{stored_at:%Y%m%d}-{seq:03d}"


def entry_limit(*, marketable_total: Decimal, core_sold: Decimal, lots_inbound: Decimal) -> Decimal:
    """What may still be stored (ADR-0055): the marketable quantity of the live harvests, minus what was sold the Core
    way (a sale that did not come out of a lot), minus what the live lots took in."""
    return marketable_total - core_sold - lots_inbound
