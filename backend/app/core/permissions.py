"""Permission evaluation (WO-004; FR-AUTH-16, FR-AUTH-18, ADR-0031/0040/0041, BMD-0017, NFR-20).

Effective permission is the INTERSECTION, evaluated in this order, of:
1. account scope  - the user has an active membership and an unrevoked role in the requested ``farm_business_id``;
                    failing here is always 403 and nothing after it is evaluated (API spec section 0);
2. role           - the role (of that account) holds the Permission code (``role_permission``);
3. data scope     - the scopes of the *granting* roles (``role_data_scope``) allow the action (READ_ONLY: VIEW only);
                    ASSIGNED_FIELDS narrows rows (``accessible_field_ids`` / ``ensure_field_access``);
4. business state - an optional callable that raises (409 etc.).

Exception (ADR-0163 section 1, QA-D-013): a user whose ``app_user.primary_role_code`` is ``SYS_ADMIN`` reaches the
farm-independent codes in ``SYS_ADMIN_GLOBAL_PERMISSIONS`` without any farm membership (a platform operator belongs to
no farm). Only for a call that names no farm; a farm-scoped call and every farm-bound code keep requiring membership.

Opt-in extension (ADR-0170 #1, WO-112b): ``require_permission(code, platform_admin_read=True)`` on a GET route
lets that same platform SYS_ADMIN read ONE named account without membership (e.g. the role-grant member list).
It needs the code to be in ``SYS_ADMIN_GLOBAL_PERMISSIONS`` and held by SYS_ADMIN in the seed, never applies to a write
verb, and is off everywhere else. Existence of the account is the endpoint's own 404.

Nothing is cached and the token holds no role: every request re-reads membership, roles and scopes from the DB.
Scopes are taken only from roles that grant the permission, so another role of the same user can never lend a scope.
"""
from __future__ import annotations

import re
import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

from fastapi import Depends, FastAPI, Request
from fastapi.routing import APIRoute
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core.errors import PERMISSION_DENIED, VALIDATION_FAILED, AppError, FieldError
from app.modules.auth.deps import AuthUser, auth_db, current_user

PERMISSION_CODE_RE = re.compile(r"^[A-Z0-9]+(_[A-Z0-9]+)+$")  # ADR-0040: {도메인코드}_{동작}
DATA_SCOPES = ("ALL_FARM", "ASSIGNED_FIELDS", "SALES_DATA", "FINANCIAL_DATA", "READ_ONLY")
READ_ACTION = "VIEW"

# Permission codes whose resource is not owned by a farm, so SYS_ADMIN needs no membership (ADR-0163 section 1).
# Basis: the SYS_ADMIN grants of DDL 18 (Permission map v1.12 / role matrix v1.11) and the API spec resources that are
# platform-wide: NAV_MENU_MANAGE (menu tree, section 14.2), OTP_PROVIDER_MANAGE (FR-AUTH-27, platform signup flow),
# AUTH_ROLE_GRANT (GET /role-permissions, /role-data-scopes: the fixed ADR-0041 mapping), ACCOUNT_UNLOCK (SYS_ADMIN
# only, FR-AUTH-28). WO-101 (PD-27, auto-approved recommendation): CODE_MASTER_MANAGE/VIEW (standard codes, crops, work
# codes: platform-wide master data) and DATA_SOURCE_MANAGE/VIEW (external data-source registry) are farm-independent
# too; DDL 18 grants all four to SYS_ADMIN. Everything else SYS_ADMIN holds (CLOSE_PERIOD_REOPEN,
# ACCOUNT_PASSWORD_RESET, ACCOUNT_CREATE) keeps the membership requirement until a decision says otherwise.
SYS_ADMIN_GLOBAL_PERMISSIONS: frozenset[str] = frozenset(
    {
        "NAV_MENU_MANAGE", "OTP_PROVIDER_MANAGE", "AUTH_ROLE_GRANT", "ACCOUNT_UNLOCK",
        "CODE_MASTER_MANAGE", "CODE_MASTER_VIEW", "DATA_SOURCE_MANAGE", "DATA_SOURCE_VIEW",
    }
)
SYS_ADMIN_ROLE = "SYS_ADMIN"

