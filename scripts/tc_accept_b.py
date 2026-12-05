# -*- coding: utf-8 -*-
"""수용기준(ACCEPT) 구체 케이스 — 배치 B: 작업일지·자재·인력·장비·비용·수확"""
ACC = {}

ACC["FR-WORK-01"] = [
    ("BE", "작형·작업유형을 선택해 작업일지 등록", "FIELD_WORKER: POST /work-logs {crop_cycle_id, work_code_id, log_date:'2027-05-10'}", "201, work_log 저장, 작성자=요청자. 작형·작업유형 누락은 400"),
    ("FE", "모바일 작업일지 입력(1분 이내 목표)", "SCR-WORK-M-01에서 작형·작업유형 선택 후 저장", "저장 완료 안내, 목록에 즉시 표시"),
    ("BE", "다른 농가 작형·본인 배정 밖 필지에는 등록 불가", "배정되지 않은 작형으로 POST", "403"),
]
ACC["FR-WORK-02"] = [
    ("BE", "작업량·투입자재·비용·사진·메모를 한 번에 기록", "POST /work-logs {actual_qty, details(메모)} + POST /work-logs/{id}/materials, /labor, /equipment, /photos", "하위 기록이 같은 work_log에 연결되어 GET /work-logs/{id}에 함께 조회됨"),
    ("BE", "작업량 음수·형식 오류 거부", "actual_qty=-1 / 'abc'", "400 field_errors[actual_qty]"),
]
ACC["FR-WORK-03"] = [
    ("FE", "오프라인 임시 저장 → 연결 회복 시 자동 동기화", "모바일 PWA 오프라인에서 작업일지+자재 1행+인력 1행 저장 → 네트워크 복구", "로컬에 임시저장 표시, 복구 후 자동 전송되어 서버에 work_log 1건+하위 2행, 동기화 상태 '완료'"),
    ("BE", "동기화 API로 일괄 수신", "POST /work-logs/sync {items:[{client_temp_id,...}]}", "항목별 결과(성공/중복/충돌) 반환, 하위 자재·인력·장비 기록 포함 저장"),
    ("FE", "사진은 별도 큐로 업로드", "오프라인에서 사진 첨부 → 복구", "작업일지 동기화와 별개로 사진 업로드 큐가 진행되고 실패 시 재시도 표시"),
]
ACC["FR-WORK-04"] = [
    ("BE", "사용자·작형·작업일·작업유형·임시식별자 기준으로 중복 검증", "같은 client_temp_id·사용자·작형·작업일·작업유형으로 sync 2회", "두 번째는 중복으로 판정되어 새 행 없음(멱등)"),
    ("BE", "서버 데이터와 상충하면 관리자 검토로 이관", "서버에서 먼저 수정된 작업일지에 오프라인 수정본 sync", "sync_status='CONFLICT', sync_conflict_data에 오프라인 값 보관, 자동 덮어쓰기 없음"),
    ("BE", "관리자 충돌 해결", "FARM_MANAGER: POST /work-logs/{id}/resolve-conflict {resolution:'SERVER'|'CLIENT'}", "선택한 값으로 확정, 이력과 audit_log 기록, 비관리자는 403"),
]
ACC["FR-WORK-05"] = [
    ("BE", "작업계획과 작업일지 연결·계획 대비 실적 비교", "계획 1건에 작업일지 2건 연결 후 GET /work-logs?crop_cycle_id=&log_date=&sync_status=", "계획 대비 실적(계획 1 : 실적 2) 연결 정보가 응답에 포함, 연결 없는 일지는 계획 외로 구분"),
    ("FE", "계획 대비 실적 화면", "SCR-WORK-01/SCR-PLAN-01에서 계획·실적 비교 확인", "계획량·실적량·달성률 표시"),
]
ACC["FR-WORK-06"] = [
    ("BE", "관리자·대표자가 자기 계정 범위의 작업일지 조회·수정", "FARM_MANAGER: PATCH /work-logs/{id} {details, reason} (본인 농가 / 다른 농가)", "본인 농가 200, 다른 농가 403, 사유 없으면 400"),
    ("FE", "PC 작업일지 화면에서 수정", "SCR-WORK-01에서 행 선택 → 수정 → 사유 입력 → 저장", "수정 반영, 이력 화면에 전후 값 표시"),
]
ACC["FR-WORK-07"] = [
    ("BE", "현장 작업자는 본인 작성분을 해당 월 마감 전까지 수정", "FIELD_WORKER: 본인 일지 PATCH / 타인 일지 PATCH / 마감 월 일지 PATCH", "본인 200, 타인 403, 마감 월 409 CLOSED_PERIOD"),
]
ACC["FR-WORK-08"] = [
    ("BE", "수정 시 변경 전/후 값·수정자·수정일시·사유를 이력으로 기록", "작업일지 수정 3회 후 GET /work-logs/{id}/history", "3건, 각 행에 changed_field·before_value·after_value·changed_by·changed_at·change_reason"),
    ("BE", "사유 없는 수정은 거부", "reason 생략 PATCH", "400, 이력·본문 불변"),
]
ACC["FR-WORK-09"] = [
    ("BE", "마감된 작업일지 수정은 일반 권한으로 거부하고 재오픈 안내", "2027-03 월마감 후 해당 월 작업일지 PATCH (FARM_MANAGER)", "409 CLOSED_PERIOD, 메시지에 재오픈 절차(요청→대표자 승인) 안내, 데이터 불변"),
    ("BE", "재오픈 승인 후에는 수정 가능", "재오픈 요청→승인 후 PATCH", "200, audit_log에 재오픈·수정 기록"),
]
ACC["FR-WORK-10"] = [
    ("BE", "사진은 최대 5장, jpeg·png·heic, 장당 10MB 이하", "work_log에 사진 5장 업로드 후 6번째 / .gif / 11MB 파일", "5장까지 201, 6번째 409, gif 400, 11MB 400"),
    ("BE", "마감 전 본인 일지의 사진만 사유를 적어 취소, 취소 사진은 기록으로 남음", "POST /work-logs/{id}/photos/{photo_id}/cancel {reason} (본인/타인/마감 후/사유 없음)", "본인 200(cancelled_at 기록·GET photos 기본 목록에서 제외), 타인 403, 마감 후 409, 사유 없음 400. 물리 삭제 없음"),
    ("BE", "파일 조회는 연결 레코드의 권한 검사 후", "GET /files/{file_id} (권한 있는 역할 / 다른 농가 사용자)", "200 / 403 또는 404, 정적 공개 경로 없음"),
    ("FE", "PC/모바일 사진 첨부 UI", "SCR-WORK-01 사진 보기 모달 / SCR-WORK-M-01", "채널(MOBILE/PC) 배지 표시, PC 채널 3장 초과 시 안내(ADR-0150)"),
]
ACC["FR-MATERIAL-01"] = [
    ("BE", "작업일지에 사용 자재 종류·사용량 기록", "POST /work-logs/{id}/materials {material_type:'FERTILIZER', material_name, quantity:20, unit:'kg'}", "201, material 투입 저장, quantity ≤ 0 은 400"),
    ("FE", "모바일에서 자재 행 추가", "SCR-WORK-M-01에서 자재 행 추가 후 저장", "작업일지에 자재 행 표시"),
]
ACC["FR-MATERIAL-02"] = [
    ("BE", "자재 유형별 상세정보(성분비·방제대상·희석배율)를 공통 투입 기록에 연결", "농약 자재 투입 + 방제대상·희석배율 / 비료 투입 + 성분비", "fertilizer_detail·pesticide_detail이 해당 투입 행에 연결되어 조회, 유형이 다른 상세정보 첨부는 400"),
]
ACC["FR-MATERIAL-03"] = [
    ("UT", "자재비 = 실제 거래단가 우선, 없으면 표준단가", "사용 10kg: 거래단가 1,200원 / 거래단가 없음+표준단가 1,000원", "12,000원 / 10,000원, 단가 출처(ACTUAL/STANDARD) 구분 표시"),
    ("UT", "현금기준은 구매일, 경영원가기준은 사용일에 인식", "2027-04-01 구매 100,000원, 2027-05-10 사용분 40,000원", "현금기준: 4월에 100,000원, 경영원가: 5월에 40,000원"),
    ("BE", "자재 원가 집계 조회", "GET /materials/cost-summary?crop_cycle_id=", "현금/경영원가 기준별 합계와 단가 출처 구분 응답"),
]
ACC["FR-MATERIAL-04"] = [
    ("BE", "구매·입고·재고 수량 관리", "POST /materials/stock {입고 100kg} → 사용 30kg 투입 → GET /materials/stock?farm_business_id=&material_type=&material_name_key=", "재고 70kg, 입출고 이력 조회"),
    ("BE", "재고 이력은 정정/취소로만 변경(물리 삭제 없음)", "사용 기록 수량 정정 후 재고", "재고 재계산(FR-MATERIAL-07)"),
]
ACC["FR-MATERIAL-05"] = [
    ("BE", "대분류는 SEED·FERTILIZER·PESTICIDE·OTHER 4종 고정", "material_type 'MACHINE' 등 4종 외 값으로 투입", "400, 4종은 201"),
    ("BE", "상세 자재명은 자유 텍스트 + 정규화 품목 키 저장", "material_name '요소비료 (46%)' 등록", "원문과 정규화된 material_name_key가 함께 저장되어 안전재고 비교에 쓰임"),
]
ACC["FR-MATERIAL-07"] = [
    ("BE", "마감 전 자재 사용 기록(수량·단위·단가)을 사유와 함께 정정", "PATCH /material-usages/{id} {quantity:15, reason}", "200, 자재비와 재고 차감 수량이 함께 재계산, audit_log 전후값"),
    ("BE", "잘못 추가된 행은 수량 0으로 정정하고 새 행을 추가", "quantity=0 PATCH 후 새 행 POST", "0 행은 비용·재고에 영향 없음, 새 행 반영"),
    ("BE", "마감 월은 거부", "마감 월 기록 PATCH", "409 CLOSED_PERIOD"),
]
ACC["FR-MATERIAL-08"] = [
    ("BE", "안전재고 설정(대분류·정규화 품목 키·단위 기준)", "POST /materials/safety-stocks {material_type, material_name_key, unit:'kg', min_qty:50}", "201, 같은 키·단위 중복은 409"),
    ("BE", "사용으로 기준 미만이 되면 부족 알림", "재고 60kg, 20kg 사용 → 40kg(< 50)", "부족 알림 1건 생성(notification_log), 이미 부족 상태에서 추가 사용 시 중복 폭주 없음"),
    ("BE", "단위가 기준과 다르면 판정하지 않고 표시", "기준 kg, 사용 단위 포대", "판정 보류 + '단위 불일치' 표시, 알림 없음"),
]
ACC["FR-LABOR-01"] = [
    ("BE", "인력 유형(자가/가족/고용/외주)과 작업시간 또는 작업일수 기록", "POST /work-logs/{id}/labor {labor_type:'HIRED', paid_yn:true, work_hours:8}", "201, 4가지 유형 모두 허용, 허용 외 유형 400, 시간·일수 둘 다 없으면 400"),
]
ACC["FR-LABOR-02"] = [
    ("UT", "인건비 = 작업시간(일수) × 인력단가", "고용 2일 × 일당 150,000원 / 8시간(하루 8시간 기준)", "300,000원 / 150,000원"),
    ("BE", "인건비 집계 조회", "GET /labor/cost-summary?crop_cycle_id=", "유형별·기준별 인건비 합계"),
]
ACC["FR-LABOR-03"] = [
    ("UT", "무급 자가·가족노동의 현금/경영원가 기준 구분", "자가노동 1일, 표준단가 120,000원, 무급", "현금기준 0원(또는 0 처리), 경영원가기준 120,000원"),
    ("BE", "유급 고용은 두 기준이 같다", "고용 1일 150,000원 유급", "현금=경영원가=150,000원"),
]
ACC["FR-LABOR-04"] = [
    ("BE", "표준 일당 기준 관리", "POST /labor/standard-rates {labor_type:'FAMILY', standard_daily_rate:120000, effective_start_date:'2027-01-01'} → GET", "201, 유효기간이 겹치면 409"),
    ("BE", "농장 관리자 권한(LABOR_MANAGE)만 변경", "FIELD_WORKER 로 POST", "403"),
]
ACC["FR-LABOR-05"] = [
    ("BE", "마감 전 인력 투입 기록 정정 및 인건비 재계산", "PATCH /labor-usages/{id} {work_days:2, unit_rate_amount:150000, reason}", "200, 현금/경영원가 인건비 재계산, audit_log 전후값, 사유 없으면 400, 마감 월 409"),
]
ACC["FR-LABOR-06"] = [
    ("BE", "표준일당 변경은 새 적용시작일 단가 등록, 직전 단가 종료일 자동 설정", "기존 120,000(2027-01-01~) 에서 POST 130,000 effective_start_date 2027-07-01", "기존 단가 effective_end_date=2027-06-30 자동 설정, 기존 단가 값 불변"),
    ("BE", "과거 인건비 계산은 과거 단가 유지", "2027-05 작업 인건비 조회", "120,000원 단가 기준 그대로, 7월 이후 작업은 130,000원"),
    ("BE", "단가 종료", "POST /labor/standard-rates/{id}/end {end_date, reason}", "종료일 기록, audit_log, 사유 없으면 400"),
]
ACC["FR-LABOR-07"] = [
    ("UT", "일당(DAY)·도급(JOB) 구분과 시간→일수 환산", "농장 하루 환산 시간 8, 시간 입력 4 → 일수 / 도급 JOB 금액 500,000", "0.5일, 도급은 금액 그대로"),
    ("UT", "도급은 현금·경영원가 기준이 같고 표준 단가 대상이 아님", "도급 500,000원 + 표준단가 존재", "현금=경영원가=500,000, 표준단가 미적용"),
    ("BE", "농장 설정의 하루 환산 시간 변경 반영", "farm_business.labor_hours_per_day=6 으로 변경 후 신규 입력", "신규 입력은 6시간 기준 환산, 과거 입력 불변"),
]
ACC["FR-EQUIP-01"] = [
    ("BE", "장비의 보유/임차 여부와 사용시간(또는 사용면적) 기록", "POST /work-logs/{id}/equipment {equipment_code_id, ownership_type:'OWNED', usage_hours:3}", "201, 보유/임차 둘 다 허용, 사용시간·면적 둘 다 없으면 400"),
    ("BE", "장비 코드는 필수이며 장비명은 서버가 채움", "equipment_code_id 없이 POST / 직접 equipment_name 입력", "422(코드 필수), equipment_name은 코드 명칭으로 자동 설정"),
]
ACC["FR-EQUIP-02"] = [
    ("UT", "장비비 계산 기준 선택(사용시간/작업면적/임차단가)", "사용 3시간×30,000원 / 작업 5,000㎡×단가 / 임차 단가 직접", "각 기준에 맞는 금액, 선택하지 않은 기준은 영향 없음"),
    ("BE", "장비비 집계 조회", "GET /equipment/cost-summary?crop_cycle_id=", "기준별 장비비 합계"),
]
ACC["FR-EQUIP-03"] = [
    ("BE", "보유 장비의 감가상각·연료비·수리비·보험료를 임차료와 구분 집계", "POST /cost-logs 로 비용 하위 상세코드(DEPRECIATION_COST/FUEL_COST/REPAIR_COST/INSURANCE_COST/EQUIPMENT_RENTAL_COST, ADR-0053) 각각 입력 후 GET /equipment/cost-summary?equipment_code_id=&period_from=&period_to=", "5개 항목이 별도 행으로 집계, 임차료는 보유 장비 비용과 섞이지 않음"),
    ("BE", "장비별 사용 이력 조회", "GET /equipment-usages?equipment_code_id=&period_from=&period_to=", "기간 내 사용 이력만 반환"),
]
ACC["FR-EQUIP-05"] = [
    ("BE", "장비를 대분류(유형)와 상세코드(개별 장비)로 관리", "POST /code-details (category=EQUIPMENT_TYPE) 후 투입에서 선택", "투입 시 상세코드 필수, 코드 없는 장비 입력 422"),
]
ACC["FR-EQUIP-06"] = [
    ("BE", "장비 대분류(COMMON/RICE_SPECIFIC)와 7종 상세코드 확정", "GET /code-details?category_id={EQUIPMENT_TYPE}", "TRACTOR/DRONE/CULTIVATOR/TRUCK/TRANSPLANTER/COMBINE/DRYER 7종, 대분류는 COMMON·RICE_SPECIFIC"),
]
ACC["FR-EQUIP-07"] = [
    ("BE", "마감 전 장비 사용 기록 정정 및 장비비 재계산", "PATCH /equipment-usages/{id} {ownership_type, usage_hours:4, unit_rate_amount, reason}", "200, 장비비 재계산, audit_log, 사유 없으면 400, 마감 월 409"),
]
ACC["FR-COST-01"] = [
    ("BE", "자재비·인건비·장비비 등 비용 항목별로 작형 단위 집계", "투입 3종 생성 후 GET /cost-logs?crop_cycle_id=", "자재·인력·장비 비용이 cost_origin으로 구분되어 작형 합계와 일치"),
    ("BE", "현금/경영원가 기준별 집계, 포함 항목표 준수", "GET /cost-logs/summary?crop_cycle_id=&basis=CASH / MANAGEMENT", "기준별 합계가 포함 항목표(ADR-0098)대로 다름(예: 자가노동은 경영원가에만)"),
    ("BE", "취소된 비용은 집계 제외", "비용 행 취소 후 집계", "합계에서 제외"),
]
ACC["FR-COST-02"] = [
    ("BE", "특정 작형에 직접 발생한 비용은 해당 작형에 직접 귀속", "투입 생성 시 자동 생성된 cost_log 확인", "cost_origin='DIRECT', crop_cycle_id가 투입 대상 작형으로 설정"),
]
ACC["FR-COST-03"] = [
    ("UT", "공동비용 배분 기준(면적·기간·사용량)", "공동비용 1,000,000원을 작형 A(2,000㎡)·B(3,000㎡) 면적 배분", "A 400,000 / B 600,000, 합계=총액(반올림 잔차는 규칙대로 한쪽에 귀속)"),
    ("BE", "배분 등록", "POST /cost-logs/allocations {amount, basis:'AREA', target_crop_cycle_ids:[A,B]}", "201, 대상 작형마다 cost_log 행 + allocation_group_id 동일, Idempotency-Key 필수"),
]
ACC["FR-COST-04"] = [
    ("BE", "보조금 3유형 분류", "POST /cost-logs/subsidies {subsidy_type_code:'OPERATING_OFFSET'|'INCOME_OFFSET'|'ASSET_INVESTMENT', amount}", "운영비 보전형은 해당 비용항목에서 직접 차감, 소득 보전형은 기타수익, 자산성 투자는 손익 제외+별도 표시"),
    ("UT", "유형별 손익 영향", "비용 1,000,000원, 보조금 300,000원(유형별)", "운영비 보전: 순비용 700,000 / 소득 보전: 비용 1,000,000+기타수익 300,000 / 자산성: 손익 불변, 별도 표시"),
    ("BE", "보조금 유형별 손익 반영 결과가 profit-summary에 노출", "운영비 보전 300,000 / 소득 보전 500,000 / 자산성 투자 2,000,000 등록 후 GET /crop-cycles/{id}/profit-summary", "subsidy_breakdown{operating_offset_amount:300000, income_offset_amount:500000, asset_investment_amount:2000000}, total_cost_amount는 운영비 보전분을 뺀 값, 순이익 = 총매출 + 500,000 − 총비용, 자산성 투자는 손익에 포함되지 않음"),
]
ACC["FR-COST-05"] = [
    ("BE", "금액은 실제 지급/수취 총액 기준으로 기록, 부가세 정밀처리는 없음", "POST /cost-logs {amount:110000} (VAT 구분 필드 전송)", "총액 110,000 그대로 저장, 과세/면세 구분·공제 필드는 받지 않음(미지원 필드는 400 또는 무시)"),
]
ACC["FR-COST-06"] = [
    ("BE", "임대 필지 임차료를 LAND_RENT_COST로 작형 비용에 반영", "임대 필지 계약(임차료) 기준 POST /cost-logs {cost_category, cost_detail_code_id(LAND_RENT_COST), amount, incurred_date}", "해당 작형 비용에 포함, 자가 소유 필지에는 반영되지 않음"),
]
ACC["FR-COST-07"] = [
    ("BE", "FARM_OWNER가 보조금 3유형 분류와 자유텍스트 명칭 등록", "FARM_OWNER: POST /cost-logs/subsidies {subsidy_name:'2027 친환경 직불', subsidy_type_code}", "201, 명칭 자유텍스트 저장, 3유형 외 400"),
    ("BE", "FARM_OWNER 외 역할은 등록 불가", "FARM_MANAGER 로 POST", "403 (정책 기준)"),
]
ACC["FR-COST-08"] = [
    ("BE", "수기 비용(보조금 포함)의 항목·금액·발생일을 마감 전 사유와 함께 정정", "PATCH /cost-logs/{id} {amount, incurred_date, reason}", "200, audit_log 전후값, 사유 없으면 400, 마감 월 409"),
    ("BE", "자동 생성된 비용은 직접 정정 불가(원천 사용 기록을 정정)", "투입에서 자동 생성된 cost_log에 PATCH", "409/400 + '원천 기록 정정' 안내"),
    ("BE", "취소", "POST /cost-logs/{id}/cancel {reason}", "집계에서 제외, 사유 없으면 400"),
]
ACC["FR-COST-09"] = [
    ("BE", "공동비용 배분 1건 단위 재배분(총액·기준·대상 작형 변경)", "PUT /cost-logs/allocations/{allocation_group_id} {amount:1200000, basis, target_crop_cycle_ids:[A]}", "같은 배분의 모든 행이 한 트랜잭션으로 재계산, 대상에서 빠진 작형(B) 행은 금액 0으로 남음"),
    ("BE", "대상 작형 중 하나라도 마감되었으면 거부", "작형 A 마감 후 재배분", "409 CLOSED_PERIOD, 전체 불변"),
    ("BE", "동시 수정·멱등", "오래된 updated_at / 같은 Idempotency-Key 재전송", "409 CONCURRENT_UPDATE / 최초 응답 반환"),
]
ACC["FR-HARV-01"] = [
    ("BE", "수확 사건 날짜마다 원물수확량·수분율 기록", "POST /harvest-logs {crop_cycle_id, harvest_date:'2027-10-15', raw_harvest_qty:5000, moisture_percent:21.5}", "201, 수분율은 0~100 범위 밖이면 400"),
]
ACC["FR-HARV-02"] = [
    ("BE", "동일 작형에 여러 날짜의 수확 기록 허용, 수확기간은 최소~최대일", "10/15, 10/18, 10/25 수확 3건 등록 후 GET /harvest-logs?crop_cycle_id=", "3건 모두 201, 작형 수확기간 10/15~10/25 집계"),
    ("BE", "취소된 수확은 기간·합계에서 제외", "10/25 건 취소 후 조회", "수확기간 10/15~10/18, 합계에서 제외"),
]
ACC["FR-HARV-03"] = [
    ("BE", "원물→건조후→가공후→상품→비상품→판매가능 단계 연결", "POST /harvest-logs {raw_harvest_qty 5000, dried_qty 4200, processed_qty 4000, marketable_qty 3800, non_marketable_qty 200}", "201, 판매가능수량 3,800 산출, 단계별 수량이 앞 단계를 넘으면 400"),
    ("UT", "단계 일관성 검증", "상품량+비상품량 > 가공후수량 / dried > raw", "거부(400)"),
]
ACC["FR-HARV-04"] = [
    ("BE", "수확량 0 이하 입력은 오류 안내", "raw_harvest_qty = 0, -1, -0.5 로 POST/PATCH /harvest-logs", "모두 400 field_errors[raw_harvest_qty]"),
    ("FE", "화면에서 오류 안내", "SCR-HARV-01/M-01 수확량 0 입력 후 저장", "필드 옆에 오류 메시지, 저장 안 됨"),
]
ACC["FR-HARV-05"] = [
    ("BE", "마감 전 수확 기록(수확일·단계별 수량·수분율) 사유와 함께 정정", "PATCH /harvest-logs/{id} {raw_harvest_qty:4800, reason}", "200, audit_log 전후값, 사유 없으면 400, 마감 월 409"),
    ("BE", "정정 후 판매가능수량 합계가 이미 판매된 수량보다 작아지면 거부", "판매가능 3,800 중 3,000 판매 상태에서 판매가능수량을 2,500으로 정정", "422/409 저장 거부, 데이터 불변"),
    ("BE", "취소", "POST /harvest-logs/{id}/cancel {reason} (이미 판매에 쓰인 수량 포함 시)", "판매된 수량을 침범하면 거부, 아니면 집계에서 제외"),
]
