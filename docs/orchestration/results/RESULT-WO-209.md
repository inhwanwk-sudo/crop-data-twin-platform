# RESULT-WO-209 — 작업일지 정정·취소·이력·충돌 해결과 비용 연쇄 (FR-WORK-06·07·08, FR-COST-02)

## ① 요약
**판정: 조건부 PASS (자기 보고, qa 재검증 전).** 대상 BE 케이스 29건(TC-ID 기준) 모두 테스트로 존재하고 통과, skip 0. 새 모듈 테스트 142건 + 선행 usage 모듈 포함 WO 검증 명령 **362 passed, 0 failed, 0 skipped**. 영향 폴더(work_log·work_log_sync·material_usage·material_stock·labor·equipment·work_plan·crop_cycle·work_log_photo·db + 이 WO) + qa 린터·매트릭스 **908 passed, 3 failed**(3건은 내 경로 밖, 아래 ③). `ruff check backend tests` 오류 0, `mypy backend/app` 167개 파일 오류 0.
조건부인 이유(숨기지 않음): 케이스↔명세 불일치(§5 A), 설계 공백 가정(§5 B), 케이스 FW 허용 문구와 "관리자 전용" 명세 충돌(A-3).
- 연쇄 취소는 한 트랜잭션이고 중간 실패 주입 3지점(인력 취소·장비 취소·계획 되돌림)에서 전부 롤백됨을 확인했다.
- 금지 사항 준수: 되돌리기 git 0건, 운영 farm_db public 접근 0건(임시 스키마 `test_<hex>`만), 커밋·푸시·설치 0건, `.env` 값 비기록, DDL·PRD·API·화면·Permission·matrix·test_cases·DECISIONS 변경 0건, `tests/qa`·`core/**` 무수정. 가드 테스트 우회 코드 없음(`.delete(` 미사용; 취소는 `cancelled_at` 패턴).
- 테스트 먼저: 구현 전 `reports/junit-first-WO-209.xml` = **137 failed, 5 passed**(통과 5건은 이미 구현된 WO-205·207·208의 FR-COST-02 교차 확인 테스트; 나머지는 라우트 404/405). 구현 후 첫 실행: 142건 중 4건 실패 — **모두 테스트 쪽 오류**(정렬 순서 가정 1건, 감사 건수 질의가 cost_log 감사 행을 빠뜨린 3건). 구현 코드는 그 때문에 바뀌지 않았다.

## ② 변경 파일
신규 코드: `backend/app/modules/work_log_edit/{__init__,schemas,service,gates,router}.py`(모듈 자동 등록).
신규 테스트: `tests/backend/integration/work_log_edit/{conftest,wle_tcmark,test_wle_edit,test_wle_cancel,test_wle_resolve,test_wle_cost_reassign}.py`.
**공유 파일 예외(WO 지시: KPI 최소 수정)**: `backend/app/modules/work_log/rules.py`(`compute_kpi(plans, today=None)`: `today`가 있으면 기한이 지난 PLANNED도 지연), `backend/app/modules/work_log/service.py`(`plan_kpi`가 Asia/Seoul 오늘을 넘김). 테스트 갱신(의미 유지): `tests/backend/unit/work_log/test_work_log_rules.py`(기존 "기한 지난 PLANNED는 지연 아님" 단언을 "today 없으면 상태만, 있으면 지연"으로 바꾸고 경계 테스트 추가), `tests/backend/integration/work_log/test_log_read_kpi.py`(열린 PLANNED 계획 날짜를 2099로 올려 의도 보존, 기한 지난 PLANNED 지연 통합 테스트 추가).
기타: 이 RESULT, `docs/orchestration/wo/WO-209.md` 진행 로그, `reports/junit-first-WO-209.xml`·`junit-it-work_log_edit.xml`·`junit-it-work_log_edit-regression.xml`. 수정 가능 경로 밖은 위 KPI 예외와 로그·RESULT·reports뿐.

