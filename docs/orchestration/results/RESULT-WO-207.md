# RESULT-WO-207 — 인력 투입·표준일당(유효기간 버전)·현금/경영원가 이중 산출·일당/도급 (FR-LABOR-01~07)

## ① 요약
**판정: 조건부 PASS (자기 보고, qa 재검증 전).** 대상 BE 케이스 42건 전부 테스트로 존재·통과(통합+단위 **219건 통과, 실패 0, skip 0**). `ruff check`(내 경로)·`mypy backend/app/modules/labor` 오류 0. 조건부 사유: 케이스↔명세 불일치(§5 A)와 설계 공백 가정(§5 B). 수정 가능 경로 밖 수정 0건(WO 진행 로그·RESULT·reports JUnit 제외), 커밋·푸시·설치·git 되돌리기 0건, 운영 farm_db public 접근 0건(임시 스키마만), `.env` 값 비기록.
테스트 먼저: `reports/junit-first-WO-207.xml` = 103 실패 + 단위 수집 오류 1(모듈 없음).

## ② 변경 파일
- 코드: `backend/app/modules/labor/{__init__,rules,schemas,service,gates,router}.py`(main.py 자동 등록)
- 테스트: `tests/backend/integration/labor/{conftest,lab_tcmark,test_labor_create,test_labor_patch,test_labor_rates_summary,test_labor_services}.py`, `tests/backend/unit/labor/test_labor_rules.py`
- 기타: `docs/orchestration/wo/WO-207.md` 진행 로그, 이 RESULT, JUnit.

## ③ 실행 명령과 결과
1. 구현 전: `python -m pytest tests/backend/integration/labor tests/backend/unit/labor -p no:cacheprovider --junitxml=reports/junit-first-WO-207.xml --continue-on-collection-errors` → 103 failed, 1 error.
2. 구현 후 첫 실행: 205 통과, 14 실패 — 전부 **테스트 쪽 오류**(행 팩토리가 UUID를 문자열로 돌려줌, 팩토리에 list 본문 전달, 그리고 공통 민감 필드 목록에 `unit_rate_amount`가 없어 라우터에 숨김 목록 추가 1건). 이후 `python -m pytest tests/backend/integration/labor tests/backend/unit/labor -p no:cacheprovider --junitxml=reports/junit-it-labor.xml` → **219 passed, 0 failed, 0 skipped**.
3. `ruff check`(내 경로) All passed(줄 길이 정리에 `ruff format`을 내 파일에만 사용). `mypy backend/app/modules/labor` Success(6 파일).
4. 영향: `tests/qa/test_route_lint.py`·`test_permission_matrix.py`·`tests/backend/db` 실행 시 4건 실패 — 내 라우트가 원인 아님: 린터 R3은 알림 라우트(WO-211), 매트릭스 2건은 `crop_cycle_id` 해석기 미등록(qa), `TC-DB-01`은 DDL 026 파일 추가(타 WO). 린터 출력에 labor 라우트 위반 0. 매트릭스는 해석기가 없으면 멈추므로 labor 7개 라우트의 권한 매트릭스는 `test_permission_matrix_of_every_labor_route`(라우트×역할 7+타 농가+무토큰)로 별도 수행·통과.

## ④ TC 통과표 (테스트 이름에 TC-ID, `@trace FR-LABOR-xx`)
| FR | TC-ID | 결과 |
|---|---|---|
| LABOR-01 | 01-01, 01-02, 01-03, 01-07 | PASS (01-02는 §5 A-1·A-2) |
| LABOR-02 | 02-01, 02-02, 02-03(UT), 02-06(UT), 02-07 | PASS |
| LABOR-03 | 03-01, 03-02, 03-03(UT), 03-06(UT), 03-07 | PASS |
| LABOR-04 | 04-01, 04-02, 04-03, 04-04, 04-07, 04-08 | PASS |
| LABOR-05 | 05-01, 05-02, 05-03, 05-04, 05-05(UT), 05-08 | PASS (05-02는 §5 A-1·A-2) |
| LABOR-06 | 06-01~06-08(UT), 06-11, 06-12, 06-13 | PASS |
| LABOR-07 | 07-01, 07-02(UT), 07-05(UT), 07-06(UT), 07-07 | PASS |

