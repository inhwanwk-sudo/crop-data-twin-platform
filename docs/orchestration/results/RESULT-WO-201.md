# RESULT-WO-201 — 작형: crop_cycle_id 채번·상태 전이·구획 중복 검증·목표값 (FR-CYCLE-01~08)

## ① 요약
**판정: 조건부 PASS (자기 보고, qa 재검증 전).** WO 대상 BE 케이스 42건(TC-ID 기준)이 모두 테스트로 존재하고 통과했다(작형 통합 90 + 작형 단위 30 + core 취소 단위 3 = 123, 기존 core 단위 84 회귀 포함 207건, 실패 0, skip 0). `ruff check backend tests` 통과, `mypy backend/app` 오류 0. W1 회귀 0(§3의 전체 회귀).
조건부인 이유(자기 판정, 숨기지 않음):
- **TC-FR-CYCLE-07-09, TC-FR-CYCLE-08-07은 케이스 문구의 일부(W3 손익 API, 작업일지·판매 API)가 W2에 없어 W2가 증명할 수 있는 부분만 검증했다**(§5 A-3·A-4, §6). qa가 PD-17 재지정 때 W3로 이월할지 정해 달라.
- `tests/qa/test_permission_matrix.py` 2건이 **새 라우트의 경로 파라미터 `crop_cycle_id`용 `World.ids` 해석기 미등록**으로 실패한다. 이 WO는 `tests/qa`를 고치지 않는다(WO-216에서 qa가 등록, PD-37). 같은 검증을 작형 라우트 6개 전체에 대해 `tests/backend/integration/crop_cycle/test_cycle_read_scope.py::test_permission_matrix_of_every_cycle_route`로 별도 수행해 통과했다.
- 설계 공백 2건(§5 B-1 식별자 전역 유일성, B-2 중복 판정 기준)은 보수적 기본값으로 구현했다. B-1은 결정이 필요하다.

수정 가능 경로 밖 수정 0건(진행 로그 한 줄씩 `wo/WO-201.md`에 추가 + 이 RESULT). 공유 파일 예외는 `backend/app/core/cancel.py` 한 곳. 커밋·푸시·설치·git 되돌리기 0건, 운영 farm_db public 접근 0건(임시 스키마 `test_<hex>`만), `.env` 값 비기록, 매트릭스 갱신 0건.
테스트 먼저: 구현 전 실패 실행을 `reports/junit-first-WO-201.xml`로 저장했다(87 실패·4 통과·수집 오류 1: 모듈·라우트 없음 → 404 NOT_FOUND / ImportError. 통과 4건은 "필드 없음" 성격의 core 취소 단위 테스트).

## ② 변경 파일
공유 파일(예외, 최소 변경): `backend/app/core/cancel.py` — `PkValue = uuid.UUID | str` 별칭을 두고 `_snapshot`·`_finish`·`cancel_with_columns`·`deactivate`·`cancel_with_status`의 `pk_value` 타입을 확장, 모듈 docstring 갱신. **동작은 한 줄도 바꾸지 않았다**(`audit.record`가 이미 UUID→`entity_id`, 문자열→`entity_ref`로 분기하고 SQL 바인딩은 두 타입 모두 동작). 따라서 "문자열 키를 `entity_ref`로 넘기게 하는" 변경은 타입 확장만으로 충족된다.
신규 코드: `backend/app/modules/crop_cycle/{__init__,rules,schemas,service,gates,router}.py` (`main.py`는 모듈 자동 등록으로 연결됨)
신규 테스트:
- `tests/backend/unit/crop_cycle/test_cycle_rules.py` (순수 규칙: 합성·순번·경계값·전이표)
- `tests/backend/unit/core/test_core_cancel_str_key_unit.py` (취소 헬퍼 문자열 키, DB 없음)
- `tests/backend/integration/crop_cycle/{conftest,cycle_tcmark,test_cycle_create,test_cycle_overlap,test_cycle_transitions,test_cycle_patch,test_cycle_read_scope,test_cycle_services}.py`
참고: 팩토리 새 파일은 만들지 않고(세션 월드가 폴더 conftest에 있음) 기존 `RowFactory`·`create_user`·`add_membership`을 사용했다.