## ③ 실행 명령과 최초 실행 결과
1. 구현 전: `python -m pytest tests/backend/integration/work_log_edit -p no:cacheprovider -q --junitxml=reports/junit-first-WO-209.xml --continue-on-collection-errors` → 137 failed, 5 passed.
2. 구현 후 첫 실행(`-x`로 시작): 26 통과 후 1건 실패(테스트의 정렬 가정), 전체 실행에서 4건 실패(모두 테스트 쪽, 위 ①). 수정 후 142 passed.
3. WO 검증 명령: `python -m pytest tests/backend/integration/work_log_edit tests/backend/integration/material_usage tests/backend/integration/labor tests/backend/integration/equipment -p no:cacheprovider --junitxml=reports/junit-it-work_log_edit.xml` → **362 passed, 0 failed, 0 skipped**(약 50초). `ruff check backend tests` All checks passed, `mypy backend/app` 167 files 0 오류.
4. 영향 범위: `pytest tests/backend/integration/{work_log_edit,work_log,work_log_sync,material_usage,material_stock,labor,equipment,work_plan,crop_cycle,work_log_photo} tests/backend/unit/work_log tests/backend/db tests/qa/test_route_lint.py tests/qa/test_permission_matrix.py` → **908 passed, 3 failed**(`reports/junit-it-work_log_edit-regression.xml`). 3건은 선행 WO RESULT와 동일한 내 경로 밖 원인: 라우트 린터 R3 = `GET /me/notifications` 등 WO-211 알림 라우트(6건), 매트릭스 2건 = `crop_cycle_id` 해석기 미등록(qa, WO-216). 린터 출력에 내 라우트 위반 없음.

## ④ TC 통과표 (모두 PASS; 테스트 이름에 TC-ID, `@trace FR-xxx`)
| FR | TC-ID | 결과 |
|---|---|---|
| FR-WORK-06 | 01, 02(문구 §5 A-1), 03, 04, 05, 06, 07, 08, 09(§5 A-3), 10(§5 A-2), 11(§5 B-8), 12, 16 | PASS 13/13 |
| FR-WORK-07 | 01, 02(A-1), 03, 04, 05, 06, 07, 08, 09, 13 | PASS 10/10 |
| FR-WORK-08 | 01, 02, 06, 07 | PASS 4/4 |
| FR-COST-02 | 01(XCUT: 자재·인력·장비 3종), 04 | PASS 2/2 |

추가(비 TC) 검증: 역할 3(허용)·4(거부)·타 농가·구성원 없음·FW 타인 작성·미배정·배정 회수·미존재 id(403)·비 UUID(404)·무토큰(401) 매트릭스(PATCH·cancel·resolve·history), 마감 월·시즌 409 `CLOSED_PERIOD`+재오픈 안내(PATCH·cancel·resolve; 재오픈 후 허용), 취소 일지 PATCH·resolve·사용 등록 409, 낙관적 잠금(선택 `expected_updated_at` → 409 `CONCURRENT_UPDATE`), 충돌 중인 필드 PATCH 409, 연쇄 취소(자재·인력·장비 투입 0 + 비용 3행 취소·금액 0 + 재고 차감 0 + 감사 7건 + 작형 라이브 비용 0), 구매 재고 복구, 중간 실패 3지점 롤백(+같은 요청 재시도 성공), 계획 되돌림(마지막 라이브 일지일 때만, 이력·감사, 다른 상태·완료로 만들지 않은 계획은 불변), 재할당과 작성자 분리 3단계(§아래), 정정·0 정정·취소 end-to-end 비용·재고 이동(FR-COST-02), FW 금액 비노출, KEEP_LOCAL/KEEP_SERVER 이력 양쪽 값 보존, 계획 재연결·타 작형 계획 400 원자성.

