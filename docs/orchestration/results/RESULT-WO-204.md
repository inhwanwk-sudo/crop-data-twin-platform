# RESULT-WO-204 — 오프라인 동기화: POST /work-logs/sync (FR-WORK-03·04)

## ① 요약
**판정: 조건부 PASS (자기 보고, qa 재검증 전).** 통합 테스트 **108건 통과, 실패 0, skip 0**(TC-ID 기준 9개 케이스 존재·통과). `ruff check`(본인 경로)·`mypy backend/app/modules/work_log_sync` 오류 0. 조건부인 이유:
- **TC-FR-WORK-04-09(관리자 충돌 해결)는 이 WO에서 구현하지 않았다.** WO 본문과 MASTER_PLAN(WO-209 = `work_log_edit`, ADR-0148)이 `POST /work-logs/{id}/resolve-conflict`를 WO-209 소관으로 정했고, 케이스의 `resolution:'SERVER'|'CLIENT'`는 API 명세의 `KEEP_SERVER|KEEP_LOCAL`과도 다르다(§5 A-3). 테스트를 만들지 않았고(실패 테스트로 두지도 않음) WO-209가 닫아야 한다.
- **TC-FR-WORK-03-08**은 "하위 자재·인력·장비 기록 포함 저장"을 요구하나 그 테이블·서비스는 WO-205/207/208(미완료)이다. 항목에 `materials/labor/equipment`가 오면 **조용히 버리지 않고 항목 오류 400 `not_supported`**로 돌려준다. 하위 기록 부분은 후속 WO 후 재확인 필요(§5 A-2).
- **TC-FR-WORK-04-08**은 기대값 `sync_status='CONFLICT'`가 DDL CHECK(`LOCAL_SAVED|SYNC_PENDING|SYNCED|SYNC_FAILED`)·ADR-0148·API 명세(`SYNC_FAILED`)와 다르다. 승인된 ADR/DDL 기준(`SYNC_FAILED` + `sync_conflict_data`)으로 작성·통과(§5 A-1).

수정 가능 경로 밖 수정 0건(WO 파일 진행 로그·이 RESULT·`reports/` 제외). 커밋·푸시·설치·git 되돌리기 0건, 운영 farm_db public 접근 0건(임시 스키마 `test_<hex>`만), `.env` 값 비기록, DDL·ADR·매트릭스·케이스 변경 0건. 병렬 WO-205·211 경로(`material*`, `work_plan`, worker, notification)는 import 외 수정 없음.
테스트 먼저: `reports/junit-first-WO-204.xml` = 구현 전 **106 실패, 2 통과**(통과 2건은 401·"다른 기록용 sync 경로 없음").

## ② 변경 파일
- 코드: `backend/app/modules/work_log_sync/{__init__,schemas,service,router}.py`(모듈 자동 등록, `main.py` 변경 없음)
- 테스트: `tests/backend/integration/work_log_sync/{conftest,sync_tcmark,test_sync}.py` (팩토리 신규 파일 없음, 기존 `RowFactory` 사용)
- 기타: `docs/orchestration/wo/WO-204.md` 진행 로그, 이 RESULT, `reports/junit-first-WO-204.xml`·`junit-it-work_log_sync.xml`·`junit-it-work_log_sync-with-qa.xml`

