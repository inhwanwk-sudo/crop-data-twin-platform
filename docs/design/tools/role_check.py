# -*- coding: utf-8 -*-
"""역할 매트릭스 v1.10 기준 화면 대조. 사전 준비: python role_matrix.py 로 out/matrix_v110.json 생성(역할권한매트릭스 docx를 직접 파싱, 2026-11-02부터),
node wireframes/tools/extract_wf.js 로 out/wf_project.json 생성(와이어프레임은 현재 로컬 폴더가 아니라 Artifact에 있으므로 WF_DIRS로 받은 디렉터리에서 직접 생성해야 함 — out/wf_e1.json은 존재하지 않는 로컬 폴더의 죽은 스냅샷이라 더 이상 쓰지 않음).
- 위반: 와이어프레임에 노출된 역할이 그 화면의 필요 코드(스펙 '필요 Permission')를 하나도 갖지 않음
- 누락: 필요 코드를 모두 가진 역할이 와이어프레임 역할 옵션에 없음 (정보)
- 미정의: 필요 코드가 매트릭스에 없음"""
import json, os, re, sys
import docx
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
DES = r"D:\WKS\crop-data-twin-platform\docs\design"
M = json.load(open(os.path.join(HERE, "matrix_v110.json"), encoding="utf-8"))
ASSIGN = M["assign"]          # code -> [short roles]
SHORT = M["short"]
LONG = {v: k for k, v in SHORT.items()}
CODES = {c[0] for c in M["codes"]}


def load_req(key):
    f = [x for x in os.listdir(DES) if x.endswith(".docx") and key in x and not x.startswith("~$")][0]
    d = docx.Document(os.path.join(DES, f))
    req, cur = {}, None
    for el in d.element.body.iterchildren():
        if el.tag == qn("w:p"):
            p = Paragraph(el, d)
            m = re.match(r"^(SCR-[A-Z0-9-]+) — ", p.text)
            if m:
                cur = m.group(1)
            elif p.style.name.startswith("Heading 1") or (p.style.name.startswith("Heading 2") and not p.text.startswith("SCR-")):
                cur = None
        elif el.tag == qn("w:tbl") and cur:
            t = Table(el, d)
            if len(t.rows) > 1 and len(t.rows[0].cells) == 3 and t.rows[0].cells[2].text.strip() == "필요 Permission" and cur not in req:
                req[cur] = t.rows[1].cells[2].text.strip()
    return req


REQ = {}
REQ.update(load_req("Core_v1.31"))
REQ.update(load_req("Extended_v1.14"))
WF = json.load(open(os.path.join(HERE, "wf_project.json"), encoding="utf-8"))
# wf_e1.json (Oct 5) is a dead snapshot of a local "e1" wireframe folder that no longer
# exists on disk anywhere in this repo; merging it would silently override fresh
# wf_project.json entries for any overlapping screen ID, so it is intentionally excluded.
WF = {k: v["vals"] for k, v in WF.items() if "vals" in v}

rows, viol, miss_roles, undefined = [], [], [], []
for scr in sorted(REQ):
    codes = sorted(set(re.findall(r"[A-Z][A-Z0-9]+(?:_[A-Z0-9]+)+", REQ[scr])))
    codes = [c for c in codes if c in CODES or c in ASSIGN]
    und = [c for c in codes if c not in CODES]
    if und:
        undefined.append((scr, und))
    shown = [r for r in (WF.get(scr, {}).get("roleOptions") or []) if r in SHORT]
    holds = {r: [c for c in codes if SHORT[r] in ASSIGN.get(c, [])] for r in SHORT}
    for r in shown:
        if codes and not holds[r]:
            viol.append((scr, r, "필요 코드 " + ", ".join(codes) + " 를 보유하지 않음"))
    for r in SHORT:
        if codes and len(holds[r]) == len(codes) and r not in shown and WF.get(scr):
            miss_roles.append((scr, r))
    rows.append((scr, ", ".join(codes) or "-", ", ".join(shown) or "-",
                 "; ".join(f"{r}:{len(holds[r])}/{len(codes)}" for r in SHORT if holds[r]) or "-"))

out = ["# 역할 매트릭스 v1.9 기준 화면 대조 (자동 생성)", "",
       f"- 대상 화면 {len(rows)}개", f"- 위반 {len(viol)}건, 필요 코드 미정의 {len(undefined)}개 화면, 노출 누락(정보) {len(miss_roles)}건", "",
       "## 위반", ""] + [f"- {s} · {r}: {m}" for s, r, m in viol] + ["", "## 필요 코드 미정의", ""] + [f"- {s}: {', '.join(u)}" for s, u in undefined] + [
       "", "## 노출 누락 (정보)", ""] + [f"- {s}: {r} 보유 코드가 모두 있으나 역할 옵션에 없음" for s, r in miss_roles] + [
       "", "## 화면별", "", "| 화면 | 필요 코드 | 노출 역할 | 역할별 보유 코드 수 |", "|---|---|---|---|"] + [f"| {a} | {b} | {c} | {d} |" for a, b, c, d in rows]
open(os.path.join(HERE, "out_role_v19.md"), "w", encoding="utf-8").write("\n".join(out) + "\n")
print("screens", len(rows), "violations", len(viol), "undefined", len(undefined), "missing-role-info", len(miss_roles))
for v in viol: print("VIOL", v)
for u in undefined: print("UNDEF", u)
