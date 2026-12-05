# RESULT-WO-203 — 작업일지 기본: 등록·조회·계획 연결·완료 전이·계획 외 작업·계획 대비 실적·KPI (FR-WORK-01·02·05, FR-PLAN-03·04)

## ① 요약
**판정: 조건부 PASS (자기 보고, qa 재검증 전).** WO 대상 BE 케이스 23건(TC-ID 기준)이 모두 테스트로 존재하고 통과했다(작업일지 통합·단위 **105건 통과, 실패 0, skip 0**). `ruff check`(내 경로)·`mypy backend/app/modules/work_log` 오류 0.
조건부인 이유(숨기지 않음):
- **TC-FR-WORK-02-07**은 케이스 문구("POST /work-logs + POST …/materials, /labor, /equipment, /photos → GET /work-logs/{id}에 함께 조회")의 **하위 엔드포인트가 아직 없다**(WO-205·207·208·210 소관). 이 WO 범위(작업량·메모·extra_data 저장과 `GET /work-logs/{id}` 재조회)만 통과시켰고, 하위 기록 연결 부분은 후속 WO 완료 뒤 qa가 확인해야 한다. 또 API 명세는 하위 기록을 각자의 `GET /work-logs/{id}/materials` 등으로 조회하게 해 둬서 "GET /work-logs/{id}에 함께"와 **명세↔케이스 불일치**다(§5 A-1).
- **TC-FR-PLAN-04-07(UT)의 지연율 정의**가 명세에 없어 보수적 가정으로 구현(§5 B-1). 예제(10건: 완료 7=적기 5+지연 2, 미완료 3 → 70/20/50)는 그대로 통과.
- `tests/qa/test_route_lint.py`·`test_permission_matrix.py` 3건이 실패하나 **내 라우트가 원인이 아니다**: 린터 실패는 WO-211의 `GET /me/notifications` 등 알림 라우트 R3(권한 선언 없음) 7건뿐이고 work-logs·kpi는 위반 0, 매트릭스 2건은 WO-201·202 RESULT에 적힌 `crop_cycle_id` 해석기 미등록(qa WO-216 소관, 나는 `tests/qa`를 고치지 않음). 같은 검증을 작업일지 라우트 4개 전체에 대해 `test_permission_matrix_of_every_work_log_route`로 별도 수행해 통과했다.
- 설계 공백 9건은 보수적 기본값으로 구현(§5 B).

수정 가능 경로 밖 수정 0건(WO 파일 진행 로그 + 이 RESULT + `reports/` JUnit만 예외 범위). 공유 파일 변경 0건. 커밋·푸시·설치·git 되돌리기 0건, 운영 farm_db public 접근 0건(임시 스키마 `test_<hex>`만), `.env` 값 비기록, 매트릭스·DDL·ADR 변경 0건. 병렬 WO-211의 `modules/work_plan`·worker·notification 경로는 건드리지 않았다.
테스트 먼저: 구현 전 실패 실행을 `reports/junit-first-WO-203.xml`로 저장(77건 실패 + 모듈 없음 수집 오류 2건).

## ② 변경 파일
신규 코드: `backend/app/modules/work_log/{__init__,rules,schemas,service,gates,router}.py` (`main.py`는 모듈 자동 등록으로 연결).
신규 테스트: `tests/backend/integration/work_log/{conftest,log_tcmark,test_log_create,test_log_read_kpi,test_log_services}.py`, `tests/backend/unit/work_log/test_work_log_rules.py`. 팩토리는 새 파일 없이 기존 `RowFactory`·`create_user`·`add_membership`·`assign_field` 사용.
기타: `docs/orchestration/wo/WO-203.md` 진행 로그, 이 RESULT, JUnit `reports/junit-first-WO-203.xml`·`reports/junit-it-work_log.xml`·`reports/junit-it-work_log-with-qa.xml`.