추가 검증: 4유형×시간/일수, 마감 월·시즌 409(재오픈 시 허용), 취소 일지 409, 0일 정정=취소(행 유지·cost_log 0+취소·재정정 409), 낙관적 잠금, FIELD_WORKER 본인 일지만 정정·금액 비노출, worker_id 계정 소속 검사, 표준일당 중간 삽입·같은 시작일 409·종료 중복 409·후속 버전이 닫은 행 종료 409, 공개 함수.

## ⑤ 설계 공백·불일치 (가정 포함) — 메인 세션이 PENDING_DECISIONS에 올릴 것
### A. 케이스 ↔ 명세 불일치 (qa 정정 요청, 원문 보존)
1. **TC-FR-LABOR-01-02 / 05-02 "필수 필드를 하나씩 제거(labor_type, paid_yn, work_hours, work_days) → 400"**: TC-FR-LABOR-01-07("시간·일수 둘 다 없으면 400" = 둘 중 하나면 충분, `{labor_type, paid_yn, work_hours:8}` 201)과 모순. 구현은 01-07을 따름: labor_type·paid_yn 필수, 시간·일수는 둘 중 하나 필수. PATCH는 부분 수정이라 어떤 필드 생략도 400 아님(WO 공통 규칙).
2. **TC-FR-LABOR-01-02/05-02 "work_hours/work_days = -1 (또는 0)"**: POST는 0도 400. PATCH는 일수 0(또는 시간만 0)이 **취소 정정**(API 명세 "work_hours/work_days=0으로 정정")이라 0은 200. 본문 예 `labor_type:'테스트', paid_yn:'테스트'`·`standard_daily_rate=101`도 정정 필요(열거값·불리언·양수).
3. **TC-FR-LABOR-07-01**: 대상은 PD-08대로 `POST /work-logs/{id}/labor`·`PATCH /labor-usages/{id}`로 검증. `[REVIEW_REQUIRED]` 문구 정리 필요.
4. 계정 지정: 표준일당 GET은 `farm_business_id` 필수(없으면 400), POST는 본문 또는 쿼리(둘 다면 일치해야, 다르면 403). 알 수 없는 id=타 계정 id=403, UUID 아닌 경로=404(QA-D-036).

