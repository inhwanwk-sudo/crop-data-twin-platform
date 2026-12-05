# -*- coding: utf-8 -*-
"""WO-416 case corrections (test_cases.csv). Only the rows named here are touched; no gen_test_cases --force; CRLF + BOM kept.
Run with --dry first. Every row is a generated skeleton that contradicts the written spec, an ADR, the seed or itself (or whose
earlier correction was overtaken by an accepted decision); the new text keeps every check of the old one that the spec supports
and adds what the spec says. The original text of each corrected row is written to the scratchpad file and copied into
results/QA-WO-416.md (appendix); each row's Spec_Ref carries the reason (the original Spec_Ref is a prefix of the new one).
NOT weakenings: no row is removed, no expectation is loosened without the written source named in its reason."""
import csv, io, sys

sys.path.insert(0, 'd:/WKS/crop-data-twin-platform/tests/qa')
sys.path.insert(0, 'd:/WKS/crop-data-twin-platform/backend')
import route_lint as L  # seed reader (DDL 18 + the DDL 23 supplement); no database

P = 'd:/WKS/crop-data-twin-platform/docs/traceability/test_cases.csv'
OUT = 'C:/Users/gram/AppData/Local/Temp/claude/139c63b519473097/69409149-053f-404b-90fd-dea1caf48a12/scratchpad/qa416_originals.md'
raw = open(P, 'rb').read()
rows = list(csv.reader(io.StringIO(raw.decode('utf-8-sig'), newline='')))
hdr = rows[0]; IDX = {h: i for i, h in enumerate(hdr)}
assert all(len(r) == 13 for r in rows)
by = {r[0]: r for r in rows[1:]}
STAMP = '2026-12-03'
log = []
SEED = L.read_seed()
SHORT = {'FARM_OWNER': 'FO', 'FARM_MANAGER': 'FM', 'FIELD_WORKER': 'FW', 'SALES_MANAGER': 'SM', 'ACCOUNT_MANAGER': 'AM',
         'CONSULTANT': 'CO', 'SYS_ADMIN': 'SA'}


def roles_of(code):
    """Roles the seed grants ``code`` (DDL 18 + DDL 23 supplement), in the order FO FM FW SM AM CO SA."""
    got = {r for r, c in SEED['role_permission'] | L.SEED_SUPPLEMENT if c == code}
    return [SHORT[r] for r in SHORT if r in got], [SHORT[r] for r in SHORT if r not in got]


def perm_pre(code, extra=''):
    ok, no = roles_of(code)
    return f"허용 역할 {', '.join(ok)}({code}) / 거부 역할 {', '.join(no)}{extra}"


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
    r[IDX['Spec_Ref']] = orig['Spec_Ref'] + f' · [{kind} {STAMP}, WO-416; {basis}]'
    r[IDX['Status']] = status
    log.append((key_of(tc), kind, basis, orig, {f: r[IDX[f]] for f in orig}))


def rep(old, new):
    def f(s):
        assert old in s, (old, s[:90])
        return s.replace(old, new)
    return f


C = 'Corrected'
# ---- 1. GET /approvals/pending: membership-only (QA-D-066 resolved by WO-413; ADR-0063 item 4, ADR-0180 section 3) --------------
APPR = ('ADR-0063 항목 4("승인 권한이 없으면 빈 목록, 403 아님")·ADR-0180 §3(비권한자의 GET /approvals/pending 은 빈 목록)·RESULT-WO-413 §①(소속 구성원 200, '
        '소속 없음·타 농가 403, 무토큰 401, QA-D-066 해소). WO-316 이 구현 현황(SALES_VIEW 선언 → FW·CO·SA 403)에 맞춰 둔 정정과 QUAL-04-13·STORE-04-14 의 자기모순 '
        '원문("허용 역할 -/거부 7종 전부", HAPPY 04-01 과 모순)을 설계 결정(빈 목록)으로 통일. 린터 R3 의 선언 코드는 SALES_VIEW 로 남지만 실제 요건은 소속 확인(권한 매트릭스에 MEMBERSHIP_ONLY 로 등재)')
