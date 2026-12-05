# RESULT-WO-311 — 횡단 권한 완결(별도 승인 권한·FIELD_WORKER 민감정보 비노출·교집합 전수·판매/정산 분리 승인)

## 1. 요약
**자기보고: PASS(qa 미검증).** 신규 통합 테스트 214건 전부 통과(0 실패·0 skip). 응용 코드 변경 0건(검증 WO). `ruff check backend tests/backend/integration/authz_xcut` 오류 0, `python -m app.db.sweep` 고아 스키마 0. 이미 구현된 모듈(cost, cost_allocation, subsidy, harvest, sales, sales_confirm, settlement, payment, profit, dashboard, close_period)에서 FIELD_WORKER에게 금액 키가 새는 곳을 찾지 못해 모듈 수정은 하지 않았다. dashboard는 읽기만 했다.

## 2. 변경 파일 (수정 가능 경로 밖 0건)
신규 `tests/backend/integration/authz_xcut/`: `conftest.py`, `xcut_fixtures.py`, `test_xcut_intersection.py`, `test_xcut_separate_approval.py`, `test_xcut_fw_sensitive.py`. 신규 보고서 `reports/junit-first-be-WO-311.xml`, `reports/junit-it-authz_xcut.xml`. 이 RESULT와 WO-311.md 진행 로그. 응용 코드·DDL·tests/qa·matrix/test_cases.csv 변경 없음. `tests/qa/test_permission_matrix.expected_allowed`와 `route_lint`는 import만(읽기).

## 3. 실행 명령과 최초 실행 결과
- 최초 실행(`reports/junit-first-be-WO-311.xml`): 213건 중 **203 통과·10 실패**. 이 WO는 검증 WO라 "모듈 없음" 실패는 없고, 10건은 모두 **테스트 작성 오류**였다(앱 결함 아님): 금액 키 판별식이 `paid_yn`·`cost_log_id(s)` 같은 불리언·id 참조를 금액으로 오판(6), 장비 사용 본문에 필수 `equipment_code_id` 누락(→ 422), 임의 기대치 45(실제 W3 보호 라우트 38), 준비 계정 프로브에서 본문 기반 농가 라우트(`POST /sales-logs` 등)에 빈 본문을 보내 400. 고친 뒤 테스트를 약화하지 않았다(판별식에서 `_id/_ids/_yn`과 가격 종류 값 `unit_price_type` 등만 명시 제외, 순수 단위 케이스로 고정).
- 최종: `cd backend; python -m pytest ../tests/backend/integration/authz_xcut -p no:cacheprovider --junitxml=../reports/junit-it-authz_xcut.xml` → **214 통과·0 실패·0 skip**.
- 검증 명령 전체(`authz_xcut` + `tests/qa/test_permission_matrix.py`): 221 통과·**2 실패**. 2건은 qa 이월분(§5-4) — `close_period_id` 해석기 미등록과 `close-monthly`가 본문 없이 400이라 outsider 403 판정 불가. 내 변경 무관(WO-309·310·312 RESULT와 같은 증상).

