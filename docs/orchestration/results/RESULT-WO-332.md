# RESULT-WO-332 — W3 게이트 후속(프런트): 케이스 ID 정합·real 스펙 수정 (2026-11-30)
## 결과: 완료 (QA-D-073 해소, QA-D-074 프런트 몫 해소)
1. QA-D-074(프런트): `tests/frontend/e2e/settlement/settlement_list.spec.ts` 제목 16곳 변경, 단언 불변. NEW-SETTLE-LIST-FE-01~04 → TC-FR-SETTLE-03-19~22-E2E, NEW-PREP-FE-01~04 → TC-FR-AUTH-06-09~12-E2E. 다른 파일(prep.test.ts, shell_business_type.test.ts)에는 옛 ID가 없다. `NEW-` 잔존은 무관한 입력값 'NEW-VAR' 1건뿐이다.
2. QA-D-073: `tests/frontend/e2e/profit/real/profit.real.ts` 의 `loginAs(..., '/')` + "홈 대시보드 열기" 클릭 2쌍을 `loginAs(..., '/dashboard')` 로 교체했다(클릭 제거, 이후 단언은 그대로). 실백엔드(임시 스키마 test_13d011ad, 스펙 단독 실행) 4/4 통과, 스키마 삭제 확인. JUnit `reports/junit-fe-real-WO-332-profit.xml`. 이제 qa 사본 `smoke/smoke_profit.real.ts` 는 삭제해도 된다(qa 소유라 손대지 않음).
3. 회귀: vitest 721/721(`reports/junit-fe-unit-WO-332.xml`, 실행 직후 복사), Playwright 모의 API settlement·profit·cost·sales 544/544 통과(데스크톱+모바일, PW_PORT=5191, `reports/junit-fe-e2e-WO-332.xml`).
## 메모
- 새 TC-ID 가 JUnit 에 들어간 것 확인(6건 일치). `trace_check` 의 SETTLE-03·AUTH-06 상태 변화는 백엔드 이름 변경분(QA-D-074 백엔드 몫, WO 범위 밖)이 남아 있어 그쪽 완료 후 Passing 으로 바뀐다.
- 실백엔드 실행에는 저장소 밖 스크래치의 기존 드라이버(`w329_real.py`)를 재사용했다. 제한 사항 준수: matrix/test_cases/backend/tests/backend/tests/qa 미수정, 운영 public 쓰기 없음, 커밋·푸시 없음.
