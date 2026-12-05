# RESULT-WO-406 — 품질등급 변경 이력·승인(요청자≠승인자)

## ① 요약·판정
**PASS(자기보고, qa 미검증).** 대상 BE 케이스 16건(TC-FR-QUAL-04-01~13·16~18 중 IT) 전부 통과(skip 0) + 승인·반려 2개 엔드포인트의 IdempotentRoute 5종×2 + 준비 계정·마감 우선·낙관적 잠금·이중 승인 방지 추가 테스트.
- `tests/backend/integration/quality_change` 119 통과, 같은 실행에 `approvals`(기존 W3)·`quality`(WO-405 227건) 회귀를 합쳐 **374 통과·0 실패·0 오류·0 skip** (`reports/junit-it-quality_change.xml`).
- `ruff check`(자기 모듈·approvals·테스트 폴더) 0, `mypy app/modules/quality_change app/modules/approvals` 0, 라우트 린터·`test_ci_tools`·`tests/backend/db`(TC-DB-06 포함) 84 통과.
- 변이 점검 2종 검출: ① 요청자≠승인자 검사 제거 → 4건 실패, ② 마감 검사를 상태 검사 뒤로 이동 → 2건 실패(원복 확인).
- `tests/qa/test_permission_matrix.py` 2건은 **이 WO와 무관한 WO-410의 `source_id` 해석기 미등록**에서 먼저 멈춘다(WO-416 몫). 내 경로의 해석기도 ⑥ 표대로 등록 필요.
- QA-D-066(비권한자 `GET /approvals/pending`)은 라우터가 수정 가능 경로 밖이라 **미반영, 공유 파일 변경 요청으로 이관**(⑤-1, ⑥).

## ② 변경 파일 (수정 가능 경로 밖 0건)
- 신규 `backend/app/modules/quality_change/`: `__init__.py`(공개 함수), `rules.py`, `schemas.py`, `gates.py`, `service.py`, `router.py`
- **공유 파일 예외 사용(최소 변경, 수정 직전 재읽기)**: `backend/app/modules/approvals/sources.py` — import 한 줄에 `quality_change` 추가, 소스 함수 1개(`_quality_approve`), `_SOURCES` 항목 1줄(`"QUALITY_APPROVE"`). 가드(W3 `test_pending*.py`의 단일 import 지점 검사)는 약화·수정하지 않았고 모두 통과.
- 신규 `tests/backend/integration/quality_change/`: `conftest.py`, `qc_tcmark.py`, `test_qc_request.py`, `test_qc_decide.py`, `test_qc_accept.py` (팩토리 신규 파일 없음 — 기존 `RowFactory`·`create_user`·`add_membership` 재사용)
- `docs/orchestration/wo/WO-406.md`(진행 로그만), 이 결과서, `reports/junit-first-WO-406.xml`, `reports/junit-it-quality_change.xml`
- `database/ddl/**`·Core 모듈·`quality`(WO-405)·`tests/qa`·matrix/test_cases 변경 없음.

엔드포인트(`@trace FR-QUAL-04`):
- `POST /quality-tests/{id}/grade-changes`(QUALITY_CREATE, 201): `grade_type`(OFFICIAL/BUYER)·`new_grade_detail_id`·`reason` 필수 → `quality_test_history`(이전/새 코드 텍스트는 서버가 채움, PENDING, `changed_by`), 검사 행 `FOR UPDATE`로 같은 검사·같은 `grade_type` PENDING 중복 409(병렬 4건 중 1건만 201), 취소 검사 409, 현재와 같은 등급 422, 다른 체계·비활성 코드 400, 마감 월·시즌 409(다른 검사보다 먼저), 감사 `CREATE`.
- `GET /quality-grade-changes?status=`(QUALITY_VIEW; `status` 기본 PENDING, 값 외 400 INVALID_QUERY, 농가 지정 필수, 페이지네이션, ASSIGNED_FIELDS 적용). 항목에 `requested_by`·`requested_at`·`crop_cycle_id`·`new_grade_code`.
- `GET /quality-tests/{id}/history`(QUALITY_VIEW, 오래된 순, 페이지네이션).
- `POST /quality-grade-changes/{history_id}/approve`·`/reject`(QUALITY_APPROVE, `IdempotentRoute`, 준비 계정 `require_operational_account` 403): 검사·요청 행 잠금 → `close_guard`(test_date 월·작형 시즌, **가장 먼저**) → 요청자≠승인자 403(`require_distinct_actors`) → PENDING만(아니면 409 INVALID_STATE_TRANSITION) → 취소 검사 409 → (보낸 경우만) `quality_test.updated_at` 낙관적 잠금 → 등급 열·`approved_by`·`updated_at` 갱신(승인) / 등급 불변(반려) → 감사 `APPROVE`/`REJECT`. 응답은 이력 행 + `affects_existing_sales:false` + `quality_test`. 판매(`sales_log`)는 읽지도 쓰지도 않는다.
- 승인 대기 통합 소스 `QUALITY_APPROVE`: QUALITY_APPROVE 보유 농가·데이터 범위 교집합의 PENDING 건, **요청자 본인 건 제외**, 취소 검사 제외, 금액 키 없음.
- **공개 함수(`__all__`)**: `pending_grade_changes_for_caller(conn, ctx, *, crop_cycle_id=None)`, `has_pending_change(conn, quality_test_id)`(잘못된 id는 False).

