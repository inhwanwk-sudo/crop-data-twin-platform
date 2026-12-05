# RESULT-WO-310 — 월마감·시즌마감·재오픈 요청/승인 + 마감 잠금 전수 + close-status

## 1. 요약
**자기보고: 조건부 PASS (qa 미검증).** `close_period` 모듈을 새로 만들어 마감 4개 엔드포인트(금전·승인 API, `IdempotentRoute` + `require_operational_account`)와 읽기 API 2개(`GET /close-periods/reopen-requests`, `GET /farm-businesses/{id}/close-status`, ADR-0177 결정 2)를 구현했다. 전체 258건 중 **251 통과, 7 실패(0 skip)**. 실패 7건은 모두 **다른 모듈의 마감 연결 순서 결함**(§5-1, §6 공유 파일 변경 요청)이라 코드로 우회하지 않고 실패로 남겼다. `ruff check backend` 오류 0, `mypy backend/app/modules/close_period` 오류 0, `python -m app.db.sweep` 고아 스키마 0.

## 2. 변경 파일 (수정 가능 경로 밖 0건)
- 신규 `backend/app/modules/close_period/`: `__init__.py`(공개: `close_status`, `pending_reopen_for_caller`), `rules.py`, `schemas.py`, `service.py`, `gates.py`, `router.py`
- 신규 `tests/backend/integration/close_period/`: `conftest.py`, `close_fixtures.py`, `test_close_monthly.py`, `test_close_season.py`, `test_close_reopen.py`, `test_close_status.py`, `test_close_lock_matrix.py`, `test_close_work09.py`, `test_close_rules_unit.py`
- 신규 보고서 `reports/junit-first-be-WO-310.xml`, `reports/junit-it-close_period.xml`(qa·db·approvals·crop_cycle 포함 광역 실행), `reports/junit-it-close_period-only.xml`
- `main.py`·core·DDL·타 모듈·matrix/test_cases.csv·tests/qa 변경 없음. 다른 모듈은 `crop_cycle` 공개 함수(`transition_status`, `get_cycle_scope`, `ensure_cycle_access`, `visible_cycle_ids`)와 `auth.deps`만 import(소스 가드 테스트).

엔드포인트(`@trace`):
| 엔드포인트 | 권한 | 비고 |
|---|---|---|
| `POST /farm-businesses/{id}/close-monthly` 201 | CLOSE_PERIOD_CLOSE(FARM_OWNER) | 농장 행 잠금 후 활성 행 확인, 이미 마감 409 CLOSED_PERIOD, 감사 `CLOSE` |
| `POST /crop-cycles/{id}/close-season` 201 | CLOSE_PERIOD_CLOSE(FARM_OWNER만) | `crop_cycle.transition_status`로 SETTLED→CLOSED(이력+감사) + SEASON_CLOSE 행 |
| `POST /close-periods/{id}/reopen-requests` 201 | CLOSE_PERIOD_REOPEN_REQUEST(FM·FO) | 사유 필수, 반려·취소 없음, 감사 `REOPEN_REQUEST` |
| `POST /close-periods/{id}/reopen` 200 | CLOSE_PERIOD_REOPEN(FO·SA) | 대기 요청 필수, 요청자≠승인자(403), 사유 필수, 감사 `REOPEN` |
| `GET /close-periods/reopen-requests?status=REQUESTED` | CLOSE_PERIOD_REOPEN_REQUEST | 페이지네이션(items·total·limit·offset), `farm_business_id` 필수 |
| `GET /farm-businesses/{id}/close-status?month=YYYY-MM` | CROP_CYCLE_VIEW | `monthly_closed`, `monthly_close_period_id`, `closed_at`, `season_closed_cycles[]`; 판정은 `close_guard.assert_open` 그대로(패리티 테스트) |

