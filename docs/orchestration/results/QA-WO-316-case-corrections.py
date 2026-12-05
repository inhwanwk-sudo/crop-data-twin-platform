# -*- coding: utf-8 -*-
"""WO-316 case corrections: only the rows named here are touched (no gen_test_cases --force); CRLF + BOM kept; run with --dry first.
These are NOT weakenings: every row below was a generated skeleton that contradicts the written spec (or itself); the new text
keeps every check of the old one that the spec supports and adds what the spec says. Originals of the corrected rows are written
to the scratchpad file and copied into results/QA-WO-316.md (Appendix A). Each row's Spec_Ref carries the reason."""
import csv, io, sys

P = 'd:/WKS/crop-data-twin-platform/docs/traceability/test_cases.csv'
OUT = 'C:/Users/gram/AppData/Local/Temp/claude/139c63b519473097/69409149-053f-404b-90fd-dea1caf48a12/scratchpad/qa316_originals.md'
raw = open(P, 'rb').read()
rows = list(csv.reader(io.StringIO(raw.decode('utf-8-sig'), newline='')))
hdr = rows[0]; IDX = {h: i for i, h in enumerate(hdr)}
assert all(len(r) == 13 for r in rows)
by = {r[0]: r for r in rows[1:]}
STAMP = '2026-11-29'
log = []


def key_of(tc):
    k = [k for k in by if k.startswith(f'TC-FR-{tc}(')]
    assert len(k) == 1, tc
    return k[0]


def setf(tc, basis, kind, status, **kw):
    r = by[key_of(tc)]
    orig = {f: r[IDX[f]] for f in ('Title', 'Preconditions', 'Steps', 'Expected', 'Spec_Ref', 'Status')}
    for f, v in kw.items():
        assert f in orig and f not in ('Spec_Ref', 'Status')
        r[IDX[f]] = v(orig[f]) if callable(v) else v
    r[IDX['Spec_Ref']] = orig['Spec_Ref'] + f' · [{kind} {STAMP}, WO-316; {basis}]'
    r[IDX['Status']] = status
    log.append((key_of(tc), kind, basis, orig, {f: r[IDX[f]] for f in orig}))


def rep(old, new):
    def f(s):
        assert old in s, (old, s[:80])
        return s.replace(old, new)
    return f


C, R = 'Corrected', 'Redefined'
# ---- HARVEST -------------------------------------------------------------------------------------------------------
B = ('RESULT-WO-303 §5(자동 승인: 원물≤0은 400), API명세 §0.5.2 표준 오류(VALIDATION_FAILED 400), TC-FR-HARV-03-08 단계 일관성 규칙'
     '(원물≥건조후≥가공후≥상품+비상품), PATCH 부분 수정 규칙; 케이스 본문 예가 네 단계 모두 100이라 03-08 과 모순, 422 표기는 §0.5.2·VALID 케이스(400)와 모순'
     '(명세 문구 정정은 설계 후속)')
setf('HARV-05-01', B, '정정', f'{C}(WO-316; 본문 예를 단계 일관성에 맞춤, raw≤0 은 400 VALIDATION_FAILED)',
     Steps="PATCH /harvest-logs/{id} 를 유효한 값으로 호출 — 본문 예: {harvest_date: '2027-05-10', raw_harvest_qty: 5000, dried_qty: 4200, processed_qty: 4000, marketable_qty: 3800, non_marketable_qty: 200, moisture_percent: 21.5, reason: '계량표 정정'} (단계 일관성: 건조후≤원물, 가공후≤건조후, 상품+비상품≤가공후)",
     Expected=rep('`raw_harvest_qty<=0`이면 `422`(FR-HARV-04)',
                  '`raw_harvest_qty<=0`이면 `400 VALIDATION_FAILED`(FR-HARV-04; §0.5.2 표준 오류 — 명세 표의 422 표기는 정정 대상)'))