PEND_PRE = '허용(200) 역할: 해당 농가의 소속 구성원 전원(FO, FM, FW, SM, AM, CO, SA; 승인 권한이 없으면 빈 목록) / 거부: 타 농가 계정·소속 없는 사용자(403), 무토큰(401)'
PEND_STEPS = '소속 구성원 7역할 각각, 타 농가 대표, 소속 없는 사용자, 토큰 없이 GET /approvals/pending 호출'
PEND_EXP = ('소속 구성원은 모두 200 이며 항목은 호출자의 소스별 승인 권한·Data Scope 로 필터된다(승인 권한이 없는 역할은 빈 목록 {items: [], total: 0}, 403 아님, 금액 권한이 없으면 amount 키 없음). '
            '타 농가·소속 없는 사용자는 403 PERMISSION_DENIED, 무토큰은 401, 데이터 변경 없음')
for tc in ('SALE-04-05', 'AUTH-22-13', 'SETTLE-01-05', 'QUAL-04-13', 'STORE-04-14'):
    setf(tc, APPR, '정정', f'{C}(WO-416; 비권한 구성원은 403 이 아니라 200+빈 목록, 타 농가·무소속 403, 무토큰 401)',
         Title='GET /approvals/pending — 소속 구성원은 200(권한이 없으면 빈 목록), 타 농가·무소속은 403, 무토큰 401',
         Preconditions=PEND_PRE, Steps=PEND_STEPS, Expected=PEND_EXP)

# ---- 2. permission-derived PERM rows whose generated "허용 역할 -" contradicts the HAPPY case and the seed -----------------------
SEEDB = ('Permission 매핑표 v1.12·역할권한매트릭스 v1.11·DDL 18 시드(권한 매트릭스 테스트가 라우트×7역할로 검증); 원문 "허용 역할 - / 거부 역할 7종 전부"는 '
         '같은 FR 의 HAPPY 케이스(권한 보유 역할 2xx)와 자기모순인 생성 결함')
setf('QUAL-03-02', SEEDB + '; RESULT-WO-405 §5-2', '정정', f'{C}(WO-416; 허용 FO·FM·SM·CO, 거부 FW·AM·SA·타 농가)',
     Preconditions=perm_pre('QUALITY_VIEW', ', 타 농가·무소속'))
setf('RISK-02-07', SEEDB + '; RESULT-WO-411 §5-2', '정정', f'{C}(WO-416; 허용 FO·FM·SM, 거부 FW·AM·CO·SA·타 농가)',
     Preconditions=perm_pre('MARKET_RISK_VIEW', ', 타 농가·무소속'))
setf('STORE-02-09', SEEDB + '; RESULT-WO-407 §5-4', '정정', f'{C}(WO-416; 허용 STORAGE_VIEW 보유 역할, 거부 SM·AM·SA·타 농가)',
     Preconditions=perm_pre('STORAGE_VIEW', ', 타 농가·무소속·배정 안 된 FW'))
setf('STORE-03-03', SEEDB + '; RESULT-WO-407 §5-4(손익 요약은 PROFIT_VIEW)', '정정', f'{C}(WO-416; 허용 PROFIT_VIEW 보유 FO·FM·SM·AM, 거부 FW·CO·SA·타 농가)',
     Preconditions=perm_pre('PROFIT_VIEW', ', 타 농가·무소속'))
setf('DISASTER-02-03', SEEDB + '; RESULT-WO-404 §5-2', '정정', f'{C}(WO-416; 허용 DISASTER_VIEW 보유 FO·FM·FW, 거부 SM·AM·CO·SA·타 농가·미배정 FW)',
     Preconditions=perm_pre('DISASTER_VIEW', ', 타 농가·무소속·미배정 FW'))
FILEB = ('API명세 Core §15·ADR-0157: GET /files/{file_id} 는 라우트가 Permission 을 선언하지 않고 소유 기록의 조회 권한을 서비스에서 판정(린터 NO_PERMISSION_ROUTES 사유 명시); '
         '허용/거부 역할은 파일이 속한 기록의 조회 권한(생육 GROWTH_VIEW: FO·FM·FW·CO, 재해 DISASTER_VIEW: FO·FM·FW)으로 정한다. 원문 "허용 역할 -/거부 7종"은 자기모순')