## ③ 실행 명령과 최초 실행 결과
1. 구현 전: `python -m pytest tests/backend/integration/work_log tests/backend/unit/work_log -p no:cacheprovider -q --junitxml=reports/junit-first-WO-203.xml --continue-on-collection-errors` → **77 failed, 2 errors**(404 라우트 없음 / `app.modules.work_log` 없음).
2. 구현 직후 첫 실행: 단위 24건 통과, **통합 81건이 setup 오류**(원인 미재현: 같은 백엔드 코드로 곧바로 다시 돌린 실행에서는 setup 오류가 없었다. 병렬 WO-211 작업과 겹친 임시 스키마/DB 일시 문제로 추정하나 확인하지 못함 — 재시도 초록 불인정이므로 밝힘).
3. 그다음 실행: 105건 중 **1건 실패**(`test_ensure_log_access_follows_account_and_assignment`): **테스트 쪽 오류** — 행 팩토리가 UUID를 문자열로 돌려주는데 `authorize`에 그대로 넘김. 같은 시점에 테스트의 UUID 비교 몇 곳(`LogScope` 필드)과 `mk_log` 작업코드 미지정으로 인한 `work_code` 단언도 테스트 쪽에서 고쳤다. **구현 코드는 이 사이에 바뀌지 않았다**(이후 바뀐 것은 service.py 주석·줄바꿈 정리뿐).
4. WO 검증 명령: `python -m pytest tests/backend/integration/work_log tests/backend/unit/work_log -p no:cacheprovider --junitxml=reports/junit-it-work_log.xml` → **105 passed, 0 failed, 0 skipped** (약 11초).
5. 영향 범위: `python -m pytest <work_log·work_plan·crop_cycle 통합·단위> tests/qa/test_route_lint.py tests/qa/test_permission_matrix.py ... --junitxml=reports/junit-it-work_log-with-qa.xml` → 301 passed, 3 failed(위 qa 3건: 알림 라우트 R3, `crop_cycle_id` 해석기 2건). work_plan·crop_cycle 통합은 모두 통과(회귀 없음).
6. `ruff check backend/app/modules/work_log tests/backend/integration/work_log tests/backend/unit/work_log` → All checks passed. `mypy backend/app/modules/work_log` → Success(6 파일). **`ruff check backend tests`·`mypy backend/app` 전체는 실패**: ruff 42건(대부분 WO-211의 `tests/backend/unit/worker` 등), mypy 5건(WO-211의 `modules/notification/service.py`·`integrations/webpush`) — 모두 내 경로 밖이며 병렬 WO-211 진행 중 산출물이라 손대지 않았다. 전체 회귀는 W2 qa 게이트에서 수행.

## ④ TC 통과표 (모두 PASS, 테스트 이름에 TC-ID, `@trace FR-xxx`)
| FR | TC-ID | 결과 |
|---|---|---|
| FR-WORK-01 | 01-01, 01-02, 01-03, 01-07, 01-09 | PASS 5/5 |
| FR-WORK-02 | 02-01, 02-02, 02-03, 02-08 | PASS 4/4 |
| FR-WORK-02 | 02-07 | **부분 PASS** — 작업량·메모 저장·재조회만(하위 기록 부분은 205·207·208·210 이후, §5 A-1) |
| FR-WORK-05 | 05-01, 05-02, 05-06 | PASS 3/3 |
| FR-PLAN-03 | 03-01, 03-02, 03-03, 03-07 | PASS 4/4 (03-02는 `is_exception_work` 필수 문구와 충돌 — §5 A-2) |
| FR-PLAN-04 | 04-01, 04-02, 04-03(UT), 04-07(UT), 04-08(UT), 04-09 | PASS 6/6 (정의는 §5 B-1) |
추가(비 TC) 검증: 완료 전이 허용(PLANNED·DELAYED)/거부(COMPLETED·CANCELLED → 409, 일지·이력·작형 상태 변화 없음), 취소 계획 연결 409, 타 작형·미존재 계획 400, `complete_plan` 중간 기록은 계획 불변, 완료 이력(`changed_field=status`·사유 "작업일지 {id}로 완료 기록")·감사 1건, 작형 PLANNED→IN_PROGRESS 1회(이력·사유에 일지 id), 작형 상태별 등록 가능 여부 6종, 월 마감(재오픈 시 허용·다른 달 허용)·시즌 마감 409 `CLOSED_PERIOD`+재오픈 안내, `client_temp_id` 중복 409, 작업량 음수·형식 11종 400, 단위 규칙, 라우트 4개 × 역할 7 권한 매트릭스·타 농가·무토큰, FIELD_WORKER 배정 작형만(목록·상세·KPI), 취소 일지 목록 제외·단건 조회 가능, 계획 대비 실적 1:2 합계·차이·달성률, 응답에 예상비용 비노출, 공개 서비스 함수 5개.