## ③ 실행 명령과 최초 실행 결과
| 구분 | 명령 | 결과 |
|---|---|---|
| 선실패(구현 전 최초) | `python -m pytest tests/backend/integration/quality_change tests/backend/integration/approvals -p no:cacheprovider --tb=short -q --junitxml=reports/junit-first-WO-406.xml` | 147건: **실패 70·오류 47·skip 0·통과 30**. 통과 30은 이미 있는 W3 `approvals` 테스트(`quality_change` 쪽 통과는 라우트가 없어도 참인 거부 계열 일부). 실패·오류 사유는 라우트 부재(404)와 그로 인한 픽스처(`pending`) 오류 |
| 구현 후 첫 실행 | 같은 폴더 | 147건 중 144 통과·3 실패 — 3건 모두 **테스트 쪽 결함**(요청자인 FM이 이미 승인된 건을 다시 승인하면 요청자 403이 먼저라는 내 순서 A-2를 테스트가 잘못 가정 2건, `authorize`에 str 농가 id 전달 1건). 단언을 약화하지 않고 올바른 역할(승인자 FO)·UUID로 고쳐 재실행 |
| 최종 | `python -m pytest tests/backend/integration/quality_change tests/backend/integration/approvals tests/backend/integration/quality -p no:cacheprovider --junitxml=reports/junit-it-quality_change.xml` | 374 통과·0 실패·0 skip |
| 정적 | `ruff check backend/app/modules/quality_change backend/app/modules/approvals tests/backend/integration/quality_change`, `mypy app/modules/quality_change app/modules/approvals`(backend에서) | 0 / 0 (`ruff check backend` 전체에는 병렬 WO-411 `market_risk`의 E501 6건이 있음 — 내 파일 아님) |
| QA 린터·DB 가드 | `pytest tests/qa/test_route_lint.py tests/qa/test_ci_tools.py tests/backend/db` | 84 통과 |
| 정리 | `python -m app.db.sweep`(backend에서, `--drop` 미사용) | 고아 `test_1976c9e0` 1개 — 내 실행은 종료·정리됨, 병렬 WO(404·411)의 활성 스키마로 보여 건드리지 않음(총괄이 병렬 종료 후 정리) |
JUnit에 접속 문자열·비밀번호 없음(`--tb=short`, `password` 검색 0).

