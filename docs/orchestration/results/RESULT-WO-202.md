# RESULT-WO-202 — 작업계획: 등록·변경 이력·취소·재할당(담당자 후보=작형 배정자) (FR-PLAN-01·02·05)

## ① 요약
**판정: 조건부 PASS (자기 보고, qa 재검증 전).** WO 대상 BE 케이스 22건(TC-ID 기준)이 모두 테스트로 존재하고 통과했다(작업계획 통합 86건 통과, 실패 0, skip 0). `ruff check backend tests` 통과, `mypy backend/app` 오류 0(111 파일).
조건부인 이유(숨기지 않음):
- **TC-FR-PLAN-02-12는 케이스 문구(400)와 승인된 명세(422)가 충돌**한다. 명세(PD-07 권장 = 명세 기준)대로 구현·테스트했고, 케이스 정정은 qa 요청(§5 A-1). 이 케이스의 "배정된 FIELD_WORKER는 200" 부분은 문구대로 통과.
- `tests/qa/test_permission_matrix.py` 2건이 **새 라우트 경로 파라미터(`work_plan_id`, 그리고 WO-201의 `crop_cycle_id`) 해석기 미등록**으로 실패한다. 이 WO는 `tests/qa`를 고치지 않는다(WO-216, PD-37). 같은 검증을 작업계획 라우트 6개 전체에 대해 `test_plan_read_scope.py::test_permission_matrix_of_every_work_plan_route`로 별도 수행해 통과했다. qa 라우트 린터(`tests/qa/test_route_lint.py`)는 통과.
- 설계 공백 7건은 보수적 기본값으로 구현(§5 B).

수정 가능 경로 밖 수정 0건(WO 파일 진행 로그 추가 + 이 RESULT만 예외 허용 범위). 공유 파일 변경 0건. 커밋·푸시·설치·git 되돌리기 0건, 운영 farm_db public 접근 0건(임시 스키마 `test_<hex>`만), `.env` 값 비기록, 매트릭스 갱신 0건, DDL 변경 0건.
테스트 먼저: 구현 전 실패 실행을 `reports/junit-first-WO-202.xml`로 저장(86건 전부 실패 = 모듈·라우트 없음 404).

## ② 변경 파일
신규 코드: `backend/app/modules/work_plan/{__init__,rules,schemas,service,gates,router}.py` (`main.py`는 모듈 자동 등록으로 연결).
신규 테스트: `tests/backend/integration/work_plan/{conftest,plan_tcmark,test_plan_create,test_plan_update_cancel,test_plan_reassign,test_plan_read_scope,test_plan_services}.py`. 팩토리는 새 파일 없이 기존 `RowFactory`·`create_user`·`add_membership`·`assign_field`를 사용.
기타: `docs/orchestration/wo/WO-202.md` 진행 로그, 이 RESULT, JUnit `reports/junit-first-WO-202.xml`·`reports/junit-it-work_plan.xml`·`reports/junit-it-work_plan-with-qa.xml`.