setf('GROW-01-10', FILEB + '; RESULT-WO-401 §5-3', '정정', f'{C}(WO-416; 파일은 소유 기록의 조회 권한으로 판정)',
     Preconditions='허용 역할 FO, FM, FW, CO(소유 기록 GROWTH_VIEW; FW 는 배정 작형) / 거부 역할 SM, AM, SA, 타 농가·무소속·미배정 FW',
     Expected='소유 기록의 조회 권한이 없거나 데이터 범위 밖이면 403 PERMISSION_DENIED(또는 존재 비노출을 위한 403/404), 데이터 변경 없음')
setf('DISASTER-01-13', FILEB + '; RESULT-WO-404 §5-2', '정정', f'{C}(WO-416; 파일은 소유 기록의 조회 권한으로 판정)',
     Preconditions='허용 역할 FO, FM, FW(소유 기록 DISASTER_VIEW; FW 는 배정 작형) / 거부 역할 SM, AM, CO, SA, 타 농가·무소속·미배정 FW',
     Expected='소유 기록의 조회 권한이 없거나 데이터 범위 밖이면 403 PERMISSION_DENIED(또는 존재 비노출을 위한 403/404), 데이터 변경 없음')

# ---- 3. growth (FR-GROW) ------------------------------------------------------------------------------------------------------
G = ('ADR-0078 §3·API명세 Extended §1(단계별 필수 항목 누락·범위 위반은 422 VALIDATION_FAILED, 코드 REQUIRED_BY_STAGE/OUT_OF_RANGE)·ADR-0056(측정값 최소 1개, 없으면 400)·'
     'RESULT-WO-401 §5-1·2; 후행 명세·ADR 우선(ADR-0180 §3)')
setf('GROW-04-07', G, '정정', f'{C}(WO-416; 단계별 필수 항목 누락은 422 REQUIRED_BY_STAGE)',
     Expected='각각 422 VALIDATION_FAILED(코드 REQUIRED_BY_STAGE, field_errors 에 누락 항목 지정, 데이터 변경 없음), 항목을 채우면 201 (측정값이 전혀 없는 요청은 400 AT_LEAST_ONE_REQUIRED, 단계 검사보다 먼저)')
setf('GROW-04-08', G, '정정', f'{C}(WO-416; 출수율 범위 밖은 422 OUT_OF_RANGE)',
     Expected='-1·100.1은 422(코드 OUT_OF_RANGE; 순수 함수 heading_rate_issue 는 문제를 반환), 0·100은 허용')
for tc in ('GROW-01-02', 'GROW-03-01', 'GROW-04-01'):
    setf(tc, 'ADR-0056(측정값 최소 1개)·ADR-0078; 본문 예가 측정값 없이 작형·단계·조사일만 있어 자기 규칙과 모순; RESULT-WO-401 §5-2', '정정',
         f'{C}(WO-416; 정상 본문 예에 측정값 1개 추가)',
         Steps=rep("observed_date: '2027-05-10'}", "observed_date: '2027-05-10', plant_height_cm: 12} (측정값 7종 중 최소 1개 필수)"))

# ---- 4. pest (FR-PEST) --------------------------------------------------------------------------------------------------------
setf('PEST-01-13', 'API명세 Extended POST /pest-logs·DDL(occurred_date)·RESULT-WO-402 §5-1; 알 수 없는 필드는 400', '정정',
     f'{C}(WO-416; 필드명 occurred_at -> occurred_date)',
     Steps=rep('{occurred_at, crop_cycle_id', '{occurred_date, crop_cycle_id'))
setf('PEST-01-01', 'severity_level ∈ LOW/MEDIUM/HIGH(ADR-0056, DB CHECK)·ADR-0159(작형 ID 는 합성 문자열, UUID 아님); 본문 예 severity_level 자리표시값은 CHECK 위반; RESULT-WO-402 §5-1·2', '정정',
     f'{C}(WO-416; 본문 예 severity_level 을 유효값으로)', Steps=rep("severity_level: '테스트'", "severity_level: 'MEDIUM'"))
PH = 'API명세 Extended POST /pest-logs/{id}/photos(multipart: file 이미지, description, channel MOBILE|PC); 본문 예의 자리표시값은 형식 위반; RESULT-WO-402 §5-2'
setf('PEST-01-07', PH, '정정', f'{C}(WO-416; 본문 예를 이미지 파일·유효 채널로)',
     Steps=rep("{file: '테스트', description: '테스트', channel: '테스트'}", "{file: <JPEG 이미지>, description: '병반 사진', channel: 'MOBILE'} (multipart/form-data)"))