## ④ TC 통과표 (BE 16/16)
| TC-ID | 결과 | 검증 테스트(파일) |
|---|---|---|
| QUAL-04-01 (HAPPY) | 통과 | test_qc_accept `test_approvers_see_the_requests_of_others_in_the_unified_list`(FO·FM), `..._requesters_own_request_is_not_in_his_list...`, `..._decided_request_leaves_the_list...`, `..._view_but_no_approval_right_gets_an_empty_quality_list` |
| QUAL-04-02 | 통과 | test_qc_request `test_pending_list_for_roles_with_quality_view`(FO·FM·SM·CO), 상태 필터·기본값·페이지네이션·타 농가·FW/AM/SA 403·농가 누락 400·무토큰 401 |
| QUAL-04-03 | 통과 | `test_history_of_a_test_lists_its_requests_oldest_first`(FO·FM·SM·CO), 비권한 403, 타 농가·미지·형식 오류·무토큰, 빈 목록 |
| QUAL-04-04 (HAPPY) | 통과 | test_qc_decide `test_approve_by_permitted_roles_updates_history_and_the_grade`(FO↔FM 교차), BUYER 승인 시 공식 등급 불변, 감사 행, 낙관적 잠금, 역할·농가·준비 계정 403 |
| QUAL-04-05 (STATE) | 통과 | `test_approve_again_or_after_reject_is_409...`, 취소 검사 409, 마감 월·시즌 `CLOSED_PERIOD` 우선 |
| QUAL-04-06 (HAPPY) | 통과 | `test_reject_by_permitted_roles_keeps_the_grade` |
| QUAL-04-07 (VALID) | 통과 | `test_reject_reason_violations_are_400`(6종), 본문 없음 400 |
| QUAL-04-08 (STATE) | 통과 | `test_reject_again_or_after_approve_is_409...` 2건 |
| QUAL-04-09 (AUDIT) | 통과 | `test_reject_audit_row_has_actor_role_reason_and_before_after` |
| QUAL-04-10 (HAPPY) | 통과 | test_qc_request `test_request_by_permitted_roles_creates_a_pending_row_with_server_filled_codes`(FO·FM), BUYER·이전 등급 없음, 중복 409·다른 구분 허용·병렬 1건, 같은 등급 422, 다른 체계 400, 취소 검사 409, 마감, 역할·농가 403 |
| QUAL-04-11 (VALID) | 통과 | 필수 3종 누락 400, 형식 위반 7종 400, 서버 소유 필드 거부 |
| QUAL-04-12 (AUDIT) | 통과 | `test_reason_is_required_and_the_audit_row_has_actor_role_reason_and_values` |
| QUAL-04-13 (PERM) | 통과(해석 ⑤-1) | test_qc_accept `test_roles_without_any_sales_right_never_see_a_quality_item`(FW·CO·SA), `test_another_account_or_no_membership_never_sees_a_quality_item` |
| QUAL-04-16 (ACCEPT) | 통과 | `test_change_creates_history_then_approval_updates_the_grade`, `test_reject_needs_a_reason_and_keeps_the_grade` |
| QUAL-04-17 (ACCEPT) | 통과 | `test_the_requester_cannot_approve_his_own_change_even_holding_the_approval_right`, test_qc_decide 요청자 승인·반려 403(FO·FM 각각) |
| QUAL-04-18 (ACCEPT) | 통과 | `test_an_approval_never_changes_a_sale_that_is_already_registered`(`sales_log` 전 열 불변·감사 0건·`affects_existing_sales:false`) |

추가 테스트(케이스 없음, W4 보충 4항): 승인·반려 각각 ① 같은 키+같은 본문 재생·감사 1회 ② 같은 키+다른 본문 409 IDEMPOTENCY_CONFLICT ③ 키 없음 400 ④ 새 키 재시도 409 INVALID_STATE_TRANSITION·감사 1회, 병렬 새 키 4건 중 200 1건 ⑤ 준비 계정 403, 4xx 미저장 후 같은 키 재전송, 공개 함수 2종, 모듈 import 가드·단일 쓰기 모듈 가드.