## 3. 실행 명령과 최초 실행 결과
- **구현 전 최초 실행(실패 증거)**: `cd backend; python -m pytest ../tests/backend/integration/close_period -p no:cacheprovider -q --continue-on-collection-errors --junitxml=../reports/junit-first-be-WO-310.xml` → 235건 중 **실패 87·오류 145(합 232)·통과 3**. 통과 3건은 라우트가 필요 없는 건(매트릭스 셀 목록 자체 점검 1, 기존 `GET /approvals/pending` 케이스 TC-FR-AUTH-22-01·22-13 2). 멱등 5종·FW·준비 계정 케이스도 구현 전에 작성해 포함.
- **구현 후**: `python -m pytest ../tests/backend/integration/close_period --junitxml=../reports/junit-it-close_period-only.xml` → **251 통과·7 실패·0 skip**(첫 구현 실행은 109 통과였고, 픽스처 결함 — 비용·판매 중복 보호에 걸리는 시나리오 데이터, 멱등 키 캐시 재사용 — 을 테스트 쪽에서 고쳐 재실행. 케이스 약화 없음).
- 광역: `../tests/qa ../tests/backend/db .../close_period .../approvals .../crop_cycle` → **502 통과·9 실패**: 7건은 위와 같고, 2건은 `tests/qa/test_permission_matrix.py`의 라우트×역할 매트릭스(`close_period_id` 해석기 미등록으로 중단, 선행 WO-301의 `cost_log_id`도 같음 — qa WO-316 몫). 라우트 린터 R1~R4·TC-DB-06 통과.
- `ruff check backend` All checks passed, `mypy backend/app/modules/close_period` no issues, `python -m app.db.sweep` → `orphan test_* schemas: 0`.

## 4. TC 통과표 (BE 32건 + 잠금 매트릭스)
| TC-ID | 결과 | 테스트 |
|---|---|---|
| AUTH-20-01 | PASS | FO 201, 행·감사·역할, 농장 단위, AF-20 순서 규칙 3종 |
| AUTH-20-02 | PASS | 18개 잘못된 값·추가 필드·본문 없음 400, 저장 0 |
| AUTH-20-03 | PASS | 이미 마감된 월 409 CLOSED_PERIOD + 재오픈 안내(§5-2) |
| AUTH-20-04 | PASS | 같은 키 재생(1회), 다른 본문 409 IDEMPOTENCY_CONFLICT, 키 없음 400, 4xx 미저장 후 같은 키 재전송, **새 키 재시도 409(1회·감사 1)**, 동시 새 키 4건 중 201 1건 |
| AUTH-20-05 | PASS | FM·FW·SM·AM·CO·SA 403, 타 농가·무소속·미지 농가·쿼리 불일치·무토큰, 준비 계정 403 |
| AUTH-20-08 | PASS | 24셀(작업·투입 3종·비용·수확·판매 4·정산 2·입금 3 × 등록·정정·취소) 월 마감 409 + 데이터 불변, 다른 작형도 잠김, 다음 달 정상 |
| AUTH-20-09 / 20-10 | PASS | FW 403·키 재생, 다른 키 재마감 409 |
| AUTH-21-01·02·03·07 | PASS | FO 201(SETTLED→CLOSED·이력·감사), 비 SETTLED 409, 멱등 5종·동시 1건, FM·SA 포함 6역할 403 |
| AUTH-21-06 | **부분 FAIL** | 24셀 중 21셀 통과. `work_log-create`, `sale-confirm`, `settlement-create` 3셀은 CLOSED 작형에서 409 **INVALID_STATE_TRANSITION**(상태 검사가 마감 검사보다 앞섬) — §5-1 |
| AUTH-22-01·13 | PASS(§5-4) | 기존 `GET /approvals/pending`(WO-305) 호출 |
| AUTH-22-02 | PASS | 목록·페이지·상태 값 검증·타 농가 격리·역할 403 |
| AUTH-22-03·04·05·06·07 | PASS | FO·SA 승인, 사유 검증, 멱등 5종, 요청 없음/이미 승인 409 INVALID_STATE_TRANSITION(감사 1회), 감사 전후값 |
| AUTH-22-08·09·11·12 | PASS | 요청 201, 검증, 멱등, 감사 |
| AUTH-22-10 | PASS(해석 변경, §5-3) | 케이스 문구와 명세가 충돌해 명세대로 검증 |
| AUTH-22-16·17·18 | PASS | 승인 전 쓰기 409 → 승인 후 201, 요청자 본인 403·다른 농장주 승인 200, SA 승인(사유 유무) |
| WORK-09-01 | **부분 FAIL** | 위 매트릭스와 같은 3셀(시즌) + close-status 패리티 PASS |
| WORK-09-05·06 | PASS | 마감 월 PATCH 409 + 재오픈 안내·데이터 불변, 재오픈 후 200 + 재오픈·수정 감사 |
추가: close-status 9건(FW는 배정 작형만, 재오픈 후 열림, 월 필수), 시즌 재오픈 시 작형 상태 복원, 순수 규칙 단위 테스트, 소스 가드.

**마감 잠금 전수 매트릭스 통과 목록**: 월 마감 24셀×2케이스(마감 작형·같은 농장 다른 작형) 전부 통과, 다음 달 24셀 정상 통과, 시즌 마감 24셀 중 21 통과·3 실패, 다른 작형 24셀 정상 통과. 멱등 5종은 4 엔드포인트 모두 개별 테스트(§4 표).

