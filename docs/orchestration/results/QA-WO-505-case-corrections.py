# -*- coding: utf-8 -*-
"""WO-505 case correction (test_cases.csv): TC-NFR-09-01(SEC) only. Original Expected '허용 / 거부(400)' is kept inside Spec_Ref/Status text; the new Expected says 413.
Basis: ADR-0084 decision 3 and architecture v1.2 section 7 ('초과 413, 형식 오류 415'), Core API spec work-log photos; the implementation answers 413 on every upload
endpoint (tests/nfr/sec/test_upload_limit.py). Not a weakening: the check 'over 10 MB is refused, nothing stored' is unchanged and stricter (status, body shape, no row, no file).
Re-reads the file at run time, touches one row, keeps BOM + CRLF. Usage: python <this> [--dry]"""
import csv, io, sys

P = 'd:/WKS/crop-data-twin-platform/docs/traceability/test_cases.csv'
raw = open(P, 'rb').read()
rows = list(csv.reader(io.StringIO(raw.decode('utf-8-sig'), newline='')))
IDX = {h: i for i, h in enumerate(rows[0])}
hit = [r for r in rows[1:] if r[0].startswith('TC-NFR-09-01(')]
assert len(hit) == 1
r = hit[0]
if '[정정 2026-12-04, WO-505' in r[IDX['Spec_Ref']]:
    print('already corrected'); sys.exit(0)
orig_expected, orig_ref = r[IDX['Expected']], r[IDX['Spec_Ref']]
r[IDX['Expected']] = ('정확히 10MB(10×1024×1024바이트)는 허용(201); 10MB+1바이트는 413(표준 오류 본문), 형식 오류(pdf·이름만 jpg·gif)는 415; 거부 시 사진 행·저장 파일·'
                      '상위 기록 생성이 모두 0; 모든 업로드 엔드포인트(작업일지 사진·생육·병해충·재해 증빙·재고 증빙·재해 등록·폐기 요청)에 적용')
r[IDX['Spec_Ref']] = orig_ref + (' · [정정 2026-12-04, WO-505; 원문 Expected="' + orig_expected + '" — 거부 상태코드 400 은 명세와 다르다: ADR-0084 결정 3·아키텍처 v1.2 §7·'
                                 'Core API 명세(작업일지 사진)는 초과 413·형식 415. 구현은 413. 명세를 따르고 케이스를 정정(거부 판정 자체는 약화 없음)]')
r[IDX['Status']] = 'Corrected(WO-505; 거부 코드 400→413, ADR-0084)'
if '--dry' in sys.argv:
    print(r[0]); sys.exit(0)
out = io.StringIO(newline='')
csv.writer(out, lineterminator='\r\n').writerows(rows)
open(P, 'wb').write(('\ufeff' + out.getvalue()).encode('utf-8'))
print('corrected', r[0])