setf('HARV-05-02', B, '정정', f'{C}(WO-316; PATCH 는 부분 수정: reason 필수·변경 0건 400·형식 위반 400, 필드 생략은 변경 없음)',
     Steps="정상 본문 {harvest_date: '2027-05-10', raw_harvest_qty: 5000, dried_qty: 4200, processed_qty: 4000, reason: '정정'} 에서 ① reason 을 제거(또는 빈 문자열·공백) ② 변경할 필드가 하나도 없는 본문 ③ 형식·범위 위반 값 대입(harvest_date='2027-13-40'; raw_harvest_qty=-1 (또는 0); dried_qty=-1; processed_qty=-1; dried_qty > raw_harvest_qty) ④ 필드 하나만 보낸 정상 정정(예: {moisture_percent: 18, reason})",
     Expected='① ② ③ 은 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음. ④ 는 200 이고 보내지 않은 필드는 변경 없음(필수 필드를 하나씩 제거하는 단계는 PATCH 의미와 모순이라 삭제 — POST /harvest-logs 의 TC-FR-HARV-03-xx 가 그 단계를 증명)')
# ---- SALES ---------------------------------------------------------------------------------------------------------
setf('SALE-01-01', "API명세 Core v1.26 POST /sales-logs(sales_channel 은 코드 5종), TC-FR-SALE-01-08(코드 외는 422); 본문 예 sales_channel:'테스트' 는 01-08 과 모순", '정정',
     f'{C}(WO-316; 본문 예의 sales_channel 을 코드 DIRECT 로)',
     Steps=rep("sales_channel: '테스트'", "sales_channel: 'DIRECT'"))
setf('SALE-07-02', 'PATCH 부분 수정 규칙(WO 공통 규칙, API명세 §0.5.3 낙관적 잠금), RESULT-WO-304 §5; 필수 필드 하나씩 제거는 PATCH 와 모순', '정정',
     f'{C}(WO-316; PATCH 는 부분 수정: reason·expected_updated_at 필수, 변경 0건 400, 형식 위반 400)',
     Steps="정상 본문 {expected_updated_at: '<GET 의 값>', reason: '단가 정정', sold_qty: 100.0, unit_price_amount: 100000, buyer_name: '테스트', sales_channel: 'DIRECT'} 에서 ① reason 또는 expected_updated_at 제거 ② 변경할 필드가 하나도 없는 본문(같은 값 포함) ③ 형식·범위 위반 값 대입(sold_qty=-1 (또는 0); unit_price_amount=-1; buyer_name='' (빈 문자열); sold_at='2027-99-99'; crop_cycle_id 변경; approval_status 직접 지정) ④ 필드 하나만 보낸 정상 정정",
     Expected='① ② ③ 은 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음. ④ 는 200 이고 보내지 않은 필드는 변경 없음. 필수 필드를 하나씩 제거하는 단계는 PATCH 의미와 모순이라 삭제(POST /sales-logs 의 TC-FR-SALE-01-02 가 증명)')
APPR = ('ADR-0063 항목 4("승인 권한이 없으면 빈 목록") vs 라우트 린터 R3(모든 라우트는 권한 선언, NFR-20), RESULT-WO-305 §5-1·RESULT-WO-310 §5-4: 구현은 SALES_VIEW 를 선언해 '
        '판매 권한 자체가 없는 역할(FW·CO·SA)과 범위 밖 계정은 403, 그 밖의 구성원은 200(승인 권한이 없으면 빈 목록). 원문 "허용 역할 - / 거부 역할 7종 전부"는 '
        'HAPPY 케이스(권한 보유 역할 200)와 자기모순. FW·CO·SA 의 403 대 빈 목록은 설계 결정 대기(QA-D-066)')
PERM_EXP = ('403 PERMISSION_DENIED(거부 역할 FW·CO·SA, 타 농가·무소속·무토큰 — 데이터 범위 밖 계정), 데이터 변경 없음. 허용 역할(SALES_VIEW: FO, FM, SM, AM)은 200 이고 '
            '응답은 호출자의 승인 권한·Data Scope 로 필터: 승인 권한이 없는 FM·AM 은 빈 목록(403 아님), FO·SM 은 자신이 승인할 수 있는 항목만. '
            'FIELD_WORKER·CONSULTANT·SYS_ADMIN 의 403 vs 빈 목록은 ADR-0063 항목 4 와 R3 의 충돌로 설계 결정 대기(QA-D-066)')
PERM_PRE = '허용 역할 FO, FM, SM, AM(SALES_VIEW; 승인 권한이 없으면 빈 목록) / 거부 역할 FW, CO, SA'
for tc in ('SALE-04-05', 'AUTH-22-13', 'SETTLE-01-05'):
    setf(tc, APPR, '정정', f'{C}(WO-316; 허용 역할 목록 정정: 승인 대기 목록은 SALES_VIEW 보유자 200, 판매 권한 없는 역할·범위 밖 계정 403)',
         Preconditions=PERM_PRE, Expected=PERM_EXP)
