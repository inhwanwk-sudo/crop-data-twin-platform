# RESULT-WO-223 — 모바일 작업일지 빠른입력 + 오프라인 큐(IndexedDB)·충돌 확인 + 모바일 홈 연결 (FR-WORK-01~05)

## ① 요약
**판정: 조건부 PASS (자기 보고, qa 재검증 전). 모의 모드(네트워크 경계 가짜) E2E만 실행 — 실백엔드 E2E 미실행.**
- 구현 후 E2E: 내 폴더 37건 × 2뷰포트(1280×800·390×844) = **74 통과 / 실패 0 / skip 0**. 회귀(home·menu·work_plan 포함) **152 통과 / 0 실패**. 단위 52건(신규) 통과, `npm test` 47파일 495 통과, `npm run typecheck` 0 오류, `npm run build` 성공, axe(serious/critical) 위반 0(M-01 입력·결과, M-02 빈 화면·대기·충돌, 두 뷰포트).
- 조건부 사유(숨기지 않음): ① 실백엔드 E2E 미실행(온라인 등록·오프라인→복구·충돌 3건은 WO-229에서 필요). ② TC-FR-WORK-05-03/05-07의 SCR-WORK-01(PC)은 WO-224 소관이라 모바일 입력 화면의 "계획 대비 실적" 표시로만 증명(부분). ③ 사진 업로드는 서버가 멱등 키를 주지 않아 "응답 유실 후 재시도" 시 중복 가능성(§5 B-4).
- 커밋·푸시·설치·git 되돌리기·운영 DB 접근·.env 값 기록·DDL/명세/케이스/매트릭스 변경 0건. 새 패키지 0건(`idb`만 사용).

## ② 변경 파일
신규 `frontend/src/offline/`: `types.ts, retry.ts, results.ts, storage.ts, store.ts(MemoryStore), idbStore.ts(idb), engine.ts, transport.ts, service.ts, autostart.ts`.
신규 `frontend/src/features/work_log_mobile/`: `routes.ts, formModel.ts, lookups.ts, view.ts, work_log_mobile.css, components/OutboxBadge.vue, pages/{WorkLogQuickPage,SyncConflictsPage}.vue`.
테스트: `tests/frontend/unit/offline/{retry,results,storage,formModel,engine}.test.ts`, `tests/frontend/e2e/work_log_mobile/{work_log_quick,work_log_offline,work_log_conflicts}.spec.ts` + `support/{fakeWork,helpers}.ts`.
**공유 파일(최소 수정)**: `frontend/public/sw.js`(정적 자산·앱 셸 캐시, `importScripts('/sw-push.js')` 추가 — 총괄 지시; `/api/*` 미캐시), `frontend/src/features/home/pages/MobileHomePage.vue`(import 1줄 + `<OutboxBadge />` 1줄). 수정 가능 경로 밖은 이 둘뿐(WO 본문·총괄이 허용).
기록: WO-223 진행 로그, JUnit `reports/junit-first-fe-WO-223-unit.xml`·`junit-first-fe-WO-223-e2e.xml`(구현 전 실패: 5파일 실패 / 74건 오류), `reports/junit-fe-wo223-e2e.xml`(구현 후 152 통과).

화면: SCR-WORK-M-01 = `/m/work/new[?plan_id=|?draft=]`, SCR-WORK-M-02 = `/m/work/conflicts`(둘 다 셸 안, `WORK_LOG_CREATE`). 총괄 지시 (2): 저장 완료 패널에서 `MATERIAL_CREATE` 보유자에게 `/m/work/{work_log_id}/materials`(WO-225) 링크 "자재 사용 기록 보기·수정"을 연결.

