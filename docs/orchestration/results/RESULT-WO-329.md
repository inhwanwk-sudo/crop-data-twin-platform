# RESULT-WO-329 — W3 게이트: Core 완결(스모크 5 시나리오, Core 128 FR 상태 감사)

## ① 요약·판정
**조건부 PASS — W4 시작 가능.** 독립 재실행: 백엔드 4990 통과(단일 프로세스, 0 실패), 프런트 단위 721, 전체 Playwright(데스크톱·모바일) 2121 통과·1 skip(기존)·0 실패, 실백엔드 E2E 55 통과, 스모크 5 시나리오 통과(이중 처리 0), 임시 스키마 고아 0, 공개 스키마 불변. 조건 5개(W4 착수를 막지 않음)와 상세는 `results/QA-WO-329.md`. 신규 결함 QA-D-073~077(Low 5건), 기존 QA-D-057·064·067·068(조건)·072 종결.
조건: ① 낡은 JUnit `reports/junit-fe-WO-327-matrix.xml` 을 archive 로 이동(메인) ② `NEW-…` 케이스 22건 테스트 이름을 TC-ID 로(backend·frontend) ③ `profit.real.ts` 두 곳(frontend) ④ 횡단 권한 FR 운영 코드 `@trace`·중복 라우트 정리 ⑤ 커밋 후 Evidence 로 50 FR Done 전환.

## ② 변경 파일(수정 가능 경로 밖 0건; 예외는 WO 지시로 허용된 1건과 reports/ 산출물)
- 테스트: 신규 `tests/qa/test_w3_final_gate.py`, 신규 `tests/frontend/e2e/smoke/smoke_w3.real.ts`·`smoke_roles.real.ts`·`smoke_profit.real.ts`(profit.real.ts 사본, 두 곳 교체).
- WO 지시 허용 1건: `tests/backend/integration/material_stock/test_safety_stock.py`(모듈 상수 `TODAY` → 호출 시점 `_today()`, 단언 불변).
- 추적성: `docs/traceability/test_cases.csv`(1,585 → 1,607: 22행 추가, 4행 재지정), `docs/traceability/matrix.csv`(상태 열·파생 Test_IDs 만), 재생성된 `docs/TRACEABILITY_MATRIX.md`·`docs/design/영농경영플랫폼_테스트케이스정의서_v1.0.md`(`trace_render`).
- 문서: `docs/orchestration/DEFECTS.md`(QA-D-073~077, 갱신 기록), `docs/orchestration/wo/WO-329.md`(진행 로그), `results/QA-WO-329.md`·`RESULT-WO-329.md`·`QA-WO-329-case-additions.py`·`QA-WO-329-audit.py`·`w3_done_candidates.json`.
- 코드·DDL·ADR·명세·`core/**`·`shell/**`·`api/**`·`main.py` 수정 0건. 커밋·푸시·되돌리기 git 명령 0건. 운영 `farm_db` public 쓰기·DDL 0건(검증은 `DEV_SCHEMA` 임시 스키마만; 점검은 메타데이터 조회만).
- 임시 이동 1건(복원 완료): `reports/junit-fe-WO-327-matrix.xml` 을 `trace_check --write` 하는 동안만 스크래치로 옮겼다가 원위치(QA-D-075 의 효과 계산용).

## ③ 실행 명령과 최초 실행 결과
| 명령 | 최초 실행 결과 | JUnit |
|---|---|---|
| `python -m pytest tests/backend tests/qa -p no:cacheprovider --tb=short -q` | **4990 통과·0 실패·0 오류·0 skip**(52분 38초) | `reports/junit-first-WO-329-be.xml` |
| `cd frontend && npm test` | 721 통과(69 파일) | `reports/junit-first-WO-329-fe-unit.xml` |
| `npm run typecheck` · `npm run build` | 통과 · 통과 | `reports/first-run-WO-329-{typecheck,build}.log` |
| `npx playwright test`(PW_PORT=5181) | 2121 통과·1 skip·0 실패(20분 18초) | `reports/junit-first-WO-329-fe-e2e.xml` |
| 실백엔드 E2E 스펙별(`w329_real.py`, 스크래치) | harvest 2 · cost 3 · sales 2 · settlement 4 · settlement_list 4 · close 6 · menu 8 · smoke S1~S4 4 · smoke S5 6 · smoke_profit 4 · work_log_mobile 5 통과(최종), labor 3·material 2·equipment 2·work_log_admin 3(W2 세계 드라이버) 통과 | `reports/junit-fe-real-WO-329-*.xml` |
| `pytest tests/qa/test_w3_final_gate.py` | 첫 실행 2 실패(내 테스트 오류) → 수정 후 9 통과 | `…-first.xml` / `junit-qa-WO-329-final-gate.xml` |
| `python scripts/trace_check.py` | 원 상태 결함 2건(AUTH-04·12, 낡은 JUnit) → 제외 시 결함 0 | |
| `python scripts/trace_render.py --check` | 일치 | |
| `python -m app.db.sweep` | 고아 0 | |
실백엔드 최초 시도의 실패는 모두 드라이버·스펙 작성 오류(QA-WO-329 §2)였고, 구현 결함이 아니다. 로그인 IP 제한(429)을 피하려고 스펙 파일별로 분리 실행했다.

