# QA-WO-216 — W2 백엔드 독립 검증: 재실행·보안/정합 리뷰·케이스 정정·하네스 갱신 (2026-11-20)

## 판정
**조건부 PASS.** 백엔드 전체 재실행(2,858건)에서 앱 결함으로 분류된 실패는 **0건**이고, 구현 자기 보고의 통과 주장(WO-201~211 + 204b·204c·206b·207b)은 재현됐다. 실패 3건은 전부 `tests/qa` 하네스(W2 라우트용 해석기·허용 목록 미등록)였고 이 WO 에서 해소했다. 다만 qa 가 추가로 찾은 **결함 12건(QA-D-041~052: Medium 6, Low 2, Info 4)** 중 **QA-D-041(FIELD_WORKER 에게 단가·표준일당 값이 동기화 충돌 응답으로 노출)은 프런트 W2 착수 전 수정을 권고**한다(WO-223 이 sync 응답을 그린다). 현재 `tests/backend/db` 의 TC-DB-06-IT 는 qa 가 가드를 강화한 결과 **의도적으로 FAIL**이며(QA-D-043, backend 가 한 곳을 복원하면 통과) 그 외 모든 테스트는 통과한다. 3회 FAIL WO 없음. W2 BE 42 FR 의 BE 케이스 255건은 모두 통과(정정 전 2건 무태그를 qa 독립 테스트로 채움).

## 직접 실행한 명령과 최초 실행 결과 (재시도 없음)
| 명령 | 결과 |
|---|---|
| `python -m pytest tests/backend/unit tests/backend/integration tests/backend/db tests/qa -p no:cacheprovider --junitxml=reports/w216/junit-be-first.xml` | **2858건: 2855 passed, 3 failed, 0 skipped, 0 xfail**, 1,383.9 s(23분). 로그 `reports/w216/pytest-first.log` |
| `python -m ruff check backend tests` | All checks passed |
| `python -m mypy backend/app`(루트) | Success: no issues found in 168 source files |
| `cd backend && python -m mypy app`(**CI 와 같은 위치**) | **3 errors**(unused type: ignore) → QA-D-045 |
| `python -m pytest tests/qa/test_permission_matrix.py tests/qa/test_route_lint.py`(하네스 갱신 후 첫 실행) | 23건 중 22 통과·1 실패(`junit-qa-harness-first.xml`: 사진 취소가 작성자 한정이라 FO·FM 이 "허용 역할"로 기대돼 어긋남 — 하네스 한계) → 역할별 본인 사진 행 해석기 추가 후 23/23 통과(`-second.xml`) |
| `python -m pytest tests/qa/test_w2_gate.py`(신규) | 첫 실행 1 실패(내 테스트 오류: 금액 키 정규식이 `unit_price_type`·`paid_yn`·KPI `*_rate_pct` 를 오탐), 이후 수정·반복. 마지막 5회차: **19 passed, 1 xfailed**(QA-D-041), W1 후속 확인 테스트 1건을 더해 최종 20 passed·1 xfailed. `junit-qa-w2gate-first~fifth.xml`, 내 테스트 오류로 실패한 TC 주장 실행 1회는 판정 오염 방지로 `reports/w216/qa-tc-first-qa-test-bug.xml`(junit* 패턴 밖)로 옮겼다(삭제 아님) |
| `python -m pytest tests/qa tests/backend/db -p no:cacheprovider`(마지막 확인) | 128건: 126 passed, 1 xfailed, **1 failed(TC-DB-06-IT, 의도적 red, QA-D-043)** `junit-qa-db-final2.xml`(최종) |
| `python -m app.db.sweep`(루트·backend 양쪽) | orphan test_* schemas: **0** |
| `python scripts/trace_check.py` → `--write` → `trace_render.py` → `trace_render.py --check` | Core 결함 4건(QA-D-046: 정의되지 않은 TC-ID 마커 4개), 뷰 일치 |

### 최초 실행 실패 3건 분류
| 테스트 | 원인 분류 | 처리 |
|---|---|---|
| `test_permission_matrix::test_every_guarded_route_allows_exactly_the_seeded_roles` | **하네스**(`crop_cycle_id` 해석기 미등록 — RESULT-WO-201~211 이 예고) | `World.ids` 11개 해석기 등록 |
| `test_permission_matrix::test_farm_outsider_is_refused_on_every_guarded_route` | **하네스**(같은 원인) | 〃 |
| `test_route_lint::test_no_lint_violation_on_registered_routes` | **하네스**(`/me/notifications` 등 6개 라우트가 R3 허용 목록에 없음) | 허용 목록 6개 + 사유 |
케이스 모순 0건·진짜 결함 0건(실패 기준). 결함은 아래 독립 리뷰에서 나왔다.

## 1. 구현 주장 대조
RESULT 별 통과 주장(41·42·… 케이스 통과)이 JUnit 에 모두 존재·통과했다. W2 BE 42 FR 의 BE 케이스 **255건 전부 통과**. 단 정정 전 **2건은 무태그**였다: `TC-FR-WORK-04-09(IT)`(resolve-conflict 를 WO-209 가 WORK-06-09~11 로만 태그), `TC-FR-EQUIP-06-06(IT)`(코드 7종 조회 테스트 없음). qa 가 독립 테스트 2건(`test_administrator_resolves_a_sync_conflict_either_way_and_everyone_else_is_refused`, `test_equipment_type_codes_are_the_seven_details_under_the_two_classes`)으로 채워 통과시켰다.

## 2. 독립 보안·정합 리뷰 결과 (재현 = 코드 실행, 리뷰 = 읽기)
| 영역 | 결과 | 근거 |
|---|---|---|
| 일괄 동기화 멱등·경쟁 | **통과** [재현] | 6스레드 동시 재전송 = 일지 1·투입 각 1·원가 3·SYNCED 1건(`test_parallel_resends...`). advisory lock + DDL 25/27 유일 인덱스(리뷰) |
| 충돌 보존 | **통과** [재현] | 같은 키·다른 내용 = SYNC_FAILED + `{field:{local,server}}`, 서버 값 불변, 새 행 0(`test_sync_conflict_keeps_both_values...`) |
| 하위 기록 실패 롤백 | **통과** [재현] | 장비 코드 오류 → 일지·투입·원가 0(`test_failed_sub_record_rolls...`) |
| 일지 취소 연쇄·부분 실패 롤백 | **통과** [재현] | 연쇄 마지막 단계(장비)에 실패 주입 → 일지·자재 수량·원가·재고·계획 상태·이력·감사 모두 불변, 재시도 시 전부 취소+계획 PLANNED 복귀(`test_work_log_cancel_cascade_is_all_or_nothing`) |
| 원가 1행 규칙(ADR-0110 §3)·이중 집계 | **통과** [재현] | 자재·인력(유급)·장비 각 1행 MANAGEMENT, 정정 후에도 1행, 취소 후 살아 있는 행 0(`test_one_cost_row_per_usage...`). W3 집계 주의(인력 현금 기준은 `labor_usage.cash_cost_amount`)는 RESULT-WO-207b 메모대로 |
| 마감 가드 | **통과** [재현] | 마감 월 13건·마감 시즌 9건의 쓰기 호출이 모두 409 CLOSED_PERIOD + "재오픈" 안내, 데이터 불변, 다른 달은 허용 |
| 재할당 ↔ 일지 작성자 | **통과** [재현] | 실행된 계획 재할당 409, 일지 작성자·이력 불변, 미실행 계획은 `work_plan_history` 에만 기록 |
| 일지 정정 증적(ADR-0045) | **통과** [재현] | 변경 전후·편집자·시각·사유 `work_log_history` + `audit_log`(actor_role·전후값·사유), 사유 없음 400, 타인 일지 403 |
| FW 금액·원가 노출(응답 본문) | **결함 1건** | FW 가 호출하는 20개 응답의 키 스캔 통과, 그러나 sync 충돌 맵이 값을 노출(**QA-D-041**) |
| IDOR·존재 오라클·ASSIGNED_FIELDS | **통과** [재현] | 타 농가·미배정 FW 에 대해 실제 id 와 미존재 id 가 같은 403, `GET /files`·사진 취소 경로의 타 일지 photo 404, 하네스 IDOR 점검에 W2 id 9종 포함 |
| 사진 | **통과** [재현] | gif 415·위장 PDF/스크립트 415·11MB 413·빈 파일 400·잘못된 채널 400, 6번째 409(PHOTO_LIMIT)·PC 4번째 409(PC_PHOTO_LIMIT), 8스레드 동시 업로드 정확히 5장, GPS EXIF 제거, 응답에 저장 키 없음, 취소 사진 404·슬롯 반환 |
| 알림·푸시 | **결함 2건** | 구독 값·VAPID 비공개키는 응답·`audit_log`·`access_log` 에 없음 [재현], 외부 네트워크 호출 코드는 `webpush` 어댑터뿐 [리뷰]. 단 endpoint 호스트 무제한(**QA-D-042**), DELETE 가드 회피(**QA-D-043**) |
| `crop_cycle_id` 채번·불변 | **통과** [재현] | 8스레드 동시 생성 = 서로 다른 순번 8개·500 없음, 핵심 속성 PATCH 400·DB 직접 UPDATE 거부(트리거), 종결 상태 복귀 409, 이력·감사(`entity_ref`) |
| 감사 로그 | **통과** | `entity_ref`(작형), 평문 비밀 부재(푸시 값 검색) |
| SQL 바인딩 | **통과** [리뷰] | 모든 `text(f"…")` 보간은 코드가 고정한 열 이름뿐(`PATCH_FIELDS`·`EDITABLE_FIELDS`·상수 열 목록) |
| 물리 삭제 경로 | 1건 | 앱 코드의 DELETE 는 idempotency sweep 과 푸시 해제 라우트뿐, 후자는 가드 회피 형태(QA-D-043) |
| 성능 | **결함 1건** | `cost_log(source_table, source_id)` 인덱스 없음(**QA-D-048**), 목록 무페이지(QA-D-049 Info) |
| FW 입력 신뢰 | **결정 필요** | FW 가 보낸 단가·일당이 원가에 반영(**QA-D-047**) |