## ③ 실행 명령과 최초 실행 결과
1. 구현 전: `python -m pytest tests/backend/unit/crop_cycle tests/backend/unit/core/test_core_cancel_str_key_unit.py tests/backend/integration/crop_cycle -p no:cacheprovider -q --junitxml=reports/junit-first-WO-201.xml --continue-on-collection-errors` → 87 failed, 4 passed, 1 error.
2. 구현 후 첫 통합 실행: 88건 중 2건 실패(테스트 쪽 오류 — UUID/문자열 비교, 필지코드 직접 삽입이 채번을 오염) → 테스트 수정 후 재실행 통과. **구현 코드는 이 두 번의 사이에 바뀌지 않았다.** (WO 규정상 재시도 초록은 불인정이므로 이 사실을 밝힌다.)
3. 마지막 확인 실행(영향 폴더, WO 검증 명령): `python -m pytest tests/backend/integration/crop_cycle tests/backend/unit/crop_cycle tests/backend/unit/core tests/backend/integration/field -p no:cacheprovider --junitxml=reports/junit-it-crop_cycle.xml` → 321 passed, 1 failed in 290 s(실패 1건은 내 권한 매트릭스 보조 테스트의 단언 오류: 외부 계정이 **자기 농가**의 목록을 읽으면 200이 맞는데 비어 있어야 한다고 단언 — 구현이 아니라 테스트 수정, 이후 "자기 농가 작형만 보임"으로 정정). 정정 후 `python -m pytest tests/backend/integration/crop_cycle tests/backend/unit/crop_cycle tests/backend/unit/core -p no:cacheprovider --junitxml=reports/junit-it-crop_cycle.xml` → **207 passed, 0 failed, 0 skipped** (JUnit `reports/junit-it-crop_cycle.xml`; field 통합 폴더는 위 첫 실행에서 전부 통과, 이후 변경 없음)
4. 전체 회귀: `python -m pytest tests/backend tests/qa -p no:cacheprovider -q --junitxml=reports/junit-w2-wo201-full.xml` → **1779 passed, 3 failed** in 1132 s (W1 종료 시 1659 → +120). 실패 3건: ① 위의 내 보조 테스트 단언 오류(정정·통과 확인) ② ③ `tests/qa/test_permission_matrix.py` 2건 = `crop_cycle_id` 해석기 미등록(WO-216, 위 §1). **W1 회귀 0.** (JUnit `reports/junit-w2-wo201-full.xml`, 로그 `reports/wo201-full.log`)
5. `ruff check backend tests` → All checks passed. `mypy backend/app` → no issues in 105 source files.