## ⑤ 설계 공백·불일치 (가정 포함) — 메인 세션이 PENDING_DECISIONS에 올릴 것

### A. 케이스 ↔ 명세/WO 불일치 (qa 정정 요청, 원문 보존)
1. **TC-FR-WORK-02-07 "GET /work-logs/{id}에 하위 기록이 함께 조회됨"**: API 명세 §5는 `GET /work-logs/{id}`를 `work_log.*`로, 자재·인력·장비·사진을 각각 `GET /work-logs/{id}/materials|labor|equipment|photos`로 정의한다. 케이스 문구와 다르다. 이 WO는 명세대로 단건 응답에 하위 기록을 싣지 않았다(타 WO 테이블·금액 규칙 침범 방지). qa: 케이스를 "각 하위 조회 엔드포인트에서 같은 work_log로 조회"로 정정하고 205·207·208·210 완료 후 통합 확인 요청.
2. **TC-FR-WORK-01-02/02-02/PLAN-03-02 "필수 필드를 하나씩 제거(crop_cycle_id, work_code_id, log_date, is_exception_work)"**: `is_exception_work`는 TC-FR-WORK-01-07의 최소 본문과 WO "필수 최소화"에 맞춰 **선택(기본 false)**으로 구현했다. 필수 3개(작형·작업유형·작업일) 제거만 400. 케이스 본문의 `is_exception_work: '테스트'`·`crop_cycle_id: '<uuid>'` 표기도 정정 필요(불리언·작형 ID 문자열 형식).
3. **TC-FR-PLAN-03-01 등 본문 예의 `?farm_business_id=` 없음**: 계정은 작형이 정한다(쿼리로 주면 작형의 계정과 같아야 하고 다르면 403, 없어도 됨) — WO-202와 동일.
4. **알 수 없는 id = 타 계정 id = 403**, 형식이 UUID가 아닌 경로 값 = 404(WO-201·202·QA-D-036 선례). WO 본문 "존재하지 않는 id는 404"와 다르지만 존재 여부 비노출 우선.
5. **TC-FR-PLAN-04-07 "완료 7(적기 5·지연 2), 미완료 3 — 지연 기준은 예정일 초과"**: "지연"이 완료 후 늦은 건인지, 미완료의 기한 초과까지 포함인지 문구만으로는 모호하다. B-1대로 구현했으며 예제 수치는 통과한다.