## ③ 실행 명령과 최초 실행 결과
1. 구현 전: `python -m pytest tests/backend/integration/work_plan -p no:cacheprovider -q --junitxml=reports/junit-first-WO-202.xml --continue-on-collection-errors` → **86 failed**(404 NOT_FOUND: 라우트 없음).
2. 구현 후 첫 실행: 86건 중 **2건 실패, 84 통과**. 실패 2건은 **테스트 쪽 오류**였다 — ① PATCH 검증 테스트가 "유효한 planned_date + 빈 reason"에서 planned_date도 오류 필드로 단언 ② FIELD_WORKER 목록 테스트가 같은 세션 월드의 다른 테스트가 만든 본인 계획까지 합집합으로 봐야 하는데 동등 비교로 단언. **구현 코드는 이 두 번의 사이에 바뀌지 않았다**(재시도 초록 불인정이므로 밝힘). 테스트 수정 후 86/86.
3. WO 검증 명령: `python -m pytest tests/backend/integration/work_plan -p no:cacheprovider --junitxml=reports/junit-it-work_plan.xml` → **86 passed, 0 failed, 0 skipped** (약 10초).
4. 영향 범위 확인: `python -m pytest tests/backend/integration/work_plan tests/backend/integration/crop_cycle tests/qa/test_route_lint.py tests/qa/test_permission_matrix.py -p no:cacheprovider --junitxml=reports/junit-it-work_plan-with-qa.xml` → 197 passed, 2 failed(위 qa 해석기 미등록 2건, WO-201 RESULT와 동일 원인; 작업계획 라우트는 해석기가 없어 아직 거기까지 도달하지 못함).
5. `ruff check backend tests` → All checks passed. `mypy backend/app` → Success: no issues found in 111 source files. 전체 회귀(1779건 규모)는 지시대로 W2 qa 게이트에서 수행(core 변경 없음, 작형 통합은 위에서 함께 통과).

## ④ TC 통과표 (모두 PASS, 테스트 이름에 TC-ID, `@trace FR-PLAN-xx`)
| FR | TC-ID | 결과 |
|---|---|---|
| FR-PLAN-01 | 01-01, 01-02, 01-03, 01-06 | PASS 4/4 |
| FR-PLAN-02 | 02-01, 02-02, 02-03, 02-04, 02-05, 02-06, 02-07, 02-08, 02-11, 02-13 | PASS 10/10 |
| FR-PLAN-02 | 02-12 | PASS(명세 422 기준; 케이스 문구 400과 충돌 — A-1) |
| FR-PLAN-05 | 05-01, 05-02, 05-03, 05-04, 05-05, 05-08, 05-09 | PASS 7/7 |
추가(비 TC) 검증: 후보 규칙 6가지 반례(미배정·ACCOUNT_MANAGER·배정 해제·역할 해제·타 농가·타 작형 배정), 재할당이 `work_log` 행 전체를 바꾸지 않음(행 비교)·`work_log_history` 미사용, 취소된 작업일지는 "실행됨"이 아님, 시즌 마감 `CLOSED_PERIOD`+재오픈 안내(재오픈 시 허용), CLOSED·CANCELLED·FAILED 작형에 등록 409, 변경 필드마다 이력 행·동일 값은 행·감사 없음, FIELD_WORKER 본인 계획만(목록·이력)과 비용 비노출, 목록 필터·`INVALID_QUERY`, 라우트 6개 × 역할 7 권한 매트릭스, 공개 서비스 함수(완료/복귀 전이·이력·감사·마감·404).

## ⑤ 설계 공백·불일치 (가정 포함) — 메인 세션이 PENDING_DECISIONS에 올릴 것

