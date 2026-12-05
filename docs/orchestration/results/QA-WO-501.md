# QA-WO-501 — 삭제 금지·정정/취소 사유 전수 QA 기록

판정·수치·결함은 RESULT-WO-501.md 와 DEFECTS.md(QA-D-090~097) 참조. 이 문서는 카탈로그 정정의 원문 보존용.

## 부록 A — 정정한 케이스 10행의 원문

### TC-FR-AUTH-25-01(IT)
- 사유: 허용·거부 역할 문장의 자리표시자 오타("권한 권한()")를 Permission매핑표 v1.12 시드 값으로 정정, 본문 예에서 변경 불가 키(crop_cycle_id)와 증빙사진 제외(Expected 가 "crop_cycle_id 제외"라고 쓴 것과 모순)
- 원문 Steps: PATCH /disaster-logs/{id} 를 유효한 값으로 호출 — 본문 예: {crop_cycle_id: '<uuid>', disaster_detail_id: '<uuid>', start_date: '2027-05-10', damaged_area_m2: 100.0, evidence_photos: '테스트', reason: '테스트 사유'}
- 원문 Preconditions: 권한 권한() 보유 역할 (권한 매핑표 확인), 필요한 선행 데이터 준비
- 원문 Status: Defined

### TC-FR-AUTH-25-04(IT)
- 사유: 본문 예에서 변경 불가 키(crop_cycle_id)와 단계 변경(단계별 필수 측정값이 따라와야 함) 제외
- 원문 Steps: PATCH /growth-observations/{id} 를 유효한 값으로 호출 — 본문 예: {crop_cycle_id: '<uuid>', growth_stage_detail_id: '<uuid>', observed_date: '2027-05-10', reason: '테스트 사유'}
- 원문 Preconditions: GROWTH_CREATE 권한(GROWTH_CREATE) 보유 역할 FO, FM, FW, 필요한 선행 데이터 준비
- 원문 Status: Defined

### TC-FR-AUTH-25-07(IT)
- 사유: 본문 예의 risk_level·decision_action 이 열거값이 아님(LOW|MEDIUM|HIGH, SELL_NOW 등)
- 원문 Steps: PATCH /market-risks/{id} 를 유효한 값으로 호출 — 본문 예: {risk_level: '테스트', decision_action: '테스트', note: '테스트 사유', market_price: 100000}
- 원문 Preconditions: MARKET_RISK_CREATE 권한(MARKET_RISK_CREATE) 보유 역할 FO, SM, 필요한 선행 데이터 준비
- 원문 Status: Defined

### TC-FR-AUTH-25-10(IT)
- 사유: 본문 예에서 변경 불가 키(crop_cycle_id)와 유효하지 않은 severity_level 제외
- 원문 Steps: PATCH /pest-logs/{id} 를 유효한 값으로 호출 — 본문 예: {crop_cycle_id: '<uuid>', pest_detail_id: '<uuid>', occurred_date: '2027-05-10', severity_level: '테스트', damaged_area_m2: 100.0, action_taken: '테스트', reason: '테스트 사유'}
- 원문 Preconditions: PEST_DISEASE_CREATE 권한(PEST_DISEASE_CREATE) 보유 역할 FO, FM, FW, 필요한 선행 데이터 준비
- 원문 Status: Defined

