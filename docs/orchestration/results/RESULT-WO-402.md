# RESULT-WO-402 — 병해충 발생 기록·분류 코드·사진

## ① 요약·판정
**PASS(자기보고, qa 미검증).** 대상 BE 케이스 17건 전부 통과(skip 0). `tests/backend/integration/pest` 175 통과·0 실패·0 오류·0 skip(`reports/junit-it-pest.xml`). `ruff check`(pest 모듈·테스트) 0, `mypy app/modules/pest` 0, `python -m app.db.sweep` 고아 스키마 0(`--drop` 미사용). 변이 점검 3종(생성 시 마감 검사를 코드 검사 뒤로, 취소의 FW 본인 기록 규칙 제거, PC 3장 상한 완화)이 모두 테스트에 의해 검출됨(검증 후 원복).
`tests/qa/test_route_lint.py`·`test_ci_tools.py` 20건 통과. `tests/qa/test_permission_matrix.py` 2건은 **이 WO와 무관하게 먼저 걸리는 병렬 WO-410의 `source_id` 해석기 없음**으로 실패 중(WO-405 RESULT와 같은 상태). 내 경로 해석기도 WO-416에서 등록해야 한다(⑥).
저장소 전체 `ruff check backend`·`mypy app`에는 병렬 WO-407(storage)·WO-411(market_risk)의 오류 5건·1건이 있으나 **pest 폴더는 0**이다(전체 단일 프로세스 pytest는 지시대로 돌리지 않음, WO-416 몫).

## ② 변경 파일 (수정 가능 경로 밖 0건)
- `backend/app/modules/pest/` (신규): `__init__.py`·`rules.py`·`schemas.py`·`codes.py`·`service.py`·`photos.py`·`photo_service.py`·`gates.py`·`owner_check.py`·`router.py`
- `tests/backend/integration/pest/` (신규): `conftest.py`·`pest_tcmark.py`·`test_pest_log_write.py`·`test_pest_photos.py`·`test_pest_read.py`·`test_pest_codes.py`·`test_pest_public.py`(UT 포함, W3 관례)
- `docs/orchestration/wo/WO-402.md`(상태·진행 로그만), 이 결과서, `reports/junit-first-WO-402.xml`·`reports/junit-it-pest.xml`·`reports/first-run-WO-402.log`
- 팩토리 신규 파일 없음(기존 `RowFactory`·`create_user`·`add_membership`·`assign_field` 재사용). `database/ddl/**`·Core·`main.py`·`tests/qa/`·다른 Extended 모듈 변경 없음(라우터는 자동 등록).

## ③ 실행 명령과 최초 실행 결과
| 구분 | 명령 | 결과 |
|---|---|---|
| 선실패(구현 전 최초) | `python -m pytest tests/backend/integration/pest -p no:cacheprovider --tb=short -q --junitxml=reports/junit-first-WO-402.xml` | 175건: **실패 153·오류 0·skip 0·통과 22**. 실패 사유는 `app.modules.pest` 부재(404 라우트 없음, 픽스처 import 실패). 통과 22건 = 이미 있는 Core `/code-details`로 충족되는 PEST-04 케이스 21건(재사용 요구사항이라 정상) + 이미 거부되는 sync 1건 |
| 구현 후 | `python -m pytest tests/backend/integration/pest -p no:cacheprovider --junitxml=reports/junit-it-pest.xml` | 175 통과·0 실패·0 skip. 중간에 `work_log`에 없는 열(`field_id`)을 넣은 내 테스트 데이터 오류 1건, `authorize()`에 문자열 UUID를 넘긴 내 테스트 오류 1건을 **테스트 준비 코드만** 고쳤고 단언은 약화하지 않았다 |
| 정적 검사 | `ruff check backend/app/modules/pest tests/backend/integration/pest`, `mypy app/modules/pest` | 0 |
| QA 린터 | `pytest tests/qa/test_route_lint.py tests/qa/test_ci_tools.py` | 20 통과 |
| 정리 | `python -m app.db.sweep` | orphan test_* schemas: 0 |
JUnit에 접속 문자열·비밀번호 없음(`--tb=short`, `password` 검색 0).

