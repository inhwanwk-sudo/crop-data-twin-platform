"""DB test session guard: farm_db public must be identical at session start and end (WO-001)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

REPORTS = Path(__file__).resolve().parents[3] / "reports"


@pytest.fixture(scope="session", autouse=True)
def public_unchanged():
    from app.db.snapshot import public_snapshot

    before = public_snapshot()
    yield before
    after = public_snapshot()
    REPORTS.mkdir(exist_ok=True)
    # counts only (table name -> row count); no row content is ever read
    (REPORTS / "public_snapshot.json").write_text(
        json.dumps({"start": before, "end": after, "equal": before == after}, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    assert before == after, "farm_db public changed during the test session (STOP and report)"
