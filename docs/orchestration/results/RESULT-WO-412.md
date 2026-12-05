# RESULT-WO-412 — DDL 29 초안과 market_risk 농장 열 적용 (ADR-0181)

**판정: 조건부 PASS(자기보고, qa 미검증).** 커밋·푸시 없음. 운영 farm_db public 쓰기·DDL 없음(임시 스키마 test_0412*만 사용, 종료 후 삭제).

## ① 변경 파일
- 신규 `database/ddl/029_draft_adr0178_0181.sql` (001~028 무수정)
  - `market_risk_log.farm_business_id`: 백필1(작형의 농장) → 백필2(작형 없는 행은 작성자 소속 농장이 정확히 1개일 때만) → 가드(남는 행 있으면 EXCEPTION, 빈 테이블 통과) → NOT NULL + 인덱스 `idx_market_risk_log_farm`
  - `payment_log.updated_at`(NOT NULL DEFAULT now(), 기존 행은 cancelled_at/created_at으로 백필)·`updated_by`(app_user(app_user_id))
  - `sales_log.sales_channel_name`, `cost_log.equipment_code_id`(code_detail FK), `LAND_RENT_COST` 시드(ETC 하위, 이미 있으면 건너뜀), `evidence_photo.description TEXT NULL`(총괄 보충)
- `backend/app/modules/market_risk/service.py`: 열 기준 전환(아래 ③)
- `tests/backend/db/test_db_schema_cases.py`: DDL 목록 004~029, 시드 개수(아래 ④)
- 팩토리/스키마 빌더는 `ddl_files()`가 디렉터리를 정렬 순회하므로 코드 수정 불필요(029 자동 포함).

## ② 빌드·가드 검증 (임시 스키마)
- 001+004~029 빌드 성공(skipped_lines 0, public 지문 불변). 열 6개·시드 1행 확인(LAND_RENT_COST 부모=ETC).
- 데이터 있는 상태(028까지 빌드 후 행 삽입) 적용: 작형 있는 행·단일 소속 작성자의 작형 없는 행 모두 백필 성공. 작성자가 2개 농장 소속인 작형 없는 행이 있으면 가드가 MigrationError로 중단(수동 매핑 필요 — Gate 5 적용 전 운영 market_risk_log는 0행 여부 확인 권장).

## ③ market_risk 서비스 변경 (FR-RISK-01·02·04, ADR-0181)
- 생성 시 `farm_business_id` 저장(작형 있으면 작형의 농장). 작형이 호출자가 지정한 계정과 다른 계정(호출자도 권한 보유)의 것이면 **400 `cycle_farm_mismatch`**; 호출자가 닿을 수 없는 작형은 기존대로 403(존재 비노출).
- 소유 계정 해석(`get_risk_scope`)·목록 필터·HIGH 알림 수신자 계정 모두 행의 열 기준. 작성자 소속(user_farm_business) 파생 쿼리와 cycle JOIN 제거.
- **유지한 것(판단)**: "계정이 둘인 사용자가 계정을 지정하지 않으면 400"은 *요청 측* 규칙이라 유지(NOT NULL 열을 채우려면 계정이 필요하고 TC-FR-RISK-01-03 단언이 이 400을 요구). 제거한 것은 *기록 측* 모호성(작성자의 모든 계정에 노출) 규칙.
- market_risk 단언 변경 없음, 기존 케이스 전부 무수정 통과.

## ④ 바뀐 기존 단언(사유)
`test_seed_ddl18`(TC-DB-10-IT): code_detail 106→107, 비용 코드 합계 25→26, 상세(3단계 제외) 14→15, `test_schema_build`: 파일 목록 끝 028→029. 모두 DDL 29의 LAND_RENT_COST 시드·신규 파일의 직접 결과이며 의미 약화 아님(값 정확 갱신). 

## ⑤ 회귀 결과 (단일 프로세스, 폴더별)
market_risk 277(임시 케이스 포함 실행 후 제거 시 276 기준 전부 통과), db 64, payment 275, cost 100, sales 269, disaster 169, notification 111, material_stock 49, profit 95, settlement 200 — 전부 통과, skip 0. 전체 pytest·qa는 WO-416 몫(실행 안 함). cost 팩토리의 LAND_RENT_COST 조건부 삽입은 시드가 있으면 건너뛰어 충돌 없음(정리는 후속).

## ⑥ 신규 케이스 제안 (test_cases.csv 미수정)
- NEW-RISK-FARM-01: 작형 없는 기록 생성 → 열에 지정/단일 계정 저장.
- NEW-RISK-FARM-02: 두 계정 소속 작성자의 기록이 다른 계정의 목록·상세에 보이지 않음.
- NEW-RISK-FARM-03: 지정 계정과 다른 계정의 작형 → 400 `cycle_farm_mismatch`; 접근 불가 작형 → 403.
- NEW-RISK-FARM-04: 알림 수신자는 기록의 계정 구성원만.
- NEW-DB-29-01: DDL 29 열·시드 존재, 가드(모호 행 존재 시 중단) (위 ②의 시나리오를 임시 스크립트로 확인함; 정식 테스트는 qa).
임시로 FARM-01~03 해당 시나리오를 확인한 테스트는 실행 후 삭제했다(TC-ID 없는 파일을 남기지 않기 위함).

## ⑦ 남은 일·주의
- W3 파생 방식 교체(payment updated_at 파생, sales 채널명 응답 파생, cost 장비 `source_table='equipment_code'` 대체)는 후속 WO. 운영 적용은 Gate 5. `inspection_org`·`certificate_no`는 제외(ADR-0181 결정 4).
- 병행 WO(402·407)와 충돌 없음: DDL 29는 추가·NULL 허용·빈 테이블 백필만. sweep --drop 미사용, 내 임시 스키마 3개(test_0412*)만 이름으로 삭제.
