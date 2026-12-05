# RESULT-WO-210 — 작업일지 사진 (FR-WORK-10)

## ① 요약
**PASS (조건부: 케이스↔명세 충돌 3건은 명세 기준으로 작성, 아래 §5 — qa 정정 요청).** BE 케이스 14건(01~11, 15~17) 전부 통과, skip 0. ruff·mypy 오류 0.

## ② 변경 파일 (수정 가능 경로 밖 0건; 신규만)
- `backend/app/modules/work_log_photo/` : `__init__.py`, `router.py`, `service.py`, `gates.py`, `schemas.py`, `owner_check.py`
- `tests/backend/integration/work_log_photo/` : `conftest.py`, `photo_tcmark.py`, `test_work_log_photo.py`
- `reports/junit-first-WO-210.xml`, `reports/junit-it-work_log_photo.xml`, `reports/junit-it-work_log_photo-impact.xml`
- 공유 파일(`core/files.py`, `main.py`) 변경 없음.

## ③ 실행 명령과 최초 실행 결과
1. 테스트 선행(구현 전): `python -m pytest tests/backend/integration/work_log_photo -p no:cacheprovider --junitxml=reports/junit-first-WO-210.xml` → 34 errors(모듈 없음), 0 passed.
2. 구현 후: 같은 명령 `--junitxml=reports/junit-it-work_log_photo.xml` → **34 passed, 0 failed, 0 skipped** (중간에 실패 1건 발생: 빈 문자열 `description`이 FastAPI Form에서 "미전송"으로 취급되어 201 — 원시 폼으로 구분하도록 수정 후 통과).
3. 영향 폴더: `pytest tests/backend/integration/work_log_photo tests/backend/integration/files` → 69 passed. `... work_log tests/qa` 포함 실행 → 192 passed, 3 failed (모두 `tests/qa`: crop-cycles `{crop_cycle_id}` 해석기 없음, `/me/notifications` R3 — 병렬 WO-201/211 라우트 때문이며 사진 라우트와 무관).
4. `ruff check backend` → All checks passed. `mypy backend/app/modules/work_log_photo` → no issues (6 files).

## ④ TC 통과표
| TC | 결과 | 검증 테스트 |
|---|---|---|
| 01 GET /files 정상 | PASS | test_file_is_served_to_roles_that_may_view_the_log |
| 02 GET photos | PASS | test_list_excludes_cancelled_and_hides_the_storage_key, test_list_is_scoped |
| 03 POST photos | PASS | test_roles_with_create_permission_upload_201 외 4건(PC 한도 포함) |
| 04 필수·형식 400 | PASS(주의 §5-2) | test_missing_or_blank_fields_are_400..., test_description_is_optional..., test_bad_path_ids... |
| 05 마감 409 | PASS | test_closed_month_and_closed_season_are_409_on_upload |
| 06 취소 정상 | PASS | test_cancel_sets_columns_keeps_row_and_leaves_the_list |
| 07 취소 400 | PASS | test_cancel_without_reason_is_400 |
| 08 취소 마감 409 | PASS | test_cancel_in_a_closed_month_is_409 |
| 09 상태 409 | PASS | test_second_cancel_is_409_invalid_state_and_unchanged |
| 10 감사 | PASS | test_cancel_writes_one_audit_row_with_before_and_after |
| 11 파일 403 | PASS | test_file_is_403_without_permission_or_scope |
| 15 5장·형식·10MB | PASS(주의 §5-1) | test_five_photos_then_sixth_is_409_and_formats_and_sizes 외 2건 |
| 16 본인 취소 | PASS | cancel 계열 5건 |
| 17 연결 레코드 권한 | PASS | 취소 404·fail-closed(등록 확인)·정적 경로 없음 |

추가 검증: PC 3장/합산 5장/취소 사진 제외, FIELD_WORKER 타인 일지 403, 취소된 일지 409, `farm_business_id` 불일치 403, 알 수 없는 id 403(QA-D-036)·비UUID 404, 다른 일지의 photo_id 404, MPO/HEIC→JPEG·GPS EXIF 제거·위장 PDF 415.