### B. 설계 공백 (보수적 기본값)
1. **cost_log 행 구성(ADR-0110 §3 vs WO)**: ADR-0110 §3은 양 기준 포함 항목을 "기준별로 한 행씩 기록하지 않는다"고 하나 cost_log엔 금액·기준이 각 1개라 방법이 비어 있다. WO 문구("고용은 현금 CASH+경영원가")에 따라 **현금 기준에 들어가는 투입(유급 또는 도급)은 CASH+MANAGEMENT 2행, 무급은 MANAGEMENT 1행**(`source_table='labor_usage'`, `cost_origin='DIRECT'`, `cost_category='LABOR'`, 상세코드 `LABOR_COST`, `incurred_date`=작업일). 기준 필터 없이 합산하면 유급 건이 2번 집계되므로 W3 집계는 반드시 `recognition_basis`로 필터. 결정 필요: 1행 방식(MANAGEMENT만 기록, 현금은 labor_usage.cash_cost_amount에서 집계)으로 바꿀지.
2. **단가**: `unit_rate_amount` = 적용된 단가(입력값 우선, 없으면 작업일 시점 해당 계정의 표준일당)를 행에 고정. 플랫폼 공통 기본 행(farm NULL)은 조회·적용하지 않음. 단가 없음 → 금액 0 + `warnings[UNIT_RATE_MISSING]`(행·cost_log는 생성, 자재 A4와 동일).
3. **유급 규칙**: DAY에서 유급이면 현금=경영원가=일수×단가, 무급이면 현금 0·경영원가=일수×(입력 또는 표준)단가. JOB은 유급 여부와 무관하게 금액 그대로 양 기준 동일(일수 무관, 표준 단가 미조회). CONTRACTED는 항상 JOB(DAY 지정 400), SELF·FAMILY는 JOB 불가(400), HIRED는 둘 다 가능. 도급 금액 미입력은 0+경고.
4. **환산**: 일수 입력이 있으면 일수 우선, 시간만이면 `farm_business.labor_hours_per_day`(NULL이면 8)로 나눈 값을 **반올림 없이** 저장, 금액만 소수 2자리 half up. 정정에서 시간만 보내면 그 시점 설정으로 재환산, 과거 행은 불변.
5. **정정**: 저장 단가 유지, 유형·단가기준 변경 또는 `unit_rate_amount: null`일 때만 표준일당 재조회. 취소 정정은 시간·일수 0, 금액 0, 살아있는 cost_log를 0으로 만들고 취소. 유급→무급 전환 시 CASH 행 취소, 무급→유급 시 새 CASH 행. 0일 행은 최종(409).
6. **표준일당 규칙**: 같은 시작일 409 `CONFLICT`; 새 버전이 직전과 겹치면 직전 종료일=새 시작일−1(감사 UPDATE), 더 늦은 버전이 있으면 새 버전 종료일=그 시작일−1; 직전이 일찍 끝났으면(공백) 건드리지 않음. 종료 `end_date` 기본 오늘, 시작일 이전이면 400, 이미 종료된 행 409. POST의 `reason`은 선택(케이스 본문에 없음), 종료는 필수. 표준일당 변경은 마감 대상이 아니라 close_guard 미적용.
7. **작업자·권한**: `worker_id`는 해당 계정의 활성 구성원(400). FIELD_WORKER는 배정 작형의 모든 일지에 등록 가능, 정정은 본인 작성 일지만(자재와 동일). 취소된 일지에는 등록·정정 409.
8. **민감 필드**: FIELD_WORKER 응답에서 `unit_rate_amount`, `cash_cost_amount`, `management_cost_amount`, `cost_*_amount`, `standard_daily_rate` 제거(공통 목록엔 `unit_rate_amount`가 없어 라우터에서 추가). 요약 조회는 LABOR_VIEW(FO·FM·AM)만.
9. **요약 응답**: `crop_cycle_id, usage_count, cash_cost_amount, management_cost_amount, difference_amount(경영원가−현금, ADR-0098), by_labor_type[{labor_type, usage_count, work_days, cash_cost_amount, management_cost_amount}]`. labor_usage에 저장된 두 값에서 집계(취소 행·취소 일지 제외).

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- 공유 파일 변경 요청 없음. 허용 목록 요청 없음(7라우트 모두 권한 선언).
- **공개 서비스 함수(`app.modules.labor.__all__`)**: `create_labor_usage`, `update_labor_usage`, `cancel_labor_for_work_log(conn, work_log_id, reason, actor_user, actor_role=None)`(WO-209가 일지 취소 때 호출: 살아있는 투입 전부 0일·0원·cost_log 취소, `CANCEL` 감사, 이미 0인 행은 건드리지 않음, 권한·마감 판정은 호출자), `get_labor_usage`, `list_labor_of_work_log`, `get_labor_usage_scope`, `effective_standard_rate`, `cost_summary`, `LaborCreate`, `LaborPatch`, `LABOR_TYPES`, `STANDARD_RATE_TYPES`. 커밋하지 않는다.
- WO-204(동기화): `labor[]` 하위 항목은 `create_labor_usage`를 호출하면 환산·단가·cost_log가 함께 처리됨(ctx 필요).
- **qa(WO-216) `World.ids` 해석기 목록**:

| 경로 파라미터 | 해당 행을 만드는 방법 |
|---|---|
| `work_log_id` (`/work-logs/{id}/labor` POST·GET) | WO-203 해석기 그대로(`rf.insert("work_log", ...)`, FW를 작형에 배정). POST 본문 `{}`는 400이라 허용 역할 검사는 통과 |
| `labor_usage_id` (`PATCH /labor-usages/{id}`) | `rf.insert("labor_usage", work_log_id=<위 일지>, labor_type="SELF", paid_yn=False, work_days=1)`. FW는 일지 작성자가 FW일 때만 정정 가능(아니면 403) |
| `labor_rate_id` (`POST /labor/standard-rates/{id}/end`) | `rf.insert("labor_rate_standard", farm_business_id=<하네스 농가>, labor_type="SELF", standard_daily_rate=1, effective_start_date=date(2027,1,1))`(종료일 NULL). 본문 `{}`는 400 |
| 쿼리 `crop_cycle_id`(`/labor/cost-summary`) | 하네스 작형. `GET /labor/standard-rates`는 `?farm_business_id=` 필수(없으면 400) |

IDOR 점검 `FARM_OWNED_PARAMS`에 `work_log_id`, `labor_usage_id`, `labor_rate_id`를 추가하면 타 농가 id 403을 확인한다.
- WO-209: 투입 정정·취소 연쇄는 이 모듈 함수 사용. W3 집계: cost_log는 `recognition_basis` 필터 필수(B-1). WO-226(프런트): 응답 필드 = labor_usage 열 + `pay_basis, is_cancelled, cost_log_ids, warnings`.

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션. JUnit: `reports/junit-first-WO-207.xml`(구현 전), `reports/junit-it-labor.xml`(219 통과).

## ⑧ 남은 일
- qa: 해석기 3종 등록, §5 A 케이스 문구 정정.
- 메인: §5 B-1(cost_log 행 구성)·B-2~3·B-6을 PENDING_DECISIONS에 기록.

## §WO-207b — cost_log 1행 방식으로 전환 (ADR-0110 §3 원문, 메인 세션 결정 2026-11-20)
- **변경**: 인력 투입은 유급·무급·도급 모두 **cost_log 1행**(`recognition_basis='MANAGEMENT'`, 금액=`management_cost_amount`)만 기록. CASH 행은 더 만들지 않는다(정정에서 남아 있는 CASH 행이 있으면 취소하는 동기화 코드는 유지). 현금 기준 집계는 항목표(ADR-0098)로 `labor_usage.cash_cost_amount`에서 판단. 위 §5 B-1과 §⑥의 "기준 필터 필수(2행)" 메모는 이 절로 대체됨. 응답의 `cost_cash_amount` 필드는 항상 null(`cost_management_amount`는 유지), `cost_log_ids`는 1개.
- **수정 파일**: `backend/app/modules/labor/{service,__init__}.py`, `tests/backend/integration/labor/{test_labor_create,test_labor_patch,test_labor_services}.py`.
- **테스트 교체(약화 없음)**: 2행(CASH+MANAGEMENT) 기대를 1행 기대로 교체(등록·유급 전환·도급·취소 연쇄·정정 감사 전후값). 금액 계산·정정 재계산·취소 연쇄·표준일당 버전·과거 불변 검증은 그대로. 유급↔무급 전환은 "CASH 행 취소/신규"에서 "같은 1행, 저장된 현금 금액만 변동"으로 의미를 바꿔 검증. **신규 `test_one_cost_row_per_usage_so_cost_sums_count_each_usage_once`**: 유급 고용·무급 자가·도급 각 1행 MANAGEMENT, 작형 LABOR cost_log 합계 = 투입 경영원가 합계(1,040,000, 이중 집계 없음)·현금 합계 800,000은 저장값, 정정 후에도 행 수 3·합계 1,190,000.
- **결과**: 인력 통합·단위 + work_log + material_usage 영향 폴더 **357 passed, 0 failed**(`reports/junit-it-labor.xml`). `ruff check`(내 경로) 통과, `mypy backend/app/modules/labor` 통과. 수정 경로 밖 변경 없음.
- **후속 메모**: W3 집계는 인력의 현금 기준 금액을 `cost_log`가 아니라 `labor_usage.cash_cost_amount`(작형·취소 제외)로 항목표에 따라 더해야 한다. 공개 함수 목록·시그니처 변경 없음.
