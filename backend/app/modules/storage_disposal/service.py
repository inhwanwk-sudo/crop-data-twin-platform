"""Stock disposal: request, evidence photos, approval / rejection and the approval list (FR-STORE-04; ADR-0014,
ADR-0054, ADR-0056, ADR-0059, ADR-0063, ADR-0104, ADR-0106, ADR-0150, ADR-0176 #2, ADR-0177 #1, ADR-0178 #1,
BMD-0017; API spec Extended v1.10 section 5 and 0.5).

The service never commits: the router commits once, so the DISPOSAL row, its photos and the ``audit_log`` row go
together. The stock of a lot stays the sum of its events (ADR-0003): a request is a DISPOSAL event with
``approval_status='PENDING'`` and a positive quantity that does not reduce the balance; the approval flips it to
``APPROVED`` (then it counts), a rejection to ``REJECTED`` (it never counts). The ``inventory_txn`` row is otherwise
immutable (ADR-0054). Other modules are reached through their public packages only (PD-33): ``storage``,
``crop_cycle``.

Assumptions (RESULT-WO-408 section 5; each one is the conservative default of the work order):
* A-1 Closing month = ``txn_date`` of the disposal and the cycle's season; ``close_guard.assert_open`` runs before every
  other check, also before the identity and state checks (ADR-0178 section 1, PPM supplement 2).
* A-2 Decision order after the close check: not a disposal / not PENDING (409), requester != approver (403), lot
  cancelled (409), optimistic lock, stock (409 with the shortage), write. A non-disposal event is 409 before the
  identity check so a stock-in is never answered with a 403 about identities.
* A-3 A request is refused (409) when its quantity exceeds the balance at that moment; several PENDING requests may
  together exceed the balance (each is re-checked when it is approved).
* A-4 ``inventory_txn`` has no ``updated_at``: the optional ``expected_updated_at`` of an approval is compared with the
  one of the lot (``storage_lot.updated_at``, shown on every lot). A decision never touches that column.
* A-5 The rejection reason goes to ``audit_log.reason``; ``inventory_txn.reason`` keeps the request reason.
* A-6 ``evidence_photo.description`` (DDL 29, ADR-0181 #3; QA-D-091 / ADR-0182 #4): the description is validated,
  stored in the column, returned with every photo and kept in the audit row (like the disaster photos).
* A-7 A FIELD_WORKER registers a disposal in the cycles he is assigned to and adds photos only to a disposal he wrote.
"""
from __future__ import annotations

import uuid
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core import audit, close_guard, concurrency, files
from app.core.errors import (
    CONFLICT,
    INVALID_STATE_TRANSITION,
    NOT_FOUND,
    PERMISSION_DENIED,
    AppError,
    FieldError,
)
from app.core.permissions import AuthzContext, accessible_field_ids, authorize, require_distinct_actors
from app.core.sensitive import must_hide_sensitive
from app.integrations.storage import LocalStorage
from app.modules.crop_cycle import assert_cycle_status
from app.modules.storage import MONEY_FIELDS, lot_balance
from app.modules.storage_disposal import photos, rules

_DENIED = "접근 권한이 없습니다"
CYCLE_STATUSES_EVENT: tuple[str, ...] = ("IN_PROGRESS", "HARVESTED", "SETTLED")  # same set as the other stock events
_ROLE_ORDER = ("FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER")
_TXN_COLUMNS = ("inventory_txn_id, storage_lot_id, txn_type, txn_qty, txn_date, reason, approval_status, approved_by, "
                "counterpart_storage_lot_id, related_sales_log_id, created_at, created_by")


def deny() -> AppError:
    return AppError(PERMISSION_DENIED, _DENIED)


def to_uuid(value: uuid.UUID | str) -> uuid.UUID:
    key = rules.parse_uuid_text(value)
    if key is None:
        raise AppError(NOT_FOUND, "resource not found")
    return key


def actor_role(ctx: AuthzContext) -> str | None:
    for r in _ROLE_ORDER:
        if r in ctx.roles:
            return r
    return next(iter(sorted(ctx.roles)), None)