## ⑤ 설계 공백·불일치 (가정 포함)
1. **TC-15 충돌**: 케이스 원문 "gif 400, 11MB 400" ↔ API 명세 v1.26 §5 "10MB 초과 413, 형식 오류 415"(WO-007 코어와 동일). 명세 기준(415/413)으로 테스트. qa가 케이스 정정 필요.
2. **TC-04 충돌**: 케이스는 `description` 제거도 400이라 하나 명세는 필수로 표기하지 않음(file·channel만). description은 선택, 보냈다면 공백 불가(400)·500자 이하(길이 상한은 가정). 제거 시 201을 테스트에 명시.
3. **TC-15 6번째 사진 상태**: 명세는 "409"만 정함(코드명 없음). `core/errors`에 `PHOTO_LIMIT`·`PC_PHOTO_LIMIT` 코드가 없어 `409 CONFLICT` + `field_errors[].code = PHOTO_LIMIT | PC_PHOTO_LIMIT`로 구현. (아래 §6 공유 파일 변경 요청)
4. 가정(보수적 기본값, PENDING_DECISIONS 등록 요청): (a) 업로드 허용 = FIELD_WORKER 단독 보유자는 본인 작성 일지만, FARM_OWNER/FARM_MANAGER는 계정 내 모든 일지(명세 "PC는 본인 작성분 제한 없음"을 역할 기준으로 해석, 모바일 채널도 동일). (b) 취소 허용 = 일지 작성자 또는 사진 등록자만(명세 "본인 작성분"). 관리자가 타인 사진을 취소하는 경로는 없음. (c) 취소된 일지에는 사진 등록 409 INVALID_STATE_TRANSITION. (d) 취소된 일지의 사진 취소는 허용. (e) 업로드도 감사(CREATE) 기록.
5. 파일 처리: WO는 `store_upload`를 지시했으나, 한도 초과 시 고아 파일이 남고 "가득 찬 일지에서도 형식·크기 오류는 415/413" 순서를 지키기 위해 `files.process_image` → 한도 검사(일지별 advisory lock) → `files.make_relative_key` + `storage.write` 순으로 호출(동일 공개 함수, `store_upload` 내부와 동일 동작). 상대 키만 DB 저장, 응답·헤더·로그 비노출.
6. 빈 문자열 폼 값은 FastAPI가 "미전송"으로 바꾸므로 `description` 공백 판정에 `request.form()`을 사용(엔드포인트는 async + `run_in_threadpool`).
7. 응답 형태: 목록 `{"items":[{file_id, work_log_id, description, upload_channel, created_at, created_by}]}`(명세의 필드 나열을 따름, `file_url`·`photo_id` 없음). 취소 응답은 같은 모양 + `cancelled_at`·`cancel_reason`.

## ⑥ 공유 파일 변경 요청 · 다음 WO 메모
- `core/errors.py`: 제안 코드 `PHOTO_LIMIT`, `PC_PHOTO_LIMIT`(409) 등록 시 `service.add_photo`의 `AppError(CONFLICT, ...)` 두 곳을 해당 코드로 교체(테스트도 `error_code` 단언으로 갱신).
- `core/files.py`에 소유 검사기 조회 API가 없어 테스트가 `files._checks`(비공개)를 읽음. 필요 시 `files.has_owner_check(table)` 공개 요청.
- qa(WO-216) `World.ids` 해석기: `work_log_id` = `work_log` 행(작성자는 FIELD_WORKER, 작형에 FIELD_WORKER 배정 필요, 취소·마감 아님), `photo_id` = `work_log_photo` 행(`file_url`은 저장소에 실파일 필요; 행만 만들면 파일 조회가 404). 파일 업로드 라우트는 multipart(`file`, `channel`) 필요.
- WO-209(일지 취소 연쇄)가 사진을 다룰 때는 `work_log_photo.list_photos`·`count_live_photos`만 사용. 공개 서비스: `list_photos(conn, work_log_id)`, `count_live_photos(conn, work_log_id)`.
- 등록은 패키지 import 시점(`app.modules.work_log_photo.__init__`)에 일어나며 중복 호출은 무시(idempotent). `files` 테스트 폴더의 autouse가 레지스트리를 비우므로 같은 세션에서 다른 폴더가 먼저 돌면 본 폴더 conftest가 복구함.
- 사진 업로드 오프라인 큐는 WO-223.

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션. `@trace FR-WORK-10` 라우트 3곳, 테스트 이름에 TC-ID.

## ⑧ 남은 일
qa 케이스 정정(TC-04 description, TC-15 gif/11MB), PD 등록(§5-4), 에러 코드 등록 결정, `tests/qa` 해석기 등록. W2 게이트 후 WO-221~ 프런트 연결.