## ⑤ 설계 공백·불일치(가정 포함) — PENDING_DECISIONS 후보
1. **[QA-D-066 / TC-QUAL-04-13, 부분 이관]** ADR-0180 §3은 비권한자의 `GET /approvals/pending`을 빈 목록(403 아님)으로 반영하라고 하나, 403은 `approvals/router.py`가 `SALES_VIEW`를 선언해 생기고 그 파일은 이 WO의 수정 가능 경로 밖(공유 예외는 `sources.py`뿐)이며, 바꾸면 W3 `approvals`·`sales_confirm`·`settlement` 테스트(FW·CO·SA 403 기대)와 라우트 린터 R3(권한 선언 필수)에 영향이 간다. 그래서 **기존 W3 동작을 바꾸지 않았다**(WO 작업 순서 5·W4_ORDER 불일치 6과 같은 방향). QUAL-04-13 테스트는 "403 또는 빈 목록이며 품질 항목이 새지 않음"으로 써서 어느 쪽으로 정해져도 통과한다. 정리 방향 제안: `approvals/router.py`의 권한 선언을 `NO_PERMISSION_ROUTES`(tests/qa) 등재 + 서비스 쪽 빈 목록 처리로 바꾸고, W3 테스트의 403 단언과 세 케이스(SALE-04-05·AUTH-22-13·SETTLE-01-05·QUAL-04-13)를 qa가 함께 정정.
2. **TC-QUAL-04-13 케이스 원문**("허용 역할 -, 거부 역할 FO…SA 전부")은 HAPPY 케이스 04-01과 자기모순(WO-305 §5-1과 같은 생성 결함 추정). 현재 구현: SALES_VIEW 없는 FW·CO·SA·범위 밖 계정 403(라우터), SALES_VIEW는 있으나 QUALITY_APPROVE가 없는 SM·AM은 빈 품질 목록.
3. **요청자 본인 건 제외**: 품질은 ADR-0056에 따라 본인 건을 목록에서 뺀다(판매 확정은 ADR-0099로 본인 확정 허용이라 포함 — 다름).
4. **승인 순서(가정 A-2)**: 마감 → 요청자≠승인자 403 → 상태 409. 요청자가 이미 처리된 자기 건을 다시 누르면 409가 아니라 403이다(정보 노출 최소).
5. **반려 사유 저장 위치(A-4)**: `quality_test_history.reason`은 요청 사유로 유지, 반려 사유는 `audit_log.reason`(DDL에 반려 사유 열 없음). 화면이 반려 사유를 보여야 하면 감사 조회가 아니라 열 추가(DDL 초안+ADR) 필요.
6. **`quality_test.approved_by`**: 승인 시 승인자로 기록(열이 이미 있음). 의미가 "검사 등급의 최종 승인자"라는 해석(가정).
7. **승인 본문**: 명세에 본문이 없어 선택 `{comment, expected_updated_at}`만 허용(`comment`는 감사 사유, `expected_updated_at`은 `quality_test.updated_at` 비교 — 이력 테이블에 `updated_at`이 없어 검사 행을 대상으로 함). 보내지 않으면 잠금 없이 행 잠금으로만 보호. 그 외 필드 400.
8. **마감 기준일**: 검사의 `test_date`(W4 보충 2; WO-405와 동일). 케이스와 충돌 없음.
9. **승인 시점 코드 재검증 안 함**: 요청 후 등급 코드가 비활성·DEPRECATED가 되어도 승인 가능(코드가 삭제되어 `new_grade_detail_id`가 NULL이면 409로 막고 반려 안내). 필요하면 재검증 규칙을 ADR로.
10. **응답 형태**: 이력 응답에 `requested_by`·`requested_at`(= `changed_by`·`changed_at`) 별칭 추가, 승인·반려 응답에 `quality_test`(WO-405 `get_quality_test` 형태) 포함. 목록·이력은 `{items,total,limit,offset}`(QA-D-049).
11. **판매 단가 "신규 판매부터 새 등급 단가"**: 현재 `sales` 모듈에 품질 등급 기반 단가 산정이 없어(판매 단가는 요청 값) 증명 가능한 부분은 "기존 `sales_log` 불변"까지다. 등급 연동 단가가 필요하면 별도 결정.
12. **FIELD_WORKER·금액**: 이 엔드포인트들에 금액 필드가 없고 FW는 QUALITY_* 권한이 없어 전부 403(비노출·금액 전송 403 케이스 해당 없음).
13. **오프라인**: 등급 변경 요청·승인은 `sync` 대상이 아니다(경로 없음).
14. **WO-405 취소 규칙 교체는 못 했다**: `quality.service._pending_change`(읽기 전용 쿼리)를 `has_pending_change` 호출로 바꾸려면 `quality`가 `quality_change`를 import해야 하는데, `quality_change`가 `quality`를 import하므로 **순환(PD-33 금지)** 이고 `quality`는 수정 가능 경로 밖이다. 판정은 같은 조건(`approval_status='PENDING'`, 같은 검사)이며 양쪽 테스트가 각각 증명한다. 정리 시 `has_pending_change`를 호출부(상위 계층)에서 쓰거나, 규칙을 `core`로 올리는 설계 후속이 필요(WO-416 검토).

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- **공유 파일 변경 요청**: `backend/app/modules/approvals/router.py`(QA-D-066 — 위 ⑤-1, 메인 세션 결정 후 WO-408/403 또는 별도 소규모 WO) / `tests/qa` World.ids 해석기(아래 표, WO-416).
- **`approvals/sources.py` 후속(WO-408 → WO-403)**: 현재 `_SOURCES`는 `SALES_CONFIRM`·`SETTLEMENT_CONFIRM`·`CLOSE_PERIOD_REOPEN`·`QUALITY_APPROVE`. 항목은 같은 모양(`type,target_id,title,crop_cycle_id,requested_at,requested_by,farm_business_id`, 금액 있으면 `amount`)이며 `pending_for_caller`형 공개 함수를 import 줄·함수 1개·항목 1줄로 추가하면 된다. 단일 import 지점 가드는 그대로 유효.
- **World.ids 해석기 목록(WO-416이 등록)**

