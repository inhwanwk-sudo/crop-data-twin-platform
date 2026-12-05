#!/usr/bin/env python3
"""Select the integration-test paths for a pull request (test strategy section 10: "UT all + IT of changed FRs").

Input: the changed file paths (``git diff --name-only <base>...HEAD``, one per line on stdin or as arguments).
Output: space-separated pytest paths on stdout.

Mapping (conservative: when unsure, run everything):
  backend/app/modules/<name>/...      -> tests/backend/integration/<name>   (if that directory exists)
  backend/app/core/**, backend/app/db/**, backend/app/main.py, database/ddl/**, tests/backend/conftest.py,
  tests/backend/factories/**, backend/requirements*, scripts/ci_select_tests.py, .github/** -> tests/backend/integration (all)
  tests/backend/integration/<name>/** -> that directory
Unit tests (tests/backend/unit, tests/qa) always run in a separate step, so they are not listed here.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IT = "tests/backend/integration"
RUN_ALL_PREFIXES = (
    "backend/app/core/", "backend/app/db/", "backend/app/main.py", "database/ddl/", "tests/backend/factories/",
    "tests/backend/conftest.py", "backend/requirements", "backend/pyproject.toml", "scripts/ci_select_tests.py",
    ".github/",
)


def select(changed: list[str], root: Path = ROOT) -> list[str]:
    chosen: set[str] = set()
    for raw in changed:
        p = raw.strip().replace("\\", "/")
        if not p:
            continue
        if p.startswith(RUN_ALL_PREFIXES):
            return [IT]
        parts = p.split("/")
        if p.startswith("backend/app/modules/") and len(parts) >= 4:
            d = f"{IT}/{parts[3]}"
            chosen.add(d if (root / d).is_dir() else IT)
        elif p.startswith(IT + "/") and len(parts) >= 5:
            chosen.add("/".join(parts[:4]))
    if any(c == IT for c in chosen):
        return [IT]
    return sorted(chosen)


def main(argv: list[str]) -> int:
    changed = argv or sys.stdin.read().splitlines()
    print(" ".join(select(changed)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