## ③ 실행 명령과 최초 실행
1. 구현 전: `npx vitest run tests/frontend/unit/offline` → 5파일 전부 실패(모듈 없음). `PW_PORT=5193 … PLAYWRIGHT_JUNIT_OUTPUT_FILE=../reports/junit-first-fe-WO-223-e2e.xml npx playwright test ../tests/frontend/e2e/work_log_mobile --timeout=5000` → 74건 오류.
2. 구현 후 단위 52/52 통과(첫 실행). E2E 첫 실행: 74 중 68 통과 / 6 실패 — 원인은 **구현 결함 1가지**(카메라용 파일 입력이 `multiple`이 아니어 여러 장 선택 불가) → `multiple` 추가 후 74/74. 테스트 코드 쪽 typecheck 오류(Buffer 전역 타입, vi.fn 타입)는 헬퍼·캐스트로 해소.
3. 최종: `PW_PORT=5193 PW_OUTPUT_DIR=../test-results-wo223 PW_JUNIT_FILE=../reports/junit-fe-wo223-e2e.xml npx playwright test ../tests/frontend/e2e/{work_log_mobile,home,menu,work_plan} --workers=6` → **152 passed, 0 failed, 0 skipped**. `npm test`·`npm run typecheck`·`npm run build` 모두 통과.

## ④ TC 통과표 (모의 모드, 양 뷰포트)
| TC-ID | 유형 | 결과 | 비고 |
|---|---|---|---|
| WORK-01-04 / 02-04 / 03-04 | SCREEN | PASS | 진입→작형·작업코드→저장→"저장되었습니다"+최근 기록, 계획 사전선택, 필드 오류, 전체 입력(자재·인력·장비·사진), 사진 규칙, 예외 작업, 임시저장→M-02 확인 |
| WORK-04-04 | SCREEN(M-02) | PASS | 충돌=관리자 검토 대기+읽기 전용 비교(해결 버튼 없음), 4xx 다시 보내기(같은 임시ID), 수정 후 재저장(같은 항목), 빈 상태, 다른 기기 충돌 |
| WORK-01-05 / 02-05 / 03-05 / 04-05 / 05-04 | ROLE | PASS | FO·FM·FW 진입, SM·AM·CO·SA 직접 URL 차단(forbidden), 금액 요소·요청 없음, 구간별 CREATE 권한 비노출 |
| WORK-01-06 / 02-06 / 03-06 / 04-06 / 05-05 | OFFLINE | PASS | 차단→임시저장→복구 자동 전송, 응답 유실 후 DUPLICATE(서버 1건), 5xx 보존, M-02 오프라인 유지, 캐시된 계획으로 오프라인 입력 |
| WORK-01-08 | ACCEPT | PASS | 3단계, 소요시간 어노테이션 기록(테스트 환경 수 초; 실사용 측정은 TC-NFR-WORK-01-01 몫), 터치 48px·16px 검사 |
| WORK-03-07 / 03-09 | ACCEPT | PASS | 일지+자재1+인력1 → 서버 1건+하위 2행·완료 표시; 사진 별도 큐(실패 재시도 표시, 일지 재전송 없음, 415 최종 실패+다시 보내기) |
| WORK-05-03 / 05-07 | SCREEN/ACCEPT | **부분 PASS** | 모바일에서 계획 연결·"계획 100 kg · 실적 80 kg · 달성률 80%". SCR-WORK-01(PC) 화면은 WO-224 |
| PLAN-03-04 / 03-06 | SCREEN/OFFLINE | PASS(WO-222 부분 증명 완결) | 홈 링크→M-01 계획 선택, 오프라인 입력 보존·복구 1회 전송·홈 임시저장 배지 |
추가(비 TC): 토큰 만료(401 TOKEN_EXPIRED) 조용히 갱신 후 재전송 1건, 리프레시 만료(AUTH_REQUIRED)→로그인 이동 후에도 로컬 유지·재로그인 후 자동 전송, 저장 공간 80%↑ 경고+새 사진 차단+입력 저장 계속. 단위: 백오프 30s/2m/10m/15m, 4xx 무재시도, 충돌 불재시도, 401 로컬 유지, 100건 분할, 사진 큐 규칙, 3일 정리.