### A. 케이스 ↔ 명세/WO 불일치 (qa 정정 요청, 원문 보존)
1. **TC-FR-PLAN-02-12 상태 코드**: 케이스 기대 "400 (후보 아님), 배정된 FIELD_WORKER는 200" ↔ API 명세 Core v1.26 §0.0.15 C(125행) "담당자는 현재 배정 행의 FIELD_WORKER·FARM_MANAGER로 제한. 그 밖은 `422`" ↔ WO 본문 "명세 422". PD-07(권장 1: 명세 기준)에 따라 **422 `UNPROCESSABLE`**(`field_errors[assignee_id|new_assignee_id].code=not_a_candidate`)로 구현했다. 테스트 `test_assignee_candidates_are_assigned_field_workers_and_managers_only`는 422를 단언한다. **qa: 케이스 기대를 422로 정정 요청**(사유: 명세·ADR-0165 `UNPROCESSABLE`이 기준).
2. **TC-FR-PLAN-02-02/02-03 PATCH의 사유**: WO 본문은 "사유 필수"이나 케이스 02-02의 정상 본문 예(`planned_date, target_quantity, expected_cost_amount`)와 API 명세 PATCH 행에는 reason이 없다. **reason은 선택**으로 구현(주면 이력·감사에 기록, 빈 문자열·공백은 400). 필수로 하면 케이스 02-02의 본문 예가 400이 된다. 취소·재할당은 사유 필수. 결정 필요 시 "PATCH 사유 필수 여부"를 ADR로.
3. **TC-FR-PLAN-02-03 ①(필수 필드를 하나씩 제거 → 400)**: PATCH는 부분 수정이라 누락은 오류가 아니다(WO 공통 규칙, WO-201 A-2 선례). 단계 ②(날짜 `2027-13-40`, 수량 -1·0, 비용 -1)와 명시적 `null`(planned_date·target_quantity), 문자·불리언·정수 날짜·미정의 필드는 400. 변경할 값이 하나도 없는 본문은 400.
4. **TC-FR-PLAN-01-02의 `crop_cycle_id: '<uuid>'` / `'not-a-uuid'`**: 작형 ID는 UUID가 아니라 ADR-0050 문자열이다. `'not-a-uuid'`처럼 형식이 맞지 않으면 400(DDL 20 형식 정규식). 케이스 본문 예의 `<uuid>` 표기는 정정 필요(작형 ID 형식).
5. **TC-FR-PLAN-01-01/02 본문에 `?farm_business_id=` 없음**: 계정은 작형이 정한다. 쿼리로 계정을 주면 작형의 계정과 같아야 하고(다르면 403), 안 주어도 된다(WO-201의 POST /crop-cycles와 달리 400 아님).
6. **TC-FR-PLAN-01-02 필수 목록**: 케이스는 필수를 crop_cycle_id, work_code_id, planned_date, target_quantity 4개로 적었다. DDL은 target_quantity가 NULL 허용이지만 케이스·FR(목표량)에 맞춰 **필수**로 구현했다. 예상비용·담당자·단위는 선택.
7. **알 수 없는 id = 타 계정 id = 403**, 형식이 UUID가 아닌 경로 값 = 404(WO-201·QA-D-036 선례). WO 본문 "존재하지 않는 id는 404"와 다르지만 존재 여부 비노출을 우선했다.

