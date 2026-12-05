# RESULT-WO-008 — 프런트 스캐폴딩

## ① 요약
전 완료 조건 PASS (자기 보고; qa 독립 검증 전). 단 `vue-tsc --noEmit`은 승인 목록에 없어 **실행하지 않았고** 대체 방식(아래)을 기록한다. FR·TC 완료는 주장하지 않는다(공통 기반 WO, 테스트 이름에 `TC-` 접두사·`@trace` 없음).

**모의 상태 표시**: 로그인은 `VITE_API_MOCK=1` 자체 fetch 어댑터(`frontend/src/api/mock.ts`, `// TODO: replace mock once /auth/* is wired` 표시)로만 검증했다. 실제 백엔드(WO-003)에는 연결하지 않았다. 응답 형태 `{access_token, refresh_token}`는 명세에 없어 가정한 것이다(⑤-2).

| 완료 조건 | 결과 | 근거 |
|---|---|---|
| `npx vitest run` 통과 + JUnit | PASS | 8 파일 56건 통과, 실패 0, skip 0 → `reports/junit-fe-unit.xml` |
| `npx playwright test` 로그인 스모크 (PC·모바일) | PASS | 22건 중 21 통과, 0 실패, 1 skip(아래 주) → `reports/junit-fe-e2e.xml` |
| `npm run build` 성공 | PASS | vite 8.3.8, 55 모듈, index 102.6 kB(gzip 40 kB), LoginPage 8 kB |
| 타입 검사 | PASS(대체 방식) | `npm run typecheck` = `tsc --noEmit`(src) + `tsc --noEmit -p ../tests/frontend/tsconfig.json`, 오류 0. `.vue`는 검사되지 않음 — 제안은 ⑥ |
| 로그인 화면이 모의 모드에서 실패 문구·잠금 안내 표시 | PASS | E2E: 401 고정 문구, 423 안내+입력 차단, 429 안내 |
| 수정 가능 경로 밖 변경 0 | PASS | 변경은 `frontend/**`, `tests/frontend/**`, `reports/`(생성물), WO-008 진행 로그, 이 RESULT뿐 |

주: 1건 skip은 "터치 타깃 44px" 테스트가 `mobile-chromium` 프로젝트 전용이라 desktop 프로젝트에서 `test.skip`된 것이다(규칙 위반이 아닌 프로젝트 조건 분기). 모바일 프로젝트에서는 실행·통과했다.

## ② 변경 파일
- 설정: `frontend/{vite.config.ts, playwright.config.ts, tsconfig.json, index.html, package.json(scripts만), README.md}`, `tests/frontend/tsconfig.json`
- 앱: `frontend/src/{main.ts, env.d.ts}`, `app/{App.vue, router.ts}`, `api/{client, errors, idempotency, concurrency, mock, index}.ts`, `stores/auth.ts`, `components/{BaseButton, BaseInput, PasswordInput, BaseBanner}.vue`, `features/auth/{routes.ts, loginRules.ts, pages/LoginPage.vue, components/BrandLogo.vue}`, `features/home/{routes.ts, pages/HomePlaceholder.vue}`(임시), `styles/{tokens.css(원본 복사), base.css, components.css}`, `sw/register.ts`, `public/{sw.js, manifest.webmanifest, icon.svg}`
- 테스트: `tests/frontend/unit/{api_errors, api_helpers, api_client, api_mock, login_rules, auth_store, router, login_page}.test.ts`, `tests/frontend/e2e/login_smoke.spec.ts`, `tests/frontend/support/a11y.ts`
- 기타: `docs/orchestration/wo/WO-008.md`(진행 로그만)
- 원본 `docs/design/ui/design-tokens.css`는 수정하지 않고 복사만 했다. 기존 추적 파일 중 구 `frontend/src/*.js·App.vue` 등은 WO 시작 전부터 삭제 상태였다(이 WO가 만든 변경 아님).
- 비밀·접속 문자열 기록 0건. `.env`·DB 접근 없음(이 WO는 DB를 쓰지 않음).