### B. 설계 공백 (보수적 기본값으로 진행, 결정 필요)
1. **KPI 정의(FR-PLAN-04, 정지·보고 조건에 해당 — 보수적 가정으로 진행)**: 분모 = 취소 제외 계획 전체. 완료 = 상태 `COMPLETED`(ADR-0064 "계획 상태 기준"). 완료일 = 그 계획의 취소되지 않은 일지 중 최신 `log_date`; 예정일 이후면 "늦은 완료". **지연 = 늦은 완료 + 상태 `DELAYED`인 미완료**(DELAYED는 ADR-0052 배치가 붙이며 여기서는 날짜 계산으로 대신하지 않음), **적기 = 완료 − 늦은 완료**(완료일을 알 수 없으면 늦지 않은 것으로). 세 비율 모두 `건수/분모×100`, **소수 첫째 자리 반올림(half up, PD-30 방식)**, 계획 0건이면 `null`(N/A). 응답: `crop_cycle_id, scope, total_plans, completed_count, delayed_count, on_time_count, cancelled_excluded, completion_rate_pct, delay_rate_pct, on_time_rate_pct`. FIELD_WORKER는 본인 담당 계획만으로 계산(`scope: OWN_PLANS`, 목록의 WORK_PLAN_VIEW="본인 담당분"과 일치). `crop_cycle_id` 필수(없으면 400, 형식 오류 `INVALID_QUERY`). 결정 필요 시 "미완료 기한 초과(PLANNED인데 예정일 경과)를 지연율에 넣을지, 적기준수율 분모를 완료 건으로 할지"를 ADR로.
2. **계획 연결 규칙**: `is_exception_work=true`+`work_plan_id` → 400(계획 외 작업은 계획이 없다). `complete_plan=true`인데 계획이 없으면 무시(명세 0.5.4 "있으면"). 다른 작형·미존재 계획 → 400 `invalid_reference`, `CANCELLED` 계획 → 409 `INVALID_STATE_TRANSITION`, `COMPLETED` 계획에 `complete_plan=false` 추가 일지는 허용(1:N, ADR-0004), `complete_plan=true`는 409. 일지의 작업코드가 계획의 작업코드와 같아야 한다는 규칙은 명세에 없어 **강제하지 않았다**.
3. **작업량·단위(ADR-0147)**: `actual_qty ≥ 0`(0 허용, 음수·문자·불리언·NaN·1e12 이상 400). 수량만 있고 단위가 없으면 연결 계획의 `target_unit`을 쓰고 없으면 400, 단위만 있으면 400(DDL 13 CHECK).
4. **작형 상태 규칙**: CLOSED·CANCELLED·FAILED 작형에는 등록 409 `INVALID_STATE_TRANSITION`(작업계획 CG-08과 동일 취지). HARVESTED·SETTLED에는 허용(정리 작업 등, 명세 없음). 첫 일지가 PLANNED 작형을 IN_PROGRESS로 전환하며 사유 "첫 작업일지 {id} 등록으로 진행 시작"을 이력·감사에 남긴다.
5. **마감 날짜**: `close_guard.assert_open(farm, year_month=log_date, crop_cycle_id=작형)` — 월 마감(작업일 기준)과 시즌 마감을 한 번에 본다.
6. **`client_temp_id` 중복**: 같은 키(사용자·작형·작업일·작업코드·임시 ID)는 이 엔드포인트에서 409 `CONFLICT`(사전 조회 + DDL 25 유일 제약 위반 변환). 멱등 재전송은 WO-204 `/work-logs/sync` 소관. DDL 25가 없는 스키마에서는 사전 조회만 동작.
7. **조회 범위·응답**: FIELD_WORKER는 **현재 배정된 작형의 모든 일지**를 본다(ADR-0168, 본인 작성분만이 아님. 본인 작성 제한은 PATCH/취소에만 — WO-209). 목록은 취소 일지 제외·작업일 최신순·페이지 없음(명세에 없음), 단건은 취소 일지도 반환. 응답에 `work_code`·`work_name`, `out_of_plan`(=계획 미연결, "계획 외" 구분 FR-PLAN-03/WORK-05), `plan_comparison`(계획 일자·목표량·단위·상태·연결 일지 수·같은 단위 실적 합계·차이·달성률%, 취소 일지 제외) 포함. 예상비용은 싣지 않고 FIELD_WORKER 필터(`expected_cost_amount` + FR-AUTH-04 4종)도 적용. `sync_conflict_data`는 단건·목록에 포함(SYNC_FAILED 큐용).
8. **추가 입력 필드**: `category`(DDL 컬럼, PATCH 대상이라 허용)와 `extra_data`(JSON 객체, 직렬화 1만 자 이하, ADR-0046)를 받는다. 서버 소유 필드(`user_id`, `sync_status`, 취소 열, `sync_conflict_data` 등)를 본문에 넣으면 400. 일지 작성자는 항상 요청자(`user_id=created_by=updated_by`), `sync_status='SYNCED'`.
9. **감사**: 등록 `CREATE`(`entity_id`=work_log UUID, `actor_role`=인가 역할 우선순위 첫 값). 계획 전이는 `work_plan` 쪽에서 `UPDATE`+`work_plan_history`가 기록됨(WO-202 공개 함수). 일지 등록 자체는 `work_log_history`를 쓰지 않는다(정정 이력은 WO-209).

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- 공유 파일 변경 요청 없음. 허용 목록 요청 없음(라우트 4개 모두 권한 선언 있음: `require_permission` / `gates.log_gate`의 `permission_code`).
- **qa(WO-216) — `World.ids` 해석기 목록**:

| 경로 파라미터 | 해당 행을 만드는 방법 |
|---|---|
| `work_log_id` (`GET /work-logs/{work_log_id}`) | `rf.insert("work_log", crop_cycle_id=<하네스 작형>, user_id=<아무 계정 app_user_id>, log_date=<날짜>)["work_log_id"]`. 하네스가 FIELD_WORKER를 그 작형에 배정(`assign_field`)해 두면 FW도 조회 가능(작성자일 필요 없음). 쿼리 `?farm_business_id=`는 일지 작형의 농가와 같을 때만 통과(타 농가 403). 경로 파라미터 없는 `POST /work-logs`·`GET /work-logs`·`GET /work-plans/kpi`는 `?farm_business_id=`만으로 동작(POST 본문 `{}`는 400, KPI는 `crop_cycle_id` 없으면 400 — 허용 역할의 `not in (401,403,404,500)` 검사는 통과). KPI 허용 역할은 FO·FM·FW(WORK_PLAN_VIEW), CONSULTANT는 403. IDOR 점검용 `FARM_OWNED_PARAMS`에 `work_log_id`를 추가하면 타 농가 id 403을 확인한다. |
  (`crop_cycle_id`·`work_plan_id` 해석기는 WO-201·202 RESULT 참고.)