### B. 설계 공백 (보수적 기본값으로 진행, 결정 필요)
1. **후보 규칙의 구성**: 해당 작형의 현재(해제되지 않은) `field_assignment` + 사용자 활성 + 계정 `user_farm_business.status=ACTIVE` + 해제되지 않은 `user_farm_role`이 FIELD_WORKER 또는 FARM_MANAGER. FARM_OWNER·SALES_MANAGER·ACCOUNT_MANAGER는 배정돼 있어도 후보가 아니다. 후보 목록 조회 엔드포인트는 명세에 없어 만들지 않았다(화면은 `GET /fields/{id}/assignments` 등으로 후보를 만들고, 서버가 저장 시 재검증).
2. **"실행된 계획"의 판정(TC-FR-PLAN-05-09)**: 상태가 PLANNED·DELAYED가 아니거나(COMPLETED·CANCELLED), 취소되지 않은 `work_log`가 연결돼 있으면 재할당은 `409 INVALID_STATE_TRANSITION`. 중간 기록만 있는 PLANNED 계획도 재할당 불가(보수적). 취소된 작업일지만 있으면 재할당 가능.
3. **취소(`/cancel`)**: 허용 시작 상태 PLANNED·DELAYED. COMPLETED·CANCELLED는 409. 연결된 작업일지가 있어도 취소는 허용(계획 상태만 바뀌고 일지는 그대로) — 명세에 제약이 없어 막지 않았다. `work_plan`에는 취소 열이 없어 `cancel_with_status`(상태 CANCELLED, 감사 `CANCEL`) + 이력 `changed_field='status'`를 썼다.
4. **마감 규칙**: 계획 쓰기에는 월 마감 판정 날짜가 명세에 없다(월 마감 대상 목록에 work_plan이 없음, ADR-0069/0070). **시즌 마감 작형만** `close_guard(crop_cycle_id)`로 막는다(409 `CLOSED_PERIOD`+재오픈 안내). 작형 상태 CLOSED·CANCELLED·FAILED에는 등록 409 `INVALID_STATE_TRANSITION`(CG-08, ADR-0142: "마감·중단·실패 작형엔 계획 등록 불가"). SETTLED·HARVESTED 작형에는 등록 허용(명세 없음).
5. **FIELD_WORKER에게 `expected_cost_amount` 숨김**(FR-AUTH-04의 4종 외 추가): 예상비용은 원가 수치라 보수적으로 제외. 목록 응답에서 필드 제거, 이력에서는 `changed_field='expected_cost_amount'` 행을 제외. 다른 역할은 모두 노출. 금액 4종(`unit_price_amount` 등)은 이 응답에 없다. 결정 필요 시 FR-AUTH-04 목록 확정.
6. **FIELD_WORKER의 단건 접근(이력)**: WORK_PLAN_VIEW는 "본인 담당분"이므로 이력은 **그 계획의 담당자가 본인이고 그 작형에 현재 배정이 있을 때만** 허용(아니면 403). 목록은 본인 계획만, 다른 담당자를 지정하면 403(조용히 비우지 않음). qa 하네스는 FW 행의 `assignee_id`를 FW로 만들어야 한다(§6 표).
7. **기타**: ① 목록은 `farm_business_id`와 `crop_cycle_id` 둘 다 없으면 400 `VALIDATION_FAILED`(명세 "crop_cycle_id 생략 시 Data Scope 안의 전체"는 계정 지정을 전제로 해석), 쿼리 값 오류는 `INVALID_QUERY` ② `planned_date`는 `from`/`to`와 함께 쓸 수 없음(400) ③ 재할당에서 현재와 같은 담당자는 400(`unchanged`) ④ 날짜 범위 2000~2100 ⑤ 응답에 `work_code`·`work_name`을 함께 싣는다 ⑥ DELAYED 계획의 일정 변경 후에도 상태는 DELAYED로 남는다(복귀 규칙은 ADR-0052 배치 소관, 명세 없음) — WO-211이 정해야 한다 ⑦ `GET /work-plans/{id}` 단건 조회는 명세에 없어 만들지 않았다(`kpi`·`overdue` 경로와 충돌도 방지).
8. **감사 action**: 등록 `CREATE`, 수정·재할당·완료/복귀 전이 `UPDATE`(전후값+사유), 취소 `CANCEL`. UUID 키이므로 `entity_id`. `actor_role`은 인가에 쓰인 역할 우선순위 첫 값.
9. **DB 변경 없음**: 기존 `work_plan`·`work_plan_history`(DDL 001), `field_assignment`(DDL 11)만 사용. `work_plan.status` CHECK에 IN_PROGRESS가 있으나 WO·ADR-0064대로 상태 4종만 사용(IN_PROGRESS 행은 "실행됨"으로 보아 수정·재할당 불가).

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- 공유 파일 변경 요청 없음.
- **qa(WO-216) — `World.ids` 해석기 목록**:

| 경로 파라미터 | 해당 행을 만드는 방법 |
|---|---|
| `work_plan_id` (`/work-plans/{work_plan_id}`, `/cancel`, `/reassign`, `/history`) | `rf.insert("work_plan", crop_cycle_id=<하네스 작형>, assignee_id=<FIELD_WORKER의 app_user_id>)["work_plan_id"]`. 하네스가 이미 FIELD_WORKER를 그 작형에 배정하므로(`assign_field`) 이력 GET에서 FW가 허용 역할로 통과한다. `assignee_id`가 FW가 아니면 FW의 이력 GET이 403(본인 담당분만)이라 매트릭스가 어긋난다. 쿼리 `?farm_business_id=`는 계획 작형의 농가와 같을 때만 통과(타 농가 403). 경로 파라미터 없는 `POST /work-plans`, `GET /work-plans`는 `?farm_business_id=`만으로 동작(본문 `{}`는 400). IDOR 점검용 `FARM_OWNED_PARAMS`에 `work_plan_id`를 추가하면 타 농가 id 403을 확인한다. |

  라우트 린터: 6개 라우트 모두 권한 선언 있음(`require_permission` / `gates.plan_gate`의 `permission_code`), 허용 목록 요청 없음.
