# RESULT-WO-233 — W2 화면 후속 보강 (QA-D-064, QA-D-057 FE)

## 1. 변경 요약
- **QA-D-064 (SCR-LABOR-01, FR-LABOR-07)**: `features/labor/components/HoursPanel.vue`
  - ACCOUNT_MANAGE 보유자(FARM_OWNER·ACCOUNT_MANAGER)는 기존 경로 유지(`GET/PATCH /farm-businesses/{id}`).
  - ACCOUNT_MANAGE 없이 LABOR_MANAGE 만 가진 역할(FARM_MANAGER)은 `GET /farm-businesses/{id}/labor-settings` 로 읽고 `PATCH /farm-businesses/{id}` 에 `labor_hours_per_day`+`reason`+`expected_updated_at` 만 보낸다. 계정 상세 호출은 없다.
  - 둘 다 없으면 기존처럼 요청 0건, 버튼 비활성+사유(문구를 "인력 관리 또는 영농경영체 관리 권한"으로 정정).
  - `labor/api.ts`(`getLaborSettings`/`saveLaborSettings`), `labor/types.ts`(`parseUpdatedAt`) 추가.
- **QA-D-064 연장(SCR-WORK-01 인력 정정)**: `work_log_admin/components/UsagePanel.vue` 가 FARM_MANAGER 에게도 labor-settings 로 환산 시간을 읽는다(`WorkLogPage.vue` 가 `farmHours`=ACCOUNT_MANAGE||LABOR_MANAGE, `hoursViaSettings` 전달).
- **QA-D-057 FE (SCR-WORK-01, FR-WORK-06)**: 조회 조건에 '취소 포함' 체크박스(WORK_PLAN_UPDATE 보유 시에만 표시), 켜면 `GET /work-logs?include_cancelled=true`. 취소 행은 '취소됨' 배지로 표시하고, 상세에서 정정·기록 취소는 기존 규칙대로 비활성(읽기 전용). 초기화 시 해제. `work_log_admin/api.ts`, `pages/WorkLogPage.vue`.
- 공유 파일(api client, 사이드바 규칙) 무수정.

## 2. 테스트 (테스트 우선)
- 실패 JUnit: `reports/junit-first-fe-WO-233-e2e.xml` (구현 전 desktop 5건 실패·49 통과).
- 이후: `reports/junit-fe-wo233-e2e.xml` — labor_screen + work_log_admin.spec, desktop+mobile **106 통과·0 실패**. vitest **512 통과**(신규 1), typecheck 0.
- 실백엔드(임시 스키마 `test_<hex>`, 드라이버는 저장소 밖 스크래치패드 `w233_real.py`): `reports/junit-fe-wo233-real.xml` — `labor.real.ts` **3/3 통과**, 3번째 테스트의 `test.fail` 마커 제거함. 스키마는 드라이버가 자기 것만 DROP, `python -m app.db.sweep` 고아 0.
- 변경/추가한 테스트:
  - `labor_screen.spec.ts` TC-FR-LABOR-04-06-E2E, TC-FR-LABOR-07-04-E2E: "FARM_MANAGER 는 하루 환산 시간 저장 비활성" 단언을 ADR-0177 #5 에 맞춰 "읽기(labor-settings)·저장(hours 단독, expected_updated_at) 가능"으로 **계약 변경에 따라 교체**(약화 아님; 근거 QA-D-064, 케이스 ID 유지). `fakeLabor.ts` 에 labor-settings·LABOR_MANAGE 부분 PATCH 추가.
  - `work_log_admin.spec.ts` 신규 2건(QA-D-057 취소 포함 조회, QA-D-064 FM 인력 정정 환산 시간), `fakeWorkLog.ts` 에 `include_cancelled`(WORK_PLAN_UPDATE 아니면 403)·labor-settings 추가.
  - `tests/frontend/unit/labor/types.test.ts` `parseUpdatedAt`.

## 3. 보수적 판단과 한계
- ACCOUNT_MANAGE 보유자는 기존 경로·본문(expected_updated_at 없음)을 유지해 기존 케이스를 흔들지 않았다.
- '취소 포함'의 "WORK_PLAN_UPDATE 없으면 숨김" 단독 E2E 는 불가: SCR-WORK-01 라우트 가드가 이미 WORK_PLAN_UPDATE 를 요구해 그 권한 없이는 화면에 도달할 수 없다(TC-FR-WORK-07-11 이 차단을 증명). 코드에는 조건을 이중으로 둠.
- `work_log_admin/real/work_log_admin.real.ts`(WO-224 소유)는 자체 시드가 필요해 WO-232 드라이버로는 시드 불일치로 실패(내 변경과 무관, 목 E2E 로 대체 검증). 취소 포함 조회의 실백엔드 E2E 는 해당 드라이버가 있을 때 추가 권장.
- matrix/test_cases.csv 미수정. DEFECTS.md 는 소관 외라 수정하지 않음: QA-D-064 는 Closed(FE) 로, QA-D-057 은 Closed(FE) 로 갱신 권장.
- 커밋·푸시·git 되돌리기·운영 DB 쓰기 없음.