## 4. TC 통과표 (BE 10건, 테스트 이름에 TC-ID)
| TC-ID | 결과 | 증명 |
|---|---|---|
| AUTH-03-01 / 03-04 | PASS | 시드가 7개 승인 행위(SALES_CONFIRM, SETTLEMENT_CONFIRM, CLOSE_PERIOD_CLOSE, CLOSE_PERIOD_REOPEN, 그 요청, SALES_CANCEL, SETTLEMENT_CANCEL)에 각자의 코드·보유 역할을 줌(고정 비교). 승인 라우트가 각자 코드를 선언하고 일반 쓰기 라우트가 빌려 쓰지 않음. 7역할 × 판매확정·정산확정·월마감·시즌마감·재오픈 요청·재오픈 승인 실호출(권한 없는 역할 403 + 데이터 불변, 보유 역할 성공). 확정된 판매·정산 취소는 FARM_OWNER만(나머지 6역할 403, 상태 불변) |
| AUTH-04-01 / 04-04 | PASS | FW가 시드상 호출 가능한 모든 라우트(≥40, 실데이터 장면)를 호출해 응답(2xx·오류 모두)을 재귀 탐색: 금액 키 0. 장면이 금액을 실제로 담고 소유자는 보는 것을 같은 행으로 증명(비공허). 금액 읽기 14종(`/dashboard/metrics`·`/cost-logs`·`/sales-logs`·손익·정산·단가 등) FW 403 + 본문에 금액 키 없음. FW가 만든 인력·자재·장비 사용 응답에 금액 키 없음, 소유자 응답에는 있음. FW가 금액 필드를 보내면 3종 × 등록·정정 모두 403 `money_not_allowed`·행 불변. 판매·비용·입금·작형 목표금액 쓰기는 본문 검증 전에 403 |
| AUTH-12-01 / 12-04 | PASS | W3 보호 라우트(38) × 7역할: 시드 허용=권한 계층 통과, 나머지=표준 본문 403 PERMISSION_DENIED(본문에 금액 키 없음). 타 농가 구성원은 모든 라우트에서 거부(농가 지정·미지정·대상 객체 농가 기준). 준비 계정(FARM_STARTUP_PREP) 대표자는 판매·정산·입금·마감·비용 쓰기 라우트 19종에서 403, 같은 호출을 운영 계정 대표자가 하면 같은 이유로 막히지 않음. 정지 상태 3종(소속 REMOVED, 역할 회수, 사용자 비활성) 대표자는 전 라우트 403/401. 타 농가 대표 권한은 이 농가의 약한 역할을 올려주지 않음(합집합 아님). ASSIGNED_FIELDS(배정 없는 작형 403). 마감 월은 역할이 허용돼도 409 CLOSED_PERIOD, 권한 없는 역할은 같은 월에서 403(권한이 먼저) |
| AUTH-12-05 | PASS | SALES_MANAGER+ACCOUNT_MANAGER 겸임자가 확정 후 정산하면 403·정산 행 0, 재시도도 403, 다른 사람은 201. 겸임자 확정자 기록 = 호출자 |
| AUTH-19-01 / 19-04 | PASS | 확정자=정산자인 4개 신원(겸임자·대표자·판매담당자 단독·…) × 금액 1원·250만·1억 모두 정산 단계 403, 확정자·정산자가 다른 승인자임을 `approved_by`로 확인, 어떤 금액·역할에도 예외 없음(정산 행의 승인자가 판매 확정자와 같은 행 0건) |
| AUTH-19-05 | PASS | SM→AM, SM→FO, FO→SM, FO→AM 모두 다른 사람이 정산 201(케이스 문구 "200"은 엔드포인트가 생성이라 201; WO-306 §5). 대표자 2명(같은 역할 다른 사람)도 양방향 허용 |

## 5. 설계 공백·불일치 (가정 포함 — 메인이 PENDING_DECISIONS에 올려 주세요)
1. **손익확정 엔드포인트 없음**: FR-AUTH-03·CLAUDE.md는 "손익확정"을 별도 승인 행위로 말하지만 현재 라우트에 손익 확정 API가 없다(`profit-summary`는 PROFIT_VIEW 조회와 재계산뿐). 시드에도 전용 코드가 없다. 따라서 이 WO는 판매·정산·월마감·시즌마감(+재오픈, 취소)만 별도 코드로 증명했고 손익확정은 증명 불가 → 설계에 손익확정 API/코드가 정의되면 추가. (구현하지 않음)
2. **"정지" 계정 상태의 정의**: DDL에 정지 상태 열이 없다(`user_farm_business.status`는 INVITED/ACTIVE/REMOVED, 사용자 `is_active`, 농가 `is_active`). 보수적 해석으로 소속 REMOVED·역할 회수·사용자 비활성 3종을 "정지"로 시험했다(비활성 사용자는 토큰 단계 401, 나머지 403). 별도 정지 개념이 필요하면 결정 필요.
3. **본문 기반 농가 라우트의 준비 계정 검사 순서**: `POST /sales-logs`·`/sales-orders`·`/cost-logs`·`/cost-logs/allocations`·`/cost-logs/subsidies`는 농가를 요청 본문의 작형에서 알아내므로, 본문이 틀리면 준비 계정이어도 400이 먼저 난다(정보 노출은 없음). 유효 본문이면 403. 결함으로 보지 않았다.
4. **qa 이월(World.ids 해석기)** — 아래 §6 표. `tests/qa/test_permission_matrix.py` 2건은 해석기 등록 전까지 실패한다(기지).
5. **TC 문구**: AUTH-19-05 "200"은 정산 생성이 201(위 §4). AUTH-04-04는 "필드 제거 또는 403"이라 금액 읽기 라우트는 403, 호출 가능한 라우트는 키 제거로 둘 다 증명. 정정 요청 없음(코드에 맞춰 케이스를 고치지 않았다).
6. **보수적 판단**: `GET /approvals/pending`·`/close-periods/reopen-requests`·`/farm-businesses/{id}/close-status`는 준비 계정 읽기 허용(WO-310 RESULT 그대로)이라 준비 계정 거부 목록에서 제외했다(`PREP_NOT_BLOCKED`에 이유 기록). 판매·정산 읽기(`GET /sales-logs`, `GET /settlements/{id}`)는 거부 목록에 포함해 통과했다.
7. 전수 범위: 교집합 표는 W3 모듈 라우트(WO 대상). W1·W2 라우트의 시드 일치는 qa `test_permission_matrix`(해석기 이월 후)와 `test_w2_gate`가 맡는다. FW 응답 탐색은 W1~W3 전체(앱의 모든 FW 접근 가능 라우트).

