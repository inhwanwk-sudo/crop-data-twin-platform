# -*- coding: utf-8 -*-
"""수용기준(ACCEPT) 구체 케이스 — 배치 D: Extended 도메인(생육·병해충·재해·품질·저장·외부데이터·시장위험)"""
ACC = {}

ACC["FR-GROW-01"] = [
    ("BE", "생육단계별 초장·분얼수·엽색·출수일 조사 결과를 사진과 함께 기록", "POST /growth-observations {crop_cycle_id, observed_date, growth_stage_detail_id, plant_height_cm:75.5, tiller_count:18} → POST .../photos", "201, 측정값 저장, 사진은 observation_photo로 연결(최대 5장·10MB)"),
    ("FE", "모바일 생육조사 입력", "SCR-GROW-M-01 입력 후 사진 첨부", "저장 후 PC 목록(SCR-GROW-01)에 표시"),
]
ACC["FR-GROW-02"] = [
    ("BE", "생육조사 결과를 수확·품질 예측의 참고자료로 연결", "GET /crop-cycles/{id}/growth-summary, GET /growth-observations?crop_cycle_id=", "작형별 생육 요약(단계별 최근 측정값)이 응답, 예측 확정값이 아니라 '참고' 표시"),
]
ACC["FR-GROW-03"] = [
    ("BE", "작형·조사일·생육단계와 측정값 최소 1개가 없으면 오류", "측정값 전부 없이 POST / 생육단계 없이 POST / 조사일 없이 POST", "모두 400 field_errors(누락 필드 지정)"),
    ("BE", "측정값 1개만 있어도 저장", "측정값 초장만 입력", "201"),
]
ACC["FR-GROW-04"] = [
    ("BE", "벼 생육단계별 필수 조사 항목 검증", "분기기: 분얼수 없이 / 유수형성기: 초장·엽색 없이 / 출수기: 출수일·출수율 없이 / 등숙기: 등숙상태·도복여부 없이 POST", "각각 400 필수 항목 오류, 항목을 채우면 201"),
    ("UT", "출수율은 0~100 범위", "-1, 0, 100, 100.1", "-1·100.1은 400, 0·100은 허용"),
]
ACC["FR-PEST-01"] = [
    ("BE", "병해충 발생일·필지·작형·병해충명·발생정도·피해면적·조치내용을 사진과 함께 기록", "POST /pest-logs {occurred_at, crop_cycle_id, pest_detail_id, severity_level:'MEDIUM', damaged_area_m2:500, action_taken} → POST .../photos", "201, severity는 LOW/MEDIUM/HIGH 외 값 400"),
    ("BE", "취소는 삭제가 아님", "POST /pest-logs/{id}/cancel {reason}", "집계에서 제외, 사유 없으면 400"),
    ("FE", "모바일 병해충 기록", "SCR-PEST-M-01 입력", "목록(SCR-PEST-01)에 표시"),
]
ACC["FR-PEST-02"] = [
    ("BE", "AI 조언을 참고용으로 표시하고 신뢰도·검토상태 함께 제공", "AI 조언 요청(LLM 스텁) 후 GET /ai-responses/{id}", "confidence_level, review_status, 면책 문구 포함, '참고용' 표시"),
    ("BE", "외부로 보내는 데이터는 허용 항목으로 제한(필지·재무·사용자 정보 제외)", "스텁이 수신한 요청 payload 검사", "병해충 증상·작물 정보 등 허용 항목만, 필지·재무·사용자 식별 키 없음"),
    ("BE", "요청자는 같은 조언을 검토할 수 없다", "요청자 본인 PATCH /ai-responses/{id}/review / 다른 권한자", "403 / 200"),
]
ACC["FR-PEST-03"] = [
    ("BE", "공식자료·농업기술센터 검토를 거치지 않은 농약·비료 수치는 확정값으로 표시하지 않음", "review_status=DRAFT/OFFICIAL_SOURCE_REQUIRED 응답 조회", "수치에 '미검토' 표시(확정값 아님), REVIEWED 후에만 확정 표시"),
    ("BE", "검토 처리", "PATCH /ai-responses/{id}/review {review_status:'REVIEWED'}", "상태 변경+audit_log, 검토 권한 없는 역할 403"),
]
ACC["FR-PEST-04"] = [
    ("BE", "병해충을 대분류(병/충)와 상세코드로 관리, 후보코드를 상세코드로 정식화", "POST /code-details (PEST_TYPE 병/충 2 + 상세 9) / PATCH 후보코드(RICE-DISEASE-*)", "대분류 2·상세 9 조회, 후보코드는 정식 상세코드로 전환(detail_code 유지)"),
]
ACC["FR-DISASTER-01"] = [
    ("BE", "재해유형·발생기간·피해면적을 사진과 함께 기록(진행 중이면 종료일 없음, 피해면적 필수, 증빙 1~5장)", "POST /disaster-logs {disaster_detail_id, start_date, damaged_area_m2:1200} → POST .../evidence-photos 1~5장", "종료일 없이 201, 피해면적 없으면 400, 사진 0장·6장은 거부, 1~5장 허용"),
    ("BE", "손실추정액은 FARM_OWNER·FARM_MANAGER만 기록, 현장 작업자에게는 노출하지 않음", "FIELD_WORKER가 estimated_loss_amount 포함 POST / FIELD_WORKER GET 응답", "손실추정액 필드는 무시/403, GET 응답에서 제외, FARM_MANAGER는 기록 가능"),
    ("BE", "재해 원인과 피해증상을 분리해 기록", "POST /disaster-logs {disaster_detail_id:TYPHOON, symptom_detail_id:LODGING, ...} / symptom_detail_id에 WEATHER 소속 코드(FLOOD)", "원인 TYPHOON + 증상 LODGING 저장·조회, WEATHER 소속 코드를 증상으로 지정하면 422, 증상 생략 허용"),
    ("FE", "재해 기록 화면", "SCR-DISASTER-M-01/SCR-DISASTER-01 입력, 사진 보기 모달", "손실추정액 입력칸은 FARM_OWNER·FARM_MANAGER에게만 표시"),
]
ACC["FR-DISASTER-02"] = [
    ("BE", "재해 기록을 손익분석의 손실 요인으로 연결", "GET /crop-cycles/{id}/disaster-loss, GET .../profit-summary", "loss_factors.disaster_estimated_loss_amount·추정 여부 표시, 순이익에서 다시 차감하지 않음(ADR-0055)"),
]
ACC["FR-DISASTER-04"] = [
    ("BE", "재해를 대분류와 상세코드로 관리, 후보코드(RICE-DISASTER-*) 정식화", "POST /code-details (DISASTER_TYPE) / PATCH 후보코드", "대분류·상세코드 조회, 후보코드가 정식 상세코드로 전환"),
]
ACC["FR-DISASTER-05"] = [
    ("BE", "재해 대분류(WEATHER/GROWTH_DAMAGE)와 상세 5종 확정", "GET /code-details?category_id={DISASTER_TYPE}", "대분류 2개, 상세 FLOOD/DROUGHT/TYPHOON/HEAT/LODGING 5종"),
]
ACC["FR-QUAL-01"] = [
    ("BE", "품질검사 결과(수분율·등급·완전미율 등)를 수확 기록과 연결해 등록", "FARM_MANAGER: POST /quality-tests {harvest_log_id, moisture_percent, official_grade_detail_id, whole_grain_rate}", "201, 수확 기록 연결, 수확 기록 없으면 400, 취소는 POST /quality-tests/{id}/cancel {reason}"),
]
ACC["FR-QUAL-02"] = [
    ("BE", "품질등급을 공식 표준규격 등급과 거래처 자체 등급으로 구분", "POST /quality-tests 에 official_grade_detail_id(공식 4단계) / buyer_grade_detail_id(거래처 등급)로 각각 등록", "두 체계 모두 등록·조회, 대분류가 다른 코드를 반대 필드에 넣으면 400"),
]
ACC["FR-QUAL-03"] = [
    ("UT", "상품화율 = 상품량 ÷ 총수확량, 불량률 = 비상품량 ÷ 총수확량", "총수확량 5,000kg(원물 기준), 상품 3,800, 비상품 200", "상품화율 76%, 불량률 4%, 분모는 harvest_log의 원물수확량"),
    ("BE", "작형 단위 조회", "GET /crop-cycles/{id}/quality-rates", "두 비율과 분모 포함, 수확 0건이면 null+사유, 취소 수확 제외"),
]
ACC["FR-QUAL-04"] = [
    ("BE", "품질등급 변경 시 이력 + 승인 절차", "변경 요청 후 GET /quality-grade-changes?status=PENDING → POST /quality-grade-changes/{history_id}/approve", "PENDING 이력 생성, 승인 후 quality_test 등급 갱신·approved_by/at 기록, reject는 사유 필수·등급 불변"),
    ("BE", "요청자는 자기 변경을 승인할 수 없다", "요청자 본인 approve", "403"),
    ("BE", "승인되어도 이미 등록된 판매 단가는 바뀌지 않음", "판매 등록 후 등급 변경 승인", "응답 affects_existing_sales=false, 기존 sales_log 단가 불변, 신규 판매부터 새 등급 단가"),
]
ACC["FR-QUAL-05"] = [
    ("BE", "품질등급을 대분류(공식/거래처 체계)와 상세코드로 관리", "POST /code-details (QUALITY_GRADE_SYSTEM)", "대분류 2(공식·거래처), 상세코드 등록·조회"),
]
ACC["FR-QUAL-06"] = [
    ("BE", "공식 등급 4단계 관리", "GET /code-details (OFFICIAL 소속)", "PREMIUM/GRADE1/GRADE2/SUBSTANDARD 4개"),
    ("BE", "정량 기준 미확인은 확정값으로 표시하지 않음", "review_status='DRAFT'인 등급 기준 조회", "'확인 필요(DRAFT)' 표시, 확정 전까지 판정 기준으로 쓰이지 않음"),
]
ACC["FR-STORE-01"] = [
    ("BE", "수확물을 저장 로트 단위로 입고 등록", "POST /storage-lots {crop_cycle_id, lot_code, initial_qty:1000, stored_at, location}", "201, INBOUND 사건 자동 생성, 로트 코드 중복 409, 수량 ≤ 0 400, 취소는 POST /storage-lots/{id}/cancel {reason}"),
]
ACC["FR-STORE-02"] = [
    ("BE", "입고·출고·감모·폐기·이동·조정 사건을 각각 구분하여 기록", "POST /inventory-txns 로 INBOUND/OUTBOUND/LOSS/DISPOSAL/TRANSFER/ADJUSTMENT 각각", "6유형(입고·출고·감모(LOSS)·폐기·이동·조정) 모두 기록, GET /storage-lots/{id}/transactions에 유형별 구분, 허용 외 유형 400"),
    ("BE", "재고는 사건 합으로 계산", "입고 1,000 → 출고 300 → 감모 50", "현재 재고 650"),
]
ACC["FR-STORE-03"] = [
    ("BE", "감모·폐기 수량을 판매가능수량 감소 및 손실로 손익분석에 반영", "감모 50kg·승인된 폐기 30kg 후 GET /crop-cycles/{id}/storage-loss, GET .../profit-summary", "판매가능수량이 80kg 감소, loss_factors에 storage_loss_qty·storage_loss_amount 표시, 순이익에서 재차감 없음"),
]
ACC["FR-STORE-04"] = [
    ("BE", "폐기는 사진·사유 증빙 1~5장, 승인 전에는 재고 차감 없음", "FIELD_WORKER: POST /inventory-txns {DISPOSAL, qty, reason} + evidence 1~5장 → 승인 전 재고 조회", "PENDING 상태로 등록, 재고 불변, 사진 0장·6장 거부"),
    ("BE", "FARM_OWNER·FARM_MANAGER 승인 후 재고 차감, 요청자는 자기 폐기 승인 불가", "요청자 본인 approve / FARM_MANAGER approve / reject {reason}", "403 / 200(재고 차감) / reject는 재고 불변"),
    ("BE", "승인 대기 목록", "GET /approvals/pending?type=DISPOSAL", "대기 폐기 건만, 권한 없는 역할은 403"),
]
ACC["FR-DATASRC-01"] = [
    ("BE", "외부 공공데이터의 출처·라이선스 유형·확인일·허용범위·제한사항 기록", "SYS_ADMIN: POST /data-sources {source_org, source_name, license_type, usage_scope, checked_at, restriction_note} → PATCH(재확인 결과)", "201/200, 변경은 reason 필수·audit_log, review_status 4값(PENDING_REVIEW/RESTRICTED_USE/APPROVED/PROHIBITED) 외 400"),
    ("FE", "외부데이터 소스 관리 화면", "SCR-MASTER-04에서 등록·검토상태 변경", "Extended 확장 필드(이용범위·확인일·제한사항)는 Extended 단계에서 활성, 사용 금지는 사유 입력 후 적용"),
]
ACC["FR-DATASRC-02"] = [
    ("BE", "라이선스가 제한된 외부데이터 사용 기능에 출처·검토상태 표시", "GET /data-sources, GET /data-sources/{id} (DATA_SOURCE_VIEW 권한)", "출처명·라이선스·검토상태 응답, 일반 사용자도 조회 가능"),
    ("FE", "출처 배지", "SCR-RISK-01/M-01 가격 출처 선택·표시", "선택한 출처에 배지(검토상태: 검토 대기/제한 사용/사용 가능/사용 금지), 사용 금지 출처는 선택 목록에서 제외"),
]
ACC["FR-RISK-01"] = [
    ("BE", "외부 시장가격과 내부 생산원가를 비교한 시장위험 판단 기록", "POST /market-risks {crop_cycle_id, market_price:2100, price_source_id, risk_type:'PRICE_DROP', risk_level}", "201, 내부 원가는 GET /crop-cycles/{id}/unit-cost 값 사용, 가격 출처 필수"),
    ("UT", "작형 단위는 작형 원가, 작물 단위는 생산량 가중평균 원가", "작형 A(원가 1,000원/kg·3,000kg), B(1,300원/kg·1,000kg)", "작물 단위 내부 원가 = (1,000×3,000 + 1,300×1,000)/4,000 = 1,075원/kg"),
    ("BE", "사용 금지 출처는 사용 불가", "PROHIBITED 출처로 price_source_id 지정", "400"),
]
ACC["FR-RISK-02"] = [
    ("BE", "판매 의사결정(즉시판매/저장유지/분할판매/계약검토)을 함께 기록", "PATCH /market-risks/{id} {decision_action:'SPLIT_SALE'}", "4가지 값 허용, 외 값 400, 이력·audit_log 기록"),
]
ACC["FR-RISK-04"] = [
    ("BE", "risk_level이 기준 이상이면 판매·정산 담당자 또는 농장 관리자에게 푸시 알림", "risk_level=HIGH 기록 후 GET /me/notifications (SALES_MANAGER·FARM_MANAGER / FIELD_WORKER)", "SALES_MANAGER·FARM_MANAGER에게만 알림 1건, FIELD_WORKER에게는 없음, 기준 미만은 알림 없음"),
    ("BE", "알림 읽음 처리", "PATCH /me/notifications/{id}/read", "읽음 반영"),
]
