"""CI helper scripts (WO-019): test selection for pull requests and the workflow file itself."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import ci_select_tests as sel


def test_module_change_selects_only_its_integration_directory():
    assert sel.select(["backend/app/modules/nav_menu/router.py"]) == ["tests/backend/integration/nav_menu"]


def test_shared_code_change_selects_every_integration_test():
    for p in ("backend/app/core/permissions.py", "database/ddl/019_draft_adr0157_idempotency.sql", ".github/workflows/ci.yml"):
        assert sel.select([p]) == ["tests/backend/integration"], p


def test_module_without_its_own_tests_falls_back_to_all():
    assert sel.select(["backend/app/modules/brand_new/router.py"]) == ["tests/backend/integration"]


def test_docs_only_change_selects_nothing():
    assert sel.select(["docs/orchestration/STATE.md", "frontend/src/app/App.vue"]) == []


def test_changed_test_directory_selects_itself():
    assert sel.select(["tests/backend/integration/auth/test_auth_login.py"]) == ["tests/backend/integration/auth"]


def test_workflow_yaml_is_valid_and_has_no_farm_db_secret():
    yaml = pytest.importorskip("yaml")  # PyYAML is installed in CI and in the project environment
    path = ROOT / ".github" / "workflows" / "ci.yml"
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(doc, dict) and doc.get("jobs")
    triggers = doc.get(True) or doc.get("on")  # YAML 1.1 reads the key `on` as boolean True
    assert {"pull_request", "schedule", "workflow_dispatch"} <= set(triggers)
    text = path.read_text(encoding="utf-8")
    assert "secrets." not in text, "no repository secret may be used: the CI database is a throwaway service container"
    for name, job in doc["jobs"].items():
        assert job.get("runs-on"), name
        assert job.get("steps"), name
