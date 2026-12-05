# RESULT-WO-232 — W3 사전 QA (이월 실백엔드 E2E + WO-230·231 독립 검증)

## ① 요약
**조건부 PASS.** 실백엔드 E2E 신규 19건 통과(예상 실패 1건 = QA-D-064), 기본 구성 Playwright 2회 연속 1281 통과·실패 0·skip 1, `npm test` 511, 백엔드+qa 전체 최초 2999건 중 2996 통과(3 실패 = XPASS 신호 1 + 병렬 WO-301 하네스 2). QA-D-053·054·057(BE)·058·061·063 종결, 059 API 종결(화면은 QA-D-064), 056 WO-310 이월. 상세: `results/QA-WO-232.md`.

## ② 변경 파일 (수정 가능 경로 밖 0건)
- `tests/qa/test_w2_gate.py`(xfail 해제·보강, 신규 TC 4건)
- 신규 실백엔드 스펙: `tests/frontend/e2e/{work_plan,home,material,labor,equipment,notification}/real/*.real.ts`, `qa_w2_gate/real/{photo_retry,fake_vs_real}.real.ts`, 공용 `qa_w2_gate/support/realHelpers.ts`
- `docs/traceability/test_cases.csv`(7행: 정정 2·추가 5), `matrix.csv`(상태 열, trace_check 산출), `TRACEABILITY_MATRIX.md`(render)
- `docs/orchestration/DEFECTS.md`, `results/QA-WO-232.md`, `results/QA-WO-232-case-corrections.py`, 본 RESULT, `wo/WO-232.md`(진행 로그)
- 드라이버(`w232_real.py`)는 저장소 밖(스크래치패드).

## ③ 실행 명령과 최초 실행
`reports/junit-first-WO-232.xml`: pytest 전체 2999건 — 2996 통과·3 실패·0 skip(실패 내용은 QA-WO-232 §1). Playwright 기본 구성 `PW_PORT=5183 PW_OUTPUT_DIR=../test-results-wo232`: run1 `reports/junit-fe-wo232-e2e-run1.xml`, run2 `…run2.xml` 각 1281 통과·0 실패·1 skip. 실백엔드 `reports/junit-fe-wo232-real.xml`(17) · `…-real-correction.xml`(2). `npm test` 511 통과, typecheck 0, build 성공, ruff(tests/qa) 0. 정정 후 `tests/qa`: 69 통과·2 실패(QA-D-065).

## ④ TC 통과표
신규·재지정: TC-FR-WORK-07-10/07-11(E2E, 정정 모드 대상 추가, WO-231 스펙 통과), 07-14·06-18·10-19·LABOR-07-08(IT, qa 독립 테스트 통과), 10-20(E2E, 실백엔드 통과). `trace_check` 결함 0.

## ⑤ 설계 공백·불일치
1. **QA-D-064(Medium)**: SCR-LABOR-01 이 FARM_MANAGER 에게 하루 환산 시간 입력란을 주지 않는다(ADR-0177 #5·WO-230 API 와 불일치) — 소유 WO-226(frontend) 수정 요청.
2. QA-D-065: `tests/qa` 매트릭스에 WO-301 의 `PATCH /cost-logs/{cost_log_id}` 경로 변수 해석기 필요(WO-301 종료 후).
3. 가정: 화면 재로드는 토큰이 메모리뿐이라 로그아웃(설계대로) — 서버 상태는 API 로 확인. 로그인 20/분 제한 때문에 실백엔드 스펙은 API 토큰을 캐시하고 두 세션으로 나눠 실행.
4. FIELD_WORKER 금액 키 PATCH 는 400(미지정 키 거부) — TC-07-14 는 400/403 허용·"거부·미변경".
5. 화면 명세 SCR-WORK-M-01 정정 모드 본문·SCR-NOTIF 필드명(QA-D-060)은 설계 후속.

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- frontend(WO-226 소유): QA-D-064(읽기 `GET /farm-businesses/{id}/labor-settings`, 저장 권한 LABOR_MANAGE). 고치면 `labor.real.ts` 3번째 테스트의 `test.fail` 마커 제거.
- qa(WO-301 후): World.ids 에 cost_log 해석기.
- 메인: 웨이브 종료 커밋 후 `w2`식 Evidence 로 FR-WORK-07·10 Done 후보(보류 해소) 기록 가능.

## ⑦ Evidence
커밋·푸시 하지 않음(메인 세션).

## ⑧ 남은 일
QA-D-064 수정·재검증, QA-D-056(WO-310), '취소 포함' 화면 연결(후속 FE), 설계 문서 보강.
