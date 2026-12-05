# RESULT-WO-410 — 외부데이터 출처·라이선스 표시(수동 입력 전제)

## ① 요약
**조건부 PASS (자기보고, qa 미검증).** BE 케이스 10건(FR-DATASRC-01·02) 전부 통과·skip 0. 단 `tests/qa/test_permission_matrix.py` 2건은 새 라우트 `GET /data-sources/{source_id}`의 `World.ids` 해석기가 없어 실패한다(아래 ⑥ — `tests/qa/`는 qa 소유라 백엔드가 수정하지 않는다, WO-416 등록 전까지 예상된 실패). 수동 입력 전제: 외부 자동 수집 코드 없음.

## ② 변경 파일 (수정 가능 경로 밖 0건)
- 신규 `backend/app/modules/data_source_ext/{__init__,service,router}.py` — `GET /data-sources/{source_id}`(DATA_SOURCE_VIEW), `PATCH /data-sources/{source_id}`(DATA_SOURCE_MANAGE), 공개 함수.
- 수정(공유 파일 예외) `backend/app/modules/data_source/router.py` — POST 강화: `usage_scope`·`checked_at`·`restriction_note` 필수, `source_url`은 http(s) URL(host 필수, 공백 불가). W1 라우트·GET 목록은 그대로.
- 신규 `tests/backend/integration/data_source_ext/{conftest,dsx_tcmark,test_data_source_ext_api}.py`.
- `tests/backend/integration/data_source/` 변경 **0건**(W1 테스트 본문이 이미 7필드를 모두 보내 필드 보강 불필요).
- `docs/orchestration/wo/WO-410.md` 진행 로그, 본 결과서, `reports/junit-first-WO-410.xml`, `reports/junit-it-data_source_ext.xml`.

## ③ 실행·최초 실행
- 최초 실행(구현 전): `reports/junit-first-WO-410.xml` — 101건 중 **79 실패**·22 통과(W1 POST·거부 경로가 우연히 만족하는 건)·skip 0. (실패 사유: PATCH·GET{id} 404/405, `data_source_ext` import 오류, POST 필수 강화 없음.)
- 구현 후: `python -m pytest tests/backend/integration/data_source_ext tests/backend/integration/data_source` → **135 통과**(ext 102 + W1 33), 실패 0, skip 0. JUnit `reports/junit-it-data_source_ext.xml`.
- `ruff check backend tests/backend/integration/data_source_ext` 0, `mypy app/modules/data_source_ext app/modules/data_source` 0, `python -m app.db.sweep` 고아 스키마 0(`--drop` 미사용).
- qa 가드: `test_route_lint`·`test_ci_tools` 통과, `test_permission_matrix` 11건 중 9 통과 + 2 실패(⑥).

## ④ TC 통과표
| TC | 결과 | 검증 내용 |
|---|---|---|
| DATASRC-01-01 | PASS | FO·SA PATCH 200, 4필드+review_status 반영, 나머지 열 불변 |
| DATASRC-01-02 | PASS | 빈 문자열·null·잘못된 날짜·4값 외 review_status·허용 안 된 필드 400+field_errors, 데이터·audit 불변 |
| DATASRC-01-03 | PASS | reason 없음/공백 400, 있으면 audit 1건(행위자 역할·사유·before/after) |
| DATASRC-01-04 | PASS | FO·SA POST 201, 기본 PENDING_REVIEW, audit CREATE |
| DATASRC-01-05 | PASS | 7필수 필드 제거·빈값·null, URL 형식 위반, 날짜·상태 위반 400, 행 수 불변 |
| DATASRC-01-06 | PASS | FM·FW·SM·AM·CO·타농가 FW·무소속 FO PATCH 403 |
| DATASRC-01-09 | PASS | POST→PATCH 재확인(4값 순환), 4값 외 400, 사유 필수, audit 4건, `assert_selectable`이 PROHIBITED 거부 |
| DATASRC-02-01 | PASS | FO·SA 목록·단건 200 |
| DATASRC-02-02 | PASS(시드 기준) | FW·타농가 FW·무소속 403 (⑤-1 참조) |
| DATASRC-02-06 | PASS | 6개 VIEW 역할×4 상태에서 출처명·라이선스·검토상태 조회, `source_badge`·`source_object` 형태 |
추가(케이스 외): 낙관적 잠금(`expected_updated_at` 불일치 409 CONCURRENT_UPDATE), 없는/형식 오류 id 404, 비로그인 401, 변경 항목 없음 400.