setf('PEST-01-08', PH, '정정', f'{C}(WO-416; multipart 정상 본문 기준)',
     Steps="정상 본문 {file: <JPEG 이미지>, description: '병반 사진', channel: 'MOBILE'} (multipart/form-data) 에서 ① 필수 필드를 하나씩 제거(file, description, channel) ② 형식·범위 위반 값 대입(file='' (빈 문자열) 또는 이미지가 아닌 파일; description='' (빈 문자열); channel='' (빈 문자열) 또는 MOBILE·PC 외 값)")
setf('PEST-04-09', 'RESULT-WO-402 §5-3: DDL 18 시드에는 후보코드 RICE-DISEASE-* 가 없다(PEST_TYPE 시드: 대분류 2 + 상세 9); Core 코드 관리 API 재사용(FR-MASTER-03)', '정정',
     f'{C}(WO-416; 후보코드를 DRAFT 로 등록 후 APPROVED 로 정식화하는 흐름으로 명시)',
     Steps='시드된 PEST_TYPE 조회(대분류 병/충 2 + 상세 9) / POST /code-details 로 후보코드(DRAFT)를 PEST_TYPE 상세코드로 등록 → PATCH review_status=APPROVED',
     Expected='대분류 2·상세 9 조회, 후보코드는 정식(APPROVED) 상세코드로 전환되어도 detail_code 가 유지됨')

# ---- 5. disaster (FR-DISASTER) ------------------------------------------------------------------------------------------------
D = 'API명세 Extended §0.0.9·ADR-0104(재해 등록 증빙 1~5장은 multipart)·RESULT-WO-404 §5-2'
setf('DISASTER-01-05', D, '정정', f'{C}(WO-416; 등록은 multipart/form-data, 증빙 1~5장)',
     Steps="POST /disaster-logs 를 multipart/form-data 로 호출 — 본문 예: {crop_cycle_id: '<작형 ID>', disaster_detail_id: '<uuid>', start_date: '2027-05-10', damaged_area_m2: 100.0, evidence_photos: <JPEG 1~5장>} (JSON 본문은 400)")
setf('DISASTER-01-06', D, '정정', f'{C}(WO-416; multipart 정상 본문 기준, 증빙 0장·6장은 400)',
     Steps="정상 본문(multipart/form-data) {crop_cycle_id: '<작형 ID>', disaster_detail_id: '<uuid>', start_date: '2027-05-10', damaged_area_m2: 100.0, evidence_photos: <JPEG 1장>} 에서 ① 필수 필드를 하나씩 제거(crop_cycle_id, disaster_detail_id, start_date, damaged_area_m2, evidence_photos 1장 이상) ② 형식·범위 위반 값 대입(crop_cycle_id='not-a-uuid'; disaster_detail_id='not-a-uuid'; start_date='2027-13-40'; damaged_area_m2=-1 (또는 0); 증빙 6장; JSON 본문)")
setf('DISASTER-01-02', D + '·PATCH 는 crop_cycle_id 제외 부분 수정(명세 "위 필드(crop_cycle_id 제외) + reason"); 증빙은 별도 엔드포인트', '정정',
     f'{C}(WO-416; PATCH 본문 예에서 crop_cycle_id·evidence_photos 제외)',
     Steps="PATCH /disaster-logs/{id} 를 유효한 값으로 호출 — 본문 예: {disaster_detail_id: '<uuid>', start_date: '2027-05-10', damaged_area_m2: 100.0, reason: '테스트 사유'} (crop_cycle_id·증빙은 PATCH 대상이 아님; 알 수 없는 필드는 400)")
setf('DISASTER-01-03', 'PATCH 부분 수정 규칙(WO 공통, HARV-05-02 정정 선례)·RESULT-WO-404 §5-2; crop_cycle_id 는 PATCH 불가라 필수 제거 단계는 PATCH 의미와 모순', '정정',
     f'{C}(WO-416; PATCH 는 부분 수정: 필드 생략은 변경 없음, 형식 위반 400)',
     Steps="정상 본문 {disaster_detail_id: '<uuid>', start_date: '2027-05-10', damaged_area_m2: 100.0, reason: '정정'} 에서 ① reason 제거(또는 빈 문자열) ② 변경할 필드가 하나도 없는 본문 ③ 형식·범위 위반 값 대입(disaster_detail_id='not-a-uuid'; start_date='2027-13-40'; damaged_area_m2=-1 (또는 0); end_date < start_date; crop_cycle_id 포함) ④ 필드 하나만 보낸 정상 정정",
     Expected='① ② ③ 은 400 VALIDATION_FAILED(종료일<시작일은 422), field_errors 에 위반 필드·코드 포함, 데이터 변경 없음. ④ 는 200 이고 보내지 않은 필드는 변경 없음(필수 필드를 하나씩 제거하는 단계는 삭제 — POST /disaster-logs 의 DISASTER-01-06 이 증명)')
