# RESULT-WO-309 — 상향 집계·역할별 대시보드

## 1. 요약
**자기보고: 조건부 PASS(qa 미검증).** `backend/app/modules/dashboard/` 신규. `GET /dashboard/metrics`(PROFIT_VIEW, `farm_business_id` 필수, `scope=field|crop|farm_business`, `period=<재배연도>`, `basis|profit_basis`)와 공개 서비스 2종(`build_metrics`, `worker_dashboard`). 신규 테스트 75건(단위 순수 규칙 포함) 전부 통과(0 실패·0 skip), 손익 테스트 95건 포함 170건 통과. `ruff check backend` 0, `mypy backend/app/modules/dashboard` 0. 조건: ① FIELD_WORKER 대시보드 응답은 라우트로 도달 불가(5-1), ② `tests/qa/test_permission_matrix.py` 2건은 WO-310(`close_period_id` 해석기·`close-monthly`) 때문에 실패해 대시보드 라우트까지 도달하지 못함(내 변경 무관).

## 2. 변경 파일 (수정 가능 경로 밖 0건)
- 신규 `backend/app/modules/dashboard/`: `__init__.py`, `rules.py`(순수 규칙), `repo.py`(읽기 전용 조회), `service.py`, `router.py`
- 신규 `tests/backend/integration/dashboard/`: `conftest.py`, `dashboard_fixtures.py`, `test_dashboard_metrics.py`, `test_dashboard_rules_unit.py`(DB 없는 단위 테스트도 허용 경로 안에 둠)
- 신규 보고서 `reports/junit-first-be-WO-309.xml`, `reports/junit-it-dashboard.xml`

## 3. 실행 결과
- **최초 실행(구현 전)**: `reports/junit-first-be-WO-309.xml` = 75건 중 74 실패, 1 통과(읽기 전용 확인 케이스: 없는 라우트에 POST가 404). 모듈·라우트 없음이 원인.
- 구현 후: `python -m pytest tests/backend/integration/dashboard tests/backend/integration/profit -p no:cacheprovider --junitxml=reports/junit-it-dashboard.xml` = 170 통과 / 0 실패 / 0 skip.
- `tests/qa` 포함 실행: 239 통과, 2 실패(`test_every_guarded_route_allows_exactly_the_seeded_roles`: `POST /close-periods/{close_period_id}/reopen-requests` 해석기 미등록, `test_farm_outsider_is_refused_on_every_guarded_route`: `close-monthly`가 400). 둘 다 WO-310 소관.
- `python -m app.db.sweep`: 남은 `test_*` 3개(`test_70802fbd`, `test_73dfc223`, `test_95e06603`)는 병렬 WO의 활성 스키마다. 내 스키마가 아님을 확인했다(내 테스트는 `season_year` 2200 이상 행을 만드는데 세 스키마의 `crop_cycle`은 모두 `season_year`=1). 나는 어느 것도 지우지 않았다.

## 4. TC 통과표
BE 8건 전부 통과(테스트 이름에 TC-ID): 03-01·05-01(역할 4 × scope 3), 03-02·05-02(FW·CO·SA·타 농가·무소속·없는 농가·농가 누락·잘못된 쿼리·읽기 전용), 03-03(UT: 경계값·0·반올림 half up·취소 제외·부분확정·그룹핑·쿼리 파싱), 03-06(필지=소속 작형 합, 작물, 농장 전체, 취소 작형·취소 비용 제외, 정산·수금·미수금, 두 기준, 노무 이중 집계 없음, 보조금 3유형), 03-07(타 농가 미합산, 다른 재배연도 미합산, 빈 데이터), 05-05(역할별 응답 키 스냅샷 4역할, 대표의 승인 대기, 관리자 금액 키 재귀 단언, FW 금액 키 0).