def _opt_str(value: Any) -> str | None:
    return None if value is None else str(value)


def _iso(value: Any) -> str | None:
    return None if value is None else value.isoformat()


def _num(value: Any) -> Any:
    return float(value) if isinstance(value, Decimal) else value


def present_txn(r: Mapping[Any, Any]) -> dict[str, Any]:
    """API shape of an ``inventory_txn`` row (the same keys the lot's transaction list shows)."""
    return {
        "inventory_txn_id": str(r["inventory_txn_id"]),
        "storage_lot_id": str(r["storage_lot_id"]),
        "txn_type": r["txn_type"],
        "txn_qty": _num(r["txn_qty"]),
        "txn_date": _iso(r["txn_date"]),
        "reason": r["reason"],
        "approval_status": r["approval_status"],
        "approved_by": _opt_str(r["approved_by"]),
        "counterpart_storage_lot_id": _opt_str(r["counterpart_storage_lot_id"]),
        "related_sales_log_id": _opt_str(r["related_sales_log_id"]),
        "created_at": _iso(r["created_at"]),
        "created_by": _opt_str(r["created_by"]),
    }


# ---- scopes ----------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class LotScope:
    """Where a lot lives; what a gate needs to authorize a call about it."""

    storage_lot_id: uuid.UUID
    crop_cycle_id: str
    farm_business_id: uuid.UUID | None
    created_by: uuid.UUID | None
    is_cancelled: bool


@dataclass(frozen=True)
class TxnScope:
    """A stock event with the scope of its lot (``txn_date`` picks the close month, A-1)."""

    inventory_txn_id: uuid.UUID
    txn_type: str
    approval_status: str | None
    txn_date: date
    created_by: uuid.UUID | None
    lot: LotScope


def lot_scope(conn: Connection, storage_lot_id: uuid.UUID | str) -> LotScope:
    lid = to_uuid(storage_lot_id)
    r = conn.execute(
        text(
            """SELECT l.storage_lot_id, l.crop_cycle_id, l.created_by, l.cancelled_at,
                      COALESCE(cc.farm_business_id, f.farm_business_id) AS farm_id
                 FROM storage_lot l JOIN crop_cycle cc ON cc.crop_cycle_id = l.crop_cycle_id
                 JOIN field f ON f.field_id = cc.field_id WHERE l.storage_lot_id = :l"""
        ),
        {"l": lid},
    ).first()
    if r is None:
        raise AppError(NOT_FOUND, "resource not found")
    return LotScope(
        lid, r.crop_cycle_id, None if r.farm_id is None else uuid.UUID(str(r.farm_id)),
        None if r.created_by is None else uuid.UUID(str(r.created_by)), r.cancelled_at is not None,
    )


def txn_scope(conn: Connection, inventory_txn_id: uuid.UUID | str) -> TxnScope:
    tid = to_uuid(inventory_txn_id)
    r = conn.execute(
        text("""SELECT storage_lot_id, txn_type, approval_status, txn_date, created_by
                  FROM inventory_txn WHERE inventory_txn_id = :t"""),
        {"t": tid},
    ).first()
    if r is None:
        raise AppError(NOT_FOUND, "resource not found")
    return TxnScope(tid, r.txn_type, r.approval_status, r.txn_date,
                    None if r.created_by is None else uuid.UUID(str(r.created_by)), lot_scope(conn, r.storage_lot_id))


def _lock_lot(conn: Connection, lot_id: uuid.UUID) -> dict[str, Any]:
    """The lot row locked ``FOR UPDATE`` (the same lock the stock writers of WO-407 take, so a disposal approval and a
    sale outbound of one lot never read the same stale balance); 404 when unknown."""
    row = conn.execute(
        text("""SELECT storage_lot_id, crop_cycle_id, updated_at, cancelled_at
                  FROM storage_lot WHERE storage_lot_id = :l FOR UPDATE"""),
        {"l": lot_id},
    ).mappings().first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    return dict(row)


def _lock_txn(conn: Connection, txn_id: uuid.UUID) -> dict[str, Any]:
    row = conn.execute(
        text(f"SELECT {_TXN_COLUMNS} FROM inventory_txn WHERE inventory_txn_id = :t FOR UPDATE"), {"t": txn_id}
    ).mappings().first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    return dict(row)


