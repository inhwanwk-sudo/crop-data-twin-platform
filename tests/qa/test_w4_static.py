"""W4 static gate (WO-416): checks that need no database and no network.

* Core -> Extended isolation (ADR-0180 section 1, BMD-0018, W4 required check 1). The allow list is written down here and
  everything outside it fails. Findings about the allow list itself are in DEFECTS.md (QA-D-078).
* the four approval routes of the Extended modules use ``IdempotentRoute`` and are in the linter's money/approval list
  (W4 required check 4, API spec Core 0.5.3, ADR-0058)
* the AI integration cannot reach a network by construction: every W4 test double is a ``StubLlmClient``, the real adapter
  is locked behind ``DATA_COLLECTION_OPT_OUT_VERIFIED`` and no secret or model name is in the repository (W4 required check 5,
  ADR-0158, ADR-0103).

No test here claims a TC-ID (supporting evidence, like ``test_w1_gate.py``).
"""
from __future__ import annotations

import ast
import re
import subprocess
from pathlib import Path

import pytest
import route_lint as L

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "backend" / "app"

EXTENDED = frozenset(
    {"growth", "pest", "pest_ai", "disaster", "quality", "quality_change", "storage", "storage_disposal", "sales_lot",
     "data_source_ext", "market_risk"}
)

# Core module file -> the Extended modules it may import, and why. ``approvals/sources.py`` is the shared-file exception of
# W4_ORDER ("WO-406 -> WO-408 -> WO-403: one source function + one _SOURCES line each"); it is NOT one of the two exceptions
# ADR-0180 section 1 names (sales hook, profit/dashboard loss_factors) - reported as QA-D-078.
ALLOWED_CORE_TO_EXTENDED_IMPORTS: dict[str, frozenset[str]] = {
    "modules/approvals/sources.py": frozenset({"pest_ai", "quality_change", "storage_disposal"}),
}

# Extended tables a Core module may read by SQL, and where. harvest: ``committed_quantity`` (stock held in lots is not
# sellable again, FR-HARV-05 / ADR-0055); sales: "does the cycle have a live lot" (FR-SALE-03 routing). Both are read-only
# SELECTs (QA-D-070, accepted); anything else is new coupling.
EXTENDED_TABLES = (
    "growth_observation", "observation_photo", "pest_disease_log", "ai_response_log", "disaster_log", "evidence_photo",
    "quality_test", "quality_test_history", "storage_lot", "inventory_txn", "sales_lot_allocation", "market_risk_log",
)
ALLOWED_CORE_SQL_ON_EXTENDED: dict[str, frozenset[str]] = {
    "modules/harvest/service.py": frozenset({"sales_lot_allocation", "storage_lot", "inventory_txn"}),
    "modules/sales/service.py": frozenset({"storage_lot"}),
}


def _py_files():
    for p in sorted(APP.rglob("*.py")):
        yield p, p.relative_to(APP).as_posix()


def _module_of(rel: str) -> str | None:
    parts = rel.split("/")
    return parts[1] if parts[0] == "modules" and len(parts) > 2 else None


def _imports(path: Path) -> set[str]:
    out: set[str] = set()
    for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        names: list[str] = []
        if isinstance(n, ast.ImportFrom) and n.module:
            names = [n.module] + [f"{n.module}.{a.name}" for a in n.names]
        elif isinstance(n, ast.Import):
            names = [a.name for a in n.names]
        for nm in names:
            m = re.match(r"app\.modules\.(\w+)", nm)
            if m:
                out.add(m.group(1))
    return out


def test_core_code_imports_an_extended_module_only_where_the_allow_list_says():
    found: dict[str, set[str]] = {}
    for p, rel in _py_files():
        if _module_of(rel) in EXTENDED:
            continue
        ext = _imports(p) & EXTENDED
        if ext:
            found[rel] = ext
    assert found == {k: set(v) for k, v in ALLOWED_CORE_TO_EXTENDED_IMPORTS.items()}, found


