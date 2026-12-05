# -*- coding: utf-8 -*-
"""WO-506 case annotation (test_cases.csv): TC-NFR-21-01(SEC) only - a SCOPE NOTE, no change of Title / Steps / Expected / Preconditions (so nothing is weakened).
Why: PRD NFR-21 lists 'sales confirm, settlement confirm, PROFIT CONFIRM, month close, permission change' as audit targets, but no API of Core spec v1.26 performs a
profit confirmation (profit-summary only reads; ``confirmation_status`` is a display value). WO-505 therefore verified the actions that exist (sales confirm, settlement confirm,
month close, permission grant/revoke + season close, reopen request/approve) and reported the gap (RESULT-WO-505 section 5-2, PPM-W5-issue assumption 6).
This note records that scope inside the catalog row so nobody reads the green case as proof of a profit-confirmation audit. The gap itself is a design follow-up (PRD wording or ADR).
Original Spec_Ref and Status are kept verbatim inside the new text. Re-reads the file at run time, touches one row, keeps BOM + CRLF. Usage: python <this> [--dry]"""
import csv
import io
import sys

P = 'd:/WKS/crop-data-twin-platform/docs/traceability/test_cases.csv'
raw = open(P, 'rb').read()
rows = list(csv.reader(io.StringIO(raw.decode('utf-8-sig'), newline='')))
IDX = {h: i for i, h in enumerate(rows[0])}
hit = [r for r in rows[1:] if r[0].startswith('TC-NFR-21-01(')]
assert len(hit) == 1, hit
r = hit[0]
NOTE = ('[범위 주석 2026-12-04, WO-506 qa; 원문 Spec_Ref="%s", 원문 Status="%s" 보존] PRD NFR-21 의 감사 대상 중 "손익확정"은 API 명세 Core v1.26 에 행위가 없어 '
        '(profit-summary 는 조회·표시만) 이 케이스의 대상이 아니다. 검증 대상 = 판매확정·정산확정·월마감·권한 부여/회수(+시즌 마감·재오픈 요청/승인). '
        'PRD 문구 정리 또는 ADR 이 필요(설계 후속 D-11). Title/Steps/Expected 는 변경하지 않았다.')
if '[범위 주석 2026-12-04, WO-506' in r[IDX['Spec_Ref']]:
    print('already annotated')
    sys.exit(0)
new_ref = r[IDX['Spec_Ref']] + ' ' + NOTE % (r[IDX['Spec_Ref']], r[IDX['Status']])
print('Spec_Ref:', r[IDX['Spec_Ref']][:80], '->', new_ref[:120])
if '--dry' in sys.argv:
    sys.exit(0)
r[IDX['Spec_Ref']] = new_ref
r[IDX['Status']] = 'Annotated(WO-506; 범위 주석 — PRD NFR-21 손익확정 공백, 원문 Status=Defined)'
out = io.StringIO(newline='')
csv.writer(out, lineterminator='\r\n').writerows(rows)
open(P, 'wb').write(('\ufeff' + out.getvalue()).encode('utf-8'))
print('written')