### TC-FR-AUTH-25-02(IT)
- 사유: PATCH 는 부분 수정이다(생략은 변경 없음, API명세 §0 정정 공통 규칙, WO-216/316/416 선례). 정정 사유 외에 필수 필드를 하나씩 제거하는 단계는 적용할 수 없다.
- 원문 Steps: 정상 본문 {crop_cycle_id: '<uuid>', disaster_detail_id: '<uuid>', start_date: '2027-05-10', damaged_area_m2: 100.0} 에서 ① 필수 필드를 하나씩 제거(crop_cycle_id, disaster_detail_id, start_date, damaged_area_m2) ② 형식·범위 위반 값 대입(crop_cycle_id='not-a-uuid'; disaster_detail_id='…
- 원문 Preconditions: 권한 보유 역할로 로그인
- 원문 Status: Defined

### TC-FR-AUTH-25-05(IT)
- 사유: PATCH 는 부분 수정이다(생략은 변경 없음, API명세 §0 정정 공통 규칙, WO-216/316/416 선례). 정정 사유 외에 필수 필드를 하나씩 제거하는 단계는 적용할 수 없다.
- 원문 Steps: 정상 본문 {crop_cycle_id: '<uuid>', growth_stage_detail_id: '<uuid>', observed_date: '2027-05-10', reason: '테스트 사유'} 에서 ① 필수 필드를 하나씩 제거(crop_cycle_id, growth_stage_detail_id, observed_date, reason) ② 형식·범위 위반 값 대입(crop_cycle_id='not-a-uuid'; growth_stage_detail_i…
- 원문 Preconditions: 권한 보유 역할로 로그인
- 원문 Status: Defined

### TC-FR-AUTH-25-08(IT)
- 사유: PATCH 는 부분 수정이다(생략은 변경 없음, API명세 §0 정정 공통 규칙, WO-216/316/416 선례). 정정 사유 외에 필수 필드를 하나씩 제거하는 단계는 적용할 수 없다.
- 원문 Steps: 정상 본문 {risk_level: '테스트', decision_action: '테스트', note: '테스트 사유', market_price: 100000} 에서 ① 필수 필드를 하나씩 제거(risk_level, decision_action, note, market_price) ② 형식·범위 위반 값 대입(risk_level='' (빈 문자열); decision_action='' (빈 문자열); note='' (빈 문자열); market_price=-1)
- 원문 Preconditions: 권한 보유 역할로 로그인
- 원문 Status: Defined

### TC-FR-AUTH-25-11(IT)
- 사유: PATCH 는 부분 수정이다(생략은 변경 없음, API명세 §0 정정 공통 규칙, WO-216/316/416 선례). 정정 사유 외에 필수 필드를 하나씩 제거하는 단계는 적용할 수 없다.
- 원문 Steps: 정상 본문 {crop_cycle_id: '<uuid>', pest_detail_id: '<uuid>', occurred_date: '2027-05-10', severity_level: '테스트'} 에서 ① 필수 필드를 하나씩 제거(crop_cycle_id, pest_detail_id, occurred_date, severity_level) ② 형식·범위 위반 값 대입(crop_cycle_id='not-a-uuid'; pest_detail_id='not-a-uu…
- 원문 Preconditions: 권한 보유 역할로 로그인
- 원문 Status: Defined

### TC-FR-AUTH-25-14(IT)
- 사유: PATCH 는 부분 수정이다(생략은 변경 없음, API명세 §0 정정 공통 규칙, WO-216/316/416 선례). 정정 사유 외에 필수 필드를 하나씩 제거하는 단계는 적용할 수 없다.
- 원문 Steps: 정상 본문 {test_date: '2027-05-10', moisture_percent: 20.5, defect_rate: 20.5, marketable_rate: 20.5} 에서 ① 필수 필드를 하나씩 제거(test_date, moisture_percent, defect_rate, marketable_rate) ② 형식·범위 위반 값 대입(test_date='2027-13-40'; moisture_percent=101; defect_rate=101; mark…
- 원문 Preconditions: 권한 보유 역할로 로그인
- 원문 Status: Defined

### TC-FR-AUTH-25-17(IT)
- 사유: PATCH 는 부분 수정이다(생략은 변경 없음, API명세 §0 정정 공통 규칙, WO-216/316/416 선례). 정정 사유 외에 필수 필드를 하나씩 제거하는 단계는 적용할 수 없다.
- 원문 Steps: 정상 본문 {lot_code: '테스트'} 에서 ① 필수 필드를 하나씩 제거(lot_code) ② 형식·범위 위반 값 대입(lot_code='' (빈 문자열))
- 원문 Preconditions: 권한 보유 역할로 로그인
- 원문 Status: Defined