## ③ 실행 명령과 결과
- **최초 실행(테스트 먼저, 구현 없음)**: `npx vitest run` → 8 파일 전부 실패(`Cannot find package '@/api/errors'` 등 모듈 없음), 테스트 0건 실행.
- **구현 후 vitest**: 56 passed. 단위 테스트는 구현 직후 첫 실행에서 모두 통과했다.
- **Playwright 최초 실행(첫 시도)**: 설정이 로드되지 않음(`frontend/tsconfig.json`의 `paths`가 `@playwright/test`를 디렉터리로 매핑해 ESM 네임드 export 오류). 테스트 경로 매핑을 `tests/frontend/tsconfig.json`으로 분리해 해결. 이후 첫 실제 실행: 22건 중 16 실패. 원인과 조치 — ① 대비(axe color-contrast: `.brand__en`, `#login-reason`의 muted 회색, 모바일에서 배경 위 4.5:1 미달) → 보조 문구를 neutral-700으로 변경, ② 라벨에 `*`가 텍스트로 들어가 `getByLabel` 정확 일치 실패 → 필수 표시를 CSS `::after`+`aria-required`로 변경, ③ 테스트의 리다이렉트 URL 기대가 인코딩 형식(`redirect=/`)과 달라 정규식 정정(기대 동작은 동일). 케이스를 약화하거나 삭제하지 않았다(assertion은 유지, 구현·셀렉터만 수정).
- **최종**: `npm run build` OK · `npm run typecheck` exit 0 · `npx vitest run --reporter=junit --outputFile=../reports/junit-fe-unit.xml` 56/56 · `npx playwright test` 21 passed, 1 skipped (9.6 s) · `reports/junit-fe-unit.xml` testcases 56, `reports/junit-fe-e2e.xml` testcases 22(skipped 1).
- Vitest 환경은 `node`다. jsdom/happy-dom이 승인 목록에 없어 컴포넌트는 `@vue/server-renderer`로 마크업(label for/id, aria, disabled, 문구)을 검증하고 상호작용은 Playwright로 검증했다.

## ④ TC 통과표
해당 없음(대상 FR·TC 없음, 공통 기반). 기반 테스트(TC-ID 없음): 단위 56건(오류 모델 5, 헬퍼 3, API 클라이언트 10, 모의 5, 로그인 규칙 17, 인증 스토어 4, 라우터 7, 로그인 마크업 5), E2E 시나리오 11개 × 2 뷰포트(desktop 1280×800 / mobile 390×844).

검증된 동작: 401→refresh 1회→재시도 1회(같은 Idempotency-Key 재사용), 동시 401 단일 refresh, 로그인 401은 refresh 안 함, 네트워크 오류→`NETWORK_ERROR`(status 0), 표준 오류 본문 파싱(비표준 본문도 안전), `updated_at` 헬퍼, 토큰 비영속(Web Storage 쓰기 0), 라우트 글롭 자동 등록·로그인 가드·오픈 리다이렉트 차단, 로그인 화면(문구·423 입력 차단·429·44px·axe serious/critical 0·PC 가로/모바일 세로 배치).

## ⑤ 설계 공백·불일치 (코드로 우회하지 않고 가정을 표시함; PD 번호는 메인 세션 부여)
1. **와이어프레임 참조본 없음**: `docs/design/wireframes/export/`가 없다(`tools/`만 있음). PD-20대로 화면설계 명세서 v1.33 SCR-COMMON-01 절 기준으로 구현했다. 레이아웃 근거는 명세 11행(PC 중앙 카드·로그인 버튼 아래 중앙+옆 회원가입 / 모바일 1열·44px)과 v1.29 CI 설명뿐이므로 간격·카드 크기·로고 형태는 내가 정한 값이다. 와이어프레임과 시각 대조는 못 했다.
2. **로그인 응답·리프레시 토큰 전달 방식 미정의**: API 명세 §14는 "Access/Refresh Token"만 적고 필드명·만료 정보·쿠키/본문 여부가 없다. `{access_token, refresh_token}`(본문)을 가정했다. 그래서 액세스·리프레시 토큰 모두 메모리에만 두며 **새로고침하면 로그아웃**된다. 브라우저용 리프레시 보관 방식(HttpOnly 쿠키 등)과 "현재 사용자·역할 조회" 엔드포인트(`/me` 류 — 역할별 홈 분기에 필요)는 명세에 없다. 결정이 필요하다.
3. **회원가입 이동의 PC/모바일 범위가 명세 내부에서 불일치**: SCR-COMMON-01 Secondary Action 행은 "PC·모바일", Action 표 비고는 "PC 전용"이다. v1.28 개정 사항(PC·모바일)을 따라 두 뷰포트 모두 표시했다.
4. **`/signup` 대상 화면 없음**: SCR-ACCOUNT-05는 W1 범위다. 링크는 `/signup`을 가리키지만 라우트가 없어 누르면 빈 화면(콘솔에 vue-router 경고)이다. 임의 화면을 만들지 않았다. W1(WO-111)에서 해소.
5. **상태 매트릭스 내부 충돌**: 7행 "계정 잠금 정책은 이번 범위 밖(향후 정책)" vs 같은 화면 v1.18 항목의 423 안내·입력 차단. 후자(최신 ADR-0081)를 구현했다. 잠금 해제는 새로고침 외에 클라이언트 타이머를 두지 않았다(서버가 판단).
6. **오프라인 안내·일반 오류 문구 미정의**: 명세는 "오프라인: 로그인 불가 안내"만 말한다. "네트워크에 연결되어 있지 않아 로그인할 수 없습니다. 연결을 확인한 뒤 다시 시도하세요"와 일반 오류 문구는 임시 문구다(`loginRules.ts`에 주석). 확정 문구가 필요하다.
7. **WO-002 RESULT ⑤-1과 연동**: 401 오류 코드가 명세에 없어(`UNAUTHORIZED`는 클라이언트 테스트에서만 가정) 클라이언트는 **상태 코드(401)** 로만 refresh를 판단한다. `AUTH_INVALID`(로그인 401)는 `auth:false` 호출이라 refresh를 타지 않는다. 임시 코드 `INTERNAL_ERROR`/`HTTP_ERROR`는 UI에 노출하지 않고 고정 문구로 대체한다. 상관 ID 헤더 `X-Correlation-ID`는 파서가 본문에 없을 때 사용한다(현재 UI에는 표시하지 않음).
8. 카탈로그의 `docs/design/ui/styles/{input,select,button,...}.css`는 실제로 없어(`design-tokens.css`만 존재) Base 컴포넌트 CSS는 토큰만 써서 새로 작성했다(`frontend/src/styles/components.css`). 카탈로그의 클래스명(`.form-*`)은 따랐다. 카탈로그에 없는 컴포넌트는 만들지 않았다(BrandLogo는 명세 v1.29의 화면 전용 CI).
9. 프런트 접근성 목표(WCAG 등급)는 ADR 없음. axe wcag2a/2aa/21a/21aa 태그의 serious·critical 0을 기준으로 삼았으나 정식 목표 등급 결정을 권한다.