## ⑤ 설계 공백·불일치 (가정) — 메인이 PENDING_DECISIONS에 올릴 것
### A. 케이스 ↔ 명세 (qa)
1. WORK-05-03/05-07의 대상이 SCR-WORK-01(PC)인데 이 WO 목록에 있음: 모바일 입력 화면의 계획 대비 표시로만 증명. 완결은 WO-224와 합산 판정.
2. 명세(저장→SCR-HOME-M-01 이동)와 달리 저장 후 **결과 패널(홈으로 / 계속 기록하기)** 을 먼저 보여 줌(케이스 01-08 "저장 완료 안내, 목록에 즉시 표시" 충족 목적).
### B. 설계 공백 (보수적 기본값)
1. **온라인도 `/work-logs/sync` 단일 경로**: 명세 "POST /work-logs → 하위 순차 호출" 대신 일지+자재·인력·장비를 한 항목으로 원자·멱등 저장(ADR-0175). `POST /work-logs` 단건은 모바일 화면이 쓰지 않음.
2. **금액·단가 입력란 없음**: 자재는 `unit_price_type=STANDARD`만, 인력 `worker_id`·단가 미전송, 장비 시간만. 단가는 서버 계산(ADR-0176).
3. **편집 가능 항목**: 미전송(LOCAL_SAVED)·서버 거절(4xx) 항목만 수정(같은 client_temp_id). 응답이 불확실한 SYNC_PENDING은 수정 불가(수정 시 서버 저장분과 충돌 위험). 충돌 항목은 수정·재전송 불가.
4. **사진 업로드 멱등 부재**: 응답 유실 후 재시도하면 같은 사진이 2장 올라갈 수 있음(서버 한도 5장). 서버 측 사진 멱등 키(예: client photo id) 필요 여부 결정 요청.
5. **충돌 일지의 사진**: 충돌 중에는 업로드 보류, 관리자가 해결해 서버 상태가 SYNCED가 되면(상태 새로고침) 그 일지로 올림.
6. 오프라인 목록(작형·작업코드·계획·장비 코드)은 마지막 조회본을 IndexedDB 캐시에 저장(계획 행은 금액 제거). 최근 사용 작형 사전입력.
7. 사진 입력: 카메라 우선(`capture`) 입력 + "앨범에서 선택" 보조 입력. HEIC는 서버 변환.
8. 토큰이 메모리뿐이라 오프라인에서 새로고침하면 로그인 불가(ADR-0160) — 열려 있는 세션에서만 오프라인 입력 가능, 보관분은 다음 로그인 후 전송. 여러 탭 동시 동기화는 서버 멱등으로 안전(탭 간 잠금 없음).
9. 4xx 중 408·429는 재시도 대상으로 분류(명세는 "4xx 재시도 없음"만 언급).

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- **S-1 (선택, api client)**: multipart 지원 옵션(Content-Type 자동·FormData 비직렬화). 지금은 `offline/transport.ts`가 fetch로 직접 업로드하고 401이면 `GET /auth/me`로 토큰 갱신 후 1회 재시도.
- 홈 하단 탭·알림 탭 → M-02 진입 링크(명세 "알림 탭에서 열린다")는 WO-227/홈 소유자 연결 필요. 지금은 입력 화면 헤더·홈의 "동기화 상태" 배지 링크로 진입.
- WO-229: 실백엔드 E2E(온라인 등록, 오프라인 저장→복구→DUPLICATE, 충돌) 필요. 응답 형태는 RESULT-WO-204/204c·백엔드 스키마를 읽어 맞춤.
- 사이드바 항목 추가 없음(`sidebarRule.ts`·`menu_screen.spec.ts` 변경 없음, menu 28건 회귀 통과).

## ⑦ Evidence
커밋은 웨이브 종료 시 메인. `@trace FR-WORK-01~05`(+FR-PLAN-03, FR-AUTH-04)가 모든 소스·테스트 머리에 있음.

## ⑧ 남은 일
qa: A-1·A-2 판정, 실백엔드 E2E(WO-229), 실기기(저장 공간·카메라) 확인. 메인: B-1·B-4·B-9 결정 기록.
