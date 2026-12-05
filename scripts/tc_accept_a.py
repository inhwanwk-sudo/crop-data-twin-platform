# -*- coding: utf-8 -*-
"""수용기준(ACCEPT) 구체 케이스 — 배치 A: 기준정보·농장·작형·작업계획 (FR 문장을 구체값 시나리오로 분해)
형식: ACC[FR] = [(종류, 제목, 절차, 기대결과[, 사전조건]), ...]   종류: BE=IT 백엔드, FE=E2E 화면, UT=단위
"""
ACC = {}

ACC["FR-MASTER-01"] = [
    ("BE", "SYS_ADMIN이 작물 코드 등록·수정·비활성화", "SYS_ADMIN: POST /crops {crop_code:'RICE'} → PATCH /crops/{id} {name 수정} → 비활성화(is_active=false)", "각각 2xx. 비활성화 후 신규 작작형 선택 목록에서 제외, 기존 데이터는 그대로 조회"),
    ("BE", "작업코드·비용항목코드·단위코드도 같은 방식으로 관리", "POST /work-codes, POST /code-details(category=COST_CATEGORY, UNIT_TYPE) 후 PATCH", "코드값(detail_code)은 생성 후 수정 시도 시 400(불변), 이름·상태만 수정됨"),
    ("BE", "SYS_ADMIN 외 역할은 표준코드를 변경할 수 없다", "FIELD_WORKER·FARM_MANAGER 로 POST /crops", "403 PERMISSION_DENIED (CODE_MASTER_MANAGE 없음)"),
    ("FE", "코드 관리 화면에서 등록→수정→사용중지", "SCR-MASTER-01/02에서 코드 추가 → 이름 수정 → 사용중지(사유 입력)", "목록 갱신, 사용중지 행은 신규 선택 목록에서 사라지고 이력 화면에는 남음"),
]
ACC["FR-MASTER-02"] = [
    ("BE", "품종에 신뢰등급(A/B/C)·검토상태(DRAFT/REVIEWED/APPROVED/DEPRECATED)를 함께 저장", "POST /crops/{crop_id}/varieties {variety_name, confidence_level:'B', review_status:'DRAFT'}", "201, 응답에 두 값 포함. 허용 외 값('D', 'PENDING')은 400"),
    ("BE", "검토상태 전이 기록", "PATCH /varieties/{id} {review_status:'REVIEWED'} → 'APPROVED'", "각각 2xx, audit_log·이력에 전후 값 기록"),
    ("BE", "미확인 품종은 확정값처럼 표시되지 않는다", "DRAFT 품종을 GET /varieties/{id}", "응답에 confidence_level·review_status가 항상 포함(null 아님)"),
]
ACC["FR-MASTER-03"] = [
    ("BE", "외부데이터 출처 등록·조회(출처·라이선스·확인일·허용범위·제한사항)", "POST /data-sources {source_org:'농촌진흥청', source_name:'NCPMS', license_type, checked_at:'2027-01-10', usage_scope, restriction_note} → GET /data-sources", "201, 목록에 6개 필드 모두 노출. review_status 기본 PENDING_REVIEW"),
    ("BE", "DATA_SOURCE_MANAGE 없는 역할은 등록 불가, 조회는 DATA_SOURCE_VIEW", "FIELD_WORKER 로 POST / GET", "POST 403, GET 200"),
]
ACC["FR-MASTER-04"] = [
    ("BE", "코드 변경 이력 보존·과거 시점 값 추적", "code_detail 이름을 2회 PATCH(A→B→C) 후 GET /code-details/{id}/history", "이력 3건(생성+수정2), 각 행에 변경 전/후 값·변경자·시각, 시점별 코드값 확인 가능"),
    ("BE", "이력 조회에는 audit_log 재사용(전용 이력 테이블 없음)", "history 응답의 출처 확인", "audit_log(entity_type='code_detail') 기반 응답"),
]
ACC["FR-MASTER-05"] = [
    ("BE", "상세코드 값(detail_code)은 불변, 표시명만 변경", "PATCH /code-details/{id} {detail_code:'NEW'} / {detail_name:'신규표시명'}", "detail_code 변경은 400, detail_name 변경은 200"),
    ("BE", "과거 데이터는 원래 코드값을 유지하고 조회 시 최신 표시명을 참조", "코드 X로 작업일지 저장 → X의 표시명 변경 → 작업일지 조회", "작업일지의 코드값은 X 그대로, 표시명은 변경된 최신 이름"),
    ("BE", "DEPRECATED 코드는 신규 입력에서만 제외", "코드 X를 DEPRECATED로 변경 → 신규 작업일지 X 선택 / 기존 작업일지 조회", "신규는 400 또는 선택 목록 제외, 기존 이력 조회에는 계속 노출"),
]
ACC["FR-MASTER-06"] = [
    ("BE", "대분류 1 : 상세 N 구조 유지", "GET /code-categories?group=COST_CATEGORY → GET /code-details?category_id=", "상세코드 모두 category_id로 소속 대분류를 참조, 대분류 없는 상세코드 생성(POST /code-details)은 400"),
    ("FE", "코드 관리 화면에서 대분류 선택 후 상세코드 목록 표시", "SCR-MASTER-01에서 대분류 선택", "해당 대분류의 상세코드만 표시, parent_detail_id가 있는 계층은 들여쓰기로 표시"),
]
ACC["FR-MASTER-07"] = [
    ("BE", "FARM_OWNER 또는 SYS_ADMIN이 대분류 값 목록을 확정", "FARM_OWNER·SYS_ADMIN: POST /code-categories / PATCH /code-categories/{id}로 CROP_CATEGORY 3종, COST_CATEGORY 6종, UNIT_TYPE 7종 등록", "각각 2xx, 개수 3·6·7 조회됨"),
    ("BE", "그 외 역할은 거부", "FARM_MANAGER·ACCOUNT_MANAGER 로 같은 호출", "403"),
]
ACC["FR-MASTER-08"] = [
    ("BE", "벼 생육단계 코드 10개와 비용항목 코드 14개 시드 확정", "GET /code-details?category_id={GROWTH_STAGE}, {COST_DETAIL}", "생육단계 10개(유수형성기 포함, 정산기 제외), 비용항목 14개(품질검사비·포장비·운송비·기타비용 포함)"),
    ("BE", "정산기는 생육단계에 없다(crop_cycle.status와 중복)", "생육단계 목록에서 '정산기' 조회", "없음"),
]
ACC["FR-MASTER-09"] = [
    ("BE", "확장 대상 4개 작물 코드 등록", "POST /crops 로 ONION, GARLIC, SWEETPOTATO, PEPPER", "각각 201, 코드 중복 등록은 409/400"),
    ("BE", "등록만 가능하고 취소는 별도 경로", "POST /varieties/{id}/cancel 후 집계 확인", "취소된 품종은 목록·집계에서 제외, 물리 삭제 없음"),
]
ACC["FR-MASTER-10"] = [
    ("BE", "재배방식 코드 4종 관리", "POST /code-details 로 TRANSPLANT_GENERAL / TRANSPLANT_ECO / DIRECT_DRY / DIRECT_WET", "각각 201, 조회 시 4종 모두 노출"),
    ("BE", "잠정값 표시(TODO: FIELD_VALIDATION_REQUIRED)", "GET /code-details?category_id={재배방식} 응답 확인", "review_status가 DRAFT 등 잠정 표시로 구분됨(확정값처럼 표시되지 않음)"),
]
ACC["FR-FIELD-01"] = [
    ("BE", "필지 등록 시 위치·면적·토양유형·용수원·배수상태·주소·지번 기록", "POST /fields {name, location, address, lot_number, area_m2:3300, soil_type, irrigation_type, drainage_type:'GOOD', ownership_type:'OWNED'}", "201, 7개 항목 모두 저장·응답 포함. drainage_type은 GOOD/FAIR/POOR 외 값 400, 미입력 허용, area_m2 ≤ 0 이면 400"),
    ("BE", "FARM_MANAGER 이상이 등록하고 FIELD_WORKER는 불가", "FIELD_WORKER 로 POST /fields", "403"),
    ("FE", "필지 등록 화면", "SCR-FIELD-01 에서 신규 필지 입력 후 저장", "목록 맨 위에 새 필지 표시, 필수 항목 누락 시 항목별 오류 메시지"),
]
ACC["FR-FIELD-02"] = [
    ("BE", "필지 안에서 재배구획 등록·수정·취소", "POST /fields/{id}/plots {plot_code:'A', area_m2:6000} → PATCH /plots/{id} {area_m2, reason} → POST /plots/{id}/cancel {reason}", "201/200/200. plot_code는 필지 안에서 유일(중복 409, 취소된 코드는 재사용 가능), 수정·취소는 사유 필수(없으면 400), plot_code 변경 400"),
    ("BE", "구획 면적 합은 필지 면적 이하", "필지 12,345㎡에 구획 6,000 + 6,345 등록 후 100㎡ 추가", "마지막은 422(합계 초과), 합이 필지 면적과 같은 경우는 허용"),
    ("BE", "진행 중 작형이 있는 구획은 취소 불가", "구획에 PLANNED/IN_PROGRESS/HARVESTED 작형이 연결된 상태에서 POST /plots/{id}/cancel", "409, 작형이 없거나 종료된 구획은 200"),
    ("FE", "필지 화면의 재배구획 섹션", "SCR-FIELD-01 상세 패널에서 재배구획 추가·수정·취소", "목록 갱신, 면적 합 초과 시 필드 아래 오류, 진행 중 작형이 있는 구획의 취소 버튼은 비활성+사유 툴팁"),
    ("BE", "필지 취소는 삭제가 아님", "POST /fields/{id}/cancel {reason}", "cancelled_at 기록, 목록 기본 조회에서 제외, 사유 없으면 400"),
]
ACC["FR-FIELD-03"] = [
    ("BE", "소유 농장 변경이 과거 필지·작형 이력에 영향을 주지 않는다", "필지의 소유자/관리 주체 변경 후 과거 crop_cycle·작업일지·비용 조회", "과거 작형의 crop_cycle_id·집계값 불변, 변경은 새 이력으로 기록"),
    ("BE", "소유자 변경은 FARM_OWNER·SYS_ADMIN만, 새 소유자는 같은 계정의 활성 구성원", "PATCH /fields/{id} {owner_id, reason} — FARM_OWNER / SYS_ADMIN / FARM_MANAGER(FIELD_UPDATE 보유) / 다른 계정 사용자를 owner_id로 지정", "FARM_OWNER·SYS_ADMIN 200, FARM_MANAGER 403, 구성원이 아닌 사용자 422, 사유 없으면 400, audit_log 전후값"),
    ("BE", "소유자 변경이 과거 작형·비용 이력에 영향 없음", "소유자 변경 전/후 과거 작형의 crop_cycle_id·비용·손익 조회", "값 불변(작형은 field_id로만 필지를 참조)"),
    ("BE", "소유자 미지정 시 기본값은 계정 대표자", "owner_id 없이 POST /fields 후 조회", "owner_id = 계정 대표자의 user_id"),
]
ACC["FR-FIELD-04"] = [
    ("BE", "소유형태(소유/임대) 관리, 임대 필지는 계약 이력을 필지당 여러 건", "POST /fields/{id}/lease-contracts 2건(임대인·기간·임차료·갱신여부) 후 GET", "2건 모두 조회, 소유형태 OWNED→LEASED 전환 가능"),
    ("BE", "소유형태·계약정보 변경이 과거 작형 이력에 영향을 주지 않는다", "계약 PATCH 후 과거 작형의 비용·손익 조회", "과거 작형 집계 불변"),
    ("BE", "계약 종료일은 필수(기본안)이고 계약 취소는 사유와 함께", "POST /lease-contracts/{id}/cancel {reason}", "취소 행은 집계에서 제외, 사유 없으면 400"),
]
ACC["FR-FIELD-05"] = [
    ("BE", "필지코드는 농장 내 유일하며 생성 후 변경 불가", "같은 농장에서 field_code 'F01' 2회 등록 / 등록 후 PATCH", "두 번째 등록 409(또는 400), 변경은 400"),
    ("BE", "다른 농장에서는 같은 코드 사용 가능", "농장 B에서 'F01' 등록", "201"),
]
ACC["FR-CYCLE-01"] = [
    ("BE", "재배연도·필지·작물·품종·재배방식을 지정해 계획 단계로 작형 등록", "POST /crop-cycles {season_year:2027, field_id, crop_id, variety_id, cultivation_type}", "201, status='PLANNED', crop_cycle_id 응답 포함. 필수 항목 누락 시 400"),
    ("FE", "작형 등록 화면", "SCR-CYCLE-01에서 5개 항목 선택 후 저장", "계획 단계 작형이 목록에 표시됨"),
]
ACC["FR-CYCLE-02"] = [
    ("BE", "같은 연도·필지·작물·품종·재배방식 조합은 작형 순번으로 구분", "같은 조합으로 POST /crop-cycles 2회", "순번 0001, 0002로 구분되어 둘 다 201. 순번 중복(동시 요청 2건)은 한쪽만 성공"),
    ("UT", "작형 순번 채번 규칙", "기존 순번 0003까지 있을 때 다음 채번 / 취소된 작형이 있을 때", "다음은 0004, 취소된 작형의 순번은 재사용하지 않음(식별자 불변)"),
]
ACC["FR-CYCLE-03"] = [
    ("BE", "7개 상태 전이와 이력 보존", "POST /crop-cycles/{id}/transitions 로 PLANNED→IN_PROGRESS→HARVESTED→SETTLED→CLOSED, 별도 작형은 CANCELLED·FAILED", "각 전이 2xx, GET .../history에 전이 이력(시각·사유·행위자)"),
    ("BE", "허용되지 않은 전이는 거부", "PLANNED→SETTLED 직접 전이", "409 INVALID_STATE_TRANSITION"),
]
ACC["FR-CYCLE-04"] = [
    ("BE", "한 필지(재배구획)에 여러 작형 등록", "같은 필지에 작물이 다른 작형 2개(기간 겹치지 않게) 등록, 구획이 있으면 field_plot_id 지정", "둘 다 201, 필지별 작형 목록에 2건, 구획 지정 시 crop_cycle.plot_code가 구획 코드로 채워짐"),
]
ACC["FR-CYCLE-05"] = [
    ("BE", "동일 필지 내 작형 간 기간·면적 중복 검증", "같은 필지·구획에 기간이 겹치는 두 번째 작형 등록", "400/409(기간·면적 중복 사유 포함), 겹치지 않으면 201"),
    ("BE", "구획 지정 작형은 같은 구획 안에서만 중복 검증, 구획 면적 초과는 거부", "구획 A(6,000㎡)에 기간이 겹치는 작형 2개(각 4,000㎡) / 구획 B에 같은 기간 작형", "A의 두 번째는 409/422(면적 합 초과), 구획 B는 201"),
    ("UT", "기간·면적 중복 판정 경계값", "종료일=다음 작형 시작일 / 하루 겹침 / 면적 합이 필지 면적과 같음·초과", "경계 규칙대로 허용/거부(명세 기준)"),
]
ACC["FR-CYCLE-06"] = [
    ("BE", "실패·중단 작형은 삭제 없이 상태로 보존", "작형을 FAILED·CANCELLED로 전이 후 GET /crop-cycles?status=FAILED&field_id=", "목록에 보존되어 조회, 물리 삭제 경로 없음, 비용·작업 기록 조회 가능"),
]
ACC["FR-CYCLE-07"] = [
    ("BE", "목표수확량·목표수익은 선택 입력, 계획 확정 전까지 수정 가능", "POST 시 target_harvest_qty·target_revenue_amount 생략 / 입력 후 PLANNED에서 PATCH / IN_PROGRESS 이후 PATCH", "생략 가능 201, PLANNED에서는 200, 확정 이후는 409(또는 400)"),
    ("BE", "목표 미입력 작형의 편차는 '목표 미설정'", "목표 없는 작형의 profit-summary 조회", "target_gap 대신 '목표 미설정' 표시(FR-PROFIT-08)"),
]
ACC["FR-CYCLE-08"] = [
    ("UT", "crop_cycle_id 합성 규칙", "{재배연도}-{필지코드}-{작물코드}-{품종코드}-{재배방식코드}-{순번4} 로 2027, F01, RICE, SINDONGJIN, TRANSPLANT_GENERAL, 1", "'2027-F01-RICE-SINDONGJIN-TRANSPLANT_GENERAL-0001' 형식"),
    ("BE", "자동 생성되고 모든 영역에서 같은 식별자를 사용", "POST /crop-cycles 후 작업일지·비용·판매·손익 API에서 같은 crop_cycle_id 사용", "별도 UUID 없이 같은 문자열로 전 API가 연결됨"),
    ("BE", "핵심 속성 변경은 새 식별자 발급(기존 식별자 불변)", "필지·작물·품종 변경 시도 PATCH", "기존 crop_cycle_id 변경 거부(400), 새 작형 등록 경로로만 가능"),
]
ACC["FR-PLAN-01"] = [
    ("BE", "표준 작업코드 기준으로 예정일·목표량·예상비용·담당자를 가진 작업계획 수립", "POST /work-plans {crop_cycle_id, work_code_id, planned_date, target_quantity, expected_cost_amount, assignee_id}", "201, status='PLANNED', 5개 값 저장. 표준 작업코드가 아니면 400"),
    ("FE", "작업계획 등록 화면", "SCR-PLAN-02에서 작업코드·예정일·담당자 입력 후 저장", "캘린더/목록에 계획 표시"),
]
ACC["FR-PLAN-02"] = [
    ("BE", "계획일·담당자·목표량·예상비용 변경 시 이력 보존", "PATCH /work-plans/{id} 로 planned_date 변경 + reason → GET /work-plans/{id}/history", "history에 changed_field·before/after·reason·changed_by"),
    ("BE", "담당자 후보는 해당 작형 필지 배정자 중 FIELD_WORKER·FARM_MANAGER", "배정되지 않은 사용자 / ACCOUNT_MANAGER 를 assignee로 지정", "400 (후보 아님), 배정된 FIELD_WORKER는 200"),
    ("BE", "계획 취소는 삭제가 아님", "POST /work-plans/{id}/cancel {reason}", "status CANCELLED, 목록 기본에서 제외, 사유 없으면 400"),
]
ACC["FR-PLAN-03"] = [
    ("BE", "계획 없이 발생한 긴급·예외 작업을 별도 표시로 기록", "POST /work-logs {work_plan_id 없음, is_exception_work:true}", "201, 응답·목록에 '계획 외 작업' 표시, 계획 대비 실적 집계에서 별도 분류"),
]
ACC["FR-PLAN-04"] = [
    ("UT", "작업완료율·지연율·적기준수율 계산", "계획 10건: 완료 7(적기 5·지연 2), 미완료 3 — 지연 기준은 예정일 초과", "완료율 70%, 지연율 20%(분모 정의대로), 적기준수율 50%"),
    ("UT", "계획 0건·취소 계획 포함 경계", "계획 0건 / 취소 계획 2건 포함", "0건은 0 또는 N/A(0 나눗셈 오류 없음), 취소 계획은 분모에서 제외"),
    ("BE", "KPI 조회 API", "GET /work-plans/kpi?crop_cycle_id=", "세 지표와 분모 건수 포함"),
]
ACC["FR-PLAN-05"] = [
    ("BE", "실행 전 작업계획의 담당자 재할당", "POST /work-plans/{id}/reassign {new_assignee_id, reason}", "200, assignee_id 변경, work_plan_history에 changed_field='assignee_id'+reason"),
    ("BE", "이미 실행된(작업일지 있는) 계획이나 work_log 작성자는 변경되지 않음", "작업일지가 연결된 계획에 reassign / work_log 작성자 확인", "계획은 409, 기존 work_log의 작성자는 불변"),
]
ACC["FR-PLAN-06"] = [
    ("BE", "예정일이 지났는데 작업일지가 없으면 미진행으로 판단", "예정일 어제인 계획(작업일지 없음) / 작업일지 있음 → GET /work-plans/overdue", "없는 계획만 목록 포함, 응답에 지연 일수"),
    ("BE", "할당된 작업자에게 푸시 알림 제공", "미진행 판정 후 GET /me/notifications, PATCH /me/notifications/{id}/read", "담당자에게만 알림 1건 생성(중복 생성 없음), 읽음 처리 반영"),
    ("FE", "알림 화면과 푸시 설정", "SCR-NOTIF-01에서 알림 확인, SCR-NOTIF-M-02에서 푸시 구독/해제", "알림 목록 표시·읽음 전환, 구독 해제 가능"),
]