## 5. 설계 공백·불일치(가정)
1. **FIELD_WORKER 케이스 충돌(qa 정정 필요)**: 03-02·05-02는 FW를 403으로, 05-05는 "FW 응답에서 판매단가·입금액·손익 필드가 아예 없음"으로 정의한다. Permission 시드는 PROFIT_VIEW를 FO·FM·SM·AM에만 주고(FW는 "금액 비노출이라 코드 미부여"), API 명세도 같은 엔드포인트를 PROFIT_VIEW로 둔다. 같은 호출이 403이면서 200일 수 없다. **보수적 기본값**: 라우트는 FW·CO·SA를 403(권한 교집합 준수, 오류 본문에 금액 키 없음)으로 하고, "FW는 배정된 작형의 작업 지표만"은 라우트가 없는 공개 서비스 `worker_dashboard(conn, ctx, farm, year)`로 구현·테스트했다(배정 작형·본인 계획·본인 일지 수, 금액 키 재귀 0, 계획 필드는 허용 목록). FW 홈 API가 필요하면 별도 권한 코드(예: 작업 대시보드 조회)나 별도 엔드포인트가 설계에서 정해져야 한다. 메인 세션이 PENDING_DECISIONS에 올릴 것.
2. **역할별 위젯 정의가 명세에 없음**(보수적 기본값): FO = 손익·정산·미수금·작업·승인 대기 전부, FM = 비용 + 작업(계획 수·완료·지연·오늘 할 일·일지 수), SM·AM = 손익·정산·미수금(작업·승인 없음), 복수 역할이면 위젯 합집합(각 위젯은 해당 역할이 독립적으로 가진 권한). FM에 손익·판매 키를 뺀 것은 05-05 기대값("관리자는 작업·비용 중심")을 따른 것이다. 응답 키는 `role_view`, `views`, `totals`, `groups[]`, `operations`(FO·FM), `approvals`(FO), `extended.loss_factors`(손익 위젯, 항상 `[]`).
3. **상향 집계 단위**: `period` = 재배연도(`crop_cycle.season_year`), 기본값 = 서울 기준 올해. 그룹은 필지(`field_id`)·작물(`crop_id`)·농장 1건. 비율은 그룹 합계로 계산(평균 아님), 매출 0이면 null. 그룹이 한 작형이라도 미정산이면 `PARTIALLY_CONFIRMED`("예상손익(부분확정)")로 표시(FR-PROFIT-07).
4. **손익 수치는 `profit.list_profit_summaries`만 사용**(직접 SQL 재계산 없음). 조회 시 `profit_summary`를 upsert하므로 GET이 파생 행을 쓴다(WO-308과 동일, 업무 상태 불변). 기준 기본값은 MANAGEMENT.
5. **지연 계획** = DELAYED 또는 계획일이 지난 PLANNED(배치가 나중에 DELAYED로 바꿈, ADR-0052). 열린 계획 = PLANNED·DELAYED·IN_PROGRESS. 취소 계획·취소 일지·CANCELLED 작형은 모든 수치에서 제외.
6. 승인 대기: 판매 `PENDING` 건수와 정산 대기(확정 판매 중 정산 없음) 건수를 해당 연도 작형 안에서만 센다. 금액은 싣지 않는다.
7. 대시보드는 쓰기 엔드포인트가 아니므로 Idempotency-Key·준비 계정 차단을 적용하지 않았다(WO-308과 같은 판단).
8. 라우트 린터·`tests/qa` 라우트 규칙은 통과(239). 권한 매트릭스는 5절 상단 이유로 이 라우트까지 도달하지 못해 **미확인**.