## 5. 설계 공백·불일치 (가정 포함 — 보수적 기본값, PENDING_DECISIONS에 올려 주세요)
1. **[정지 조건 해당·실패로 남김] CLOSED 작형에서 상태 검사가 마감 검사보다 먼저**: `work_log` 등록, `sales_confirm` 확정, `settlement` 정산 확정은 작형 상태(CLOSED)를 먼저 검사해 `INVALID_STATE_TRANSITION`을 낸다. 케이스(TC-AUTH-21-06 "모든 쓰기 409 CLOSED_PERIOD", WORK-09-01)는 CLOSED_PERIOD를 요구한다. 해당 모듈은 이 WO 경로 밖이라 고치지 않았다 → §6.
2. **이미 마감된 월 재마감의 오류 코드**: WO 작업 순서 5는 INVALID_STATE_TRANSITION, 케이스 TC-AUTH-20-03은 CLOSED_PERIOD + 재오픈 안내다. **케이스(CLOSED_PERIOD)를 따랐다**(시즌 재마감도 동일). 요청·승인의 중복은 INVALID_STATE_TRANSITION.
3. **TC-AUTH-22-10**("재오픈 요청 — 마감된 기간이면 409 CLOSED_PERIOD")은 명세("마감된 기간만 요청 가능, 대기 요청이 있으면 409")와 모순(마감된 기간이 정상 경로). 명세대로 구현: 이미 열린 기간·중복 대기 요청은 409 INVALID_STATE_TRANSITION. **qa의 케이스 정정 필요**.
4. **TC-AUTH-22-01·13**("GET /approvals/pending")는 WO-305 엔드포인트(SALES_VIEW 요구)라 "허용 역할 -/거부 역할 7종" 표기가 자기모순이다. 현재 동작(권한 보유 200, FW·CO·SA·타 농가 403)을 검증했다. 통합 목록의 `CLOSE_PERIOD_REOPEN` 소스는 없다 → 공개 함수 `close_period.pending_reopen_for_caller`만 제공(§6).
5. **시즌 마감 전제**: ADR-0010 상태표대로 **SETTLED 작형만** CLOSED로 전환(그 외 409 INVALID_STATE_TRANSITION). 시즌 **재오픈 승인 시 작형 상태를 SETTLED로 복원**(이력+감사). 그렇지 않으면 재오픈 후에도 상태 검사로 쓰기가 막힌다. ADR 보완 후보.
6. **AF-20 "이전 월 미마감이면 409"**: 케이스(첫 마감 정상)와 양립하도록 "해당 농장에 더 이른 월 마감 행이 있으면 직전 월이 활성 마감이어야 한다"로 구현. 첫 마감·앞쪽 소급 마감은 자유, 재오픈된 직전 월은 다시 마감해야 다음 달 마감 가능. 미래 월 허용, 연도 2000~2100.
7. **권한**: 월·시즌 마감 모두 시드대로 FARM_OWNER만(API 명세 본문 "월 마감 FM 가능"과 시드·TC-20-05가 다름, 시드 따름). `GET /close-periods/reopen-requests`는 명세가 "REQUEST 또는 REOPEN"이나 권한 매트릭스 가드가 라우트당 코드 1개 교집합만 지원해 **CLOSE_PERIOD_REOPEN_REQUEST(FO·FM)** 로 선언 → SYS_ADMIN은 목록을 못 본다(승인 API는 id로 가능). 라우트 린터가 "임의 1개 코드" 선언을 지원하면 SA를 추가할 것. `close-status`는 모든 쓰기 역할이 가진 읽기 코드 CROP_CYCLE_VIEW(SA 제외, FW는 배정 작형만). 준비 계정의 close-status 읽기는 허용(쓰기 4종만 차단).
8. **SYS_ADMIN 승인 경로(ADR-0109)**: 시드는 SA에 CLOSE_PERIOD_REOPEN을 주지만 코어 `SYS_ADMIN_GLOBAL_PERMISSIONS`에 없어 **농가 소속 없는 플랫폼 SA는 403**이 된다(테스트 세계의 SA는 소속 있음). 이 모듈의 게이트에 한해 `primary_role_code=SYS_ADMIN` 활성 사용자·시드 부여 시 승인만 허용(사유·요청자≠승인자·대기 요청 필수). 코어 변경 없음; 코어 집합에 올리는 방안은 메인 결정.
9. **ADR-0109 §3 "access_log"**: `access_log.action_code` CHECK(DDL 소유)에 재오픈 항목이 없어 기록하지 못했다. 대신 `audit_log`에 이벤트 `CLOSE_PERIOD_REOPEN_BY_SYS_ADMIN`/`APPROVE`(사유·요청자 id) 행을 추가로 남긴다. DDL 보강 시 access_log 이전 가능.
10. 응답에 금액 필드가 없어 FW 비노출·금액 403 케이스는 해당 없음(FW는 4종 모두 권한 403이며 본문에 금액 키 없음, 소스 가드로 금액 필드 미사용 확인). 감사 action 값: `CLOSE`, `REOPEN_REQUEST`, `REOPEN`(자유 문자열, DDL CHECK 없음).

