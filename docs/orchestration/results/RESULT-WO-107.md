# RESULT-WO-107 — 필지·재배구획·임대차·소유자 변경·필지 배정 (FR-FIELD-01~05, FR-AUTH-02)

## ① 요약
**판정: 조건부 PASS (자기 보고, qa 재검증 전).** 대상 BE 케이스 44건(TC-ID 기준)이 모두 테스트로 존재하고 통과(111 테스트, 실패 0, skip 0). 단 케이스 문구와 승인된 명세·시드가 어긋나는 5건은 명세·시드 쪽으로 구현했다(§5 A, qa 정정 요청). `ruff check backend tests/backend` 통과, `mypy backend/app` 오류 0.
- 수정 가능 경로 밖 수정 0건(진행 로그 한 줄씩 `docs/orchestration/wo/WO-107.md` 추가 + 이 RESULT). `core/**`·`main.py`·DDL·PRD·API·화면·Permission·matrix·test_cases·DECISIONS·`tests/qa` 수정 0건. 커밋·푸시·설치·git 되돌리기 0건, 운영 farm_db public 접근 0건(임시 스키마 `test_<hex>`만), `.env` 값 비기록, 매트릭스 상태 갱신 0건.
- 테스트 먼저: 구현 전 실패 실행 저장 `reports/first-run-field-before-impl.xml`(111건 전부 실패, 원인 404 NOT_FOUND = 라우트 없음).

## ② 변경 파일
신규 코드: `backend/app/modules/field/{__init__,schemas,gates,access,service,router}.py`
신규 테스트: `tests/backend/integration/field/{conftest,field_tcmark,test_field_crud,test_field_owner,test_field_plots,test_field_lease,test_field_assignment_scope}.py`
(팩토리 새 파일은 만들지 않고 폴더 conftest 안에서 `RowFactory` 사용.) `main.py`는 모듈 자동 등록으로 연결됨.

## ③ 실행 명령과 최초 실행 결과
1. 구현 전: `python -m pytest tests/backend/integration/field -p no:cacheprovider -q --junitxml=reports/first-run-field-before-impl.xml` → 111 tests, 111 failures.
2. 구현 후 최초 실행: `python -m pytest tests/backend/integration/field -p no:cacheprovider -q -x --junitxml=reports/junit-it-field.xml` → **111 passed in 353.52s** (재시도 없음, JUnit `reports/junit-it-field.xml`).
3. `ruff check backend tests/backend` → All checks passed. `mypy backend/app` → no issues in 100 source files.
4. 참고(수정 안 함): `tests/qa/test_permission_matrix.py` 2건 실패 — §6 C. `tests/qa/test_route_lint.py::test_no_lint_violation_on_registered_routes` 실패는 내 라우트와 무관(WO-103 계열 R3 9건; field 라우트 위반 0건).

## ④ TC 통과표 (모두 PASS, 테스트 이름에 TC-ID, `@trace FR-FIELD-xx`/`FR-AUTH-02`)
| FR | TC-ID(IT) | 결과 |
|---|---|---|
| FR-FIELD-01 | 01-01, 01-02, 01-03, 01-04, 01-07, 01-08 | PASS 6/6 |
| FR-FIELD-02 | 02-01, 02-02(부분*), 02-03, 02-04, 02-05, 02-06, 02-07, 02-10, 02-11, 02-12, 02-14 | PASS 11/11 |
| FR-FIELD-03 | 03-01, 03-02(부분*), 03-03, 03-06, 03-07(부분*), 03-08, 03-09 | PASS 7/7 |
| FR-FIELD-04 | 04-01, 04-02, 04-03(부분*), 04-04, 04-05, 04-06, 04-07, 04-08, 04-09, 04-10, 04-13, 04-14, 04-15 | PASS 13/13 |
| FR-FIELD-05 | 05-01, 05-02, 05-03, 05-06(부분*), 05-07 | PASS 5/5 |
| FR-AUTH-02 | 02-01, 02-04 | PASS 2/2 |
`*` = 케이스 문구 일부를 명세·시드 기준으로 해석(§5 A). 케이스 원문과 다른 부분은 테스트 주석에 CONFLICT/ASSUMPTION으로 표시.
추가(비 TC) 테스트: QA-D-004 회귀(실제 필지 라우트로 ①③④⑤ 확인), QA-D-005 회귀(FW(A)+FO(B), 농가 파라미터 없이 필지 경로만 — 403, 목록은 빈 목록), 필지코드 동시 생성 8건 유일, 코드 소진 422, 위치 다각형 검증, 구획 면적 축소 422, 배정 생성·종료·이력·대상 규칙·권한.

