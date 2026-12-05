# -*- coding: utf-8 -*-
"""역할×권한 매트릭스 — 영농경영플랫폼_역할권한매트릭스_v1.11.docx(Table 1)를 그대로 파싱한다.

2026-11-02 재작성: 이전 버전은 Permission매핑표 v1.7 기준으로 ~50개 코드의 역할 배정을
손으로 받아 적은 딕셔너리(A)였다. 그 손배정이 실제 역할권한매트릭스 문서(현재 v1.9)와
어긋나기 시작해도 아무도 다시 맞추지 않아 CLOSE_PERIOD_REOPEN 등 최소 1개 코드가 ADR-0109
반영(v1.9에서 SYS_ADMIN 추가) 이전 상태로 멈춰 있었다(role_check.py의 거짓 VIOL 1건으로 발견).
이제는 역할권한매트릭스 문서를 유일한 소스로 직접 읽는다 — 매트릭스가 바뀌면 이 스크립트를
다시 실행하는 것만으로 따라간다. (매핑표 §25·26 명시 배정 등 "근거" 구분은 문서 자체의
10번째 열(근거)에 이미 있으므로 별도로 유지하지 않는다.)
"""
import json, os
import docx

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
DES = r"D:\WKS\crop-data-twin-platform\docs\design"
ROLES = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]
SHORT = {"FARM_OWNER": "FO", "FARM_MANAGER": "FM", "FIELD_WORKER": "FW", "SALES_MANAGER": "SM",
         "ACCOUNT_MANAGER": "AM", "CONSULTANT": "CO", "SYS_ADMIN": "SA"}
ROLE_MATRIX_DOC = "영농경영플랫폼_역할권한매트릭스_v1.11.docx"
ROLE_COLS = ["FO", "FM", "FW", "SM", "AM", "CO", "SA"]  # table columns 2..8, in this order


def build():
    d = docx.Document(os.path.join(DES, ROLE_MATRIX_DOC))
    t = d.tables[1]
    header = [c.text.strip() for c in t.rows[0].cells]
    assert header[2:9] == ROLE_COLS, f"역할 열 순서가 예상과 다름: {header[2:9]}"

    codes = []       # (code, 동작, 근거)
    assign = {}       # code -> [short role, ...]
    basis = {}        # code -> 근거(문서 10번째 열, 자유 서술)
    note = {}         # code -> 비고(11번째 열)
    for r in t.rows[1:]:
        cells = [c.text.strip() for c in r.cells]
        if len(cells) < 11 or not cells[0]:
            continue
        code, action = cells[0], cells[1]
        marks = cells[2:9]
        roles_short = [ROLE_COLS[i] for i, m in enumerate(marks) if m]
        codes.append((code, action, cells[9]))
        assign[code] = roles_short
        basis[code] = cells[9]
        note[code] = cells[10]
    return codes, assign, basis, note


if __name__ == "__main__":
    codes, assign, basis, note = build()
    print("codes", len(codes))
    json.dump({"roles": ROLES, "short": SHORT, "codes": codes,
               "assign": assign, "basis": basis, "note": note},
              open(os.path.join(HERE, "matrix_v110.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
