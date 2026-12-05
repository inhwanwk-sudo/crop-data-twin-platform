# RESULT-WO-305 — 판매 확정(분리 승인 1단계)·승인 대기 통합 조회·채널별 비교

## 1. 요약
**자기보고: PASS(qa 미검증).** `sales_confirm`(확정·채널 비교)·`approvals`(승인 대기 통합) 두 모듈을 새로 만들어 FR-SALE-04·05의 BE 케이스 13건을 모두 통과시켰다. 신규 테스트 76건(sales_confirm + approvals) 통과·0 실패·0 skip. sales·qa·db 가드 포함 478 통과, 실패 2건은 이 WO 소관이 아님(§3). `ruff check backend` 오류 0, `mypy backend/app/modules/sales_confirm backend/app/modules/approvals` 오류 0.

## 2. 변경 파일 (수정 가능 경로 밖 0건)
- 신규 `backend/app/modules/sales_confirm/`: `__init__.py`(공개 서비스), `rules.py`, `schemas.py`, `gates.py`, `service.py`, `router.py`
- 신규 `backend/app/modules/approvals/`: `__init__.py`, `sources.py`(소스 목록·확장 지점), `router.py`
- 신규 `tests/backend/integration/sales_confirm/`: `conftest.py`, `confirm_fixtures.py`, `confirm_tcmark.py`, `test_confirm.py`, `test_channel_summary.py`, `test_channel_rules_unit.py`(UT)
- 신규 `tests/backend/integration/approvals/`: `conftest.py`(sales_confirm 픽스처 재사용), `test_pending.py`
- `main.py`·core·DDL·matrix/test_cases.csv·tests/qa 변경 없음. 기존 `sales` 모듈·테스트도 수정하지 않음(그 공개 서비스 `get_sales_scope`·`ensure_sales_access`·`get_sales_log`만 import, 라우터·gates 비참조).

엔드포인트(`@trace` FR-SALE-04·05만):
- `POST /sales-logs/{sales_log_id}/confirm` — `IdempotentRoute`(키 필수 400, 같은 키 재생·다른 본문 409 IDEMPOTENCY_CONFLICT), `SALES_CONFIRM`(FARM_OWNER·SALES_MANAGER만, 그 외 403), `require_operational_account`(준비 계정 403), 판매 행의 작형으로 농가 고정(쿼리 농가 불일치 403), 작형 행 `FOR UPDATE` 후 PENDING만 확정(그 외 409 INVALID_STATE_TRANSITION), `close_guard.assert_open`(`sold_at` 월·시즌 마감 409 CLOSED_PERIOD), `approved_by`·`updated_at` 기록, `audit_log`(action `CONFIRM`, 전후값, actor_role). 선택 본문 `{comment}`는 감사 사유로 저장.
- `GET /sales-logs/channel-summary?crop_cycle_id=` — `SALES_VIEW`(FO·FM·SM·AM; FW·CO·SA 403), 작형 접근(Data Scope) 확인, 채널별 건수·수량·금액·가중 평균단가·정산공제·순수익, 순수익 큰 순. 취소 판매·취소 정산 제외.
- `GET /approvals/pending?type=&crop_cycle_id=&limit=&offset=` — 승인 권한 보유 항목만(SALES_CONFIRM 보유 농가·ASSIGNED_FIELDS 적용). 응답 `{items,total,limit,offset}`, 항목 `type,target_id,title,crop_cycle_id,amount,requested_at,requested_by`. 알려진 6개 type 값 외는 400 INVALID_QUERY, 소스가 없는 type은 빈 목록.
- 공개 서비스(`sales_confirm.__all__`): `get_confirmation(conn, sale_id)`→`Confirmation(sales_log_id, approval_status, confirmed_by, confirmed_at)`(WO-306이 `core.permissions.require_distinct_actors`로 정산확정자와 비교), `pending_sales_confirmations(conn, farm_ids, crop_cycle_id=, field_ids=, include_amount=)`, `pending_for_caller`, `channel_summary`. `approvals.source_types()`.
- 확장 지점: `approvals/sources.py`의 `_SOURCES` 딕셔너리에 WO-306 이후 정산 확정 읽기 함수를 추가하면 합쳐진다(이 WO는 정산 모듈을 import하지 않음; 소스 가드 테스트로 확인).