def test_sales_and_profit_and_dashboard_never_import_an_extended_module_only_hooks_connect_them():
    """ADR-0180 section 1 exceptions 1 and 2 are implemented as HOOKS: sales/lot_hook.py and profit's loss_factors provider.
    The static fact the exception rests on: none of sales, profit, dashboard, harvest imports an Extended module."""
    for mod in ("sales", "profit", "dashboard", "harvest"):
        for p in sorted((APP / "modules" / mod).rglob("*.py")):
            assert not (_imports(p) & EXTENDED), (p.name, _imports(p) & EXTENDED)
    assert "register_lot_mode" in (APP / "modules/sales/lot_hook.py").read_text(encoding="utf-8")
    assert "register_loss_factors_provider" in (APP / "modules/profit/service.py").read_text(encoding="utf-8")


def test_core_sql_touches_extended_tables_only_at_the_two_pinned_read_sites():
    pat = re.compile(r"\b(?:FROM|JOIN|INTO|UPDATE)\s+(" + "|".join(EXTENDED_TABLES) + r")\b", re.IGNORECASE)
    found: dict[str, set[str]] = {}
    for p, rel in _py_files():
        if _module_of(rel) in EXTENDED:
            continue
        text = p.read_text(encoding="utf-8")
        # comments and docstrings are prose, not SQL: parse and look at string constants only
        hits: set[str] = set()
        for n in ast.walk(ast.parse(text)):
            if isinstance(n, ast.Constant) and isinstance(n.value, str):
                hits |= {m.lower() for m in pat.findall(n.value)}
        if hits:
            found[rel] = hits
    assert found == {k: set(v) for k, v in ALLOWED_CORE_SQL_ON_EXTENDED.items()}, found


def test_core_writes_to_no_extended_table_even_at_the_allowed_sites():
    for rel in ALLOWED_CORE_SQL_ON_EXTENDED:
        text = (APP / rel).read_text(encoding="utf-8")
        for n in ast.walk(ast.parse(text)):
            if isinstance(n, ast.Constant) and isinstance(n.value, str):
                assert not re.search(
                    r"\b(?:INSERT\s+INTO|UPDATE|DELETE\s+FROM)\s+(" + "|".join(EXTENDED_TABLES) + r")\b", n.value, re.IGNORECASE
                ), (rel, n.value[:80])


def test_the_approval_list_has_a_single_import_point_for_the_extended_sources():
    """RESULT-WO-406/408: ``approvals/sources.py`` is the only place of the approvals package that imports another module's
    public package (never a submodule, never a non-predecessor)."""
    for p in sorted((APP / "modules" / "approvals").glob("*.py")):
        if p.name == "sources.py":
            continue
        assert not (_imports(p) & (EXTENDED | {"quality_change", "storage_disposal"})), p.name
    src = (APP / "modules/approvals/sources.py").read_text(encoding="utf-8")
    assert not re.search(r"app\.modules\.(pest_ai|quality_change|storage_disposal)\.\w+", src)


# ---- approval routes --------------------------------------------------------------------------------------------------

W4_APPROVAL_ROUTES = (
    ("POST", "/api/v1/quality-grade-changes/{}/approve"), ("POST", "/api/v1/quality-grade-changes/{}/reject"),
    ("POST", "/api/v1/inventory-txns/{}/approve"), ("POST", "/api/v1/inventory-txns/{}/reject"),
)


@pytest.fixture(scope="module")
def routes(offline_settings):
    from app.main import create_app

    return L.iter_routes(create_app(settings=offline_settings))


def test_the_four_w4_approval_routes_are_idempotent_routes_in_the_linter_list(routes):
    from app.core.idempotency import IdempotentRoute

    by_key = {(r.method, r.npath): r for r in routes}
    assert set(W4_APPROVAL_ROUTES) <= set(by_key), sorted(set(W4_APPROVAL_ROUTES) - set(by_key))
    assert set(W4_APPROVAL_ROUTES) <= L.IDEMPOTENT_ROUTES
    for key in W4_APPROVAL_ROUTES:
        assert issubclass(by_key[key].route_class, IdempotentRoute), key
    assert by_key[("POST", "/api/v1/quality-grade-changes/{}/approve")].codes == {"QUALITY_APPROVE"}
    assert by_key[("POST", "/api/v1/inventory-txns/{}/approve")].codes == {"STORAGE_APPROVE"}


