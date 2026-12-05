# RESULT-WO-108 — 농가 데이터 이용 정책·동의 기록·철회 (FR-CONSENT-01~04)

## 1. 요약
**PASS (조건부)**: BE 케이스 29건(TC-FR-CONSENT-01/02/03/04 중 IT) 전부 통과, skip 0. 단 케이스 원문 중 "reason 없으면 400"(02-04, 03-04, 04-03) 반쪽은 승인된 API 명세(`reason?` 선택)와 충돌하여 명세 기준으로 작성했다(§5, qa 정정 요청).
테스트-우선: 구현 전 실행 `reports/first-run-wo108-before-impl.xml` = 73 failed. 구현 후 `reports/junit-it-consent.xml` = 73 passed / 0 failed / 0 skipped.

## 2. 변경 파일 (수정 가능 경로 밖 0건)
- `backend/app/modules/consent/{__init__,schemas,service,router}.py` (신규)
- `tests/backend/integration/consent/{conftest,consent_tcmark,test_data_policy,test_consents}.py` (신규)
- 공유 파일 변경 없음(라우터는 main.py 자동 등록). `tests/qa`, DDL, 문서 미수정.

## 3. 실행 명령과 결과
- `python -m pytest tests/backend/integration/consent -p no:cacheprovider --junitxml=reports/junit-it-consent.xml` -> 73 passed (임시 스키마 `test_<hex>`, public 미사용)
- `ruff check backend/app/modules/consent tests/backend/integration/consent` -> 통과. `mypy backend/app` -> 오류 0.
- 참고: `ruff check backend tests/backend` 전체는 타 WO 파일(invitation/service.py, field/conftest.py, test_invitation_cancel.py)의 기존 오류가 있어 실패한다(WO-106/107 소관, 본 WO 파일 0건).
- 최초 실행에서 04-08 1건이 실패했다(uuid[] 파라미터 캐스트·테스트의 UUID 비교 오류, 코드·테스트 결함이었고 케이스 약화 없음). 수정 후 전부 통과.

## 4. TC 통과표
통과: TC-FR-CONSENT-01-01, 01-02, 01-03, 01-04, 01-05, 01-08, 01-09 / 02-01, 02-02, 02-03, 02-04*, 02-05, 02-08, 02-09 / 03-01, 03-02, 03-03, 03-04*, 03-05, 03-08, 03-09 / 04-01, 04-02, 04-03*, 04-04, 04-07, 04-08 (전부 IT). 실패 0.
(* = §5 충돌 참조: 감사 전후값·행위자·역할·사유 보존 부분은 검증, "reason 없으면 400" 부분은 명세대로 미적용)

## 5. 설계 공백·불일치 (가정 포함)
1. **케이스↔명세 충돌**: TC-FR-CONSENT-02-04 / 03-04 / 04-03 "reason 없이 / 있이 호출 후 audit_log 조회 → reason 없으면 400". API 명세 Core v1.26 §14.1 은 POST consents·revoke 의 본문을 `consent_type, reason?`(선택)로 정의하고, 같은 케이스군의 HAPPY·ACCEPT(02-02, 02-08, 04-01, 03-02)는 reason 없는 본문 `{consent_type}`로 2xx(201)를 기대한다. 즉 케이스 내부도 충돌. 명세 기준으로 구현(reason 선택, 주면 audit_log.reason 저장). qa 정정 요청: 해당 3 케이스의 "reason 없으면 400"을 정책(PATCH data-policy 만 reason 필수, 01-04)과 맞게 재정의.
2. `consent_log` 에 revoked_by·reason·created_at 열이 없다(DDL 16 포함). 가정: 철회 처리자·사유는 `audit_log`(performed_by, reason; entity_id = 새 consent_id)에서 조회해 응답에 `processed_by`/`reason` 으로 보여 준다. 철회 행의 `granted_by` 는 NULL. 현재 상태는 "마지막 행 = COALESCE(granted_at, revoked_at) 최신, 동률 시 consent_id". 영구 필요 시 DDL 보강(`revoked_by`, `reason`, `created_at`) 검토 요청.
3. 가정: 이미 GRANTED 인 유형의 재부여, GRANTED 가 아닌 유형의 철회는 `409 INVALID_STATE_TRANSITION`(명세는 "409"만 명시). 철회 후 재부여는 허용(03-09).
4. 가정: 본문에 `scope_type/scope_ref_id/terms_version/data_category`를 받지 않는다(extra=forbid → 400). 행은 DDL 기본값(scope_type FARM, 나머지 NULL, FARM 이면 scope_ref_id NULL 은 DB CHECK). 상태 판정은 scope_type='FARM' 행만 사용.
5. 정책 PATCH 감사: action `UPDATE`, entity `farm_data_policy`(policy_id). 첫 변경 시 행 생성, before = 기본값 `FARM_ONLY`. 동의 감사 action 은 `GRANT`/`REVOKE`(entity `consent_log`). action_type 은 자유 텍스트라 새 상태값 도입 아님으로 판단.
6. 응답 `updated_by`/`processed_by` 는 로그인 `user_id`(ADR-0090). 정책 GET 응답 형태(`current` 배열: consent_type/status/consent_id)는 명세에 구체 스키마가 없어 보수적으로 정함.
7. DB 수준 불변(UPDATE/DELETE 차단 트리거)은 DDL 에 없다. 앱 규칙(UPDATE/DELETE 엔드포인트 없음 + 코드가 INSERT 만) 으로 보장하며 TC-DB-05 는 WO-001 소관.
8. 04-08 "판정 함수": `service.ai_training_eligible_farms(conn, farm_ids)` / `is_ai_training_allowed(conn, farm_id)` — 마지막 AI_TRAINING 행이 부여일 때만 대상. 학습 파이프라인(FR-CONSENT-05·06)은 미구현. 물리 AI 권한은 동의 유형으로 만들지 않음(`PHYSICAL_AI` 는 400 테스트).
9. 권한: CONSENT_VIEW = FARM_OWNER·ACCOUNT_MANAGER, CONSENT_MANAGE = FARM_OWNER(DDL 18 시드). SYS_ADMIN 은 해당 코드 없음 → 403. 라우트는 경로의 `farm_business_id` 로 `farm_required=True`.

## 6. 공유 파일 변경 요청·다음 WO 메모
- 요청 없음. FE(WO-115)는 응답 형태 `{items[], current[]}` 와 201 상태, 409 코드를 사용.
- ruff 전체 실행 실패 원인은 타 WO 파일(위 §3).

## 7. Evidence
커밋은 웨이브 종료 시 메인 세션. JUnit: `reports/junit-it-consent.xml`, 구현 전: `reports/first-run-wo108-before-impl.xml`.

## 8. 남은 일
qa 독립 검증(WO-116) 및 §5-1 케이스 정정. 매트릭스 상태 갱신은 qa.
