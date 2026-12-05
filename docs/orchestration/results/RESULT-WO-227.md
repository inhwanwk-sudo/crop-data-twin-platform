# RESULT-WO-227 — 알림함·푸시 구독 UI (FR-PLAN-06)

## ① 요약·판정
**조건부 PASS (자기 보고, qa 재검증 전).** SCR-NOTIF-01(알림함, PC 좌우 분할 + 모바일 1열)과 SCR-NOTIF-M-02(푸시 알림 설정)를 구현했다. PD-10 보류는 사용자의 자동 승인 지시에 따라 해제했고(PD-227 기록), QA-D-052(구독 UI 부재)를 해소했다. 모의 모드 E2E 22건(PC 1280x800 + 모바일 390x844) 통과, 실백엔드 E2E 1건 통과(알림 목록·읽음 PATCH·push-config·구독 POST·목록·DELETE). 실기기·iOS PWA 푸시는 자동 검증 불가 → 수동 점검표.
조건: ① `sw.js` 에 `importScripts('/sw-push.js')` 한 줄이 들어가야 실제 알림 표시·클릭 이동이 동작한다(공유 파일 변경 요청, §⑥). ② FR-PLAN-06 케이스의 대상 화면에 SCR-NOTIF-M-02 반영은 qa(§⑤).

## ② 변경 파일 (수정 가능 경로 밖 변경은 아래 3건뿐, 모두 지시·요청 범위)
신규 `frontend/src/features/notification/`: `routes.ts`, `types.ts`, `rules.ts`, `push.ts`, `api.ts`, `cache.ts`, `notification.css`, `pages/NotificationListPage.vue`, `pages/PushSettingsPage.vue`
신규 테스트: `tests/frontend/unit/notification/{rules,push}.test.ts`, `tests/frontend/e2e/notification/notification.spec.ts`, `tests/frontend/e2e/notification/support/fakeNotif.ts`, `tests/frontend/e2e-real/notification_real.spec.ts`
경로 밖(지시에 따름):
- `frontend/src/features/home/pages/MobileHomePage.vue` — 헤더에 알림함 링크 1개(+ 감싸는 div) (WO-222 소유 파일, 지시된 최소 수정)
- `frontend/public/sw-push.js` — 신규 별도 파일(push·notificationclick 핸들러). `sw.js` 는 건드리지 않음
- `docs/orchestration/ops_checks/push_manual_checklist.md`(신규), `docs/orchestration/PENDING_DECISIONS.md`(PD-227 추가), `docs/orchestration/wo/WO-227.md`(진행 로그)
보고서: `reports/junit-first-fe-WO-227-unit.xml`, `reports/junit-first-fe-WO-227-e2e.xml`, `reports/junit-fe-wo227-e2e.xml`, `reports/junit-fe-wo227-e2e-real.xml`. (`reports/junit-fe-unit.xml` 은 vitest 기본 출력이라 실행마다 덮어써진다.)
`sidebarRule.ts`·`menu_screen.spec.ts` 는 수정하지 않았다(알림 라우트에 권한이 없어 사이드바 기대 개수가 변하지 않음 — 메뉴 스펙 재실행으로 확인).

