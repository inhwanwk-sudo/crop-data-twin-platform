# RESULT-WO-010 — 프런트 셸·Sidebar(nav_menu 연동)·SCR-MENU-01 (FR-MENU-01)

## ① 요약
- 판정: **FE 3건(TC-FR-MENU-01-11·12·15 E2E) PASS (자기 보고; qa 독립 검증 전)**. skip 0(대상 케이스 기준). FR-MENU-01 완료 주장은 하지 않는다(커밋·qa·TC-FR-MENU-01-10 BE 테스트 승격 대기).
- 구현: AppShell(헤더·Sidebar·본문, 모바일 드로어), Sidebar(GET /nav-menu-items 트리, 하드코딩 없음, 역할별 노출), SCR-MENU-01(그룹 관리/하위메뉴 관리 탭, 등록·수정·사용중지(사유 필수), 직접 URL 차단), `/forbidden` 화면.
- **검증 방식 두 가지(구분해 읽을 것)**
  1. **모의 모드 E2E(공식 JUnit)**: 로그인은 WO-008 모의 어댑터(farmer01), nav-menu·role-permissions는 Playwright 네트워크 경계에서 가짜 응답(`tests/frontend/e2e/menu/support/fakeBackend.ts`, API 명세 §14.2 동작 재현). 7개 역할 모두 시험.
  2. **실백엔드 E2E(보조 증거)**: WO-009 nav_menu API·WO-003 인증·WO-004 authz를 임시 스키마(`test_<hex>`)에서 uvicorn으로 띄워 연결, 6건 통과(§3). 스키마는 DROP 완료. public 접근 없음.
- 접근성: axe(wcag2a/2aa/21a/21aa) serious·critical 위반 0 — 화면 흐름·역할·Sidebar 케이스 끝에서 PC(1280×800)와 모바일(390×844) 모두 확인. 최초 실행에서 `color-contrast`(`--color-text-muted` on `--color-bg-app` 4.4:1) 1건이 나와 본문 설명 색을 `--color-neutral-700`으로 바꿔 해소.

## ② 변경 파일 (수정 가능 경로 밖 0건)
- `frontend/src/shell/`: `AppShell.vue`, `SidebarNav.vue`, `ForbiddenPage.vue`, `navTree.ts`(파싱·가시성 규칙), `navStore.ts`, `access.ts`(권한 추론), `apiClient.ts`, `guard.ts`(`requirePermission`, 라우트 meta `screenPrefix`/`permission` 타입), `layout.ts`(`withShell`)
- `frontend/src/features/menu/`: `routes.ts`, `api.ts`, `rules.ts`, `pages/MenuManagePage.vue`, `components/ReasonDialog.vue`
- `tests/frontend/e2e/menu/`: `menu_screen.spec.ts`, `support/fakeBackend.ts`, `support/helpers.ts`, `real/menu_real.real.ts`(기본 testMatch 밖, 실백엔드용)
- `tests/frontend/unit/menu/`: `navTree.test.ts`, `rules.test.ts`
- 산출물: `reports/junit-fe-e2e.xml`, `reports/junit-fe-unit.xml`, `reports/junit-fe-e2e-menu-real.xml`
- 이 RESULT, WO-010 진행 로그 1줄

## ③ 실행 명령과 최초 결과
테스트 먼저: E2E·단위 테스트를 구현 전에 작성했다(정직하게: 구현 직후 첫 실행에서 `홈 화면에 Sidebar 없음`으로 18건 실패 → 아래 §5-1 때문에 테스트가 셸 화면으로 로그인하도록 조정, 그다음 라벨 충돌·대비 1건 수정).
- `cd frontend && npx vitest run` → **10 파일 82건 통과**, 실패 0, skip 0 (`reports/junit-fe-unit.xml`; 메뉴 관련 신규 단위 17건 포함).
- `cd frontend && npx playwright test ../tests/frontend/e2e/menu` → **22 passed** (메뉴 11 시나리오 × PC·모바일) → 전체 `npx playwright test`: **44건 중 43 통과, 1 skip(WO-008의 "터치 타깃 44px" 테스트가 PC 프로젝트에서 조건 분기로 skip — 이번 WO 소관 아님), 실패 0** (`reports/junit-fe-e2e.xml`).
  - 참고: WO 검증 명령의 `npx playwright test tests/frontend/e2e/menu`는 frontend 디렉터리 기준이라 경로를 `../tests/frontend/e2e/menu`로 실행했다(config의 testDir 때문).
