# RESULT-WO-003 — 인증 코어 (로그인·refresh 회전·재사용 감지·로그아웃·JWT·Argon2id·잠금·요청 제한·access_log)

## ① 요약
**부분 완료 — 8개 케이스 중 7개 통과, TC-FR-AUTH-13-06 1개 FAIL(케이스 자체가 -01·09 및 API 명세와 모순, PD-24).** 케이스를 코드에 맞추지 않았고 skip·xfail도 쓰지 않았다(원문 그대로의 테스트 7건이 실패로 남아 있다). 자기 보고이며 qa 독립 검증 전이다. FR-AUTH-13은 BE 케이스가 하나 실패하므로 완료를 주장하지 않는다(FE 케이스 -07·-08은 W1).

**DDL 20과의 독립성**: 이 WO는 DDL 001·009·010의 `app_user`, `auth_refresh_token`, `access_log`, `user_farm_role`, `farm_business`만 쓴다. WO-001의 TC-DB-04(DDL 20, crop_cycle_id)와 무관하며, DDL 20이 어떻게 결정돼도 영향이 없다. 임시 스키마는 001+004~019로 만들었다(`backend/app/db` 무수정).

| 완료 조건 | 결과 | 근거 |
|---|---|---|
| BE 케이스 전부 통과(skip 0) | **FAIL (7/8 케이스)** | 46건 중 39 통과·7 실패(전부 TC-06 파라미터), skip 0 |
| `ruff check backend` 0 | PASS | All checks passed (테스트·팩토리 포함 실행도 통과) |
| `mypy backend/app/modules/auth` 0 | PASS | Success: no issues found in 8 source files (core 포함 16개도 통과) |
| 수정 가능 경로 밖 변경 0 | 예외 2건(아래 ②, 둘 다 지시에 따름/기록) | |
| `@trace FR-AUTH-13` 존재 | PASS | router·service·deps 선언 위 + 테스트 마커. `trace_check`: be_tagged_FRs=1, junit_testcases=19(정규화 키), 결함 1건(`FR-AUTH-13: 일부 Failing` = TC-06) |

## ② 변경 파일
- 신규 `backend/app/modules/auth/`: `__init__.py`, `clock.py`, `ratelimit.py`, `security.py`, `schemas.py`, `service.py`, `deps.py`, `router.py`
- 신규 `tests/backend/integration/auth/`: `conftest.py`, `tcmark.py`, `test_auth_login.py`, `test_auth_tokens.py`, `test_auth_security.py`
- 신규 `tests/backend/factories/users.py`(사용자 팩토리, 허용 경로)
- **수정 가능 경로 밖 2건**: (a) `backend/app/core/errors.py` — 메인 세션 지시("WO-002의 오류 코드 레지스트리에 등록하라")에 따라 `AUTH_INVALID/AUTH_REQUIRED/TOKEN_EXPIRED/REFRESH_REUSED`(401), `ACCOUNT_LOCKED`(423), `RATE_LIMITED`(429)를 별도 표 `AUTH_ERROR_STATUS`로 추가하고 `AppError` 검증이 이를 허용하도록 수정. 기존 8코드 표 `SPEC_ERROR_STATUS`는 그대로(WO-002 테스트가 8코드 동일성을 단언). core 단위 테스트 34건 재실행 통과. (b) `docs/orchestration/PENDING_DECISIONS.md`에 PD-24 추가(허용된 보고 경로), `wo/WO-003.md` 진행 로그.
- DDL·PRD·API·화면·Permission·matrix·test_cases·DECISIONS·`backend/app/db` 수정 0건. `.env`·비밀 값 기록 0건(.env 수정 없음).
- 생성물(gitignore `reports/`): `junit-it-auth.xml`(최종), `first-run-auth-before-impl.xml`(최초 실행)

