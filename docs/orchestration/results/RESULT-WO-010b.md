# RESULT-WO-010b — 프런트: `GET /auth/me` 연동·홈 셸 편입·API 클라이언트 단일화 (WO-010 후속, ADR-0162)

## 1. 요약
- 판정: **PASS (자기 보고, qa 독립 검증 전)**. FR 완료 주장 없음. 새 테스트는 TC-ID를 달지 않았다(TC-FR-AUTH-13-07/08은 아직 없는 SCR-ACCOUNT-* 화면에 묶여 있고, TC-FR-MENU-01-11/12/15는 기존 테스트가 그대로 통과).
- 권한 탐침(`GET /role-permissions` 추론, `inferHeldPermissions`) 제거 → `GET /auth/me`로 사용자·농가·권한 판단. 권한은 활성 농가의 서버 계산 목록만 사용하고, 미로딩·로딩 중·실패는 모두 "권한 없음"(fail-closed). 서버 판정이 최종이고 UI는 편의라는 주석·문서를 유지, URL 직접 진입 가드(`requirePermission`)도 `/auth/me` 기준.
- 홈(`/`)을 `withShell`로 감싸 `meta.screenPrefix: 'SCR-HOME'` 적용 → 로그인 직후 사이드바 표시. Sidebar의 SCR-HOME 임시 매핑 삭제.
- `shell/apiClient.ts`(중복 클라이언트) 삭제. `auth.api()`가 `main.ts`에서 바인딩된 클라이언트를 노출.
- CONSULTANT는 서버가 내려준 목록(ACCOUNT_CREATE 없음, PD-26.1)을 그대로 따른다.

## 2. 구조(최소)
- `shell/me.ts`: 응답 엄격 파싱(`parseMe`). 형식이 다르면 오류(소속 없음으로 오인하지 않음).
- `shell/access.ts`(`useAccessStore` 재작성): `status(idle|loading|ready|error)`, `farms`, `activeFarmId`(메모리, 기본 첫 소속, 재로딩 시 유지·사라지면 첫 소속), `activeRoles`, `can(code)`, `ensureLoaded()`, `reload()`, `setActiveFarm()`. 로그인 직후 로드(auth 상태 동기 watch), 조용한 토큰 갱신 후 재로드(`auth.refreshCount`), 로그아웃 시 초기화·늦게 도착한 응답 폐기(generation).
- `stores/auth.ts`: `api()`, `refreshCount` 추가. `main.ts`가 access 스토어를 만들어 watch가 항상 살아 있게 함.
- `shell/AppShell.vue`: 헤더에 농가(1개면 이름, 여러 개면 `FarmSwitcher` 선택 상자)·사용자 표시명, 소속 없음 시 `NoMembershipNotice`(사이드바·드로어 버튼 숨김), `/auth/me` 실패 시 배너+다시 시도. `ForbiddenPage`: 실패와 권한 없음을 구분, 다시 시도 후 막혔던 URL 재진입.
- `shell/layout.ts`: 모든 `withShell`이 같은 로더를 공유(기능 간 이동 시 셸 재마운트 방지).
- `api/index.ts`: 모의 모드(`VITE_API_MOCK=1`)에서 login/refresh/logout만 모의, 나머지는 실제 `fetch`(Playwright가 네트워크 경계에서 가짜 응답) — 중복 클라이언트 제거에 필요.
- 새로고침: 토큰이 메모리 전용이라 페이지 새로고침 = 로그아웃(WO-008b 기본값 유지)이며 재로그인 시 로드한다. "토큰 재발급 후 로드"는 세션 중 조용한 refresh 시점의 재로드로 구현했다.