setf('DISASTER-01-12', D + '(증빙 추가는 multipart: file, description, channel)', '정정', f'{C}(WO-416; multipart 정상 본문 기준)',
     Steps="정상 본문(multipart/form-data) {file: <JPEG 이미지>, description: '피해 현장', channel: 'MOBILE'} 에서 ① 필수 필드를 하나씩 제거(file, description, channel) ② 형식·범위 위반 값 대입(file='' (빈 문자열) 또는 이미지가 아닌 파일; description='' (빈 문자열); channel='' (빈 문자열) 또는 MOBILE·PC 외 값)")
setf('DISASTER-01-18', 'ADR-0176 §2(후행 결정: 현장작업자의 금액 전송은 403)·ADR-0180 §3·RESULT-WO-404 §5-2(명세 §0.0.9 의 422 와 케이스의 "무시/403" 중 403 확정)', '정정',
     f'{C}(WO-416; FIELD_WORKER 의 손실추정액 전송은 403 money_not_allowed)',
     Steps='FIELD_WORKER 가 estimated_loss_amount 포함 POST(등록)·PATCH(정정) / FIELD_WORKER GET 응답',
     Expected='손실추정액을 보내면 403 PERMISSION_DENIED(field_errors[estimated_loss_amount].code=money_not_allowed, 데이터 저장 없음; 무시·422 가 아님), GET 응답에는 손실추정액 키가 없음, FARM_OWNER·FARM_MANAGER 는 기록·조회 가능')

# ---- 6. storage (FR-STORE) ----------------------------------------------------------------------------------------------------
S = 'API명세 Extended §9(lot_code 자동 부여·location·unit·stored_at 선택)·RESULT-WO-407 §5-4'
setf('STORE-01-02', S, '정정', f'{C}(WO-416; 필수는 crop_cycle_id·initial_qty, 선택 생략은 201)',
     Steps="정상 본문 {crop_cycle_id: '<작형 ID>', lot_code: 'L-001', location: '창고 A', initial_qty: 100.0} 에서 ① 필수 필드를 하나씩 제거(crop_cycle_id, initial_qty) ② 형식·범위 위반 값 대입(crop_cycle_id='not-a-uuid'; lot_code='' (빈 문자열); location='' (빈 문자열); initial_qty=-1 (또는 0)) ③ 선택 필드 생략(lot_code, location, unit, stored_at)",
     Expected='① ② 는 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음. ③ 은 201 이고 lot_code 는 자동 부여(LOT-YYYYMMDD-NNN), unit 기본 kg, stored_at 기본 호출일')
setf('STORE-02-13', 'API명세 Extended §9: 재고 사건 생성은 POST /storage-lots/{id}/transactions(INBOUND·LOSS·ADJUSTMENT)·/transfers(TRANSFER), OUTBOUND 는 로트 배분 판매(POST /sales-logs allocations), DISPOSAL 은 POST /storage-lots/{id}/disposals(승인 후 반영); POST /inventory-txns 는 명세에 없음; RESULT-WO-407 §5-4', '정정',
     f'{C}(WO-416; 사건별 실제 엔드포인트로 명시)',
     Steps='INBOUND·LOSS·ADJUSTMENT: POST /storage-lots/{id}/transactions / TRANSFER: POST /storage-lots/{id}/transfers / OUTBOUND: 로트 배분 판매 POST /sales-logs(allocations) / DISPOSAL: POST /storage-lots/{id}/disposals 후 승인 각각',
     Expected='6유형(입고·출고·감모(LOSS)·폐기·이동·조정) 모두 기록, GET /storage-lots/{id}/transactions 에 유형별 구분, 허용 외 유형(transactions 의 txn_type 이 위 3종 밖)은 400')

