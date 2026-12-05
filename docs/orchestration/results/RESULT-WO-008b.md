# RESULT-WO-008b — 프런트 인증 계약 교체 (ADR-0160/0161)

WO-008 후속. 메인 세션이 2026-11-19 명시 승인(원래 WO-009 지시는 오지시였고 WO-009는 backend WO이므로 수행하지 않음). 자기 보고이며 qa 독립 검증 전이다.

## ① 요약
| 완료 조건 | 결과 | 근거 |
|---|---|---|
| 로그인/리프레시 `{access_token, refresh_token, token_type, expires_in}` 처리 | PASS | `Tokens`/`isTokens` 검증, 스토어 login이 불완전 응답 거부 |
| 로그아웃: 본문 refresh_token, 204 | PASS | `auth:false`(Bearer 없음)로 전송, 서버 실패해도 로컬 세션 종료 |
| 401 `TOKEN_EXPIRED`일 때만 refresh 1회 후 원 요청 1회 재시도, 동시 요청 refresh 1회 합침 | PASS | 단위 테스트 |
| `AUTH_REQUIRED`·비표준 401·refresh 거부/불량 응답·재시도 후 401 → 세션 종료 + 로그인 이동, 무한 루프 없음 | PASS | 단위 테스트 |
| 423/429 안내 유지 | PASS | 기존 E2E(모의) 21건 통과 |
| 실백엔드 로그인 E2E 1건 이상 | PASS | 임시 스키마 + 로컬 uvicorn, 2건 통과 |
| vitest·playwright·build·typecheck | PASS | 아래 ③ |

한계: `TOKEN_EXPIRED → refresh → 재시도` 흐름은 **실백엔드로 확인하지 못했다**(access 만료 15분을 기다리거나 시간 조작 필요, 또 보호된 업무 엔드포인트가 아직 없다). 이 흐름은 스크립트된 fetch 단위 테스트로만 검증했다. 실백엔드로 확인한 것은 로그인 성공/실패 응답 형태와 화면 동작뿐이다.

## ② 변경 파일 (수정 가능 경로 밖 0건)
- `frontend/src/api/client.ts`(Tokens·isTokens·TOKEN_EXPIRED, 갱신 로직 교체), `frontend/src/api/mock.ts`(ADR-0161 형태, 재사용 refresh → 401 AUTH_REQUIRED), `frontend/src/stores/auth.ts`(응답 검증, logout auth:false), `frontend/README.md`(계약·실백엔드 실행 절차), 신규 `frontend/playwright.real.config.ts`
- 테스트: `tests/frontend/unit/{api_client,api_mock,auth_store,router}.test.ts` 수정, 신규 `tests/frontend/e2e-real/login_real.spec.ts`
- 이 RESULT. 비밀·접속 문자열 기록 없음(E2E 계정은 일회용 테스트 값이며 환경변수 `E2E_USER_ID`/`E2E_PASSWORD`로만 전달, 파일에 없음).

## ③ 실행 명령과 결과
- 최초(테스트 먼저, 구현 전): vitest 67건 중 8 실패(새 계약 케이스 전부 빨강).
- 구현 후 `npx vitest run --reporter=junit --outputFile=../reports/junit-fe-unit.xml` → 8 파일 67/67 통과, skip 0 (`reports/junit-fe-unit.xml`)
- `npx playwright test`(모의) → 21 통과, 1 skip(모바일 전용 44px 테스트의 desktop 프로젝트 조건 분기, WO-008과 동일), 실패 0 (`reports/junit-fe-e2e.xml`)
- `npm run build` 성공(index 103 kB, gzip 40 kB). `npm run typecheck`(`tsc --noEmit`, src+tests; `.vue` 미검사 — vue-tsc 미승인) 오류 0.
- 실백엔드: `python -m app.db.devschema create` → 임시 스키마 생성, 해당 스키마에 일회용 사용자 1명 삽입(Argon2id, 테스트 팩토리), 로컬 `uvicorn app.main:create_app --factory` 기동, `npx playwright test -c playwright.real.config.ts` → 2 통과(`reports/junit-fe-e2e-real.xml`): ① 잘못된 비밀번호 → 고정 401 문구, `/login` 유지 ② 로그인 성공 → 응답 키가 정확히 `access_token, expires_in, refresh_token, token_type`, `Bearer`, 900, 토큰이 Web Storage에 없음, 새로고침 시 `/login`(메모리 세션). 종료 후 서버를 내리고 `devschema drop`으로 스키마 삭제. 운영 `public`은 접근하지 않았다(`.env` 값 출력 없음). 최초 실행 1건 실패는 테스트의 sessionStorage 단언이 vue-router의 scroll 키를 오인한 것으로, 토큰이 저장되지 않음을 직접 단언하도록 수정(약화 아님: 토큰 미저장 검증 유지).

## ④ TC 통과표
해당 없음(공통 기반, TC-ID 없음; 케이스 완료 주장 없음).

## ⑤ 설계 공백·판단 (PENDING_DECISIONS 기록 후보)
1. **리프레시 중 네트워크 오류**: 요청에는 "refresh 실패는 로그인으로 이동"이라고 했으나, 오프라인(모바일 현장 사용)에서 로그아웃시키면 오프라인 우선 원칙(ADR-0018)에 반한다. 보수적으로 **네트워크 오류는 세션을 유지**하고 `NETWORK_ERROR`로 거절한다(서버가 거부한 refresh만 로그인 이동). 이견이 있으면 알려 달라.
2. 보호 API의 401이 표준 본문이 아니면(프록시 HTML 등) `AUTH_REQUIRED`와 동일하게 로그인으로 보낸다.
3. 로그인 화면의 401 문구는 여전히 상태 코드 기준(`AUTH_INVALID` 로그인 호출은 refresh를 타지 않음)이다.
4. 현재 사용자·역할 조회 엔드포인트(`/me` 류)는 여전히 명세에 없다(WO-008 ⑤-2 잔여). 새로고침 시 로그아웃되는 동작도 그대로(리프레시 토큰 메모리 보관).
5. 실백엔드 E2E는 개발자가 수동으로 임시 스키마·서버를 띄워야 한다(자동화 webServer 미포함). CI 편입은 별도 결정 필요.

## ⑥ 공유 파일 변경 요청 / 다음 WO 메모
- 공유 파일 변경 요청 없음. WO-010은 이 클라이언트(`TOKEN_EXPIRED` 기준)를 그대로 쓰면 된다. WO-009(nav_menu API, BE)가 PASS여야 Sidebar 실연동 가능.
- `playwright.real.config.ts`는 포트 5175를 사용하며 모의 구성(5174)과 독립이다.

## ⑦ Evidence
커밋 없음(웨이브 종료 시 메인 세션, PD-05).

## ⑧ 남은 일
- qa 독립 검증. `TOKEN_EXPIRED` 실백엔드 흐름 확인은 보호 엔드포인트와 만료 제어(시계 조작) 수단이 생기는 WO에서.
