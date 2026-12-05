# RESULT-WO-306 — 정산 확정(판매확정자≠정산확정자)·정산 취소

## 1. 요약
**자기보고: 조건부 PASS(qa 미검증).** `settlement` 모듈(DOM-17)을 새로 만들어 `POST /sales-logs/{id}/settlement`, `POST /settlements/{id}/cancel` 두 금전 API와 공개 서비스를 구현했다. 신규 테스트 200건 전부 통과(0 실패·0 skip). `ruff check backend` 오류 0, `mypy backend/app/modules/settlement` 오류 0, sweep 고아 스키마 0.

**조건**: TC-FR-SETTLE-01-01·01-05(`GET /approvals/pending`의 정산 소스)는 `approvals/sources.py` 등록이 필요한데 수정 가능 경로 밖이다. 소스 함수(`settlement.pending_for_caller`)와 "소스를 등록하면 엔드포인트에 나온다"는 증명(테스트 안에서 `_SOURCES`에 임시 등록)까지만 끝냈고, 실제 등록은 §6 공유 파일 변경 요청이다.

## 2. 변경 파일 (수정 가능 경로 밖 0건)
- 신규 `backend/app/modules/settlement/`: `__init__.py`(공개 서비스), `rules.py`, `schemas.py`, `gates.py`, `service.py`, `router.py`
- 신규 `tests/backend/integration/settlement/`: `conftest.py`, `settle_fixtures.py`, `test_settlement_create.py`, `test_settlement_idempotency.py`, `test_settlement_cancel.py`, `test_settlement_services.py`, `test_settlement_rules_unit.py`
- 신규 보고서 `reports/junit-first-be-WO-306.xml`, `reports/junit-it-settlement.xml`, `reports/junit-it-settlement-full.xml`, `reports/junit-it-settlement-run1.xml`
- `main.py`·core·DDL·`approvals`·`sales`·`sales_confirm`·matrix/test_cases.csv·tests/qa 변경 없음. 다른 모듈은 공개 서비스(`sales.get_sales_scope/ensure_sales_access`, `sales_confirm.get_confirmation`, `crop_cycle.ensure_cycle_access`)만 import.

엔드포인트(`@trace` FR-SETTLE-01·04·05만):
- `POST /sales-logs/{sales_log_id}/settlement`(201) — `IdempotentRoute`, SETTLEMENT_CONFIRM(FO·SM·AM), `require_operational_account`, 판매 행의 작형으로 농가 고정. 순서: 게이트(권한·농가) → 작형 `FOR UPDATE` → 판매 행 `FOR UPDATE` → 판매 CONFIRMED 아니면 409 → 작형 상태 409 → `sales_confirm.get_confirmation().confirmed_by`와 `require_distinct_actors`(같으면 403) → `close_guard.assert_open`(판매 `sold_at` 월·시즌, 409 CLOSED_PERIOD) → 살아 있는 정산이 있으면 409 INVALID_STATE_TRANSITION → 공제 합계가 판매금액 초과면 422 → INSERT(`CONFIRMED`, `approved_by`=호출자) → `audit_log`(action `CONFIRM`, before null/after).
- `POST /settlements/{settlement_log_id}/cancel`(200) — 같은 경로 규칙. PENDING은 SETTLEMENT_CONFIRM, CONFIRMED는 SETTLEMENT_CANCEL(FARM_OWNER만, 아니면 403), 사유 필수(400), 마감 409, 이미 취소됨 409 INVALID_STATE_TRANSITION, 취소되지 않은 `payment_log`가 있으면 409 CONFLICT. `cancel.cancel_with_status`로 상태·감사(`CANCEL`, 전후값·사유·역할).
- 공개 서비스(`settlement.__all__`): `get_settlement`, `get_settlement_scope`(`SettlementScope`), `ensure_settlement_access`, `settlement_status_of_sale`, `settled_amount(conn, cycle, include_pending=False)`, `pending_for_caller`, `pending_settlement_confirmations`.
- 응답: `settlement_log` 열 + `calculation{sales_amount, 세 공제, deduction_total, settlement_amount, formula}`. 금액 키는 `sensitive_response` 목록에 포함(FIELD_WORKER는 SETTLEMENT 권한이 없어 403이 먼저).