HAPPY_SELF = ('ADR-0099(판매 등록자 본인 확정 허용) — 판매 확정·정산 확정 대기 항목에는 요청자 본인 건도 포함. ADR-0056 의 요청자 제외는 등급 변경·폐기·재오픈 요청에만 적용'
              '(RESULT-WO-305 §5, RESULT-WO-310 §6). "승인 권한이 없으면 빈 목록" 도 함께 확인')
for tc in ('SALE-04-01', 'AUTH-22-01', 'SETTLE-01-01'):
    setf(tc, HAPPY_SELF, '정정', f'{C}(WO-316; 요청자 본인 건 제외 문구를 ADR-0099 에 맞춤)',
         Expected=rep('요청자 본인 건 제외(ADR-0056)',
                      '판매 확정 대기 항목은 판매 등록자 본인 건도 포함(ADR-0099 본인 확정 허용; 등급 변경·폐기·재오픈은 요청자 제외 ADR-0056)'))
setf('SALE-05-05', 'FR-SALE-05 "채널별 순수익 비교": 정렬 방향 미정의 → 보수적 기본값(순수익 내림차순, 동률은 채널 코드 오름차순), RESULT-WO-305 §5, rules.py channel_summary', '재지정',
     f'{R}(WO-316; 정렬 기준 명시: 순수익 내림차순·동률 채널 코드 오름차순)',
     Expected='직판 3,000,000 / 공판장 3,500,000, 채널별 순수익 내림차순 정렬(공판장, 직판 순; 동률은 채널 코드 오름차순)')
# ---- SETTLEMENT ----------------------------------------------------------------------------------------------------
SA_ = 'API명세 Core v1.26 §12 정정행(EG-17): settlement_amount 는 서버 계산(판매금액−수수료−운송비−기타공제), 요청 본문에서 제거; RESULT-WO-306 §5'
for tc in ('SETTLE-01-03', 'SETTLE-04-02'):
    setf(tc, SA_, '정정', f'{C}(WO-316; settlement_amount 는 서버 계산이라 필수 목록에서 제외, 공제 초과 422)',
         Steps="정상 본문 {commission_amount: 100000, transport_cost_amount: 100000, other_deduction_amount: 100000} 에서 ① 필수 필드를 하나씩 제거(commission_amount, transport_cost_amount, other_deduction_amount) ② 형식·범위 위반 값 대입(commission_amount=-1; transport_cost_amount='abc'; other_deduction_amount=-1) ③ 본문에 settlement_amount 를 보내는 경우(입력은 무시되고 서버 계산값이 저장됨) ④ 공제 합계가 판매금액을 넘는 경우",
         Expected='① ② 는 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음. ③ 은 201 이고 settlement_amount = 판매금액 − 수수료 − 운송비 − 기타공제(서버 계산). ④ 는 422 이고 데이터 변경 없음')
PAYREASON = 'API명세 Core v1.26 §12: POST /settlements/{id}/payments 본문은 paid_amount·paid_at·payment_method(reason 없음), reason 필수는 PATCH /payments/{id}·POST /payments/{id}/cancel; RESULT-WO-307 §5-2'
for tc in ('SETTLE-02-04', 'SETTLE-06-13'):
    setf(tc, PAYREASON, '정정', f'{C}(WO-316; 입금 POST 의 reason 은 선택, 필수 사유는 PATCH·취소로 이동)',
         Steps='POST 입금: reason 없이 / reason 있이 호출 후 audit_log 조회. PATCH /payments/{id}·POST /payments/{id}/cancel: reason 없이 / 있이 호출',
         Expected='POST 입금은 reason 없이도 201 이고 audit_log(행위자·역할·before/after) 1건, reason 을 보내면 감사 reason 에 저장. PATCH·취소는 reason 없으면 400, 있으면 audit_log(행위자·역할·사유·before/after) 1건')