## ⑤ 설계 공백·불일치 (가정 포함) — 메인 세션이 PENDING_DECISIONS에 올릴 것
### A. 케이스 ↔ 명세 (qa 정정 요청, 원문 보존)
1. **TC-FR-WORK-06-02 / 07-02 "필수 필드를 하나씩 제거(details, category) → 400"**: WO 공통 규칙(PATCH 부분 수정)과 모순. 한 필드 생략은 200(테스트 `test_a_missing_field_is_a_partial_update_not_an_error`로 명시), 400 = 사유 누락·빈 값·명시적 null·알 수 없는 필드(`actual_qty`/`actual_unit`/`log_date`/`user_id` 포함)·변경 값 전무(`nothing_to_change`)·현재 값과 동일(`no_change`). qa: "필드 하나 제거"를 "reason 제거"로 정정.
2. **TC-FR-WORK-06-10 "resolution: '테스트'/'SERVER'|'CLIENT'"**: API 명세·ADR-0148은 `KEEP_LOCAL|KEEP_SERVER`. 명세대로 구현, SERVER/CLIENT/소문자는 400(`field_errors[resolution]`). 케이스 본문 `{resolution: '테스트'}`는 유효값으로 정정 필요.
3. **TC-FR-WORK-06-09 "허용 역할 FO, FM, FW"**: API 명세는 resolve-conflict를 **관리자 전용**(SCR-WORK-01)이라 하고 FW는 `WORK_LOG_UPDATE`를 가졌어도 403(`restricted_farm_ids` 기준)으로 구현. 케이스의 FW를 허용에서 제외해 정정 요청. 테스트: FO·FM 200, FW·SM·AM·CO·SA 403.
4. **TC-FR-WORK-06-11 "reason 없으면 400" 대 API 명세 "reason?(선택)"**: 케이스·WO 지시("사유 필수")를 따라 **reason 필수**로 구현(명세 표기 정정 또는 케이스 유지 결정 필요).
5. **PATCH 본문 이름**: 명세는 `change_reason`, 케이스·`core.cancel`은 `reason`. 둘 다 받고 서로 다르면 400.
6. **TC-FR-WORK-06-05 설명 "재고차감 ADJUSTMENT(+) 복원"**: WO-205 채택(PD 확정 대기)대로 USAGE_DEDUCTION 행 수량을 0으로 갱신해 복원(순효과 동일, 합계 복구를 테스트로 확인). ADJUSTMENT(+) 방식 전환은 ADR 필요(WO-205 B-1과 동일 쟁점).

