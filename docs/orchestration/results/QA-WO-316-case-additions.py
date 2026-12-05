# -*- coding: utf-8 -*-
"""WO-316 case additions: 10 rows that document REAL tests of WO-308 whose TC-ID level suffix differs from the level of the
defined case (QA-D-068 cause B). The defined rows stay untouched; each new row is the same behaviour at the other level
(UT <-> IT) that the implementer's tests already exercise. No row is removed or weakened; CRLF + BOM kept; run with --dry first.
Only ``add`` is used; the catalog grows 1575 -> 1585."""
import csv, io, sys

P = 'd:/WKS/crop-data-twin-platform/docs/traceability/test_cases.csv'
raw = open(P, 'rb').read()
rows = list(csv.reader(io.StringIO(raw.decode('utf-8-sig'), newline='')))
by = {r[0]: r for r in rows[1:]}
STAMP = '2026-11-29'
added = []

PRE_UT = '순수 계산 함수(DB 없이)'
PRE_IT = '표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가'


def add(tc_id, req, level, typ, title, pre, steps, exp, ref, sibling):
    assert tc_id not in by, tc_id
    assert sibling in by, sibling
    r = [tc_id, req, 'Core', level, 'BE', typ, title, pre, steps, exp,
         f'{ref} · [추가 {STAMP}, WO-316; 구현 테스트(WO-308)가 같은 동작을 {level} 레벨로 검증하고 TC-ID 레벨 접미사가 정의 행({sibling})과 달라 trace_check 의 "정의되지 않은 TC-ID"(QA-D-068)가 났다. '
         f'정의 행은 그대로 두고 다른 레벨 행을 추가]', 'Y', 'Defined']
    rows.append(r)
    by[tc_id] = r
    added.append(tc_id)


add('TC-FR-PROFIT-01-04(IT)', 'FR-PROFIT-01', 'IT', 'ACCEPT', 'profit-summary — 취소된 판매·비용은 제외되고 판매 취소가 수치를 되돌린다', PRE_IT,
    '비용·판매가 있는 작형의 GET /crop-cycles/{id}/profit-summary → 비용 1건 취소, 판매 1건 취소 후 재조회',
    '취소된 비용·판매는 총비용·총매출에서 빠지고 순이익이 그만큼 바뀐다(취소 건은 집계 제외, ADR-0057)', 'API명세 Core GET /crop-cycles/{id}/profit-summary · PRD v1.23 FR-PROFIT-01', 'TC-FR-PROFIT-01-04(UT)')
add('TC-FR-PROFIT-01-07(IT)', 'FR-PROFIT-01', 'IT', 'ACCEPT', 'profit-summary — 순이익 = 총매출 − 총비용, 비용은 포함표대로, 보조금 3유형은 분리 표시', PRE_IT,
    '현금·경영원가 비용, 노무(고용·자가), 보조금 3유형이 있는 작형의 profit-summary',
    '기준별 총비용이 ADR-0098 포함표와 같고 노무는 한 번만 센다, 보조금 3유형은 subsidy_breakdown 로 분리(ADR-0156)', 'API명세 Core GET /crop-cycles/{id}/profit-summary · PRD v1.23 FR-PROFIT-01', 'TC-FR-PROFIT-01-07(UT)')
add('TC-FR-PROFIT-01-09(IT)', 'FR-PROFIT-01', 'IT', 'ACCEPT', 'profit-summary — 판매가 없으면 수익률 null + 사유, 서버 오류 없음', PRE_IT,
    '비용만 있고 판매가 없는 작형의 profit-summary',
    '200, profit_rate_pct = null, profit_rate_reason = NO_SALES(0 나눗셈 오류 없음)', 'API명세 Core GET /crop-cycles/{id}/profit-summary · PRD v1.23 FR-PROFIT-01', 'TC-FR-PROFIT-01-09(UT)')
