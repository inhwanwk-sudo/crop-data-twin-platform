"""Writes reports/w5_route_inventory.json (WO-501 step 2): every mutating route of the live application, the DELETE routes,
and every correction-like route classified as catalogued / swept outside the catalogue / not swept (with the reason) /
corrections without a reason. Not a test: ``python tests/qa/w5_route_inventory.py``. No database, no network."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT / "backend", ROOT / "tests" / "qa", ROOT / "tests" / "backend", ROOT / "tests" / "backend" / "integration" / "xcut_audit"):
    sys.path.insert(0, str(p))

import route_lint as L
from app.core.config import Settings
from app.main import create_app
from targets import TARGETS
from targets_extra import EXTRA, NO_REASON_CORRECTIONS

ACTION_SEGMENTS = {"cancel", "end", "revoke", "reject", "deactivate", "reassign", "transitions", "resolve-conflict", "reopen",
                   "reopen-requests"}


def main() -> None:
    from test_acceptance import NOT_SWEPT

    app = create_app(Settings(database_url="postgresql://nobody@127.0.0.1:1/none", jwt_secret_key="x" * 40))
    routes = L.iter_routes(app)
    mutating = [r for r in routes if r.method in L.WRITE_METHODS]
    cat = {(t.method, L.norm("/api/v1" + t.tpl)): t for t in TARGETS}
    ext = {(t.method, L.norm("/api/v1" + t.tpl)): t for t in EXTRA}
    nor = {(m, L.norm("/api/v1" + tpl)) for m, tpl, *_ in NO_REASON_CORRECTIONS}
    out = {"mutating_routes": len(mutating), "delete_routes": [], "correction_like": []}
    for r in mutating:
        if r.method == "DELETE":
            out["delete_routes"].append({"method": r.method, "path": r.path, "allowed": (r.method, r.npath) in L.DELETE_ALLOWED,
                                         "reason": L.DELETE_ALLOWED.get((r.method, r.npath))})
        last = r.npath.rsplit("/", 1)[-1]
        if r.method in ("PATCH", "PUT") or (r.method == "POST" and last in ACTION_SEGMENTS):
            k = (r.method, r.npath)
            if k in cat:
                cls, note = "catalogue (23)", f"TC-FR-AUTH-25 n={cat[k].n}"
            elif k in ext:
                cls, note = "swept outside the catalogue", f"extra n={ext[k].n}"
            elif k in nor:
                cls, note = "no reason in the spec row (QA-D-090)", "strict xfail"
            elif k in NOT_SWEPT:
                cls, note = "not swept", NOT_SWEPT[k]
            else:
                cls, note = "UNCLASSIFIED", ""
            out["correction_like"].append({"method": r.method, "path": r.path, "permission": sorted(r.codes), "class": cls,
                                           "note": note, "idempotency_key_required": k in L.IDEMPOTENT_ROUTES})
    counts: dict[str, int] = {}
    for c in out["correction_like"]:
        counts[c["class"]] = counts.get(c["class"], 0) + 1
    out["correction_like_counts"] = counts
    dest = ROOT / "reports" / "w5_route_inventory.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(dest, out["mutating_routes"], counts)


if __name__ == "__main__":
    main()