### B. 설계 공백 (보수적 기본값)
1. **PATCH 수정 대상**: `details`·`category`·`extra_data`만(명세). 셋 다 null 지우기 불가(400); `extra_data`는 통째 교체(병합 없음), 1만 자 상한은 생성 본문과 같음.
2. **변경 없음**: 현재 값과 같은 값만 보내면 400 `no_change`(이력·감사 0건). 일부만 같으면 그 필드는 이력 행을 만들지 않음.
3. **이력 행**: 변경된 필드마다 1행, `before/after_value`는 텍스트(불리언 true/false, JSON은 키 정렬 문자열), `changed_at`은 행 삽입 시각(`clock_timestamp()`)이라 같은 PATCH 안에서도 순서가 보존됨. 감사는 PATCH당 1행(`UPDATE`, 전체 행 전후).
4. **충돌 대기 필드 보호**: `sync_conflict_data`에 이름이 있는 필드의 PATCH는 409 `INVALID_STATE_TRANSITION`(해결 먼저). 다른 필드는 가능하고 충돌은 유지.
5. **FW 범위**: 정정·취소는 본인 작성(`work_log.user_id`) + 현재 배정 작형만(명세는 `created_by`라고 쓰지만 투입 모듈과 같이 `user_id` 사용; 팩토리·동기화·생성이 둘을 같게 채움). FO·FM은 계정 전체.
6. **계획 되돌림 판정**: 계획 상태가 COMPLETED이고 다른 라이브 일지가 없으면 되돌림. "이 일지가 완료시켰는지"는 `work_plan_history` 사유 문구로만 알 수 있어 판정에 쓰지 않았다(현재 완료 전이 경로는 일지 생성뿐). 되돌림은 `work_plan.revert_plan_completion`(이력·감사 포함). 작형 상태(IN_PROGRESS)는 되돌리지 않음(명세 없음).
7. **재고 알림**: 취소는 재고를 늘리기만 해 `material_stock.notify_after_decrease`(delta<0일 때만 동작)를 호출하지 않았다(WO-206b 메모의 "같은 호출"은 감소 경로 한정으로 해석). 필요하면 한 줄 추가.
8. **resolve-conflict**: KEEP_LOCAL은 충돌 필드의 `local` 값을 씀(계획 재연결은 생성 규칙대로 검증, 이전 계획이 COMPLETED이고 라이브 일지가 없으면 PLANNED로 되돌림, 새 계획 상태는 건드리지 않음). `is_exception_work`+계획 모순·수량 단위 누락은 400. 이력 행은 **두 방식 모두 충돌 필드마다 1행**: KEEP_SERVER는 before=after이고 사유 문구에 폐기된 로컬 값을 적어 두 값이 모두 남음(감사 `before_value`에도 `sync_conflict_data` 전체 보존). 이미 해결·충돌 없음·취소된 일지 = 409 `INVALID_STATE_TRANSITION`, 마감 월 = 409 `CLOSED_PERIOD`(충돌 유지).
9. **취소 응답**: 일지 응답 + `cascade{materials, labor, equipment, plan_reverted}`(명세에 응답 모양 없음).
10. **updated_by**: 취소는 `cancelled_by`가 행위자이고 `updated_by`는 갱신하지 않음(`cancel_with_columns` 공통 동작).
11. **KPI 지연 정의(WO 지시 자동 승인)**: 기한이 지난 PLANNED는 지연에 포함(`today`=Asia/Seoul 오늘, 계획일 당일은 지연 아님, CANCELLED·COMPLETED 제외). `compute_kpi(plans)`처럼 `today` 없이 부르면 이전 읽기(상태만) 유지. **qa 정정 요청 PLAN-04-07**: 케이스 "지연 기준은 예정일 초과"와 이제 일치. 시간 폭탄 주의: 기존 KPI 통합 테스트의 열린 PLANNED 계획은 2099 날짜로 고정했다.
12. **시계 의존 테스트 날짜**: 새 테스트는 2027~2028년 작업일을 쓴다(미래라 오늘 기준 규칙과 무관).

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- 공유 파일 변경 요청 없음(KPI 예외 적용 완료). 허용 목록 요청 없음(4라우트 모두 `gates.edit_gate`로 권한 선언, `?farm_business_id=` 수용).
- **World.ids 해석기 목록**(qa, WO-216) — 새 경로 파라미터는 `work_log_id` 하나이며 기존 WO-203·205 해석기를 그대로 쓴다:

| 경로 파라미터 | 방법 |
|---|---|
| `work_log_id` (`PATCH /work-logs/{id}`, `POST …/cancel`, `POST …/resolve-conflict`, `GET …/history`) | WO-203 해석기와 같은 일지(`rf.insert("work_log", crop_cycle_id=<하네스 작형>, user_id=<계정 app_user_id>, log_date=…)`, FW를 작형에 배정). PATCH·cancel·resolve 본문 `{}`는 400이라 허용 역할의 `not in (401,403,404,500)` 검사를 통과. **허용**: PATCH·cancel = FO·FM·FW(FW는 일지 작성자일 때만, 아니면 403), resolve-conflict = **FO·FM만**(FW 403), history = FO·FM·FW·CO(SM·AM·SA 403). resolve-conflict 정상 호출 확인에는 `sync_status='SYNC_FAILED'`와 `sync_conflict_data={"details":{"local":"a","server":"b"}}`를 일지에 넣어야 함 |

  IDOR `FARM_OWNED_PARAMS`의 `work_log_id`는 이미 등록 대상이므로 4개 라우트가 타 농가 id 403 점검을 자동으로 받는다.