## ④ TC 통과표 (모두 PASS, 테스트 이름에 TC-ID, `@trace FR-CYCLE-xx`)
| FR | TC-ID(IT/UT) | 결과 |
|---|---|---|
| FR-CYCLE-01 | 01-01, 01-02, 01-03, 01-06 | PASS 4/4 |
| FR-CYCLE-02 | 02-01, 02-02, 02-03, 02-06, 02-07(UT) | PASS 5/5 |
| FR-CYCLE-03 | 03-01, 03-02, 03-03, 03-04, 03-05, 03-08, 03-09 | PASS 7/7 |
| FR-CYCLE-04 | 04-01, 04-02, 04-03, 04-06 | PASS 4/4 |
| FR-CYCLE-05 | 05-01, 05-02, 05-03, 05-06, 05-07, 05-08(UT) | PASS 6/6 |
| FR-CYCLE-06 | 06-01, 06-02, 06-05 | PASS 3/3 |
| FR-CYCLE-07 | 07-01, 07-02, 07-03, 07-04, 07-05, 07-08, 07-09(부분*) | PASS 7/7 |
| FR-CYCLE-08 | 08-01, 08-02, 08-03, 08-06(UT), 08-07(부분*), 08-08 | PASS 6/6 |
`*` = 케이스 문구의 W3 이후 부분은 증명하지 못함(§5 A). 같은 문구의 케이스(01-01/02-01/04-01/05-01/07-03/08-01 등)는 한 테스트를 TC-ID별로 파라미터화해 각각 실행한다.
추가(비 TC) 검증: 채번 동시성 12건·두 계정 10건(고유 번호 0001~…), 동시 중복 6건 중 1건만 201, 하이픈 400, 핵심 속성 11개 PATCH 400(DB 불변), DB 트리거 직접 UPDATE 거부, 작형 라우트 6개 × 역할 7 권한 매트릭스, 취소 헬퍼 문자열 키의 `entity_ref` 감사(실DB)·UUID 키 불변, 공개 서비스 함수, 시즌 마감 `CLOSED_PERIOD`+재오픈 안내, FIELD_WORKER 배정 종료 후 목록 제외, 민감 필드 제거.

## ⑤ 설계 공백·불일치 (가정 포함) — 메인 세션이 PENDING_DECISIONS에 올릴 것

### A. 케이스 ↔ 명세 불일치 (qa 정정 요청, 원문 보존)
1. **TC-FR-CYCLE-05-06 / 05-07 상태 코드**: WO 본문 "위반 422", API 명세 Core v1.26 §3 POST `/crop-cycles` 행 "순번 중복·기간·면적 중복은 `409`" + 같은 행 "구획 면적 초과 시 `422`", 케이스 05-06 "400/409", 05-07 "409/422". **구현**: 겹치는 기간+면적 합 초과(또는 면적을 몰라 판정 불가) = `409 CONFLICT`, **작형 하나가 자기 필지·구획 면적을 넘음** = `422 UNPROCESSABLE`. 모든 케이스 문구를 만족하는 조합이다. 한쪽으로 통일하려면 결정이 필요하다(권장: 현행 유지).
2. **TC-FR-CYCLE-07-02 단계 ①**("필수 필드를 하나씩 제거 → 400"): PATCH는 부분 수정이라 누락은 오류가 아니다(WO 공통 규칙, ADR-0166 선례). 단계 ②(`target_harvest_qty`=-1·0, `target_revenue_amount`=-1)와 문자·불리언·범위 초과·미정의 필드는 400으로 검증. 명시적 `null`은 NOT NULL 열이 아니므로 "목표 미설정"으로 지운다(200).
3. **TC-FR-CYCLE-07-09**("목표 없는 작형의 profit-summary 조회 → '목표 미설정'"): `GET /crop-cycles/{id}/profit-summary`는 W3(FR-PROFIT-08) 소관이라 W2에 없다. W2가 소유한 부분만 검증: 목표를 입력하지 않으면 NULL, 지우면 다시 NULL, 계획 이후 수정 409. **qa: 이 케이스의 profit-summary 부분을 W3로 재지정 요청.**
4. **TC-FR-CYCLE-08-07**("작업일지·비용·판매·손익 API에서 같은 crop_cycle_id 사용"): 해당 API는 후속 WO. 작형 자체 API(상세·목록·이력·전이·배정)와 6개 종속 테이블(work_plan·work_log·cost_log·harvest_log·sales_log·profit_summary)의 FK가 같은 문자열을 받는 것만 검증. 후속 WO가 자기 API에서 같은 키를 쓰는지는 해당 WO·qa(WO-216)에서 확인해야 한다.
5. **본문 예 자리표시값**(TC-…-01-01 등 `season_year:'테스트'`, `cultivation_type:'테스트'`)은 타입·마스터 코드와 맞지 않아 유효값(2027, `TRANSPLANT_GENERAL`)으로 시험. 필수 목록(01-02: field_id, season_year, crop_id, variety_id)에 `cultivation_type`이 빠졌으나 식별자 합성에 필요해 **필수**로 구현했다(빠지면 400).
6. **POST `/crop-cycles`의 `?farm_business_id=`**: 케이스 본문 예에는 없지만 W1 `POST /fields`와 같이 쿼리로 계정을 지정해야 한다(없으면 400 `VALIDATION_FAILED`, field `farm_business_id`). 본문 `field_id`가 다른 계정의 필지거나 없는 필지면 같은 403.
7. **WO 본문 "존재하지 않는 id는 404"** vs 권한 매트릭스 하네스(타 계정 id 403)·QA-D-036: 모든 호출자가 같은 응답을 받도록 **알 수 없는 id = 타 계정 id = 403**, **형식이 작형 id일 수 없는 값 = 404**로 구현(필지 모듈 WO-107 선례). 존재 여부 비노출이 목적이다.
8. **TC-FR-CYCLE-03-01·06-01의 허용 역할 FW**: FIELD_WORKER는 **배정된 작형**만 읽는다(ADR-0168). 케이스 사전조건의 "필요한 선행 데이터"에 배정이 포함돼야 한다(qa 하네스는 이미 배정함, test_permission_matrix.py 182~184행).