| 경로 파라미터 | 사용 라우트 | 테스트 데이터 생성 방법 |
|---|---|---|
| `quality_test_id` | `POST/GET /quality-tests/{id}/grade-changes`·`/history`(WO-405 해석기와 동일) | 같은 농가 작형에 `harvest_log`를 만들고 `RowFactory.insert("quality_test", harvest_log_id=…, crop_cycle_id=…, test_date=…, moisture_percent=…)` 또는 FO로 `POST /quality-tests`. POST 본문 `{grade_type:'OFFICIAL', new_grade_detail_id:<QUALITY_GRADE_SYSTEM의 OFFICIAL 자식 detail_id(PREMIUM 등)>, reason:'x'}`; 검사의 현재 등급과 달라야 하며 같은 검사·구분 PENDING이 없어야 한다(요청마다 새 검사 행) |
| `history_id` | `POST /quality-grade-changes/{history_id}/approve`·`/reject` | `RowFactory.insert("quality_test_history", quality_test_id=…, grade_type="OFFICIAL", new_grade_detail_id=<detail>, new_grade_code="PREMIUM", approval_status="PENDING", changed_by=<**호출자와 다른** 사용자 app_user_id>)`. **상태를 바꾸므로 호출마다 새 행**, `changed_by`가 호출자 본인이면 403(권한 아님). approve·reject는 `Idempotency-Key` 필수, reject 본문 `{reason:'x'}` |
| 헤더 | approve·reject | `IDEMPOTENT_ROUTES`에 `POST /quality-grade-changes/{}/approve`·`/reject` 필요 |
| 쿼리 | `GET /quality-grade-changes` | `farm_business_id` 필수(없으면 400), 선택 `status=PENDING|APPROVED|REJECTED` |
- 권한 매트릭스 기대: `QUALITY_CREATE`(grade-changes POST) FO·FM, `QUALITY_VIEW`(history·목록) FO·FM·SM·CO, `QUALITY_APPROVE`(approve·reject) FO·FM(시드 DDL 18). SA·무소속·타 농가는 거부.
- **케이스 추가 제안(catalog는 qa)**: ① 승인·반려 IdempotentRoute 5종×2(새 키 재시도 409 포함) ② 마감 월·시즌 `CLOSED_PERIOD` 우선(승인·반려·요청) ③ 준비 계정 403 ④ 취소 검사 409 ⑤ 같은 등급 요청 422·다른 체계 400 ⑥ 병렬 요청 중복 방지 ⑦ 이력·목록 페이지네이션 ⑧ 낙관적 잠금 409 CONCURRENT_UPDATE. 모두 이미 테스트로 존재하므로 ID만 부여하면 된다.
- **WO-424(FE 품질 화면)** 참고: 응답에 `affects_existing_sales:false`, 목록 항목에 `requested_by`, 승인 불가 사유(본인 요청 403·마감 409·이미 처리 409)가 서버에서 오며 승인·반려는 `Idempotency-Key` 필수.

## ⑦ Evidence
`reports/junit-first-WO-406.xml`(선실패 147건: 실패 70·오류 47·통과 30), `reports/junit-it-quality_change.xml`(374 통과). 커밋은 웨이브 종료 시 메인 세션.

## ⑧ 남은 일
- QA-D-066 반영(`approvals/router.py` + W3 테스트·케이스 정정) — 메인 세션 결정 후 담당 WO 지정.
- WO-416: World.ids 해석기 등록, 케이스 추가 제안 반영, `has_pending_change`·`quality` 취소 규칙의 순환 없는 정리 검토.
- 고아 스키마 `test_1976c9e0` 확인·`sweep --drop`(병렬 WO 종료 후).