- **공개 서비스 함수(PD-33, `app.modules.work_log_edit.__all__`)**: `update_work_log(conn, ctx, work_log_id, patch)`, `cancel_work_log(conn, ctx, work_log_id, reason, expected_updated_at=None)`, `resolve_conflict(conn, ctx, work_log_id, resolution, reason, expected_updated_at=None)`, `list_history(conn, work_log_id)`. 모두 커밋하지 않는다.
- **WO-204c(동기화의 하위 기록)에 필요한 시그니처 메모**(이 WO 범위 아님): 자재 `material_usage.create_usage(conn, ctx, work_log_id, MaterialCreate)`, 인력 `labor.create_labor_usage(conn, ctx, work_log_id, LaborCreate)`, 장비 `equipment.create_equipment_usage(conn, ctx, work_log_id, EquipmentCreate)`. 세 투입 행 모두 `client_temp_id` 열이 없어 멱등 키가 없다(하위 항목 재전송 중복 방지에는 DDL 초안 필요 — 각 RESULT에 이미 기록). 자재는 `create_usage` 직후 `material_stock.notify_after_decrease(delta=-quantity)` 호출 필요(라우터 패치와 동일, WO-206b).
- **프런트(WO-224)**: PATCH 본문 `{details?, category?, extra_data?, reason}`(+`change_reason` 별칭), 취소 `{reason}` → 응답에 `cascade`, resolve `{resolution: KEEP_LOCAL|KEEP_SERVER, reason}`, 이력 `{items:[{history_id, work_log_id, changed_field, before_value, after_value, change_reason, changed_by, changed_at}]}`. 오류: 마감 409 `CLOSED_PERIOD`(재오픈 안내), 취소 일지·이미 해결·충돌 필드 편집 409 `INVALID_STATE_TRANSITION`, 낙관적 잠금 409 `CONCURRENT_UPDATE`, FW 타인 일지 403.
- W3: 비용 집계는 `cost_log.cancelled_at IS NULL`만 더할 것(취소 행은 금액 0이지만 표시가 기준).

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션. JUnit: `reports/junit-first-WO-209.xml`(구현 전 137 실패+5 통과), `reports/junit-it-work_log_edit.xml`(362 통과), `reports/junit-it-work_log_edit-regression.xml`(908 통과·3 실패는 경로 밖).

## ⑧ 남은 일
- qa(WO-216): `work_log_id` 해석기에 resolve-conflict 사전 조건(SYNC_FAILED+충돌 데이터)·허용 역할 차이 반영, 케이스 정정 A-1~A-4·A-6, PLAN-04-07 문구.
- 메인: B-1~B-11을 PENDING_DECISIONS에 기록(특히 A-3 FW 허용 여부, A-4 reason 필수 여부, B-7 재고 알림 호출, B-11 KPI 지연 정의), WO-204c 발행.

## §WO-209b (ADR-0176 반영, 2026-11-26)
**판정: 조건부 PASS (자기 보고).** 구현 전 실패 JUnit `reports/junit-first-WO-209b.xml`(work_log_edit·notification·webpush·db 실행: 33 실패+1 수집 오류, 나머지 통과). 구현 후 전체 백엔드+qa `pytest tests/backend tests/qa`(`reports/junit-it-work_log_edit-209b-regression.xml`, 로그 `reports/wo209b-full.log`): **2928 passed, 1 failed, 1 xfailed**. 실패 1건 = `tests/qa/test_w2_gate.py::test_field_worker_receives_no_money_key_in_any_w2_response`(qa 헬퍼가 FW로 단가·일당을 보냄 → ADR-0176 §2에 따라 403; **qa가 본문에서 금액 필드를 빼도록 정정 필요**, tests/qa 수정 금지). `ruff check backend tests` 0, `mypy backend/app`(루트)·`cd backend && mypy app` 둘 다 0(168 파일). 수정 경로 밖 변경 없음(DDL 28 파일 무수정, 되돌리기 git·가드 우회 0, 운영 DB 접근 0).