StateCheck = Callable[[Connection, "AuthzContext"], None]

_DENIED = "접근 권한이 없습니다"


def is_valid_permission_code(code: str) -> bool:
    return PERMISSION_CODE_RE.fullmatch(code) is not None


@dataclass(frozen=True)
class RoleGrant:
    """One active role assignment of the user (one farm) and what that role gives for the requested permission."""

    role_code: str
    farm_business_id: uuid.UUID
    grants_permission: bool
    data_scopes: frozenset[str]


@dataclass(frozen=True)
class AuthzContext:
    user_id: uuid.UUID
    permission_code: str
    farm_business_id: uuid.UUID | None  # None: farm-agnostic call (any active membership)
    roles: frozenset[str]  # roles that grant the permission and pass the data-scope step
    data_scopes: frozenset[str]  # scopes of those roles only
    farm_business_ids: frozenset[uuid.UUID]  # farms in which the granting roles are held
    grants: tuple[RoleGrant, ...] = field(default=(), repr=False)  # the granting roles that passed, per farm

    def _grants_by_farm(self) -> dict[uuid.UUID, list[RoleGrant]]:
        by_farm: dict[uuid.UUID, list[RoleGrant]] = {}
        for g in self.grants:
            by_farm.setdefault(g.farm_business_id, []).append(g)
        return by_farm

    @property
    def restricted_farm_ids(self) -> frozenset[uuid.UUID]:
        """Farms where rows are limited to assigned fields (ASSIGNED_FIELDS granted and ALL_FARM not).

        Evaluated PER FARM, so a farm-agnostic call never lets the ALL_FARM role of one farm lift the restriction
        of another (QA-D-005).
        """
        out = set()
        for farm_id, gs in self._grants_by_farm().items():
            scopes = {sc for g in gs for sc in g.data_scopes}
            if "ALL_FARM" not in scopes and "ASSIGNED_FIELDS" in scopes:
                out.add(farm_id)
        return frozenset(out)

    @property
    def assigned_fields_only(self) -> bool:
        """True when rows of at least one involved farm are limited to assigned fields."""
        return bool(self.restricted_farm_ids)

    @property
    def sensitive_roles(self) -> frozenset[str]:
        """Roles to pass to ``filter_sensitive``. Farm-specific call: the granting roles. Farm-agnostic call: the
        most restrictive side, i.e. FIELD_WORKER if any involved farm would hide money fields (FW-only there)."""
        if self.farm_business_id is not None:
            return self.roles
        for gs in self._grants_by_farm().values():
            if {g.role_code for g in gs} <= {"FIELD_WORKER"}:
                return frozenset({"FIELD_WORKER"})
        return self.roles


def _deny() -> AppError:
    return AppError(PERMISSION_DENIED, _DENIED)


# @trace FR-AUTH-12 (effective permission = role and account scope and data scope and state: an intersection)
def evaluate(
    grants: Sequence[RoleGrant],
    *,
    user_id: uuid.UUID,
    permission_code: str,
    action_code: str,
    farm_business_id: uuid.UUID | None,
    state_check: Callable[[], None] | None = None,
) -> AuthzContext:
    """Pure decision on already-loaded facts. Raises ``AppError`` (403, or whatever ``state_check`` raises)."""
    in_scope = [g for g in grants if farm_business_id is None or g.farm_business_id == farm_business_id]
    if not in_scope:  # 1. account scope
        raise _deny()
    granting = [g for g in in_scope if g.grants_permission]  # 2. role
    if not granting:
        raise _deny()
    passing = [  # 3. data scope (READ_ONLY roles may only view)
        g for g in granting if not ("READ_ONLY" in g.data_scopes and action_code != READ_ACTION)
    ]
    if not passing:
        raise _deny()
    ctx = AuthzContext(
        user_id=user_id,
        permission_code=permission_code,
        farm_business_id=farm_business_id,
        roles=frozenset(g.role_code for g in passing),
        data_scopes=frozenset(s for g in passing for s in g.data_scopes),
        farm_business_ids=frozenset(g.farm_business_id for g in passing),
        grants=tuple(passing),
    )
    if state_check is not None:  # 4. business state, last
        state_check()
    return ctx