## ⑤ 설계 공백·불일치(가정 포함)
1. **DATASRC-02-02 거부 역할(FM·SM·AM·CO) vs 시드**: 케이스는 GET `/data-sources`를 FO·SA만 허용하고 FM·SM·AM·CO를 거부하지만, DDL 18 시드는 DATA_SOURCE_VIEW를 FO·FM·SM·AM·CO·SA에 부여하고 DATASRC-02-06은 "일반 사용자도 조회 가능"이다(명세 §7 '조회는 VIEW'). W1(MASTER-03-01/04)과 같이 **시드를 따랐다**: FW·타농가 FW·무소속은 403, FM·SM·AM·CO는 200. 케이스 정정은 qa(WO-416). FIELD_WORKER 조회는 시드에 없어 403 — WO 본문 "FW 노출"은 `source_badge` 함수(다른 기록 응답에 붙는 경우)에 한해 해석.
2. **PATCH 필수 필드 제거(DATASRC-01-02 ①)**: 케이스는 4필드를 하나씩 제거하면 400이라 하나, WO 공통 규칙은 PATCH 부분 수정(생략=변경 없음)이다. WO 규칙을 따랐다: 생략=변경 없음, 명시적 null·빈 문자열 400, 변경 항목이 하나도 없으면 400. 케이스 정정은 qa.
3. **POST 본문 예의 `source_url: '테스트'`(01-04·01-05)**: WO가 요구한 URL 형식 검증과 충돌하는 예시 값(플레이스홀더로 해석). 테스트는 유효 URL 사용. http(s) 이외·host 없음·공백 포함은 400(가정).
4. **낙관적 잠금**: 금전·승인 API가 아니라(ADR-0059) `expected_updated_at`을 **선택**으로 두었다(보내면 검사, 생략 시 행 잠금만). 필수로 하면 케이스 본문(필드 미포함)이 모두 400이 된다.
5. **`assert_selectable`**: 없는/형식 오류 id는 404 NOT_FOUND(케이스에 정의 없음, 가정). PROHIBITED는 400 VALIDATION_FAILED, `field_errors[field]`(기본 `price_source_id`, `field=` 인자로 변경 가능).
6. **마감 판정**: 레지스트리는 농가·기간 귀속이 없는 전역 마스터라 `close_guard`를 적용하지 않음.
7. **페이지네이션(QA-D-049)**: W1 `GET /data-sources`(전체 목록, `{items}`)는 W1 케이스·기존 테스트와 호환을 위해 유지. 단건 GET은 해당 없음. 필요하면 후속.
8. 스펙·케이스 외 변경 없음: 새 테이블·열·권한 코드·상태 값 도입 없음, 외부 자동 수집 없음.

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- **공개 함수(`data_source_ext.__all__`)**: `source_badge(conn, source_id) -> dict|None`(source_id·source_org·source_name·license_type·review_status·usage_scope·restriction_note), `source_object(conn, source_id) -> dict|None`(`{source_id, source_name, license_type, review_status}` 4키 고정 — `market_risk_log` 응답의 `source`에 그대로 사용), `assert_selectable(conn, source_id, field="price_source_id")`. WO-411은 이 3개만 import.
- **World.ids 해석기 목록(WO-416 등록)**:

| 경로 파라미터 | 데이터 생성 방법 |
|---|---|
| `source_id` | `POST /data-sources`(SYS_ADMIN, 7필수 필드 포함 본문)로 만든 행의 `source_id`. 정리는 `data_source_registry`와 `audit_log(entity_id)` 삭제 |
- 이 해석기가 등록되기 전까지 `tests/qa/test_permission_matrix.py`의 `test_every_guarded_route_allows_exactly_the_seeded_roles`·`test_farm_outsider_is_refused_on_every_guarded_route`는 위 라우트에서 실패한다(WO-404·405도 새 경로 파라미터로 같은 현상 예상).
- 케이스 정정 요청(qa): DATASRC-02-02 거부 역할(⑤-1), DATASRC-01-02 필수 제거(⑤-2), 01-04·01-05 `source_url` 예시(⑤-3). 추가 케이스 제안: `NEW-DATASRC-LOCK-01`(PATCH expected_updated_at 409), `NEW-DATASRC-ID-01`(없는/형식 오류 id 404), `NEW-DATASRC-SEL-01`(assert_selectable 4상태·404).
- W1 `POST` 필수 강화로 클라이언트가 3필드를 빠뜨리면 400: 프런트 `DataSourcePage`(WO-427)가 확인일·허용 범위·제한사항을 필수 입력으로 해야 한다.

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션. 산출물: `reports/junit-first-WO-410.xml`, `reports/junit-it-data_source_ext.xml`.

## ⑧ 남은 일
qa(WO-416): World.ids `source_id` 등록·케이스 정정·matrix 상태 갱신. WO-411: 공개 함수 사용 연결.
