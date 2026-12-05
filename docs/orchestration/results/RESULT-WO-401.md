# RESULT-WO-401 — 생육조사 등록·필수 항목(잠정)·요약·사진 (FR-GROW-01, 02, 03, 04)

## ① 요약·판정
**PASS(자기보고, qa 미검증).** 대상 BE 케이스 25건 전부 통과(skip 0). `tests/backend/integration/growth` 202 통과·0 실패·0 skip(`reports/junit-it-growth.xml`). `ruff check`(growth 모듈·테스트) 0, `mypy app/modules/growth` 0(`mypy app` 전체에서 growth 관련 0건). 변이 점검 3종(출수기 필수 항목 축소, 출수율 상한 변경, 취소의 마감 검사 제거) 모두 테스트가 검출. 라우트 린터(`tests/qa/test_route_lint.py`)·`tests/backend/db`(TC-DB-06 포함) 통과.
주의 2건은 ⑤-7(WO-402 테스트와의 충돌)·⑥(권한 매트릭스 해석기 WO-416 몫) 참조.

## ② 변경 파일 (수정 가능 경로 밖 0건; Core·`main.py`·DDL 미수정)
- `backend/app/modules/growth/` 신규: `__init__.py`(공개 함수)·`rules.py`(잠정 단계 표 `STAGE_REQUIRED` 한 곳 + 순수 검증)·`service.py`·`photos.py`·`photo_service.py`·`gates.py`·`owner_check.py`·`router.py`(8개 라우트, 자동 등록).
- `tests/backend/integration/growth/` 신규: `conftest.py`·`growth_tcmark.py`·`test_growth_create.py`·`test_growth_rules.py`(UT 케이스 04-08도 이 폴더)·`test_growth_patch_cancel.py`·`test_growth_photos.py`·`test_growth_read.py`.
- `tests/backend/factories/wo401_growth.py`(자기 WO 이름의 새 팩토리).
- 기록: `reports/junit-first-WO-401.xml`, `reports/junit-it-growth.xml`, `docs/orchestration/wo/WO-401.md`(진행 로그만), 이 결과서.

### 엔드포인트 (`/api/v1`)
| 메서드·경로 | 권한 | 요약 |
|---|---|---|
| `GET /growth-stages` | GROWTH_VIEW | GROWTH_STAGE 10종 + `required_fields`(잠정 표), `is_provisional: true` |
| `POST /growth-observations` | GROWTH_CREATE | JSON, 201. 측정값 최소 1개·단계별 필수·범위 |
| `PATCH /growth-observations/{id}` | GROWTH_CREATE | 부분 수정 + `reason` 필수 + audit before/after, 병합값으로 규칙 재검증, 선택 `expected_updated_at` |
| `POST /growth-observations/{id}/cancel` | GROWTH_CREATE | 패턴 A, 사유 필수, 재취소 409 `INVALID_STATE_TRANSITION` |
| `POST /growth-observations/{id}/photos` | GROWTH_CREATE | multipart file·description·channel 필수, 5장·PC 3장 409, `Idempotency-Key` 재생 |
| `GET /growth-observations?crop_cycle_id=&from=&to=` | GROWTH_VIEW | 날짜 오름차순·취소 제외·`{items,total,limit,offset}`, 사진 포함 |
| `GET /growth-observations/{id}` | GROWTH_VIEW | 사진(`file_id`, `upload_channel`, `description`) 포함 |
| `GET /crop-cycles/{id}/growth-summary` | GROWTH_VIEW | 생육 시계열 + 단계별 최근값 + 수확 합계(W3 `total_harvest_qty`) + 품질 요약(WO-405 `quality_summary_of_cycle`); 없으면 `harvest`/`quality`는 null, `is_reference_only: true`, 금액 키 없음 |

### 공개 서비스 함수 (`app.modules.growth.__all__`, WO-403용)
- `growth_stage_at(conn, crop_cycle_id, on_date) -> str | None` — `on_date` 이전(당일 포함) 가장 늦은 유효 조사의 단계 `detail_code`(예 `RICE-STAGE-HEADING`), 없으면 None. WO-403이 `pest_context_for_ai`의 `growth_stage_code`(WO-402는 항상 None)에 연결한다. WO 본문 표기(`growth_stage_at(crop_cycle_id, on_date)`)와 달리 모든 공개 함수 관례대로 첫 인자가 `conn`.
- `list_growth_observations(conn, crop_cycle_id, *, from_date=None, to_date=None, include_cancelled=False) -> list[dict]`
- `get_growth_observation(conn, id) -> dict`