## 3. 실행 명령과 최초 실행 결과
- **구현 전 최초 실행(실패 증거)**: `cd backend; python -m pytest ../tests/backend/integration/sales_confirm ../tests/backend/integration/approvals -p no:cacheprovider -q --continue-on-collection-errors --junitxml=../reports/junit-first-be-WO-305.xml` → **76건 중 74 실패·2 통과**(통과 2건은 모듈이 없어도 참인 무토큰 401 계열 가드). 파일 `reports/junit-first-be-WO-305.xml`. 멱등 5종 케이스도 구현 전에 작성해 이 실행에 포함.
- **구현 후 첫 실행**: 76건 전부 통과(수정 반복 없음). `reports/junit-it-sales_confirm.xml`(sales_confirm·approvals), 같은 파일을 sales·qa·db와 합친 실행으로 덮어씀.
- 통합 실행: `python -m pytest ../tests/backend/integration/sales ../tests/backend/integration/sales_confirm ../tests/backend/integration/approvals ../tests/qa ../tests/backend/db --junitxml=../reports/junit-it-sales_confirm.xml` → **478 통과·2 실패**. 실패 2건 = `test_permission_matrix`(`test_every_guarded_route_allows_exactly_the_seeded_roles`, `test_farm_outsider_is_refused_on_every_guarded_route`): `PATCH/POST /cost-logs`의 `cost_log_id`·본문 해석기 미등록(병렬 WO-301, qa WO-316 몫). 이 WO의 3개 라우트는 실패 목록에 없고 라우트 린터(R1~R4)·TC-DB-06 통과(R4: confirm이 IdempotentRoute). 단, 매트릭스 테스트가 첫 실패에서 멈추는 구조라 `sales_log_id` 해석기가 등록되기 전까지는 이 WO 라우트가 검증 대상에 들어갔는지 확신할 수 없다(§6 표 참조).
- 정적 검사: `ruff check backend` 오류 0, `mypy backend/app/modules/sales_confirm backend/app/modules/approvals` 오류 0.
- sweep: `python -m app.db.sweep` → 고아 `test_005882a9` 1개. 내 세션 스키마는 픽스처가 정상 종료로 정리했고(내 실행 종료 후 남은 것), 이 스키마는 병렬 WO의 활성 스키마일 수 있어 `--drop` 하지 않음(총괄이 병렬 종료 후 정리).