## ③ 실행 명령과 최초 실행 결과
1. 구현 전: `python -m pytest tests/backend/integration/work_log_sync -p no:cacheprovider -q --junitxml=reports/junit-first-WO-204.xml` → 106 failed, 2 passed (404/405: 라우트 없음).
2. 구현 직후 첫 실행: 108건 중 3건 실패 — **모두 테스트 쪽 오류**(구현 불변): (a) 팩토리가 돌려준 문자열 UUID를 `authorize`에 넘김(서비스 수준 경쟁 테스트, 2회 수정), (b) 마감 월 테스트가 `tc` 2개 파라미터에서 같은 농가·월을 공유해 두 번째 실행이 마감 상태였음(월을 파라미터별로 분리), (c) `target_unit` 없는 팩토리 계획으로 단위 단언(단위 지정 계획으로 수정).
3. WO 검증 명령: `python -m pytest tests/backend/integration/work_log_sync -p no:cacheprovider --junitxml=reports/junit-it-work_log_sync.xml` → **108 passed, 0 failed, 0 skipped**(약 14초). 경쟁 테스트 포함 전체를 3회 더 반복해 모두 통과(안정성 확인).
4. 영향 범위: `pytest tests/qa/test_route_lint.py tests/qa/test_permission_matrix.py tests/backend/integration/{work_log,work_plan,crop_cycle} tests/backend/unit/work_log` → 301 passed, 3 failed. 3건은 WO-203 RESULT와 같은 내 경로 밖 원인: 알림 라우트 R3 6건(WO-211), `crop_cycle_id` 해석기 미등록 2건(qa). 출력에 `work-logs/sync` 위반 없음(권한 선언 있음, `?farm_business_id=` 수용). 회귀 없음.
5. `ruff check backend/app/modules/work_log_sync tests/backend/integration/work_log_sync` → All checks passed. `mypy backend/app/modules/work_log_sync` → Success. 전체 `ruff check backend`는 9건 오류(병렬 WO-205 `modules/material_usage` 줄 길이, 내 경로 밖), 전체 `mypy backend/app`는 오류 0(136 파일).

## ④ TC 통과표
| FR | TC-ID | 결과 |
|---|---|---|
| FR-WORK-03 | 03-01 (FO·FM·FW 정상, `work_log` 별칭, 계획 완료·작형 시작·감사·FW 금액 비노출) | PASS |
| FR-WORK-03 | 03-02 (봉투 9종 400, 항목 19종 항목 오류, 업무 규칙 7종) | PASS |
| FR-WORK-03 | 03-03 (SM·AM·CO·SA 403, 타 농가·`?farm_business_id`·미배정 FW·무토큰·멤버십 없음, 일부 범위 밖 항목은 항목 403) | PASS |
| FR-WORK-03 | 03-08 (항목별 결과·요약, 여러 작형, 마감 월 항목 409) | **부분 PASS** — 하위 자재·인력·장비 저장 미지원(§5 A-2) |
| FR-WORK-04 | 04-01, 04-02, 04-03 | PASS (03-xx와 동일 엔드포인트) |
| FR-WORK-04 | 04-07 (재전송 DUPLICATE·새 행 0, 키 구성 5요소, 취소 행 키 점유, 배치 내 중복, 8스레드 경쟁 중복 0, 반대 순서 교착 없음, 6연결 서비스 경쟁) | PASS |
| FR-WORK-04 | 04-08 (SYNC_FAILED + `sync_conflict_data`, 덮어쓰기 없음, 안정적 재전송, 취소 행, 검토 큐 목록, 검증 실패는 충돌 아님, 마감 월 쓰기 거부) | PASS (상태명은 §5 A-1) |
| FR-WORK-04 | 04-09 | **미구현 — WO-209 이월**(§5 A-3) |

추가(비 TC) 검증: 서버 소유 필드(`sync_status`, `user_id`, `sync_conflict_data`) 본문 400, 다른 기록용 동기화 경로 없음(ADR-0065), 작형 CLOSED/CANCELLED/FAILED 항목 409, 100건 상한(101건 400).