## 3. 실행 명령과 최초 실행 결과
- **구현 전 최초 실행(실패 증거)**: `cd backend; python -m pytest ../tests/backend/integration/settlement -p no:cacheprovider -q --continue-on-collection-errors --junitxml=../reports/junit-first-be-WO-306.xml` → **200건 중 194 실패·6 통과**(통과 6건은 모듈이 없어도 참인 가드: 무토큰 401·소스 가드 등). 멱등 5종×확정·취소 케이스도 구현 전에 작성해 이 실행에 포함. 실패 사유는 정산 라우트 404와 모듈 없음(`app.modules.settlement`)이었고 픽스처 오류가 아님을 확인.
- **구현 후 첫 실행**: 200건 중 191 통과·9 실패. 모두 테스트 쪽 오류(준비 계정 행의 `approved_by`에 로그인 문자열 `user_id` 사용, 기본 판매 250,000원에 기본 공제 500,000원이라 422, UUID 문자열 비교, 라우터 객체 순회). 구현 코드 변경 없이 테스트 데이터만 고쳐 재실행 → **200 통과·0 실패·0 skip**. 케이스 약화·삭제 없음.
- 통합: `python -m pytest ../tests/backend/integration/settlement ../tests/backend/integration/sales ../tests/backend/integration/sales_confirm ../tests/backend/integration/approvals ../tests/qa ../tests/backend/db --junitxml=../reports/junit-it-settlement-full.xml` → **678 통과·2 실패**. 실패 2건 = `tests/qa/test_permission_matrix.py`의 `test_every_guarded_route_allows_exactly_the_seeded_roles`·`test_farm_outsider_is_refused_on_every_guarded_route`: `PATCH/POST /cost-logs`의 `cost_log_id` 해석기 미등록(WO-301, qa WO-316 몫; WO-304·305 RESULT와 같은 증상). 이 테스트가 첫 실패에서 멈추므로 **정산 두 라우트가 매트릭스 검증에 들어갔는지는 해석기 등록 전에는 확인 불가**(§6 표). 라우트 린터 R1~R4·TC-DB-06은 통과.
- 정적 검사: `ruff check backend` All checks passed, `mypy backend/app/modules/settlement` no issues.
- `python -m app.db.sweep` → `orphan test_* schemas: 0`(내 세션 스키마는 정상 종료로 정리됨).