## 3. 실행 명령과 실제 결과
테스트-우선: 단위 `access_store.test.ts`·E2E `shell_me.spec.ts`를 구현보다 먼저 작성했다(정직하게: 구현 전 실패 실행은 별도로 돌리지 않았고, 구현 직후 첫 전체 실행 결과가 아래다).
- `cd frontend && npx vitest run` → **11 파일 101 passed**, 실패 0, skip 0 (기존 82 중 탐침 단위 2건 삭제 + 신규 21건; `reports/junit-fe-unit.xml`).
- `npm run typecheck` → 오류 0. `npm run build` → 성공.
- `npx playwright test`(모의 모드, PC 1280×800 + 모바일 390×844) → **77 passed, 1 skipped**(WO-008 "터치 타깃 44px" PC 조건 분기 skip, 이번 WO 소관 아님), 실패 0 (`reports/junit-fe-e2e.xml`). 최초 실행에서 3건 실패(재시도 버튼 2개 중복, 모바일 드로어가 배너를 가림)를 화면·테스트 수정으로 해소. axe(wcag2a/2aa/21a/21aa) serious·critical 위반 0: 셸 홈, 다중 농가, 소속 없음, `/auth/me` 실패(배너·forbidden) 화면에서 PC·모바일 모두 확인.
- 실백엔드(임시 스키마 `test_<hex>` 생성 → uvicorn → 일회용 사용자 → 종료 후 DROP 완료, 운영 public 접근 없음, 비밀 비기록(E2E_USERS_JSON은 프로세스 환경변수로만)):
  - `playwright.real.config.ts`(로그인 2 + `me_real.spec.ts` 5) → **7 passed**: OWNER(셸 홈·설정>메뉴 관리·응답 키는 user/memberships뿐·axe 0), WORKER(`/settings/menu` 직접 진입 → forbidden), 소속 없음, 두 농가(역할 다름, 선택 상자로 권한 전환), CONSULTANT.
  - WO-010의 실백엔드 메뉴 스펙(`menu/real/*.real.ts`, 임시 구성 파일로 실행 후 삭제) → **6 passed**(공통 API 클라이언트 단일화 회귀 없음).
  - 임시 구성 파일 `frontend/playwright.menureal.tmp.config.ts`는 실행 후 삭제함. 실행용 드라이버 스크립트는 저장소 밖(scratchpad).

## 4. 새 테스트(역할별 노출·다중 농가·소속 없음·실패)
- 단위 `tests/frontend/unit/access_store.test.ts`(21): 파싱 엄격성, 미로딩 fail-closed, 1회 로드, 역할별 can(탐침 추론 없음), 소속 없음, 다중 농가·전환·모르는 농가 무시, 한 농가 2역할, 네트워크·500·잘못된 본문 → error 후 재시도 복구, 클라이언트 미바인딩, 로그아웃 초기화·늦은 응답 폐기, 로그인 직후·토큰 갱신 후 재로드와 농가 선택 유지, 활성 농가 소멸 시 대체.
- E2E `tests/frontend/e2e/shell_me.spec.ts`(PC·모바일 각 17): 로그인 직후 셸 홈·`/auth/me` 1회·탐침 호출 없음, 로그아웃, 7역할 각각 사이드바 노출(DDL 18 시드 권한 집합 기준 + 권한별 탐침 메뉴 3종), CONSULTANT ACCOUNT_CREATE 없음, FIELD_WORKER 금액 문구·판매/정산/손익 요청 0, 다중 농가 전환, 첫 농가 기준 직접 URL 차단, 소속 없음, `/auth/me` 네트워크 실패(배너·재시도 복구)·500(직접 URL → 확인 불가 화면 → 재시도로 진입), 새 로그인이 이전 사용자 권한을 보이지 않음.
- E2E 실백엔드 `tests/frontend/e2e-real/me_real.spec.ts`(5).
- 가짜 백엔드 `menu/support/fakeBackend.ts`: `/role-permissions` 가짜 제거, `/auth/me`(시드 권한·실제 data_scope 값) 추가. `support/seedPermissions.ts`는 DDL 18 [6] role_permission 189행에서 생성(CONSULTANT는 ACCOUNT_CREATE 제외).
- 삭제: `navTree.test.ts`의 `inferHeldPermissions` 2건(기능 제거).