## ⑤ 설계 공백·불일치 (가정 포함) — 메인 세션이 PENDING_DECISIONS에 올릴 것

### A. 케이스 ↔ 명세·시드 불일치 (qa 정정 요청)
1. **TC-FR-FIELD-02-02 / 03-02 / 04-03 단계 ①**("필수 필드를 하나씩 제거 → 400"): PATCH 는 부분 수정이므로 누락은 오류가 아니다(ADR-0166 선례). 단계 ②(빈 문자열·형식 위반)와 명시적 null 은 400 으로 구현·검증. 04-05(POST lease)·01-03/05-02(POST fields)의 필수 제거는 그대로 400.
2. **TC-FR-FIELD-03-07**: "SYS_ADMIN 200" 이나 DDL 18 시드에서 SYS_ADMIN 은 FIELD_UPDATE 가 없고, 같은 FR 의 02-07/03-03 은 SA 를 거부 역할로 둔다. 시드를 따라 SA(계정 내 역할) PATCH 는 403. 소유자 변경 규칙 함수(`service.may_change_owner`)는 FARM_OWNER·SYS_ADMIN 을 허용하므로 시드에 코드가 부여되면 바로 성립(단위 테스트 있음). 권장: 케이스에서 SA 200 제거, 또는 SYS_ADMIN 에 FIELD_UPDATE 부여를 설계 변경으로 결정.
3. **TC-FR-FIELD-05-06 전반부**("같은 농장에서 field_code 'F01' 2회 등록 → 409/400"): 명세·PD-30 은 서버 채번(요청 본문에 field_code 없음). 본문에 `field_code` 를 보내면 400(`extra_forbidden`), PATCH 로 바꾸면 400 으로 검증. 유일성은 순차 채번·동시 8건·DB UNIQUE 로 검증. FR-FIELD-05 문장("시스템관리자가 코드를 부여")과 서버 채번의 관계는 설계 확인 필요.
4. **TC-FR-FIELD-01-02/02-01/04-03 등 본문 예**(`location:'테스트'`, `ownership_type:'테스트'`, `is_renewed:'테스트'`)는 자리표시값이라 타입·CHECK 와 맞지 않는다(location 은 Polygon, ownership_type 은 OWNED/LEASED). 유효값으로 시험.
5. **TC-FR-FIELD-01-03 필수 목록**은 name·location·area_m2·soil_type 만이다. irrigation_type·ownership_type·drainage_type·address·lot_number 는 선택으로 구현.