## 6. 공유 파일 변경 요청·다음 WO 메모
- **crop_cycle 공개 목록 함수 요청**: 현재 `crop_cycle.__all__`에는 농가·연도별 작형 목록이 없어 `dashboard/repo.py`가 `crop_cycle`·`field`·`crop_master`·`work_log`를 읽기 전용 SQL로 조회한다(금전 테이블은 읽지 않음, 소스 가드 테스트로 고정). 소규모 후속으로 `list_cycles_of_farm(conn, farm, year)` 공개 후 repo 대체 권장.
- **World.ids 해석기 목록**: 새 경로 파라미터 없음(`/dashboard/metrics`). 권한 매트릭스용 요청 조건: `farm_business_id` 쿼리 필수, PROFIT_VIEW 허용 = FO·FM·SM·AM, 거부 = FW·CO·SA·타 농가·무소속. 테스트 데이터 생성: `tests/backend/integration/dashboard/dashboard_fixtures.py::build_scene`(재배연도별 작형 4개 + 타 농가 1개; 작형의 필지·작물·연도는 UPDATE가 막혀(식별 속성 불변 트리거) 생성 시 지정).
- 03-02·05-02의 거부 역할 문구에 SYS_ADMIN이 없는 것은 케이스 그대로이며 SA도 403(Permission 시드 기준).
- WO-311은 공개 함수 `dashboard.build_metrics`·`worker_dashboard`만 import.

## 7. Evidence
커밋은 웨이브 종료 시 메인 세션.

## 8. 남은 일
qa 독립 검증(WO-316), FW 대시보드 경로·권한 설계 결정(5-1), `crop_cycle` 목록 공개 함수, 권한 매트릭스를 WO-310 해석기 등록 후 재실행해 대시보드 라우트 확인, 프런트(WO-325)가 사용할 응답 키는 5-2 참조.

## 9. 추가 지시: `GET /dashboard/worker` (총괄, 2026-11-29)
- 신규 `GET /dashboard/worker?farm_business_id=&period=`: 권한 WORK_LOG_VIEW(`farm_required`), FIELD_WORKER·작업 권한 보유자 허용. 데이터 범위 교집합: FW는 현재 배정된 작형만(ASSIGNED_FIELDS), FO·FM은 농가 전체 작형 중 **본인 담당 계획·본인 일지**만(담당 계획이 없으면 빈 목록). 타 농가·무소속은 403, 농가 누락·형식 오류 400, 잘못된 `period` 400 INVALID_QUERY. 응답에 금액·단가·손익 키 자체가 없고(계획 필드 허용 목록, 재귀 단언) 금액 쿼리를 보내도 무시. 쓰기 메서드 없음.
- 테스트 우선: `reports/junit-first-be-WO-309-worker.xml` = 4건 전부 실패(라우트 없음) → 구현 후 `test_dashboard_worker.py` 4건 통과. 대시보드 전체 79 통과/0 실패/0 skip, ruff·mypy 0. 권한 매트릭스 2건 실패는 WO-310 해석기 문제로 동일(미확인 상태 유지). 새 경로 파라미터 없음.
- 5-1의 "라우트 없음" 서술은 이 절로 대체된다. `/dashboard/metrics`는 현행(FW 403) 유지.

| 케이스 | 충족하는 엔드포인트 | 비고 |
|---|---|---|
| 03-01·05-01 (HAPPY, FO·FM·SM·AM) | `/dashboard/metrics` | |
| 03-02·05-02 (PERM, FW·CO·SA 403, 타 농가 403) | `/dashboard/metrics` | `/dashboard/worker`는 타 농가·무소속 403만 같은 방식으로 충족 |
| 03-03 (UT) | 순수 규칙(`rules.py`) | |
| 03-06·03-07 (집계·범위) | `/dashboard/metrics` | |
| 05-05 FO·FM 차별화 | `/dashboard/metrics` | 키 스냅샷 |
| 05-05 FIELD_WORKER 응답에 금액 키 없음 | `/dashboard/worker` | metrics는 FW 403이라 충돌 → qa 정정 필요(FW 호출 대상을 `/dashboard/worker`로) |

- 후속 기록: `crop_cycle` 공개 목록 함수 부재는 현행 읽기 전용 SQL(`dashboard/repo.py`)+소스 가드로 유지(후속 소규모 WO).