## ③ 실행 명령과 결과
- **최초 실행(구현 전, 테스트 먼저)**: `python -m pytest tests/backend/integration/auth -p no:cacheprovider -q --junitxml=reports/first-run-auth-before-impl.xml` → 3 failed, 43 errors(`ModuleNotFoundError: No module named 'app.modules.auth'`), 통과 0.
- **구현 후 첫 실행**: 46건 중 39 통과·7 실패(TC-06 7역할 전부). 이후 코드 수정은 ruff E501 1줄 정리와 테스트 라우터의 B008 정리뿐이며 기대값은 바꾸지 않았다.
- **최종**: `python -m pytest tests/backend/integration/auth -p no:cacheprovider --junitxml=reports/junit-it-auth.xml` → **46 tests: 39 passed, 7 failed, 0 skipped**(약 21초). 실패 7건 = `test_login_denied_for_every_role_literal_case_text[<7역할>-TC-FR-AUTH-13-06-IT]`, 모두 `assert 200 == 403`.
- `ruff check backend` → All checks passed. `mypy backend/app/modules/auth` → no issues in 8 source files. `pytest tests/backend/unit/core` → 34 passed(core 변경 회귀 없음).
- `python scripts/trace_check.py`(dry-run) → be_tagged_FRs=1, 결함 1(FR-AUTH-13 일부 Failing).
- 종료 후 `python -m app.db.sweep` → `orphan test_* schemas: 0`. 모든 DB 작업은 임시 스키마(`test_<8hex>`, 세션 종료 시 DROP CASCADE)에서만 했고 farm_db `public`은 접속·조회·쓰기 0건(이 WO에는 예외 조회도 없음). 앱 계정(`farm_app_user`)은 임시 스키마에 대한 개발 GRANT(SELECT/INSERT/UPDATE)만으로 모든 경로가 동작했다.
- JWT 키: `.env`에 `JWT_SECRET_KEY`가 없다(변수 이름만 확인). 테스트는 세션 픽스처에서 `secrets.token_urlsafe(48)`을 만들어 `Settings`로 주입했고 어디에도 기록하지 않았다.