### B. DDL 11 ↔ ADR-0108·API 불일치 (field_assignment) — **설계 확인 필요**
ADR-0108 본문과 API(`/fields/{id}/assignments`)는 **필지 단위**(필지 ID·계정 ID·시작/종료일·사유)인데, 적용된 DDL 11 `field_assignment` 는 **작형(`crop_cycle_id`) 단위**이고 필지·계정 열이 없으며 종료는 `revoked_at/revoke_reason`(사유 NOT NULL)이다. core `accessible_field_ids` 도 작형 조인으로 구현돼 있다. DDL 수정 금지라 **DDL 에 맞춰 구현**했다.
- `POST /fields/{id}/assignments` 본문 `{app_user_id | user_id(둘 중 정확히 하나), crop_cycle_id}`; 작형은 이 필지 소속이어야 한다(아니면 422).
- ADR-0108 #5 "같은 사용자·필지의 현재 배정은 한 행"을 필지 단위로 검사(같은 필지의 다른 작형이어도 현재 배정이 있으면 409 `CONFLICT`).
- 종료 `POST /field-assignments/{id}/end` 본문 `{reason}` 필수(DDL CHECK), 이미 종료면 409. 응답은 `ended_at`/`end_reason`/`is_current`로 매핑. 감사 `CREATE`/`REVOKE`.
- 배정 대상은 같은 계정의 활성 구성원 중 미회수 FIELD_WORKER 또는 FARM_MANAGER 역할 보유자(DDL 11 주석, ADR-0096 후보). 그 외 422. ADR-0108 문구는 "활성 구성원"만이라 더 좁은 해석 — 확인 필요.
- 결과: 작형이 없는 필지에는 배정할 수 없다(FIELD_WORKER 는 작형 생성(W2) 이후부터 필지를 본다). 필지 단위가 맞다면 DDL 변경(예: `field_id`, `farm_business_id`, `ended_on` 추가)이 필요 → 메인 세션 결정.
- 배정 3개 엔드포인트는 명세 표·FR 연결이 없어 `@trace FR-FIELD-01, FR-AUTH-02` 로 보조 구현(PD-11). 권한 `FIELD_ASSIGN`(FARM_OWNER·FARM_MANAGER) — ADR-0108 은 FIELD_UPDATE 라고 했으나 시드 71개에 `FIELD_ASSIGN` 이 있고 PD-11 이 이를 지정.