### B. 설계 공백 (보수적 기본값으로 진행, 결정 필요)
1. **[결정 필요 · 중요] `crop_cycle_id`는 전역 기본키인데 구성요소 `field_code`는 계정(농가)마다 유일하다.** 모든 농가의 첫 필지가 `A01`이라 두 농가가 같은 연도·작물·품종·재배방식으로 작형을 등록하면 식별자가 같아져 PK가 충돌한다(W1 TC-FR-FIELD-05-07이 "다른 계정에 같은 코드 A01"을 명시적으로 허용). **임시 처리**: 순번을 식별자 접두사(연도~재배방식 5요소) 전체 기준으로 계정과 무관하게 매기고(접두사별 advisory lock), 두 번째 농가의 첫 작형은 `0002`가 된다. 형식·DDL 20·ADR-0050 문자열은 그대로이고 DDL 변경이 없다. 부작용: ① 순번이 "같은 필지의 n번째"가 아니라 "같은 접두사의 n번째"이고 ② 다른 농가의 존재를 순번으로 추측할 수 있다(저위험). **권장 결정**: ADR로 (a) 필지코드를 전역 유일로 바꾸거나(`field` UNIQUE 변경+서버 채번 범위 확대) (b) 식별자에 농가 구분 요소를 넣거나(ADR-0050 문자열 변경) (c) 현행(접두사 전역 순번) 수용 중 택일. 결정 전까지 현행으로 안전하며 충돌은 발생하지 않는다.
2. **기간·면적 중복 판정 기준이 명세·케이스에 수치로 없다**(FR-CYCLE-05, 요구사항 8장 질문6, 05-08 "명세 기준"). 채택: ① 기간은 반개구간 `[시작, 종료)` — 종료일 = 다음 시작일은 허용, 하루 겹침은 거부 ② 시작 = `COALESCE(actual_start_date, planned_start_date)`, 종료 = `end_date`, **어느 한쪽이라도 날짜를 모르면 판정하지 않는다**(날짜 없이 등록 가능: FR-CYCLE-01) ③ 같은 범위(구획 지정 시 그 구획, 아니면 필지 전체)에서 기간이 겹치는 활성 작형의 면적 합(신규 포함) ≤ 구획·필지 면적(같으면 허용), **면적 미입력 = 범위 전체 면적**으로 계산 ④ 취소·실패 작형은 점유하지 않음(진행·수확완료·정산완료·종료는 점유) ⑤ 구획이 없는 신규 작형은 필지의 모든 작형과, 구획 작형은 같은 구획 작형하고만 비교 ⑥ 필지(구획) 면적을 모르면(NULL) 겹침만으로 거부. 05-08 단위 테스트가 이 경계를 고정한다.
3. **상태 전이표가 ADR-0010에 없다**("후속 업무 규칙에서 상세화"). 채택: PLANNED→IN_PROGRESS/CANCELLED/FAILED, IN_PROGRESS→HARVESTED/CANCELLED/FAILED, HARVESTED→SETTLED, SETTLED→CLOSED, CLOSED·CANCELLED·FAILED는 종결(되돌릴 수 없음, 삭제 없이 보존). 같은 상태로의 전이도 409. 정산 확정·마감 선행 조건 등 W3 규칙은 명세에 없어 만들지 않았다. 전이는 `actual_start_date`·`end_date`를 건드리지 않는다. 최초 작업일지 등록 시 IN_PROGRESS 자동 전환(ADR-0010)은 공개 함수 `transition_status`로 WO-203이 호출한다.
4. **PATCH 허용 열은 명세 그대로 목표수확량·목표수익뿐**이다. 기간·재배면적·구획은 등록 후 고칠 방법이 없다(핵심 속성은 새 ID가 원칙이지만 기간·면적은 핵심 속성이 아님). 정정 경로가 필요하면 후속 결정(사유+감사, 중복 재검증 필요).
5. **PATCH는 PLANNED에서만**(계획 확정 = 진행 시작). 이후는 `409 INVALID_STATE_TRANSITION`(빈 PATCH 포함). 시즌 마감된 작형은 `409 CLOSED_PERIOD`+재오픈 안내(전이·PATCH에 `close_guard.assert_open(crop_cycle_id=…)` 연결; 월 마감은 작형 메타데이터와 무관).
6. **FIELD_WORKER에게 `target_revenue_amount`도 숨긴다**(FR-AUTH-04의 4종 `unit_price_amount`·`paid_amount`·`net_profit_amount`·`profit_rate_pct`에 추가). 목표수익은 손익 수치이므로 보수적으로 제외; 목표수확량은 노출. 다른 역할은 모두 노출.
7. **재배방식·품종 DRAFT 상태 노출**(PD-15): 응답에 `cultivation_type_review_status`·`variety_review_status`를 그대로 실어 보낸다. DEPRECATED 품종·취소된 작물·사용중지 재배방식 코드는 등록 불가(400). `TODO: FIELD_VALIDATION_REQUIRED`는 master_code 라우터와 동일 사유.
8. **이력 첫 행**: 등록은 `crop_cycle_history`에 행을 만들지 않는다(전이가 아니므로; 등록은 `audit_log` CREATE). 케이스 03-08은 전이 행만 센다.
9. **감사 action**: 등록 `CREATE`, 목표 수정·일반 전이 `UPDATE`(전후값+사유), CANCELLED 전이는 `cancel_with_status`를 써서 `CANCEL`(문자열 키 → `entity_ref`). `actor_role`은 인가에 쓰인 역할 중 우선순위 첫 값.
10. **DB 변경 없음**: DDL 20/21만으로 충분(`audit_log(entity_type, entity_ref)` 인덱스는 DDL 25에 이미 있음). `variety_id`는 DDL에서 NULL 허용이지만 API는 필수(식별자에 품종코드가 들어간다).
11. **마스터 조회는 직접 SQL**(crop_master·crop_variety·code_detail 읽기 전용): 해당 모듈에 공개 서비스 함수(`__all__`)가 없어 PD-33의 "공개 서비스 함수만 호출"을 모듈 호출이 아닌 참조 데이터 조회로 해석했다(필지 모듈이 `crop_cycle`을 직접 읽는 선례와 동일). 마스터 모듈이 공개 함수를 내면 교체한다.

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- **`backend/app/core/README.md`(동결, 요청)**: 4행 "the cancel helpers still type their key as UUID"를 "cancel helpers take a UUID or a string key (`crop_cycle_id`); string keys are audited in `entity_ref`"로 정정하고, 공통 사항 111행의 "그 전에는 문자열 키 엔터티에 사용 금지" 제약이 풀렸음을 반영해 달라.
- **qa(WO-216) — `World.ids` 해석기 목록**:

| 경로 파라미터 | 해당 행을 만드는 방법 |
|---|---|
| `crop_cycle_id` (`/crop-cycles/{crop_cycle_id}`, `/transitions`, `/history`) | 농가의 필지 + `rf.insert("crop_cycle", farm_business_id=<농가>, field_id=<필지>)["crop_cycle_id"]`(RowFactory 값 `2026-F00001-RICE-V00001-TRANSPLANT_GENERAL-0001` 형식이 게이트 정규식과 일치). FIELD_WORKER가 허용 역할로 통과하려면 하네스가 이미 하는 `assign_field(conn, FIELD_WORKER, cycle_id)`가 필요. 쿼리 `?farm_business_id=`는 작형의 농가와 같을 때만 통과(타 농가는 403). |

  경로 파라미터가 없는 라우트(`POST /crop-cycles`, `GET /crop-cycles`)는 `?farm_business_id=`만으로 동작. `tests/qa` 라우트 린터는 6개 라우트 모두 통과(권한 선언은 `require_permission` / `gates.cycle_gate`의 `permission_code` 속성).
- **공개 서비스 함수(PD-33, `app.modules.crop_cycle.__all__`)**: `get_crop_cycle`, `get_cycle_scope`(→ `CycleScope`: 농가·필지·구획·상태), `assert_cycle_status`, `ensure_cycle_access`(농가+ASSIGNED_FIELDS 배정 작형 판정), `visible_cycle_ids`, `transition_status`(이력+감사, 커밋 안 함), `STATUSES`. 작업계획(WO-202)은 `ensure_cycle_access`·`get_cycle_scope`로 작형 농가·상태를, 담당자 후보는 `field_assignment`(작형+사용자)에서 얻는다.
- **W1 프런트 필지 화면(`features/field/api.ts`의 TODO)**: `GET /crop-cycles?field_id=`는 `farm_business_id` 없이도 동작하고(필지가 계정을 정함) 응답 `{items:[{crop_cycle_id, field_id, field_plot_id, status, …}]}`이 `parseCycles`·`CycleRef`와 일치한다. 어긋남 없음. 단 FIELD_WORKER는 배정된 필지가 아니면 403이다. WO-221이 모의→실제 전환을 확인할 때 위 응답 형태를 기준으로 삼으면 된다.
- **W1 필지 규칙과의 연결**: 필지·구획 취소의 "진행 중 작형(PLANNED·IN_PROGRESS·HARVESTED) 있으면 409"와 구획 면적 축소 검사가 이제 실제 작형 행으로 동작한다(W1 테스트는 팩토리 행으로 통과, 회귀 0).
- **WO-203**: 첫 작업일지 등록 시 `transition_status(conn, crop_cycle_id=…, new_status="IN_PROGRESS", reason=…, actor_user=…)`(PLANNED일 때만; 다른 상태에서는 409이므로 호출 전 `get_cycle_scope(...).status`로 확인).
- **WO-216(qa)**: ① 위 해석기 등록 ② A-1~A-8 정정/재지정 ③ B-1 결정 전달.

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션이 수행. 이 WO 시점 워크트리 기준 JUnit: `reports/junit-first-WO-201.xml`(구현 전), `reports/junit-it-crop_cycle.xml`(영향 폴더), `reports/junit-w2-wo201-full.xml`(전체).

## ⑧ 남은 일
- 결정 B-1(식별자 전역 유일성), A-1 코드 통일 여부, A-3·A-4 케이스 재지정, core README 정정(메인), WO-216 해석기 등록.
- 프런트 작형 화면(WO-221)은 WO-216 이후.
