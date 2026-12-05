"""OTP sender and entrustment notice records (FR-AUTH-27, ADR-0156 section 4, ADR-0054 pattern C, DDL 17).

A change of sender is a NEW row; the previous active row is ended (``effective_end_date`` + ``is_active = FALSE``)
in the same transaction, so exactly one row is active (``uq_otp_provider_single_active``). Rows are never
deleted, and an ended row is history that can no longer be edited. Every change is written to ``audit_log``.

@trace FR-AUTH-27
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import IntegrityError

from app.core import audit
from app.core.errors import INVALID_STATE_TRANSITION, NOT_FOUND, UNPROCESSABLE, AppError, FieldError

KST = timezone(timedelta(hours=9))
_COLS = (
    "provider_id, provider_name, entrusted_task, entrustment_notice, notice_version, effective_start_date, "
    "effective_end_date, is_active, created_at, created_by, updated_at, updated_by"
)


def _unprocessable(field: str, code: str, message: str) -> AppError:
    return AppError(UNPROCESSABLE, message, field_errors=[FieldError(field, code, message)])


def row_out(row: Any) -> dict[str, Any]:
    out: dict[str, Any] = audit.to_jsonable(dict(row))
    return out


def list_all(conn: Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        text(f"SELECT {_COLS} FROM otp_provider_config ORDER BY effective_start_date, created_at")
    ).mappings()
    return [row_out(r) for r in rows]


def active_notice(conn: Connection, today: date) -> dict[str, Any] | None:
    """The row shown on the sign-up screen: active and already in force. None -> 404."""
    row = (
        conn.execute(
            text(
                "SELECT provider_name, entrusted_task, entrustment_notice, notice_version FROM otp_provider_config "
                "WHERE is_active AND effective_start_date <= :today "
                "AND (effective_end_date IS NULL OR effective_end_date >= :today)"
            ),
            {"today": today},
        )
        .mappings()
        .first()
    )
    return dict(row) if row else None


def today_kst(now: datetime) -> date:
    return now.astimezone(KST).date()


def create(
    conn: Connection, *, actor: uuid.UUID, actor_role: str, provider_name: str, entrusted_task: str | None,
    entrustment_notice: str, notice_version: str, effective_start_date: date,
) -> dict[str, Any]:
    latest_start = conn.execute(text("SELECT max(effective_start_date) FROM otp_provider_config")).scalar()
    if latest_start is not None and effective_start_date < latest_start:
        conn.rollback()
        raise _unprocessable(
            "effective_start_date", "before_previous_start", "적용시작일이 직전 사업자의 적용시작일보다 빠릅니다"
        )

    prior = (
        conn.execute(text(f"SELECT {_COLS} FROM otp_provider_config WHERE is_active FOR UPDATE")).mappings().first()
    )
    if prior is not None:
        # the previous sender ends the day before the new one starts (never before its own start: DDL CHECK)
        end = max(prior["effective_start_date"], effective_start_date - timedelta(days=1))
        conn.execute(
            text(
                "UPDATE otp_provider_config SET is_active = FALSE, effective_end_date = :e, updated_at = now(), "
                "updated_by = :u WHERE provider_id = :id"
            ),
            {"e": end, "u": actor, "id": prior["provider_id"]},
        )
        after = {**dict(prior), "is_active": False, "effective_end_date": end}
        audit.record(
            conn, "otp_provider_config", uuid.UUID(str(prior["provider_id"])), "UPDATE", dict(prior), after,
            "사업자 변경: 새 사업자 등록으로 직전 행 종료", actor, actor_role,
        )
    try:
        new = (
            conn.execute(
                text(
                    "INSERT INTO otp_provider_config (provider_name, entrusted_task, entrustment_notice, "
                    "notice_version, effective_start_date, created_by, updated_by) "
                    "VALUES (:n, COALESCE(:t, 'OTP 문자 발송'), :notice, :v, :s, :u, :u) "
                    f"RETURNING {_COLS}"
                ),
                {"n": provider_name, "t": entrusted_task, "notice": entrustment_notice, "v": notice_version,
                 "s": effective_start_date, "u": actor},
            )
            .mappings()
            .one()
        )
    except IntegrityError as exc:  # a concurrent registration won the single-active slot
        conn.rollback()
        raise AppError(INVALID_STATE_TRANSITION, "다른 사업자 등록이 동시에 처리되었습니다. 다시 시도하세요") from exc
    audit.record(
        conn, "otp_provider_config", uuid.UUID(str(new["provider_id"])), "CREATE", None, dict(new),
        "OTP 발송 사업자 등록", actor, actor_role,
    )
    conn.commit()
    return row_out(new)


def update(
    conn: Connection, *, provider_id: uuid.UUID, actor: uuid.UUID, actor_role: str, reason: str,
    entrustment_notice: str | None, notice_version: str | None, effective_end_date: date | None,
) -> dict[str, Any]:
    row = (
        conn.execute(
            text(f"SELECT {_COLS} FROM otp_provider_config WHERE provider_id = :id FOR UPDATE"),
            {"id": provider_id},
        )
        .mappings()
        .first()
    )
    if row is None:
        conn.rollback()
        raise AppError(NOT_FOUND, "OTP 발송 사업자를 찾을 수 없습니다")
    if not row["is_active"]:
        conn.rollback()
        raise AppError(INVALID_STATE_TRANSITION, "종료된 사업자 행은 이력이므로 수정할 수 없습니다")
    if effective_end_date is not None and effective_end_date < row["effective_start_date"]:
        conn.rollback()
        raise _unprocessable("effective_end_date", "before_start", "종료일이 적용시작일보다 빠릅니다")

    sets = ["updated_at = now()", "updated_by = :u"]
    params: dict[str, Any] = {"id": provider_id, "u": actor}
    if entrustment_notice is not None:
        sets.append("entrustment_notice = :notice")
        params["notice"] = entrustment_notice
    if notice_version is not None:
        sets.append("notice_version = :v")
        params["v"] = notice_version
    if effective_end_date is not None:  # entering an end date ends the row (ADR-0054 pattern C)
        sets.append("effective_end_date = :e")
        sets.append("is_active = FALSE")
        params["e"] = effective_end_date
    new = (
        conn.execute(
            text(f"UPDATE otp_provider_config SET {', '.join(sets)} WHERE provider_id = :id RETURNING {_COLS}"),
            params,
        )
        .mappings()
        .one()
    )
    audit.record(conn, "otp_provider_config", provider_id, "UPDATE", dict(row), dict(new), reason, actor, actor_role)
    conn.commit()
    return row_out(new)