## ③ 실행 명령과 최초 실행 결과
| 구분 | 명령 | 결과 |
|---|---|---|
| **선실패(구현 전 최초)** | `python -m pytest tests/backend/integration/growth -p no:cacheprovider --tb=short -q --junitxml=reports/junit-first-WO-401.xml` | 202건: **실패 201·통과 1·오류 0·skip 0** (모듈 부재로 404/ImportError. 통과 1건은 모듈 없이도 성립하는 거부 단건) |
| 구현 후 첫 실행 | 같은 폴더(`reports/junit-it-growth.xml`) | 198 통과·4 실패 — 4건 모두 **테스트 작성 오류**(`good()`에 같은 키워드 중복 전달 3건, 팩토리가 없는 `work_log.field_id` 지정 1건). 단언은 바꾸지 않고 호출 방식만 고침 |
| 최종 | 같은 명령 | **202 통과·0 실패·0 skip** |
| 정적 | `ruff check backend/app/modules/growth tests/backend/integration/growth tests/backend/factories/wo401_growth.py` / `mypy app/modules/growth` | 0 / 0 |
| 회귀(자기 폴더 외) | `pytest tests/qa/test_route_lint.py tests/qa/test_permission_matrix.py tests/backend/db` | 87 통과·2 실패(⑥, 타 WO의 `source_id` 해석기 부재) |
| 회귀 | `pytest tests/backend/integration/pest` | 174 통과·1 실패(⑤-7) |
| 정리 | `python -m app.db.sweep`(`--drop` 미사용) | 고아 스키마 14개 표시 — 병렬 WO(402·407) 실행 잔재로 추정, 내 폴더의 정상 종료 실행은 모두 teardown. 삭제하지 않음(WO-416에서 sweep --drop) |
JUnit에 접속 문자열·비밀번호 문자열 0건. 단일 프로세스 전체 pytest는 하지 않았다(WO-416 몫). 연결 해제는 WO-313 훅을 그대로 쓰고 세션 엔진은 `dispose`한다.

## ④ TC 통과표 (25/25)
| TC-ID | 판정 | 검증 테스트 |
|---|---|---|
| GROW-01-01 (GET /files 정상, FO·FM·FW·CO) | PASS | test_growth_photos `test_get_file_serves_the_image_to_roles_with_view_permission` |
| GROW-01-02 · 03-01 · 04-01 (POST 정상) | PASS | test_growth_create `test_post_growth_observation_creates_row_and_audit`(FO·FM·FW) |
| GROW-01-03 · 03-02 · 04-02 (POST 400) | PASS | `test_post_validation_400_and_no_change`(17 변이) |
| GROW-01-04 / 05 / 06 / 07 (cancel) | PASS | test_growth_patch_cancel `test_cancel_by_permitted_roles` / `..._reason_violations_are_400` / `test_second_cancel_is_409...` / `test_cancel_audit_row_...` |
| GROW-01-08 / 09 (photos) | PASS | test_growth_photos `test_add_photo_stores_row_file_and_audit` / `..._validation_400_and_no_change` |
| GROW-01-10 (GET /files 거부) | PASS | `test_get_file_denied_*`(SM·AM·SA, 타 농가·무소속·미배정 FW) |
| GROW-01-14 | PASS | `test_record_tillering_survey_with_values_then_photo` |
| GROW-02-01 / 02-03 / 02-07 | PASS | test_growth_read `test_growth_summary_series_harvest_and_quality_side_by_side`(FO·FM·FW·CO) / `..._denied_*` / `test_summary_is_reference_only_with_latest_values_per_stage` |
| GROW-02-02 | PASS | `test_list_is_a_date_ordered_time_series_with_photos`(FO·FM·FW·CO) |
| GROW-03-03 · 04-03 (POST 403) | PASS | `test_roles_without_growth_create_are_403`, `test_other_account_no_membership_and_unassigned_worker_are_403` |
| GROW-03-07 / 03-08 | PASS | `test_cycle_date_stage_and_one_measurement_are_required` / `test_one_measurement_is_enough_to_save` |
| GROW-04-07 | PASS (422, ⑤-1) | `test_stage_required_items_missing_is_422_required_by_stage`(7 변이), `..._present_is_201`(4 단계) |
| GROW-04-08 (UT) | PASS | test_growth_rules `test_heading_rate_boundaries`(-1, -0.01, 0, 100, 100.1) + HTTP `test_heading_rate_is_0_to_100_over_http` |

추가 테스트(케이스 없음 = "케이스 추가 제안"): 활착기 등 필수 없는 단계 6종 1개로 저장, 필수 항목 동시 보고, 범위(초장·분얼수 음수·상한, 전 단계 출수율), 단계 코드 검증(없는 id 400·타 목록/사용중지 422), `work_log_id` 같은 작형 검증, 월·시즌 마감 409(마감 우선), PATCH(reason·audit·병합 재검증·무변경·낙관적 잠금·취소 행·마감 이동), FW 본인 기록만, 사진 5장·PC 3장·취소 사진 비산정·`Idempotency-Key`(재생·409·실패 후 재사용), 취소 행 제외, 페이지네이션·필터·`INVALID_QUERY`, 단계 목록, 요약 NULL-safe, 공개 함수 3종, 오프라인 sync 거부, pest 훅 등록.