## 3. 케이스 정정 (`docs/traceability/test_cases.csv` 해당 행만, 1,570건 불변, CRLF·BOM 유지, `gen_test_cases.py --force` 미사용)
정정 **49행**(Corrected 45·Redefined 4 — 아래 표) + PD-17 화면 재지정 **27행**. 원문은 부록 A·B. 스크립트: `results/QA-WO-216-case-corrections.py`, `results/QA-WO-216-pd17-retarget.py`(`--dry` 지원).

| 구분 | TC | 요지 |
|---|---|---|
| 상태 코드 | CYCLE-05-06·05-07 | 겹침 409, 합 초과 409, 자기 면적 초과 422(반개구간 기준 명시) |
| 상태 코드 | PLAN-02-12 | 후보 아님 400 → 422 UNPROCESSABLE |
| 상태 코드 | MATERIAL-05-06 | 4종 외 400 → 422 |
| PATCH 부분 수정(ADR-0166 선례) | CYCLE-07-02, PLAN-02-03(단계 ①), WORK-06-02·07-02, MATERIAL-07-02, EQUIP-07-02, LABOR-05-02 | 필드 생략 2xx·사유/형식 위반 400, 수량 0 정정은 취소(200) |
| POST 필수 필드 | WORK-01-02·02-02·PLAN-03-02, PLAN-01-02, MATERIAL-01-02·02-02·05-02, EQUIP-01-02·05-02·06-02, LABOR-01-02 | 필수 목록·작형 ID 문자열·시간/면적/일수 둘 중 하나·코드 누락 422 |
| 동기화 | WORK-03-01·03-02·04-02·03-08, WORK-04-08, WORK-04-09 | 본문 `items`(별칭 `work_log`), 저장 상태 `SYNC_FAILED`(항목 결과만 CONFLICT), resolution `KEEP_SERVER|KEEP_LOCAL`, 관리자는 FO·FM |
| 해결 API | WORK-06-09·06-10·06-11 | FW 403, 허용값, **reason 선택(ADR-0148; 구현은 필수 → QA-D-044)** |
| 조회·재고 | WORK-02-07, WORK-06-05 | 하위 기록 조회는 각 엔드포인트, 재고 복구는 순효과(방식은 ADR 필요, QA-D-051) |
| 사진 | WORK-10-04·10-15 | description 선택, gif 415·11MB 413·한도 코드·PC 3장 |
| 안전재고·재고 | MATERIAL-04-02·04-03·08-11·08-06·08-03 | 유효 본문, unit·txn_qty 필수, 키는 서버 생성, `min_qty=0` 유효 |
| KPI | PLAN-04-07 | 지연 정의(늦은 완료 + 예정일 지난 미완료)·분모 |
| 알림 | PLAN-06-05 | 권한 403 → 본인 것만·타인 404·무토큰 401(재정의) |
| 검증 화면 대상 | CYCLE-03-01·06-01 | FW 는 배정된 작형만 |
| W3 이월 | CYCLE-07-09, CYCLE-08-07 | W2 부분은 BE, profit-summary·판매·손익 부분은 W3 에서 **같은 TC-ID 로** 증명 전까지 FR-CYCLE-07·08 Done 보류 |
| 횡단 | LABOR-07-01 | REVIEW_REQUIRED 해소(PD-08) |
| W1 후속 요청 | MENU-01-15, AUTH-28-05 | 그룹 수 규칙 기반, 대표자 발급 화면·허용 역할 명시(재정의) |
약화(삭제·기대 완화)는 없다. 검증 대상이 **줄어든** 곳은 없고, W3 로 이월한 2건은 같은 케이스에 이월 사실과 완료 조건을 적었다. 정정 후 `trace_check --write` → `trace_render` → `trace_render --check` 일치.

### PD-17 화면 재지정 (27행) · 보류
근거: 화면설계명세서 Core v1.33 §1 "관련 FR" 열 + 각 화면 절의 FR 표기 + 변경 이력(v1.13·v1.15·v1.16·v1.30). 변경 목록은 부록 B. 보류: SCREEN 3행(`TC-FR-MATERIAL-07-06`, `TC-FR-LABOR-07-03`, `TC-FR-EQUIP-05-04` — 설계서에 FR 의 화면이 없음), OFFLINE 6행(`PLAN-04-06`, `PLAN-06-08`, `WORK-05-05`, `WORK-06-15`, `WORK-07-12`, `WORK-08-05` — 모바일 입력 화면이 없는 FR 이라 "오프라인 입력 보존" 골격이 맞지 않는데 설계서가 대안을 정하지 않음; WORK-09-04 는 W3). 푸시 구독 UI(SCR-NOTIF-M-02)·SCR-ACCOUNT-04-M 은 PD-10 보류라 케이스를 만들지 않았다.

## 4. tests/qa 하네스 갱신
- `route_lint.py`: `NO_PERMISSION_ROUTES` 에 `/me/notifications`(GET), `/me/notifications/{}/read`(PATCH), `/me/push-config`, `/me/push-subscriptions`(GET·POST), `/me/push-subscriptions/{}`(DELETE) 6개를 사유와 함께 등록(소유권 주장은 `test_me_routes_only_ever_touch_the_callers_own_rows` 가 검증). `DELETE_ALLOWED` 에서 id 없는 `DELETE /me/push-subscriptions`(API 명세 v1.17 폐기)를 제거. `GET /work-plans/overdue` 는 WORK_PLAN_VIEW 선언이라 불필요.
- `test_permission_matrix.py`: `World.ids` 에 `crop_cycle_id`, `work_plan_id`(담당자=FW), `work_log_id`(작성자=FW·FW 배정), `material_usage_id`, `labor_usage_id`, `equipment_usage_id`, `labor_rate_id`, `material_safety_stock_id`, `photo_id`(행; 파일 제공은 신규 테스트가 실제 업로드로 검증), `notification_id`, `subscription_id` 해석기 등록. 사진 취소는 모든 역할에서 작성자 한정이라(API 명세) 역할별 본인 일지·사진을 쓰는 `World.url(route, role=)` 추가. `FARM_OWNED_PARAMS` 에 W2 id 9종 추가(타 농가 id IDOR 점검 대상).
  결과: 유효한 모든 W2 라우트(`require_permission`/게이트 선언 라우트)가 7역할×라우트·타 농가 403·무토큰 401·IDOR 점검을 **실제 행 기반으로** 통과한다.
- `conftest.py`: `trace` 마커 등록. 신규 `test_w2_gate.py`(위 §2).
- `tests/backend/db/test_db_schema_cases.py`(강화만): TC-DB-06 가드에 예외 명시 + 우회 형태 탐지(QA-D-043).

## 5. 변경 파일
`tests/qa/{route_lint,test_permission_matrix,conftest}.py`(수정)·`tests/qa/test_w2_gate.py`(신규), `tests/backend/db/test_db_schema_cases.py`(가드 강화), `scripts/w2_fill_evidence.py`(신규), `docs/traceability/test_cases.csv`(76행)·`matrix.csv`(상태 열·Test_IDs 파생)·생성 뷰 2개, `docs/orchestration/DEFECTS.md`, `results/QA-WO-216*.{md,py}`·`RESULT-WO-216.md`·`w2_done_candidates.json`, `reports/`(gitignore; 구현자 자기 보고 JUnit 36개를 `archive-selfreports/` 로 이동).

---
# 부록 A — 정정 전 원문 (변경 전 Title/Preconditions/Steps/Expected/Spec_Ref/Status)
### TC-FR-CYCLE-05-06(IT) — 정정 (RESULT-WO-201 §5 A, API명세 Core §3 POST /crop-cycles("순번 중복·기간·면적 중복은 409, 구획 면적 초과 422"), ADR-0010·ADR-0174)
- 변경 전 Title: 동일 필지 내 작형 간 기간·면적 중복 검증
- 변경 전 Preconditions: 표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가
- 변경 전 Steps: 같은 필지·구획에 기간이 겹치는 두 번째 작형 등록
- 변경 전 Expected: 400/409(기간·면적 중복 사유 포함), 겹치지 않으면 201
- 변경 전 Spec_Ref: PRD v1.23 FR-CYCLE-05
- 변경 전 Status: Defined