setf('SETTLE-06-02', 'PATCH 부분 수정 규칙, API명세 §12 PATCH /payments/{id}(reason 필수·expected_updated_at), RESULT-WO-307 §5-4', '정정',
     f'{C}(WO-316; PATCH 는 부분 수정: reason·잠금 값 필수, 변경 0건 400, 형식 위반 400)',
     Steps="정상 본문 {expected_updated_at: '<GET 의 값>', reason: '금액 정정', paid_amount: 100000, paid_at: '2027-05-10'} 에서 ① reason 또는 expected_updated_at 제거 ② 변경할 필드가 하나도 없는 본문 ③ 형식·범위 위반 값 대입(paid_amount=-1; paid_at='2027-13-40') ④ paid_amount 또는 paid_at 하나만 보낸 정상 정정",
     Expected='① ② ③ 은 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음. ④ 는 200 이고 보내지 않은 필드는 변경 없음')
# ---- COST ----------------------------------------------------------------------------------------------------------
SUBS = ('FR-COST-07 본문(보조금 등록은 농장 대표 FARM_OWNER), Permission 매핑표 v1.12, TC-FR-COST-07-07(FARM_MANAGER 403); 허용 역할 목록 FO, FM 은 '
        'COST_CREATE 보유 역할에서 자동 생성된 값으로 07-07 과 모순; RESULT-WO-302 §5-A-1')
for tc in ('COST-04-01', 'COST-07-01'):
    setf(tc, SUBS, '정정', f'{C}(WO-316; 보조금 등록은 FARM_OWNER 만)',
         Preconditions='COST_CREATE 권한(COST_CREATE) 보유 역할 중 보조금 등록은 FARM_OWNER 만(FR-COST-07, 서비스 역할 확인), 필요한 선행 데이터 준비',
         Steps=rep("amount: 100000}", "amount: 100000, crop_cycle_id: '<uuid>'} (유형 OPERATING_OFFSET·INCOME_OFFSET·ASSET_INVESTMENT 중 하나; 작형 필수 — cost_log.crop_cycle_id NOT NULL)"))
for tc in ('COST-04-03', 'COST-07-03'):
    setf(tc, SUBS, '정정', f'{C}(WO-316; 허용 역할 FO 만, FM 은 권한 계층 통과 후 서비스 403)',
         Preconditions='허용 역할 FO / 거부 역할 FM, FW, SM, AM, CO, SA',
         Expected='403 PERMISSION_DENIED (FM 은 COST_CREATE 를 보유해 권한 계층을 지나 서비스의 역할 확인에서 403 — 본문이 유효할 때; 또는 데이터 범위 밖은 403/404), 데이터 변경 없음')
setf('COST-03-01', "API명세 Core v1.26 E절(작형 2개 이상), RESULT-WO-302 §5-A-2·5; 본문 예 자리표시값('테스트')은 유효한 분류·기준이 아님", '정정',
     f'{C}(WO-316; 본문 예를 유효값·작형 2개로)',
     Steps="POST /cost-logs/allocations 를 유효한 값으로 호출 — 본문 예: {cost_category: 'ETC', cost_detail_code_id: '<uuid>', amount: 100000, allocation_basis: 'USAGE', target_crop_cycle_ids: ['<uuid A>', '<uuid B>'], allocated_amounts: [{crop_cycle_id: A, amount: 60000}, {crop_cycle_id: B, amount: 40000}]} (AREA·PERIOD 는 작형의 재배면적·기간이 있을 때 allocated_amounts 없이 서버 계산)")
setf('COST-03-02', 'RESULT-WO-302 §5-A-2: 자리표시 본문 정정, target_crop_cycle_ids(2개 이상)도 필수', '정정',
     f'{C}(WO-316; 본문 예·필수 목록 정정)',
     Steps="정상 본문 {cost_category: 'ETC', cost_detail_code_id: '<uuid>', amount: 100000, allocation_basis: 'USAGE', target_crop_cycle_ids: ['<uuid A>', '<uuid B>'], allocated_amounts: [...]} 에서 ① 필수 필드를 하나씩 제거(cost_category, cost_detail_code_id, amount, allocation_basis, target_crop_cycle_ids) ② 형식·범위 위반 값 대입(cost_category='' 또는 분류 코드 외; cost_detail_code_id='not-a-uuid'; amount=-1; allocation_basis 코드 외; 대상 작형 1개 이하)")