## ④ TC 통과표
| TC-ID | 결과 | 검증한 것 |
|---|---|---|
| TC-FR-AUTH-13-01(IT) | PASS | 로그인 200; 클레임 정확히 sub/exp/iat/jti, 수명 900초, HS256; refresh 43자(256비트)·DB에는 SHA-256만·만료 14일; access_log LOGIN_SUCCESS; Argon2id m=65536,t=3,p=1·최소 8자; 오류 시 같은 문구/AUTH_INVALID(없는 ID·틀린 비번·비활성); 5회 실패 후 423(5번째 실패 자체는 401), 14:59 경과 423·15:00에 해제·카운터 초기화; 연속 아니면 잠금 없음; IP당 분당 20회 초과 429, 61초 후 해제; 보호 경로 토큰 없음/변조/타 키/alg=none/필수 클레임 누락 → AUTH_REQUIRED, 만료 → TOKEN_EXPIRED(경계 14:59/15:00), 비활성화 사용자 토큰 무효; 서명 키 없음이면 500(토큰 미발급); 로그·응답에 비밀번호·토큰 원문 없음 |
| TC-FR-AUTH-13-02(IT) | PASS | user_id 누락/`not-a-uuid`/대문자/3자/숫자형, password 누락/빈 문자열, JSON 아님 → 400 VALIDATION_FAILED, field_errors에 필드·코드, access_log·토큰·실패 카운터 불변 |
| TC-FR-AUTH-13-03(IT) | PASS | 로그아웃 204, 계보 폐기(reason LOGOUT), LOGOUT 기록; 다른 기기 세션 유지; 반복·모르는 토큰도 204(기록 1건); 본문 누락/빈 값 400 |
| TC-FR-AUTH-13-04(IT) | PASS | 갱신 200, 새 access+refresh, 기존 행 used_at 기록·같은 family_id, 새 토큰 만료 14일, 새 access로 보호 경로 200 |
| TC-FR-AUTH-13-05(IT) | PASS | 필드 누락/빈 값/null/숫자/다른 이름 → 400, field_errors에 refresh_token, 토큰 행 불변 |
| TC-FR-AUTH-13-06(IT) | **FAIL** | 케이스 원문 그대로 7역할 로그인이 403이어야 하나 200. 케이스 모순(⑤-1, PD-24) |
| TC-FR-AUTH-13-09(IT) | PASS(범위 한정) | 소속 없는 사용자 로그인 200·토큰에 role/farm 클레임 없음, **테스트 전용 라우트**(`/_test/farms/{id}/data`, `current_user` + user_farm_role 조회)에서 비소속 403·소속 200. 실제 데이터 API와 권한 미들웨어는 WO-004 이후라 그때 재확인 필요 — "로그인 ≠ 접근권한"의 인증 쪽 전제(토큰에 권한 정보 없음, 매 요청 DB 조회 가능한 `current_user`)만 증명 |
| TC-FR-AUTH-13-10(IT) | PASS | 갱신 200; 로그아웃 후 refresh 401 AUTH_REQUIRED; 이미 회전된 토큰 재사용 → 401 REFRESH_REUSED + 같은 계보 3토큰 전부 폐기(REUSE_DETECTED)·REFRESH_REUSED 기록·다른 계보는 유지; 모르는/만료(14일) 토큰 401; 비활성 사용자 갱신 거부; 로그아웃 후에도 access는 만료까지 유효(ADR-0081 #7) |

통과 7, 실패 1(TC-06), 미실행 0. FE 케이스 -07·-08은 이 WO 범위 밖.

## ⑤ 설계 공백·불일치 (PD-24에 기록)
1. **TC-FR-AUTH-13-06 모순**: "7역할 모두 POST /auth/login 호출 시 403"은 API 명세(Permission "(비로그인)")·-01·-09와 양립 불가. 케이스 수정 또는 N/A 처리가 필요하다(planner/qa 권한). 로그인에 역할 제한을 넣어 맞추는 것은 FR-AUTH-13(인증·인가 분리) 위반이라 하지 않았다.
2. **명세에 없어 가정한 값(PD-24 사실 2)**: 로그인·갱신 응답 `{access_token, refresh_token, token_type:"Bearer", expires_in:900}`; 로그아웃은 본문 `refresh_token`·204·Bearer 불요; 알 수 없는/만료/폐기 refresh는 401 `AUTH_REQUIRED`(TOKEN_EXPIRED는 access 전용, 프런트가 TOKEN_EXPIRED에서만 갱신하므로 refresh 만료에 쓰면 루프); 해시는 SHA-256 소문자 hex; 로그인 `user_id`는 `^[a-z0-9]{4,20}$`(ADR-0090/DDL 010 CHECK), password 1~256자(8자 규칙은 설정 시에만); 비활성 계정은 `AUTH_INVALID`; 잠금 중 시도는 `LOGIN_FAILED`(detail LOCKED)로 기록.
3. **ADR-0081 #3 ↔ 명세**: ADR은 "같은 사용자의 모든 토큰", API 명세·DDL 주석·WO는 "같은 계보". 후자를 따랐다.
4. **요청 제한 저장소**: 프로세스 내 메모리(WO 지시의 가정). 다중 프로세스·프록시 뒤 IP 규칙은 ADR에 없음. 429에 `Retry-After` 헤더는 `AppError`가 헤더를 지원하지 않아 생략.
5. 사소: `access_log.client_ip`(INET)는 TestClient의 `testclient` 같은 비 IP 값은 NULL로 저장. `core/db.py`의 요청 단위 롤백 트랜잭션은 실패 경로(잠금 카운터·재사용 폐기·접속기록)를 보존해야 해서 쓰지 않고, 인증 모듈이 전용 연결(`auth_db`)로 명시 커밋한다.

## ⑥ 공유 파일 변경 요청 / 다음 WO(WO-004) 메모
- 공유 파일 변경 요청: 없음(`core/errors.py` 수정은 지시에 따라 이미 수행; 메인 세션이 core 동결 기록에 반영할 것).
- WO-004가 쓸 것: `app.modules.auth.deps.current_user`(Bearer 검증 → `AuthUser(app_user_id, jti)`; 비활성 사용자는 401), `auth_db`(명시 커밋 연결), 오류 코드 AUTH_REQUIRED/TOKEN_EXPIRED. 토큰에는 역할·농가가 없으므로 Permission 계산은 요청마다 DB에서 해야 한다. 시계는 `app.state.auth_clock`(없으면 시스템 시계)로 주입, 요청 제한은 `app.state.auth_rate_limiter`.
- **사용자 조치 필요**: 로컬 `.env`에 `JWT_SECRET_KEY`를 설정해야 한다(없으면 서버의 로그인이 500으로 거부됨 — 의도된 fail-closed). 개발 서버에는 `DEV_SCHEMA`도 필요(WO-002 메모, 현재 없음). 실제 .env에는 아무 값도 쓰지 않았다.
- 테스트 인프라: `tests/backend/integration/auth/conftest.py`의 `auth_schema`(GRANT 포함 임시 스키마)·`make_user`·`FakeClock`·테스트 전용 라우트 패턴은 WO-004·009 등이 재사용할 수 있으나 해당 경로는 이 WO의 소유라 복사 또는 공유 요청이 필요하다.
- uvicorn 실기동·실제 `.env`로의 로그인은 하지 않았다(키·DEV_SCHEMA 미설정).

## ⑦ Evidence
커밋 없음(PD-05: 웨이브 종료 시 메인 세션이 커밋·해시 기재). JUnit: `reports/junit-it-auth.xml`(최초 실행 `reports/first-run-auth-before-impl.xml`).

## ⑧ 남은 일
- PD-24(TC-06 폐기·재정의) 결정 후 TC-06 처리 → WO-003 완료. 결정 전까지 완료 조건 미충족이나 WO-004 시작에는 지장 없음(인증 의존성은 완성됨).
- qa 독립 검증. WO-004 이후 TC-09의 실제 데이터 API 재확인.