# ---- 7. sales lots (FR-SALE-03) -----------------------------------------------------------------------------------------------
setf('SALE-03-11', 'API명세 Extended §6(로트 잔량 초과 409)·ADR-0180 §3(잔량 초과는 명세 기준 409, 합계 불일치·중복·무효 로트는 422)·RESULT-WO-409 §5-2; 후행 결정 우선', '정정',
     f'{C}(WO-416; 합계 불일치 422, 로트 잔량 초과 409)',
     Steps='① 합계 600 ≠ sold_qty 700 ② 같은 로트 중복 배분·다른 작형/취소된 로트 ③ 로트 A 잔량 500kg 에 700kg 배분(합계=판매수량)',
     Expected='① ② 는 422 VALIDATION_FAILED(allocations), ③ 은 409 CONFLICT(로트 잔량 초과, 부족 수량 안내), 모두 판매·재고 사건·배분 행 변경 없음')
setf('SALE-03-03', 'ADR-0055·API명세 Extended §6·RESULT-WO-409 §5-6: POST /sales-logs 본문 예는 Core 단순모델(로트 없음) 문구; 로트 작형은 allocations 필수', '정정',
     f'{C}(WO-416; 로트 모드 본문(allocations)과 Core 모드를 모두 명시)',
     Steps=rep("sold_at: '2027-05-10T09:00:00+09:00'}", "sold_at: '2027-05-10T09:00:00+09:00'} (로트 없는 작형: Core 단순모델) / 저장 로트가 있는 작형: 위 본문 + allocations: [{storage_lot_id: '<uuid>', allocated_qty: 100.0}] (배분 합계 = sold_qty)"),
     Expected=lambda s: s + ' / 로트 모드(FR-SALE-03): 로트별 OUTBOUND 재고 사건이 생성되고 응답에 allocations[]가 포함되며, 로트 있는 작형에서 allocations 없이 보내면 422(SALE-03-13)')
setf('SALE-03-04', 'RESULT-WO-409 §5-6: 로트 모드 본문의 allocations 항목 형식 위반도 검증 대상', '정정',
     f'{C}(WO-416; allocations 항목 형식 위반 단계 추가)',
     Steps=lambda s: s + ' ③ 로트 모드 본문의 allocations 항목 형식 위반(storage_lot_id=\'not-a-uuid\'; allocated_qty=0 (또는 -1); allocations=[])',
     Expected='400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음 (③ 의 allocations 항목 위반은 400 또는 422 VALIDATION_FAILED, 같은 오류 본문)')

# ---- 8. market risk (FR-RISK) -------------------------------------------------------------------------------------------------
RK = 'API명세 Extended v1.10 §12(POST /market-risks: risk_type CHECK·price_source_id 필수(HG-17)·risk_level 선택)·DDL CHECK·RESULT-WO-411 §5-5'
for tc in ('RISK-01-03', 'RISK-04-04'):
    setf(tc, RK, '정정', f'{C}(WO-416; 본문 예를 유효 값·출처 필수로)',
         Steps=rep("price_source: '테스트', internal_cost_per_kg: 100.0, target_price: 100000, risk_type: '테스트'}",
                   "price_source: '수기 입력(시장 조사)', price_source_id: '<승인된 출처 id>', internal_cost_per_kg: 100.0, target_price: 100000, risk_type: 'PRICE_DROP', risk_level: 'MEDIUM'}"))
setf('RISK-02-11', 'DDL CHECK(decision_action ∈ SELL_NOW·HOLD_STORAGE·PARTIAL_SALE·REVIEW_CONTRACT)·API명세 Extended §12; 케이스의 SPLIT_SALE 은 DB 값이 아님; RESULT-WO-411 §5-3', '정정',
     f'{C}(WO-416; 분할판매 값 SPLIT_SALE -> PARTIAL_SALE)',
     Steps=rep("decision_action:'SPLIT_SALE'", "decision_action:'PARTIAL_SALE'"),
     Expected='4가지 값(SELL_NOW·HOLD_STORAGE·PARTIAL_SALE·REVIEW_CONTRACT) 허용, 외 값(SPLIT_SALE 포함) 400, 이력·audit_log 기록')
