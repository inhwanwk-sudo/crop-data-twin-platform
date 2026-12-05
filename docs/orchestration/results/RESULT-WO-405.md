# RESULT-WO-405 — 품질검사·등급 체계·상품화율/불량률·분류 코드

## ① 요약·판정
**PASS(자기보고, qa 미검증).** 대상 BE 케이스 30건 전부 통과(skip 0). `tests/backend/integration/quality` 227 통과·0 실패·0 오류·0 skip(`reports/junit-it-quality.xml`). `ruff check backend` 0, `mypy app`(244 파일) 0, `python -m app.db.sweep` 고아 스키마 0(`--drop` 미사용). 변이 점검 2종(반올림 규칙 변경, 대기 요청·등급 422 검사 제거)이 각각 테스트에 의해 검출됨.
라우트 린터(`tests/qa/test_route_lint.py`)는 통과. `tests/qa/test_permission_matrix.py` 2건은 **이 WO와 무관한 병렬 WO-410의 `GET /data-sources/{source_id}` 경로 파라미터 해석기 없음**으로 실패 중(⑥ 참조). 내 경로의 해석기도 같은 방식으로 WO-416에서 등록해야 한다.

## ② 변경 파일 (수정 가능 경로 밖 0건)
- `backend/app/modules/quality/__init__.py`·`rules.py`·`schemas.py`·`service.py`·`gates.py`·`router.py` (신규)
- `tests/backend/integration/quality/` — `conftest.py`·`qual_tcmark.py`·`test_quality_create.py`·`test_quality_patch_cancel.py`·`test_quality_read_rates.py`·`test_quality_rules.py`·`test_quality_codes.py` (신규; UT 케이스 03-03·03-06도 이 폴더, W3 관례)
- `docs/orchestration/wo/WO-405.md`(진행 로그만), 이 결과서, `reports/junit-first-WO-405.xml`·`reports/junit-it-quality.xml`
- 팩토리 신규 파일 없음(기존 `RowFactory`·`create_user`·`add_membership` 재사용). `database/ddl/**`·Core 모듈·`tests/qa/` 변경 없음.

## ③ 실행 명령과 최초 실행 결과
| 구분 | 명령 | 결과 |
|---|---|---|
| 선실패(구현 전 최초) | `python -m pytest tests/backend/integration/quality -p no:cacheprovider --tb=short --junitxml=reports/junit-first-WO-405.xml` | 227건: **실패 143·오류 40·skip 0·통과 44**. 실패 사유는 `app.modules.quality` 부재(ModuleNotFound)와 라우트 부재(404). 통과 44건은 이미 있는 Core `/code-details`로 충족되는 QUAL-05/06 케이스(재사용 요구사항이라 정상). 오류 40은 `POST /quality-tests` 부재로 데이터 준비 픽스처가 깨진 것. |
| 참고 | 같은 명령의 그 이전 시도 | 내 테스트의 매개변수 이름 `rows`가 픽스처와 충돌해 52 오류가 났고, 이름만 `data`로 고친 뒤(단언 변경 없음) 위 최초 JUnit을 저장했다. |
| 구현 후 | `python -m pytest tests/backend/integration/quality -p no:cacheprovider --junitxml=reports/junit-it-quality.xml` | 227 통과·0 실패·0 skip(첫 실행에 전부 통과) |
| 정적 검사 | `ruff check backend`, `mypy app`, `ruff check tests/backend/integration/quality` | 모두 0 |
| QA 린터 | `pytest tests/qa/test_route_lint.py tests/qa/test_ci_tools.py` | 20 통과 |
| 정리 | `python -m app.db.sweep` | orphan test_* schemas: 0 |
JUnit에 접속 문자열·비밀번호 없음(`--tb=short`, `password` 검색 0).