## ④ TC 통과표
- 신규 TC(WO-314·330)는 카탈로그에 22행 추가했고 **테스트 이름에 TC-ID 가 없어 집계되지 않음**(통과는 위 JUnit 로 확인): SETTLE-03-08~22 15행, AUTH-13-11~13 3행, AUTH-06-09~12 4행 — 매핑표는 DEFECTS QA-D-074.
- W3 FR 케이스(최종): 감사표 `results/QA-WO-329.md` §6. Done 후보 50 FR 은 정의된 케이스 전부 통과(예: SALE-07 17/17, SETTLE-06 19/19, COST-09 18/18, AUTH-22 18/18, WORK-10 20/20). 미통과 사유는 이름 변경 대기(3 FR)·W5 예정(2 FR)뿐이며 실패한 케이스는 없다.

## ⑤ 설계 공백·불일치(가정 포함)
`results/QA-WO-329.md` §10 에 취합했다(메인 세션이 PENDING_DECISIONS 로): QA-D-066·071, SALES_MANAGER `SETTLEMENT_VIEW` 부재, 명세 대 시드(FW 수확 화면·월마감 실행자·FW 홈), 계량표 사진 업로드 API 없음, API 명세 Core v1.27 개정, 마감 화면 `isPrepAccount`, 목록 500행 상한, 그 밖 구현 WO 가정들. 가정(보수적 기본값으로 진행): 신규 케이스 ID 는 정식 `TC-FR-…` 로 부여하고 구 제안 ID 를 Spec_Ref 에 보존 / 정산 목록 새 키 재시도의 판매 중복은 물량 한도(422)로도 거절되므로 409 와 422 모두 인정.

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- (메인) `reports/junit-fe-WO-327-matrix.xml` → `reports/archive-selfreports/` 이동(QA-D-075).
- (backend) `test_settlement_list.py`·`test_auth_me_business_type.py` 의 마커·함수 이름을 TC-ID 로(QA-D-074), 중복 라우트 `GET /equipment/cost-summary` 정리와 라우트 린터 규칙 추가(QA-D-076).
- (frontend) `settlement_list.spec.ts` 제목을 TC-ID 로(QA-D-074), `profit/real/profit.real.ts` 25·130행(QA-D-073; 고치면 `smoke_profit.real.ts` 삭제 가능).
- (메인 승인 후) 동결 파일 `core/**`·`shell/**` 에 횡단 FR `@trace` 한 줄(QA-D-077).
- W4 메모: ① Extended 는 새 Extended 테이블을 쓰므로 WO-316 §4 의 `search_path` 폴백(public 읽기) 실험은 하지 말 것 ② 실백엔드 E2E 는 스펙 파일별 분리 실행 + 대문자 `D:\` 경로 ③ 스크래치 드라이버 `w329_real.py` 는 사용자·비밀번호를 프로세스 환경변수로만 넘기며 재사용 가능 ④ 사이드바 규칙값은 W4 화면 WO 마다 병합 후 `W1_SNAPSHOT` 재대조.

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션이 수행. Done 후보 목록과 JUnit 경로는 `results/w3_done_candidates.json`, `results/QA-WO-329.md` §1~2.

## ⑧ 남은 일
1. 위 조건 5개(특히 QA-D-075 의 이동과 QA-D-074 의 이름 변경 뒤 `trace_check` 재실행 → AUTH-06·13·SETTLE-03 이 Done 후보로 합류).
2. 커밋 후 Evidence 기록, 50 FR(+3 FR) Done 전환.
3. NFR-04~08·사람 기준 1분 입력 측정은 W5(WO-504). 안티바이러스 제외·Gate 5 CI 의 `ruff check .` 제외 경로는 W5.
4. 자정 취약 수정의 효과는 다음 CI 전체 실행에서 재확인(이번 최초 전체 실행은 수정 전 로딩분).
