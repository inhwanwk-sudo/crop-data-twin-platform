"""Route linter and seed/document readers shared by the QA gate tests (WO-019).

Pure functions over (a) the registered FastAPI routes and (b) the DDL 18 seed text. No database, no network.
Rules (each cites its source):
  R1  no DELETE route on business records (ADR-0019, ADR-0057, FR-AUTH-05). Allowed exceptions are listed in
      ``DELETE_ALLOWED`` with the reason. The worker's ``idempotency_key`` sweep is a DB operation of a scheduled job,
      not a route, so it never appears here (ADR-0157; documented in RESULT-WO-019).
  R2  every permission code a route declares through ``require_permission`` has the ``{DOMAIN}_{ACTION}`` shape
      (ADR-0040), exists in the DDL 18 ``permission`` seed and matches that row's domain/action (documented
      exceptions in ``NAMING_EXCEPTIONS``).
  R3  every route either declares a permission or is on the explicit ``NO_PERMISSION_ROUTES`` list with a reason, so a
      new unguarded route fails the build instead of passing silently (NFR-20).
  R4  money/approval routes of API spec Core v1.26 section 0.5.3 (``IDEMPOTENT_ROUTES``) must use ``IdempotentRoute``
      (ADR-0058, ADR-0157). A spec route that is not registered yet is not an error.
"""
from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fastapi import FastAPI

ROOT = Path(__file__).resolve().parents[2]
DDL18 = ROOT / "database" / "ddl" / "018_seed_adr0156_master_data.sql"

PERMISSION_SHAPE = re.compile(r"^[A-Z0-9]+(_[A-Z0-9]+)+$")
WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})

# method, normalized path -> reason. A device may release its own push subscription: not a business record
# (API spec Core v1.26 section 15, ADR-0086). WO-216: only the per-id path exists (WO-211); the id-less
# ``DELETE /me/push-subscriptions`` was withdrawn by API spec v1.17 and is no longer allowed (a smaller allow list).
# The route must only set ``is_active = false`` - the DB guard TC-DB-06 pins that (tests/backend/db).
DELETE_ALLOWED: dict[tuple[str, str], str] = {
    ("DELETE", "/api/v1/me/push-subscriptions/{}"): "own push subscription, is_active=false only (ADR-0086, ADR-0019)",
}

# Codes whose naming does not follow code == {domain_code}_{action_code} in the DDL 18 seed. Computed by the
# test and compared with this list so a NEW exception fails the build (PD-07 family; reported in RESULT-WO-019).
NAMING_EXCEPTIONS: dict[str, str] = {
    "AUTH_ROLE_GRANT": "seed domain_code='AUTH_ROLE_GRANT', action_code='MANAGE' (code itself is the domain)",
}

# Routes that declare no permission on purpose. method, normalized path -> reason.
NO_PERMISSION_ROUTES: dict[tuple[str, str], str] = {
    ("GET", "/api/v1/health"): "liveness probe, no data",
    ("POST", "/api/v1/auth/login"): "unauthenticated by nature (ADR-0081)",
    ("POST", "/api/v1/auth/refresh"): "refresh token is the credential (ADR-0081)",
    ("POST", "/api/v1/auth/logout"): "own session only (ADR-0081)",
    ("GET", "/api/v1/auth/me"): "own identity only (ADR-0162)",
    ("GET", "/api/v1/nav-menu-items"): "every logged-in user reads the menu tree (API spec 14.2, FR-MENU-01)",
    ("GET", "/api/v1/files/{}"): "permission is that of the owning record, checked in the service (ADR-0157)",
    # --- W1 (WO-116): public sign-up flow (API spec Core 14, Permission "(비로그인)"; also listed in PUBLIC_ROUTES) ---
    ("POST", "/api/v1/auth/signup"): "public sign-up (FR-AUTH-26, spec 14 '(비로그인)')",
    ("POST", "/api/v1/auth/otp/send"): "public phone OTP issue (FR-AUTH-27, spec 14 '(비로그인)'; limits are per number)",
    ("POST", "/api/v1/auth/otp/verify"): "public phone OTP confirmation (FR-AUTH-27, spec 14 '(비로그인)')",
    ("GET", "/api/v1/auth/otp-provider-notice"): "public consignment notice shown before sign-up (FR-AUTH-27)",
    # --- W1: own-credential / own-invitation routes: the caller is the subject, no Permission code (ADR-0165, ADR-0071) ---
    ("POST", "/api/v1/auth/password/change"): "own password only; Bearer token + current password (ADR-0165 #2)",
    ("POST", "/api/v1/invitations/{}/accept"): "invited person only: verified phone == invited number, in service (ADR-0071 #6)",
    ("POST", "/api/v1/invitations/{}/decline"): "invited person only: verified phone == invited number, in service (ADR-0071 #6)",
    # --- W1: guarded INLINE (service-layer ``authorize``/role check), so the linter cannot see a code. The permission
    #     matrix test ``test_inline_guarded_routes_deny_everyone_else`` covers both (QA-D-021). ---
    ("POST", "/api/v1/users/{}/password-reset"): "inline: ACCOUNT_PASSWORD_RESET via authorize() or platform SYS_ADMIN (FR-AUTH-28)",
    ("GET", "/api/v1/users"): "inline: active primary_role_code=SYS_ADMIN only (FR-AUTH-29, PD-31)",
    # --- W2 (WO-216): the caller's OWN notifications and push devices; the SQL filters on the caller's user id, a foreign
    #     or unknown id is the same 404 (API spec Core v1.26 section 15 "본인 것만", ADR-0086, WO-211 RESULT section 6).
    #     ``GET /work-plans/overdue`` declares WORK_PLAN_VIEW and needs no entry. The ownership claim is tested by
    #     ``test_w2_gate.py::test_me_routes_only_ever_touch_the_callers_own_rows`` instead of being taken on trust. ---
    ("GET", "/api/v1/me/notifications"): "own inbox: WHERE recipient_user_id = caller (API spec 15, FR-PLAN-06)",
    ("PATCH", "/api/v1/me/notifications/{}/read"): "own row only, foreign id = 404 (API spec 15, FR-PLAN-06)",
    ("GET", "/api/v1/me/push-config"): "public VAPID key only, never the private key (ADR-0086 #1)",
    ("GET", "/api/v1/me/push-subscriptions"): "own devices: WHERE user_id = caller (ADR-0086)",
    ("POST", "/api/v1/me/push-subscriptions"): "registers a device for the caller (ADR-0086)",
    ("DELETE", "/api/v1/me/push-subscriptions/{}"): "own device only, is_active=false, foreign id = 404 (ADR-0086, ADR-0019)",
}