## ④ TC 통과표 (30/30)
| TC-ID | 결과 | 검증 테스트(파일) |
|---|---|---|
| QUAL-01-01·02-01 | 통과 | test_quality_create `test_create_by_permitted_roles`(FO·FM) |
| QUAL-01-02·02-02 | 통과 | `test_missing_required_field_is_400`, `test_format_and_range_violations_are_400`, `test_rate_bounds_are_closed_range` |
| QUAL-01-03 | 통과 | test_quality_patch_cancel `test_cancel_by_permitted_roles`, `test_cancel_with_pending_grade_change_is_409` |
| QUAL-01-04 | 통과 | `test_cancel_reason_violations_are_400` |
| QUAL-01-05 | 통과 | `test_second_cancel_is_409_invalid_state_transition` |
| QUAL-01-06 | 통과 | `test_cancel_audit_row_has_actor_role_reason_before_after` |
| QUAL-01-07·02-03 | 통과 | `test_roles_without_quality_create_are_403`(FW·SM·AM·CO·SA), `test_other_farm_or_no_membership_is_403` |
| QUAL-01-10 | 통과 | `test_accept_register_linked_to_harvest_with_grade_and_whole_grain`, `test_accept_without_harvest_is_400` |
| QUAL-02-06 | 통과 | `test_both_grade_systems_register_and_read_back`, `test_grade_of_the_other_system_is_400` |
| QUAL-03-01·03-07 | 통과 | test_quality_read_rates `test_quality_rates_use_harvest_log_raw_denominator`, `..._cancelled_harvest_and_cancelled_test_are_excluded`, `..._without_harvest_are_null_with_reason` |
| QUAL-03-02 | 통과 | `test_quality_rates_roles_without_view_are_403`, `..._other_farm_unknown_cycle_and_malformed` (⑤-2 참조) |
| QUAL-03-03·03-06 (UT) | 통과 | test_quality_rules (경계·0·취소 제외·반올림, 5000/3800/200 = 76.0/4.0) |
| QUAL-05-01~05, 06-01~05 | 통과 | test_quality_codes (QUALITY_GRADE_SYSTEM에 Core 코드 API 재사용; FO·SA 허용, FM·FW·SM·AM·CO·무소속 403) |
| QUAL-05-08 | 통과 | `test_two_systems_and_their_details_are_managed_and_listed` |
| QUAL-06-08 | 통과 | `test_official_system_has_exactly_the_four_grades` |
| QUAL-06-09 | 통과 | `test_unverified_criteria_are_draft_and_not_a_confirmed_value` (⑤-5) |

추가 테스트(케이스 없음): 수확 작형 불일치 422, 다른 농가·없는 수확 400, 취소 수확 409, **마감 월·시즌 409(다른 검증·상태 전이보다 먼저, ADR-0178 §1)**, PATCH 측정값만·등급 필드 422(이력 행 0건 확인)·null 처리·무변경 400·낙관적 잠금(보낸 경우)·취소 행 409, 목록 페이지네이션(limit 501 거부)·취소 제외/포함, 공개 함수 3종.

