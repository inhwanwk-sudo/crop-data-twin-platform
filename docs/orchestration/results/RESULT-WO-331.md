# RESULT-WO-331 — W3 게이트 후속(백엔드) (2026-11-30)

## 결과 요약
QA-D-074(백엔드분)·076·077 완료. 단일 프로세스 `pytest tests/backend tests/qa` **5000 통과 · 0 실패 · 0 skip**(38분 22초, `reports/junit-be-WO-331.xml`, 로그 `reports/run-WO-331-be.log`; 비밀 문자열 0건). 이전 4990건 + 신규 단위 1건 + 이름 변경으로 정식 TC 케이스 병합분 증가분. `ruff check backend` 0, `mypy app` 0(235 파일). `python -m app.db.sweep --drop`: 정리 대상 0(다른 pytest 없음 확인 후 실행). 라우트 중복 경고("Duplicate Operation ID")는 전체 로그에 없음.

## 1. QA-D-074 — 케이스 ID 정합 (단언 불변)
- `tests/backend/integration/payment/test_settlement_list.py`: `NEW-SETTLE-LIST-01..11` → `TC-FR-SETTLE-03-08..18-IT`. 마커 헬퍼가 `parametrize("tc", [id])` 로 pytest 이름에 `[TC-FR-SETTLE-03-08-IT]` 를 넣고 trace 마커도 유지. 함수명 `test_TC_FR_SETTLE_03_NN_…`.
- `tests/backend/integration/auth/test_auth_me_business_type.py`: `NEW-ME-BT-01..03` → `TC-FR-AUTH-13-11..13-IT`(`tcmark.tc`).
- 사전 증거: 변경 전 이름에는 TC-ID 가 없어 trace_check 가 집계하지 못함(QA-D-074). 사후: 두 파일 29건 통과(`reports/junit-be-WO-331-rename.xml`). 프런트 `settlement_list.spec.ts` 제목은 frontend 담당(미수정).

## 2. QA-D-076 — `GET /equipment/cost-summary` 중복
- `backend/app/modules/equipment/router.py` 의 죽은 핸들러와 쓰이지 않게 된 import·의존성 제거. 실제 매칭되던 `modules/cost/router.py` 핸들러(FR-EQUIP-02·03 태그, 모드: 작형 / 장비·기간)는 그대로 — 동작 변화 없음. 서비스 함수 `equipment.cost_summary_of_cycle` 는 cost 핸들러가 계속 호출.
- 독스트링 두 곳 갱신. `FR-EQUIP-02` 태그는 cost 라우터에 남아 있어 trace_check BE 상태 유지.
- 재발 방지: `tests/backend/unit/core/test_route_unique.py`(신규, 구조 가드 — 같은 메서드·경로 중복 등록 금지, 해당 경로 정확히 1개). `tests/qa/route_lint.py` 는 qa 소유라 건드리지 않음 — qa 가 R5 로 승격하길 권장.
- 선실패 증거는 없음(수정 전 상태로 되돌리는 git 금지). 중복은 QA-WO-329 전체 실행 경고로 이미 확인된 것이며, 신규 가드는 수정 후 통과.

## 3. QA-D-077 — `@trace` 주석(주석만, 기능 변경 없음; 총괄 승인 WO-331)
| FR | 위치 |
|---|---|
| FR-AUTH-04 | `backend/app/core/sensitive.py` `must_hide_sensitive`, `filter_sensitive` |
| FR-AUTH-12 | `backend/app/core/permissions.py` `evaluate`(역할·계정·데이터 범위·상태의 교집합) |
| FR-AUTH-03, FR-AUTH-19 | `backend/app/core/permissions.py` `require_distinct_actors`; `backend/app/modules/settlement/service.py` 정산 확정 직전 |
core 파일은 동결이지만 주석 줄만 추가(diff 확인: 추가 4줄 + settlement 1줄). 사유: 횡단 권한 FR 의 집행 지점을 trace_check 가 BE 태그로 인식하도록(ADR-0155).
FE 가드 태그(`frontend/src/shell/access.ts` 등, AUTH-03·12·19 FE)는 이 WO 범위 밖 — frontend WO 필요.

## trace_check dry-run (`--write` 안 함)
결함 0, junit 1178 케이스·카탈로그 1607. 계산 상태: FR-AUTH-06 Done(BE·FE·Test 모두 Done/Passing) · FR-AUTH-13 Done · FR-SETTLE-03 BE Done/FE Done/Test Passing(Overall 은 커밋 Evidence 대기라 In Progress) · FR-AUTH-04 BE Done · FR-AUTH-03·12·19 BE Done, **FE Not Started**(FE 태그 남음) · FR-EQUIP-02·03 변화 없음.

## 후속 요청
- qa: 라우트 린터에 중복 규칙 승격(선택), matrix 재기록.
- frontend: QA-D-074 `settlement_list.spec.ts`·준비 계정 spec 제목, QA-D-077 FE 태그.
- 커밋은 하지 않았다(WO 규칙). 진행 로그: `wo/WO-331.md`.