## 4. TC 통과표 (BE 22건; 테스트 이름에 TC-ID)
| TC-ID | 결과 | 테스트 |
|---|---|---|
| SETTLE-01-01 (HAPPY, approvals/pending) | **부분** | 정산 대기 목록 함수·항목 형태(`type,target_id,title,crop_cycle_id,amount,requested_at,requested_by`)·확정자 본인 제외·정산 후 제거 PASS. 엔드포인트 노출은 소스 등록이 필요해 테스트가 `_SOURCES`에 임시 등록해 PASS; 실제 등록은 공유 파일 변경 요청 |
| SETTLE-01-02, 04-01 (HAPPY) | PASS | FO·SM·AM × 농가 쿼리 유무(확정자는 다른 사람), 작형 IN_PROGRESS/HARVESTED/SETTLED |
| SETTLE-01-03, 04-02 (VALID) | PASS(아래 5-3 단서) | 필수 3종 제거 400, 형식 위반 27변형(음수·문자·null·bool·배열·객체·NaN·거대값)·소수 3자리·비객체·추가 필드 400, 데이터 불변 |
| SETTLE-01-04, 04-03 (IDEMP) | PASS | 같은 키 재생(정산·감사 1회)·다른 본문 409 IDEMPOTENCY_CONFLICT·키 없음 400·4xx 미저장 후 같은 키 재전송·동시 같은 키·**새 키 재시도 409 INVALID_STATE_TRANSITION(1회)**·동시 새 키 4건 중 201 1건·준비 계정 403 |
| SETTLE-01-05 (PERM, approvals/pending) | PASS(해석은 5-1) | FW·CO·SA 403, 범위 밖 계정 403 또는 빈 목록 |
| SETTLE-01-08 | PASS | 2,500,000 − 400,000 − 100,000 − 0 = 2,000,000 서버 계산, 본문 `settlement_amount` 무시 |
| SETTLE-01-09 | PASS | PENDING·취소 판매 409, 호출이 판매를 확정하지 않음, 작형 상태 409, 판매당 정산 1건 |
| SETTLE-01-10 | PASS | 판매확정자 본인 403(FO·SM) |
| SETTLE-04-04 (PERM) | PASS | FM·FW·CO·SA 403, 타 농가·무소속·농가 쿼리 불일치·미지/형식 오류 id·준비 계정·무토큰, FW 금액 전송 403(본문에 금액 키 없음) |
| SETTLE-04-07 | PASS | 확정·정산이 각각 별도 `audit_log`·`approved_by`, 정산 호출이 확정을 대신하지 않음 |
| SETTLE-04-08 | PASS | 단가 1·2,500·1,000,000 모두 같은 사용자 403, **한 사람이 SM+AM 두 역할**로 확정 후 정산 403, 다른 사람 201 |
| SETTLE-05-01 | PASS | PENDING: FO·SM·AM 200, CONFIRMED: FO 200 |
| SETTLE-05-02 | PASS | reason 누락·빈 문자열·공백·null·숫자·501자·추가 필드·본문 없음 400, 불변 |
| SETTLE-05-03 (IDEMP) | PASS | 재생·다른 본문 409·키 없음 400·4xx 미저장·동시·새 키 재시도 409(1회)·동시 새 키 4건 중 200 1건 |
| SETTLE-05-04 (STATE) | PASS | 재취소 409 INVALID_STATE_TRANSITION, 상태·`updated_at`·감사 불변, 마감 월·시즌 409 CLOSED_PERIOD |
| SETTLE-05-05 (AUDIT) | PASS | 사유 필수, `audit_log`에 행위자·역할·사유·before/after 1건 |
| SETTLE-05-06 (PERM) | PASS | FM·FW·CO·SA 403, 타 농가·무소속, FW 금액 전송 403, 준비 계정 403 |
| SETTLE-05-09 | PASS | AM이 PENDING 정산을 사유와 함께 취소 200, 취소 후 같은 판매에 새 정산 201 |
| SETTLE-05-10 | PASS | AM·SM의 확정 정산 취소 403, FO 200(입금 없음), 입금 1건 있으면 409(취소된 입금은 무시), 정산 취소 전 판매 취소 409 → 후 200 |
추가: 공개 서비스, 소스 가드(타 모듈 라우터·repo import 없음, Extended JOIN 없음, 입금·손익·마감 모듈 미참조), 라우트가 `IdempotentRoute`인지, 단위 규칙(`rules`).