## ⑤ 설계 공백·불일치(가정 포함)
1. **[케이스 불일치] GROW-04-07·04-08 / 03-07 상태 코드**: 케이스는 단계별 필수 누락·출수율 범위 밖을 400으로 적었으나 ADR-0078 §3·API 명세 Extended §1·WO 본문은 `422 VALIDATION_FAILED` + `REQUIRED_BY_STAGE`/`OUT_OF_RANGE`다. 명세·ADR을 따라 422로 구현·검증했다(W4 보충 3과 같은 후행 명세 우선 원칙). 필수 3필드 누락·형식 오류·"측정값 전혀 없음"은 케이스대로 400(`AT_LEAST_ONE_REQUIRED`, 측정 7필드명 나열). "측정값 없음" 검사가 단계 검사보다 먼저다. qa가 04-07 기대 상태를 정정해야 한다. GROW-04-08은 UT이므로 순수 함수 `heading_rate_issue`(경계 -1·0·100·100.1)로 검증했고 HTTP 단언은 422.
2. **[케이스 본문] 01-02·03-01·04-01의 "정상 본문 예"**는 측정값이 없어 ADR-0056상 400이다. 정상 케이스는 측정값 1개를 추가해 검증했다.
3. **[케이스 표기] 01-10 거부 역할 'FO, FM, FW, SM, AM, CO, SA'** 는 생성기 문구 오류(02-03·03-03 등과 같은 유형). GROWTH_VIEW 시드(FO·FM·FW·CO)에 맞춰 허용 FO·FM·FW·CO, 거부 SM·AM·SA·타 농가·무소속·미배정 FW로 검증. 정정 필요(qa). `crop_cycle_id: '<uuid>'` 표기도 실제는 ADR-0159 합성 문자열.
4. **단계 표**: DDL 18 시드에는 '최고분얼기' 단계가 없어 `RICE-STAGE-TILLERING` 한 개만 분얼수 필수. 시드의 10개 단계 모두 선택 가능(필수 없는 단계는 측정값 1개). 표는 `rules.STAGE_REQUIRED`/`RIPENING_STATUSES` 한 곳(ADR-0078 개정 시 교체). `GET /growth-stages`는 명세 문구의 4개가 아니라 활성 10개 전부를 필수 항목 메타와 함께 돌려준다(가정).
5. **가정(보수적 기본값)**: 마감 기준일=`observed_date`(PATCH는 기존·새 월 모두) + 작형 시즌 마감, 상태 전이 검사보다 먼저(ADR-0178 §1) · 작형 상태 제한 없음 · PATCH에 낙관적 잠금 필수 아님(0.5.3 목록 밖, 보내면 409 `CONCURRENT_UPDATE`) · PATCH 허용 필드는 측정값·`observed_date`·`growth_stage_detail_id`·`extra_data`(작형·`work_log_id` 변경 불가) · 단계 코드 존재하지 않음 400, 타 목록/사용중지 422 · `work_log_id`는 같은 작형이어야 함(다른 작형 422, 없음 400) · 수치 상한 10^6 미만(초장·분얼수), 범위 위반은 422 · FW는 본인 작성분만 정정·취소·사진 추가, 타인 기록 403 · 취소 시 사진은 유지하고 조회권자에게 계속 제공(재해 A-6과 동일, 개별 사진 취소 API 없음) · 사진 `description` 필수(명세)이며 이 테이블에는 `description` 열이 있어 열에 저장 · 목록은 `include_cancelled` 없음 · `growth-summary`는 GROWTH_VIEW 보유자에게 수확 수량 합계·품질 요약을 함께 보여줌(수량·비율뿐, 금액 없음; CO 포함) · FIELD_WORKER 금액 비노출·금액 403은 이 모듈에 금액 필드가 없어 해당 없음 · 준비 계정(FARM_STARTUP_PREP) 차단 없음(§0.5.3 밖).
6. **사진 멱등 확장(PPM 가정 10)**: `Idempotency-Key`를 사진 업로드에 적용(동일 사용자·키·경로·내용 재전송은 같은 `file_id`, 다른 내용/진행 중 409, 실패 후 키 재사용 가능).
7. **[교차 WO 충돌] WO-402 테스트와의 충돌**: `tests/backend/integration/pest/test_pest_photos.py::test_photos_of_a_growth_observation_are_served_only_through_a_registered_target_check`가 `register_observation_target_check("growth_observation", allow)`를 호출하는데, 앱 기동 시 growth 패키지가 import되면서 이미 같은 대상에 growth 검사가 등록돼 `ValueError`로 실패한다(growth 폴더가 없던 시점에 쓰인 테스트). growth 쪽 오류가 아니라 hook이 대상당 1개만 허용하는 설계의 귀결이다. 내 폴더 밖이라 수정하지 않았다. 권고: 해당 pest 테스트가 시작 시 `oc._target_checks.pop("growth_observation", None)` 후 끝에서 `register_owner_check()`로 growth 검사를 복원(또는 growth 등록을 자동 탐색 후 지연 등록으로 바꾸는 총괄 결정). WO-416 단일 프로세스 실행에서 확정 필요.
8. **PD-33 예외(총괄 허용 사항)**: `growth/owner_check.py`가 병렬 WO-402의 `app.modules.pest.register_observation_target_check`(공개 `__all__`)만 import한다(`observation_photo` 소유 확인 위임). `files.register_file_owner_check("observation_photo", ...)` 직접 호출 없음. pest는 growth를 import하지 않으므로 순환 없음. 선행 WO-405는 `quality_summary_of_cycle`, W3는 `harvest.total_harvest_qty`·`crop_cycle` 공개 함수만 사용.
9. 오프라인: `sync` 경로 없음. `POST /work-logs/sync`에 생육 항목을 보내면 항목 단위 ERROR(200 + `summary.error=1`)이며 생육 행은 생성되지 않는다(W2 sync가 4xx가 아니라 항목 오류를 돌려주는 기존 동작, WO-404와 같은 처리). `POST /growth-observations/sync|batch`는 4xx.

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- 공유 파일 변경 요청: 없음(Core·`main.py`·`approvals/sources.py` 미수정).
- **WO-403**: `from app.modules.growth import growth_stage_at` 후 `growth_stage_at(conn, pest_log["crop_cycle_id"], occurred_date)`를 AI 요청의 생육단계 코드로 사용(없으면 항목 생략).
- **World.ids 해석기 목록(WO-416이 등록)**

