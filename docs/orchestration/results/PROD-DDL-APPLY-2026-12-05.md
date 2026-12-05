# 운영 farm_db DDL 19~29 적용 결과 (2026-12-05)

근거: 사용자 지시(2026-12-05) "운영 DB에 DDL 19~29 적용하고, 배포단계를 나의 승인 없이 작업 하지 마." — 배포는 하지 않았다.
도구: `ops/prod/apply_ddl_prod.py`(--check / --backup / --apply --approved-2026-12-05). 접속 문자열·비밀번호는 출력·기록하지 않는다.

## 1. 적용 전 점검(읽기 전용)
- DB `farm_db`, 접속 역할 `farm_db_admin`, PostgreSQL 15.18, 스키마 `public`(+ PostGIS `topology`).
- `public` 기본 테이블 77개(DDL 18까지). DDL 19~29 흔적 11종 모두 없음(미적용).
- 데이터가 있는 테이블은 시드·기준정보뿐: code_category 12·code_detail 106·crop_master 5·nav_menu 33·permission 71·role_data_scope 7·role_permission 189·work_code 28. 업무 데이터 0행.
- 가드 조회: market_risk_log 0행, crop_cycle_id 형식 위반 0, field_code·variety_code·crop_code 하이픈 0 → DDL 20·29 안의 중단 가드에 걸리지 않음.
- `farm_app_user`의 public 스키마 사용·조회 권한 정상.

## 2. 백업
- `D:\WKS\backups\farm_db_public_pre_ddl19-29_20261205-153614.dump` (pg_dump -n public, custom 형식), 322,574바이트, sha256 `7451f350…6234b`, `pg_restore -l` 목차 695개 항목 확인.
- 롤백 방법: 위 백업으로 복원(업무 데이터가 없는 상태라 손실 없음). DDL 파일은 각각 BEGIN/COMMIT 한 트랜잭션이라 실패 시 해당 파일만 롤백된다.

## 3. 적용(019→029 한 파일씩, 모두 성공)
019 idempotency_key · 020 crop_cycle_id 형식·불변 트리거 · 021 phone_otp·audit_log.entity_ref·observation_photo 취소 열 · 022 app_user.must_change_password · 023 FIELD_WORKER에 CODE_MASTER_VIEW · 024 phone_otp signup 토큰 · 025 알림 재시도·동기화 유일 제약 · 026 재고 원장 품목 키 · 027 사용량 동기화 멱등 키 · 028 cost_log 투입 원천 인덱스 · 029 market_risk_log.farm_business_id·payment_log.updated_at/updated_by·sales_channel_name·cost_log.equipment_code_id·LAND_RENT_COST 시드·evidence_photo.description. 파일마다 적용 직후 흔적 확인 통과, 실패 0.

## 4. 적용 후 검증
- `public` 기본 테이블 77 → **79**(idempotency_key·phone_otp 추가). DDL 19~29 흔적 11종 모두 존재.
- 시드 증가: code_detail 106→107(LAND_RENT_COST), role_permission 189→190(FIELD_WORKER CODE_MASTER_VIEW). 그 외 데이터 변화 없음, 가드 값 모두 0 유지.
- **운영 `public` ↔ 새로 빌드한 임시 스키마(001+004~029)** 구조 비교: 열(이름·형·NULL 허용) 차이 0, 트리거 차이 0, 제약·인덱스 차이는 이름만 다른 외래키 1건(`inventory_txn_related_sales_log_id_fkey` ↔ `fk_inventory_txn_related_sales_log`, DDL 적용 전부터 있던 이름 차이이며 구조는 같음)과 PostGIS·빌드 도구 항목뿐.
- `farm_app_user`가 새 테이블 2개에 SELECT/INSERT/UPDATE/DELETE 가능(기본 권한 정상).
- 임시 스키마는 비교 후 삭제(고아 0).

## 5. 하지 않은 것
- 앱·워커·웹 배포(기동·서비스 등록·프록시)는 하지 않았다. 사용자 승인 전 금지.
- 운영 데이터 쓰기 없음(시드 2건은 DDL 안의 INSERT).
