# RESULT-WO-441 (frontend, 2026-12-04)
backend/·tests/backend·tests/qa 미수정, 커밋·푸시 없음, 비밀 비기록.

## 변경
- QA-D-108: `frontend/src/features/notification/pages/PushSettingsPage.vue` 2행 @trace 에 `FR-AUTH-05` 추가(주석만). 총괄이 `trace_check --write` 로 판정.
- QA-D-106: `frontend/package.json`·`package-lock.json` devDependency `@types/node@24.19.4`(정확 고정; `npm audit --omit=dev` 0건). `tests/frontend/tsconfig.json` 에 `types:["node"]`+`typeRoots`(frontend/node_modules/@types). `tests/frontend/e2e/nfr/nfr_work_input_time.spec.ts` 의 `test.skip(title, body, details)` 를 올바른 순서 `(title, details, body)` 로 교정(TS2559; skip 사유·의미 불변). 선 증거 `reports/first-run-WO-441-typecheck.log`(11건) -> 후 `npm run typecheck` 0건.
- QA-D-107: `tests/frontend/e2e/master/real/master_real.real.ts` 소스 등록에 이용범위·확인일(2026-11-01)·제한사항 입력 추가(mock 스펙과 같은 값). `tests/frontend/e2e/settlement/real/settlement.real.ts` 의 `/approvals/pending`(FIELD_WORKER) 기대를 403 에서 `200 + items [] + total 0 + 금액 키 0` 으로(ADR-0063 항4, QA-D-066 종결) — 약화가 아니라 더 엄격한 새 계약 단언. 나머지 403 단언 유지.

## 증거
| 항목 | 결과 | 파일 |
|---|---|---|
| 선(낡은 스펙 실패) | settlement 1 실패, w1 master 2 실패 | `reports/junit-first-WO-441-real-settlement.xml`, `junit-first-WO-441-real-w1-master.xml`(WO-506 최초 실행 사본) |
| 후 실백엔드 settlement.real.ts | 4/4 통과 | `reports/junit-fe-real-WO-441-settlement.xml`, `real-WO-441-settlement.log` |
| 후 실백엔드 master_real.real.ts | 6/6 통과 | `reports/junit-fe-real-WO-441-w1-master.xml`, `real-WO-441-master.log` |
| typecheck(CI 명령) | 앱+tests 0 오류 | — |
| build | 통과 | — |
| vitest | 1,042 통과 / 0 실패(기준 1,042, 감소 0) | `reports/junit-fe-unit-WO-441.xml` |
| Playwright(mock) e2e/master·settlement·notification·nfr_work_input_time, PW_PORT=5191 PW_WORKERS=2 | 361 통과, 3 skip(기존 사유 skip: TC-NFR-WORK-01-01 UX 데스크톱·모바일+LOCAL-WORK-01), 0 실패 | `reports/junit-fe-e2e-WO-441.xml` |

실백엔드: 임시 스키마(`test_<hex>`)+무작위 비밀번호(env 전용)+uvicorn 8000, 스펙 파일별 분리 실행, 종료 시 스키마 삭제 확인. 드라이버는 저장소 밖 스크래치 `w441_driver.py`(WO-434 드라이버 기반, 일반화; 시드: 농장·5역할 사용자·진행 작형·수확 판매가능 1,000). 운영 public 접근 없음. matrix/test_cases 미수정.

## 권장안으로 처리한 판단
- @types/node 는 devDependency 추가 방식(tsconfig 만으로는 설치 불가). 프로덕션 의존성 불변.
- 드라이버 저장소 이전은 QA-D-109 권고 그대로 미착수.