## 4. TC 통과표 (BE 13건; 테스트 이름에 TC-ID)
| TC-ID | 결과 | 테스트 |
|---|---|---|
| SALE-04-01 (HAPPY) | PASS | test_pending_sales_confirmations_for_approvers(FO·SM), test_the_farm_query_narrows_to_that_farm |
| SALE-04-02 (HAPPY) | PASS | test_confirm_by_permitted_roles(FO·SM × 농가 쿼리 유무), 작형 IN_PROGRESS/HARVESTED 허용 |
| SALE-04-03 (IDEMP) | PASS | 같은 키 재생(감사 1회)·다른 본문 409 IDEMPOTENCY_CONFLICT·키 없음 400·4xx 미저장·동시 같은 키 1회·**새 키 재시도 409 INVALID_STATE_TRANSITION(감사 1회)**·동시 새 키 4건 중 200 1건 |
| SALE-04-04 (STATE) | PASS | 확정 재요청·취소 판매·작형 PLANNED/CLOSED/CANCELLED/FAILED 409, 상태·감사 불변 |
| SALE-04-05 (PERM) | PASS | FW·CO·SA 403, 타 농가·무소속 403(농가 지정 시), 무토큰 401 |
| SALE-04-08 | PASS | 판매·정산 담당자가 FM 등록 판매 확정(approved_by=SM, 감사 1건) |
| SALE-04-09 | PASS | 등록자 본인 확정 200, `get_confirmation().confirmed_by` 저장, 같은 사람 `require_distinct_actors` 403·다른 사람 통과(정산 쪽 실제 403은 WO-306에서 증명) |
| SALE-04-10 | PASS | 확정 후 재확정·취소 후 확정 409 |
| SALE-04-11 | PASS | PENDING만 목록, 확정 시 항목 제거, type/작형 필터, 페이지네이션, 타 농가 항목 비노출 |
| SALE-05-01 | PASS | FO·FM·SM·AM 200, 작형 누락 400, 형식 오류 400 INVALID_QUERY |
| SALE-05-02 | PASS | FW·CO·SA 403(본문에 금액·items 없음), 타 농가·무소속·미지 작형·농가 쿼리 불일치·준비 계정 403, 무토큰 401 |
| SALE-05-05 (UT) | PASS | 직판 3,000,000 / 공판장 3,500,000(4,000,000 − 500,000), 정렬·가중평균·동일 채널 합산·0 수량 |
| SALE-05-06 | PASS | 취소 판매·취소 정산 제외, 정산 공제 반영, 순수익 큰 순, 판매 없는 작형은 빈 목록 |
추가: 마감 월·시즌 마감 409 CLOSED_PERIOD(상태·감사 불변), 다른 달 마감은 무영향, 준비 계정 403, FW 금액 전송 403(본문 검증보다 권한이 먼저), 확정자의 금액 필드 전송 400, 역할×상태 교집합(FM·FW·AM·CO·SA 403), 소스 가드(타 모듈 라우터·repo import 없음, Extended 테이블 JOIN 없음, 정산 모듈 import 없음).

