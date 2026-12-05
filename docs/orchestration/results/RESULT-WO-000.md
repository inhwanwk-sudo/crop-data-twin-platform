# RESULT-WO-000 — 환경 구축·저장소 기준선

## ① 요약
전 완료 조건 PASS (자기 보고; qa 독립 검증 전). FR·TC 완료는 주장하지 않는다(공통 기반 WO).

| 완료 조건 | 결과 | 근거 |
|---|---|---|
| `python ops/dev/check_env.py` 전 항목 PASS(값 비출력) | PASS | 최초 실행 29/31(FAIL 2: frontend playwright·vitest 미설치) → 설치 후 32/32 PASS |
| `git check-ignore -v` 로 .env, reports, node_modules, data/uploads 무시; .env.example 추적 | PASS | `.env`·`reports`·`data/uploads`·`frontend/node_modules` 모두 .gitignore 규칙 표시. `.env.example`은 `!.env.example` 규칙(무시 아님) |
| `pip check` 오류 0, ruff·mypy·playwright·vitest 버전 | PASS | No broken requirements found / ruff 0.17.5 / mypy 2.4.1 / Playwright 1.65.1 / vitest 5.1.1 |
| 비밀·접속 문자열 grep 0건 | PASS | `grep -rElI "postgres(ql)?://[^ ]*:[^ ]*@"`(node_modules·.git·.env 제외) 결과 파일 0개(exit 1). 값 노출 방지로 -l 사용; `.env`는 git 무시 대상이라 제외 |

## ② 변경 파일 (수정 가능 경로 밖 0건)
- 신규: `ops/dev/check_env.py`, `ops/dev/README.md`, `.env.example`, `backend/requirements.lock`, `frontend/package-lock.json`, `reports/`·`data/uploads/` (빈 폴더, 무시됨)
- 수정: `.gitignore`(data/uploads/, test-results/, playwright-report/ 추가), `backend/requirements.txt`·`frontend/package.json`(기존 추적 파일을 새 의존성 목록으로 교체)
- 설치(저장소 밖): `frontend/node_modules`(승인 목록 10개 + 전이 의존), Playwright Chromium 159(chromium-1255, headless shell 포함)

## ③ 실행 명령과 결과
- `python ops/dev/check_env.py` 최초: 29/31 PASS, FAIL = frontend:playwright, frontend:vitest. 최종: 32/32 PASS(Chromium 디렉터리 점검 1건 추가). postgis·uuid-ossp는 public에 설치됨, 관리 계정은 슈퍼유저 아님, 임시 스키마 생성·DROP 성공, 앱 계정은 CREATE 권한 없음(권한 카탈로그 조회만, public 데이터 접근 0).
- `npm install`(frontend): 124 패키지 추가, 취약점 보고 14건(moderate 5·high 9) — 아래 ⑤ 참고.
- `npx playwright install chromium`: Playwright 1.65.1은 chromium-1255가 필요한데 로컬에는 1234만 있어 WO §5(+Chromium) 허용 범위에서 chromium(+headless shell)만 다운로드(123.8 MiB). 다른 브라우저 미설치.
- JUnit·테스트: 해당 없음(테스트 코드 없음, TC 없음).

## ④ TC 통과표
해당 없음(대상 TC 없음).

## ⑤ 설계 공백·불일치 / 확인 사항
- 정지 조건 해당 없음(확장 존재, 스키마 생성 가능, 승인 목록 밖 필요 패키지 없음).
- `uvicorn 0.51.0`은 승인 목록에 이름이 없지만 이미 설치돼 있고 FastAPI 실행에 필요해 requirements.txt에 포함했다. 승인 여부 확인 요청.
- `npm audit` 14건: 대표적으로 glob/minimatch(전이 의존, 개발 도구 경로). 수정안 `npm audit fix --force`는 @vue/test-utils를 2.4.11로 내리는 breaking change라 적용하지 않았다. 개발 전용 도구 의존이므로 사용자 판단 요청.
- 타입 검사 제안(vue-tsc 미설치 준수): `typescript` 7.0.2가 설치돼 있으므로 `tsc --noEmit`은 .ts 파일에 쓸 수 있으나 .vue SFC는 검사하지 못한다. .vue까지 검사하려면 vue-tsc 추가 승인이 필요하다(WO-008에서 결정 제안).
- `typescript 7.0.2`, `vite 8.3.8`, `vitest 5.1.1`, `vue-router 5.5.1`, `pinia 4.1.0` 등은 설치 시점 npm 최신 안정판을 그대로 고정했다. 호환성은 WO-008에서 실제 빌드로 확인 필요.
- `requirements.lock`은 전역 Python 환경의 `pip freeze`(77줄)라 프로젝트 외 패키지가 섞여 있을 수 있다. 격리 venv(.venv는 이미 gitignore)로 재생성하는 편이 안전하나 이 WO에서는 하지 않았다.

## ⑥ 공유 파일 변경 요청 / 다음 WO 메모
- 변경 요청 없음.
- WO-001: `TEST_DB_ADMIN_URL`로 임시 스키마 생성·DROP 확인됨. 확장 함수는 public에서 찾아야 하므로 search_path는 `test_x, public`.
- `.gitignore`는 `.pytest_cache/` 등 이미 포함. `reports/`는 gitignore이므로 JUnit XML(PD-19 잠정 `reports/junit-*.xml`)은 커밋되지 않는다 — 증거 보존 방식은 qa/메인 세션이 판단.

## ⑦ Evidence
커밋 없음(PD-05: 웨이브 종료 시 메인 세션이 커밋·해시 기재).

## ⑧ 남은 일
없음. qa 독립 검증 대기.