## ④ TC 통과표 (17/17)
| TC-ID | 결과 | 검증 테스트(파일) |
|---|---|---|
| PEST-01-01 | 통과 | test_pest_log_write `test_create_by_roles_with_pest_disease_create`(FO·FM·FW, 감사 CREATE 1건·field_id 기본값) |
| PEST-01-02 | 통과 | `test_missing_required_field_is_400`(4개 필수), `test_format_and_range_violations_are_400`(22종) |
| PEST-01-03 | 통과 | `test_cancel_by_roles_with_pest_disease_create`(FO·FM·FW 본인 기록) |
| PEST-01-04 | 통과 | `test_cancel_reason_violations_are_400`(없음·빈값·공백·null·숫자·알 수 없는 키) |
| PEST-01-05 | 통과 | `test_second_cancel_is_409_invalid_state_transition`(상태·감사 1건 불변) |
| PEST-01-06 | 통과 | `test_cancel_audit_row_has_actor_role_reason_before_after` |
| PEST-01-07 | 통과 | test_pest_photos `test_add_photo_stores_row_file_and_audit`(FO·FM·FW), `test_get_file_serves_the_image_to_roles_with_view_permission` |
| PEST-01-08 | 통과 | `test_add_photo_validation_400_and_no_change`(file·description·channel 누락/빈값/잘못된 값) |
| PEST-01-09 | 통과 | `test_roles_without_pest_disease_create_are_403`(SM·AM·CO·SA), `test_other_farm_no_membership_or_unassigned_worker_is_403` |
| PEST-01-13 | 통과 | `test_accept_register_with_all_attributes_and_a_photo`(severity 외 값 400) |
| PEST-01-14 | 통과 | `test_accept_cancel_is_not_a_delete`(집계·목록 제외, 행·사진 보존, 사유 없으면 400) |
| PEST-04-01 | 통과 | test_pest_codes `test_create_pest_code_by_permitted_roles`(FO·SA) |
| PEST-04-02 | 통과 | `test_create_validation_is_400` |
| PEST-04-03 | 통과 | `test_patch_pest_code_name_status_active`(detail_code 변경 400) |
| PEST-04-04 | 통과 | `test_patch_validation_is_400` |
| PEST-04-05 | 통과 | `test_roles_without_code_manage_are_403`(FM·FW·SM·AM·CO), `test_other_account_without_membership_is_403` |
| PEST-04-09 | 통과 | `test_accept_two_major_classes_nine_details_and_candidates_become_official` |

추가 테스트(케이스 없음): 분류 코드 검증(대분류·타 카테고리·미존재 422, DEPRECATED·비활성 422, DRAFT 후보 허용), `work_log_id` 연결 규칙(타 작형 422·미존재/타 농가 400·취소 409), PATCH(부분 수정·null 처리·crop_cycle_id 변경 400·무변경 400·감사 before/after·낙관적 잠금·취소 행 409·FW 본인만·권한), **마감 월·시즌 409(다른 검증·상태 전이보다 먼저, ADR-0178 §1; 생성·PATCH 이동 전후·취소·사진)**, 사진 5장·PC 3장 409·취소 사진 비산입·`Idempotency-Key` 재생/409/실패 후 재사용·파일 형식 413/415·`GET /files/{file_id}` 소유자 검사(권한·배정·타 농가·취소 로그 유지·취소 사진 404·성장 사진 fail-closed), 목록(필터·페이지네이션 한도·FW 배정 범위·`include_cancelled`), **sync 거부**(`{"pest_logs": [...]}` 400, 항목형은 0건 동기화), 공개 함수 5종, `pest_context_for_ai`가 **허용 항목 6개 외 키를 반환하지 않는 단위 테스트**(필지·작형·사용자 키, 조치내용, 사진 모두 입력해도 제외).