_GRANT_SQL = text(
    """
    SELECT ur.role_code, ur.farm_business_id,
           EXISTS (SELECT 1 FROM role_permission rp JOIN permission p ON p.permission_id = rp.permission_id
                    WHERE rp.role_code = ur.role_code AND p.permission_code = :code) AS grants_permission,
           COALESCE(ARRAY(SELECT s.data_scope_code FROM role_data_scope s WHERE s.role_code = ur.role_code),
                    ARRAY[]::text[]) AS scopes
      FROM user_farm_role ur
      JOIN user_farm_business ub ON ub.user_id = ur.user_id AND ub.farm_business_id = ur.farm_business_id
                                AND ub.status = 'ACTIVE'
      JOIN farm_business fb ON fb.farm_business_id = ur.farm_business_id AND fb.is_active
     WHERE ur.user_id = :uid AND ur.revoked_at IS NULL
    """
)


def load_grants(conn: Connection, user_id: uuid.UUID, permission_code: str) -> list[RoleGrant]:
    rows = conn.execute(_GRANT_SQL, {"uid": str(user_id), "code": permission_code}).all()
    return [
        RoleGrant(
            r.role_code, uuid.UUID(str(r.farm_business_id)), bool(r.grants_permission), frozenset(r.scopes or ())
        )
        for r in rows
    ]


def permission_action(conn: Connection, permission_code: str) -> str:
    action = conn.execute(
        text("SELECT action_code FROM permission WHERE permission_code = :c"), {"c": permission_code}
    ).scalar()
    if action is None:  # a code that is not in the seed is a programming error: fail closed, never allow
        raise RuntimeError(f"unknown permission code: {permission_code}")
    return str(action)


def authorize(
    conn: Connection,
    user_id: uuid.UUID,
    permission_code: str,
    farm_business_id: uuid.UUID | None,
    *,
    state_check: StateCheck | None = None,
    platform_admin_read: bool = False,
) -> AuthzContext:
    """Load facts from the DB for this request and decide. Usable from services that learn the farm from a row.

    ``platform_admin_read`` (ADR-0170): a membership-less platform SYS_ADMIN may read the named account
    (existence is the endpoint's 404).
    The caller (``require_permission``) passes it only for GET routes that opted in."""
    action = permission_action(conn, permission_code)
    grants = load_grants(conn, user_id, permission_code)
    try:
        ctx = evaluate(
            grants, user_id=user_id, permission_code=permission_code, action_code=action,
            farm_business_id=farm_business_id,
        )
    except AppError as exc:
        ctx_global = _sys_admin_global(
            conn, user_id, permission_code, farm_business_id, farm_scoped_read=platform_admin_read
        )
        if exc.error_code != PERMISSION_DENIED or ctx_global is None:
            raise
        ctx = ctx_global
    if state_check is not None:  # business state last, only after account scope, role and data scope passed
        state_check(conn, ctx)
    return ctx


_SYS_ADMIN_SQL = text(
    """
    SELECT EXISTS (SELECT 1 FROM app_user
                    WHERE app_user_id = :uid AND is_active AND primary_role_code = :role) AS is_sa,
           EXISTS (SELECT 1 FROM role_permission rp JOIN permission p ON p.permission_id = rp.permission_id
                    WHERE rp.role_code = :role AND p.permission_code = :code) AS holds,
           COALESCE(ARRAY(SELECT s.data_scope_code FROM role_data_scope s WHERE s.role_code = :role),
                    ARRAY[]::text[]) AS scopes
    """
)


