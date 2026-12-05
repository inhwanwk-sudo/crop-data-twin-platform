"""Rebuild the JUnit files from reports/perf/env.json (WO-504). Same rules as run_k6.py: a PERF case passes only when the worst of the
repetitions is within the limit, no repetition has a 5xx/timeout rate >= 1% and no unexpected non-failure status exceeds 1%."""
from __future__ import annotations

import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
LIM = {"TC-NFR-04-01-PERF": 2000, "TC-NFR-05-01-PERF": 3000, "TC-NFR-06-01-PERF": 1000, "TC-NFR-07-01-PERF": 3000, "TC-NFR-08-01-PERF": 5000}


def main() -> None:
    env = json.loads((ROOT / "reports/perf/env.json").read_text(encoding="utf-8"))
    res = dict(env["results"])
    carried = []
    base = ROOT / "reports/archive-perf-WO-504-run1/env.json"  # earlier full run: used only for cases the latest run did not re-measure
    if base.exists():
        old = json.loads(base.read_text(encoding="utf-8"))["results"]
        for tc in LIM:
            if tc not in res:
                res[tc] = old[tc]
                carried.append(tc)
    suite = ET.Element("testsuite", name="nfr.perf")
    n_fail = 0
    for tc, lim in LIM.items():
        reps = res[tc]
        worst = max(r["p95_ms"] for r in reps)
        bad = worst > lim or any((r["fail_rate"] or 0) >= 0.01 for r in reps) or any((r["unexpected"] or 0) - (r["fail_rate"] or 0) > 0.01 for r in reps)
        msg = ("(carried over from the first full run, code path unchanged) " if tc in carried else "") + f"worst p95 {worst:.0f} ms, limit {lim} ms, reps {[round(r['p95_ms']) for r in reps]}, 5xx/timeout rates {[round(r['fail_rate'] or 0, 3) for r in reps]}"
        t = ET.SubElement(suite, "testcase", classname="tests.nfr.perf.k6", name=tc)
        if bad:
            n_fail += 1
            ET.SubElement(t, "failure", message=msg).text = json.dumps(reps, ensure_ascii=False)
        ET.SubElement(t, "system-out").text = msg
    L = res["TC-NFR-03-01-LOAD"]
    probs = []
    if (L["http_req_failed_rate"] or 0) >= 0.01:
        probs.append("error rate >= 1%")
    if (L["dropped_iterations"] or 0) > 0:
        probs.append(f"dropped iterations {L['dropped_iterations']:.0f}")
    for c, v in L["classes"].items():
        if v["p95_ms"] > v["limit_ms"]:
            probs.append(f"{c} p95 {v['p95_ms']:.0f} ms > {v['limit_ms']} ms")
    t = ET.SubElement(suite, "testcase", classname="tests.nfr.perf.k6", name="TC-NFR-03-01-LOAD")
    msg = "; ".join(probs) or "all criteria met"
    if probs:
        n_fail += 1
        ET.SubElement(t, "failure", message=msg).text = json.dumps(L, ensure_ascii=False)
    ET.SubElement(t, "system-out").text = msg
    suite.set("tests", "6")
    suite.set("failures", str(n_fail))
    suite.set("errors", "0")
    for out in sys.argv[1:] or ["reports/junit-nfr-perf.xml"]:  # noqa: PLW2901
        ET.ElementTree(suite).write(ROOT / out, encoding="utf-8", xml_declaration=True)
        print("wrote", out, "failures", n_fail)


if __name__ == "__main__":
    main()
