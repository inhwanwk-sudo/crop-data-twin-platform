# core: common mechanisms for write WOs (WO-005)

All functions take the request's SQLAlchemy `Connection` (`Depends(db_conn)` / `auth_db`), so audit rows and business
changes commit or roll back together. `audit.record` takes a UUID key (-> `audit_log.entity_id`) or a string key such as `crop_cycle_id` (-> `audit_log.entity_ref`, DDL 21 / ADR-0164); the cancel helpers still type their key as UUID.

```python
from app.core import audit, cancel, close_guard, concurrency

reason = cancel.require_reason(body)                       # 400 VALIDATION_FAILED, field_errors[reason]
close_guard.assert_open(conn, farm_id, year_month=work_date)  # 409 CLOSED_PERIOD + reopen guidance
concurrency.assert_unmodified(conn, "cost_log", "cost_log_id", pk, body.expected_updated_at)  # 409 CONCURRENT_UPDATE
before = ...; after = ...
audit.record(conn, "cost_log", pk, "UPDATE", before, after, reason, ctx_user_id, "FARM_OWNER")
cancel.cancel_with_columns(conn, "work_log", "work_log_id", pk, reason=reason, actor_user=uid, actor_role=role)
cancel.deactivate(conn, "work_code", "work_code_id", pk, reason=reason, actor_user=uid)
cancel.cancel_with_status(conn, "sales_log", "sales_id", pk, status_column="status", to_status="CANCELLED",
                          allowed_from=("CONFIRMED",), reason=reason, actor_user=uid)
```

- Order for a correction: permission -> `assert_open` -> `assert_unmodified` (money/approval APIs only, ADR-0059) ->
  change -> `audit.record`. The cancel helpers already audit (`CANCEL`), set `updated_at` when the table has it, and
  return the after-row; a second cancel is `409 INVALID_STATE_TRANSITION`.
- `close_guard`: the caller decides which date picks the month (`work_date`, `sold_at`, `paid_at`; settlement uses the
  linked sale's `sold_at`, ADR-0070/0073) and passes it as `year_month` (str `YYYY-MM`, date or datetime). A reopened
  row (`is_active = FALSE`) does not lock. Do not turn this error into a permission error.
- No physical delete helper exists (ADR-0019). Table/column names are validated as identifiers; never pass user input.
- `audit_log` keeps exactly one of `entity_id` (UUID) / `entity_ref` (text) (CHECK `chk_audit_log_entity_key`); `audit.record` picks the column from the key type. Requires DDL 21 (not yet on the live DB until Gate 5).

## Idempotency-Key (WO-006, ADR-0157 section 1, API spec 0.5.3)

```python
from app.core.idempotency import IdempotentRoute, sweep

router = APIRouter(prefix="/sales-logs", route_class=IdempotentRoute)   # POST/PATCH/PUT here need the header
# worker job idempotency_key_sweep (daily 03:30, WO-007):  with engine.begin() as conn: sweep(conn, clock.now())
```

- Put only the endpoints listed in API spec 0.5.3 (sales, settlement, close, cost allocation, Extended approvals) on a
  router with this route class; other endpoints use a normal router. GET is passed through untouched.
- Order inside the route class: authentication (401) -> header check (400 `VALIDATION_FAILED`, field `Idempotency-Key`,
  1..128 chars) -> reservation -> your endpoint (permission, `close_guard`, `assert_unmodified`, audit run as usual) ->
  response stored or discarded. The endpoint's own `current_user` dependency runs a second time (cheap, by design).
- Same key + same canonical body -> first response replayed (no handler call). Same key + different body, or a duplicate
  while the first is running -> `409 IDEMPOTENCY_CONFLICT`. Scope = user + key + method + path; the normalized (sorted, decoded) query string is folded into `request_hash`, so the same key with another query is `409 IDEMPOTENCY_CONFLICT` (ADR-0163, QA-D-014).
- A replay returns the stored response and does NOT re-check permissions (checked at first run; a revoke within 48 h can still replay: accepted risk, ADR-0163). If recording the result fails or the process dies after the business commit, the row stays "in flight" and the same key gets 409 until `expires_at` (QA-D-015, accepted for MVP): clients retry with a NEW key, so every money/approval endpoint (W3) needs its own business uniqueness / state check so a new-key retry cannot double-process.
- Stored: 2xx and `409 CLOSED_PERIOD` (raise `AppError(CLOSED_PERIOD)` as usual). Everything else (400/403/404/422, other 409,
  5xx, exceptions) is not stored, so the client can fix the request and resend with the same key.
- Records are written on their own short transactions (separate from `db_conn`) so an in-flight row is visible to a
  duplicate. Only JSON responses are stored/replayed. A crash leaves an in-flight row that is invalid once `expires_at`
  (48 h) passes; `sweep` removes it (the one physical-delete table, ADR-0019 exception).
- The app account needs DELETE only on `idempotency_key` (already in `grant_app_user`).

## Permissions: SYS_ADMIN global resources (WO-007b, ADR-0163 section 1)

`permissions.SYS_ADMIN_GLOBAL_PERMISSIONS` (NAV_MENU_MANAGE, OTP_PROVIDER_MANAGE, AUTH_ROLE_GRANT, ACCOUNT_UNLOCK) lets a user
with `app_user.primary_role_code = 'SYS_ADMIN'` (active) pass without any farm membership, only for a call that names no
farm and only if the seed (`role_permission`) really grants SYS_ADMIN the code. Farm-bound codes and farm-scoped calls keep
the membership requirement. Add a code to the set only with a decision (it is farm-independent in the API spec).

## Uploads (WO-007b, ADR-0163 section 3)

`files.process_image`: MPO JPEG is accepted (first frame), more than 50 million declared pixels is 413 before any decode,
JPEG COM comments are dropped together with EXIF/XMP.

## Audit events and the prep-account state check (WO-104b)

- `audit.record_event(conn, "EXTERNAL_ID_VIEW", target_uuid, "VIEW", {ids...}, actor, role)` writes a lookup/event row whose
  `entity_type` is an UPPER-case event name (API spec Core v1.26 section 14, FR-AUTH-14). `audit.record` still takes only
  lower-case table names for CRUD changes. Put ids and flags in the detail, never the looked-up values.
- `state_check.require_operational_account` is the business-state step for the FARM_STARTUP_PREP account type
  (FR-AUTH-06): `require_permission("SALES_CREATE", state_check=require_operational_account)`. **Every W3 endpoint of
  sales, settlement, accounting confirmation (profit confirm) and period close (`close-monthly`, `close-season`,
  reopen) MUST pass it** (403 `PERMISSION_DENIED` while the account is still a prep account; planning, Wiki and
  simulation endpoints must not). Each such WO needs an endpoint-level case for it (TC-FR-AUTH-06-07 wording).

## Masking (WO-105b, ADR-0172 #4)

`core.masking.mask_phone` / `mask_identifier` are the only masking rules (the four earlier copies in otp, invitation, user_role, verification are gone). Abnormal input takes the safe side: phone not exactly 11 digits -> `****`, `None`/empty -> `None`; identifiers are always re-masked (a stray `*` is no proof), short values keep half, resident numbers keep nothing, idempotent.

Verification approve/reject: an unknown id and another account's id are the same 403 (ADR-0172 #2). Only timing can differ (the unknown id skips the permission lookup of the owning account); this is documented, not equalised or tested.

- [WO-201, 2026-11-20] `core/cancel.py` helpers now accept a string key (`PkValue = UUID | str`); string-keyed entities such as `crop_cycle` can use them and are audited through `entity_ref`. The earlier "cannot be used for string-key entities" restriction no longer applies.