## ⑤ 설계 공백·불일치(가정 포함) — 새 결정 필요 시 PENDING_DECISIONS 후보
1. **[케이스 표기] `TC-FR-PEST-01-13` 본문 `occurred_at`**: 명세·DDL은 `occurred_date`이다. 케이스를 코드에 맞춰 고치지 않고 명세대로 `occurred_date`로 검증했다(알 수 없는 필드는 400이라 `occurred_at`을 보내면 400). qa 정정 요청. 같은 이유로 `TC-FR-PEST-01-01/02`의 `crop_cycle_id: '<uuid>'`는 ADR-0159의 합성 문자열이며 UUID를 보내면 400이다.
2. **[케이스 표기] `TC-FR-PEST-01-01` 본문 `severity_level: '테스트'`·`TC-FR-PEST-01-07/08`의 `file: '테스트'`**: 자동 생성 자리표시값이라 유효값(`MEDIUM`, 이미지 파일)으로 대체했다.
3. **[케이스 해석] `TC-FR-PEST-04-09` "후보코드 RICE-DISEASE-*"**: DDL 18에는 이 코드가 없다(`RICE-PEST-001` 등은 작업 코드 시드이며 PEST_TYPE이 아님). 케이스를 후보 코드를 `POST /code-details`로 등록(DRAFT)하고 `PATCH review_status=APPROVED`로 정식화하며 `detail_code`가 유지되는 흐름으로 해석해 검증했다(Core 코드 관리 재사용). 후보 코드 일괄 이관 데이터가 필요하면 별도 시드 결정이 필요하다.
4. **분류 코드 규칙(가정)**: `pest_detail_id`는 `PEST_TYPE`의 **상세 코드**(부모 있음)만 허용한다. 대분류(DISEASE·PEST)·다른 카테고리·미존재 id는 모두 422 `UNPROCESSABLE`(`pest_detail_id`), DEPRECATED·비활성은 422, DRAFT/REVIEWED 후보는 허용(정식화 전에도 쓸 수 있어야 하므로). 명세는 "PEST_TYPE 소속 코드만(아니면 422)"만 적고 대분류 처리는 없다.
5. **마감 판정 기준일(가정, PPM 보충 2)**: `occurred_date`의 월 + 작형 시즌 마감. 생성은 새 월, PATCH는 기존 월과(바꾸는 경우) 새 월, 취소·사진은 기존 월. 마감 검사는 코드·상태 전이 검사보다 먼저.
6. **PATCH 낙관적 잠금**: §0.5.3(금전·승인) 목록 밖이라 `expected_updated_at`은 선택(보내면 비교, 불일치 409 `CONCURRENT_UPDATE`). 필수 `reason`은 본문 모델이 검증해 400이다. PATCH에 `crop_cycle_id`·`ai_response_id`·감사/취소 열을 보내면 400(`extra=forbid`). 필수 열(`pest_detail_id`·`occurred_date`·`severity_level`·`field_id`)에 명시적 null은 400, `damaged_area_m2`·`action_taken`·`work_log_id`는 null로 지울 수 있음.
7. **FIELD_WORKER**: 금액 필드가 없는 모듈이라 응답 비노출·금액 전송 403 케이스는 해당 없음(응답에 `amount` 계열 키 없음을 테스트). FW는 배정된 작형에서만 등록·조회하고 **본인이 쓴 기록만** 정정·취소·사진 추가(명세 §0), 타인 기록은 403. 준비 계정(FARM_STARTUP_PREP) 차단은 §0.5.3 목록 밖이라 적용하지 않음(WO-405와 동일).
8. **`work_log_id` 검증(가정)**: 같은 작형의 취소되지 않은 작업일지만 연결. 미존재·타 농가 id는 같은 400(존재 노출 방지), 타 작형 422, 취소됨 409. 방제 자재비의 Core 비용 반영은 이 WO 범위 밖(명세 §10 연계 설명만 있음).
9. **사진(ADR-0150·ADR-0177 §1)**: `observation_photo`에 `description` 열이 있어 설명을 열에 저장(재해 증빙과 달리 감사 행에만 두지 않음). 5장 총한도·PC 3장·6번째/4번째 409(필드 코드 `PHOTO_LIMIT`/`PC_PHOTO_LIMIT`, 취소 사진은 미산입), 동시 업로드는 어드바이저리 락으로 직렬화. `Idempotency-Key`가 있으면 같은 사용자·키·메서드·경로·내용에서 최초 응답(같은 `file_id`) 재생, 다른 파일이면 409 `IDEMPOTENCY_CONFLICT`, 실패 응답은 키를 소비하지 않음(명세에 명시가 없어 PPM 보충 5의 보수적 가정). 생성 요청에는 사진이 없고 사진은 별도 엔드포인트(명세·케이스 13 흐름).
10. **`GET /files/{file_id}` 소유자 검사 충돌 위험(중요)**: `observation_photo`는 병해충(이 WO)과 생육조사(WO-401)가 공유하는데 `core.files`는 **테이블당 검사 1개**만 허용한다(두 번째 등록은 `ValueError`). 재해의 `evidence_photo` 해법을 따라 이 모듈이 행을 보고 분기하는 검사를 등록하고(`pest_log_id` 행은 직접 판정, `growth_observation_id` 행은 `register_observation_target_check("growth_observation", fn)`로 등록된 검사에 위임, 없으면 fail-closed 403), **WO-401은 `files.register_file_owner_check("observation_photo", ...)`를 직접 부르지 말고 이 공개 함수를 써야 한다**. 병렬 WO-401이 이미 직접 등록했다면 어느 쪽이든 import 시 `ValueError`로 충돌하므로(이 모듈은 중복 등록을 삼켜 조용히 양보하지만 그러면 병해충 사진이 403) 총괄이 WO-401 결과 확인 후 조정해야 한다. 작성 시점에 `modules/growth`는 아직 없었다.
11. **공개 함수 서명 변경**: WO 본문은 `pest_context_for_ai(pest_log_id)`·`link_ai_response(pest_log_id, response_id)`로 적었으나 DB가 필요해 다른 공개 함수처럼 **첫 인자 `conn`을 추가**했다(`get_pest_log(conn, ctx, id)`는 본문 그대로). `pest_context_for_ai`는 허용 6항목(`crop_code`, `growth_stage_code`, `pest_code`, `severity_level`, `occurred_month`, `damaged_area_m2`)을 항상 모두 반환하며 **`growth_stage_code`는 이 모듈에 생육 데이터가 없어 항상 None**(WO-403이 WO-401 공개 함수로 채움), `damaged_area_m2`는 원값(구간 변환은 WO-403, ADR-0103의 "구간"). 취소된 기록은 409.
12. **AI 조언 요약 자리**: 상세 응답 `ai_advice`는 `register_ai_summary_provider(fn)`로 WO-403이 등록하는 함수가 채운다(없으면 null). WO 본문의 "WO-403 공개 함수가 있을 때만 호출"을 PD-33(선행 아닌 모듈 import 금지)을 지키는 등록형 훅으로 구현했다. WO-403은 `link_ai_response` 호출 후 이 훅을 등록하면 된다. `link_ai_response`는 `ai_response_id`만 바꾸고 `updated_at`(잠금 토큰)·마감을 건드리지 않으며 감사는 AI 모듈이 자기 행위로 남긴다(가정).
13. **취소와 AI 조언**: 취소해도 연결된 `ai_response_id`·`ai_response_log` 행·사진은 그대로(참조 이력, 테스트).
14. **목록**: 최신 발생일 먼저, `limit`(기본 100·최대 500)·`offset`·`total`(QA-D-049), 취소 제외(`include_cancelled=true`로 포함), 잘못된 `crop_cycle_id`·`pest_detail_id` 형식은 400 `INVALID_QUERY`, 농가·작형 둘 다 없으면 400. FW는 배정된 작형의 기록만.

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- 공유 파일 변경 요청 없음(Core·`main.py`·`approvals/sources.py` 미수정).
- **World.ids 해석기 목록(WO-416이 등록)**

