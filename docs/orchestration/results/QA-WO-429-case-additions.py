# -*- coding: utf-8 -*-
"""WO-429 case additions (test_cases.csv). Only ``add``; nothing is removed or weakened, CRLF + BOM kept, ``gen_test_cases --force`` not used.
Run with --dry first.

Defect QA-D-088: SCR-PROFIT-01 reads ``loss_factors`` as a list (label, amount) but the real server (WO-407 ``storage.loss_factors_for_profit``) sends an
object ``{storage_loss_qty, storage_loss_amount, unit_cost_per_kg, disaster_estimated_loss_amount, disaster_is_estimate}`` as soon as a cycle has a live
lot or a disaster log. The mock tests (fakeProfit.ts) use the list shape the server never sends, so every mock case is green and the real screen would
show raw English keys and a quantity formatted as won. No case defined what the screen must show for the Extended loss factors, so the gap is closed
with two FE cases (one per FR whose data feeds the block) that are left WITHOUT a test on purpose: the owning FRs stay below Done until the
frontend writes and passes them (ADR-0155).
Ids: TC-FR-DISASTER-02-08(E2E), TC-FR-STORE-03-08(E2E).
"""
import csv, io, sys

P = 'd:/WKS/crop-data-twin-platform/docs/traceability/test_cases.csv'
rows = list(csv.reader(io.StringIO(open(P, 'rb').read().decode('utf-8-sig'), newline='')))
hdr = rows[0]
IDX = {h: i for i, h in enumerate(hdr)}
by = {r[0]: r for r in rows[1:]}
STAMP = '2026-12-04'
added = []


def add(tc_id, req, title, pre, steps, exp, ref):
    assert tc_id not in by, tc_id
    r = [''] * len(hdr)
    for k, v in (('TC_ID', tc_id), ('Req_ID', req), ('Scope', 'Extended'), ('Level', 'E2E'), ('Layer', 'FE'), ('Type', 'ACCEPT'), ('Title', title),
                 ('Preconditions', pre), ('Steps', steps), ('Expected', exp),
                 ('Spec_Ref', f'{ref} · [추가 {STAMP}, WO-429; QA-D-088 — SCR-PROFIT-01 의 loss_factors 표시 기준이 어느 케이스에도 없어 추가. 서버 응답 형태는 WO-407 구현·tests/qa/test_w4_smoke.py s2 가 확인]'),
                 ('Gate', 'Y'), ('Status', 'Defined')):
        r[IDX[k]] = v
    rows.append(r)
    by[tc_id] = r
    added.append(tc_id)


STEPS = ('실백엔드(또는 서버와 같은 형태의 응답)로 SCR-PROFIT-01 을 연다: 활성 저장 로트·재해 기록이 있는 작형(GET /crop-cycles/{id}/profit-summary 의 loss_factors 가 '
         '객체 {storage_loss_qty, storage_loss_amount, unit_cost_per_kg, disaster_estimated_loss_amount, disaster_is_estimate}) 과 로트·재해가 없는 작형(loss_factors == [])')
add('TC-FR-DISASTER-02-08(E2E)', 'FR-DISASTER-02', '손익 화면 — 서버의 loss_factors(객체)를 재해 손실 추정액으로 읽기 쉬운 이름·단위로 표시하고 순이익에서 다시 차감하지 않는다',
    '대표 계정, 재해 기록(손실 추정액 포함)이 있는 작형',
    STEPS,
    '재해 손실 추정액이 한국어 이름과 원 단위 금액으로 표시되고(영문 키 이름·불리언 값 자체가 보이지 않음), 추정값임이 표시되며, 순이익 카드의 값은 loss_factors 가 있어도 없어도 같다; 빈 배열일 때는 손실 요인 목록을 숨기고 안내만 보인다',
    'PRD FR-DISASTER-02 · ADR-0055(loss_factors 는 표시만, 순이익 불변) · ADR-0180 #1 · 화면설계 Extended v1.15 SCR-PROFIT-01')
add('TC-FR-STORE-03-08(E2E)', 'FR-STORE-03', '손익 화면 — 서버의 loss_factors(객체)를 저장 감모·폐기 수량(kg)과 손실 금액(원)으로 단위를 구분해 표시한다',
    '대표 계정, 저장 로트에 감모·폐기 승인 사건이 있는 작형',
    STEPS,
    '저장 손실 수량은 kg 단위(원이 붙지 않음), 손실 금액·kg당 생산원가는 원 단위로 표시되고 영문 키 이름이 보이지 않으며, 권한 없는 역할(현장작업자·상담역)은 이 금액을 보지 못한다(PROFIT_VIEW 없음 → 화면 진입 불가); 순이익은 불변',
    'PRD FR-STORE-03 · ADR-0055 · ADR-0176 #2(금액 비노출) · 화면설계 Extended v1.15 SCR-PROFIT-01')

print('added', len(added), 'total', len(rows) - 1)
if '--dry' in sys.argv:
    sys.exit(0)
out = io.StringIO(newline='')
csv.writer(out, lineterminator='\r\n').writerows(rows)
open(P, 'wb').write(('\ufeff' + out.getvalue()).encode('utf-8'))
