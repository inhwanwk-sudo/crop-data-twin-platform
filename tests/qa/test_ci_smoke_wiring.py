"""Static checks that the PR-stage real-backend smoke stays wired into CI (WO-435, QA-D-097; test strategy section 6)."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"
WRAPPER = ROOT / "scripts" / "ci_real_smoke.sh"
SPEC = ROOT / "tests" / "frontend" / "e2e" / "smoke" / "smoke_w5_chain.real.ts"
DRIVER = ROOT / "tests" / "frontend" / "e2e" / "smoke" / "real_driver.py"


@pytest.fixture(scope="module")
def doc():
    yaml = pytest.importorskip("yaml")
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


def _steps(doc, job):
    return doc["jobs"][job]["steps"]


def test_smoke_real_job_runs_on_pull_requests_with_a_postgres_service(doc):
    job = doc["jobs"]["smoke-real"]
    assert "if" not in job, "the smoke must not be skipped on pull requests"
    assert "postgres" in job["services"]
    assert "postgis" in job["services"]["postgres"]["image"]


def test_smoke_step_calls_the_wrapper_with_the_real_spec_and_is_a_hard_failure(doc):
    smoke = [s for s in _steps(doc, "smoke-real") if "ci_real_smoke.sh" in s.get("run", "")]
    assert len(smoke) == 1
    assert "smoke_w5_chain.real.ts" in smoke[0]["run"]
    for s in _steps(doc, "smoke-real"):
        assert s.get("continue-on-error") is not True, s
        assert "retry" not in str(s.get("name", "")).lower()


def test_smoke_uses_the_bootstrap_step_before_the_smoke_step_and_uploads_junit(doc):
    steps = _steps(doc, "smoke-real")
    runs = [s.get("run", "") for s in steps]
    boot = next(i for i, r in enumerate(runs) if "db_bootstrap.sh" in r)
    smoke = next(i for i, r in enumerate(runs) if "ci_real_smoke.sh" in r)
    assert boot < smoke
    uploads = [s for s in steps if str(s.get("uses", "")).startswith("actions/upload-artifact")]
    assert uploads and uploads[0]["with"]["name"].startswith("junit-"), "trace job downloads junit-* artifacts"
    assert "junit-fe-real-smoke.xml" in uploads[0]["with"]["path"]


def test_trace_job_waits_for_the_smoke_job(doc):
    assert "smoke-real" in doc["jobs"]["trace"]["needs"]


def test_no_step_runs_the_real_only_folder_through_the_mock_config(doc):
    for job in doc["jobs"].values():
        for s in job["steps"]:
            assert not re.search(r"playwright test\b.*\bsmoke\b", s.get("run", "")), s


def test_wrapper_and_driver_contract():
    w = WRAPPER.read_text(encoding="utf-8")
    d = DRIVER.read_text(encoding="utf-8")
    assert "real_driver.py" in w and "real-backend-8000.lock" in d
    assert "set -euo pipefail" in w
    assert SPEC.exists()
    # the wrapper must not carry any credential value or switch off the login IP limit
    assert not re.search(r"(PASSWORD|SECRET)[A-Z_]*=\S{6,}", w)
    assert not re.search(r"x-forwarded|rate[_-]?limit|ip[_-]?(allow|limit|whitelist)", w, re.IGNORECASE)