def test_every_approval_route_of_the_application_is_a_money_or_approval_route_of_the_linter(routes):
    """A NEW approve/reject route must be added to the linter list on purpose (a silent new approval route fails here)."""
    found = {(r.method, r.npath) for r in routes if re.search(r"/(approve|reject|confirm)$", r.npath)}
    # W1 farm-business verification (SYS_ADMIN) is outside API spec 0.5.3 (no money, no Idempotency-Key): pinned, not new
    pinned = {("POST", "/api/v1/verifications/{}/approve"), ("POST", "/api/v1/verifications/{}/reject")}
    assert found <= L.IDEMPOTENT_ROUTES | pinned, sorted(found - L.IDEMPOTENT_ROUTES - pinned)


def test_approval_gates_demand_an_operational_account_for_the_money_and_approval_routes():
    """Static half of W4 required check 4: the gates of both approval modules pass ``require_operational_account`` for the
    approval permission (the behaviour - 403 for a prep account - is tested against the database in test_w4_gate)."""
    for rel, marker in (("modules/quality_change/gates.py", "state_check=require_operational_account"),
                        ("modules/storage_disposal/gates.py", "require_operational_account if approval else None")):
        assert marker in (APP / rel).read_text(encoding="utf-8"), rel


# ---- AI: no network, no secret, masked body ----------------------------------------------------------------------------

def test_the_real_llm_adapter_is_locked_until_the_opt_out_is_verified():
    from app.integrations.llm import DATA_COLLECTION_OPT_OUT_VERIFIED

    assert DATA_COLLECTION_OPT_OUT_VERIFIED is False


def test_no_model_name_and_no_api_key_value_is_in_the_repository_text():
    """W4 required check 5: ``OPENROUTER_API_KEY`` / model names appear only as variable NAMES. A key-looking value
    (``sk-or-...``) or an ``AI_ADVICE_MODEL=<value>`` assignment anywhere in tracked source/doc text is a finding."""
    out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout.decode("utf-8").split("\0")
    bad: list[str] = []
    key_like = re.compile(r"sk-or-[A-Za-z0-9_-]{10,}")
    assign = re.compile(r"^[ \t]*(AI_ADVICE_MODEL|AI_ADVICE_FALLBACK_MODEL|OPENROUTER_API_KEY)\s*=[ \t]*\S+", re.MULTILINE)
    for rel in out:
        if not rel or not rel.endswith((".py", ".md", ".ts", ".vue", ".example", ".yml", ".yaml", ".toml", ".csv", ".txt", ".sql")):
            continue
        p = ROOT / rel
        if not p.is_file() or p.stat().st_size > 2_000_000:
            continue
        text = p.read_text(encoding="utf-8", errors="ignore")
        if key_like.search(text):
            bad.append(f"{rel}: key-like value")
        for m in assign.finditer(text):
            bad.append(f"{rel}: {m.group(0).strip()[:40]}")
    assert not bad, bad


def test_no_extended_module_opens_a_network_connection_by_itself():
    """Only ``integrations/llm/openrouter.py`` (locked) and the other ``integrations`` adapters may open a connection. The
    Extended modules - above all ``data_source_ext`` and ``market_risk`` - take external data by MANUAL entry only: no HTTP
    client, no socket, no scheduler hook (ADR-0002, FR-DATASRC-02, FR-RISK-03: no auto-sync of market prices in the MVP)."""
    forbidden = {"httpx", "requests", "urllib", "urllib.request", "socket", "aiohttp", "http.client", "apscheduler",
                 "feedparser", "ftplib", "smtplib"}
    for mod in sorted(EXTENDED | {"data_source"}):
        for p in sorted((APP / "modules" / mod).rglob("*.py")):
            names = _all_import_names(p)
            assert not names & forbidden, (p.relative_to(APP).as_posix(), names & forbidden)
            assert "schedule" not in names and "app.worker" not in names, p.name


def _all_import_names(path: Path) -> set[str]:
    out: set[str] = set()
    for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(n, ast.Import):
            out |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module:
            out.add(n.module)
    return out
