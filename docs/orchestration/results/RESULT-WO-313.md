# RESULT-WO-313 — W3 백엔드 후속 수정 (QA-D-067·069·072)

## ① 요약·판정
**PASS.** `python -m pytest tests/backend tests/qa` 한 프로세스 실행이 **4961 통과 · 0 실패 · 0 오류 · 0 skip · 0 xfail**(1930초, `reports/junit-be-final-w3-313.xml`). `ruff check backend tests/qa tests/backend` 0, `mypy app` 0(235 파일). `python -m app.db.sweep --drop` 후 고아 스키마 0(다른 pytest 프로세스가 없음을 확인한 뒤 실행; 98개는 중단·종료된 내 실행분 포함).

## ② 변경 파일
- QA-D-067: `backend/app/modules/settlement/service.py`(`settlement_statuses_of_sales` 추가: `DISTINCT ON` 한 문장, 단건 함수와 같은 우선순위 CONFIRMED > 최신), `settlement/__init__.py`(공개), `profit/service.py`(루프 안 호출 -> 일괄 조회), `tests/qa/test_w3_gate.py`(strict xfail 마커만 제거, 단언 `large <= small + 1` 유지).
- QA-D-072: `backend/app/core/db.py`(`DB_POOL_SIZE`/`DB_MAX_OVERFLOW` 환경 변수로 풀 제한 가능, 기본은 SQLAlchemy 기본 5/10 그대로), `backend/app/db/conn.py`(접속 실패 시 `UnicodeDecodeError`를 원인 안내 `RuntimeError`로 변환, 접속 정보 미포함), 신규 `tests/backend/factories/conn_release.py` + `tests/backend/conftest.py`·`tests/qa/conftest.py`의 `pytest_runtest_setup` 훅(테스트 폴더 그룹이 바뀔 때 이전 그룹의 엔진 `dispose`·관리자 연결 `close`).
- QA-D-069: `ruff check tests/backend --fix --unsafe-fixes` 85건(payment 47·settlement 32·profit 5·sales 1; Decimal 표기·쓰지 않는 풀기 변수·불필요 noqa). 단언·케이스 변경 없음.
- 진행 로그: `docs/orchestration/wo/WO-313.md`. 선실패 JUnit: `reports/junit-first-WO-313.xml`(`--runxfail`로 QA-D-067 단언 실패 기록).

## ③ 실행 결과와 중간 실패(원인과 처리)
1. 1차 전체 실행: 82%에서 3 실패 후 84%에서 정지. 3 실패는 `work_log_photo` QAD053 병렬 4요청, 정지는 `work_log_sync::test_service_level_race_with_two_connections`(6스레드 barrier). 원인은 내가 처음 넣은 테스트 풀 2/2 제한 -> 동시에 6연결이 필요한 테스트가 교착. 풀 제한을 테스트 기본에서 제거(환경 변수 옵션만 유지).
2. 3차 실행: 21 실패 + 37 오류. (a) `tests/qa`가 파일마다 그룹 전환으로 간주돼 파일 간 공유하는 관리자 연결을 닫음 -> qa는 폴더 1그룹으로 수정. (b) `material_stock` 6건은 실행 중 자정을 넘겨 모듈 상수 `TODAY`(11-29)와 서버 날짜(11-30)가 어긋난 것으로 코드 무관(단독 재실행 49건 통과).
3. 4차(최종): 위 수정 후 전체 통과. 연결 수는 실행 중 상시 10~17개 수준(이전 47→65→100 소진).
- 재현 이슈 없음: 이전 `test_settlement_idempotency` 병렬 3 실패는 연결 소진 때문이었고 이번엔 통과.
- 보안: `--tb=short` 사용, JUnit에 비밀번호 문자열 없음 확인(`password=` 검색 0).

## ④ 설계 공백·가정
- 폴더 그룹 해제 방식은 테스트 하네스 전용이며 운영 코드에는 영향 없음. 테스트 폴더 간 세션 픽스처를 새로 공유하려면 같은 그룹이어야 한다(`conn_release.enter` 주석).
- 남은 `ruff check .` 154건은 범위 밖(수정 가능 경로 밖): `docs/orchestration/results/*.py` 68, `scripts/` 57, `docs/design/tools` 19+6, `ex`·`ops/dev` 4. 일회성·도구 스크립트라 Gate 5 CI 구성에서 제외 경로 설정 또는 별도 정리 결정 필요(QA-D-069 후속, 메인).
- 자정 경과에 약한 테스트(`material_stock` `TODAY` 모듈 상수)는 CI 야간 실행 시 간헐 실패 가능 -> 테스트에서 호출 시점 날짜를 쓰도록 후속 정리 권고(이번 WO 범위 아님, 약화 아님).
- 위 DEFECTS 상태 갱신(QA-D-067·072 해결, 069 부분 해결)은 DEFECTS.md가 이 WO의 수정 범위 밖이라 메인이 반영해 주세요.

## ⑤ Evidence
`reports/junit-first-WO-313.xml`(선실패), `reports/junit-be-final-w3-313.xml`(최종 4961 통과). 커밋은 메인 세션.