### TC-FR-CYCLE-05-07(IT) — 정정 (RESULT-WO-201 §5 A, API명세 Core §3 POST /crop-cycles("순번 중복·기간·면적 중복은 409, 구획 면적 초과 422"), ADR-0010·ADR-0174)
- 변경 전 Title: 구획 지정 작형은 같은 구획 안에서만 중복 검증, 구획 면적 초과는 거부
- 변경 전 Preconditions: 표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가
- 변경 전 Steps: 구획 A(6,000㎡)에 기간이 겹치는 작형 2개(각 4,000㎡) / 구획 B에 같은 기간 작형
- 변경 전 Expected: A의 두 번째는 409/422(면적 합 초과), 구획 B는 201
- 변경 전 Spec_Ref: PRD v1.23 FR-CYCLE-05
- 변경 전 Status: Defined

### TC-FR-CYCLE-07-02(IT) — 정정 (RESULT-WO-201 §5 A-2, ADR-0166 선례(PATCH 누락 필드는 오류 아님), API명세 Core PATCH /crop-cycles/{id})
- 변경 전 Title: PATCH /crop-cycles/{id} — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {target_harvest_qty: 100.0, target_revenue_amount: 100000} 에서 ① 필수 필드를 하나씩 제거(target_harvest_qty, target_revenue_amount) ② 형식·범위 위반 값 대입(target_harvest_qty=-1 (또는 0); target_revenue_amount=-1)
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core PATCH /crop-cycles/{id}
- 변경 전 Status: Defined

### TC-FR-CYCLE-07-09(IT) — 재정의 (RESULT-WO-201 §5 A-3: GET /crop-cycles/{id}/profit-summary 는 W3(FR-PROFIT-08, WO-308) 소관이라 W2 에 없음)
- 변경 전 Title: 목표 미입력 작형의 편차는 '목표 미설정'
- 변경 전 Preconditions: 표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가
- 변경 전 Steps: 목표 없는 작형의 profit-summary 조회
- 변경 전 Expected: target_gap 대신 '목표 미설정' 표시(FR-PROFIT-08)
- 변경 전 Spec_Ref: PRD v1.23 FR-CYCLE-07
- 변경 전 Status: Defined

### TC-FR-CYCLE-08-07(IT) — 재정의 (RESULT-WO-201 §5 A-4: 수확·판매·정산·손익 API 는 W3 이후 WO)
- 변경 전 Title: 자동 생성되고 모든 영역에서 같은 식별자를 사용
- 변경 전 Preconditions: 표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가
- 변경 전 Steps: POST /crop-cycles 후 작업일지·비용·판매·손익 API에서 같은 crop_cycle_id 사용
- 변경 전 Expected: 별도 UUID 없이 같은 문자열로 전 API가 연결됨
- 변경 전 Spec_Ref: PRD v1.23 FR-CYCLE-08
- 변경 전 Status: Defined

### TC-FR-CYCLE-03-01(IT) — 정정 (RESULT-WO-201 §5 A-8, ADR-0168(FIELD_WORKER 는 배정된 작형만), 하네스는 이미 assign_field)
- 변경 전 Title: GET /crop-cycles/{id}/history — 권한 보유 역할이 정상 요청
- 변경 전 Preconditions: CROP_CYCLE_VIEW 권한(CROP_CYCLE_VIEW) 보유 역할 FO, FM, FW, SM, AM, CO, 필요한 선행 데이터 준비
- 변경 전 Steps: GET /crop-cycles/{id}/history 를 유효한 값으로 호출
- 변경 전 Expected: 2xx 응답. → `crop_cycle_history.*`
- 변경 전 Spec_Ref: API명세 Core GET /crop-cycles/{id}/history
- 변경 전 Status: Defined

### TC-FR-CYCLE-06-01(IT) — 정정 (RESULT-WO-201 §5 A-8, ADR-0168(FIELD_WORKER 는 배정된 작형만), 하네스는 이미 assign_field)
- 변경 전 Title: GET /crop-cycles — 권한 보유 역할이 정상 요청
- 변경 전 Preconditions: CROP_CYCLE_VIEW 권한(CROP_CYCLE_VIEW) 보유 역할 FO, FM, FW, SM, AM, CO, 필요한 선행 데이터 준비
- 변경 전 Steps: GET /crop-cycles 를 유효한 값으로 호출
- 변경 전 Expected: 2xx 응답. → `crop_cycle.*` / 실패·취소 작형도 상태값으로 조회됨(삭제 없음) **[v1.7]** G2 쿼리 추가: `crop_id`(작물 필터).
- 변경 전 Spec_Ref: API명세 Core GET /crop-cycles
- 변경 전 Status: Defined

### TC-FR-PLAN-02-12(IT) — 정정 (RESULT-WO-202 §5 A-1, API명세 Core §0.0.15 C("담당자는 현재 배정 행의 FIELD_WORKER·FARM_MANAGER, 그 밖은 422"))
- 변경 전 Title: 담당자 후보는 해당 작형 필지 배정자 중 FIELD_WORKER·FARM_MANAGER
- 변경 전 Preconditions: 표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가
- 변경 전 Steps: 배정되지 않은 사용자 / ACCOUNT_MANAGER 를 assignee로 지정
- 변경 전 Expected: 400 (후보 아님), 배정된 FIELD_WORKER는 200
- 변경 전 Spec_Ref: PRD v1.23 FR-PLAN-02
- 변경 전 Status: Defined

### TC-FR-PLAN-02-03(IT) — 정정 (RESULT-WO-202 §5 A-3, ADR-0166 선례, API명세 Core PATCH /work-plans/{id}(reason 없음))
- 변경 전 Title: PATCH /work-plans/{id} — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {planned_date: '2027-05-10', target_quantity: 100.0, expected_cost_amount: 100000} 에서 ① 필수 필드를 하나씩 제거(planned_date, target_quantity, expected_cost_amount) ② 형식·범위 위반 값 대입(planned_date='2027-13-40'; target_quantity=-1 (또는 0); expected_cost_amount=-1)
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core PATCH /work-plans/{id}
- 변경 전 Status: Defined