## ⑤ 설계 공백·불일치 (가정 포함) — 메인 세션이 PENDING_DECISIONS에 올릴 것
### A. 케이스 ↔ 명세 불일치 (qa 정정 요청, 원문 보존)
1. **TC-FR-WORK-04-08 "sync_status='CONFLICT'"**: DDL 001 CHECK·013 CHECK(`sync_conflict_data`는 `SYNC_FAILED`에서만), API 명세, ADR-0148이 모두 `SYNC_FAILED`다. 항목 결과의 `status`가 `CONFLICT`일 뿐 DB 상태는 `SYNC_FAILED`. qa: 기대값을 "sync_status='SYNC_FAILED', 항목 결과 CONFLICT"로 정정.
2. **TC-FR-WORK-03-08 "하위 자재·인력·장비 기록 포함 저장"**: 해당 테이블 소관 WO-205/207/208이 병렬·후속이고 이 WO는 그 모듈을 import할 수 없다. 현재는 항목 400 `not_supported`. WO-205·207·208 완료 뒤 후속 WO(또는 WO-209)에서 하위 기록 동기화(API 명세 §5 정정 ADR-0095: 각 하위 항목 `client_temp_id`)를 추가해야 한다.
3. **TC-FR-WORK-04-09**: `resolution:'SERVER'|'CLIENT'` 와 API 명세·ADR-0148 `KEEP_SERVER|KEEP_LOCAL` 불일치. 엔드포인트 소관은 WO-209(MASTER_PLAN). qa: 값 정정 및 WO-209로 케이스 재지정. 이 WO는 `sync_conflict_data`를 `{field:{local,server}}`로 쓰고 `GET /work-logs?sync_status=SYNC_FAILED` 목록에 나오게 하는 데까지만 했다.
4. **TC-FR-WORK-03-01/02 본문 예 `{work_log: '테스트'}` 와 TC-03-08 `{items:[...]}`**: 케이스 안에서도 이름이 둘이다. 정규 이름 `items`, 별칭 `work_log`(API 명세 표기 "work_log[]")를 모두 받는다(둘 다 보내면 400). 문자열 `'테스트'`는 배열이 아니므로 400이다(TC-03-01의 "2xx"와 충돌 → 본문 예를 유효 항목 배열로 정정 필요).
5. 응답 형태: 명세에 응답 모양이 없어 `{results:[{index, client_temp_id, status, work_log_id, sync_status, work_log, conflict_fields?, sync_conflict_data?, error?}], summary:{total,synced,duplicate,conflict,error}}`로 정의했다(항목 `status` = `SYNCED|DUPLICATE|CONFLICT|ERROR`, 오류는 `error:{status_code,error_code,message,field_errors}`). 프런트(WO-223)가 이 형태를 쓴다.