def _farm(scope: LotScope) -> uuid.UUID:
    if scope.farm_business_id is None:
        raise deny()
    return scope.farm_business_id


def assert_may_write_record(ctx: AuthzContext, created_by: uuid.UUID | None) -> None:
    """API spec Extended section 0: a caller who is only FIELD_WORKER corrects only the records he wrote."""
    if must_hide_sensitive(ctx.roles) and created_by != ctx.user_id:
        raise deny()


def reject_money_from_field_worker(ctx: AuthzContext, given: Iterable[str]) -> None:
    """ADR-0176 #2: a FIELD_WORKER who sends a money key gets 403 (checked before the unknown-field 400)."""
    sent = sorted(k for k in given if k in MONEY_FIELDS)
    if sent and must_hide_sensitive(ctx.sensitive_roles):
        raise AppError(
            PERMISSION_DENIED, "현장 작업자는 금액을 입력할 수 없습니다.",
            field_errors=[FieldError(k, "money_not_allowed", "금액 입력 권한이 없습니다") for k in sent],
        )


def shortage_error(balance: Decimal, wanted: Decimal) -> AppError:
    """409 with the shortage in the message and as a field error (the screen shows it, HG-14)."""
    short = wanted - balance
    msg = (f"재고 잔량이 부족합니다. 현재 잔량 {rules.fmt_qty(balance)}, 요청 {rules.fmt_qty(wanted)}, "
           f"부족 수량 {rules.fmt_qty(short)}")
    return AppError(CONFLICT, msg, field_errors=[FieldError("txn_qty", "insufficient_stock", msg)])


# ---- views -----------------------------------------------------------------------------------------------

def _pending_qty(conn: Connection, lot_id: uuid.UUID) -> Decimal:
    return Decimal(conn.execute(
        text("""SELECT COALESCE(SUM(txn_qty), 0) FROM inventory_txn
                 WHERE storage_lot_id = :l AND txn_type = 'DISPOSAL' AND approval_status = 'PENDING'"""),
        {"l": lot_id},
    ).scalar_one())


def disposal_view(conn: Connection, txn_id: uuid.UUID) -> dict[str, Any]:
    """The disposal as the API shows it: the event, its live photos and the lot's balance / pending quantity."""
    row = conn.execute(
        text(f"SELECT {_TXN_COLUMNS} FROM inventory_txn WHERE inventory_txn_id = :t"), {"t": txn_id}
    ).mappings().first()
    if row is None:
        raise AppError(NOT_FOUND, "resource not found")
    out = present_txn(row)
    out["evidence_photos"] = photos.list_photos(conn, txn_id)
    lot_id = uuid.UUID(str(row["storage_lot_id"]))
    out["balance_qty"] = _num(lot_balance(conn, lot_id))
    out["pending_disposal_qty"] = _num(_pending_qty(conn, lot_id))
    return out


# ---- request (FR-STORE-04: TC-FR-STORE-04-11/12/13/18) ---------------------------------------------------

def _parse_create(fields: Mapping[str, Any]) -> dict[str, Any]:
    rules.unknown_fields(fields.keys(), rules.CREATE_FIELDS)
    for name, label in (("txn_qty", "폐기 수량"), ("txn_date", "폐기일"), ("reason", "사유")):
        if rules.is_blank(fields.get(name)):
            raise rules.missing(name, label)
    return {
        "txn_qty": rules.parse_qty("txn_qty", fields["txn_qty"]),
        "txn_date": rules.parse_date("txn_date", fields["txn_date"]),
        "reason": rules.parse_reason(fields["reason"]),
        "channel": rules.parse_channel(fields.get("channel"), required=False),
    }


