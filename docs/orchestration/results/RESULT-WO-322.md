# RESULT-WO-322 — 수확 화면(PC SCR-HARV-01 · 모바일 SCR-HARV-M-01)

## 1. 요약
**자기보고: PASS(qa 미검증).** FE 케이스 16건 전부 통과(skip 0, 데스크톱 1280x800 + 모바일 390x844 두 프로젝트 108 실행 0 실패), axe serious·critical 0, 단위 616 통과, 타입체크(수확 관련 오류 0)·빌드 통과, 실백엔드 E2E 2건 통과(임시 스키마, sweep 고아 0).
- PC `/harvest`(HARVEST_VIEW): 작형 조회, 날짜 내림차순 목록, 수확 기간·건수·합계, 우측 상세 패널(수정·수확 취소 = HARVEST_CREATE, 사유 필수), 취소 행 회색·`취소됨`·합계 제외, 마감 월 409 → 재오픈 요청 안내, 판매 수량 침범 409 안내, 품질검사 등록·저장 입고는 `MVP-Extended 기능` 비활성+사유(ADR-0075).
- 모바일 `/m/harvest/new`(HARVEST_CREATE): 작형(최근 작형 사전입력)·수확일(기본 오늘)·원물수확량·수분율, 접힌 `단계별 수량`(건조·가공·판매가능·비상품), 입력 즉시 0 이하 오류, 하단 고정 저장. 온라인 전용: 오프라인이면 저장 비활성+사유, 입력 유지(메모리+sessionStorage), 네트워크 오류 시 `다시 시도`, 응답 유실 후 재시도는 먼저 기록 존재를 확인해 중복 등록 없음.
- 금액·단가 필드·요청 없음(전 역할). 삭제 버튼 없음.

## 2. 변경 파일 (수정 가능 경로 밖: 사이드바 공유 테스트 2건만, WO 본문이 허용)
- 신규 `frontend/src/features/harvest/`: `routes.ts`, `types.ts`, `rules.ts`, `errors.ts`, `api.ts`, `harvest.css`, `components/HarvestFields.vue`, `pages/HarvestPage.vue`, `pages/HarvestQuickPage.vue`
- 신규 `tests/frontend/e2e/harvest/`: `support/fakeHarvest.ts`, `support/helpers.ts`, `harvest_screen.spec.ts`, `harvest_mobile.spec.ts`, `real/harvest.real.ts`
- 신규 `tests/frontend/unit/harvest/rules.test.ts`
- 공유 테스트(재읽기 후 병합, 병렬 WO 값 보존): `tests/frontend/e2e/menu/support/sidebarRule.ts`(`'SCR-HARV': 'HARVEST_VIEW'` 추가, `W1_SNAPSHOT.SYS_ADMIN` 16→15, FARM_OWNER 25·FARM_MANAGER 22·FIELD_WORKER 15 불변 — HARVEST_VIEW 보유), `tests/frontend/e2e/menu/menu_screen.spec.ts`(`names` 사전에 `SCR-HARV`와, 비어 있어 TypeError를 내던 `SCR-SALE` 항목 추가). 병합 후 `menu_screen.spec.ts` 28/28 통과.
- `docs/orchestration/wo/WO-322.md` 진행 로그. `src/shell`·`src/api`·`main.py`·DDL·matrix/test_cases.csv 변경 없음. 실백엔드 구동 스크립트는 저장소 밖(scratchpad).