- **공개 서비스 함수(PD-33, `app.modules.work_log.__all__`)**: `get_work_log(conn, work_log_id)`(API 모양 dict+계획 대비 실적, 취소 일지 포함, 404), `get_work_log_scope(conn, work_log_id) -> LogScope`(`work_log_id, crop_cycle_id, farm_business_id, field_id, log_date, work_plan_id, user_id, sync_status, is_cancelled`; 404), `get_log_date(conn, work_log_id) -> date`(마감 월 판정에 쓰는 작업일, ADR-0070), `ensure_log_access(conn, ctx, work_log_id) -> LogScope`(계정+ASSIGNED_FIELDS, 미존재도 같은 403), `count_live_logs_of_plan(conn, work_plan_id, *, exclude_work_log_id=None) -> int`(ADR-0064 §5 취소 역전 판단용), `LogScope`. 모두 커밋하지 않는다.
- **WO-204(동기화)**: 이 WO의 `create_log`는 `client_temp_id` 중복을 409로 거부한다. `/work-logs/sync`는 같은 키를 멱등(재전송 시 기존 행 반환/충돌 시 SYNC_FAILED)으로 처리해야 하며 `sync_conflict_data`·`sync_status` 쓰기는 이 WO에 없다. 응답 모양·작형 시작·계획 완료 전이 로직은 `service.create_log`를 참고(공개 함수로 노출하지 않았다 — 필요하면 요청).
- **WO-205·207·208·210(하위 기록)**: 마감 월은 `get_log_date`, 접근 판정은 `ensure_log_access`/`get_work_log_scope`. 하위 조회는 각자의 `GET /work-logs/{id}/…`(A-1).
- **WO-209(정정·취소)**: 일지 취소 시 `count_live_logs_of_plan(plan, exclude_work_log_id=취소 대상)==0`이고 계획이 COMPLETED면 `work_plan.revert_plan_completion`. 이 WO의 `plan_comparison`·KPI·목록은 이미 취소 일지(`cancelled_at`)를 집계에서 뺀다.
- **WO-211**: `modules/work_plan`·worker·notification 경로는 건드리지 않았다. KPI의 지연은 상태 `DELAYED`(배치가 설정)에 의존하므로 B-1 결정과 DELAYED 복귀 규칙(WO-202 §5 B-7⑥)을 함께 정해야 한다.
- **WO-222·223(프런트)**: 등록 본문 `crop_cycle_id, work_code_id, log_date`(필수), `work_plan_id?, complete_plan?, is_exception_work?, details?, category?, actual_qty?, actual_unit?, client_temp_id?, extra_data?`. 응답 항목 = work_log 열 + `work_code, work_name, out_of_plan, plan_comparison`. 오류: 마감 409 `CLOSED_PERIOD`(재오픈 안내), 전이 불가 409 `INVALID_STATE_TRANSITION`, 중복 임시 ID 409 `CONFLICT`, 권한/미배정 403.

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션이 수행. 이 WO 시점 워크트리 기준 JUnit: `reports/junit-first-WO-203.xml`(구현 전, 77 실패+2 오류), `reports/junit-it-work_log.xml`(105 통과), `reports/junit-it-work_log-with-qa.xml`(영향 폴더 + qa 린터·매트릭스, 301 통과·3 실패는 위 qa 사유).

## ⑧ 남은 일
- qa(WO-216): `work_log_id` 해석기 등록, TC-FR-WORK-02-07 문구 정정·후속 WO 완료 뒤 재확인(A-1), 필수 필드 문구(A-2), KPI 정의 확인(B-1).
- 메인: B-1(KPI 지연·분모 정의), B-2(계획 연결 규칙), B-4(작형 상태별 등록 가능 여부)를 PENDING_DECISIONS에 기록.
- 수정·취소·이력·충돌 해결(WO-209), 동기화(WO-204), 하위 기록(205·207·208·210)은 후속 WO.