- `npm run typecheck`(tsc, src + tests) → 오류 0. `npm run build` → 성공(MenuManagePage 16 kB, AppShell 3.4 kB, 코드 분할).
- 실백엔드: 임시 스키마 생성(`python -m app.db.devschema create` 상당, 사용자 4명 시드) → `uvicorn app.main:create_app --factory` → 스크래치 설정으로 `menu/real/*.real.ts` 실행 → **6 passed** (`reports/junit-fe-e2e-menu-real.xml`) → 스키마 DROP. 비밀번호·접속 문자열은 파일·로그·RESULT에 기록하지 않았다(사용자 계정은 일회용, 프로세스 환경변수 `E2E_USERS_JSON`으로만 전달).
  - 재현: `cd frontend && E2E_USERS_JSON=<{"users":{"FARM_OWNER":{"user_id","password"},"SYS_ADMIN":..,"FARM_MANAGER":..,"FIELD_WORKER":..}}> npx playwright test -c <testMatch '**/*.real.ts', testDir tests/frontend/e2e/menu/real, baseURL vite 5176 구성>` (구성 파일은 frontend 루트 밖 수정 불가라 저장소에 넣지 않았다).

## ④ TC 통과표
| TC | 유형 | 결과 | 검증 내용 |
|---|---|---|---|
| TC-FR-MENU-01-11(E2E) | SCREEN | PASS (모의 PC·모바일 + 실백엔드 FO·SA) | Sidebar '설정'→'메뉴 관리' 진입, 그룹 7행·화면 필드표 열, 하위메뉴 등록(클라이언트 검증, 중복명 서버 field_errors 표시), 수정(변경 필드만 전송, 소속 그룹 변경 불가), 사용중지(사유 없으면 전송 안 함, 사유 기록, DELETE 호출 0), 409 표준 오류 메시지, 그룹 사용중지 시 하위메뉴 경고 |
| TC-FR-MENU-01-12(E2E) | ROLE | PASS (모의: FO·SA 허용 + FM·FW·SM·AM·CO 5역할 차단, 실백엔드: FO·SA·FM·FW) | 비허용 역할은 Sidebar에 '메뉴 관리'·'설정' 그룹 없음, URL 직접 진입(로그인 redirect 후)도 `/forbidden`, 등록·수정·사용중지 버튼 0, 쓰기 API 호출 0. FIELD_WORKER 포함 전 비허용 역할: 판매단가·입금액·순이익·수익률 문구 미렌더, 판매·정산·손익 API 요청 0 |
| TC-FR-MENU-01-15(E2E) | ACCEPT | PASS (모의 + 실백엔드) | 7그룹·하위 26개(시드) 트리, `sort_order` 순서, 하위메뉴 사용중지 후 Sidebar에서 사라져 25개, `permission_code` 있는 항목은 권한 없는 역할에 비노출, 서버가 이름을 바꾸면 Sidebar가 따라감(하드코딩 아님) |