## 5. 설계 공백·불일치 (가정 포함 — 보수적 기본값, 메인이 PENDING_DECISIONS에 올려 주세요)
1. **승인 대기 권한(WO-305 §5-1과 동일)**: ADR-0063·TC-SETTLE-01-01은 "승인 권한이 없으면 빈 목록(403 아님)"이나 TC-SETTLE-01-05는 "허용 역할 -, 거부 FO…SA 전부 403"(허용 역할 열이 비어 생성된 오기로 보임)이다. 이미 구현된 엔드포인트(`SALES_VIEW` 선언: FW·CO·SA·범위 밖 403, 권한 없는 멤버는 빈 목록)를 따랐다. qa의 정정 방향 결정 필요.
2. **정산 "확정"의 의미(T-1)**: 명세에 PENDING 정산을 확정하는 API가 없고 `POST /sales-logs/{id}/settlement`가 SETTLEMENT_CONFIRM으로 `settlement_log`를 만든다. 그래서 **생성 즉시 CONFIRMED**, `approved_by`=호출자로 했다. PENDING 정산은 API로 만들 수 없고(DB 이관 등 외부 경로), 취소는 가능(SETTLEMENT_CONFIRM). TC-05-09·05-01의 PENDING 데이터는 팩토리로 직접 삽입했다.
3. **TC-01-03·04-02 vs TC-01-08·명세 v1.26의 `settlement_amount`**: 01-03/04-02는 `settlement_amount`를 필수 필드로 보고 "하나씩 제거 시 400"을 요구하지만, 명세(§0.x EG-17: "요청 본문에서 제거")와 01-08("요청 본문의 settlement_amount는 받지 않음")은 서버 계산이다. 01-02·04-01의 본문 예에는 `settlement_amount`가 있고 2xx를 기대한다. 구현: **세 공제 항목만 필수**(생략 시 400), `settlement_amount`는 선택·**값을 읽지 않음**(비숫자면 400). 케이스 01-03·04-02의 "settlement_amount 제거 → 400" 단계는 명세와 충돌하므로 **qa가 정정 필요**(코드에 맞춰 케이스를 고치지는 않았다; 이 단계만 테스트하지 않음). 정지 사유로 보지 않았다(정지 조건은 분리 승인 응답 코드·명세 밖 계산 항목).
4. **분리 승인 위반 응답 코드**: 명세·케이스(01-10, 04-08) 모두 403 PERMISSION_DENIED로 일치. 두 역할 보유자는 `user_id` 비교로 막힌다. 판매 확정자 기록이 비어 있으면(사용자 삭제 등) 403으로 거부한다.
5. **공제 규칙(T-4)**: 세 공제는 ≥ 0, 소수 2자리까지(초과 400), 합계가 판매금액을 넘으면 422 `UNPROCESSABLE`(`field_errors[other_deduction_amount]`; WO-304 초과 수량과 같은 코드). 합계 = 판매금액이면 정산금액 0을 허용. 세금 등 명세 밖 항목은 쓰지 않았다.
6. **판매당 정산 1건(T-2)**: DDL에 유일 제약이 없어 응용에서 막는다(작형 → 판매 행 `FOR UPDATE` 후 살아 있는 정산 존재 확인, 취소분 제외). 동시 새 키 4건 테스트로 증명. DDL 부분 유일 인덱스(`WHERE approval_status <> 'CANCELLED'`)가 있으면 이중 방어가 되므로 후속 DDL 제안(필수 아님).
7. **판매 취소 시 PENDING 정산 처리 규칙(WO 요청 사항, 보수적 기본값)**: ① CONFIRMED 정산이 있으면 판매 취소 409(WO-304가 이미 구현: "정산을 먼저 취소하세요") ② **PENDING 정산이 있으면 판매 취소와 함께 그 정산도 CANCELLED로 처리하고 정산 행마다 `audit_log`(action `CANCEL`, 사유 = 판매 취소 사유, 행위자 = 취소자)를 남긴다.** ②의 구현은 `sales.cancel_sales_log` 안에서 해야 하나(`sales`는 수정 불가) `sales`가 `settlement`를 import할 수 없으므로(선행 모듈 규칙) **현재는 구현되어 있지 않다.** 실제로는 API가 PENDING 정산을 만들지 않아(§5-2) 발생 가능성이 낮다. 방어로 이 WO의 조회들은 취소된 판매의 정산을 집계에서 제외한다(`settled_amount`) / 대기 목록은 CONFIRMED 판매만 본다. 후속 조치는 §6.
8. **정산 취소 규칙(T-5)**: 입금 기록은 취소되지 않은 `payment_log`만 센다(취소된 입금은 집계에서 빠지는 ADR-0057과 일치). 상태 불문 적용(명세는 CONFIRMED만 언급, PENDING은 입금이 없는 것이 정상이라 같은 규칙이 더 안전). 응답 코드는 `409 CONFLICT`(명세: "409"; 판매 취소 쪽의 INVALID_STATE_TRANSITION과 달리 상태 전이가 아니므로). 작형 상태가 IN_PROGRESS·HARVESTED·SETTLED가 아니면 취소도 409 INVALID_STATE_TRANSITION.
9. **승인 대기 목록의 의미**: 정산 확정 API가 생성=확정이므로 "대기"는 **확정된 판매 중 살아 있는 정산이 없고 호출자가 확정하지 않은 것**이다(`target_id`=판매 id → `POST /sales-logs/{target_id}/settlement`, `requested_by`=판매 확정자, `amount`=판매금액, `requested_at`=확정 시각). ADR-0063 4항의 "본인 건 제외"가 여기서는 BMD-0017의 "확정자 본인 제외"와 일치한다. PENDING 정산 행은 처리할 확정 API가 없어 목록에 넣지 않았다.
10. **응답 코드**: 정산 생성 201, 취소 200. `farm_business_id` 쿼리는 판매·정산 행의 농가와 다르면 403, UUID 아님 400. 감사 항목: 확정 `CONFIRM`(before null), 취소 `CANCEL`. 확정 알림은 정의가 없어 보내지 않음(WO-305 §5-6과 동일).
11. **`approvals` 테스트 1건의 낡은 전제**: `tests/backend/integration/approvals/test_pending.py::test_the_extension_point_lists_sources_and_the_module_imports_only_public_services`는 `approvals`가 `app.modules.settle*`를 import하지 않음을 요구한다(WO-306이 선행이 아니던 시점의 가드). 소스를 등록하려면 이 가드를 "settlement의 공개 서비스만 import"로 고쳐야 한다(경로·가드 모두 이 WO 밖이라 건드리지 않음, 가드 약화 금지 준수).