| 경로 파라미터 | 사용 라우트 | 테스트 데이터 생성 방법 |
|---|---|---|
| `pest_log_id` | `GET/PATCH /pest-logs/{id}`, `POST /pest-logs/{id}/cancel`, `POST /pest-logs/{id}/photos` | 같은 농가 작형에 `RowFactory.insert("pest_disease_log", crop_cycle_id=…, pest_detail_id=<PEST_TYPE 상세 코드 id, 예 BLAST>, occurred_date=…, severity_level='MEDIUM', created_by=<FW 매트릭스에서는 FW 본인>)` 한 행(또는 FO로 `POST /pest-logs`). PATCH 호출 본문에는 `reason`과 바뀌는 값 1개 이상, cancel 본문에는 `reason`, photos는 multipart(`file`·`description`·`channel`) 필요. FW 호출은 작형 배정(`field_assignment`)과 본인 기록 조건이 있어 FW 행은 `created_by`를 FW로 |
| `crop_cycle_id`(쿼리) | `GET /pest-logs?crop_cycle_id=` | 기존 해석기 그대로 |
- 매트릭스 허용 역할(DDL 18 시드): `PEST_DISEASE_CREATE` FO·FM·FW, `PEST_DISEASE_VIEW` FO·FM·FW·CO. SM·AM·SA·무소속·타 농가는 거부. `PEST_DISEASE_APPROVE`(FO·FM)는 이 WO에서 쓰지 않는다.
- **다음 WO**: WO-403(AI) — 공개 함수 `get_pest_log(conn, ctx, id)`, `pest_context_for_ai(conn, id)`, `link_ai_response(conn, id, response_id)`, `register_ai_summary_provider(fn)`; 사진은 `observation_photo`의 `pest_log_id` 행만 이 모듈이 소유. WO-401(생육) — ⑤-10의 소유자 검사 등록 방식 필수 확인.
- **케이스 추가 제안(catalog는 qa)**: ① `PATCH /pest-logs/{id}`(FR-AUTH-25)의 정정 케이스 — 현재 17건에 PATCH 행이 없다(부분 수정·reason·감사·낙관적 잠금·FW 본인만·마감). ② 분류 코드 422(대분류·타 카테고리·DEPRECATED). ③ 마감 월·시즌 409. ④ GET 목록·상세 권한과 FW 배정 범위. ⑤ 사진 5장·PC 3장 409(현재 케이스는 `PEST-01-07` 설명에 포함만), 사진 멱등 재생·409. ⑥ sync 거부. ⑦ `GET /files/{file_id}` 병해충 사진 소유자 검사. 위 추가 테스트가 이미 있으므로 ID만 부여하면 된다.
- 병렬 WO-410의 `source_id` 미해석으로 `test_permission_matrix` 2건이 현재 실패한다(이 WO 책임 아님, WO-416).

## ⑦ Evidence
`reports/junit-first-WO-402.xml`(선실패 175건 중 153 실패), `reports/junit-it-pest.xml`(최종 175 통과), `reports/first-run-WO-402.log`. 커밋은 웨이브 종료 시 메인 세션.

## ⑧ 남은 일
- ⑤-10 `observation_photo` 소유자 검사 공유 방식 확정(WO-401 결과와 대조, 필요 시 총괄 조정).
- ⑤-1~3 케이스 정정(qa, WO-416): `occurred_at`→`occurred_date`, 자리표시값, 후보 코드 해석.
- WO-416: World.ids 해석기 등록, 케이스 추가 제안 반영.
- WO-403: AI 조언 연결(`link_ai_response`·`register_ai_summary_provider`)과 생육단계 채움.