## ⑥ 공유 파일 변경 요청 / 다음 WO 메모
- 공유 파일 변경 요청 없음.
- **vue-tsc 제안(설치하지 않음)**: `typescript`(`tsc`)는 `.vue`를 검사하지 못한다. `.vue` 템플릿·props 타입까지 검사하려면 `vue-tsc`(devDependency) 추가 승인이 필요하다. 승인 전에는 ① 로직을 `.ts`로 분리(현재 `loginRules.ts` 등), ② `.vue`는 얇게 유지, ③ SSR 마크업 단위 테스트+Playwright로 보완하는 방식을 유지한다.
- **jsdom/happy-dom 제안(설치하지 않음)**: 컴포넌트 상호작용(@vue/test-utils `mount`)을 단위 수준에서 하려면 `happy-dom`(또는 `jsdom`) 추가 승인이 필요하다. 현재는 SSR+Playwright로 대체했다. `@vue/test-utils`는 설치돼 있으나 DOM이 없어 쓰지 않았다.
- **WO-010**: 라우트는 `src/features/<name>/routes.ts`만 추가하면 자동 등록된다. 앱 셸·Sidebar는 `App.vue` 대신 라우트 레이아웃(`meta`/중첩 라우트)으로 붙이고, `features/home`의 임시 홈(`HomePlaceholder.vue`, `// TODO(WO-010 / W3)`)을 교체한다. 로그인 화면은 헤더·메뉴 없음(ADR-0062)이므로 `meta.public` 라우트는 셸 밖에 둘 것.
- **FE WO 공통**: 테스트 파일은 `tests/frontend/{unit,e2e}`, Vitest 전역 API(`describe/it/expect/vi`) 사용(import 불필요), 소스는 `@/` 별칭. 테스트 파일에서 `vue`·`pinia`·`vue-router`·`@playwright/test` 등은 `vite.config.ts`/`tests/frontend/tsconfig.json`의 별칭 목록에 있는 패키지만 import 가능하다. 새 패키지를 테스트에서 import하면 두 파일에 별칭을 추가해야 한다(`tests/frontend/tsconfig.json`은 `tests/frontend/**` 소속, `vite.config.ts`는 `frontend/**` 소속).
- 케이스 바인딩 테스트 이름 규칙(`TC-FR-…-NN-E2E: …`, `@trace FR-xxx`)은 `frontend/README.md`에 적었다.
- E2E는 `reuseExistingServer: false`로 포트 5174에 자체 Vite 서버를 띄운다(모의 모드). WO-003 PASS+qa 후 실백엔드 모드 스모크를 추가할 때는 `webServer`와 `VITE_API_MOCK`을 분리해야 한다.
- `npm audit`의 개발 도구 의존 취약점 14건(WO-000 RESULT 참조)은 이 WO에서 건드리지 않았다.

## ⑦ Evidence
커밋 없음(PD-05: 웨이브 종료 시 메인 세션이 커밋·해시 기재). JUnit: `reports/junit-fe-unit.xml`, `reports/junit-fe-e2e.xml`(gitignore 대상).

## ⑧ 남은 일
- qa 독립 검증. ⑤-2(토큰 전달·현재 사용자 조회)·⑤-6(문구) 결정 요청. 와이어프레임 export가 생기면 레이아웃 시각 대조 1회.