## 6. 공유 파일 변경 요청·다음 WO 메모
- **(소규모 후속 WO 요청) `approvals` 정산 소스 등록**: `backend/app/modules/approvals/sources.py`에 `from app.modules import settlement`와
  ```python
  def _settlement_confirm(conn, ctx, crop_cycle_id):
      return settlement.pending_for_caller(conn, ctx, crop_cycle_id=crop_cycle_id)
  _SOURCES = {"SALES_CONFIRM": _sales_confirm, "SETTLEMENT_CONFIRM": _settlement_confirm}
  ```
  한 줄 등록이 필요하다(`KNOWN_TYPES`에는 이미 있음). 함께 `tests/backend/integration/approvals/test_pending.py`의 (a) `settlement import` 금지 정규식 라인을 "공개 서비스만 허용"으로 바꾸고 (b) `test_filters_type_and_cycle_and_the_farm_scope`의 "SETTLEMENT_CONFIRM은 소스가 없어 빈 목록" 단정(해당 데이터에 확정·미정산 판매가 없으면 계속 참)을 점검해야 한다. 등록 후 TC-SETTLE-01-01·01-05를 엔드포인트 기준으로 PASS로 확정할 수 있다(테스트는 이미 임시 등록으로 같은 경로를 통과함).
- **(소규모 후속 WO 요청) `sales.cancel_sales_log`의 PENDING 정산 연쇄 취소(§5-7 ②)**: `sales`는 `settlement`를 import할 수 없으므로 두 방법 중 선택 필요. (A) 판매 쪽에 "판매 취소 훅" 등록 지점을 두고 `settlement`가 `cancel_pending_for_sale(conn, sale_id, reason, actor)`를 등록(모듈 부팅 시 등록은 `main.py` 동결이라 곤란), (B) 판매 취소 SQL에서 `settlement_log`를 직접 갱신(테이블은 공유 DB이므로 가능하나 감사 규약상 `cancel.cancel_with_status` 사용 권장). 현재 보수적 방어: PENDING 정산은 API로 생기지 않음.
- **qa(WO-316) `World.ids` 해석기·경로 파라미터 등록**:

| 경로 파라미터/대상 | 테스트 데이터 생성 방법 |
|---|---|
| `sales_log_id`(`POST /sales-logs/{id}/settlement`) | **CONFIRMED 판매**: 판매 등록(`POST /sales-logs`, FM 이상, 새 Idempotency-Key, 수량 ×단가 ≥ 공제 합계 500,000 되도록 예: 1000×2500)→ `POST /sales-logs/{id}/confirm`을 **SALES_MANAGER**로(정산 호출 역할과 달라야 함). 정산은 상태를 바꾸므로 요청마다 새 판매 행. 정산 호출 본문 `{commission_amount, transport_cost_amount, other_deduction_amount}`(세 값 모두 필수, ≥ 0) |
| `settlement_log_id`(`POST /settlements/{id}/cancel`) | 위 판매를 FARM_OWNER가 아닌 SM이 확정한 뒤 FARM_OWNER 또는 AM으로 정산(201) → 응답 `settlement_log_id`. 취소는 상태를 바꾸므로 요청마다 새 정산. 본문 `{reason}`. 확정 정산 취소는 FARM_OWNER만(AM·SM 403) |
| 헤더 | 두 라우트 모두 `Idempotency-Key` 필수(`IDEMPOTENT_ROUTES`에 `POST /sales-logs/{}/settlement`, `POST /settlements/{}/cancel`) |
| 권한 매트릭스 기대 | 두 라우트 모두 선언 코드 `SETTLEMENT_CONFIRM` → FO·SM·AM 허용, FM·FW·CO·SA 403. (확정 정산 취소의 `SETTLEMENT_CANCEL`은 서비스 안 2차 검사라 매트릭스에는 나타나지 않음) |
| 동일 사용자 | 매트릭스에서 판매 확정자와 정산 호출자가 같은 역할이면 403이 되므로, 확정은 항상 다른 사람이 하도록 준비해야 한다 |

- **WO-307(입금)**: `settlement.get_settlement_scope`·`ensure_settlement_access`·`settlement_status_of_sale` 사용. 입금 쓰기는 작형 → **정산 행 `FOR UPDATE`**(이 WO의 취소가 같은 순서로 잠금) 후 `CONFIRMED` 확인·마감(`paid_at`)을 하고, 정산이 PENDING/CANCELLED이면 거부해야 취소와 경합하지 않는다. 입금 합계 > 정산금액은 명세대로 경고 허용.
- **WO-308(손익)**: `settlement.settled_amount(conn, cycle)`(CONFIRMED만, 취소 판매 제외)을 "정산 확정 금액"으로, `include_pending=True`는 예상값용. 판매 중 정산이 없는 건이 있으면 "예상손익(부분확정)"(FR-PROFIT-07)로 표시해야 한다. 채널 비교(`sales_confirm.channel_summary`)는 취소가 아닌 정산(PENDING·CONFIRMED)의 공제를 반영하는 기존 규칙 유지.
- **WO-310(마감)**: 정산 확정·취소는 판매 `sold_at` 월이 기준(ADR-0073, 이 WO가 `close_guard.assert_open`으로 연결).
- **WO-311**: `settlement.pending_for_caller`로 홈 승인 카드 구성 가능(approvals 등록 전에도 직접 호출).
- 팩토리/픽스처: 기존 파일 수정 없음(`settle_fixtures.py` 신규, conftest는 `sales_confirm`의 `confirm_fixtures`를 sys.path로 재사용). 작업 트리 되돌리기 명령·가드 우회·운영 DB 접근 없음, 비밀 비기록.

## 7. Evidence
커밋은 웨이브 종료 시 메인 세션. 증거 파일: `reports/junit-first-be-WO-306.xml`(최초 194 실패/6 통과), `reports/junit-it-settlement.xml`(정산 200 통과), `reports/junit-it-settlement-full.xml`(정산·sales·sales_confirm·approvals·qa·db 678 통과/2 실패 — WO-301 `cost_log_id` 해석기).

## 8. 남은 일
qa 독립 검증(WO-316); `approvals` 정산 소스 등록과 낡은 가드 정정(소규모 후속 WO); 판매 취소 시 PENDING 정산 연쇄 취소(§5-7 ②); TC-SETTLE-01-03·04-02·01-01·01-05 케이스 정정/해석(§5-1·3); `sales_log_id`·`settlement_log_id` 해석기 등록 후 권한 매트릭스가 두 라우트를 포함하는지 확인; §5의 가정(2·5·6·8·9)을 PENDING_DECISIONS에 등록; DDL 부분 유일 인덱스 검토(선택).