| 경로 파라미터 | 사용 라우트 | 테스트 데이터 생성 방법 |
|---|---|---|
| `observation_id` | `GET/PATCH /growth-observations/{id}`, `POST .../cancel`, `POST .../photos` | `rf.insert("growth_observation", crop_cycle_id=<작형>, growth_stage_detail_id=<GROWTH_STAGE의 RICE-STAGE-ROOTING detail_id>, observed_date=<날짜>, plant_height_cm=20, created_by=<호출 역할 사용자 app_user_id>)`. FW 호출분(PATCH·cancel·photos)은 그 FW가 `created_by`여야 하고 FW 작형 배정 필요(본인 기록 규칙). PATCH 본문 `{"plant_height_cm": 21, "reason": "x"}`, cancel `{"reason": "x"}`, photos multipart(`file`, `description`, `channel=MOBILE`) |
| `crop_cycle_id` | `GET /crop-cycles/{id}/growth-summary` | 기존 해석기로 충분(GROWTH_VIEW: FO·FM·FW·CO) |
| `file_id` | `GET /files/{file_id}` | `rf.insert("observation_photo", growth_observation_id=<조사>, file_url=<저장소에 쓴 상대 키>)`의 `photo_id`(이미 NO_PERMISSION 목록) |
| 본문 | `POST /growth-observations` | JSON `{crop_cycle_id, growth_stage_detail_id: <ROOTING>, observed_date, plant_height_cm: 10}` |

- 권한 매트릭스: `GROWTH_CREATE` FO·FM·FW, `GROWTH_VIEW` FO·FM·FW·CO(시드; 신규 코드 0). `GET /growth-stages`는 농가 미지정 GROWTH_VIEW(SA·무소속은 403).
- **케이스 추가 제안(catalog는 qa)**: ④ 아래 추가 테스트 전부(특히 PATCH(FR-AUTH-25)·마감 409·FW 본인 기록·사진 5/PC 3·멱등·`GET /growth-stages`).

## ⑦ Evidence
`reports/junit-first-WO-401.xml`(선실패 201 실패/1 통과), `reports/junit-it-growth.xml`(202 통과). 커밋은 웨이브 종료 시 메인 세션(이 WO는 커밋·푸시·되돌리기 git 0).

## ⑧ 남은 일
- qa(WO-416): 케이스 정정(04-07 상태 코드, 01-02/03-01/04-01 본문 예, 01-10 거부 역할), World.ids 해석기 등록, 케이스 추가 제안 반영, 단일 프로세스에서 ⑤-7 충돌 확정.
- 총괄: ⑤-7 pest 테스트 조정 방법 결정, 고아 스키마 14개 sweep --drop(WO-416 전).
- 설계 후속: ADR-0078 공식 기준서 검증(표는 잠정), '최고분얼기' 코드 필요 여부.