- **공개 서비스 함수(PD-33, `app.modules.work_plan.__all__`)**: `get_work_plan`(→ dict, 404), `complete_plan(conn, *, work_plan_id, work_log_id, actor_user, actor_role=None)`(PLANNED·DELAYED→COMPLETED, 그 밖 409 `INVALID_STATE_TRANSITION`, 이력 `changed_field='status'`+감사, 사유 "작업일지 {id}로 완료 기록", 시즌 마감 시 `CLOSED_PERIOD`, 커밋 안 함), `revert_plan_completion(conn, *, work_plan_id, work_log_id, actor_user, actor_role=None)`(COMPLETED→PLANNED, ADR-0064 §5; 남은 작업일지가 없는지는 호출자가 판단), `list_cycle_plans(conn, crop_cycle_id, *, include_cancelled=False)`(KPI용, 모든 필드 반환 — 호출자가 FW 규칙 적용), `is_assignee_candidate(conn, crop_cycle_id, farm_business_id, user_id)`, `STATUSES`.
- **WO-203**: `POST /work-logs`의 `complete_plan=true`는 `complete_plan`, 작업일지 취소 후 남은 일지 없음 + COMPLETED면 `revert_plan_completion`. 작업일지의 `work_plan_id`가 같은 작형의 계획인지는 `get_work_plan(...)["crop_cycle_id"]`로 확인. 작업일지가 생기면 이 WO의 재할당은 409가 된다(테스트가 `work_log` 직접 삽입으로 검증). `GET /work-plans/kpi`는 이 라우터에 없다(경로 충돌 없음: `{work_plan_id}` 라우트는 `/history`·`/cancel`·`/reassign` 하위만 있고 단건 GET이 없다).
- **WO-211**: DELAYED 전이는 이 모듈에 공개 함수가 없다(WO 본문 범위 밖). 필요하면 `service._transition` 패턴으로 모듈 공개 함수 추가를 요청할 것(DELAYED 일정 변경 복귀 규칙도 함께 결정 필요, §5 B-7⑥).
- **WO-222(프런트)**: 응답 항목 `work_plan_id, crop_cycle_id, work_code_id, work_code, work_name, planned_date, target_quantity, target_unit, expected_cost_amount(FW 제외), assignee_id, status, last_notified_at, created_*/updated_*`. 재할당 모드(ADR-0142)는 `POST /work-plans/{id}/reassign`, 수정 모드는 `PATCH`(담당자 필드 금지). 오류: 후보 아님 422 `UNPROCESSABLE`, 실행된 계획 재할당 409 `INVALID_STATE_TRANSITION`, 시즌 마감 409 `CLOSED_PERIOD`.

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션이 수행. 이 WO 시점 워크트리 기준 JUnit: `reports/junit-first-WO-202.xml`(구현 전, 86 실패), `reports/junit-it-work_plan.xml`(86 통과), `reports/junit-it-work_plan-with-qa.xml`(영향 폴더 + qa 린터·매트릭스).

## ⑧ 남은 일
- qa(WO-216): 해석기 등록(`work_plan_id`, `crop_cycle_id`), TC-FR-PLAN-02-12 기대 422 정정, A-2~A-7 확인.
- 메인: B-5(예상비용 FW 비노출), B-4(CG-08 범위), A-2(PATCH 사유) 결정 기록, DELAYED 복귀 규칙(WO-211과 함께).
- 프런트 작업계획 화면(WO-222)은 WO-216 이후.