### B. 설계 공백 (보수적 기본값, 결정 필요)
1. **충돌 정의**: 멱등 키가 `client_temp_id`를 포함하므로 **키가 같은데 내용이 다른 경우만 충돌**로 본다. 비교 필드: `work_plan_id, is_exception_work, category, details, actual_qty, actual_unit, extra_data`(수량만 보내고 단위를 생략하면 서버 저장 단위와 비교). 키와 내용이 같으면 `DUPLICATE`, 내용이 다르면 `CONFLICT`(서버가 먼저 수정했는지와 무관 — 기준 버전이 없으므로 보수적으로 덮어쓰지 않음). **WO 본문 4항의 "같은 사용자·작형·작업일·작업유형, 다른 임시ID, 내용이 다른 기존 기록"은 충돌로 보지 않고 별개 기록으로 저장**한다. 같은 날 같은 작업을 두 번 정당하게 기록할 수 있고(키에 임시ID가 있음), 충돌로 분류하면 두 번째 기록부터 모두 검토 큐로 가며 `{local, server}`를 둘 서버 행도 정해져 있지 않다. 이를 충돌로 바꾸려면 결정(ADR)이 필요하다.
2. **취소된 기록**: 같은 키·같은 내용은 `DUPLICATE`(최초 결과, `cancelled_at` 표시), 다른 내용이면 `CONFLICT`로 취소된 행에 `sync_conflict_data` 기록(목록은 취소 일지를 빼므로 `GET /work-logs/{id}`로만 보임). 취소 행의 해결 방법은 WO-209가 정해야 한다.
3. **마감 월**: 새 항목은 항목 409 `CLOSED_PERIOD`(재오픈 안내, 행 생성 없음). 같은 내용 재전송은 쓰기가 없으므로 마감 월에서도 `DUPLICATE`. 마감 월·시즌의 기존 기록에 **다른 내용**을 재전송하면 충돌 표시도 쓰기이므로 `CLOSED_PERIOD`로 거부(충돌 데이터 미보존 — 클라이언트는 로컬 값을 가진 채 SYNC_FAILED).
4. **권한 오류 처리**: 항목 일부가 범위 안이면 범위 밖 항목은 항목 오류 403(나머지 처리), **검사에 도달한 항목이 전부 범위 밖이면 요청 전체 403**(TC-03-03 대응, 쓰기 없음). 미존재 작형 = 타 계정 작형 = 403. FIELD_WORKER는 배정 작형만(해지된 배정 불가).
5. **한도·형식**: 한 요청 1~100건(명세에 한도 없음 — 보수적 상한). 항목 검증 오류(필수 누락·형식·서버 소유 필드·`client_temp_id` 누락)는 요청 400이 아니라 **항목 오류 400**(한 항목이 다른 항목을 막지 않음, ADR-0085 "4xx는 클라이언트가 SYNC_FAILED로 보관"). 봉투 위반(`items` 없음·빈 배열·배열 아님·객체 아닌 항목·알 수 없는 최상위 키·둘 다 지정)은 400 `VALIDATION_FAILED`. 처리된 요청은 모두 200(생성도 200).
6. **항목별 커밋**: 한 항목 = 한 트랜잭션(`sync_items`는 다른 서비스와 달리 항목마다 commit). 항목 단위 실패 격리와, 어드바이저리 락(`pg_advisory_xact_lock`, 키 해시) 조기 해제로 반대 순서 배치의 교착 방지가 이유다. 비정상 예외는 500으로 전파(이미 커밋된 항목은 재전송 시 DUPLICATE).
7. **DB 유일 제약**: DDL 25 `uq_work_log_sync_key`는 백스톱으로 쓰고(IntegrityError → 재조회 → DUPLICATE) 어드바이저리 락만으로도 안전하게 동작한다. `ON CONFLICT` 인덱스 추론을 쓰지 않아 인덱스가 없는 스키마에서도 오류가 나지 않는다. 본 WO 테스트는 DDL 25가 있는 임시 스키마(001·004~025)에서 수행했다.
8. **충돌 표시의 쓰기 범위**: `sync_status`·`sync_conflict_data`만 갱신(`updated_at/updated_by` 불변, 정정이 아니므로 `work_log_history` 미기록), `audit_log` `UPDATE` 1건(전/후 값·사유). 같은 충돌 재전송은 쓰기·감사 0건.
9. **생성 로직 중복**: `work_log.service.create_log`가 공개 함수가 아니고(RESULT-WO-203) PD-33상 내부 import를 하지 않아, 같은 규칙(작형 상태·마감·작업코드·계획 연결·수량·단위·감사·계획 완료·작형 시작)을 `work_log_sync/service.py`에 **복제**했다. 드리프트 위험이 있다.

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- **공유 파일 변경 요청(권장)**: `backend/app/modules/work_log/__init__.py`의 `__all__`에 `create_log`(트랜잭션을 호출자가 관리하는 형태)와 항목 스키마를 공개하고, 동기화가 이를 호출하도록 리팩터링(중복 제거, 9번). 라우트 린터 허용 목록 요청 없음.
- **World.ids 해석기 목록**: `POST /work-logs/sync`는 **경로 파라미터가 없다** → 새 해석기 없음. 쿼리 `?farm_business_id=`는 허용(하네스 작형의 농가와 같을 때 통과, 다른 농가 403). 본문 `{}`는 400이므로 허용 역할의 `not in (401,403,404,500)` 검사를 통과한다. 유효 본문 예: `{"items":[{"client_temp_id":"<uuid>","crop_cycle_id":"<하네스 작형>","work_code_id":"<work_code 행 id>","log_date":"2027-05-10"}]}` (FIELD_WORKER는 하네스가 `assign_field`한 작형만).
- **공개 서비스 함수(`app.modules.work_log_sync.__all__`)**: `sync_items(conn, ctx, raw_items) -> list[dict]`(항목마다 commit, 위 응답 항목 모양), `parse_envelope(body) -> list`. 다른 모듈이 아직 호출하지 않는다.
- **WO-209**: `resolve-conflict`는 `work_log.sync_conflict_data = {field:{local,server}}`(JSON, 수량은 숫자)를 읽어 `KEEP_LOCAL`이면 필드별 반영·`work_log_history`, 어느 쪽이든 `sync_status='SYNCED'`·`sync_conflict_data=NULL`. 취소 행·마감 월 행의 충돌 처리는 §5 B-2·B-3.
- **WO-223(프런트)**: 요청 `{items:[SyncItem]}`(SyncItem = `POST /work-logs` 본문 + 필수 `client_temp_id`). 항목 `ERROR`+`status_code` 4xx는 재시도 금지·SYNC_FAILED 표시(ADR-0085), 5xx·네트워크 오류만 재시도. `CONFLICT`는 서버가 이미 `SYNC_FAILED`로 표시했다. 사진은 로그 id를 받은 뒤 WO-210 엔드포인트로 별도 업로드.

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션. JUnit: `reports/junit-first-WO-204.xml`(구현 전), `reports/junit-it-work_log_sync.xml`(108 통과), `reports/junit-it-work_log_sync-with-qa.xml`(영향 범위 301 통과·3 실패는 위 qa/타 WO 사유).