setf('RISK-04-10', 'API명세 Extended v1.10(HG-19: 알림 수신자에 FARM_OWNER 포함)·ADR-0180 §3·RESULT-WO-411 §5-4(rules.ALERT_ROLES = SALES_MANAGER, FARM_MANAGER, FARM_OWNER); '
     '원문 "SM·FM 에게만"은 명세 v1.10 이전 문구', '정정', f'{C}(WO-416; 수신자 SM·FM·FO)',
     Title=lambda s: s.replace('판매·정산 담당자 또는 농장 관리자에게', '판매·정산 담당자·농장 관리자·농장 대표에게'),
     Steps='risk_level=HIGH 기록 후 GET /me/notifications (SALES_MANAGER·FARM_MANAGER·FARM_OWNER / FIELD_WORKER)',
     Expected='SALES_MANAGER·FARM_MANAGER·FARM_OWNER 각 1건(계정 구성원만), FIELD_WORKER 에게는 없음, 기준 미만은 알림 없음')

# ---- 9. data sources (FR-DATASRC) ---------------------------------------------------------------------------------------------
setf('DATASRC-02-02', 'DDL 18 시드(DATA_SOURCE_VIEW: FO·FM·SM·AM·CO·SA)·API명세 Extended §7(조회는 VIEW)·DATASRC-02-06(일반 사용자도 조회 가능)·W1 MASTER 케이스 정정 선례; RESULT-WO-410 §5-1', '정정',
     f'{C}(WO-416; 허용 FO·FM·SM·AM·CO·SA, 거부 FW·타 농가·무소속)',
     Preconditions=perm_pre('DATA_SOURCE_VIEW', ', 타 농가·무소속'))
DSB = 'API명세 Extended v1.10 §7·RESULT-WO-410 §5-2·3: PATCH 는 부분 수정(생략=변경 없음, 명시적 null·빈 문자열 400, 변경 0건 400); 본문 예 source_url 자리표시값은 URL 형식 검증(http(s))과 충돌'
setf('DATASRC-01-02', DSB, '정정', f'{C}(WO-416; PATCH 는 부분 수정: 생략은 변경 없음, null·빈 문자열·형식 위반 400)',
     Steps="정상 본문 {license_type: 'PUBLIC_OPEN', usage_scope: '내부 참고', checked_at: '2027-05-10', restriction_note: '출처 표기 필수', reason: '정정'} 에서 ① 필드를 하나씩 생략(license_type, usage_scope, checked_at, restriction_note) ② 명시적 null·빈 문자열 대입(license_type=null; usage_scope='' (빈 문자열); checked_at=null; restriction_note='' (빈 문자열)) ③ 형식·범위 위반 값 대입(checked_at='2027-13-40'; review_status 가 4값 외; 허용되지 않은 필드) ④ 변경할 필드가 하나도 없는 본문",
     Expected='① 은 200 이고 생략한 필드는 변경 없음(필수 제거 의미가 아님). ② ③ ④ 는 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터·감사 로그 변경 없음')
setf('DATASRC-01-04', 'API명세 Extended v1.10 §7·RESULT-WO-410 §5-3: source_url 은 http(s) URL(host 필수), 본문 예 자리표시값(테스트)은 형식 위반', '정정', f'{C}(WO-416; 본문 예 source_url 을 유효 URL 로)',
     Steps=rep("source_url: '테스트'", "source_url: 'https://www.data.go.kr/example'"))
setf('DATASRC-01-05', 'API명세 Extended v1.10 §7 POST 필수 강화(source_org·source_name·source_url(http(s))·license_type·usage_scope·checked_at·restriction_note)·RESULT-WO-410 §5-3', '정정',
     f'{C}(WO-416; 필수 7필드와 URL 형식 기준)',
     Steps="정상 본문 {source_org: '기상청', source_name: '기상자료개방포털', source_url: 'https://data.kma.go.kr', license_type: 'PUBLIC_OPEN', usage_scope: '내부 참고', checked_at: '2027-05-10', restriction_note: '출처 표기 필수'} 에서 ① 필수 필드를 하나씩 제거(source_org, source_name, source_url, license_type, usage_scope, checked_at, restriction_note) ② 형식·범위 위반 값 대입(각 문자열 필드='' (빈 문자열); source_url='not a url' 또는 http(s) 외 스킴·host 없음; checked_at='2027-13-40')")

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