| 항목 | 처리 |
|---|---|
| B1 QA-D-041 / §3 | `work_log.hide_conflict_money(roles, data)` 공개 함수: FIELD_WORKER만 가진 호출자에게 `sync_conflict_data`·`conflict_fields`의 금액 키(마지막 `.` 뒤 이름이 price·cost·amount·daily_rate·unit_rate 포함, `unit_price_type`·`pay_basis`·`rate_basis` 제외)를 제거. 적용: work_log 라우터(`GET` 단건·목록), work_log_sync 응답, work_log_edit 응답. 회귀 테스트 `test_wle_wo209b.py`. **qa 요청: `tests/qa/test_w2_gate.py::test_field_worker_sync_conflict_does_not_reveal_the_servers_price_or_rate`의 `xfail(strict=True)` 마커 해제**(단독 실행 시 XPASS(strict) 확인; FW가 금액을 보낼 수 없게 되어 충돌 키 자체가 생기지 않고, 방어적 제거도 동작) |
| B2 QA-D-043 | `DELETE /me/push-subscriptions/{subscription_id}`를 `@router.delete(..., status_code=204)` 데코레이터로 복원(`add_api_route` 우회·우회 주석 삭제). 서비스는 `is_active = FALSE`만 수행(테스트: 204, 행 유지, 재호출 204, 미존재 404). TC-DB-06 가드(강화판)는 이 한 줄 데코레이터 정규식만 예외로 제거하고 파일 나머지의 `.delete(`·`DELETE FROM`·우회 형태를 탐지 — **통과**. 가드 예외 신설 없음. 확인: 탐지는 라우트 파일 텍스트에서 허용 정규식(`^@router.delete("/me/push-subscriptions/{subscription_id}"…)$`)에 맞는 줄만 지운 뒤 검사하므로, 내가 쓴 주석·독스트링에 `.delete(` 문자열을 넣지 않아야 한다 |
| B3 QA-D-044 / §4 | `resolve-conflict`의 `reason` 선택. 생략 가능, 빈 문자열·공백은 여전히 400. 이력 문구는 항상 "동기화 충돌 해결: 로컬/서버 값 유지 (…값: …)"이고 사유가 있을 때만 " — 사유"를 덧붙임. 감사 사유는 입력 사유, 없으면 "동기화 충돌 해결: 로컬/서버 값 유지". 06-11 테스트 갱신(사유 없음 200, 사유 있음 감사·이력 보존) |
| B4 QA-D-045 | 불필요한 `# type: ignore` 3건 제거(`material_stock/safety.py`, `summary.py`, `integrations/webpush/__init__.py`); 루트와 `backend`에서 mypy 오류 0 |
| B5 QA-D-046 | 마커 4건 카탈로그 Level로 정정: CYCLE-02-07→UT, CYCLE-05-08→UT, EQUIP-01-07→IT, MATERIAL-03-07→UT(2곳). **`python scripts/trace_check.py`는 아직 exit 1**: 스크립트가 `**/junit*.xml` 전부를 읽고 "나쁜 결과 우선"이라, qa 증거 파일 `reports/w216/junit-be-first.xml`(옛 마커 4건)과 구현 전 실패 JUnit(`junit-first-*.xml`, FE 구 파일 등)이 결함으로 남는다. 소스 쪽 마커는 정리 완료(grep 확인). 메인/qa가 이 증거 파일을 `reports/` 검사 대상에서 빼거나 최신 JUnit만 쓰도록 정리해야 exit 0 |
| B6 / §7 DDL 28 | `tests/backend/db/test_db_schema_cases.py`: TC-DB-01 범위 001·004~028(`range(4, 29)`), TC-DB-08 강제 재적용 목록에 DDL 28(`error_rolled_back`, 스키마·행 수 불변), 새 테스트 `test_ddl28_cost_log_source_index_exists_and_serves_the_cascade_lookup`(인덱스 정의 `(source_table, source_id)` + `enable_seqscan=off` EXPLAIN이 `idx_cost_log_source` 사용). DDL 파일 무수정 |
| §1 푸시 endpoint | `integrations/webpush.is_allowed_push_endpoint(url)`: https만, 자격 증명·localhost·`.localhost/.local/.internal/.lan/.home/.corp/.intranet/.private/.localdomain`·모든 IP 리터럴(루프백·사설·링크로컬·공인, 0x·10진 변형 포함)·단일 라벨 호스트 거부, 점이 있는 공개 호스트명만 허용. 구독 스키마가 사용(400 `field_errors[endpoint]`, 입력값 비반영), 등록 시 DNS·HTTP 호출 없음(소켓 차단 테스트), `PywebpushSender.send`가 발송 전 같은 규칙 재검증(`ENDPOINT_BLOCKED`, 푸시 함수 미호출). 테스트: 단위 `tests/backend/unit/webpush/test_webpush_host.py`, 통합 `test_notif_push.py` |
| §2 FW 금액 입력 | 공개 함수 `work_log.reject_money_input(ctx, names)`(FIELD_WORKER만 가진 호출자가 `unit_price*`·`unit_rate*`·`daily_rate`·`*_amount`를 보내면 403 `PERMISSION_DENIED`, `field_errors`에 필드명, 값이 null이어도 "보냄"으로 판단). 적용: 자재·인력·장비 등록·정정(동기화 하위 항목 포함), 재고 등록은 FW에 권한 자체가 없음. 인력 `worker_id`는 본인(또는 미지정)만(403 `worker_id`), `work_log.create_log`는 타 담당자에게 배정된 계획 연결 거부(403 `work_plan_id`; 본인·미배정 계획 허용, 동기화 포함). 금액은 서버 계산: 인력은 표준일당(테스트: 2일×120,000=240,000), 자재·장비는 단가 소스가 없어 0원+경고. FO·FM 등은 기존대로 입력 가능. **기존 테스트 영향(약화 아님, 요구 변경)**: FW 역할로 금액을 보내던 자재·인력·장비 등록·정정 매개변수에서 FIELD_WORKER를 제외하고 마감 월 루프는 금액 없는 본문으로 바꿨으며, FW의 금액 없는 등록·수량 정정·응답 금액 비노출은 `test_wle_cost_reassign.py`/`test_wle_wo209b.py`가 같은 FR을 다룬다(FW 케이스 ID 05-01 등은 FO·FM으로 계속 통과) |
| §5 사진 연쇄 | `work_log_photo.cancel_photos_for_work_log(conn, work_log_id, reason, actor_user, actor_role=None)` 공개 함수 추가, `work_log_edit.cancel_work_log`가 투입 연쇄 뒤·일지 취소 앞에서 호출(같은 트랜잭션; 응답 `cascade.photos`). `cancelled_at/by`, 사유 = 일지 취소 사유 승계(이미 취소된 사진은 기존 사유 유지), 사진별 감사 `CANCEL`, 이후 `GET /files/{id}` 404, 사진 목록에서 제외. 뒤 단계 실패 시 사진 취소도 롤백(주입 테스트) |

**공개 서비스 함수 추가**: `work_log.reject_money_input`, `work_log.hide_conflict_money`, `work_log_photo.cancel_photos_for_work_log`, `webpush.is_allowed_push_endpoint`.
**qa 정정 요청 요약**: (1) `test_w2_gate.py` xfail(strict) 마커(QA-D-041) 해제, (2) 같은 파일 `test_field_worker_receives_no_money_key_in_any_w2_response`의 FW 호출 본문에서 `unit_price_amount`·`unit_rate_amount` 제거(헬퍼 `material`/`labor`/`equipment`의 FW 사용분), (3) TC-FR-WORK-06-11 케이스에서 "reason 없으면 400" 삭제(ADR-0148·0176), (4) `reports/w216/junit-be-first.xml` 등 증거 JUnit이 `trace_check`에 섞이지 않게 처리, (5) 라우트 파라미터 해석기는 변동 없음.
**메모**: 재고 복구는 ADR-0176 §6에 따라 현행(USAGE_DEDUCTION 0 갱신) 유지 — 코드 변경 없음. 전체 스위트 40분은 두 개의 동시 실행(내 실수로 `-x` 실행이 겹침)이 시간을 늘렸다.