## ⑧ 남은 일
- WO-209: TC-FR-WORK-04-09(resolve-conflict, 값 정정 포함). qa(WO-216): 케이스 정정 A-1·A-3·A-4, 03-08 하위 기록 부분 재확인.
- 메인: B-1(충돌 정의), B-2~3(취소·마감 월), B-5(한도 100·응답 모양), 9(create_log 공개 요청)를 PENDING_DECISIONS에 기록.
- 하위 기록 동기화(materials/labor/equipment): WO-205·207·208 완료 후 추가 WO 필요.

## §WO-204b — 생성 규칙 중복 제거 (공개 `work_log.create_log` 호출로 교체)
- **변경**: `backend/app/modules/work_log_sync/service.py`의 `_create`가 복제하던 등록 규칙(작형 상태·마감·작업코드·계획 연결·수량/단위·INSERT·감사·계획 완료·작형 시작)을 제거하고 `app.modules.work_log.create_log(conn, ctx, item)`를 호출한다. 동기화의 멱등·충돌·항목별 트랜잭션·advisory lock·DUPLICATE/CONFLICT 로직은 그대로다. `create_log`가 키 중복으로 거부하는 409 `CONFLICT`(필드 `client_temp_id`)는 `None`으로 바꿔 기존 행 재조회 경로(DUPLICATE/CONFLICT)로 보낸다(DDL 25 백스톱). 사용하지 않게 된 import(`transition_status`, `complete_plan`, `get_work_plan`, `IntegrityError`)와 상수 정리. 테스트 파일·`work_log/service.py`·타 WO 경로 수정 0건.
- **공개 함수 시그니처 관련 요청(선택)**: `create_log`의 `body` 타입이 비공개 `schemas.WorkLogCreate`이고 `create_log`는 본문의 속성만 읽으므로, `SyncItem`을 `cast(Any, item)`으로 넘기는 덕타이핑 호출을 쓴다(동작 동일, mypy 통과). 타입을 `Protocol`로 공개하면 cast를 없앨 수 있다. 필수 아님.
- **검증(재실행)**: `work_log_sync` 108 + `work_log`·`work_plan`·`crop_cycle` 통합 + `tests/backend/unit/work_log` + qa 린터·매트릭스 → **409 passed, 3 failed**(3건은 기존과 동일한 경로 밖 원인: 알림 라우트 R3, `crop_cycle_id` 해석기 2건). 동기화 폴더 108건은 추가 2회 반복에서도 통과(경쟁 테스트 포함). 회귀 0. JUnit `reports/junit-it-work_log_sync-204b.xml`. 본인 경로 `ruff check` 통과, `mypy backend/app/modules/work_log_sync` 오류 0.
- §5 B-9(생성 로직 중복)와 §6의 공유 파일 변경 요청은 이로써 해소.