## 3. 실행 명령과 최초 실행 결과
- **구현 전 최초 실행(테스트 선작성)**: `PW_PORT=5192 PW_OUTPUT_DIR=../test-results-wo322 npx playwright test ../tests/frontend/e2e/harvest/harvest_screen.spec.ts ../tests/frontend/e2e/harvest/harvest_mobile.spec.ts` → **108 실행 전부 실패**(failures 70·errors 38·skip 0, 화면 없음) → `reports/junit-first-WO-322.xml`. 단위: `rules` 모듈 없음으로 1파일 수집 실패(vitest는 구성의 junit 경로가 고정이라 별도 XML 없음, 콘솔 기록).
- **구현 후**: `PLAYWRIGHT_JUNIT_OUTPUT_FILE=../reports/junit-fe-WO-322.xml PW_WORKERS=3 PW_PORT=5192 npx playwright test <두 스펙> --reporter=junit` → **108 통과, 0 실패, 0 skip** (`reports/junit-fe-WO-322.xml`). 중간 실행에서 6건 실패 후 수정: (a) 모의 서버가 오프라인 중단 요청을 기록하지 않던 순서(테스트 지원 파일), (b) 취소 폼을 열면 정정 폼이 닫히는데 재사용한 테스트 오류, (c) 6 워커 부하 시 모의 로그인 5초 지연 → `PW_WORKERS=3`. 케이스·단언은 약화하지 않았다.
- `cd frontend && npm test` → 56 파일 616 통과. `npm run typecheck` → 수확 관련 오류 0(남은 오류는 병렬 WO-321·323 미완 파일). `npm run build` 통과.
- `menu_screen.spec.ts` → 28 통과(콘솔 기록).
- **실백엔드(임시 스키마 `test_<hex>` 생성 → 일회용 사용자 5명·농가 1·작형 1(IN_PROGRESS) 시드, 비밀번호는 프로세스 환경변수 `E2E_USERS_JSON`만 → uvicorn → `harvest/real/harvest.real.ts`)**: **2 통과** (등록(단계별 수량) → 목록 → 정정(사유 필수) → 수확 취소(사유 필수, 재취소 409) + 서버 응답 대조·금액 키 0 / 서버 0 이하 400 field_errors, CONSULTANT 화면 차단·API 403) → 스키마 DROP → `python -m app.db.sweep` **orphan 0**. 운영 public 접근 없음.

## 4. TC 통과표 (FE 16건, 파일 `tests/frontend/e2e/harvest/`)
| TC-ID | 결과 | 테스트(스펙) |
|---|---|---|
| HARV-01-04 SCREEN | PASS | mobile: 목록 → 수확 기록 추가 → 입력 → 저장(더블탭 1요청) → 같은 작형 목록 복귀, 최근 작형 사전입력 (+ 종료 작형 비노출·409, 마감 월 409) |
| HARV-01-05 ROLE | PASS | screen: 허용 3역할 입력 화면 열림 / 비허용 4역할 /forbidden·수확 API 0 |
| HARV-01-06 OFFLINE | PASS | mobile: 오프라인 입력 유지·저장 비활성+사유 → 복구 후 1회 전송·중복 없음 |
| HARV-02-04 SCREEN | PASS | screen: Sidebar → 조회 → 날짜순·기간·합계 → 상세 패널·추가 링크·Extended 비활성 (+ 빈 상태) |
| HARV-02-05 ROLE | PASS | screen: 허용 3역할(금액 문구·요청 0) / 비허용 4역할 메뉴 비노출·직접 URL 차단 |
| HARV-02-06 OFFLINE | PASS | mobile: 조회 중 끊김 → 마지막 목록 유지 + `다시 조회` |
| HARV-03-04 SCREEN | PASS | mobile: 단계별 수량(같은 요청 포함, 단계 불일치 필드 오류, 서버 400 필드 옆) |
| HARV-03-05 ROLE | PASS | screen: 허용 3역할 단계 필드 4개·금액 필드 없음 / 비허용 4역할 차단 |
| HARV-03-06 OFFLINE | PASS | mobile: 저장 중 네트워크 오류 → 단계 포함 입력 유지, 응답 유실 후 재시도 중복 없음 |
| HARV-04-02 SCREEN | PASS | mobile: 0·-1·-0.5 입력 즉시 오류, 저장 시 요청 0, 수분율 범위 |
| HARV-04-03 ROLE | PASS | screen: 허용 3역할 오류 안내 동작 / 비허용 4역할 진입 불가 |
| HARV-04-04 OFFLINE | PASS | mobile: 오프라인에서도 0 오류 즉시(네트워크 안내와 구분), 복구 후 저장 |
| HARV-04-06 ACCEPT | PASS | mobile + PC 정정 폼: 0 저장 시 필드 옆 오류(aria-invalid·describedby), 서버 400 같은 자리, 저장 안 됨 |
| HARV-05-09 SCREEN | PASS | screen: 정정(사유 필수, 변경 필드만 PATCH) · 수확 취소(사유 필수) · 회색 `취소됨`·합계 제외 · 마감 월 409 재오픈 안내 · 판매 수량 409 |
| HARV-05-10 ROLE | PASS | screen: 허용 3역할 수정·수확 취소·추가 노출, 삭제 버튼 0 / 조회 전용은 숨김 / 비허용 4역할 차단 |
| HARV-05-11 OFFLINE | PASS | mobile: 정정 저장 중 오류 → 입력·사유 유지, 재저장 시 같은 본문 |