# Routes that must answer a call WITHOUT a token with something other than 401 (they are public by design). The
# unauthenticated-write test skips them and a second test pins that they really are public (and nothing else is).
PUBLIC_ROUTES: frozenset[tuple[str, str]] = frozenset(
    {
        ("GET", "/api/v1/health"),
        ("POST", "/api/v1/auth/login"),
        ("POST", "/api/v1/auth/refresh"),
        ("POST", "/api/v1/auth/logout"),
        ("POST", "/api/v1/auth/signup"),
        ("POST", "/api/v1/auth/otp/send"),
        ("POST", "/api/v1/auth/otp/verify"),
        ("GET", "/api/v1/auth/otp-provider-notice"),
    }
)

# DDL 23 (ADR-0167) adds exactly this row on top of the DDL 18 seed (role_permission 189 -> 190). The permission matrix
# expectation is "DDL 18 seed + this supplement"; a different difference fails the build.
SEED_SUPPLEMENT: frozenset[tuple[str, str]] = frozenset({("FIELD_WORKER", "CODE_MASTER_VIEW")})

# API spec Core v1.26 section 0.5.3 money/approval endpoints (Idempotency-Key required).
IDEMPOTENT_ROUTES: frozenset[tuple[str, str]] = frozenset(
    {
        ("POST", "/api/v1/sales-logs"),
        ("POST", "/api/v1/sales-logs/{}/confirm"),
        ("POST", "/api/v1/sales-logs/{}/cancel"),
        ("PATCH", "/api/v1/sales-logs/{}"),
        ("POST", "/api/v1/sales-logs/{}/settlement"),
        ("POST", "/api/v1/settlements/{}/payments"),
        ("POST", "/api/v1/settlements/{}/cancel"),
        ("PATCH", "/api/v1/payments/{}"),
        ("POST", "/api/v1/farm-businesses/{}/close-monthly"),
        ("POST", "/api/v1/crop-cycles/{}/close-season"),
        ("POST", "/api/v1/close-periods/{}/reopen-requests"),
        ("POST", "/api/v1/close-periods/{}/reopen"),
        ("POST", "/api/v1/cost-logs/allocations"),
        ("PUT", "/api/v1/cost-logs/allocations/{}"),
        # W3 (WO-316): money endpoints added by the coordinator's decision (RESULT-WO-301/302: cost rows, allocation cancel,
        # subsidy). They are not in the 0.5.3 table text but move money, so the same rule applies (ADR-0058).
        ("POST", "/api/v1/cost-logs"),
        ("PATCH", "/api/v1/cost-logs/{}"),
        ("POST", "/api/v1/cost-logs/{}/cancel"),
        ("POST", "/api/v1/cost-logs/allocations/{}/cancel"),
        ("POST", "/api/v1/cost-logs/subsidies"),
        # W4 (WO-416): the four approval routes of the Extended modules (RESULT-WO-406 / RESULT-WO-408; W4 required check 4)
        ("POST", "/api/v1/quality-grade-changes/{}/approve"),
        ("POST", "/api/v1/quality-grade-changes/{}/reject"),
        ("POST", "/api/v1/inventory-txns/{}/approve"),
        ("POST", "/api/v1/inventory-txns/{}/reject"),
    }
)


