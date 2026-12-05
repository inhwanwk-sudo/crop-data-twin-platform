#!/usr/bin/env python3
"""Release gate for the NFR cases (ADR-0155: NFR cases are the release gate; test strategy section 10 "release").

Reads the case catalog and the JUnit reports exactly like ``trace_check.py`` and exits 1 unless EVERY NFR case
(``TC-NFR-*`` in docs/traceability/test_cases.csv) is present and passing. A missing or skipped case is a failure.
No threshold is invented here: the pass/fail of each case is whatever its own test reports.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trace_check as tc


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except AttributeError:
            pass
    _by_req, all_ids = tc.load_catalog()
    nfr = sorted(i for i in all_ids if i.startswith("TC-NFR-"))
    results = tc.scan_junit_results()
    bad = [(i, results.get(i, "missing")) for i in nfr if results.get(i) != "pass"]
    print(f"[nfr_gate] NFR cases={len(nfr)} passing={len(nfr) - len(bad)} not passing={len(bad)}")
    for i, st in bad:
        print(f"  - {i}: {st}")
    return 1 if bad or not nfr else 0


if __name__ == "__main__":
    raise SystemExit(main())