## 6. 공유 파일 변경 요청·다음 WO 메모
- **qa(WO-316) World.ids 해석기** — 이 WO가 쓴 재현 방법(`xcut_fixtures.resources`). 모두 상태를 바꾸지 않는 프로브용 행:
| 경로 파라미터 | 테스트 데이터 생성 방법 |
|---|---|
| `sales_log_id` | 작형에 `rf.insert("sales_log", ..., approval_status="CANCELLED")`(취소 판매: confirm·settlement·cancel·PATCH가 모두 409/400이라 변경 없음) |
| `settlement_log_id` | 위 판매에 `rf.insert("settlement_log", approval_status="CANCELLED", settlement_amount=1000)` |
| `payment_log_id` | 위 정산에 `rf.insert("payment_log", paid_amount=1000, paid_at=...)` |
| `cost_log_id` | `rf.insert("cost_log", cost_category="ETC", cost_origin="DIRECT", amount=1000, recognition_basis="MANAGEMENT", incurred_date=...)` |
| `allocation_group_id` | `rf.insert("cost_log", cost_origin="ALLOCATED", allocation_basis="AREA", allocation_group_id=<uuid4>, ...)` |
| `harvest_log_id` | `rf.insert("harvest_log", ...)` + FW가 `assign_field`로 배정돼 있어야 FW 허용 프로브가 통과(ASSIGNED_FIELDS) |
| `close_period_id` | `rf.insert("close_period", farm_business_id=..., close_type="MONTHLY_CLOSE", period_year_month="2031-07", is_active=True)`. 세계의 autouse 정리가 매 테스트 뒤 농가 A 마감 행을 지우므로 사용 시점마다 존재 확인 후 재생성(`resources.with_cp`) |
| `crop_cycle_id` | IN_PROGRESS 작형(close-season은 SETTLED가 아니라 409라 변경 없음) |
- `close-monthly`/`close-status`는 본문·`month` 없이 400이라 outsider(403) 판정 전에 400: qa 매트릭스가 본문 `{"period_year_month": ...}`를 줘야 한다.
- 새 엔드포인트·권한·상태·반올림 규칙 도입 없음. 공유 파일(core·main·DDL) 변경 요청 없음.
- WO-316(qa): 이 디렉터리의 테스트는 세계 픽스처(`confirm_fixtures` 외)를 재사용하므로 해당 파일 변경 시 영향권.

## 7. Evidence
커밋은 웨이브 종료 시 메인 세션. 증거: `reports/junit-first-be-WO-311.xml`(최초 213건 중 203 통과·10 실패, 전부 테스트 작성 오류), `reports/junit-it-authz_xcut.xml`(214 통과·0 실패·0 skip).

## 8. 남은 일
qa 독립 검증과 World.ids 해석기 등록(§6); 손익확정 API/코드 정의 시 분리 승인·별도 코드 케이스 추가(§5-1); "정지" 상태 정의 확인(§5-2); Extended 승인 라우트(품질 등급 변경·재고 승인)가 등록되면 교집합 표의 W3 모듈 목록과 준비 계정 목록에 추가.