## 5. 설계 공백·불일치 (가정 포함 — 보수적 기본값, 메인이 PENDING_DECISIONS에 올려 주세요)
1. **승인 대기 권한: ADR-0063 vs 케이스·린터**: ADR-0063 4항·검증 방법은 "승인 권한이 없으면 빈 목록(403 아님), FIELD_WORKER는 빈 목록"이지만, TC-FR-SALE-04-05는 권한 없는 역할·범위 밖 계정을 403으로 요구하고(케이스 표의 "허용 역할 -, 거부 역할 FO…SA 전부"는 허용 역할 열이 비어 생성된 오기로 보임) 라우트 린터 R3는 모든 라우트에 권한 선언(`NO_PERMISSION_ROUTES` 등재는 tests/qa 소관)을 요구한다. 보수적 기본값: 엔드포인트가 `SALES_VIEW`를 선언 → FW·CO·SA와 범위 밖 계정은 403, `SALES_VIEW`는 있으나 승인 권한이 없는 FM·AM은 ADR대로 빈 목록 200. ADR-0063과 케이스의 정정 방향(qa/설계)을 정해 주세요. 정산 확정 대기가 합쳐질 때 AM(정산 확정 권한)은 `SALES_VIEW`가 있어 같은 규칙으로 동작한다. 다른 승인 type(품질·저장·병해충·재오픈)을 추가할 WO는 해당 승인 권한만 있는 역할(예: 선언 코드가 없는 역할)이 403이 되는지 재검토가 필요하다.
2. **자기 요청 건 제외**: ADR-0063 4항(ADR-0056 자기 승인 금지로 요청자 본인 건 제외)과 ADR-0099·API v1.26(판매 등록자 본인 확정 허용)·TC-SALE-04-09가 충돌. 판매 확정에서는 본인 건을 목록에 **포함**(확정 가능하므로)했다. 정산 확정(요청자≠확정자)·품질·폐기 등은 소스를 추가하는 WO가 본인 건 제외를 적용해야 한다.
3. **확정 시작 상태·확정 후 편집 범위**: 명세에 없어 PENDING만 확정(WO-304 §5의 PENDING만 수정·취소와 일치), 작형 상태는 IN_PROGRESS·HARVESTED·SETTLED만(그 외 409 INVALID_STATE_TRANSITION). 확정 후 정정은 WO-304 규칙(PATCH 409, 취소는 SALES_CANCEL=FARM_OWNER만) 그대로.
4. **확정 시각 열 없음**: `sales_log.approved_at`이 없어 확정 시각 = 확정 시점의 `updated_at`·`audit_log.performed_at`(action `CONFIRM`). `get_confirmation().confirmed_at`은 감사 행의 최신 CONFIRM 시각(없으면 `updated_at`). 열 추가가 필요하면 DDL 요청.
5. **confirm 본문**: 명세에 본문이 없다. 선택 `{comment}`(최대 500자, 감사 사유)만 허용하고 그 외 필드는 400(서버 소유 필드). "같은 키+다른 본문 409" 케이스는 이 필드로 증명.
6. **알림**: WO 작업 순서 3의 "확정 알림 1회"를 정의하는 알림 유형·수신자가 명세에 없어 알림은 보내지 않는다(감사 1회로 이중 확정 없음을 증명). 확정 알림 정의가 필요하면 별도 결정.
7. **채널 비교 범위**: 순수익 = 판매액 − 취소 아닌 정산(PENDING·CONFIRMED)의 수수료·운송비·기타 공제 합. 정산 확정 건만 반영할지는 명세에 없음(WO-304의 `net_sales_amount`가 PENDING 판매를 포함하는 것과 맞춤). 채널 NULL은 `UNSPECIFIED`. 정렬은 "채널별 순수익 정렬"을 순수익 큰 순(동률은 채널 코드)으로 해석(케이스 기대값의 나열 순서가 직판·공판장이라 오름차순 가능성도 있음 — qa 확인).
8. **TC-SALE-04-09의 정산 절반**: "A의 settlement 403, B는 200"은 정산 API(WO-306)가 있어야 증명 가능. 이 WO는 확정자 기록·조회와 `require_distinct_actors` 동작까지 증명했고, 정산 엔드포인트 케이스는 WO-306이 `sales_confirm.get_confirmation`으로 증명해야 한다.
9. 확정은 PATCH/PUT이 아니라 `expected_updated_at` 낙관적 잠금을 두지 않았다(0.5.3: 수정에만 적용, 상태 전이형은 새 키 재시도 409로 보호).

## 6. 공유 파일 변경 요청·다음 WO 메모
- **qa(WO-316) `World.ids` 해석기·경로 파라미터 등록**:

| 경로 파라미터/대상 | 테스트 데이터 생성 방법 |
|---|---|
| `sales_log_id`(`POST /sales-logs/{id}/confirm`) | WO-304 해석기와 동일한 PENDING 판매(`POST /sales-logs`, 새 Idempotency-Key). **confirm은 상태를 바꾸므로 요청마다 새 행**(구매처·수량을 달리해 중복 보호 409 회피) |
| `GET /sales-logs/channel-summary` | 쿼리 `crop_cycle_id`(기존 해석기 재사용) |
| `GET /approvals/pending` | 파라미터 없음(선택 `type`, `crop_cycle_id`) |
| 헤더 | confirm은 `Idempotency-Key` 필수(IDEMPOTENT_ROUTES 목록에 `POST /sales-logs/{}/confirm`이 이미 있으면 그대로) |
- 권한 매트릭스 기대: confirm=SALES_CONFIRM(FO·SM), channel-summary·approvals/pending=SALES_VIEW(FO·FM·SM·AM). approvals/pending은 FM·AM이 권한 선언을 통과하되 항목은 빈 목록이다(§5-1).
- WO-306: `sales_confirm.get_confirmation(conn, sale_id).confirmed_by`와 정산 확정자를 `require_distinct_actors`로 비교(같으면 403); 정산 확정 대기 읽기 함수를 `approvals/sources.py`의 `_SOURCES`(키 `SETTLEMENT_CONFIRM`)에 등록(approvals 수정 가능 경로는 이 WO 소관이므로 WO-306 발행 시 경로 허용 필요); 확정 판매의 PENDING 정산 처리는 WO-304 §5-7.
- WO-311: `pending_sales_confirmations`로 홈 승인 카드 구성 가능.
- 팩토리/픽스처: 기존 파일 수정 없음(`confirm_fixtures.py` 신규, approvals conftest는 그것을 sys.path로 재사용).
- 작업 트리 되돌리기 명령·가드 우회·운영 DB 접근 없음, 비밀 비기록.