add('TC-FR-PROFIT-04-06(IT)', 'FR-PROFIT-04', 'IT', 'ACCEPT', 'profit-summary — 손익분기 수량·단가를 기준별로 계산', PRE_IT,
    '확정 판매 3,000kg(단가 2,500), 비용 4,100,000인 작형의 profit-summary',
    'breakeven_qty_kg 1,640 / breakeven_price_per_kg 1,366.67(현금·경영원가 기준별로 각각)', 'API명세 Core GET /crop-cycles/{id}/profit-summary · PRD v1.23 FR-PROFIT-04', 'TC-FR-PROFIT-04-06(UT)')
add('TC-FR-PROFIT-06-05(UT)', 'FR-PROFIT-06', 'UT', 'ACCEPT', '비용 또는 판매 데이터가 없으면 계산 함수가 안내를 돌려준다', PRE_UT,
    '비용·판매 모두 없음 / 비용만 있음 / 판매만 있음으로 안내 함수 호출',
    '0 나눗셈 없이 안내 코드·메시지(데이터 없음/판매 없음) 반환', 'PRD v1.23 FR-PROFIT-06', 'TC-FR-PROFIT-06-05(IT)')
add('TC-FR-PROFIT-07-05(UT)', 'FR-PROFIT-07', 'UT', 'ACCEPT', '확정 상태 판정 — 정산확정 건수로 전부/일부/없음', PRE_UT,
    '판매 3건 중 0건·1건·3건 정산확정으로 판정 함수 호출',
    '0건: 미확정, 1건: 예상손익(부분확정), 3건: 확정', 'PRD v1.23 FR-PROFIT-07', 'TC-FR-PROFIT-07-05(IT)')
add('TC-FR-PROFIT-08-06(IT)', 'FR-PROFIT-08', 'IT', 'ACCEPT', 'profit-summary — 목표 대비 편차 = 실적 − 목표', PRE_IT,
    '목표수확량 5,000kg·목표수익 5,000,000을 입력한 작형의 profit-summary',
    'target_gap.harvest.gap_qty_kg = 실적 − 목표, 수익 편차도 같은 부호 규칙(실적 − 목표)', 'API명세 Core GET /crop-cycles/{id}/profit-summary · PRD v1.23 FR-PROFIT-08', 'TC-FR-PROFIT-08-06(UT)')
add('TC-FR-PROFIT-08-07(UT)', 'FR-PROFIT-08', 'UT', 'ACCEPT', '목표가 없으면 편차 상태는 TARGET_NOT_SET', PRE_UT,
    '목표 미입력으로 편차 계산 함수 호출', '편차 값 null, 상태 TARGET_NOT_SET(목표 미설정)', 'PRD v1.23 FR-PROFIT-08', 'TC-FR-PROFIT-08-07(IT)')
add('TC-FR-PROFIT-09-06(IT)', 'FR-PROFIT-09', 'IT', 'ACCEPT', 'profit-summary — 손익분기 수량 = 총비용 ÷ 실현 단가, 손익분기 단가 = 총비용 ÷ 판매수량', PRE_IT,
    '확정 판매 3,000kg·총액 7,500,000, 비용 4,100,000인 작형의 profit-summary(기준별)',
    '수량 1,640kg, 단가 1,366.67원/kg, 기준(현금/경영원가)별로 각각 계산', 'API명세 Core GET /crop-cycles/{id}/profit-summary · PRD v1.23 FR-PROFIT-09', 'TC-FR-PROFIT-09-06(UT)')
add('TC-FR-PROFIT-09-08(UT)', 'FR-PROFIT-09', 'UT', 'ACCEPT', '확정 판매가 없거나 수량이 0이면 손익분기는 null + 사유 코드', PRE_UT,
    '확정 판매 0건 / 판매수량 0으로 손익분기 함수 호출', 'breakeven 값 null + 불가 사유 코드/메시지', 'PRD v1.23 FR-PROFIT-09', 'TC-FR-PROFIT-09-08(IT)')

if '--dry' in sys.argv:
    print(len(added), added)
    sys.exit(0)
out = io.StringIO(newline='')
csv.writer(out, lineterminator='\r\n').writerows(rows)
open(P, 'wb').write(('\ufeff' + out.getvalue()).encode('utf-8'))
print(len(added))
