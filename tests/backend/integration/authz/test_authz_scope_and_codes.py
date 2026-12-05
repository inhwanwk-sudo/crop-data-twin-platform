"""ASSIGNED_FIELDS scope and Permission code naming (WO-004; FR-AUTH-16, FR-AUTH-18)."""
from __future__ import annotations

import json
import re
from pathlib import Path

from authz_tcmark import login, tc

ROOT = Path(__file__).resolve().parents[4]
DESIGN = ROOT / "docs" / "design"
MATRIX = DESIGN / "tools" / "out" / "matrix_v110.json"
CODE_RE = re.compile(r"^[A-Z0-9]+(_[A-Z0-9]+)+$")
ROLE_CODES = {
    "FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN",
}


# @trace FR-AUTH-18
@tc("TC-FR-AUTH-18-06-IT")
def test_assigned_fields_scope_shows_only_assigned_fields(tc, client, member, farm, farm_b, rf, admin):
    from factories.memberships import assign_field, create_field_with_cycle

    f1, c1 = create_field_with_cycle(rf, farm)
    f2, _c2 = create_field_with_cycle(rf, farm)
    f3, c3 = create_field_with_cycle(rf, farm)
    other_farm_field, _ = create_field_with_cycle(rf, farm_b)
    worker = member("FIELD_WORKER", farm)
    assign_field(admin, worker, c1["crop_cycle_id"])
    assign_field(admin, worker, c3["crop_cycle_id"], revoked=True)  # released assignment does not count
    h = login(client, worker)

    listed = client.get(f"/api/v1/_test/farms/{farm}/fields", headers=h).json()["field_ids"]
    assert listed == [str(f1["field_id"])]  # unassigned fields excluded from the list
    assert client.get(f"/api/v1/_test/farms/{farm}/fields/{f1['field_id']}", headers=h).status_code == 200
    for fid in (f2["field_id"], f3["field_id"]):
        r = client.get(f"/api/v1/_test/farms/{farm}/fields/{fid}", headers=h)
        assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    # a field of another farm is never reachable through this farm
    r = client.get(f"/api/v1/_test/farms/{farm}/fields/{other_farm_field['field_id']}", headers=h)
    assert r.status_code in (403, 404)

    # ALL_FARM roles are not restricted by assignments; CONSULTANT (READ_ONLY) sees the farm's fields too
    for role in ("FARM_OWNER", "FARM_MANAGER", "CONSULTANT"):
        hh = login(client, member(role, farm))
        ids = set(client.get(f"/api/v1/_test/farms/{farm}/fields", headers=hh).json()["field_ids"])
        assert ids == {str(f1["field_id"]), str(f2["field_id"]), str(f3["field_id"])}
        assert client.get(f"/api/v1/_test/farms/{farm}/fields/{f2['field_id']}", headers=hh).status_code == 200


# @trace FR-AUTH-16
@tc("TC-FR-AUTH-16-04-IT")
def test_permission_codes_follow_naming_regex_and_split_into_domain_action(tc, rows):
    perms = rows("SELECT permission_code, domain_code, action_code FROM permission")
    assert perms
    bad = [p["permission_code"] for p in perms if not CODE_RE.match(p["permission_code"])]
    assert bad == []
    # {도메인코드}_{동작}: the stored code is domain_code + "_" + action_code. The corrected case (PD-07) names
    # exactly one explicit exception: AUTH_ROLE_GRANT (domain_code=AUTH_ROLE_GRANT, action_code=MANAGE).
    mismatched = {p["permission_code"] for p in perms if p["permission_code"] != f"{p['domain_code']}_{p['action_code']}"}
    assert mismatched == {"AUTH_ROLE_GRANT"}, f"exception set must be exactly AUTH_ROLE_GRANT: {sorted(mismatched)}"
    (row,) = [p for p in perms if p["permission_code"] == "AUTH_ROLE_GRANT"]
    assert (row["domain_code"], row["action_code"]) == ("AUTH_ROLE_GRANT", "MANAGE")


# @trace FR-AUTH-16
@tc("TC-FR-AUTH-16-04-IT")
def test_permission_list_has_seventy_one_codes_corrected_case_text(tc, rows):
    """Corrected case text (PD-07): 'Permission매핑표 v1.12 (71개, 시드 permission 71행)와 일치'."""
    assert rows("SELECT count(*) AS n FROM permission")[0]["n"] == 71


# @trace FR-AUTH-16
@tc("TC-FR-AUTH-16-04-IT")
def test_permission_list_equals_v111_matrix_extract(tc, rows):
    matrix = json.loads(MATRIX.read_text(encoding="utf-8"))
    codes = {c[0] for c in matrix["codes"]}
    seed = {r["permission_code"] for r in rows("SELECT permission_code FROM permission")}
    assert seed == codes  # v1.11 matrix extract in the tools folder already lists 71 (incl. OTP_PROVIDER_MANAGE)


def _spec_permission_tokens(path: Path) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not re.match(r"\|\s*(GET|POST|PATCH|PUT|DELETE)(\s|,|\|)", line):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 4:
            continue
        for t in re.findall(r"\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+\b", cells[3]):
            out.setdefault(t, []).append(cells[1])
    return out


# @trace FR-AUTH-16
@tc("TC-FR-AUTH-16-01-IT")
def test_every_permission_in_api_spec_tables_follows_the_rule_and_exists(tc, rows):
    seed = {r["permission_code"] for r in rows("SELECT permission_code FROM permission")}
    spec_files = sorted(DESIGN.glob("영농경영플랫폼_API명세_MVP-Core_v1.26.md")) + sorted(
        DESIGN.glob("영농경영플랫폼_API명세_MVP-Extended_v1.10.md")
    )
    assert len(spec_files) == 2
    seen: set[str] = set()
    for f in spec_files:
        for token in _spec_permission_tokens(f):
            if token in ROLE_CODES:  # the column names a role in a few rows, not a Permission code
                continue
            seen.add(token)
            assert CODE_RE.match(token), token
    assert len(seen) >= 50
    assert seen <= seed, f"spec Permission codes missing from the seed: {sorted(seen - seed)}"


# @trace FR-AUTH-16
@tc("TC-FR-AUTH-16-01-IT")
def test_every_permission_declared_on_a_route_follows_the_rule_and_exists(tc, app, rows):
    from app.core.permissions import collect_route_permissions

    seed = {r["permission_code"] for r in rows("SELECT permission_code FROM permission")}
    declared = collect_route_permissions(app)
    assert "/api/v1/role-permissions" in declared and "/api/v1/role-data-scopes" in declared
    for path, codes in declared.items():
        for code in codes:
            assert CODE_RE.match(code) and code in seed, (path, code)