## ③ 실행 명령과 실제 출력
| 단계 | 명령 | 결과 |
|---|---|---|
| 최초(구현 전) 단위 | `npx vitest run ../tests/frontend/unit/notification` | 모듈 없음으로 2 파일 실패 → `reports/junit-first-fe-WO-227-unit.xml` (tests=2 failures=2) |
| 최초(구현 전) E2E | `PW_PORT=5198 PW_OUTPUT_DIR=../test-results-wo227 PW_JUNIT_FILE=../reports/junit-first-fe-WO-227-e2e.xml npx playwright test ../tests/frontend/e2e/notification` | **22건 중 22 실패(failures=14, errors=8 타임아웃), 통과 0, skip 0** |
| 구현 후 단위 | `npm test` | **47 파일 / 495 테스트 통과**(이 WO 27: rules 13 + push 14) |
| 구현 후 E2E | 위와 같은 환경변수, `PW_JUNIT_FILE=../reports/junit-fe-wo227-e2e.xml` | **22 passed / 0 failed / 0 skipped** (`tests="22" failures="0" skipped="0" errors="0"`) |
| 회귀 | `npx playwright test ../tests/frontend/e2e/menu/menu_screen.spec.ts ../tests/frontend/e2e/home` | 44 passed (홈 링크 추가 후) |
| 빌드 | `npm run build` | 성공 |
| 타입 | `npm run typecheck` | 이 WO 파일 오류 0. 전체는 오류 6건 — 모두 WO-223 진행 중 파일(`work_log_mobile`·`work_log_admin` 의 `Buffer`, `@/offline/*`·`work_log_mobile/formModel` 미존재 import) |
| 실백엔드 E2E | 임시 개발 스키마 `test_<hex>` 생성(DDL 001+004~025) → 사용자·알림 2건 시드 → uvicorn(프로세스 환경변수 DEV_SCHEMA, VAPID 공개키만) → `npx playwright test -c playwright.real.config.ts notification_real` (`D:\` 경로) → 스키마 DROP | **1 passed**, 종료 후 `python -m app.db.sweep` → `orphan test_* schemas: 0` |

실백엔드에서 확인한 것: FIELD_WORKER 로 `GET /me/notifications`(2건), 행 선택 시 `PATCH .../read` 200 1회, `GET /me/push-config` 200, 켜기 → `POST /me/push-subscriptions` 201, `GET /me/push-subscriptions` 목록(`push.example.test` 호스트 라벨), 끄기 → `DELETE .../{id}` 204. 브라우저 push API 만 스텁(외부 푸시 서버 미호출). 운영 farm_db public 미접근, `.env` 값 미기록, VAPID 개인키 미접근(공개키 테스트 값만).

## ④ TC 통과표 (현재 `test_cases.csv` 행 기준)
| TC-ID | 유형 | 결과 | 근거 테스트(이름 접두 `TC-…-E2E`, PC·모바일 둘 다) |
|---|---|---|---|
| TC-FR-PLAN-06-06-E2E | SCREEN | PASS | SCR-HOME-M-01 알림 링크 → SCR-NOTIF-01 → 알림 열기 → SCR-PLAN-01 흐름; 목록(읽지 않음 표시·행 선택 읽음·모두 읽음·필터·빈 상태·조회 실패 재시도) |
| TC-FR-PLAN-06-07-E2E | ROLE | PASS | 7역할 모두 알림함·설정 진입, FIELD_WORKER 는 홈으로, 권한 없는 역할·시장위험(Extended)은 비활성+사유, 금액 문구·판매/정산/손익 요청 없음, 비로그인은 /login |
| TC-FR-PLAN-06-08-E2E | OFFLINE | PASS | 오프라인에서 목록 유지, 읽음 표시 보존 후 복구 시 PATCH 1회; 설정 화면 켜기 변경 대기 → 복구 후 POST 1회(프롬프트 재요청 없음) |
| TC-FR-PLAN-06-11-E2E | ACCEPT | PASS | 알림 확인·읽음 전환, 구독 등록(권한 요청은 탭 안에서만·`applicationServerKey`=VAPID 공개키 65바이트·본문 `{endpoint,p256dh_key,auth_key}`), 해제(서버 DELETE + 브라우저 구독 해제), 4상태+서버 키 없음, 거부·등록 실패 시 값 에코 없음, 기기별 해제 |
각 E2E 에서 axe(wcag2a/2aa/21a/21aa) serious·critical 위반 0(PC·모바일). 정의된 케이스를 약화·skip 한 것 0건. 구독 UI 요구로 보류한 케이스 0건(PD-10 해제로 정지·보고 조건 해소).

## ⑤ 설계 공백·불일치 (가정 포함, PD-227 에도 기록)
1. **케이스-명세 불일치(qa 정정 요청)**: TC-FR-PLAN-06-06 의 대상 화면은 "SCR-NOTIF-01, SCR-HOME-M-01, SCR-PLAN-01" 이고 TC-FR-PLAN-06-11 은 SCR-NOTIF-M-02 를 쓴다. SCR-NOTIF-M-02 가 FR-PLAN-06 의 "관련 FR" 에 매핑되도록 명세 §1 화면 목록(관련 FR 열: 현재 "ADR-0052/ADR-0009")과 06-06/06-07/06-08 의 대상 화면에 SCR-NOTIF-M-02 반영이 필요하다(qa). 코드·케이스는 그대로 두었다.
2. **명세-API 필드명**: 명세 필드표는 시각을 `created_at` 으로 쓰나 API 는 `occurred_at`(`created_at` 없음). `occurred_at` 사용.
3. **명세-API 불일치(푸시 설정)**: 명세 SCR-NOTIF-M-02 의 API 매핑은 `DELETE /me/push-subscriptions`(식별자 없음)이나 API 명세 v1.17+ 는 `DELETE /me/push-subscriptions/{id}` 로 정정되어 있고 백엔드도 이쪽(id 없는 DELETE 미구현). 정정된 쪽을 사용. 기기 목록의 "기기명·최근 사용"은 DDL 에 열이 없어(RESULT-WO-211 §6) 푸시 서비스 호스트와 등록일만 표시한다.
4. **가정**: ① 일괄 "모두 읽음"은 일괄 API 가 없어 읽지 않은 항목마다 PATCH. ② 유형·기간 필터는 서버 질의가 없어 가져온 최대 200건에 클라이언트 적용(`unread_only` 미사용). ③ 행 선택 = 읽음 처리(명세 필드표 "행 선택 시 PATCH 자동 전환"), "알림 열기" = 이동(읽음 보장 후). ④ "알림 열기" 대상: 계획 관리 권한자 `/work-plans`, 그 외 WORK_PLAN_VIEW 보유자 `/m/home`, 그 외 비활성+사유. ⑤ 이 기기의 서버 행 식별자(`subscription_id`, 비밀 아님)만 `localStorage` 에 보관하고 endpoint·키는 저장·표시·로그하지 않음. ⑥ 모바일 하단 탭 '알림'은 모바일 셸(W3)이 아직 없어 홈 헤더의 링크로 대체. 설정 진입은 알림함의 "알림 설정" 링크(명세: 더보기 > 알림 설정).
5. **한계(자동 검증 불가)**: 실제 푸시 서비스 수신·서비스 워커 `push`/`notificationclick`·iOS 홈 화면 앱 푸시는 수동 점검표(`docs/orchestration/ops_checks/push_manual_checklist.md`) 대상. 개발 서버·모의 모드에서는 PWA 셸이 서비스 워커를 등록하지 않으므로 설정 화면이 켜기 시 `/sw.js` 를 직접 등록한다(운영 빌드는 이미 등록됨).

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- **WO-223(또는 병합 담당)**: `frontend/public/sw.js` 에 `importScripts('/sw-push.js')` 한 줄 추가(최상단 권장). `sw-push.js` 는 push(제목 "영농경영플랫폼", 본문=업무 요약, `url` 은 같은 출처 경로만 허용)와 notificationclick(열린 창 포커스+이동, 없으면 새 창)을 처리한다. 이 줄이 없으면 구독은 되지만 알림 표시가 브라우저 기본 동작에 맡겨진다.
- **WO-222 소유자**: 홈 헤더 링크 추가는 `MobileHomePage.vue` 1곳(감싸는 `div` + `RouterLink`). 병합 시 충돌하면 링크만 살리면 된다.
- **qa**: ① 위 ⑤-1 케이스 대상 화면 재지정. ② `tests/qa` 라우트 린터의 `/me/*` 허용 목록은 WO-211 요청과 동일. ③ `notification_real.spec.ts` 는 근거 자료(TC 미주장), 실행은 `E2E_USERS_JSON` + API 의 `VAPID_PUBLIC_KEY` 필요.
- **W3(모바일 셸/홈 PC)**: 하단 탭 '알림'과 안 읽은 개수 배지를 모바일 셸에서 이 라우트(`/notifications`)에 연결. 푸시 payload 의 `url` 은 서버가 `/notifications` 로 고정해 보낸다.
- 새 사이드바 항목은 없다(`SCR-NOTIF` 은 DDL 12 시드에 이미 있고 이제 라우트가 연결되어 링크가 된다).

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션. 매트릭스·`test_cases.csv` 수정 없음(qa 전용).

## ⑧ 남은 일
- `sw.js` 의 `importScripts` 한 줄(WO-223 병합), 수동 점검표 실기기 수행, qa 의 케이스 대상 화면 재지정, W3 모바일 하단 탭 연결.