## ⑤ 설계 공백·불일치(가정 포함) — 새 결정 필요 시 PENDING_DECISIONS 후보
1. **[설계 공백, 부분 정지] `inspection_org`·`certificate_no`**: API 명세 Extended v1.10 §0.0.7 C와 WO 본문이 `POST /quality-tests` 선택 필드로 두지만 `quality_test`에 해당 열이 DDL 001~028 어디에도 없고(grep 0건), 근거로 적힌 ADR-0105 본문도 판매단가 영향만 다룬다. 새 열 추가 금지라 **저장하지 않고 400(`extra` 필드 거부)으로 처리**하고 테스트로 고정했다(조용히 버리면 입력 손실). 필요하면 DDL 초안(2열)과 ADR 보강을 메인이 발행해야 하고, 그 뒤 스키마 2줄·테스트 2건 변경으로 끝난다.
2. **[케이스 불일치] TC-FR-QUAL-03-02**: 허용 역할 '-'·거부 역할 'FO, FM, FW, SM, AM, CO, SA'(Permission 칸 비어 있음, 생성 결함으로 보임)이라 03-01(권한 보유 역할 정상)과 모순이다. 명세(QUALITY_VIEW)와 DDL 18 시드를 따라 **허용 FO·FM·SM·CO, 거부 FW·AM·SA·타 농가·무소속 403**으로 구현·검증했다. 케이스 정정(qa)을 요청한다. 같은 이유로 SM·CO는 `QUALITY_VIEW`만 있어 등록·정정·취소는 403이다(QUAL-01-07의 거부 역할 SM·CO와 일치).
3. **[케이스 표기] `crop_cycle_id: '<uuid>'`**: 작형 ID는 ADR-0159의 합성 문자열이다. UUID로 보내면 400(형식)이다.
4. **KPI 반올림(가정)**: 명세에 규칙이 없어 W3 `profit_rate_pct`와 같은 **소수 1자리 반올림(ROUND_HALF_UP)**. 판정은 `rules.q1`(한 곳). 분자(상품량·비상품량)가 비어 있는 수확은 0으로 합산하고 분모(원물)는 그대로 둔 뒤 `marketable_missing_count`·`non_marketable_missing_count`로 알린다. 분모 0 또는 유효 수확 0건은 비율 null + `null_reason: NO_HARVEST`. `sample_rates`(검사 표본 평균, 입력된 값만)는 `is_reference_only: true`로 분리하고 KPI에 섞지 않는다(`basis: HARVEST_LOG_RAW`).
5. **QUAL-06-09 해석(가정)**: '확정 전까지 판정 기준으로 쓰이지 않음'을 (a) 시드 등급 4종이 `DRAFT`로 조회되고, (b) 품질검사 응답의 `official_grade`/`buyer_grade`에 `review_status`와 `is_confirmed`(= `APPROVED`일 때만 true)를 함께 내려 화면이 '확인 필요(DRAFT)'로 표시할 수 있게 하며, (c) 서버가 측정값으로 등급을 자동 판정하지 않는다(완전미율 100%여도 등급 null)로 구현했다. DRAFT 등급도 등록에는 쓸 수 있다(시드 4종이 모두 DRAFT라 막으면 등록 불가). 사용 중지·DEPRECATED 등급은 400.
6. **등급 코드 검증(가정)**: 등급은 `QUALITY_GRADE_SYSTEM`에서 부모가 `OFFICIAL`(공식) 또는 `BUYER`(거래처) 상세코드인 활성 코드여야 하며 반대 체계 코드·체계 자체·다른 범주 코드는 400(QUAL-02-06 기대).
7. **마감 판정 기준일**: `test_date`(PPM 보충 2). 생성은 `test_date`, 정정은 기존 `test_date`와(바꾸는 경우) 새 `test_date`, 취소는 기존 `test_date`로 `close_guard.assert_open`(작형 시즌 마감 포함)을 다른 검증보다 먼저 호출.
8. **수확 연결 오류 코드(가정)**: 없는 수확·다른 농가 수확 = 400 `harvest_log_id`(농가 간 존재 힌트 없음), 같은 농가의 다른 작형 수확 = 422(명세), 취소된 수확 = 409 `INVALID_STATE_TRANSITION`. 다른 농가·없는 작형·무소속은 403.
9. **PATCH**: 명세대로 측정값(`test_date`·수분·불량·상품·완전미)만, `reason` 필수·`audit_log` before/after. 등급 필드가 오면 422이며 `quality_test_history`는 쓰지 않는다. 금전·승인 엔드포인트(§0.5.3)가 아니라 `expected_updated_at`은 선택(보내면 비교, 불일치 409 `CONCURRENT_UPDATE`). 수확에 연결된 값을 바꾸는 필드(`harvest_log_id`·`crop_cycle_id`·`graded_by`)는 400.
10. **취소와 대기 중 등급 변경 요청**: 명세대로 `quality_test_history.approval_status='PENDING'`이 있으면 409 `CONFLICT`. WO-406 공개 함수가 아직 없어 읽기 전용 단일 쿼리로 확인한다(WO 지시). WO-406이 공개 함수를 만들면 호출로 바꾸는 것을 권고.
11. **응답 추가 필드(명세 외, 읽기 편의)**: `official_grade`·`buyer_grade`(detail_code·detail_name·review_status·is_confirmed). 목록에 `include_cancelled`(기본 false) 쿼리, 페이지네이션 `limit`(기본 100·최대 500)·`offset`·`total`(W3 관례, QA-D-049).
12. **FIELD_WORKER**: `QUALITY_CREATE`·`QUALITY_VIEW` 시드가 없어 FW는 전 엔드포인트 403이다(응답 비노출·금액 전송 403 케이스는 해당 없음 — 이 모듈에 금액 필드가 없다). 준비 계정(FARM_STARTUP_PREP) 차단은 이 엔드포인트들이 §0.5.3 목록 밖이라 적용하지 않았다(승인 엔드포인트는 WO-406).
13. **오프라인**: 품질검사는 `sync` 대상이 아니다(WO 보충 6은 생육·병해충·재해·폐기만 지정, 이 모듈에 sync 경로 없음).

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- 공유 파일 변경 요청 없음(Core·`main.py` 미수정, 라우터는 자동 등록).
- **World.ids 해석기 목록(WO-416이 등록)**

