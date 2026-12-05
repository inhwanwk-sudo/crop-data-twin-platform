# RESULT-WO-224 — 작업일지 PC 조회·정정·이력·사진 검토 (SCR-WORK-01·02, FR-WORK-06·07·08·10)

## ① 요약
**판정: 조건부 PASS (자기 보고, qa 재검증 전).**
- SCR-WORK-01(`/work-logs`, 사이드바 영농관리 > "작업 관리", 목록·필터·상세 패널·정정·기록 취소·충돌 해결·사진 검토·투입 정정)과 SCR-WORK-02(`/work-logs/:workLogId/history`, 정정 이력)를 구현했다.
- 모의 모드 E2E **27건 × 2 뷰포트(PC 1280×800·모바일 390×844) = 54건 통과, 실패 0, skip 0**(`reports/junit-fe-wo224-e2e.xml`). 단위 25건(rules 17 + types 8) 통과, 전체 `npm test` 47파일 495건 통과, `npm run typecheck` 0 오류, `npm run build` 성공. 접근성(axe wcag2a/2aa/21a/21aa serious·critical) 위반 0(목록·정정 폼·취소 폼·사진 모달·이력·투입 정정, 두 뷰포트). 메뉴 회귀 28건 통과.
- **실백엔드 E2E 3건 통과**(임시 개발 스키마, 대문자 `D:\` 경로, 종료 후 DROP, `python -m app.db.sweep` 고아 0): 조회→정정→이력 전후 값, PC 사진 추가·보기·취소, 마감 월 `CLOSED_PERIOD` 재오픈 안내, 기록 취소 연쇄(인력 투입), 동기화 충돌 해결, FIELD_WORKER 차단.
- 조건부인 이유(숨기지 않음): (1) OFFLINE 4건·SCREEN/ACCEPT 일부 케이스는 **모바일 화면(SCR-WORK-M-01/02)이 포함된 케이스**라 이 화면 몫만 증명(아래 ④ 부분 PASS), (2) 명세·API와 맞지 않는 공백 몇 건을 보수적 기본값으로 처리(§5), (3) 모의 E2E는 네트워크 경계 가짜 서버이며 실백엔드로는 대표 시나리오만 확인.
- 금지 사항 준수: 되돌리기 git 0건, 커밋·푸시·설치 0건, 운영 farm_db public 접근 0건(임시 스키마 `test_<hex>`만), `.env` 값 비기록, DDL·PRD·API·화면·Permission·matrix·test_cases·DECISIONS 변경 0건. 다른 feature(`labor`·`equipment`·`material`·`work_plan`) 파일은 읽기 import만, 수정 0건.
- 테스트 먼저: 구현 전 실패 실행 `reports/junit-first-fe-WO-224-unit.xml`(단위 2파일 모듈 없음) · `reports/junit-first-fe-WO-224-e2e.xml`(E2E 48건 전부 오류).

## ② 변경 파일 (수정 가능 경로 밖: 아래 공유 테스트 규칙 2파일 추가·로그·보고서뿐)
- 신규 `frontend/src/features/work_log_admin/`: `routes.ts`, `types.ts`, `rules.ts`, `errors.ts`, `api.ts`, `files.ts`, `work_log_admin.css`, `pages/{WorkLogPage,WorkLogHistoryPage}.vue`, `components/{WorkLogEditForm,ConflictPanel,PhotoReviewModal,ReasonForm,UsagePanel}.vue`.
- 신규 테스트: `tests/frontend/unit/work_log_admin/{rules,types}.test.ts`, `tests/frontend/e2e/work_log_admin/work_log_admin.spec.ts`, `support/fakeWorkLog.ts`, `real/work_log_admin.real.ts`(실백엔드, 기본 설정에는 잡히지 않는 `*.real.ts`).
- 공유(추가만, 병렬 WO가 같은 파일을 고침 → 마지막에 다시 읽고 병합): `tests/frontend/e2e/menu/support/sidebarRule.ts`(`'SCR-WORK': 'WORK_PLAN_UPDATE'` 추가, W1_SNAPSHOT SYS_ADMIN 19→18·FIELD_WORKER 18→17), `tests/frontend/e2e/menu/menu_screen.spec.ts`(`names`에 `'SCR-WORK': '작업 관리'`).
- 기록: `docs/orchestration/wo/WO-224.md` 진행 로그, 이 RESULT, `reports/junit-*`(아래 ③).
- 재사용(읽기 import, 파일 무수정): `features/labor`(`LaborUsageList`·`LaborUsageCorrectForm`, `api.correctUsage/listUsages/getFarmHours`), `features/equipment`(`UsageCorrectionForm`, `api.listUsages/patchUsage`), `features/material`(`UsageCorrectForm`, `api.listUsages`), `features/work_plan`(`lookups` 이름 조회, `statusLabel`).

## ③ 실행 명령과 최초 실행 결과
1. 구현 전: `cd frontend && npx vitest run ../tests/frontend/unit/work_log_admin` → 2파일 실패(모듈 없음), `reports/junit-first-fe-WO-224-unit.xml`. `PW_PORT=5194 PW_OUTPUT_DIR=../test-results-wo224 PW_JUNIT_FILE=../reports/junit-first-fe-WO-224-e2e.xml npx playwright test ../tests/frontend/e2e/work_log_admin --timeout=5000 --workers=4` → tests=48 **errors=48**(라우트 없음).
2. 구현 후 첫 E2E: 48건 중 **36 통과 / 12 실패(원인 6가지×2 뷰포트)**. 모두 **테스트 쪽 오류**: 전체 새로고침(`page.goto`)이 메모리 세션을 지워 로그인으로 돌아간 것 4가지(06-14, 07-11, 08-03 후반, 08-04), 미리보기 안내 문구와 폼 오류가 같은 문구라 strict 위반 1가지(구현 문구 변경), 파일 요청 URL에 `farm_business_id`를 붙인 것이 명세("file_id만")와 달라 정규식이 막은 1가지(**구현 수정**: `/files/{file_id}` 쿼리 제거). 재시도 초록이 아니라 원인 수정 후 통과.
3. 최종: `PW_PORT=5194 PW_OUTPUT_DIR=../test-results-wo224 PW_JUNIT_FILE=../reports/junit-fe-wo224-e2e.xml npx playwright test ../tests/frontend/e2e/work_log_admin --workers=3` → 최초 50 passed, WORK-05-03/05-07 추가 후 **54 passed (38.1s)**, tests=54 failures=0 skipped=0.
4. `cd frontend && npm test` → 47파일 495 통과(`reports/junit-fe-wo224-unit.xml`, 내 단위만 `junit-fe-wo224-unit-only.xml` 25건). `npm run typecheck` 0 오류(`tsc`는 `.vue`를 불투명하게 취급, 논리는 `.ts`에 둠). `npm run build` 성공.
5. 메뉴 회귀: `PW_PORT=5194 ... npx playwright test ../tests/frontend/e2e/menu --workers=2` → 28 통과(`reports/junit-fe-wo224-menu.xml`). 참고: 같은 명령을 `--workers=4`로 처음 돌렸을 때 부하로 로그인 전환이 늦어 4건이 `not.toHaveURL`로 실패했고(규칙 변경 때문이 아니라 같은 설정에서 `--workers=2`로 두 번 모두 통과), W1_SNAPSHOT 값 불일치 4건은 `SCR-WORK` 규칙 추가에 맞춰 SYS_ADMIN·FIELD_WORKER 값을 −1 한 뒤 해소.
6. 실백엔드: `python <scratchpad>/wo224_real.py`(저장소 밖 드라이버: 임시 스키마 생성 → 사용자·농가·필지·작형·작업코드·작업일지 시드, 마감 월 `close_period`, 충돌 일지, 인력 투입 1건(API) → uvicorn 8000 → `playwright test -c`(`*.real.ts`) → 서버 종료 → 스키마 DROP) → **3 passed (8.1s)**, `reports/junit-fe-wo224-e2e-real.xml`. 직후 `python -m app.db.sweep` → `orphan test_* schemas: 0`.

## ④ TC 통과표 (현재 `test_cases.csv` 행 기준, 모의 모드, 각 PC·모바일 뷰포트 2회)
| TC-ID | 유형 | 대상 화면(현재 행) | 결과 | 비고 |
|---|---|---|---|---|
| TC-FR-WORK-06-13-E2E | SCREEN | SCR-WORK-01 | PASS ×2 | 사이드바→목록·필터·초기화→상세 9필드+계획 대비→이력 보기, 생성 버튼 없음, 빈 상태, axe |
| TC-FR-WORK-05-03-E2E | SCREEN | SCR-WORK-01 | PASS ×2 | 계획 작업량 20 kg·실적 10 kg·달성률 50%·계획 상태, 계획 외 작업 구분(상세·목록 배지), axe |
| TC-FR-WORK-05-07-E2E | ACCEPT | SCR-WORK-01/SCR-PLAN-01 | **부분 PASS** ×2 | SCR-WORK-01 몫(계획량·실적량·달성률 표시). SCR-PLAN-01 몫은 WO-222 |
| TC-FR-WORK-06-14-E2E | ROLE | — | PASS ×2 | FO·FM만 메뉴·화면, FW·AM·SM·CO 메뉴 비노출·직접 URL 차단·요청 0건, WORK_LOG_UPDATE 없으면 정정·취소·충돌 해결 버튼 숨김 |
| TC-FR-WORK-06-15-E2E | OFFLINE | — | **부분 PASS** ×2 | PC 정정 저장 중 단절: 입력 유지·안내·복구 후 PATCH 1건·이력 1건. 모바일 오프라인 큐는 WO-223(명세: SCR-WORK-01 "오프라인: PC 미지원") |
| TC-FR-WORK-06-17-E2E | ACCEPT | — | PASS ×2 | 행 선택→정정→변경 미리보기→사유 필수→저장→이력 화면 전후 값, 낙관적 잠금 스탬프 전송 |
| TC-FR-WORK-07-10-E2E | SCREEN | SCR-WORK-01, SCR-WORK-02 | PASS ×2 | 마감 월 409 → 재오픈 안내(일반 문구 아님)·이후 정정·기록 취소 비활성+사유, SCR-WORK-02 왕복(선택 유지) |
| TC-FR-WORK-07-11-E2E | ROLE | — | PASS ×2 | FW는 SCR-WORK-01·02 모두 차단·요청 0건(본인 정정은 SCR-WORK-M-01, WO-223) |
| TC-FR-WORK-07-12-E2E | OFFLINE | — | **부분 PASS** ×2 | 기록 취소 중 단절: 사유 유지·복구 후 1건만 취소 |
| TC-FR-WORK-08-03-E2E | SCREEN | SCR-WORK-01, SCR-WORK-02 | PASS ×2 | 변경 필드·변경 전/후·수정자·수정일시·사유, 행 펼치기, 빈 상태, 읽기 전용 |
| TC-FR-WORK-08-04-E2E | ROLE | — | PASS ×2 | FO·FM만, FW·AM·SM·CO 차단·이력 요청 0건 |
| TC-FR-WORK-08-05-E2E | OFFLINE | — | **부분 PASS** ×2 | 이력 조회 단절: 안내+"다시 시도"(빈 목록 아님), 복구 후 표시 |
| TC-FR-WORK-10-12-E2E | SCREEN | SCR-WORK-M-01, SCR-WORK-01 | **부분 PASS** ×2 | SCR-WORK-01 몫: 사진 보기 모달(그리드·`/files/{file_id}`만 요청·PC 추가·취소·Esc·포커스 복귀). M-01 몫은 WO-223 |
| TC-FR-WORK-10-13-E2E | ROLE | — | PASS ×2 | 사진 취소는 일지 작성자·등록자만(관리자는 비활성+사유), 추가·취소는 WORK_LOG_CREATE 보유자에게만 보임 |
| TC-FR-WORK-10-14-E2E | OFFLINE | — | **부분 PASS** ×2 | PC 업로드 단절: 선택 파일·설명 유지·복구 후 1장만 |
| TC-FR-WORK-10-18-E2E | ACCEPT | — | **부분 PASS** ×2 | SCR-WORK-01 몫: 채널 배지(모바일/PC)·"PC 등록 n/3장 · 전체 n/5장"·PC 3장·합산 5장 한도 안내(비활성+사유)·형식 검사. 모바일 인라인(CMP-FIL-002)은 WO-223 |
| TC-FR-LABOR-05-06-E2E | SCREEN | SCR-WORK-01 | **PASS ×2 (WO-226의 미증명 해소)** | 인력 투입 선택→정정(사유 필수·작업일수)→서버 재계산 값 표시, 마감 월 409 재오픈 안내 |
| TC-FR-EQUIP-07-06-E2E | SCREEN | SCR-WORK-01 | **PASS ×2 (WO-228의 부분 PASS 해소)** | 장비 사용 정정·장비비 재계산 표시·마감 월 안내 |
통과 TC: 완전 PASS 9(06-13, 06-14, 06-17, 07-10, 07-11, 08-03, 08-04, 10-13, LABOR-05-06, EQUIP-07-06 중 10건 — 아래 합산), 부분 PASS 6(06-15, 07-12, 08-05, 10-12, 10-14, 10-18), 실패 0, skip 0.
- 합산: 대상 18건 중 **11건 완전 PASS, 7건 부분 PASS**(05-03 완전, 05-07 부분 추가).
- 케이스 ID 없는 보충 테스트(같은 파일): 동기화 충돌 해결(로컬 값 유지/서버 값 유지, 충돌 필드 정정 불가, 이력 보존, 동기화 상태 필터·딥링크 `?sync_status=SYNC_FAILED`), 기록 취소 연쇄 안내, 자재 정정(수량·COST_VIEW 없으면 금액 0건 노출), 동시 수정(낙관적 잠금 409 후 최신값 재조회·사유 유지), 서버 거절 문구 그대로 표시, 작성자 이름 폴백, 판매단가·입금·손익 비노출. 이것은 `TC-FR-WORK-04-04`(SCR-WORK-M-02, 현재 행 대상 화면에 SCR-WORK-01 없음)의 PC 해결 몫을 보여 주는 근거이기도 하다.

## ⑤ 설계 공백·불일치 (가정 포함) — 메인 세션이 PENDING_DECISIONS에 올릴 것
### A. 케이스 ↔ 명세 (qa 확인 요청, 코드·케이스를 맞추지 않음)
1. **OFFLINE 케이스 4건(WORK-06-15·07-12·08-05·10-14)**: 제목이 "모바일 — 네트워크 불안정 시 입력 보존·재시도"인데, 이 WO의 화면(SCR-WORK-01/02)은 명세가 "오프라인: PC 미지원"이다. 모바일 오프라인 입력은 SCR-WORK-M-01/02(WO-223). 이 화면에서는 "연결이 끊겨도 입력이 지워지지 않고, 안내하며, 복구 후 한 번만 저장된다"는 공통 요구만 증명했다. qa가 PD-17 방식으로 대상 화면을 M-01/M-02로 재지정하거나 "PC 몫 증명"으로 인정할지 판정 필요.
2. **FR-WORK-07(현장 작업자가 본인 일지를 수정) 케이스 07-10·07-11**: 대상 화면이 SCR-WORK-01/02인데 같은 명세(역할별 노출 제어)는 "FIELD_WORKER는 이 화면에 접근하지 않는다(본인 정정은 SCR-WORK-M-01 경로)"다. 그래서 07-11은 "FW는 이 화면이 열리지 않는다"로 증명했고, FW의 본인 정정 흐름을 보여 주는 케이스는 현재 행에 없다(M-01 정정 UI는 명세에도 없음: M-01 필드표 확인 필요). qa/설계 확인 요청.
3. **WORK-10-12·10-18**: 대상에 SCR-WORK-M-01이 섞여 있어 이 WO 몫(SCR-WORK-01)만 증명(부분 PASS).
4. **TC-FR-WORK-06-14·07-11·08-04·10-13의 "민감정보(판매단가·손익)는 FIELD_WORKER에 미노출"**: 이 화면에 판매단가·손익 데이터는 없고(요청 0건 확인) FW는 화면에 진입하지 못한다. 투입 금액(단가·자재비·인건비·장비비)은 COST_VIEW 보유자에게만 요청·표시.

### B. 설계 공백 (보수적 기본값으로 진행, 결정 필요)
1. **접근 권한(`WORK_PLAN_UPDATE` 대리 사용)**: 명세는 두 화면을 FARM_OWNER·FARM_MANAGER(Data Scope ALL_FARM)에게만 주지만 FIELD_WORKER도 `WORK_LOG_VIEW`·`WORK_LOG_UPDATE`를 가져 관리자만 가르는 코드가 없다. SCR-PLAN-01과 같은 방식으로 "`WORK_LOG_VIEW` + `WORK_PLAN_UPDATE`(FO·FM만 보유)"를 화면 진입·사이드바(`meta.permission = WORK_PLAN_UPDATE`) 기준으로 삼았다. 정정·취소·충돌 해결 버튼은 `WORK_LOG_UPDATE`가 없으면 숨김. 해결안: 전용 권한 코드(예: `WORK_LOG_ADMIN`) 또는 데이터 범위(ALL_FARM)를 아는 가드.
2. **"취소 포함 조회"(명세 상태 매트릭스)**: `GET /work-logs`에 취소 포함 쿼리가 없어 목록은 항상 취소 제외. 방금 취소한 일지는 상세 패널에 "취소됨"으로 남고 `?log=<id>`로 단건 조회는 가능. 쿼리(`include_cancelled`)가 추가되면 필터 하나만 더하면 된다.
3. **마감 여부 사전 판정**: 월·시즌 마감 상태를 읽는 API가 없어(SCR-CLOSE-01/02 미구현) 서버 `409 CLOSED_PERIOD`를 받은 뒤에야 그 일지를 마감으로 보고 정정·취소·충돌 해결·사진 추가를 비활성+재오픈 안내로 바꾼다. 작형 상태가 `CLOSED`면 처음부터 비활성. 재오픈 요청 화면(SCR-CLOSE-02)으로 가는 링크는 라우트가 없어 문구로만 안내.
4. **정정 대상 필드**: 명세 필드표대로 `details`·`category`만(`extra_data`는 서버가 받지만 화면 필드표에 없어 제외). 비우기는 서버가 400이라 화면에서 "비울 수 없습니다"로 막음. 변경 필드만 전송, 변경 없으면 요청하지 않음(서버 `no_change` 400과 같은 취지).
5. **PATCH 본문 이름**: 명세 `change_reason`, 서버는 `reason`·`change_reason` 둘 다 수용 → `reason`을 보낸다. `expected_updated_at`(낙관적 잠금)도 항상 보낸다. 409 `CONCURRENT_UPDATE`면 최신 값을 다시 불러오고 입력한 사유는 유지.
6. **충돌 해결은 일지 단위 일괄**: API가 필드별 선택을 받지 않아(`resolution` 하나) "로컬 값 유지/서버 값 유지"가 충돌한 모든 필드에 적용된다고 화면에 알린다. 사유는 선택(ADR-0148·0176 §4, 빈 값은 보내지 않음).
7. **사진 취소 권한**: 일지 작성자 또는 사진 등록자만(WO-210 B-4(b)). 관리자(FO·FM)가 타인 일지의 타인 사진을 보면 "취소" 버튼은 비활성+사유. 업로드는 PC 채널로 고정(`channel=PC`), 설명 선택, 형식·크기는 클라이언트도 검사.
8. **바이너리 통신(공유 클라이언트의 한계)**: `src/api/client.ts`(동결)는 JSON만 보내고 읽는다. 사진 업로드(multipart)와 이미지 조회(Blob; `<img src>`는 토큰을 못 실음)는 `features/work_log_admin/files.ts`에서 같은 메모리 토큰으로 `fetch`하고, 401이면 공유 클라이언트에 가벼운 `GET /auth/me`를 시켜 갱신한 뒤 한 번 재시도한다. WO-223(모바일 사진)도 같은 문제를 만난다.
9. **이름 표시**: 작성자·수정자는 `GET /fields/{id}/assignments`(FIELD_ASSIGN: FO·FM 보유)로 이름을 찾고, 현재 사용자는 `/auth/me` 표시 이름, 못 찾으면 "작성자(이름 확인 불가)"/"수정자(이름 확인 불가)". 사용자 이름을 id로 묻는 전용 API가 없다.
10. **하루 환산 시간**: 인력 정정 폼은 `GET /farm-businesses/{id}`(ACCOUNT_MANAGE)에서만 읽을 수 있어 FO만 실제 값을 쓰고 FM은 기본 8시간(WO-226 §5 A-2와 같은 공백).
11. **자재 정정 폼**은 WO-225의 `features/material/components/UsageCorrectForm.vue`를 그대로 마운트(무수정)한다. WO-225가 그 컴포넌트 props·이벤트를 바꾸면 이 화면(`UsagePanel.vue`)도 같이 확인해야 한다(현재 typecheck·build·E2E 통과).
12. **동기화 실패 행 강조**: 명세 "강조 표시(G9)"를 색만이 아니라 "충돌 검토 대기" 텍스트 배지+행 강조로 구현. 동기화 상태 필터와 딥링크 `?sync_status=SYNC_FAILED`(SCR-WORK-M-02의 "관리자 검토 큐" 진입용)·`?log=<id>`(SCR-WORK-02에서 돌아오기)를 지원.
13. **페이지네이션 없음**: 목록 API가 `limit`을 무시하므로 전체를 받는다(페이지네이션은 W5).

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- **공유 파일 변경 요청(`frontend/src/api/client.ts`, 동결)**: `ApiClient`에 멀티파트 전송(`postForm`)과 Blob 응답(`getBlob`)을 추가하면 `features/work_log_admin/files.ts`의 직접 `fetch`·토큰 재시도 코드를 없앨 수 있고 WO-223이 같은 코드를 또 만들지 않아도 된다.
- **사이드바 규칙**: 위 ②. 병렬 WO가 `sidebarRule.ts`·`menu_screen.spec.ts`를 같이 고치므로 최종 병합 시 `W1_SNAPSHOT`(현재 SYS_ADMIN 18, FARM_OWNER 25, FARM_MANAGER 22, FIELD_WORKER 17)를 다시 읽고 맞출 것.
- **WO-223(모바일)**: 관리자 검토 큐 링크는 `/work-logs?sync_status=SYNC_FAILED` 또는 `/work-logs?log=<work_log_id>`. 모바일 사진 인라인 UI(CMP-FIL-002)와 오프라인 큐는 WO-223 몫.
- **WO-229(W2 게이트)**: 실백엔드 E2E 근거 `reports/junit-fe-wo224-e2e-real.xml`(드라이버는 저장소 밖 스크래치, 절차는 ③-6). 마감 월은 `close_period`(MONTHLY_CLOSE, `is_active`) 행으로 재현.
- qa(WO-216 계열): ⑤ A-1~A-4 판정, 사이드바 W1_SNAPSHOT 병합, 트레이서빌리티 증거 JUnit 연결(`@trace FR-WORK-06/07/08/10`, 테스트 이름에 TC-ID).

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션. JUnit: `reports/junit-first-fe-WO-224-unit.xml`·`junit-first-fe-WO-224-e2e.xml`(구현 전 실패), `junit-fe-wo224-e2e.xml`(50 통과), `junit-fe-wo224-unit.xml`(전체 495)·`junit-fe-wo224-unit-only.xml`(내 25), `junit-fe-wo224-menu.xml`(28), `junit-fe-wo224-e2e-real.xml`(실백엔드 3).

## ⑧ 남은 일
- qa: ④ 부분 PASS 6건의 판정(§5 A-1~A-3), 사이드바 병합 확인.
- 메인: §5 B-1(관리자 전용 권한 코드), B-2(취소 포함 쿼리), B-3(마감 상태 조회), ⑥의 `ApiClient` 확장 요청을 PENDING_DECISIONS에 기록.
- WO-223: 모바일 정정·사진·오프라인 케이스, SCR-WORK-M-02의 관리자 검토 링크 연결.