### C. 구현 가정(명세에 없어 외부 동작에 영향; 보수적 기본값)
1. 필지코드: 영문 대문자 1자 + 숫자 2자리 `A01`~`Z99`, 계정 내 순차(계정 행 `FOR UPDATE`로 직렬화), 취소 필지의 코드도 재사용 안 함, 소진 시 422 `UNPROCESSABLE`. 기존 비규격 코드(예: 팩토리 `F00001`)는 순번 계산에서 제외(PD-30).
2. `location` = GeoJSON Polygon(WGS84, 닫힌 고리 ≥4점, PostGIS `ST_IsValid` 통과), 응답도 GeoJSON. 명세에 형태가 없어 정했다(계정 위치는 WO-104 가 Point 로 정함).
3. PATCH `/fields/{id}` 는 명세 열(name, location, address, lot_number, ownership_type, drainage_type, owner_id, reason)만 허용. **area_m2·soil_type·irrigation_type 수정 불가**(명세에 없음 → 400) — 면적 정정 경로는 설계 공백(구획 합 규칙과 연동). `farm_business_id`·`field_code` 변경은 400. 값이 그대로면 변경·감사 없음(200).
4. `reason` 은 owner_id 변경 때만 필수(400), 그 외 PATCH 는 선택(저장 시 감사 사유로 기록). 소유자 변경은 FARM_OWNER·SYS_ADMIN 만(그 외 403, 같은 값 재전송은 변경 아님), 새 소유자는 같은 계정의 ACTIVE 구성원이며 미회수 역할 보유(아니면 422 `UNPROCESSABLE`). 감사는 `UPDATE` 한 행(전후값에 owner_id, 사유, 행위자 역할은 FARM_OWNER/SYS_ADMIN 우선).
5. `POST /fields` 에서 기본 대표자와 다른 `owner_id` 를 지정하는 것도 같은 규칙(FO·SA 만, 구성원 검사). `farm_business_id` 는 쿼리 필수(본문에 있으면 쿼리와 같아야 함, 아니면 403).
6. 취소: 필지·구획은 진행 중 작형(PLANNED/IN_PROGRESS/HARVESTED)이 있으면 409 `INVALID_STATE_TRANSITION`(명세의 409 에 코드 지정 없음 → 등록된 코드 중 가장 가까운 것). 이미 취소 409. 취소된 필지의 PATCH·구획·계약·배정 등록은 409. 필지 취소가 활성 구획·계약을 연쇄 취소하지는 않는다.
7. 중복 구획 코드·현재 배정 중복은 409 `CONFLICT`(ADR-0165), 구획 면적 합 초과·필지 면적 없음·임대 아닌 필지의 계약·부적격 대상은 422 `UNPROCESSABLE`. 구획 면적 축소가 "소속 작형 면적 합" 아래로 내려가는 경우의 합 = 진행 중 3상태 작형의 `cultivation_area_m2` 합(그 밖 상태는 제외; 명세에 상태 범위가 없어 가정). 구획 수정은 `reason` 필수(400), `plot_code` 변경 400.
8. 임대차: `lessor_name`·시작일·종료일·`rent_amount`(≥0) 모두 필수(04-15 기본안), 종료일 ≥ 시작일(400), `is_renewed` 기본 false(엄격 bool), 임대(LEASED) 필지만 등록(아니면 422), 기간 겹침은 검사하지 않음. PATCH 는 `is_renewed`·`contract_end_date` 만. 이력은 취소 제외 목록, `?include_cancelled=true` 로 포함.
9. 조회 권한: GET /fields·구획은 FIELD_VIEW(FIELD_WORKER 는 현재 배정 필지만, 그 외 필지는 403·목록에서 제외), 계약은 FIELD_LEASE_MANAGE(FW 403), 배정 조회·지정·종료는 FIELD_ASSIGN. 목록은 `{"items":[...]}`, 기본 취소 제외. 존재하지 않는 id 는 권한 없는 호출자와 구분하지 않고 403(WO-104 선례).
10. `GET /fields/{id}`(단건)은 명세에 없어 만들지 않았다(SCR-FIELD 상세는 목록 항목으로 충분).
11. 낙관적 잠금(`expected_updated_at`)은 금전·승인 API 가 아니라 적용하지 않았다(ADR-0059). Idempotency-Key 대상 엔드포인트 아님.

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- A. **core 공용화 요청**: `app/modules/field/access.py`(`visible_field_ids`, `require_field_access`)는 core 함수의 얇은 래퍼다. W2 이후 WO 가 `core.permissions.accessible_field_ids` 를 직접 쓰면 충분하므로 core 이동 불필요, 래퍼 유지 여부는 W2 가 판단.
- B. **작형 WO(WO-201)**: 작형 생성·취소 시 필지코드·구획(`field_plot_id`, `plot_code` 사본)·배정 규칙과 `crop_cycle.status` 의 진행 중 정의(PLANNED/IN_PROGRESS/HARVESTED)를 이 모듈과 맞출 것. 배정이 작형 단위이므로 새 작형을 만들면 기존 배정은 따라오지 않는다(FIELD_WORKER 접근 유지는 별도 규칙 필요 → §5 B 결정에 연동).
- C. **tests/qa 하네스(WO-116)**: `test_permission_matrix.py` 2건은 경로의 `{field_id}`·`{plot_id}`·`{lease_contract_id}` 를 임의 UUID 로 치환해 호출하므로 필지·구획·계약·배정 라우트(허용 역할 포함)가 403 이 된다(필지가 존재하지 않음). 하네스가 실제 행을 만들어 치환하도록 갱신 필요(WO-104 §5 C 와 같은 유형). `POST /fields`·`GET /fields` 는 `?farm_business_id=` 를 받아 하네스 가정에 맞는다. QA-D-004 의 필지 API 재확인(①④)은 내 회귀 테스트로 통과, QA-D-005 도 실제 라우트로 통과 — qa 가 결함 상태를 갱신.
- D. 프런트(WO-114): 위치는 GeoJSON Polygon, 소유자는 로그인 ID 문자열(`owner_id`), 배정 요청은 작형 선택 필요.

## ⑦ Evidence
커밋·PR 없음(웨이브 종료 시 메인 세션). JUnit: `reports/junit-it-field.xml`(통과 111/111), 구현 전 실패 `reports/first-run-field-before-impl.xml`.

## ⑧ 남은 일
- qa: 케이스 정정 요청(§5 A 1~5), tests/qa 하네스 갱신, 독립 재검증, QA-D-004·005 상태 갱신.
- 메인 세션: §5 B(field_assignment 단위·DDL 변경 여부)와 §5 A-2(SYS_ADMIN 필지 수정 권한), C 의 가정을 PENDING_DECISIONS 에 기록.
