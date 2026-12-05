# -*- coding: utf-8 -*-
"""수용기준(ACCEPT) 구체 케이스 — 배치 C: 판매·정산·손익·인증/권한/마감·동의·메뉴"""
ACC = {}

ACC["FR-SALE-01"] = [
    ("BE", "판매처·판매수량·단가·판매일을 등록, 판매채널은 코드 목록에서 필수", "POST /sales-logs {crop_cycle_id, buyer_name:'무안농협', sold_qty:1000, unit_price_amount:2500, sold_at:'2027-11-02', sales_channel:'AUCTION_MARKET'}", "201, sales_amount=2,500,000 계산, approval_status='PENDING'"),
    ("BE", "판매채널 코드 5종 외·누락은 거부, OTHER는 명칭 필수", "sales_channel 'AUCTION' / 누락 / OTHER 명칭 없음", "각각 422(코드 외), 400(누락), 400(명칭 필수). DIRECT/AUCTION_MARKET/WHOLESALE_MARKET/ONLINE/OTHER는 허용"),
    ("BE", "작형 지정 필수, Idempotency-Key 필수", "crop_cycle_id 누락 / 같은 키로 2회", "400 / 두 번째는 최초 응답 반환(판매 1건만 생성)"),
]
ACC["FR-SALE-02"] = [
    ("BE", "사전 주문·계약이 있으면 판매 등록에 주문 정보를 선택적으로 연결", "POST /sales-orders 후 POST /sales-logs {sales_order_id} / sales_order_id 없이", "연결 시 판매가 주문에 연결되어 조회, 없이도 201(선택 사항)"),
]
ACC["FR-SALE-03"] = [
    ("BE", "하나의 판매가 여러 저장 로트에서 물량을 배분해 판매", "로트 A(600kg)·B(500kg)에서 각각 400·300kg 배분으로 POST /sales-logs {allocations:[...]} (합계 700 = sold_qty)", "201, sales_lot_allocation 2행, 각 로트 OUTBOUND(예약) 차감"),
    ("BE", "배분 합계와 판매수량이 다르면 거부, 로트 재고 초과는 거부", "합계 600 ≠ sold_qty 700 / 로트 A 700kg 배분", "422"),
    ("BE", "수정·취소 시 재고 복원", "판매 취소 / 수정", "로트 재고가 예약 이전 상태로 복원"),
    ("BE", "저장 로트가 있는 작형은 반드시 로트 배분 판매", "로트가 있는 작형에서 배분 없이 판매 등록", "422(ADR-0055)"),
]
ACC["FR-SALE-04"] = [
    ("BE", "판매·정산 담당자가 등록된 판매를 판매확정으로 승인", "SALES_MANAGER: POST /sales-logs/{id}/confirm", "200, approval_status='CONFIRMED', approved_by=요청자, audit_log"),
    ("BE", "판매 등록자 본인도 판매확정 가능, 정산확정은 다른 사용자", "등록자 A가 confirm → 같은 A가 settlement 확정 / B가 settlement", "confirm 200, A의 settlement 403, B는 200(BMD-0017)"),
    ("BE", "이미 확정·취소된 판매는 다시 확정 불가", "confirm 2회 / 취소 후 confirm", "409 INVALID_STATE_TRANSITION"),
    ("BE", "승인 대기 목록", "GET /approvals/pending?type=SALES_CONFIRM", "권한 있는 사용자에게만 PENDING 판매 목록"),
]
ACC["FR-SALE-05"] = [
    ("UT", "채널별 순수익 비교", "직판 매출 3,000,000(수수료 0), 공판장 매출 4,000,000(수수료 400,000·운송 100,000)", "직판 3,000,000 / 공판장 3,500,000, 채널별 순수익 정렬"),
    ("BE", "채널 집계 조회", "GET /sales-logs/channel-summary?crop_cycle_id=", "채널별 매출·정산공제·순수익, 취소 건 제외"),
]
ACC["FR-SALE-06"] = [
    ("BE", "Core는 저장 로트 배분 없이 작형 판매가능수량에서 직접 차감", "판매가능 3,800kg 작형에 1,000kg 판매 등록", "잔여 판매가능 2,800kg, 로트 배분 없이 201"),
    ("BE", "잔여 판매가능수량 초과는 거부, 취소 건은 차감에서 제외", "잔여 2,800에 3,000 판매 / 기존 판매 취소 후 재시도", "422 / 성공"),
]
ACC["FR-SALE-07"] = [
    ("BE", "확정 전 판매 건을 사유와 함께 수정·취소", "SALES_MANAGER: PATCH /sales-logs/{id} {unit_price_amount, reason} / POST .../cancel {reason}", "PENDING 상태에서만 200, 사유 없으면 400, 확정 후 PATCH는 409"),
    ("BE", "확정된 판매의 취소는 FARM_OWNER만, 연결 정산이 확정되지 않은 경우에 한함", "SALES_MANAGER 취소 / FARM_OWNER 취소(정산 미확정) / FARM_OWNER 취소(정산 확정)", "403 / 200 / 409(정산 먼저 취소)"),
    ("BE", "취소된 판매는 판매가능수량·손익 집계에서 제외", "취소 후 잔여 판매가능수량·profit-summary 조회", "수량 복원, 매출에서 제외"),
]
ACC["FR-SALE-08"] = [
    ("UT", "입고일이 오래된 로트 우선 추천(FIFO)", "로트 A(입고 10/01, 300kg), B(10/05, 500kg), C(10/10, 400kg), 판매 700kg", "추천 A 300 + B 400"),
    ("BE", "추천은 조회만 하고 재고는 확정 배분으로만 차감", "GET /sales-logs/allocation-suggestion?crop_cycle_id=&sold_qty= 후 재고 확인", "조회 후에도 재고 불변, 사용자가 확정한 POST 배분으로만 차감"),
]
ACC["FR-SETTLE-01"] = [
    ("BE", "수수료·운송비 등을 차감한 정산금액 확정(서버 계산)", "ACCOUNT_MANAGER: POST /sales-logs/{id}/settlement {commission_amount:400000, transport_cost_amount:100000, other_deduction_amount:0}", "settlement_amount = 판매금액 − 수수료 − 운송비 − 기타공제를 서버가 계산, 요청 본문의 settlement_amount는 받지 않음"),
    ("BE", "판매확정 전 판매에는 정산 확정 불가", "PENDING 판매 건에 settlement", "409 INVALID_STATE_TRANSITION"),
    ("BE", "판매확정자와 같은 사용자는 거부", "판매 확정자 본인이 settlement", "403 PERMISSION_DENIED (BMD-0017)"),
]
ACC["FR-SETTLE-02"] = [
    ("BE", "실제 입금 내역(입금일·입금액)을 정산과 별도로 기록", "POST /settlements/{id}/payments {paid_amount:1000000, paid_at:'2027-11-20', payment_method}", "201, payment_log 저장, 정산 행은 불변, 같은 정산에 여러 입금 가능"),
]
ACC["FR-SETTLE-03"] = [
    ("UT", "미수금 = 정산금액 − 입금액 합계", "정산 3,500,000, 입금 1,000,000 + 1,500,000 (취소된 입금 500,000 제외)", "미수금 1,000,000, 취소 입금은 합계에서 제외"),
    ("BE", "정산 조회", "GET /settlements/{id}", "settlement_amount, Σpaid_amount, 미수금 포함"),
]
ACC["FR-SETTLE-04"] = [
    ("BE", "정산확정과 판매확정은 서로 다른 승인 단계", "판매 confirm과 settlement를 각각 호출", "각각 별도 audit_log·승인자 기록, 한 호출로 둘을 동시에 처리하지 않음"),
    ("BE", "금액과 무관하게 분리 승인 예외 없음", "소액(1,000원)·고액 각각 같은 사용자가 두 단계 확정 시도", "모두 정산 단계 403"),
]
ACC["FR-SETTLE-05"] = [
    ("BE", "확정 전 정산 건을 사유와 함께 취소", "ACCOUNT_MANAGER: POST /settlements/{id}/cancel {reason} (PENDING)", "200, 사유 없으면 400, 취소 후 같은 판매에 새 정산 가능"),
    ("BE", "확정된 정산 취소는 FARM_OWNER만, 입금 기록이 없을 때만", "ACCOUNT_MANAGER 취소(확정) / FARM_OWNER 취소(입금 없음) / FARM_OWNER 취소(입금 1건 있음)", "403 / 200 / 409"),
]
ACC["FR-SETTLE-06"] = [
    ("BE", "마감 전 입금 기록을 사유와 함께 정정", "PATCH /payments/{id} {paid_amount, reason, updated_at}", "200, audit_log 전후값, 사유 없으면 400, 마감 월 409, 오래된 updated_at 409"),
    ("BE", "입금 합계가 정산금액을 초과하면 저장 허용 + 경고 + 감사 기록", "정산 3,500,000에 입금 합계 3,600,000이 되도록 POST", "201 + warnings[{code:'PAYMENT_EXCEEDS_SETTLEMENT', detail:{over_amount:100000}}], audit_log(action_type='OVERPAYMENT_WARNING')"),
    ("BE", "입금 취소", "POST /payments/{id}/cancel {reason}", "미수금 재계산, 취소 입금은 집계에서 제외"),
]
ACC["FR-PROFIT-01"] = [
    ("UT", "총비용·총매출·순이익·수익률 산출", "총매출 8,240,000, 총비용 4,100,000", "순이익 4,140,000, 수익률 = 순이익/총비용(또는 총매출, 명세 정의)대로 소수 처리"),
    ("BE", "작형 단위 조회·재계산", "GET /crop-cycles/{id}/profit-summary / POST .../recalculate", "필드 4종 포함, 쓰기(cost/sales/settlement/payment) 직후 자동 재계산되어 수동 호출과 같은 값"),
    ("UT", "수익률 = 순이익 ÷ 총매출 × 100(소수 1자리)", "총매출 8,240,000·순이익 4,140,000 / 총매출 0", "50.2% / null + 사유 NO_SALES(0 나눗셈 오류 없음)"),
    ("FE", "손익 화면", "SCR-PROFIT-01 조회", "KPI 카드 4종(총매출·총비용·순이익·확정도) 표시"),
]
ACC["FR-PROFIT-02"] = [
    ("UT", "현금기준과 경영원가기준 손익을 각각 산출", "자가노동 1일(경영원가 120,000, 현금 0)", "현금기준 순이익이 경영원가기준보다 120,000 큼"),
    ("BE", "basis 쿼리로 구분 조회", "GET .../profit-summary?basis=CASH / MANAGEMENT / (잘못된 값)", "각각 해당 기준 값, 잘못된 값은 400 INVALID_QUERY"),
]
ACC["FR-PROFIT-03"] = [
    ("BE", "작형 손익을 필지·작물·농장 단위로 상향 집계", "GET /dashboard/metrics?scope=field|crop|farm_business&period=2027", "하위 작형 합계와 일치(필지=소속 작형 합, 농장=전체 합), 취소 건 제외"),
    ("BE", "범위 밖 농가 데이터는 합산되지 않는다", "다른 농가 데이터가 있는 상태에서 농가 단위 조회", "본인 농가 합계만"),
]
ACC["FR-PROFIT-04"] = [
    ("UT", "손익분기 수확량·판매단가", "총비용 4,100,000, 실현 단가 2,500원/kg, 판매수량 3,000kg", "손익분기 수량 1,640kg, 손익분기 단가 1,366.67원/kg"),
    ("UT", "판매가 없으면 계산 불가", "확정 판매 0건", "값 null + 불가 사유(FR-PROFIT-09)"),
]
ACC["FR-PROFIT-05"] = [
    ("BE", "역할별 차별화된 대시보드 응답", "GET /dashboard/metrics (FARM_OWNER / FARM_MANAGER / FIELD_WORKER)", "대표는 손익·승인 대기, 관리자는 작업·비용 중심, FIELD_WORKER 응답에서는 판매단가·입금액·손익 필드가 아예 없음"),
    ("FE", "홈 대시보드", "SCR-HOME-PC-01 (대표/관리자), SCR-HOME-M-01 (현장 작업자)", "역할에 맞는 위젯만 표시, 작업자 화면에 금액·손익 위젯 없음"),
]
ACC["FR-PROFIT-06"] = [
    ("BE", "비용 또는 판매 데이터가 없으면 예외 안내", "비용·판매 모두 없는 작형 / 비용만 있는 작형 profit-summary 조회", "200 + 안내 메시지('데이터 없음/판매 없음'), 빈 결과나 0나눗셈 오류가 아님"),
    ("FE", "화면 안내", "SCR-PROFIT-01에서 데이터 없는 작형 선택", "KPI 대신 안내 문구"),
]
ACC["FR-PROFIT-07"] = [
    ("BE", "손익 확정 상태는 정산확정 이벤트로 판단", "판매 3건 중 1건만 정산확정 → 전부 확정", "1건 확정 시 '예상손익(부분확정)', 3건 모두 확정 시 '확정'"),
    ("BE", "정산 취소 시 확정도 되돌림", "확정된 정산 1건 취소", "'예상손익(부분확정)' 또는 '예상'으로 복귀"),
]
ACC["FR-PROFIT-08"] = [
    ("UT", "목표 대비 편차(실적 − 목표)", "목표수확량 5,000kg·실적 4,600kg / 목표수익 5,000,000·실적 4,140,000", "편차 −400kg(−8%), −860,000원, 부호는 실적−목표"),
    ("BE", "목표가 없으면 '목표 미설정'", "목표 미입력 작형 조회", "편차 필드 null + '목표 미설정' 표시"),
]
ACC["FR-PROFIT-09"] = [
    ("UT", "손익분기 수량 = 총비용 ÷ 실현 단가, 손익분기 단가 = 총비용 ÷ 판매수량", "총비용 4,100,000, 확정 판매 3,000kg·총액 7,500,000(실현 단가 2,500)", "수량 1,640kg, 단가 1,366.67원/kg, 기준(현금/경영원가)별로 각각 계산"),
    ("UT", "확정된 판매만 사용", "확정 판매 2,000kg + 미확정 판매 1,000kg", "분모는 2,000kg만 사용"),
    ("BE", "계산할 수 없으면 사유 표시", "확정 판매 0건 / 판매수량 0", "breakeven_* null + 불가 사유 코드/메시지"),
]
ACC["FR-AUTH-01"] = [
    ("BE", "7종 RBAC 역할 중 하나 이상 부여", "POST /users/{id}/roles {role_code:'FARM_MANAGER'}로 역할 2개 부여", "201, 7종 외 값은 400, 같은 농가에 같은 역할 중복은 409"),
    ("BE", "역할 회수", "POST /users/{id}/roles/{user_farm_role_id}/revoke {reason}", "회수 기록 보존(삭제 아님), audit_log"),
]
ACC["FR-AUTH-02"] = [
    ("BE", "접근권한 = 역할 + 조직·농장 범위 + 데이터 범위 조합", "FIELD_WORKER가 배정 필지의 작업일지 / 비배정 필지 작업일지 / 다른 농가 데이터 조회", "배정 필지만 200, 나머지 403 또는 빈 목록"),
]
ACC["FR-AUTH-03"] = [
    ("BE", "판매확정·정산확정·월마감 등을 별도 권한으로 통제", "각 승인 API를 해당 권한 없는 역할(예: FARM_MANAGER의 시즌마감)로 호출", "403, 권한 보유 역할은 200"),
]
ACC["FR-AUTH-04"] = [
    ("BE", "FIELD_WORKER에게 판매단가·입금액·손익 민감정보 비노출", "FIELD_WORKER로 GET /dashboard/metrics, GET /cost-logs, GET /sales-logs", "손익·판매단가·입금액 필드가 응답에 없음 또는 403(필드 단위 제거)"),
    ("FE", "화면에서도 보이지 않는다", "FIELD_WORKER로 SCR-HOME-M-01·SCR-WORK 화면", "금액·손익 위젯과 메뉴 없음"),
]
ACC["FR-AUTH-05"] = [
    ("BE", "데이터 삭제 요청은 제한하고 비활성/취소로 처리", "업무 기록 리소스에 DELETE 메서드 호출", "405 또는 404(DELETE 엔드포인트 없음), 취소 API만 존재. 예외는 본인 기기 푸시 구독 해제"),
]
ACC["FR-AUTH-06"] = [
    ("BE", "준비 계정(FARM_STARTUP_PREP)은 시뮬레이션만 허용, 운영 기능 제한", "FARM_STARTUP_PREP 계정으로 POST /sales-logs, 정산 확정, 회계확정 / Wiki·재배계획", "판매·정산·회계확정 403(정식 전환 전), 재배계획 등은 200"),
    ("BE", "정식 전환 후 제한 해제", "POST /farm-businesses/{id}/convert 후 같은 호출", "200"),
]
ACC["FR-AUTH-07"] = [
    ("BE", "5가지 경영체 유형 관리", "POST /farm-businesses {business_type: 개인 농업인|개인사업자 농업인|농업법인|공동영농조직|귀농창농준비자}", "각각 201, 5종 외 값 400"),
    ("BE", "대표자는 계정당 1명, 활성 FARM_OWNER 역할 필수", "활성 FARM_OWNER가 아닌 사용자를 representative_user_id로 지정 / 대표 2명 지정", "400, 대표자는 항상 1명"),
]
ACC["FR-AUTH-08"] = [
    ("BE", "외부 식별정보는 자격 검증 전용, 계정 식별자는 독자 발급 내부키", "POST /farm-businesses/{id}/verifications {verification_type, external_id_value}", "응답·저장에 마스킹값만(external_id_value_masked), 계정 키(farm_business_id)는 외부 번호와 무관한 UUID"),
    ("BE", "검증 승인·반려(요청자 본인 승인 금지)", "POST /verifications/{id}/approve (요청자 / 다른 ACCOUNT_VERIFY 보유자), reject {reason}", "요청자 403, 다른 사용자 200, 반려는 사유 필수"),
]
ACC["FR-AUTH-09"] = [
    ("BE", "한 사용자가 여러 영농경영계정에 서로 다른 역할로 소속(다대다)", "사용자 U를 농가 A(FARM_OWNER), 농가 B(FIELD_WORKER)에 소속시킨 뒤 GET /farm-businesses", "두 농가 모두 목록에 나타나고 각 농가에서의 권한은 해당 농가 역할 기준으로 판정"),
]
ACC["FR-AUTH-10"] = [
    ("BE", "공동영농조직의 법인격 유무에 따라 검증 방식 구분", "법인격 조직: 법인등록번호 검증 / 비법인: 대표자 자기신고", "법인격은 외부식별 검증 흐름, 비법인은 자기신고+관리자 수동승인 흐름으로 분기"),
]
ACC["FR-AUTH-11"] = [
    ("BE", "대표자·관리자가 초대하고 수락/거절로 소속 생성", "POST /farm-businesses/{id}/invitations {invited_phone_number, invited_role_code} → 초대받은 사용자가 accept / decline", "accept 시 소속·역할 생성, decline 시 생성 없음, 초대 목록 조회 가능"),
    ("BE", "초대는 발송 후 6일이 지나면 만료", "시계를 6일 1초 진행 후 accept", "409/400(만료), 상태 EXPIRED(조회 시 판정), 6일 이내는 수락 가능"),
    ("BE", "본인 확인은 로그인 후 인증된 휴대폰번호와 초대 번호의 일치", "다른 번호 사용자가 accept", "403"),
]
ACC["FR-AUTH-12"] = [
    ("BE", "최종 접근권한은 역할·계정 범위·데이터 범위·업무 상태의 교집합", "역할은 허용하지만 마감 상태/범위 밖인 요청", "역할만 맞아도 범위·상태가 맞지 않으면 403/409(합집합이 아님)"),
    ("BE", "역할 2개 보유자가 한 사건의 양쪽을 단독 승인하지 못함", "판매확정 권한+정산확정 권한을 모두 가진 사용자의 같은 건 두 단계", "정산 단계 403"),
]
ACC["FR-AUTH-13"] = [
    ("BE", "로그인 인증·자격 검증·기능 인가의 분리", "로그인 성공 후 소속 없는 사용자가 농가 데이터 API 호출", "로그인 200이지만 데이터 API는 403(로그인=접근권한 아님)"),
    ("BE", "토큰 갱신·로그아웃", "POST /auth/refresh / POST /auth/logout 후 refresh 재사용", "갱신 200, 로그아웃 후 refresh token 사용 401"),
]
ACC["FR-AUTH-14"] = [
    ("BE", "외부 식별정보는 일반 화면·로그·API에서 마스킹, 관리자 조회도 이력 기록", "GET /users/{id}/external-id (ACCOUNT_VERIFY 보유자)", "마스킹된 값만 반환, audit_log(entity_type='EXTERNAL_ID_VIEW') 1건 기록"),
    ("BE", "일반 API 응답·로그에 원문이 없다", "계정 조회 응답과 애플리케이션 로그 검색", "원문 식별번호 미노출"),
]
ACC["FR-AUTH-15"] = [
    ("BE", "농업경영체 등록 완료 시 준비 계정을 정식 계정으로 전환", "POST /farm-businesses/{id}/convert (준비 계정 / 이미 정식 계정)", "준비 계정 200(유형 전환, 이력 기록), 정식 계정은 409, 전환 후 되돌리기 없음"),
]
ACC["FR-AUTH-16"] = [
    ("BE", "Permission 코드는 {도메인코드}_{동작} 명명규칙", "role_permission/Permission 목록 전수 조회", "모든 코드가 정규식 ^[A-Z0-9]+(_[A-Z0-9]+)+$ 와 도메인_동작 규칙에 맞음, 목록은 Permission매핑표 v1.11(70개)과 일치"),
]
ACC["FR-AUTH-17"] = [
    ("BE", "비법인 공동영농조직은 대표자 자기신고 + 시스템관리자 수동승인", "대표자 POST verifications(자기신고) → SYS_ADMIN 승인 / FARM_OWNER가 스스로 승인", "SYS_ADMIN 승인 시 APPROVED, 대표자 본인 승인은 403"),
]
ACC["FR-AUTH-18"] = [
    ("BE", "Data Scope 5종 관리·역할별 매핑", "GET /role-data-scopes, GET /role-permissions", "ALL_FARM/ASSIGNED_FIELDS/SALES_DATA/FINANCIAL_DATA/READ_ONLY 5종, 역할권한매트릭스 v1.10과 매핑 일치"),
    ("BE", "ASSIGNED_FIELDS 범위는 배정 필지만", "FIELD_WORKER가 비배정 필지 조회", "목록에서 제외/403"),
]
ACC["FR-AUTH-19"] = [
    ("BE", "금액과 무관하게 모든 판매확정-정산확정에 분리 승인 적용", "금액 1원·1억원 판매에서 같은 사용자가 확정·정산", "둘 다 정산 단계 403(BMD-0017)"),
    ("BE", "다른 사용자는 정산 가능", "SALES_MANAGER 확정 후 ACCOUNT_MANAGER 정산", "200"),
]
ACC["FR-AUTH-20"] = [
    ("BE", "월마감 시 해당 연월의 작업·투입·비용·판매·입금·정산 기록의 쓰기 잠금", "POST /farm-businesses/{id}/close-monthly {period_year_month:'2027-03'} 후 3월 대상 각 쓰기 API", "작업일지·자재/인력/장비 투입·비용·판매(sold_at)·입금(paid_at)·정산 확정/취소 쓰기 모두 409 CLOSED_PERIOD, 4월 데이터는 정상"),
    ("BE", "마감 권한·멱등", "FIELD_WORKER 마감 시도 / 같은 Idempotency-Key 재전송", "403 / 최초 응답 반환(close_period 1건)"),
    ("BE", "이미 마감된 연월 재마감", "같은 연월 close-monthly 2회(다른 키)", "409"),
]
ACC["FR-AUTH-21"] = [
    ("BE", "시즌마감 시 작형 연결 데이터 쓰기 잠금 + 상태 '종료' 전환", "FARM_OWNER: POST /crop-cycles/{id}/close-season 후 작업·비용·판매 쓰기", "작형 상태 CLOSED, 모든 쓰기 409 CLOSED_PERIOD"),
    ("BE", "시즌마감은 FARM_OWNER만", "FARM_MANAGER / SYS_ADMIN 실행", "403(FARM_MANAGER) — 대표자만 실행"),
]
ACC["FR-AUTH-22"] = [
    ("BE", "재오픈은 대표자 승인·사유·감사로그 하에서만", "FARM_MANAGER: POST /close-periods/{id}/reopen-requests {reason} → FARM_OWNER: POST /close-periods/{id}/reopen", "요청 201, 승인 200 + audit_log, 승인 전에는 쓰기 계속 409"),
    ("BE", "요청자 본인은 같은 요청을 승인할 수 없다", "요청자 본인이 reopen", "403"),
    ("BE", "농장주 단독 계정의 재오픈은 SYS_ADMIN 승인(사유 필수)", "SYS_ADMIN reopen (사유 있음/없음)", "사유 있음 200, 없음 400"),
]
ACC["FR-AUTH-23"] = [
    ("BE", "본인인증·자격검증 통과 시 영농경영계정 최초 생성과 FARM_OWNER 자동 부여", "가입한 사용자가 POST /farm-businesses", "201, 요청자에게 활성 FARM_OWNER 역할 자동 생성, 대표자로 설정(representative_user_id)"),
]
ACC["FR-AUTH-24"] = [
    ("BE", "발송자는 수락 전(PENDING) 초대를 회수", "POST /invitations/{id}/cancel (PENDING / 이미 수락됨)", "PENDING 200(status CANCELLED, 수락 불가), ACCEPTED는 409"),
    ("BE", "회수된 초대는 수락 불가", "취소된 초대에 accept", "409"),
]
ACC["FR-AUTH-25"] = [
    ("BE", "모든 정정·취소에 사유 필수, 전후값 감사 기록", "대표 정정·취소 API(작업일지·비용·판매·수확·재해·생육·시장위험 등) 각각 reason 없이/있이", "reason 없으면 400, 있으면 audit_log(before/after·reason·행위자·역할) 기록"),
    ("BE", "마감된 기간의 기록은 재오픈 전까지 거부", "마감 월 기록 정정·취소", "409 CLOSED_PERIOD"),
    ("BE", "취소된 기록은 모든 집계에서 제외", "비용·판매·재고·판매가능수량·KPI 집계 전/후 비교", "취소 행 제외 후 값"),
    ("BE", "물리 삭제 없음", "업무 테이블 DELETE 경로 확인", "없음(DB-06)"),
]
ACC["FR-AUTH-26"] = [
    ("BE", "회원가입: 8개 입력으로 사용자 계정 생성, 소속 농가는 생기지 않음", "POST /auth/signup {user_id, username, phone_number(OTP 확인 완료), password, email?, terms_agreed:true, privacy_agreed:true, marketing_agreed?}", "201, app_user 생성, user_farm_role·farm_business는 생성되지 않음"),
    ("BE", "동의는 약관 버전과 함께 이력 기록", "가입 직후 user_terms_consent_log 조회", "약관·개인정보 동의 행(+선택 마케팅 동의), 약관 버전·시각 포함"),
    ("BE", "필수 동의 거부는 가입 불가, 마케팅 동의는 선택", "terms_agreed=false / marketing_agreed=false", "400 / 201"),
    ("FE", "가입 화면", "SCR-ACCOUNT-05에서 동의 거부 시 가입 버튼 비활성, 사용자 ID 포커스 아웃 시 중복 확인", "동의 거부 시 버튼 비활성, 중복 ID는 즉시 안내"),
]
ACC["FR-AUTH-27"] = [
    ("BE", "문자 OTP: 6자리, 유효 3분", "POST /auth/otp/send → POST /auth/otp/verify (3분 이내 / 3분 1초 후)", "6자리 숫자 발송, 이내 200(phone_verified_at 기록), 이후 400"),
    ("BE", "재발송 간격 1분, 하루 5회 제한, 실패 5회 시 무효", "1분 내 재발송 / 6번째 발송 / 틀린 코드 5회", "429 / 429 / 해당 번호 OTP 무효(올바른 코드도 실패)"),
    ("BE", "SYS_ADMIN이 OTP 발송 사업자·위탁 고지를 등록·수정·종료", "SYS_ADMIN: POST /admin/otp-providers {provider_name, entrustment_notice, notice_version:'v1', effective_start_date} → PATCH /admin/otp-providers/{id} {entrustment_notice, reason} → GET", "201/200/200. 이력 조회 가능, provider_name 수정 400, 사유 없으면 400, FARM_OWNER 포함 다른 역할 403(OTP_PROVIDER_MANAGE)"),
    ("BE", "사업자 변경은 새 행 등록 + 직전 행 자동 종료, 활성 행은 1개", "활성 사업자가 있는 상태에서 새 적용시작일로 POST", "직전 행 effective_end_date 설정·is_active=false, 활성 행은 정확히 1개, 시작일이 직전보다 빠르면 422"),
    ("BE", "가입 화면용 위탁 고지 조회(비로그인)", "GET /auth/otp-provider-notice (활성 있음 / 없음)", "200 {provider_name, entrusted_task, entrustment_notice, notice_version} / 404"),
    ("FE", "SCR-MASTER-05 관리와 가입 화면 고지 표시", "SYS_ADMIN으로 SCR-MASTER-05에서 사업자 변경 등록 → SCR-ACCOUNT-05 가입 화면 확인", "가입 화면 하단에 현재 위탁 고지가 읽기 전용으로 표시, 활성 사업자가 없으면 고지 영역 숨김, 다른 역할에는 SCR-MASTER-05 메뉴가 보이지 않음"),
]
ACC["FR-AUTH-28"] = [
    ("BE", "본인 재설정은 없고 대표자가 구성원에게 임시 비밀번호 발급", "FARM_OWNER: POST /users/{id}/password-reset (구성원 / 다른 농가 사용자) / 본인 재설정 경로 확인", "구성원 200+임시 비밀번호 1회 표시, 타 농가 403, 본인 재설정 엔드포인트 없음"),
    ("BE", "최초 로그인 시 변경 강제, 발급 시 기존 토큰 모두 폐기", "임시 비밀번호 발급 → 기존 refresh 사용 / 임시 비밀번호로 로그인", "기존 토큰 401, 로그인 후 비밀번호 변경 전에는 다른 API 403(변경 강제)"),
    ("BE", "시스템 관리자는 잠금 해제", "SYS_ADMIN: POST /admin/users/{id}/unlock (잠금 상태 사용자)", "locked_until 해제, 일반 역할은 403"),
]
ACC["FR-AUTH-29"] = [
    ("BE", "SYS_ADMIN이 사용자ID·이름·휴대폰으로 전체 사용자 검색", "SYS_ADMIN: GET /users?q=farm01 / 이름 일부 / 휴대폰 뒷자리", "일치 사용자 목록(전 농가 대상), 휴대폰은 마스킹 표시 규칙 준수"),
    ("BE", "SYS_ADMIN 외 역할은 전체 검색 불가", "FARM_OWNER 로 같은 호출", "403 (본인 소속 범위 외 사용자 노출 없음)"),
]
ACC["FR-CONSENT-01"] = [
    ("BE", "농가 단위 데이터 이용 범위 정책 설정(자가전용/익명통계 참여)", "FARM_OWNER: PATCH /farm-businesses/{id}/data-policy {data_use_scope:'ANONYMOUS_STATISTICS_OPT_IN', reason}", "200, farm_data_policy 갱신, audit_log, 허용 외 값 400"),
    ("BE", "기본값은 FARM_ONLY, 변경은 FARM_OWNER만", "정책 행 없는 농가 GET / ACCOUNT_MANAGER PATCH", "FARM_ONLY / 403"),
    ("FE", "동의 섹션", "SCR-ACCOUNT-01 데이터 이용 범위 저장", "저장 후 상태 표시"),
]
ACC["FR-CONSENT-02"] = [
    ("BE", "익명통계 활용 동의 여부(부여 일시·처리자) 기록", "FARM_OWNER: POST /farm-businesses/{id}/consents {consent_type:'ANONYMOUS_STATISTICS'}", "201, consent_log 새 행(granted_at, granted_by), 기존 행 불변"),
    ("BE", "조회는 ACCOUNT_MANAGE 이상", "GET /farm-businesses/{id}/consents (ACCOUNT_MANAGER / FIELD_WORKER)", "200 / 403"),
]
ACC["FR-CONSENT-03"] = [
    ("BE", "철회 사건(철회 일시·처리자·사유) 기록", "FARM_OWNER: POST /farm-businesses/{id}/consents/revoke {consent_type, reason}", "201, 새 행(revoked_at, 처리자, 사유), 부여 행은 수정·삭제되지 않음"),
    ("BE", "철회 후 상태 판정은 유형별 마지막 행 기준", "부여→철회→재부여 후 상태", "마지막 행 기준으로 현재 상태 산출, 전체 이력 3행 보존"),
]
ACC["FR-CONSENT-04"] = [
    ("BE", "익명통계 동의와 AI 학습 동의를 별도 항목으로 수집", "각각 POST consents {consent_type:'ANONYMOUS_STATISTICS'} / {'AI_TRAINING'}", "두 항목이 별도 행·별도 상태, 한쪽 철회가 다른 쪽에 영향 없음"),
    ("BE", "AI 학습 미동의 농가의 데이터는 학습 데이터셋에서 제외", "AI_TRAINING 동의 없는/철회한 농가 포함 상태에서 학습 대상 판정 함수(동의 기록 조회) 호출", "미동의·철회 농가는 제외로 판정(학습 실행 파이프라인은 POST-MVP, 기록 기반 판정까지 검증)"),
]
ACC["FR-MENU-01"] = [
    ("BE", "SYS_ADMIN·FARM_OWNER가 메뉴 그룹·하위메뉴 등록·수정·사용중지", "POST /nav-menu-items {parent_id?, menu_key, sort_order} → PATCH → PATCH .../deactivate {reason}", "201/200/200, 사용중지는 삭제가 아님(deactivated_at/by/reason), 사유 없으면 400, parent_id 변경은 400"),
    ("BE", "다른 역할은 변경 불가, 로그인 사용자는 활성 메뉴 트리 조회", "FARM_MANAGER POST / 모든 로그인 사용자 GET /nav-menu-items", "403 / 200(활성 항목만, 그룹→하위메뉴 트리)"),
    ("FE", "Sidebar가 메뉴 트리로 구성되고 권한 없는 항목은 보이지 않음", "SCR-MENU-01에서 하위메뉴 사용중지 후 Sidebar 확인", "사용중지된 항목은 Sidebar에서 사라짐(그룹 7개·하위 25개 시드 기준)"),
]
