# RESULT-WO-435 — CI 배선: PR 단계 스모크(QA-D-097)

## 요약
PR 포함 모든 이벤트에서 `smoke-real` 잡이 돌도록 `.github/workflows/ci.yml` 에 추가했다. 잡은 PostGIS 서비스 컨테이너를 쓰고, `scripts/ci_real_smoke.sh` 가 WO-503 의 `real_driver.py` 를 호출해 `smoke_w5_chain.real.ts`(5 시나리오를 한 `crop_cycle_id` 로 잇는 연속 스펙)를 실백엔드로 실행한다. 이 배선은 로컬에서 정적 검증만 했고 CI 에서는 한 번도 실행하지 않았다. 앱 코드와 기존 tests 파일은 수정하지 않았다.

## 변경 파일
- `scripts/ci_real_smoke.sh` (신규)
  - `reports/` 를 만든다.
  - 리눅스에서는 `npx.cmd` 이름의 shim 을 PATH 에 둔다. `real_driver.py` 가 `npx.cmd` 를 하드코딩하고 있어서이며, tests 파일은 건드리지 않았다.
  - 드라이버를 실행하고 종료 코드를 그대로 전달한다(실패 시 잡 실패, 잠금이 있으면 3, uvicorn 미기동이면 2).
- `.github/workflows/ci.yml`
  - `smoke-real` 잡 추가: `postgis/postgis:15-3.4` 서비스, 파이썬·노드·Chromium 설치, `db_bootstrap.sh`(무작위 비밀번호·JWT 키, 마스킹), 스모크 단계, 고아 스키마 sweep(`if: always()`), `junit-frontend-real-smoke` 아티팩트로 JUnit 업로드.
  - `trace` 잡 `needs` 에 `smoke-real` 추가.
  - 기존 PR 단계 이름은 "빠른 모의 스모크(로그인·셸만)"로 바꾸고, 실백엔드 스모크는 별도 잡임을 주석으로 밝혔다.
- `tests/qa/test_ci_smoke_wiring.py` (신규, 정적 단언 6건): 잡이 PR 에서 skip 되지 않음, postgres 서비스 존재, 스모크 단계가 올바른 스펙을 호출하고 `continue-on-error`/retry 가 없음, 부트스트랩이 스모크보다 앞섬, JUnit 업로드, trace 가 스모크를 기다림, 모의 설정으로 `smoke` 폴더를 돌리는 단계가 없음, 래퍼에 비밀 값·IP 제한 우회가 없음.

## 규약 준수
- `reports/real-backend-8000.lock`: 드라이버의 기존 규약을 그대로 사용한다. 래퍼는 잠금을 지우거나 우회하지 않는다.
- 로그인 IP 제한: 우회하지 않는다. 브라우저와 API 모두 127.0.0.1 에서 접속한다.
- 비밀: 워크플로 시크릿 0건(`secrets.` 문자열 0건). 값은 임의 생성하며 서비스 컨테이너 비밀번호는 일회용이다. 저장소에 기록한 값은 없다.
- 운영 `farm_db` 는 접근하지 않는다. 임시 서비스 컨테이너와 `test_<hex>` 스키마만 쓴다.

## 정정(작업 순서 2)
`frontend/playwright.config.ts`(모의 모드)는 `*.spec.ts` 만 선택하므로 `*.real.ts` 만 있는 `tests/frontend/e2e/smoke` 에는 `playwright test smoke` 가 0건을 선택한다. 올바른 명령은 `python tests/frontend/e2e/smoke/real_driver.py smoke_w5_chain.real.ts <junit>` 이고, 이를 `ci_real_smoke.sh` 로 감쌌다. 정적 테스트가 모의 설정으로 `smoke` 를 돌리는 단계의 재도입을 막는다.

## 검증
- `python -m pytest tests/qa/test_ci_tools.py tests/qa/test_ci_smoke_wiring.py`: 기존 6건 + 신규 6건 = 12건 통과(`test_ci_tools` 의 YAML 파싱·시크릿 0건 단언 포함).
- `bash -n scripts/ci_real_smoke.sh` 통과, `ruff check` 신규 테스트 통과.
- 전체 pytest 는 WO-506 몫이라 실행하지 않았다.

## 한계 및 사용자 몫
- 워크플로 문법은 YAML 파싱과 정적 단언까지만 확인했다. `act` 는 쓰지 않았다.
- **첫 실제 실행은 원격 저장소와 푸시가 필요해 사용자 몫이다.** 확인할 것: ① `ubuntu-latest` 에서 `npx.cmd` shim 이 동작하는지, ② 서비스 컨테이너의 `farm_db_admin` 권한으로 `test_<hex>` 스키마 생성·DDL 적용이 되는지, ③ Vite(5201)와 uvicorn(8000) 기동 시간. 드라이버는 uvicorn 로그를 `DEVNULL` 로 버리므로 실패 원인을 CI 로그에서 보기 어렵다. 이는 tests 파일이라 수정하지 않았고, 후속 개선 후보(별도 WO)다.
- 스모크는 push·nightly·release 에서도 돈다. 로컬 실측 22 s 수준이다.
- `matrix.csv`·`test_cases.csv`·DEFECTS 는 수정하지 않았다. QA-D-097(프로세스·CI)은 첫 원격 실행이 통과한 뒤에 Closed 로 바꾸기를 권한다.
- 커밋·푸시는 하지 않았다.