## 5. 변경 파일
- 수정: `frontend/src/stores/auth.ts`, `main.ts`, `api/index.ts`, `shell/access.ts`(재작성)·`guard.ts`·`navStore.ts`·`layout.ts`·`AppShell.vue`·`SidebarNav.vue`·`ForbiddenPage.vue`, `features/menu/api.ts`, `features/home/routes.ts`·`pages/HomePlaceholder.vue`, `frontend/README.md`, `tests/frontend/unit/menu/navTree.test.ts`, `tests/frontend/e2e/menu/menu_screen.spec.ts`·`support/fakeBackend.ts`
- 신규: `shell/me.ts`, `shell/FarmSwitcher.vue`, `shell/NoMembershipNotice.vue`, `tests/frontend/unit/access_store.test.ts`, `tests/frontend/e2e/shell_me.spec.ts`, `tests/frontend/e2e/menu/support/seedPermissions.ts`, `tests/frontend/e2e-real/me_real.spec.ts`, 이 RESULT
- 삭제: `frontend/src/shell/apiClient.ts`
- 산출물: `reports/junit-fe-unit.xml`, `reports/junit-fe-e2e.xml`(갱신), `frontend/dist`(빌드)
- DDL·명세·케이스·matrix·DECISIONS 수정 0. git stash/checkout/reset 미사용, 커밋·푸시·설치 없음. 운영 public 접근 없음.

## 6. 걸림돌·설계 공백(기본값으로 진행, 결정 필요 시 PD로)
1. **한 농가에 역할 2개일 때의 UI 판정**: 서버는 (농가, 역할)당 1항목으로 내리고 합집합을 금지(ADR-0031)한다. 화면은 활성 농가에서 "어느 한 역할이라도 허용하면" 노출한다(편의; 서버가 최종). 판매·정산 분리 승인처럼 역할 조합이 의미를 갖는 화면(W3)에서 더 엄격한 판정이 필요하면 별도 결정.
2. **소속 없음 화면 문구·초대 수락 진입점이 명세에 없음**: 잠정 문구(농장주·관리자 문의 안내). SCR-ACCOUNT-* 구현(W1) 시 확정.
3. **농가 선택이 API 호출에 아직 반영되지 않음**: 활성 농가는 UI 판정에만 쓰인다. `farm_business_id` 경로·쿼리는 각 업무 화면 WO가 `access.activeFarmId`로 붙인다.
4. **`/auth/me` 응답 `data_scope`·`status` 활용 없음**: `status`는 "ACTIVE" 고정(PD-26.2). `data_scope`는 보관만 하고 화면 판단에 쓰지 않는다.
5. **Windows 환경 주의(실백엔드 E2E)**: 드라이브 문자를 소문자(`d:\`)로 시작한 경로에서 Vite 개발 서버가 같은 모듈을 두 번 로드해 `instanceof ApiError`가 깨지고 로그인 실패 문구가 "일시적인 오류"로 보인다(모의 모드 E2E는 영향 없었음). README에 기록. 근본 수정(경로 대소문자 정규화)은 하지 않았다.
6. **모바일 PWA 셸**은 여전히 설계서에 없어 드로어 방식 유지(WO-010 §5-7 승인안).
7. 자동 시드 `nav_menu.permission_code` NULL(WO-010 §5-4)은 변동 없음: 홈 외 미구현 화면의 "(준비 중)" 라벨은 권한과 무관하게 보인다.

## 7. 후속 요청
- qa: 단위 101·E2E 77을 독립 재실행. 새 테스트는 TC 비바인딩(FR-AUTH-13·FR-AUTH-04 보조 증거)이므로 매트릭스 반영 여부는 qa 판단.
- 메인 세션: 웨이브 종료 커밋 시 `frontend/dist`는 .gitignore 확인.