setf('COST-03-09', 'RESULT-WO-302 §5-A-3·5(basis 는 allocation_basis 별칭, AREA 는 대상 작형의 재배면적 필요)', '정정',
     f'{C}(WO-316; 선행 데이터에 재배면적 명시, 본문 키 별칭 인정)',
     Preconditions='표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 대상 작형 A·B 에 cultivation_area_m2 가 있어야 함(없으면 422, allocated_amounts 직접 지정)',
     Steps="POST /cost-logs/allocations {amount, allocation_basis(별칭 basis):'AREA', target_crop_cycle_ids:[A,B]} (Idempotency-Key 헤더 필수)")
setf('COST-09-16', 'RESULT-WO-302 §5-B-9, API명세 §0.5.3(PUT 은 expected_updated_at·reason 필수)', '정정',
     f'{C}(WO-316; PUT 본문에 필수 reason·expected_updated_at 명시)',
     Steps="PUT /cost-logs/allocations/{allocation_group_id} {amount:1200000, allocation_basis(별칭 basis), target_crop_cycle_ids:[A], reason:'재배분', expected_updated_at:'<그룹 최신 updated_at>'} (Idempotency-Key 헤더 필수)")
setf('COST-08-02', 'PATCH 부분 수정 규칙, RESULT-WO-301 §5-A-1', '정정',
     f'{C}(WO-316; PATCH 는 부분 수정: reason 필수, 변경 0건 400, 형식 위반 400)',
     Steps="정상 본문 {cost_detail_code_id: '<uuid>', amount: 100000, reason: '정정'} 에서 ① reason 제거(또는 빈 문자열) ② 변경할 필드가 하나도 없는 본문(같은 값 포함) ③ 형식·범위 위반 값 대입(cost_detail_code_id='not-a-uuid'; amount=-1 (또는 0); incurred_date='nope') ④ 필드 하나만 보낸 정상 정정",
     Expected='① ② ③ 은 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음. ④ 는 200 이고 보내지 않은 필드는 변경 없음(필수 필드를 하나씩 제거하는 단계는 PATCH 의미와 모순이라 삭제 — POST /cost-logs 의 TC-FR-COST-01-02 가 증명)')
# ---- PROFIT / DASHBOARD --------------------------------------------------------------------------------------------
PP = ('Permission 매핑표 v1.12·DDL 18 시드: PROFIT_VIEW 는 FO·FM·SM·AM 에 부여(화면 FR-PROFIT-05 역할별 차별화); 원문 "허용 역할 - / 거부 역할 7종 전부"는 '
      '같은 FR 의 HAPPY 케이스와 자기모순; RESULT-WO-308 §5')
for tc in ('PROFIT-01-03', 'PROFIT-02-02', 'PROFIT-04-02', 'PROFIT-06-02', 'PROFIT-07-02', 'PROFIT-08-02', 'PROFIT-09-02'):
    setf(tc, PP, '정정', f'{C}(WO-316; 허용 역할 FO·FM·SM·AM, 거부 FW·CO·SA·타 농가)',
         Preconditions='허용 역할 FO, FM, SM, AM(PROFIT_VIEW) / 거부 역할 FW, CO, SA')
DASH = ('ADR-0176·FR-AUTH-04: FIELD_WORKER 는 판매단가·입금액·손익이 없는 별도 응답을 받아야 하는데 GET /dashboard/metrics 는 PROFIT_VIEW(FW 403)이므로 '
        'FW 대시보드는 GET /dashboard/worker(WORK_LOG_VIEW, 금액 키 없음)로 분리(RESULT-WO-309 §5-1, STATE 메모 91); 03-02·05-02 와 05-05 의 충돌 해소')
for tc in ('PROFIT-03-02', 'PROFIT-05-02'):
    setf(tc, DASH, '재지정', f'{R}(WO-316; FW 대시보드는 /dashboard/worker 로 분리, /dashboard/metrics 는 FW 403 유지)',
         Expected=lambda s: s + ' FIELD_WORKER 의 대시보드는 GET /dashboard/worker(WORK_LOG_VIEW, 배정 작형만, 금액 키 없음)로 받으며 TC-FR-PROFIT-05-05 가 증명')
setf('PROFIT-05-05', DASH, '재지정', f'{R}(WO-316; FIELD_WORKER 단계의 대상 엔드포인트를 GET /dashboard/worker 로)',
     Steps='GET /dashboard/metrics (FARM_OWNER / FARM_MANAGER) 와 GET /dashboard/worker (FIELD_WORKER)',
     Expected='대표는 손익·승인 대기, 관리자는 작업·비용 중심, FIELD_WORKER 는 /dashboard/worker 응답에서 판매단가·입금액·손익 필드가 아예 없음(재귀 탐색 0건), /dashboard/metrics 는 FW 403')