| 경로 파라미터 | 사용 라우트 | 테스트 데이터 생성 방법 |
|---|---|---|
| `quality_test_id` | `GET/PATCH /quality-tests/{id}`, `POST /quality-tests/{id}/cancel` | 같은 농가 작형에 `harvest_log`(raw_harvest_qty>0, moisture_percent, marketable_qty·non_marketable_qty 선택)를 만든 뒤 `RowFactory.insert("quality_test", harvest_log_id=…, crop_cycle_id=…, test_date=…, moisture_percent=…)` 한 행 (또는 FO로 `POST /quality-tests`). PATCH 매트릭스 호출은 본문에 `reason` 필요 |
| `crop_cycle_id` | `GET /crop-cycles/{id}/quality-rates` | 기존 해석기 그대로(`QUALITY_VIEW`: FO·FM·SM·CO) |
- 매트릭스 허용 역할: `QUALITY_CREATE` FO·FM, `QUALITY_VIEW` FO·FM·SM·CO(시드). SA·무소속은 거부.
- **다음 WO(406 등급 변경, 401 growth-summary)**: 공개 함수 `get_quality_test(conn, id)`, `quality_rates_of_cycle(conn, crop_cycle_id)`, `quality_summary_of_cycle(conn, crop_cycle_id)`(`{test_count, latest}`; 취소 제외, `latest`=가장 늦은 `test_date`). 등급 열과 `quality_test_history`의 쓰기는 WO-406만 한다. WO-406의 승인 테스트는 이 WO의 `conftest.py`를 가져다 쓰지 말고(폴더가 다름) 자기 폴더에 두어야 한다.
- **케이스 추가 제안(catalog는 qa)**: ① `PATCH /quality-tests/{id}`(FR-QUAL-01·AUTH-25)의 정정 케이스(측정값만·등급 422·reason·audit·마감) — 현재 케이스 30건에 PATCH 행이 없다. ② 수확 작형 불일치 422, 취소 수확 409. ③ 마감 월 409(CLOSED_PERIOD). ④ GET 목록·상세 권한. 위 추가 테스트가 이미 있으므로 ID만 부여하면 된다.
- 병렬 WO-410의 `source_id` 미해석으로 `test_permission_matrix` 2건이 현재 실패한다(이 WO 책임 아님, WO-416에서 해결).

## ⑦ Evidence
`reports/junit-first-WO-405.xml`(선실패), `reports/junit-it-quality.xml`(최종 227 통과). 커밋은 웨이브 종료 시 메인 세션.

## ⑧ 남은 일
- ⑤-1 `inspection_org`·`certificate_no` 열 결정(DDL 초안·ADR) 후 2필드 수용.
- ⑤-2 TC-FR-QUAL-03-02 케이스 정정(qa).
- WO-416: World.ids 해석기 등록, 케이스 추가 제안 반영, WO-406 이후 대기 요청 조회를 공개 함수 호출로 교체.