## 7. Evidence
커밋은 웨이브 종료 시 메인 세션. 증거 파일: `reports/junit-first-be-WO-305.xml`(최초 74 실패/2 통과), `reports/junit-it-sales_confirm.xml`(sales·sales_confirm·approvals·qa·db 478 통과/2 실패 — 실패는 WO-301 cost-logs 해석기).

## 8. 남은 일
qa 독립 검증(WO-316)과 `sales_log_id` 해석기 등록 후 권한 매트릭스에 confirm 라우트 포함 확인, §5-1·2·7의 PENDING_DECISIONS 등록(승인 대기 403 vs 빈 목록·본인 건 포함·정렬), WO-306의 정산 소스 등록과 정산 쪽 SALE-04-09 증명, 고아 스키마 `test_005882a9` 확인·sweep --drop(병렬 종료 후).

## 9. 후속(WO-305 연장): 승인 대기에 정산 소스 등록 (총괄 요청)
- **변경**: `backend/app/modules/approvals/sources.py`에 `SETTLEMENT_CONFIRM` 소스 등록(`settlement.pending_for_caller`, 공개 패키지만 import — `from app.modules import sales_confirm, settlement`). 신규 `tests/backend/integration/approvals/test_pending_settlement.py`(12건), `test_pending.py`의 import 가드 갱신. 수정 경로 밖 0건.
- **테스트 우선**: 소스 등록 전 최초 실행 `reports/junit-first-be-WO-305-settle.xml` → 12건 중 4 실패(정산 항목 FO·AM, 두 type 동시 표시, 단일 import 지점 가드)·8 통과(403·빈 목록 계열은 소스가 없어도 참).
- **가드 갱신 사유(약화 아님)**: 기존 가드는 "`approvals`가 `settle*`를 import하지 않는다(WO-306은 선행이 아니었음)"였다. WO-306이 선행이 된 지금 의미가 바뀌어, (a) `sources.py` 한 파일만 정산 공개 패키지를 import할 수 있고(정확히 `["sources.py"]`), (b) 그 외 approvals 파일의 정산 import 금지, (c) 정산 하위 모듈(`app.modules.settlement.x`) import 금지, (d) 타 모듈 router/repo/service/gates/rules/schemas import 금지(기존 규칙 유지)로 더 엄격하게 정교화했다.
- **케이스**: TC-FR-SETTLE-01-01(FO·AM이 정산 대기 항목 조회, 금액·type·확정자 본인 제외·정산 후 항목 제거·두 type 공존) · 01-05(FW·CO·SA 403, 타 농가·무소속 403) 통과. 판매 확정자(SM)는 자기 확정 건을 정산 대기에서 볼 수 없음(BMD-0017).
- **회귀**: approvals·sales_confirm·settlement·`tests/qa/test_route_lint.py` 301 통과·0 실패(`reports/junit-it-approvals-settle.xml`), ruff·mypy 오류 0.