## §WO-204c — 하위 기록(자재·인력·장비) 동기화 (ADR-0175, DDL 27)
**판정: PASS (자기 보고).** TC-FR-WORK-03-08이 하위 기록 포함 케이스까지 **완전 통과**(앞의 "부분 PASS" 메모 해소, §5 A-2 해소).
- **구현**: `work_log_sync/subrecords.py` 신설, `service.py`·`schemas.py` 수정. 항목은 선택 `materials[]`·`labor[]`·`equipment[]`(각 행 = 해당 모듈 등록 본문 + 필수 `client_temp_id`)를 가질 수 있다. 일지와 모든 하위 기록은 **한 항목의 한 트랜잭션**(advisory lock 유지)에서 처리하고, 하나라도 실패하면 항목 전체 롤백·항목 오류(일지·투입·비용·재고 행 0, `not_supported` 400 제거). 하위 기록은 공개 함수 `material_usage.create_usage`·`labor.create_labor_usage`·`equipment.create_equipment_usage`로 생성(각 모듈의 규칙·비용·재고 연쇄 그대로), 자재는 생성 직후 `material_stock.notify_after_decrease(delta=-quantity)`(WO-206b 규칙; 같은 트랜잭션). 항목별 하위 권한(MATERIAL/LABOR/EQUIPMENT_CREATE)을 일지 계정으로 다시 확인(없으면 항목 403, 전체 롤백).
- **멱등·충돌(하위)**: 키 `(work_log_id, client_temp_id)`. 이미 있으면(취소·0 정정 행 포함) 최초 행·`DUPLICATE`, 보낸 값이 저장 값과 다르면 `CONFLICT`(서버 행 불변) — 충돌 필드는 일지의 `sync_conflict_data`에 `"<kind>[<client_temp_id>].<field>": {local, server}`로 기록하고 일지는 `SYNC_FAILED`(같은 충돌 재전송은 쓰기 0). 같은 일지 재전송에 새 하위 `client_temp_id`가 추가되면 새 것만 생성(`SYNCED`). 응답 항목에 `sub_records: {materials|labor|equipment: [{client_temp_id, status, usage_id}]}` 추가. 항목 상태: 일지 또는 하위 신규 생성 있음=`SYNCED`, 전부 기존·동일=`DUPLICATE`, 값 차이=`CONFLICT`.
- **타 모듈 변경 0건**: `client_temp_id`는 공개 함수 확장 없이 생성 직후 같은 트랜잭션에서 `UPDATE <usage 테이블> SET client_temp_id`로 기록한다(요청서가 허용한 "선택 인자 추가"는 쓰지 않음). 더 깔끔한 대안은 각 `create_*`에 선택 인자 `client_temp_id`를 두는 것(요청 아님, 필수 아님).
- **DDL 27 테스트**: `tests/backend/db/test_db_schema_cases.py` TC-DB-01 기대값 001·004~027(`range(4, 28)`, 표 수 78 유지), TC-DB-08 강제 재적용에 DDL 27(`error_rolled_back`, 스키마·행 수 불변) 추가, 신규 `tests/backend/db/test_db_ddl27.py`(열 3개 NULL 허용 text, 부분 유일 인덱스 3개 정의, 같은 키 중복 거부·다른 키/다른 일지/NULL 허용, 키 점유 유지). DDL 파일·운영 DB 변경 0건.
- **새 테스트**: `tests/backend/integration/work_log_sync/test_sync_subrecords.py` 20건(하위 3종 일괄 저장·비용·재고 차감·`client_temp_id` 기록, 같은 종류 여러 건, 재전송 DUPLICATE·비용/재고 중복 0, 새 하위 추가, 다른 일지의 같은 임시 ID, 0 정정 행의 키 점유, 값 차이 충돌과 서버 행 불변, 하위 실패 시 전체 롤백·재전송 가능, 모듈 규칙 위반 항목 오류, 하위 형식 오류 7종 경로 포함 400, 배열·중복·51건 상한 400, 마감 월 하위 생성 롤백, 재고 부족 알림 1회(소유자·매니저), 6스레드 경쟁에서 일지·하위 각 1건, 시간 입력 인력 재전송이 거짓 충돌 아님). 기존 `test_sub_records_are_not_supported_yet_and_say_so`는 새 동작에 맞춰 삭제.
- **실행**: `work_log_sync` **128 passed**(`reports/junit-it-work_log_sync-204c.xml`). 영향 범위(`work_log_sync`·`work_log`·`material_usage`·`labor`·`equipment`·`work_log_edit`·`work_plan`·`crop_cycle` 통합 + `tests/backend/db` + qa 린터·매트릭스) → **832 passed, 3 failed**(`reports/junit-it-work_log_sync-204c-impact.xml`); 3건은 이전과 같은 경로 밖 원인(qa 린터 R3 알림 라우트, `crop_cycle_id` 해석기 2건). `tests/backend/db` 63 passed. `ruff check backend tests` All checks passed(전체), `mypy backend/app` 오류 0(168 파일), 본인 경로 ruff·mypy 오류 0.
- **가정(새로)**: 하위 종류당 항목당 최대 50건; 하위 비교는 보낸 필드 중 저장된 API 뷰에도 있는 평면 필드만(중첩 비료·농약 상세, 서버가 채우는 `equipment_name` 제외); 하위 값 차이는 서버가 먼저 수정했는지와 무관하게 충돌(일지 규칙과 동일); 새 일지에서는 충돌이 생길 수 없다. 사진 하위 기록은 범위 밖(WO-210).