## 6. 공유 파일 변경 요청·다음 WO 메모
- **소규모 후속 WO 요청(총괄)**: `work_log/service.py`(등록), `sales_confirm/service.py`(확정), `settlement/service.py`(정산 확정) — 작형 상태 검사보다 **`close_guard.assert_open(..., crop_cycle_id=)`를 먼저** 실행. 해결 후 위 7개 실패 케이스(시즌 매트릭스 6 + TC-21-06 1)가 통과해야 한다(수정 불필요한 테스트). 
- **approvals(WO-305 모듈)**: `sources.py`의 `_SOURCES`에 `"CLOSE_PERIOD_REOPEN": lambda conn, ctx, cid: close_period.pending_reopen_for_caller(conn, ctx, crop_cycle_id=cid)` 한 줄(WO-310이 선행이므로 import 가능).
- **qa(WO-316) World.ids 해석기**:
| 경로 파라미터/대상 | 테스트 데이터 생성 방법 |
|---|---|
| `close_period_id`(`POST /close-periods/{id}/reopen-requests`·`.../reopen`) | 농장에 `close_period` 행 `rf.insert("close_period", farm_business_id=farm, close_type="MONTHLY_CLOSE", period_year_month="2027-03", is_active=True)`. `.../reopen`은 대기 요청이 필요하므로 `reopen_requested_at=now()`, `reopen_requested_by=<FARM_MANAGER app_user_id>`를 함께 채움(없으면 409 — 권한 매트릭스는 403 vs 비403만 보므로 영향 없음). 두 POST는 `Idempotency-Key` 필수 |
| `crop_cycle_id`(`POST /crop-cycles/{id}/close-season`) | 기존 해석기의 작형이 SETTLED가 아니면 409(비403) — 권한 판정에는 문제 없음. `farm_business_id` 쿼리가 경로 농가와 같아야 함 |
| `farm_business_id`(`close-monthly`, `close-status`) | 기존 해석기. `close-status`는 `month=YYYY-MM` 필수(없으면 400 — 403 판정은 그 전에 일어남) |
| 권한 매트릭스 기대 | close-monthly·close-season=CLOSE_PERIOD_CLOSE → FO만; reopen-requests POST/GET=CLOSE_PERIOD_REOPEN_REQUEST → FO·FM; reopen=CLOSE_PERIOD_REOPEN → FO·SA; close-status=CROP_CYCLE_VIEW → FO·FM·FW·SM·AM·CO |
- **WO-326(마감 화면)**: close-status 응답 필드 위 표. 마감 오류는 409 `CLOSED_PERIOD` 메시지에 "재오픈" 안내 포함. 시즌 마감 버튼은 SETTLED 작형만 활성. 재오픈 요청 목록 응답: `close_period_id, close_type, period_year_month, crop_cycle_id, requested_by, request_reason, requested_at, closed_at`.
- **WO-308/309**: 마감 후 손익 재계산 훅 없음(이 WO는 호출 안 함).

## 7. Evidence
커밋은 웨이브 종료 시 메인 세션. 증거: `reports/junit-first-be-WO-310.xml`(최초 235건 중 실패 87·오류 145·통과 3), `reports/junit-it-close_period-only.xml`(258건 중 251 통과·7 실패), `reports/junit-it-close_period.xml`(광역 511건 중 502 통과·9 실패).

## 8. 남은 일
§6 후속 소규모 WO(work_log·sales_confirm·settlement 마감 검사 순서) 후 7건 재실행; qa 해석기 등록과 권한 매트릭스 재확인; TC-AUTH-22-10·22-01/13 케이스 정정(§5-3·4); §5의 2·5·6·7·8·9를 PENDING_DECISIONS에 등록(특히 시즌 재오픈 상태 복원, SYS_ADMIN 플랫폼 경로, access_log 코드).