def norm(path: str) -> str:
    """Normalize path parameter names: ``/x/{item_id}`` -> ``/x/{}``."""
    return re.sub(r"\{[^}]+\}", "{}", path)


@dataclass(frozen=True)
class RouteInfo:
    method: str
    path: str  # as registered
    npath: str  # normalized
    codes: frozenset[str]
    route_class: type
    has_body_or_write: bool


def _walk_codes(dependant: Any) -> set[str]:
    out: set[str] = set()
    for dep in getattr(dependant, "dependencies", []):
        code = getattr(dep.call, "permission_code", None)
        if code:
            out.add(code)
        out |= _walk_codes(dep)
    return out


def iter_routes(app: FastAPI) -> list[RouteInfo]:
    """Every registered API route (framework docs routes excluded), one entry per HTTP method."""
    out: list[RouteInfo] = []
    for route in app.routes:
        flatten = getattr(route, "effective_route_contexts", None)
        items: Iterable[Any] = list(flatten()) if callable(flatten) else [route]
        for item in items:
            methods = getattr(item, "methods", None)
            path = getattr(item, "path", "")
            if not methods or not path.startswith("/api/"):
                continue
            original = getattr(item, "original_route", item)
            dependant = getattr(item, "dependant", None)
            codes = frozenset(_walk_codes(dependant)) if dependant is not None else frozenset()
            for m in sorted(methods):
                if m in ("HEAD", "OPTIONS"):
                    continue
                out.append(RouteInfo(m, path, norm(path), codes, type(original), m in WRITE_METHODS))
    return out


# ---- seed (DDL 18) --------------------------------------------------------------------------------------------

_PERM_ROW = re.compile(r"\(\s*'([A-Z0-9_]+)'\s*,\s*'([A-Z0-9_]+)'\s*,\s*'([A-Z0-9_]+)'\s*,")
_PAIR_ROW = re.compile(r"\(\s*'([A-Z_]+)'\s*,\s*'([A-Z0-9_]+)'\s*\)")


def read_seed(ddl_path: Path = DDL18) -> dict[str, Any]:
    """Parse DDL 18: permission rows, role_permission pairs (role, code), role_data_scope pairs."""
    text = ddl_path.read_text(encoding="utf-8")
    perm_block = text[text.index("INSERT INTO permission ("):text.index("-- [6] role_permission")]
    permissions = {c: (d, a) for c, d, a in _PERM_ROW.findall(perm_block)}
    rp_block = text[text.index("-- [6] role_permission"):text.index("-- [7] role_data_scope")]
    role_perm = {(r, c) for r, c in _PAIR_ROW.findall(rp_block)}
    scope_block = text[text.index("-- [7] role_data_scope"):]
    scope_block = scope_block[: scope_block.index(";")]
    scopes = {(r, s) for r, s in _PAIR_ROW.findall(scope_block)}
    return {"permissions": permissions, "role_permission": role_perm, "role_data_scope": scopes}


# ---- rules ----------------------------------------------------------------------------------------------------

def lint(routes: list[RouteInfo], seed: dict[str, Any]) -> list[str]:
    """Return rule violations (empty list = clean). Message prefix is the rule id."""
    from app.core.idempotency import IdempotentRoute

    permissions: dict[str, tuple[str, str]] = seed["permissions"]
    problems: list[str] = []
    for r in routes:
        key = (r.method, r.npath)
        if r.method == "DELETE" and key not in DELETE_ALLOWED:
            problems.append(f"R1 DELETE route on a business path: {r.method} {r.path}")
        for code in sorted(r.codes):
            if not PERMISSION_SHAPE.fullmatch(code):
                problems.append(f"R2 bad permission code shape {code!r}: {r.method} {r.path}")
            elif code not in permissions:
                problems.append(f"R2 permission code {code!r} not in the DDL 18 seed: {r.method} {r.path}")
            else:
                domain, action = permissions[code]
                if code != f"{domain}_{action}" and code not in NAMING_EXCEPTIONS:
                    problems.append(f"R2 {code!r} is not {domain}_{action} and is not a documented exception")
        if not r.codes and key not in NO_PERMISSION_ROUTES:
            problems.append(f"R3 route declares no permission and is not on the allow list: {r.method} {r.path}")
        if key in IDEMPOTENT_ROUTES and not issubclass(r.route_class, IdempotentRoute):
            problems.append(f"R4 money/approval route without IdempotentRoute: {r.method} {r.path}")
    return problems


def seed_naming_exceptions(seed: dict[str, Any]) -> set[str]:
    return {c for c, (d, a) in seed["permissions"].items() if c != f"{d}_{a}"}