def _sys_admin_global(
    conn: Connection, user_id: uuid.UUID, permission_code: str, farm_business_id: uuid.UUID | None,
    *, farm_scoped_read: bool = False,
) -> AuthzContext | None:
    """Context of a membership-less SYS_ADMIN for a farm-independent code, else None (caller keeps the 403).

    Requires: farm-agnostic call, code in the explicit set, an active ``primary_role_code = SYS_ADMIN`` user and the
    SYS_ADMIN role actually holding the code in ``role_permission`` (so the seed stays the source). READ_ONLY scopes
    do not apply to SYS_ADMIN (ALL_FARM); they are still honoured if the seed ever gives them.
    """
    if permission_code not in SYS_ADMIN_GLOBAL_PERMISSIONS:
        return None
    if farm_business_id is not None:
        # ADR-0170: only the opted-in read of a named account. Whether it exists is the endpoint's 404 (only a platform
        # SYS_ADMIN gets past this point for an account he does not belong to, so no one else learns anything)
        if not farm_scoped_read:
            return None
    row = conn.execute(_SYS_ADMIN_SQL, {"uid": str(user_id), "role": SYS_ADMIN_ROLE, "code": permission_code}).one()
    if not (row.is_sa and row.holds):
        return None
    scopes = frozenset(row.scopes or ())
    if "READ_ONLY" in scopes and permission_action_is_write(conn, permission_code):
        return None
    return AuthzContext(
        user_id=user_id,
        permission_code=permission_code,
        farm_business_id=farm_business_id,
        roles=frozenset({SYS_ADMIN_ROLE}),
        data_scopes=scopes,
        farm_business_ids=frozenset() if farm_business_id is None else frozenset({farm_business_id}),
        grants=(),
    )


def permission_action_is_write(conn: Connection, permission_code: str) -> bool:
    return permission_action(conn, permission_code) != READ_ACTION


# ---- ASSIGNED_FIELDS --------------------------------------------------------------------------------------------

def accessible_field_ids(conn: Connection, ctx: AuthzContext) -> set[uuid.UUID] | None:
    """Field ids the caller may see, or None when no row restriction applies (ALL_FARM / READ_ONLY ...).

    ASSIGNED_FIELDS: fields of crop cycles with an active ``field_assignment`` (ADR-0108), limited to the farms of
    the granting roles.
    """
    restricted = ctx.restricted_farm_ids
    if not restricted:
        return None
    # restricted farms: assigned fields only; the caller's other (unrestricted) farms: all their fields
    rows = conn.execute(
        text(
            """SELECT DISTINCT f.field_id FROM field f
                WHERE f.cancelled_at IS NULL AND (
                      (f.farm_business_id = ANY(CAST(:open_farms AS uuid[])))
                   OR (f.farm_business_id = ANY(CAST(:restricted AS uuid[])) AND EXISTS (
                         SELECT 1 FROM field_assignment fa JOIN crop_cycle cc ON cc.crop_cycle_id = fa.crop_cycle_id
                          WHERE cc.field_id = f.field_id AND fa.user_id = :u AND fa.revoked_at IS NULL)))"""
        ),
        {
            "u": str(ctx.user_id),
            "open_farms": [str(x) for x in ctx.farm_business_ids - restricted],
            "restricted": [str(x) for x in restricted],
        },
    )
    return {uuid.UUID(str(r[0])) for r in rows}


def ensure_field_access(conn: Connection, ctx: AuthzContext, field_id: uuid.UUID) -> None:
    """403 unless the field belongs to a farm of the caller's granting roles and, for ASSIGNED_FIELDS, is assigned."""
    farm = conn.execute(text("SELECT farm_business_id FROM field WHERE field_id = :f"), {"f": field_id}).scalar()
    if farm is None or uuid.UUID(str(farm)) not in ctx.farm_business_ids:
        raise _deny()
    allowed = accessible_field_ids(conn, ctx)
    if allowed is not None and field_id not in allowed:
        raise _deny()


# ---- separated approval (BMD-0017) -------------------------------------------------------------------------------

# @trace FR-AUTH-03, FR-AUTH-19
def require_distinct_actors(first_actor: uuid.UUID, second_actor: uuid.UUID) -> None:
    """Two-step approvals need two different identities; holding both roles is not enough. 403 when equal."""
    if first_actor == second_actor:
        raise AppError(PERMISSION_DENIED, "같은 사용자가 승인 양쪽을 수행할 수 없습니다")