def _check_photo_count(count: int, channel: str) -> None:
    if count < 1:
        raise rules.bad("evidence_photos", "required", "증빙사진을 1장 이상 첨부해야 합니다(최대 5장)")
    if count > rules.MAX_PHOTOS:
        raise rules.bad("evidence_photos", "PHOTO_LIMIT", f"증빙사진은 최대 {rules.MAX_PHOTOS}장입니다")
    if channel == "PC" and count > rules.MAX_PC_PHOTOS:
        raise AppError(
            CONFLICT, f"PC에서는 폐기 건당 사진을 {rules.MAX_PC_PHOTOS}장까지 등록할 수 있습니다.",
            field_errors=[FieldError("channel", "PC_PHOTO_LIMIT", f"PC 채널 사진은 {rules.MAX_PC_PHOTOS}장까지입니다")],
        )


def _write_request(
    conn: Connection, ctx: AuthzContext, scope: LotScope, qty: Decimal, day: date, reason: str,
    processed: list[files.ProcessedImage], channel: str, storage: LocalStorage | None,
) -> dict[str, Any]:
    """Locks the lot, checks it and writes the PENDING DISPOSAL row, its photos and the audit row."""
    farm = _farm(scope)
    close_guard.assert_open(conn, farm, year_month=day, crop_cycle_id=scope.crop_cycle_id)
    lot = _lock_lot(conn, scope.storage_lot_id)
    if lot["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "취소된 저장 로트에는 폐기를 요청할 수 없습니다.")
    assert_cycle_status(conn, scope.crop_cycle_id, CYCLE_STATUSES_EVENT)
    balance = lot_balance(conn, scope.storage_lot_id)
    if qty > balance:
        raise shortage_error(balance, qty)  # A-3
    tid = uuid.UUID(str(conn.execute(
        text("""INSERT INTO inventory_txn (storage_lot_id, txn_type, txn_qty, txn_date, reason, approval_status,
                                           created_by)
                VALUES (:l, 'DISPOSAL', :q, :d, :r, 'PENDING', :u) RETURNING inventory_txn_id"""),
        {"l": scope.storage_lot_id, "q": qty, "d": day, "r": reason, "u": ctx.user_id},
    ).scalar_one()))
    photo_ids: list[uuid.UUID] = []
    if processed:
        assert storage is not None
        photo_ids = photos.insert_photos(conn, tid, processed, channel, ctx.user_id, storage)
    row = conn.execute(
        text(f"SELECT {_TXN_COLUMNS} FROM inventory_txn WHERE inventory_txn_id = :t"), {"t": tid}
    ).mappings().one()
    after = present_txn(row)
    after["evidence_photo_ids"] = [str(p) for p in photo_ids]
    audit.record(conn, "inventory_txn", tid, "CREATE", None, after, reason, ctx.user_id, actor_role(ctx))
    return disposal_view(conn, tid)


# @trace FR-STORE-04
def create_disposal(
    conn: Connection, ctx: AuthzContext, storage_lot_id: uuid.UUID | str, fields: Mapping[str, Any],
    uploads: list[bytes], storage: LocalStorage,
) -> dict[str, Any]:
    """``POST /storage-lots/{id}/disposals``: a disposal request with 1..5 evidence photos. Order: FIELD_WORKER money
    (403) -> format (400) -> photo count (400 / 409) -> close period (409) -> images (413 / 415) -> lot and cycle state
    (409) -> stock (409) -> rows. The caller's gate has already judged the permission and the assignment."""
    reject_money_from_field_worker(ctx, fields.keys())
    v = _parse_create(fields)
    _check_photo_count(len(uploads), v["channel"])
    scope = lot_scope(conn, storage_lot_id)
    close_guard.assert_open(conn, _farm(scope), year_month=v["txn_date"], crop_cycle_id=scope.crop_cycle_id)
    processed = photos.process_all(uploads)  # before the lot is locked: image work never holds the stock lock
    return _write_request(conn, ctx, scope, v["txn_qty"], v["txn_date"], v["reason"], processed, v["channel"], storage)


# @trace FR-STORE-04
def record_disposal_request(
    conn: Connection, ctx: AuthzContext, storage_lot_id: uuid.UUID | str, qty: Decimal | float | int | str,
    txn_date: date | str, reason: str,
) -> dict[str, Any]:
    """Public (agreed in WO-407): write a DISPOSAL request (positive quantity, ``approval_status='PENDING'``, the
    balance untouched until it is approved) in the caller's transaction, with its audit row. The checks are the
    request's own (close period, lot and cycle state, balance); the caller has authorized the user. The evidence photos
    come from ``POST /storage-lots/{id}/disposals`` or ``POST /inventory-txns/{id}/evidence-photos``."""
    amount = rules.parse_qty("txn_qty", qty)
    day = rules.parse_date("txn_date", txn_date)
    why = rules.parse_reason(reason)
    return _write_request(conn, ctx, lot_scope(conn, storage_lot_id), amount, day, why, [], rules.DEFAULT_CHANNEL, None)


# ---- evidence photo of a PENDING disposal (FR-STORE-04: TC-FR-STORE-04-04/05/06) -------------------------

def parse_photo_inputs(data: bytes | None, channel: Any, description: Any) -> tuple[str, str]:
    """Format checks of the upload (400): the channel, the description and a non-empty file."""
    chan = rules.parse_channel(channel, required=True)
    desc = rules.parse_description(description)
    if data is None:
        raise rules.missing("file", "파일")
    if not data:
        raise rules.bad("file", "required", "빈 파일은 등록할 수 없습니다")
    return chan, desc


# @trace FR-STORE-04
def add_evidence_photo(
    conn: Connection, ctx: AuthzContext, inventory_txn_id: uuid.UUID | str, *, data: bytes | None, channel: Any,
    description: Any, storage: LocalStorage,
) -> dict[str, Any]:
    """``POST /inventory-txns/{id}/evidence-photos`` (ADR-0150, ADR-0106): one more photo of a PENDING disposal. Rules:
    5 live photos in total and at most 3 of channel PC (``409`` with the field codes ``PHOTO_LIMIT`` /
    ``PC_PHOTO_LIMIT``, the same wording as the disaster photos). Order: own record (403) -> format (400) -> close
    period (409) -> the event is a PENDING disposal (409) -> image (413 / 415) -> limits (409) -> write."""
    scope = txn_scope(conn, inventory_txn_id)
    assert_may_write_record(ctx, scope.created_by)
    chan, desc = parse_photo_inputs(data, channel, description)
    assert data is not None
    close_guard.assert_open(conn, _farm(scope.lot), year_month=scope.txn_date, crop_cycle_id=scope.lot.crop_cycle_id)
    processed = files.process_image(data)  # 413 / 415 before anything is counted or written
    txn = _lock_txn(conn, scope.inventory_txn_id)  # serialises the limit check and a parallel decision
    if txn["txn_type"] != "DISPOSAL" or txn["approval_status"] != "PENDING":
        raise AppError(INVALID_STATE_TRANSITION, "승인 대기(PENDING) 중인 폐기 건에만 증빙사진을 추가할 수 있습니다.")
    live = photos.live_rows(conn, scope.inventory_txn_id)
    if chan == "PC" and sum(1 for r in live if r["upload_channel"] == "PC") >= rules.MAX_PC_PHOTOS:
        raise AppError(
            CONFLICT, f"PC에서는 폐기 건당 사진을 {rules.MAX_PC_PHOTOS}장까지 등록할 수 있습니다.",
            field_errors=[FieldError("channel", "PC_PHOTO_LIMIT", f"PC 채널 사진은 {rules.MAX_PC_PHOTOS}장까지입니다")],
        )
    if len(live) >= rules.MAX_PHOTOS:
        raise AppError(
            CONFLICT, f"폐기 건당 증빙사진은 {rules.MAX_PHOTOS}장까지 등록할 수 있습니다.",
            field_errors=[FieldError("file", "PHOTO_LIMIT", f"사진은 최대 {rules.MAX_PHOTOS}장입니다")],
        )
    (pid,) = photos.insert_photos(conn, scope.inventory_txn_id, [processed], chan, ctx.user_id, storage,
                                  description=desc)
    row = next(r for r in photos.live_rows(conn, scope.inventory_txn_id) if str(r["evidence_photo_id"]) == str(pid))
    out = photos.present(row)
    audit.record(
        conn, "evidence_photo", pid, "CREATE", None, {**{k: audit.to_jsonable(v) for k, v in out.items()},
                                                      "description": desc}, None, ctx.user_id, actor_role(ctx),
    )
    out["description"] = desc
    return out


# ---- approve / reject (FR-STORE-04: TC-FR-STORE-04-02/03/07/08/09/10/19) ---------------------------------

def parse_approve_body(body: Any) -> tuple[str | None, datetime | None]:
    """The approve body is optional: ``comment`` (kept as the audit reason) and ``expected_updated_at`` (of the lot)."""
    if body is None:
        return None, None
    if not isinstance(body, Mapping):
        raise rules.bad("body", "invalid_type", "요청 본문은 JSON 객체여야 합니다")
    rules.unknown_fields(body.keys(), rules.APPROVE_FIELDS)
    comment = body.get("comment")
    expected = body.get("expected_updated_at")
    return (None if comment is None else rules.parse_text("comment", comment, rules.MAX_REASON, "의견"),
            None if expected is None else rules.parse_expected_updated_at(expected))


def parse_reject_body(body: Any) -> str:
    if body is None:
        body = {}
    if not isinstance(body, Mapping):
        raise rules.bad("body", "invalid_type", "요청 본문은 JSON 객체여야 합니다")
    rules.unknown_fields(body.keys(), rules.REJECT_FIELDS)
    return rules.parse_reason(body.get("reason"))


# @trace FR-STORE-04
def apply_disposal_decision(
    conn: Connection, ctx: AuthzContext, inventory_txn_id: uuid.UUID | str, approve: bool, reason: str | None,
    expected_updated_at: datetime | None = None,
) -> dict[str, Any]:
    """Public (agreed in WO-407): approve or reject a PENDING disposal in the caller's transaction (the caller has
    authorized the user for STORAGE_APPROVE). Approval writes ``approval_status='APPROVED'`` and ``approved_by`` so the
    quantity counts against the stock from now on; a rejection writes ``REJECTED`` and the stock never changes. Order
    (A-1, A-2): close period (409) -> disposal in PENDING (409) -> requester != approver (403) -> lot cancelled (409) ->
    cycle state and optimistic lock -> stock, 409 with the shortage when the balance would go negative -> write ->
    audit. The lot is locked before the event, as every stock writer does."""
    tid = to_uuid(inventory_txn_id)
    scope = txn_scope(conn, tid)
    lot = _lock_lot(conn, scope.lot.storage_lot_id)
    txn = _lock_txn(conn, tid)  # re-read under the lock: the state may have changed while we waited
    close_guard.assert_open(conn, _farm(scope.lot), year_month=scope.txn_date, crop_cycle_id=scope.lot.crop_cycle_id)
    if txn["txn_type"] != "DISPOSAL" or txn["approval_status"] != "PENDING":
        now_state = txn["approval_status"] or txn["txn_type"]
        raise AppError(INVALID_STATE_TRANSITION,
                       f"승인 대기(PENDING) 폐기 건만 처리할 수 있습니다(현재 {now_state}).")
    if txn["created_by"] is not None:
        # ADR-0056 / BMD-0017: two identities
        require_distinct_actors(uuid.UUID(str(txn["created_by"])), uuid.UUID(str(ctx.user_id)))
    if lot["cancelled_at"] is not None:
        raise AppError(INVALID_STATE_TRANSITION, "취소된 저장 로트의 폐기 건은 처리할 수 없습니다.")
    if approve:
        assert_cycle_status(conn, scope.lot.crop_cycle_id, CYCLE_STATUSES_EVENT)
    if expected_updated_at is not None:
        concurrency.assert_unmodified(
            conn, "storage_lot", "storage_lot_id", scope.lot.storage_lot_id, expected_updated_at)
    if approve:
        balance = lot_balance(conn, scope.lot.storage_lot_id)
        wanted = Decimal(txn["txn_qty"])
        if balance - wanted < 0:
            raise shortage_error(balance, wanted)
    before = present_txn(txn)
    status = "APPROVED" if approve else "REJECTED"
    conn.execute(
        text("""UPDATE inventory_txn SET approval_status = :s, approved_by = :u WHERE inventory_txn_id = :t"""),
        {"s": status, "u": ctx.user_id, "t": tid},
    )
    after = disposal_view(conn, tid)
    audit.record(conn, "inventory_txn", tid, "APPROVE" if approve else "REJECT", before,
                 {k: v for k, v in after.items()
                  if k not in ("evidence_photos", "balance_qty", "pending_disposal_qty")},
                 reason, ctx.user_id, actor_role(ctx))
    return after


# ---- approval list (FR-STORE-04: TC-FR-STORE-04-01/14/20) ------------------------------------------------

def pending_disposals(
    conn: Connection, farm_business_ids: Iterable[uuid.UUID], *, crop_cycle_id: str | None = None,
    field_ids: Iterable[uuid.UUID] | None = None, exclude_requester: uuid.UUID | None = None,
) -> list[dict[str, Any]]:
    """PENDING disposals of live lots of the given accounts as approval items (ADR-0063 item shape), oldest first.
    ``exclude_requester`` leaves out that user's own requests (ADR-0056). The quantity is not money: no ``amount``."""
    farms = [str(f) for f in farm_business_ids]
    if not farms:
        return []
    fields = None if field_ids is None else [str(f) for f in field_ids]
    found = conn.execute(
        text("""SELECT t.inventory_txn_id, t.txn_qty, t.created_at, t.created_by, l.crop_cycle_id, l.lot_code,
                       COALESCE(cc.farm_business_id, f.farm_business_id) AS farm_id
                  FROM inventory_txn t JOIN storage_lot l ON l.storage_lot_id = t.storage_lot_id
                  JOIN crop_cycle cc ON cc.crop_cycle_id = l.crop_cycle_id
                  JOIN field f ON f.field_id = cc.field_id
                 WHERE t.txn_type = 'DISPOSAL' AND t.approval_status = 'PENDING' AND l.cancelled_at IS NULL
                   AND COALESCE(cc.farm_business_id, f.farm_business_id) = ANY(CAST(:farms AS uuid[]))
                   AND (CAST(:cycle AS text) IS NULL OR l.crop_cycle_id = :cycle)
                   AND (CAST(:fields AS uuid[]) IS NULL OR cc.field_id = ANY(CAST(:fields AS uuid[])))
                   AND (CAST(:me AS uuid) IS NULL OR t.created_by IS DISTINCT FROM CAST(:me AS uuid))
                 ORDER BY t.created_at, t.inventory_txn_id"""),
        {"farms": farms, "cycle": crop_cycle_id, "fields": fields,
         "me": None if exclude_requester is None else str(exclude_requester)},
    ).mappings().all()
    return [
        {
            "type": rules.PENDING_TYPE, "target_id": str(r["inventory_txn_id"]),
            "title": f"재고 폐기 승인 대기 - {r['lot_code'] or '로트'} {rules.fmt_qty(Decimal(r['txn_qty']))}kg",
            "crop_cycle_id": r["crop_cycle_id"], "requested_at": audit.to_jsonable(r["created_at"]),
            "requested_by": audit.to_jsonable(r["created_by"]), "farm_business_id": str(r["farm_id"]),
        }
        for r in found
    ]


def pending_disposals_for_caller(
    conn: Connection, ctx: AuthzContext, *, crop_cycle_id: str | None = None
) -> list[dict[str, Any]]:
    """Public (``approvals`` source ``STORAGE_APPROVE``): the disposals the caller may approve now: the accounts where
    he holds STORAGE_APPROVE (role and data-scope intersection, ASSIGNED_FIELDS applied), his own requests left out."""
    try:
        grant = authorize(conn, ctx.user_id, "STORAGE_APPROVE", ctx.farm_business_id)
    except AppError as exc:
        if exc.error_code != PERMISSION_DENIED:
            raise
        return []
    if not grant.farm_business_ids:
        return []
    return pending_disposals(
        conn, grant.farm_business_ids, crop_cycle_id=crop_cycle_id, field_ids=accessible_field_ids(conn, grant),
        exclude_requester=ctx.user_id)