## ⑤ 설계 공백·불일치 (PENDING_DECISIONS PD-22부터 올려 달라고 메인 세션에 요청 — 내 경로 밖이라 직접 쓰지 않음; 모두 보수적 기본값으로 진행)
1. **홈(`/`)이 셸 밖**: 로그인 후 도착하는 `HomePlaceholder`(WO-008 임시)가 Sidebar를 가지지 않는다. `App.vue`·`home/routes.ts`는 내 수정 경로 밖이라 `withShell()` 헬퍼만 제공했고 메뉴 화면만 셸 안에 있다. 테스트는 셸 화면(`/forbidden`)으로 redirect 로그인한다. → 공유 파일 변경 요청 §6.
2. **현재 사용자·권한을 알려주는 엔드포인트 없음**(WO 전제와 동일). 기본값: `GET /role-permissions`(AUTH_ROLE_GRANT 호출 가능자=FO·SA)를 탐침으로 쓰고, 응답에서 "탐침 권한을 가진 모든 역할이 P도 가진다"일 때만 사용자가 P를 가진 것으로 추론(`shell/access.ts`, 단위 테스트 있음). 403·오류는 전부 "권한 없음"(fail-closed). 현재 NAV_MENU_MANAGE 판정에만 정확히 맞고(FO·SA 동일 집합), 다른 권한 코드를 쓰는 화면이 늘면 한계가 있다. **필요 결정**: `GET /auth/me`(역할·권한) 신설 또는 토큰 claim 추가. 코드에 `TODO` 표시.
3. **SCR-MENU-01 조회 범위 불일치**: 화면 설계서는 "조회는 로그인 사용자 누구나, 등록·수정·사용중지는 NAV_MENU_MANAGE"인데, WO·TC-12는 "그 외 역할은 메뉴·URL 직접 진입 모두 차단". 후자(더 보수적)를 따랐다. 설계서 문구 정정 또는 읽기 전용 화면 허용 여부 결정 필요.
4. **`nav_menu` 시드의 `permission_code`가 전부 NULL**: 서버가 역할별로 항목을 걸러 주지 않는다(WO-009 메모 E). 지금 숨기는 근거는 (a) 항목의 `permission_code`(있으면), (b) 해당 화면 라우트의 `meta.permission`뿐이다. 따라서 아직 구현되지 않은 화면(예: '손익 분석')은 FIELD_WORKER에게도 라벨이 "(준비 중)" 비활성 항목으로 보인다. 값(판매단가·손익)은 렌더·요청되지 않지만 TC-12의 "민감정보 미노출"을 라벨까지 엄격히 읽으면 부족하다. 각 화면 WO가 라우트 meta.permission을 달면 자동으로 숨겨지며, 시드에 permission_code를 넣을지는 설계 결정 필요.
5. **사용중지된 메뉴는 GET에 없다**: 화면 필드표의 "사용여부"는 항상 '사용'이고, 재사용(복구) API가 없으므로 복구 UI는 만들지 않았다(명세에 없음).
6. **아직 없는 화면의 Sidebar 항목**: 라우트가 없는 `screen_prefix`는 링크 대신 `aria-disabled` 버튼 + "(준비 중)" 사유로 표시한다(ADR-0057/0061: 불가 동작은 비활성+사유). `SCR-HOME`은 `/`로 연결(home 라우트가 meta를 달 수 없어 셸에 임시 매핑 1줄).
7. **모바일(390×844)에서의 셸**: SCR-MENU-01은 PC 전용 화면이다(설계서 제목 "PC, 설정"). 좁은 화면에서는 Sidebar를 헤더 버튼(메뉴 열기/닫기)의 드로어로, 표를 카드로 바꿔 깨지지 않게만 했다(카탈로그 CMP-DIS-003 "모바일은 좌측 서랍 메뉴"). 모바일 PWA 전용 셸(하단 탭 등)은 설계서에 없어 만들지 않았다.
8. **와이어프레임 export 없음(PD-20)**: 설계서 문장과 ADR-0115/0116(탭 + 좌우 분할)·카탈로그로 레이아웃을 정했다(그룹 관리/하위메뉴 관리 탭, 좌 목록·우 상세/폼). 와이어프레임과 시각 차이가 있을 수 있다.
9. 그룹 폼에는 설계서 필드표대로 `permission_code` 입력을 두지 않았다(API는 허용). 그룹에 권한 코드를 거는 요구가 생기면 필드표 보완 필요.
10. 클라이언트 검증: 정렬순서는 정수만(음수 허용, 서버 StrictInt와 일치), Permission 코드는 서버와 같은 정규식. 서버 응답의 `field_errors`는 해당 입력 아래에 표시하고 그 외 오류는 한 개의 경고 배너로 표시한다.

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- **변경 요청 1 (필수 권장)**: `frontend/src/features/home/routes.ts`를 `withShell([...])`로 감싸고 `meta: { screenPrefix: 'SCR-HOME' }` 추가(2줄). 이후 모든 화면 WO는 자기 `routes.ts`에서 `withShell`을 쓰면 `router.ts`·`App.vue` 편집이 필요 없다.
- **변경 요청 2**: `frontend/src/stores/auth.ts`가 `main.ts`에서 바인딩된 API 클라이언트를 노출(`auth.client`)하면 `shell/apiClient.ts`(두 번째 클라이언트 인스턴스)를 없앨 수 있다. 현재는 로그인·로그아웃이 `auth:false`라 갱신(refresh)은 셸 클라이언트만 수행하므로 토큰 회전 충돌은 없다.
- **변경 요청 3**: 모의 어댑터(`api/mock.ts`)에 nav-menu·role-permissions를 넣을지는 선택. 지금은 셸 클라이언트가 실제 `fetch`를 쓰므로 `VITE_API_MOCK=1` 개발 서버에서 메뉴 호출은 프록시(8000)로 나간다(E2E는 Playwright가 네트워크 경계에서 가로챔).
- 다음 FE WO: 화면 라우트는 `meta: { screenPrefix: 'SCR-XXX', permission: '<코드>' }` + `beforeEnter: requirePermission('<코드>')`를 달면 Sidebar가 자동으로 링크·권한 숨김을 처리한다. 역할 추론은 §5-2 한계 때문에 권한이 FO·SA와 다른 집합인 화면이 나오기 전에 `/auth/me` 결정이 필요하다.
- qa 요청: TC-FR-MENU-01-10 BE 승격(QA-WO-009 요청 1)은 BE 소관이라 이 WO에서 하지 않았다. FE 3건의 `trace_check` 매핑은 테스트 이름이 `TC-FR-MENU-01-NN-E2E:` 형식이라 `TC-FR-MENU-01-NN(E2E)`와 매핑될 것으로 본다(11번 케이스는 같은 ID 두 시나리오가 있고 15번도 두 시나리오가 있다 — 모두 통과해야 한다).

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션이 수행(PD-05). JUnit: `reports/junit-fe-e2e.xml`(공식), `reports/junit-fe-e2e-menu-real.xml`(실백엔드 보조), `reports/junit-fe-unit.xml`.

## ⑧ 남은 일
- 위 공유 파일 변경 요청 1 반영 후 홈에서도 Sidebar 확인(현재는 메뉴·금지 화면에서만 셸이 보인다).
- PD(§5-2 `/auth/me`, §5-3 조회 범위, §5-4 시드 permission_code) 결정.
- qa 독립 재실행 → FR-MENU-01 완료 판정(BE TC-10 승격 포함).