## 5. 설계 공백·불일치 (가정 — 보수적 기본값으로 진행, PENDING_DECISIONS 반영 요청)
1. **계량표 사진 업로드 미구현**: BE는 `weighing_slip_photo_url`을 URL/키로만 받고 업로드 엔드포인트가 API 명세에 없으며(명세 §9 "DDL 4 승인 후 추가", GET /files 미제공), 화면 필드표에도 없다. 그래서 `postForm`을 쓰지 않았다. 필요하면 업로드 API·ADR 후 후속.
2. **FIELD_WORKER의 PC 화면**: 명세 SCR-HARV-01 "FIELD_WORKER 접근 없음(EG-07)" vs Permission seed(HARVEST_VIEW·HARVEST_CREATE 보유). WO 지시대로 seed 기준: FW도 메뉴·목록·정정·취소 가능(금액 필드 없음). 명세를 따를지 결정 필요.
3. **오프라인 처리**: 명세·ADR-0065 `온라인 전용(저장 막기+입력 유지)`과 OFFLINE 케이스(입력 유실 없음·복구 후 전송·중복 없음)는 충돌하지 않아 정지하지 않았다. 오프라인 큐는 쓰지 않는다(수동 `다시 시도`).
4. **수분율 필수**: 명세 필드표는 선택, BE(TC-HARV-01-02)는 POST 필수 → 화면은 필수로 표시·검사.
5. **PC 등록 경로**: 명세 "수확 기록 추가 → SCR-HARV-M-01 모바일 화면으로 이동"대로 PC는 입력 폼 없이 모바일 입력 화면 링크(작형 전달).
6. **판매·마감 비활성의 사전 판단 불가**: 목록 응답에 판매량·마감 상태가 없어(QA-D-056 마감 상태 조회 API 미정) 명세의 "수량 감소·취소 비활성"을 미리 비활성화할 수 없다. 서버 409(`CONFLICT`/`CLOSED_PERIOD`)를 받아 사유를 안내한다. 재오픈은 SCR-CLOSE 라우트가 없어(WO-326) 링크 대신 문구(`마감 관리에서 재오픈 요청`)만 안내.
7. 명세 §11의 `raw_harvest_qty<=0 → 422` 문구는 케이스·BE 400을 따름(WO-303 보고 §5-1과 동일).
8. 취소된 행은 서버가 목록에서 항상 제외하므로 화면의 회색 표시는 같은 화면에서 취소한 직후부터 다음 조회 전까지만 보인다(`include_cancelled`는 API에 없음).
9. 재시도 중복 방지는 폼을 열 때 받은 기록 id 목록과 비교하는 방식(수확 API에 Idempotency-Key 없음). 폼을 열 때 목록 조회가 실패했으면(HARVEST_VIEW 없음 포함) 비교 없이 재전송한다.

## 6. 공유 파일 변경 요청·다음 WO 메모
- 없음(shell·api 변경 요청 0). 사이드바 공유 테스트 병합 내용은 §2. WO-329가 최종 스냅샷(25/15/22/15 등) 대조 시 SYS_ADMIN은 SCR-COST·SALE·HARV 반영 후 15.
- WO-326(마감): 수확 화면의 마감 안내를 재오픈 화면 링크로 바꿀 수 있음(문구만 교체).
- 병렬 WO 파일의 타입체크 오류(`cost/support/fakeCost.ts`, `unit/sales/*`)는 이 WO 소관이 아님.

## 7. Evidence
커밋은 웨이브 종료 시 메인 세션. 파일: `reports/junit-first-WO-322.xml`(최초 실패 108), `reports/junit-fe-WO-322.xml`(통과 108), menu 28 통과·실백엔드 2 통과는 콘솔 기록만 있다(CLI `--reporter=list` 지정으로 JUnit 파일이 생성되지 않음; qa가 재실행해 확인).

## 8. 남은 일
qa 독립 검증(matrix 상태 갱신은 qa만), §5 가정의 PENDING_DECISIONS 등록(1·2·6 우선), 병렬 WO 종료 후 전체 기본 구성 Playwright 실행은 WO-329.