### TC-FR-PLAN-01-02(IT) — 정정 (RESULT-WO-202 §5 A-4·A-6, ADR-0050(작형 ID 는 UUID 가 아닌 문자열))
- 변경 전 Title: POST /work-plans — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {crop_cycle_id: '<uuid>', work_code_id: '<uuid>', planned_date: '2027-05-10', target_quantity: 100.0} 에서 ① 필수 필드를 하나씩 제거(crop_cycle_id, work_code_id, planned_date, target_quantity) ② 형식·범위 위반 값 대입(crop_cycle_id='not-a-uuid'; work_code_id='not-a-uuid'; p…
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core POST /work-plans
- 변경 전 Status: Defined

### TC-FR-PLAN-04-07(UT) — 정정 (RESULT-WO-203 §5 B-1, RESULT-WO-209 §5 B-11(STATE 후속 메모 44·55 자동 승인: 기한이 지난 PLANNED 는 지연에 포함))
- 변경 전 Title: 작업완료율·지연율·적기준수율 계산
- 변경 전 Preconditions: 표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가
- 변경 전 Steps: 계획 10건: 완료 7(적기 5·지연 2), 미완료 3 — 지연 기준은 예정일 초과
- 변경 전 Expected: 완료율 70%, 지연율 20%(분모 정의대로), 적기준수율 50%
- 변경 전 Spec_Ref: PRD v1.23 FR-PLAN-04
- 변경 전 Status: Defined

### TC-FR-PLAN-06-05(IT) — 재정의 (RESULT-WO-211 §5-1, API명세 Core §15 GET /me/notifications("본인 것만, 별도 Permission 없음"), TC-FR-PLAN-06-01 과의 모순)
- 변경 전 Title: GET /me/notifications — 권한 없는 역할·범위 밖 계정은 403
- 변경 전 Preconditions: 허용 역할 - / 거부 역할 FO, FM, FW, SM, AM, CO, SA
- 변경 전 Steps: 거부 역할과 다른 농가 소속 사용자로 호출
- 변경 전 Expected: 403 PERMISSION_DENIED (또는 데이터 범위 밖은 403/404), 데이터 변경 없음
- 변경 전 Spec_Ref: Permission매핑표 v1.11 · NFR-20
- 변경 전 Status: Defined

### TC-FR-WORK-01-02(IT) — 정정 (RESULT-WO-203 §5 A-2(is_exception_work 는 선택, 기본 false: TC-FR-WORK-01-07 최소 본문), ADR-0050(작형 ID 문자열))
- 변경 전 Title: POST /work-logs — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {crop_cycle_id: '<uuid>', work_code_id: '<uuid>', log_date: '2027-05-10', is_exception_work: '테스트'} 에서 ① 필수 필드를 하나씩 제거(crop_cycle_id, work_code_id, log_date, is_exception_work) ② 형식·범위 위반 값 대입(crop_cycle_id='not-a-uuid'; work_code_id='not-a-uuid'; log_d…
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core POST /work-logs
- 변경 전 Status: Defined

### TC-FR-WORK-02-02(IT) — 정정 (RESULT-WO-203 §5 A-2(is_exception_work 는 선택, 기본 false: TC-FR-WORK-01-07 최소 본문), ADR-0050(작형 ID 문자열))
- 변경 전 Title: POST /work-logs — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {crop_cycle_id: '<uuid>', work_code_id: '<uuid>', log_date: '2027-05-10', is_exception_work: '테스트'} 에서 ① 필수 필드를 하나씩 제거(crop_cycle_id, work_code_id, log_date, is_exception_work) ② 형식·범위 위반 값 대입(crop_cycle_id='not-a-uuid'; work_code_id='not-a-uuid'; log_d…
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core POST /work-logs
- 변경 전 Status: Defined

### TC-FR-PLAN-03-02(IT) — 정정 (RESULT-WO-203 §5 A-2(is_exception_work 는 선택, 기본 false: TC-FR-WORK-01-07 최소 본문), ADR-0050(작형 ID 문자열))
- 변경 전 Title: POST /work-logs — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {crop_cycle_id: '<uuid>', work_code_id: '<uuid>', log_date: '2027-05-10', is_exception_work: '테스트'} 에서 ① 필수 필드를 하나씩 제거(crop_cycle_id, work_code_id, log_date, is_exception_work) ② 형식·범위 위반 값 대입(crop_cycle_id='not-a-uuid'; work_code_id='not-a-uuid'; log_d…
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core POST /work-logs
- 변경 전 Status: Defined

### TC-FR-WORK-03-02(IT) — 정정 (RESULT-WO-204 §5 A-4, API명세 Core POST /work-logs/sync("work_log[]"))
- 변경 전 Title: POST /work-logs/sync — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {work_log: '테스트'} 에서 ① 필수 필드를 하나씩 제거(work_log) ② 형식·범위 위반 값 대입(work_log='' (빈 문자열))
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core POST /work-logs/sync
- 변경 전 Status: Defined

### TC-FR-WORK-04-02(IT) — 정정 (RESULT-WO-204 §5 A-4, API명세 Core POST /work-logs/sync("work_log[]"))
- 변경 전 Title: POST /work-logs/sync — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {work_log: '테스트'} 에서 ① 필수 필드를 하나씩 제거(work_log) ② 형식·범위 위반 값 대입(work_log='' (빈 문자열))
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core POST /work-logs/sync
- 변경 전 Status: Defined

### TC-FR-WORK-03-01(IT) — 정정 (RESULT-WO-204 §5 A-4)
- 변경 전 Title: POST /work-logs/sync — 권한 보유 역할이 정상 요청
- 변경 전 Preconditions: WORK_LOG_CREATE 권한(WORK_LOG_CREATE) 보유 역할 FO, FM, FW, 필요한 선행 데이터 준비
- 변경 전 Steps: POST /work-logs/sync 를 유효한 값으로 호출 — 본문 예: {work_log: '테스트'}
- 변경 전 Expected: 2xx 응답. work_log[] (client_temp_id 포함 배치) → `work_log` bulk upsert / user+crop_cycle+work_date+work_type+client_temp_id 기준 중복 검증, 충돌 시 `sync_status='SYNC_FAILED'`로 저장 후 관리자 검토 큐로 이동 **[v1.7]** ADR-0065: 오프라인 동기화 대상은 작업일지뿐이다. **[v1.22]** ADR-0148: 값 충돌(필드가 로컬 제출값과 서버 현재값이 다름)이면 그 필드만 `work_log.sync_…
- 변경 전 Spec_Ref: API명세 Core POST /work-logs/sync
- 변경 전 Status: Defined

### TC-FR-WORK-02-07(IT) — 정정 (RESULT-WO-203 §5 A-1, API명세 Core §5(하위 기록은 GET /work-logs/{id}/materials|labor|equipment|photos 로 각각 조회))
- 변경 전 Title: 작업량·투입자재·비용·사진·메모를 한 번에 기록
- 변경 전 Preconditions: 표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가
- 변경 전 Steps: POST /work-logs {actual_qty, details(메모)} + POST /work-logs/{id}/materials, /labor, /equipment, /photos
- 변경 전 Expected: 하위 기록이 같은 work_log에 연결되어 GET /work-logs/{id}에 함께 조회됨
- 변경 전 Spec_Ref: PRD v1.23 FR-WORK-02
- 변경 전 Status: Defined

### TC-FR-WORK-03-08(IT) — 정정 (RESULT-WO-204 §5 A-2·§WO-204c, ADR-0175)
- 변경 전 Title: 동기화 API로 일괄 수신
- 변경 전 Preconditions: 표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가
- 변경 전 Steps: POST /work-logs/sync {items:[{client_temp_id,...}]}
- 변경 전 Expected: 항목별 결과(성공/중복/충돌) 반환, 하위 자재·인력·장비 기록 포함 저장
- 변경 전 Spec_Ref: PRD v1.23 FR-WORK-03
- 변경 전 Status: Defined

### TC-FR-WORK-04-08(IT) — 정정 (RESULT-WO-204 §5 A-1, DDL 001/013 CHECK(sync_status 4값, sync_conflict_data 는 SYNC_FAILED 에서만), API명세, ADR-0148)
- 변경 전 Title: 서버 데이터와 상충하면 관리자 검토로 이관
- 변경 전 Preconditions: 표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가
- 변경 전 Steps: 서버에서 먼저 수정된 작업일지에 오프라인 수정본 sync
- 변경 전 Expected: sync_status='CONFLICT', sync_conflict_data에 오프라인 값 보관, 자동 덮어쓰기 없음
- 변경 전 Spec_Ref: PRD v1.23 FR-WORK-04
- 변경 전 Status: Defined

### TC-FR-WORK-04-09(IT) — 정정 (RESULT-WO-204 §5 A-3·RESULT-WO-209 §5 A-2/A-3, API명세 Core §5 resolve-conflict·ADR-0148(KEEP_LOCAL|KEEP_SERVER, 관리자 전용), 소관 WO-209)
- 변경 전 Title: 관리자 충돌 해결
- 변경 전 Preconditions: 표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가
- 변경 전 Steps: FARM_MANAGER: POST /work-logs/{id}/resolve-conflict {resolution:'SERVER'|'CLIENT'}
- 변경 전 Expected: 선택한 값으로 확정, 이력과 audit_log 기록, 비관리자는 403
- 변경 전 Spec_Ref: PRD v1.23 FR-WORK-04
- 변경 전 Status: Defined

### TC-FR-WORK-06-09(IT) — 정정 (RESULT-WO-209 §5 A-2/A-3, API명세 Core §5·ADR-0148(관리자 전용, SCR-WORK-01))
- 변경 전 Title: POST /work-logs/{id}/resolve-conflict — 권한 보유 역할이 정상 요청
- 변경 전 Preconditions: WORK_LOG_UPDATE 권한(WORK_LOG_UPDATE) 보유 역할 FO, FM, FW, 필요한 선행 데이터 준비
- 변경 전 Steps: POST /work-logs/{id}/resolve-conflict 를 유효한 값으로 호출 — 본문 예: {resolution: '테스트'}
- 변경 전 Expected: 2xx 응답. resolution(`KEEP_LOCAL`~~`KEEP_SERVER`, 필수), reason? → `sync_conflict_data`의 필드를 택한 값으로 `work_log`에 반영, `sync_status='SYNCED'`, `sync_conflict_data=NULL` + 필드별 `work_log_history` + `audit_log` / ADR-0148. `sync_conflict_data`가 이미 NULL이면 `409`. 관리자 전용(SCR-WORK-01) — ADR-0065 "해결은 PC에서"를 실제로 …
- 변경 전 Spec_Ref: API명세 Core POST /work-logs/{id}/resolve-conflict
- 변경 전 Status: Defined

### TC-FR-WORK-06-10(IT) — 정정 (RESULT-WO-209 §5 A-2, API명세 Core §5·ADR-0148)
- 변경 전 Title: POST /work-logs/{id}/resolve-conflict — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {resolution: '테스트'} 에서 ① 필수 필드를 하나씩 제거(resolution) ② 형식·범위 위반 값 대입(resolution='' (빈 문자열))
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core POST /work-logs/{id}/resolve-conflict
- 변경 전 Status: Defined

### TC-FR-WORK-06-11(IT) — 정정 (ADR-0148 결정 2("reason 선택")·API명세 Core §5 resolve-conflict "reason?" 이 우선(ADR > 골격 케이스). 구현은 사유 필수라 결함 QA-D-044)
- 변경 전 Title: POST /work-logs/{id}/resolve-conflict — 사유 필수이고 audit_log 에 전후값이 남는다
- 변경 전 Preconditions: 권한 보유 역할
- 변경 전 Steps: reason 없이 / 있이 호출 후 audit_log 조회
- 변경 전 Expected: reason 없으면 400, 있으면 audit_log(행위자·역할·사유·before/after) 1건 기록
- 변경 전 Spec_Ref: API명세 Core POST /work-logs/{id}/resolve-conflict
- 변경 전 Status: Defined

### TC-FR-WORK-06-02(IT) — 정정 (RESULT-WO-209 §5 A-1, ADR-0166 선례, API명세 Core PATCH /work-logs/{id}(change_reason 필수, details·category·extra_data))
- 변경 전 Title: PATCH /work-logs/{id} — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {details: '테스트 사유', category: '테스트'} 에서 ① 필수 필드를 하나씩 제거(details, category) ② 형식·범위 위반 값 대입(details='' (빈 문자열); category='' (빈 문자열))
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core PATCH /work-logs/{id}
- 변경 전 Status: Defined

### TC-FR-WORK-07-02(IT) — 정정 (RESULT-WO-209 §5 A-1, ADR-0166 선례, API명세 Core PATCH /work-logs/{id})
- 변경 전 Title: PATCH /work-logs/{id} — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {details: '테스트 사유', category: '테스트'} 에서 ① 필수 필드를 하나씩 제거(details, category) ② 형식·범위 위반 값 대입(details='' (빈 문자열); category='' (빈 문자열))
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core PATCH /work-logs/{id}
- 변경 전 Status: Defined

### TC-FR-WORK-06-05(IT) — 정정 (RESULT-WO-209 §5 A-6·RESULT-WO-205 §5 B-1(재고 복구 방식 미결, STATE 후속 메모 47·55 자동 승인: USAGE_DEDUCTION 행 수량을 0 으로 갱신))
- 변경 전 Title: POST /work-logs/{id}/cancel — 권한 보유 역할이 정상 요청
- 변경 전 Preconditions: WORK_LOG_UPDATE 권한(WORK_LOG_UPDATE) 보유 역할 FO, FM, FW, 필요한 선행 데이터 준비
- 변경 전 Steps: POST /work-logs/{id}/cancel 를 유효한 값으로 호출 — 본문 예: {reason: '테스트 사유'}
- 변경 전 Expected: 2xx 응답. reason(필수) → cancelled_at·cancelled_by·cancel_reason + `audit_log` / DDL 3(§16) 반영 완료. 한 트랜잭션: 소속 사용기록에서 생긴 `cost_log`(DIRECT) 취소 + 자재 재고차감 ADJUSTMENT(+) 복원. FIELD_WORKER는 본인 작성분만 **[v1.7]** ADR-0064 역전: 계획이 이 기록으로 COMPLETED였고 같은 계획에 취소되지 않은 실적이 없으면 PLANNED로 복귀, 이력·감사 기록.
- 변경 전 Spec_Ref: API명세 Core POST /work-logs/{id}/cancel
- 변경 전 Status: Defined

### TC-FR-WORK-10-04(IT) — 정정 (RESULT-WO-210 §5-2, API명세 Core POST /work-logs/{id}/photos(file·channel 표기, description 비필수), ADR-0150)
- 변경 전 Title: POST /work-logs/{id}/photos — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {file: '테스트', description: '테스트', channel: '테스트'} 에서 ① 필수 필드를 하나씩 제거(file, description, channel) ② 형식·범위 위반 값 대입(file='' (빈 문자열); description='' (빈 문자열); channel='' (빈 문자열))
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core POST /work-logs/{id}/photos
- 변경 전 Status: Defined

### TC-FR-WORK-10-15(IT) — 정정 (RESULT-WO-210 §5-1, API명세 Core §5(10MB 초과 413, 형식 오류 415), core/files(WO-007))
- 변경 전 Title: 사진은 최대 5장, jpeg·png·heic, 장당 10MB 이하
- 변경 전 Preconditions: 표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가
- 변경 전 Steps: work_log에 사진 5장 업로드 후 6번째 / .gif / 11MB 파일
- 변경 전 Expected: 5장까지 201, 6번째 409, gif 400, 11MB 400
- 변경 전 Spec_Ref: PRD v1.23 FR-WORK-10
- 변경 전 Status: Defined

### TC-FR-MATERIAL-05-06(IT) — 정정 (RESULT-WO-205 §5 A-1, API명세 Core §6·ADR-0077 검증 방법(4종 외는 422))
- 변경 전 Title: 대분류는 SEED·FERTILIZER·PESTICIDE·OTHER 4종 고정
- 변경 전 Preconditions: 표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가
- 변경 전 Steps: material_type 'MACHINE' 등 4종 외 값으로 투입
- 변경 전 Expected: 400, 4종은 201
- 변경 전 Spec_Ref: PRD v1.23 FR-MATERIAL-05
- 변경 전 Status: Defined

### TC-FR-MATERIAL-01-02(IT) — 정정 (RESULT-WO-205 §5 A-3·A-4·A-5, API명세 Core §6(material_name 입력), TC-FR-MATERIAL-01-07(quantity ≤ 0 은 400))
- 변경 전 Title: POST /work-logs/{id}/materials — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {material_type: '테스트', quantity: 100.0, unit: '테스트', unit_price_type: '테스트'} 에서 ① 필수 필드를 하나씩 제거(material_type, quantity, unit, unit_price_type) ② 형식·범위 위반 값 대입(material_type='' (빈 문자열); quantity=-1 (또는 0); unit='' (빈 문자열); unit_price_type='' (빈 문자열))
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core POST /work-logs/{id}/materials
- 변경 전 Status: Defined

### TC-FR-MATERIAL-02-02(IT) — 정정 (RESULT-WO-205 §5 A-3·A-4·A-5, API명세 Core §6(material_name 입력), TC-FR-MATERIAL-01-07(quantity ≤ 0 은 400))
- 변경 전 Title: POST /work-logs/{id}/materials — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {material_type: '테스트', quantity: 100.0, unit: '테스트', unit_price_type: '테스트'} 에서 ① 필수 필드를 하나씩 제거(material_type, quantity, unit, unit_price_type) ② 형식·범위 위반 값 대입(material_type='' (빈 문자열); quantity=-1 (또는 0); unit='' (빈 문자열); unit_price_type='' (빈 문자열))
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core POST /work-logs/{id}/materials
- 변경 전 Status: Defined

### TC-FR-MATERIAL-05-02(IT) — 정정 (RESULT-WO-205 §5 A-3·A-4·A-5, API명세 Core §6(material_name 입력), TC-FR-MATERIAL-01-07(quantity ≤ 0 은 400))
- 변경 전 Title: POST /work-logs/{id}/materials — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {material_type: '테스트', quantity: 100.0, unit: '테스트', unit_price_type: '테스트'} 에서 ① 필수 필드를 하나씩 제거(material_type, quantity, unit, unit_price_type) ② 형식·범위 위반 값 대입(material_type='' (빈 문자열); quantity=-1 (또는 0); unit='' (빈 문자열); unit_price_type='' (빈 문자열))
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core POST /work-logs/{id}/materials
- 변경 전 Status: Defined

### TC-FR-MATERIAL-07-02(IT) — 정정 (RESULT-WO-205 §5 A-2·A-3, ADR-0166 선례, API명세 Core PATCH /material-usages/{id}(수량 0 = 취소 정정, TC-FR-MATERIAL-07-09))
- 변경 전 Title: PATCH /material-usages/{id} — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {quantity: 100.0, unit: '테스트', unit_price_type: '테스트'} 에서 ① 필수 필드를 하나씩 제거(quantity, unit, unit_price_type) ② 형식·범위 위반 값 대입(quantity=-1 (또는 0); unit='' (빈 문자열); unit_price_type='' (빈 문자열))
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core PATCH /material-usages/{id}
- 변경 전 Status: Defined

### TC-FR-MATERIAL-04-02(IT) — 정정 (RESULT-WO-206 §5 A-2, API명세 Core §6·§0.0.x E(unit 필수, material_type 4종))
- 변경 전 Title: POST /materials/stock — 권한 보유 역할이 정상 요청
- 변경 전 Preconditions: MATERIAL_MANAGE 권한(MATERIAL_MANAGE) 보유 역할 FO, FM, 필요한 선행 데이터 준비
- 변경 전 Steps: POST /materials/stock 를 유효한 값으로 호출 — 본문 예: {farm_business_id: '<uuid>', material_type: '테스트', material_name: '테스트', txn_type: 'PURCHASE', txn_qty: 100.0, unit_price_amount: 100000, txn_date: '2027-05-10'}
- 변경 전 Expected: 2xx 응답. farm_business_id, material_type(4종 고정), material_name, txn_type(PURCHASE/INBOUND/USAGE_DEDUCTION/ADJUSTMENT/DISPOSAL), txn_qty, unit_price_amount, txn_date → `material_stock_txn` / `input_usage` 생성 시 서버가 `USAGE_DEDUCTION` 행을 자동 삽입해 `related_input_usage_id`로 연결
- 변경 전 Spec_Ref: API명세 Core POST /materials/stock
- 변경 전 Status: Defined

### TC-FR-MATERIAL-04-03(IT) — 정정 (RESULT-WO-206 §5 A-2, API명세 Core §6·§0.0.x E)
- 변경 전 Title: POST /materials/stock — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {farm_business_id: '<uuid>', material_type: '테스트', material_name: '테스트', txn_type: 'PURCHASE'} 에서 ① 필수 필드를 하나씩 제거(farm_business_id, material_type, material_name, txn_type) ② 형식·범위 위반 값 대입(farm_business_id='not-a-uuid'; material_type='' (빈 문자열); material…
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core POST /materials/stock
- 변경 전 Status: Defined

### TC-FR-MATERIAL-08-11(IT) — 정정 (RESULT-WO-206 §5 A-3, ADR-0077 §4(키는 서버가 생성), API명세 Core §6)
- 변경 전 Title: 안전재고 설정(대분류·정규화 품목 키·단위 기준)
- 변경 전 Preconditions: 표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가
- 변경 전 Steps: POST /materials/safety-stocks {material_type, material_name_key, unit:'kg', min_qty:50}
- 변경 전 Expected: 201, 같은 키·단위 중복은 409
- 변경 전 Spec_Ref: PRD v1.23 FR-MATERIAL-08
- 변경 전 Status: Defined

### TC-FR-MATERIAL-08-06(IT) — 정정 (RESULT-WO-206 §5 A-3)
- 변경 전 Title: POST /materials/safety-stocks — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {farm_business_id: '<uuid>', material_type: '테스트', material_name: '테스트', unit: '테스트'} 에서 ① 필수 필드를 하나씩 제거(farm_business_id, material_type, material_name, unit) ② 형식·범위 위반 값 대입(farm_business_id='not-a-uuid'; material_type='' (빈 문자열); material_name='' (빈 문…
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core POST /materials/safety-stocks
- 변경 전 Status: Defined

### TC-FR-MATERIAL-08-03(IT) — 정정 (RESULT-WO-206 §5 A-4, DDL CHECK(min_qty >= 0))
- 변경 전 Title: PATCH /materials/safety-stocks/{id} — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {min_qty: 100.0, reason: '테스트 사유'} 에서 ① 필수 필드를 하나씩 제거(min_qty, reason) ② 형식·범위 위반 값 대입(min_qty=-1 (또는 0); reason='' (빈 문자열))
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core PATCH /materials/safety-stocks/{id}
- 변경 전 Status: Defined

### TC-FR-EQUIP-01-02(IT) — 정정 (RESULT-WO-208 §5 A-1·A-2·A-3, API명세 Core §8·ADR-0076(코드 없음·분류 아님은 422), TC-FR-EQUIP-01-07/01-08)
- 변경 전 Title: POST /work-logs/{id}/equipment — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {equipment_code_id: '<uuid>', ownership_type: '테스트', usage_hours: 100.0, usage_area_m2: 100.0} 에서 ① 필수 필드를 하나씩 제거(equipment_code_id, ownership_type, usage_hours, usage_area_m2) ② 형식·범위 위반 값 대입(equipment_code_id='not-a-uuid'; ownership_type='' (빈 문자열); u…
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core POST /work-logs/{id}/equipment
- 변경 전 Status: Defined

### TC-FR-EQUIP-05-02(IT) — 정정 (RESULT-WO-208 §5 A-1·A-2·A-3, API명세 Core §8·ADR-0076(코드 없음·분류 아님은 422), TC-FR-EQUIP-01-07/01-08)
- 변경 전 Title: POST /work-logs/{id}/equipment — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {equipment_code_id: '<uuid>', ownership_type: '테스트', usage_hours: 100.0, usage_area_m2: 100.0} 에서 ① 필수 필드를 하나씩 제거(equipment_code_id, ownership_type, usage_hours, usage_area_m2) ② 형식·범위 위반 값 대입(equipment_code_id='not-a-uuid'; ownership_type='' (빈 문자열); u…
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core POST /work-logs/{id}/equipment
- 변경 전 Status: Defined

### TC-FR-EQUIP-06-02(IT) — 정정 (RESULT-WO-208 §5 A-1·A-2·A-3, API명세 Core §8·ADR-0076(코드 없음·분류 아님은 422), TC-FR-EQUIP-01-07/01-08)
- 변경 전 Title: POST /work-logs/{id}/equipment — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {equipment_code_id: '<uuid>', ownership_type: '테스트', usage_hours: 100.0, usage_area_m2: 100.0} 에서 ① 필수 필드를 하나씩 제거(equipment_code_id, ownership_type, usage_hours, usage_area_m2) ② 형식·범위 위반 값 대입(equipment_code_id='not-a-uuid'; ownership_type='' (빈 문자열); u…
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core POST /work-logs/{id}/equipment
- 변경 전 Status: Defined

### TC-FR-EQUIP-07-02(IT) — 정정 (RESULT-WO-208 §5 A-2, ADR-0166 선례, API명세 Core PATCH /equipment-usages/{id}(0 정정 = 취소))
- 변경 전 Title: PATCH /equipment-usages/{id} — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {ownership_type: '테스트', usage_hours: 100.0, usage_area_m2: 100.0, rate_basis: '테스트'} 에서 ① 필수 필드를 하나씩 제거(ownership_type, usage_hours, usage_area_m2, rate_basis) ② 형식·범위 위반 값 대입(ownership_type='' (빈 문자열); usage_hours=-1 (또는 0); usage_area_m2=-1 (또는 0); ra…
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core PATCH /equipment-usages/{id}
- 변경 전 Status: Defined

### TC-FR-LABOR-01-02(IT) — 정정 (RESULT-WO-207 §5 A-1·A-2, TC-FR-LABOR-01-07("시간·일수 둘 중 하나", {labor_type, paid_yn, work_hours:8} 201))
- 변경 전 Title: POST /work-logs/{id}/labor — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {labor_type: '테스트', paid_yn: '테스트', work_hours: 100.0, work_days: 100.0} 에서 ① 필수 필드를 하나씩 제거(labor_type, paid_yn, work_hours, work_days) ② 형식·범위 위반 값 대입(labor_type='' (빈 문자열); paid_yn='' (빈 문자열); work_hours=-1 (또는 0); work_days=-1 (또는 0))
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core POST /work-logs/{id}/labor
- 변경 전 Status: Defined

### TC-FR-LABOR-05-02(IT) — 정정 (RESULT-WO-207 §5 A-1·A-2, ADR-0166 선례, API명세 Core PATCH /labor-usages/{id}(work_hours/work_days=0 으로 정정 = 취소))
- 변경 전 Title: PATCH /labor-usages/{id} — 필수·형식 위반은 400
- 변경 전 Preconditions: 권한 보유 역할로 로그인
- 변경 전 Steps: 정상 본문 {labor_type: '테스트', paid_yn: '테스트', work_hours: 100.0, work_days: 100.0} 에서 ① 필수 필드를 하나씩 제거(labor_type, paid_yn, work_hours, work_days) ② 형식·범위 위반 값 대입(labor_type='' (빈 문자열); paid_yn='' (빈 문자열); work_hours=-1 (또는 0); work_days=-1 (또는 0))
- 변경 전 Expected: 400 VALIDATION_FAILED, field_errors 에 위반 필드·코드 포함, 데이터 변경 없음
- 변경 전 Spec_Ref: API명세 Core PATCH /labor-usages/{id}
- 변경 전 Status: Defined

### TC-FR-LABOR-07-01(IT) — 정정 (PD-08 자동 승인(STATE §4-1: FR-LABOR-07 대상 = POST /work-logs/{id}/labor, PATCH /labor-usages/{id}), RESULT-WO-207 §5 A-3)
- 변경 전 Title: 횡단 규칙 — POST /work-logs/{id}/labor, PATCH /labor-usages/{id}: 단가기준 DAY/JOB·시간→일수 환산 서버 계산 [REVIEW…
- 변경 전 Preconditions: 규칙이 적용되는 각 엔드포인트의 대표 요청
- 변경 전 Steps: 적용 대상 엔드포인트마다 규칙 위반 요청과 정상 요청 실행
- 변경 전 Expected: 위반은 명세의 오류코드로 거부, 정상은 통과. 대상: POST /work-logs/{id}/labor, PATCH /labor-usages/{id}: 단가기준 DAY/JOB·시간→일수 환산 서버 계산 [REVIEW_REQUIRED: API명세에 이 FR을 직접 인용한 행 없음, 대상 확인 필요]
- 변경 전 Spec_Ref: matrix Applies_To (ADR-0155)
- 변경 전 Status: Defined

### TC-FR-MENU-01-15(E2E) — 정정 (STATE 후속 메모 40(frontend WO-111c 보고: 그룹은 권한으로 비는 경우 숨겨짐), QA-D-034)
- 변경 전 Title: Sidebar가 메뉴 트리로 구성되고 권한 없는 항목은 보이지 않음
- 변경 전 Preconditions: 표준 데이터셋(역할 7종·농가 2개·작형 5개) 준비 후 FR 선행 데이터 추가
- 변경 전 Steps: ① FARM_OWNER 로 로그인해 Sidebar 확인 → SCR-MENU-01 에서 하위메뉴 1개(보이는 항목) 사용중지 후 Sidebar 재확인 ② SYS_ADMIN·FARM_MANAGER·FIELD_WORKER 로 로그인해 Sidebar 확인(역할별 권한 목록은 GET /auth/me 응답 기준)
- 변경 전 Expected: 그룹 7개는 모든 역할 공통(시드 그룹 7·하위 26). 하위메뉴 수 = 시드 26개 − (해당 화면 라우트가 요구하는 권한을 역할이 보유하지 않은 항목). W1 종료 시점 기준(DDL 18+23 시드): FARM_OWNER 25(SCR-MASTER-05 OTP 발송 사업자는 OTP_PROVIDER_MANAGE 없는 역할에게 숨김), SYS_ADMIN 24(OTP 사업자 표시, ACCOUNT_MANAGE·FIELD_VIEW 미보유로 SCR-ACCOUNT·SCR-FIELD 항목 숨김), FARM_MANAGER 22, FIELD_WORKER 22. 사용중지한 항목은 Sidebar 에서 사라져 보이던 수가 정확히 1 줄어든다. GET /nav-menu-items 응답 자체는 26개 전체(권한 필터 없음, BE 케이스와 동일). 화면 WO 가 새 라우트 권한을 추가하면 역할별 수치는 바뀌므로 테스트는 "시드 − 미보유 권한 항목" 규칙으로 계산하고 W1 수치는 스냅샷 확인으로 둔다
- 변경 전 Spec_Ref: PRD v1.23 FR-MENU-01 · DDL 017/ADR-0156 · [정정 2026-11-19, PD-07/ADR-0155 §2] · [정정 2026-11-20, WO-119; 메뉴 행에 permission_code 가 없고 각 화면 라우트의 meta.permission 이 숨김을 결정(WO-010 §5-3·ADR-0144): SCR-MASTER-05 는 OTP_PROVIDER_MANAGE 를 가진 SYS_ADMIN 전용(화면설계명세서 SCR-MASTER-05 "그 외 역할은 메뉴가 보이지 않는다", TC-FR-AUTH-27-07·27-13), W1 화면(ACCOUNT_MANAGE·FIELD_VIEW·CODE_MASTER_VIEW·DATA_SOURCE_VIEW 등)도 같은 방식. 실백엔드(임시 스키마, DDL 18+23 시드) 관측: FARM_OWNER 25, SYS_ADMIN 24, FARM_MANAGER 22, FIELD_WORKER 22. RESULT-WO-111 §5-A2]
- 변경 전 Status: Corrected(WO-119; 하위메뉴 수를 "시드 26 − 권한 없는 화면 항목" 규칙으로 정정, FARM_OWNER 26→25)

### TC-FR-AUTH-28-05(E2E) — 재정의 (STATE 후속 메모 40·QA-D-031(대표자 임시 비밀번호 발급 UI, WO-111c), TC-FR-AUTH-28-04 정정본 ②)
- 변경 전 Title: 화면 권한 — 권한 없는 역할은 메뉴·버튼이 숨겨지거나 사유와 함께 비활성
- 변경 전 Preconditions: 허용 역할 / 비허용 역할 각각 로그인
- 변경 전 Steps: 같은 화면 진입 후 Action 확인
- 변경 전 Expected: 비허용 역할: 메뉴 비노출 또는 버튼 비활성+사유(CLAUDE 행 단위 CRUD 규칙), 직접 URL 진입도 차단. 민감정보(판매단가·손익)는 FIELD_WORKER 에 미노출
- 변경 전 Spec_Ref: 화면설계명세서 · ADR-0061
- 변경 전 Status: Defined


---
# 부록 B — PD-17 화면 재지정 목록과 원문 (WO-216)

| TC | FR | 변경 전 대상 화면 | 변경 후 대상 화면 |
|---|---|---|---|
| TC-FR-CYCLE-02-04(E2E) | FR-CYCLE-02 | SCR-CYCLE-01, SCR-CYCLE-02 | SCR-CYCLE-02 |
| TC-FR-CYCLE-03-06(E2E) | FR-CYCLE-03 | SCR-CYCLE-01, SCR-CYCLE-02 | SCR-CYCLE-02 |
| TC-FR-CYCLE-04-04(E2E) | FR-CYCLE-04 | SCR-CYCLE-01, SCR-CYCLE-02 | SCR-FIELD-01, SCR-CYCLE-02 |
| TC-FR-CYCLE-06-03(E2E) | FR-CYCLE-06 | SCR-CYCLE-01, SCR-CYCLE-02 | SCR-CYCLE-01 |
| TC-FR-CYCLE-07-06(E2E) | FR-CYCLE-07 | SCR-CYCLE-01, SCR-CYCLE-02 | SCR-CYCLE-02 |
| TC-FR-CYCLE-08-04(E2E) | FR-CYCLE-08 | SCR-CYCLE-01, SCR-CYCLE-02 | SCR-CYCLE-02 |
| TC-FR-PLAN-03-04(E2E) | FR-PLAN-03 | SCR-PLAN-01, SCR-PLAN-02, SCR-WORK-M-01 | SCR-WORK-M-01 |
| TC-FR-PLAN-04-04(E2E) | FR-PLAN-04 | SCR-PLAN-01, SCR-PLAN-02, SCR-HOME-M-01 | SCR-PLAN-01, SCR-HOME-M-01 |
| TC-FR-PLAN-06-06(E2E) | FR-PLAN-06 | SCR-PLAN-01, SCR-PLAN-02, SCR-HOME-M-01 | SCR-NOTIF-01, SCR-HOME-M-01, SCR-PLAN-01 |
| TC-FR-WORK-01-04(E2E) | FR-WORK-01 | SCR-WORK-01, SCR-WORK-02, SCR-WORK-M-01 | SCR-WORK-M-01 |
| TC-FR-WORK-02-04(E2E) | FR-WORK-02 | SCR-WORK-01, SCR-WORK-02, SCR-WORK-M-01 | SCR-WORK-M-01 |
| TC-FR-WORK-03-04(E2E) | FR-WORK-03 | SCR-WORK-01, SCR-WORK-02, SCR-WORK-M-01 | SCR-WORK-M-01, SCR-WORK-M-02 |
| TC-FR-WORK-04-04(E2E) | FR-WORK-04 | SCR-WORK-01, SCR-WORK-02, SCR-WORK-M-01 | SCR-WORK-M-02 |
| TC-FR-WORK-05-03(E2E) | FR-WORK-05 | SCR-WORK-01, SCR-WORK-02, SCR-WORK-M-01 | SCR-WORK-01 |
| TC-FR-WORK-06-13(E2E) | FR-WORK-06 | SCR-WORK-01, SCR-WORK-02, SCR-WORK-M-01 | SCR-WORK-01 |
| TC-FR-WORK-07-10(E2E) | FR-WORK-07 | SCR-WORK-01, SCR-WORK-02, SCR-WORK-M-01 | SCR-WORK-01, SCR-WORK-02 |
| TC-FR-WORK-08-03(E2E) | FR-WORK-08 | SCR-WORK-01, SCR-WORK-02, SCR-WORK-M-01 | SCR-WORK-01, SCR-WORK-02 |
| TC-FR-WORK-10-12(E2E) | FR-WORK-10 | SCR-WORK-01, SCR-WORK-02, SCR-WORK-M-01 | SCR-WORK-M-01, SCR-WORK-01 |
| TC-FR-MATERIAL-02-04(E2E) | FR-MATERIAL-02 | SCR-MATERIAL-01 | SCR-WORK-M-01, SCR-MATERIAL-01 |
| TC-FR-MATERIAL-03-04(E2E) | FR-MATERIAL-03 | SCR-MATERIAL-01, SCR-COST-01 | SCR-COST-01 |
| TC-FR-LABOR-01-04(E2E) | FR-LABOR-01 | SCR-LABOR-01, SCR-WORK-M-01 | SCR-WORK-M-01 |
| TC-FR-LABOR-02-04(E2E) | FR-LABOR-02 | SCR-LABOR-01, SCR-COST-01 | SCR-COST-01 |
| TC-FR-LABOR-03-04(E2E) | FR-LABOR-03 | SCR-LABOR-01 | SCR-COST-01, SCR-LABOR-01 |
| TC-FR-LABOR-05-06(E2E) | FR-LABOR-05 | SCR-LABOR-01 | SCR-WORK-01 |
| TC-FR-EQUIP-01-04(E2E) | FR-EQUIP-01 | SCR-EQUIP-01, SCR-WORK-M-01 | SCR-WORK-M-01 |
| TC-FR-EQUIP-06-04(E2E) | FR-EQUIP-06 | SCR-EQUIP-01 | SCR-MASTER-01, SCR-WORK-M-01 |
| TC-FR-EQUIP-07-06(E2E) | FR-EQUIP-07 | SCR-EQUIP-01 | SCR-WORK-01 |

원문(변경 전 Title / Spec_Ref / Status) 전문:

- TC-FR-CYCLE-02-04(E2E): Title=`화면 흐름 — SCR-CYCLE-01, SCR-CYCLE-02` / Spec_Ref=`화면설계명세서 SCR-CYCLE-01, SCR-CYCLE-02` / Status=`Defined`
- TC-FR-CYCLE-03-06(E2E): Title=`화면 흐름 — SCR-CYCLE-01, SCR-CYCLE-02` / Spec_Ref=`화면설계명세서 SCR-CYCLE-01, SCR-CYCLE-02` / Status=`Defined`
- TC-FR-CYCLE-04-04(E2E): Title=`화면 흐름 — SCR-CYCLE-01, SCR-CYCLE-02` / Spec_Ref=`화면설계명세서 SCR-CYCLE-01, SCR-CYCLE-02` / Status=`Defined`
- TC-FR-CYCLE-06-03(E2E): Title=`화면 흐름 — SCR-CYCLE-01, SCR-CYCLE-02` / Spec_Ref=`화면설계명세서 SCR-CYCLE-01, SCR-CYCLE-02` / Status=`Defined`
- TC-FR-CYCLE-07-06(E2E): Title=`화면 흐름 — SCR-CYCLE-01, SCR-CYCLE-02` / Spec_Ref=`화면설계명세서 SCR-CYCLE-01, SCR-CYCLE-02` / Status=`Defined`
- TC-FR-CYCLE-08-04(E2E): Title=`화면 흐름 — SCR-CYCLE-01, SCR-CYCLE-02` / Spec_Ref=`화면설계명세서 SCR-CYCLE-01, SCR-CYCLE-02` / Status=`Defined`
- TC-FR-PLAN-03-04(E2E): Title=`화면 흐름 — SCR-PLAN-01, SCR-PLAN-02, SCR-WORK-M-01` / Spec_Ref=`화면설계명세서 SCR-PLAN-01, SCR-PLAN-02, SCR-WORK-M-01` / Status=`Defined`
- TC-FR-PLAN-04-04(E2E): Title=`화면 흐름 — SCR-PLAN-01, SCR-PLAN-02, SCR-HOME-M-01` / Spec_Ref=`화면설계명세서 SCR-PLAN-01, SCR-PLAN-02, SCR-HOME-M-01` / Status=`Defined`
- TC-FR-PLAN-06-06(E2E): Title=`화면 흐름 — SCR-PLAN-01, SCR-PLAN-02, SCR-HOME-M-01` / Spec_Ref=`화면설계명세서 SCR-PLAN-01, SCR-PLAN-02, SCR-HOME-M-01` / Status=`Defined`
- TC-FR-WORK-01-04(E2E): Title=`화면 흐름 — SCR-WORK-01, SCR-WORK-02, SCR-WORK-M-01` / Spec_Ref=`화면설계명세서 SCR-WORK-01, SCR-WORK-02, SCR-WORK-M-01` / Status=`Defined`
- TC-FR-WORK-02-04(E2E): Title=`화면 흐름 — SCR-WORK-01, SCR-WORK-02, SCR-WORK-M-01` / Spec_Ref=`화면설계명세서 SCR-WORK-01, SCR-WORK-02, SCR-WORK-M-01` / Status=`Defined`
- TC-FR-WORK-03-04(E2E): Title=`화면 흐름 — SCR-WORK-01, SCR-WORK-02, SCR-WORK-M-01` / Spec_Ref=`화면설계명세서 SCR-WORK-01, SCR-WORK-02, SCR-WORK-M-01` / Status=`Defined`
- TC-FR-WORK-04-04(E2E): Title=`화면 흐름 — SCR-WORK-01, SCR-WORK-02, SCR-WORK-M-01` / Spec_Ref=`화면설계명세서 SCR-WORK-01, SCR-WORK-02, SCR-WORK-M-01` / Status=`Defined`
- TC-FR-WORK-05-03(E2E): Title=`화면 흐름 — SCR-WORK-01, SCR-WORK-02, SCR-WORK-M-01` / Spec_Ref=`화면설계명세서 SCR-WORK-01, SCR-WORK-02, SCR-WORK-M-01` / Status=`Defined`
- TC-FR-WORK-06-13(E2E): Title=`화면 흐름 — SCR-WORK-01, SCR-WORK-02, SCR-WORK-M-01` / Spec_Ref=`화면설계명세서 SCR-WORK-01, SCR-WORK-02, SCR-WORK-M-01` / Status=`Defined`
- TC-FR-WORK-07-10(E2E): Title=`화면 흐름 — SCR-WORK-01, SCR-WORK-02, SCR-WORK-M-01` / Spec_Ref=`화면설계명세서 SCR-WORK-01, SCR-WORK-02, SCR-WORK-M-01` / Status=`Defined`
- TC-FR-WORK-08-03(E2E): Title=`화면 흐름 — SCR-WORK-01, SCR-WORK-02, SCR-WORK-M-01` / Spec_Ref=`화면설계명세서 SCR-WORK-01, SCR-WORK-02, SCR-WORK-M-01` / Status=`Defined`
- TC-FR-WORK-10-12(E2E): Title=`화면 흐름 — SCR-WORK-01, SCR-WORK-02, SCR-WORK-M-01` / Spec_Ref=`화면설계명세서 SCR-WORK-01, SCR-WORK-02, SCR-WORK-M-01` / Status=`Defined`
- TC-FR-MATERIAL-02-04(E2E): Title=`화면 흐름 — SCR-MATERIAL-01` / Spec_Ref=`화면설계명세서 SCR-MATERIAL-01` / Status=`Defined`
- TC-FR-MATERIAL-03-04(E2E): Title=`화면 흐름 — SCR-MATERIAL-01, SCR-COST-01` / Spec_Ref=`화면설계명세서 SCR-MATERIAL-01, SCR-COST-01` / Status=`Defined`
- TC-FR-LABOR-01-04(E2E): Title=`화면 흐름 — SCR-LABOR-01, SCR-WORK-M-01` / Spec_Ref=`화면설계명세서 SCR-LABOR-01, SCR-WORK-M-01` / Status=`Defined`
- TC-FR-LABOR-02-04(E2E): Title=`화면 흐름 — SCR-LABOR-01, SCR-COST-01` / Spec_Ref=`화면설계명세서 SCR-LABOR-01, SCR-COST-01` / Status=`Defined`
- TC-FR-LABOR-03-04(E2E): Title=`화면 흐름 — SCR-LABOR-01` / Spec_Ref=`화면설계명세서 SCR-LABOR-01` / Status=`Defined`
- TC-FR-LABOR-05-06(E2E): Title=`화면 흐름 — SCR-LABOR-01` / Spec_Ref=`화면설계명세서 SCR-LABOR-01` / Status=`Defined`
- TC-FR-EQUIP-01-04(E2E): Title=`화면 흐름 — SCR-EQUIP-01, SCR-WORK-M-01` / Spec_Ref=`화면설계명세서 SCR-EQUIP-01, SCR-WORK-M-01` / Status=`Defined`
- TC-FR-EQUIP-06-04(E2E): Title=`화면 흐름 — SCR-EQUIP-01` / Spec_Ref=`화면설계명세서 SCR-EQUIP-01` / Status=`Defined`
- TC-FR-EQUIP-07-06(E2E): Title=`화면 흐름 — SCR-EQUIP-01` / Spec_Ref=`화면설계명세서 SCR-EQUIP-01` / Status=`Defined`

보류(화면 설계서에 해당 FR 의 화면이 없음):
- TC-FR-MATERIAL-07-06(E2E) (FR-MATERIAL-07, 현재 SCR-MATERIAL-01)
- TC-FR-LABOR-07-03(E2E) (FR-LABOR-07, 현재 SCR-LABOR-01)
- TC-FR-EQUIP-05-04(E2E) (FR-EQUIP-05, 현재 SCR-EQUIP-01)

보류(OFFLINE 골격: 모바일 입력 화면이 없는 FR):
- TC-FR-PLAN-04-06(E2E) (FR-PLAN-04)
- TC-FR-PLAN-06-08(E2E) (FR-PLAN-06)
- TC-FR-WORK-05-05(E2E) (FR-WORK-05)
- TC-FR-WORK-06-15(E2E) (FR-WORK-06)
- TC-FR-WORK-07-12(E2E) (FR-WORK-07)
- TC-FR-WORK-08-05(E2E) (FR-WORK-08)