# ---- FastAPI dependency -------------------------------------------------------------------------------------------

def _uuid_param(request: Request, name: str) -> uuid.UUID | None:
    raw = request.path_params.get(name)
    if raw is None:
        raw = request.query_params.get(name)
    if raw is None or raw == "":
        return None
    try:
        return uuid.UUID(str(raw))
    except ValueError:
        raise AppError(VALIDATION_FAILED, f"{name} must be a UUID") from None


# @trace FR-AUTH-16
def require_permission(
    permission_code: str,
    *,
    farm_param: str = "farm_business_id",
    field_param: str | None = None,
    farm_required: bool = False,
    state_check: StateCheck | None = None,
    platform_admin_read: bool = False,
) -> Callable[..., AuthzContext]:
    """Dependency factory. ``farm_param`` / ``field_param`` name a path or query parameter.

    A ``field_param`` value fixes the farm: roles and data scopes are computed for THE FIELD'S FARM (a farm given
    in ``farm_param`` as well must be the same, else 403), then the field itself is checked (ASSIGNED_FIELDS).
    ``farm_required=True`` rejects (400) a call that names neither a farm nor a field; without it, a call with
    no farm is farm-agnostic and evaluated per farm with the most restrictive side (``AuthzContext``). Use
    ``farm_required=True`` for every endpoint that returns farm money or rows. The decision is made per request
    from the DB; the token only identifies the user. ``platform_admin_read=True`` (GET routes only) is the ADR-0170
    read shortcut of a platform SYS_ADMIN for one named account (see the module docstring).
    """
    if not is_valid_permission_code(permission_code):
        raise ValueError(f"invalid permission code: {permission_code}")

    def dependency(
        request: Request,
        user: AuthUser = Depends(current_user),
        conn: Connection = Depends(auth_db),
    ) -> AuthzContext:
        farm = _uuid_param(request, farm_param)
        field_id = _uuid_param(request, field_param) if field_param is not None else None
        if field_id is not None:
            raw = conn.execute(text("SELECT farm_business_id FROM field WHERE field_id = :f"), {"f": field_id}).scalar()
            if raw is None:
                raise _deny()
            field_farm = uuid.UUID(str(raw))
            if farm is not None and farm != field_farm:
                raise _deny()
            farm = field_farm
        if farm is None and farm_required:
            raise AppError(
                VALIDATION_FAILED,
                f"{farm_param} is required",
                field_errors=[FieldError(farm_param, "required", "영농경영계정(farm_business_id)이 필요합니다")],
            )
        ctx = authorize(
            conn, user.app_user_id, permission_code, farm, state_check=state_check,
            platform_admin_read=platform_admin_read and request.method == "GET",
        )
        if field_id is not None:
            ensure_field_access(conn, ctx, field_id)
        return ctx

    dependency.permission_code = permission_code  # type: ignore[attr-defined]
    return dependency


def collect_route_permissions(app: FastAPI) -> dict[str, set[str]]:
    """Permission codes declared via ``require_permission`` per route path (used by the naming cross-check)."""
    found: dict[str, set[str]] = {}

    def walk(dependant: object) -> set[str]:
        codes: set[str] = set()
        for dep in getattr(dependant, "dependencies", []):
            code = getattr(dep.call, "permission_code", None)
            if code:
                codes.add(code)
            codes |= walk(dep)
        return codes

    # FastAPI >= 0.139 keeps included routers lazily; ``effective_route_contexts`` flattens them (path + dependant).
    for route in app.routes:
        flatten = getattr(route, "effective_route_contexts", None)
        items: list[Any] = list(flatten()) if callable(flatten) else [route]
        for item in items:
            if isinstance(item, APIRoute) or hasattr(item, "dependant"):
                found.setdefault(item.path, set()).update(walk(item.dependant))
    return {p: c for p, c in found.items() if c}