# ---- AUTH ----------------------------------------------------------------------------------------------------------
setf('AUTH-22-10', 'API명세 Core v1.26 POST /close-periods/{id}/reopen-requests("마감된 기간만 요청 가능, 같은 기간에 대기 요청이 있으면 409"), ADR-0080, RESULT-WO-310 §5-3; '
     '원문 "마감된 기간이면 409 CLOSED_PERIOD" 는 마감 기간이 정상 경로라는 명세와 모순. 마감 기간 쓰기가 409 CLOSED_PERIOD+재오픈 안내인 것은 TC-FR-AUTH-20-xx·WORK-09-01·05 가 증명', '정정',
     f'{C}(WO-316; 마감된 기간만 요청 가능, 열린 기간·중복 대기 요청은 409 INVALID_STATE_TRANSITION)',
     Title='POST /close-periods/{id}/reopen-requests — 마감된 기간에서만 201, 열린 기간·중복 대기 요청은 409',
     Preconditions='대상 월이 마감됨(활성 close_period) / 이미 재오픈된 월 / 대기 요청이 있는 마감 월',
     Steps='① 마감된 월에 사유와 함께 요청 ② 이미 열린(재오픈된) 월에 요청 ③ 같은 월에 대기 요청이 있는 상태에서 다시 요청',
     Expected='① 201 + 대기 요청 기록 ② 409 INVALID_STATE_TRANSITION ③ 409 INVALID_STATE_TRANSITION, ②③ 은 데이터 변경 없음')
setf('AUTH-19-05', 'API명세 Core v1.26 POST /sales-logs/{id}/settlement(생성 201), RESULT-WO-306 §5·RESULT-WO-311 §5', '정정',
     f'{C}(WO-316; 정산 등록 응답 코드 200 -> 201)',
     Expected='201(정산 즉시 CONFIRMED, 정산 확정자 ≠ 판매 확정자)')
# ---- LABOR (FE E2E) ------------------------------------------------------------------------------------------------
LAB = ("ADR-0177 결정 5(하루 환산 시간 설정 권한을 LABOR_MANAGE 로 정렬, FARM_MANAGER 포함), QA-D-059·064, RESULT-WO-233 §5(구현 단언 'FM 저장 비활성' → 'FM 읽기·저장 가능'); "
       "약화가 아니라 승인된 결정(ADR-0177 Accepted)에 의한 계약 변경이며 케이스 ID 유지, 비허용 역할 차단 단언은 그대로")
for tc in ('LABOR-04-06', 'LABOR-07-04'):
    setf(tc, LAB, '재지정', f'{R}(WO-316; 허용 역할=LABOR_MANAGE 보유 FO·FM, 하루 환산 시간 읽기·저장은 둘 다 가능)',
         Preconditions='허용 역할(LABOR_MANAGE: FARM_OWNER, FARM_MANAGER) / 비허용 역할(FIELD_WORKER, CONSULTANT, SALES_MANAGER, ACCOUNT_MANAGER 등) 각각 로그인',
         Expected='비허용 역할: 메뉴 비노출 또는 버튼 비활성+사유(CLAUDE 행 단위 CRUD 규칙), 직접 URL 진입도 차단. 허용 역할(FO·FM)은 하루 환산 시간을 읽고(GET /farm-businesses/{id}/labor-settings) 저장(PATCH labor_hours_per_day 단독 + reason + expected_updated_at)할 수 있음. 민감정보(판매단가·손익)는 FIELD_WORKER 에 미노출')

if '--dry' in sys.argv:
    for k, kind, *_ in log:
        print(k, kind)
    print(len(log)); sys.exit(0)
out = io.StringIO(newline='')
csv.writer(out, lineterminator='\r\n').writerows(rows)
open(P, 'wb').write(('\ufeff' + out.getvalue()).encode('utf-8'))
with open(OUT, 'w', encoding='utf-8') as f:
    for tc, kind, basis, o, n in log:
        f.write('### %s — %s\n- 사유: %s\n' % (tc, kind, basis))
        for k in ('Title', 'Preconditions', 'Steps', 'Expected', 'Spec_Ref', 'Status'):
            f.write('- 변경 전 %s: %s\n' % (k, o[k]))
        f.write('\n')
print(len(log))
