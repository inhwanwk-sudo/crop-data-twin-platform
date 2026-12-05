# RESULT-WO-229 — W2 게이트 (qa-engineer, 2026-11-27)

상세 근거·표·정정 원문: `docs/orchestration/results/QA-WO-229.md`(부록 A에 정정 전 원문). 결함: `DEFECTS.md` QA-D-053~063.

## ① 요약·판정
**조건부 PASS.** W2 42 FR 케이스 364건 전부 최종 통과(`trace_check` 결함 0, `trace_render --check` 일치). Done 후보 34 FR, **보류 8 FR**(CYCLE-07·08, MATERIAL-03, LABOR-02·03, EQUIP-02, WORK-07, WORK-10 — QA-WO-229 §9). 신규 결함 11건(QA-D-053~063), QA-D-041~048·050·052 해소 확인. 정지 조건(FAIL 3회·public 불변 위반·고아 스키마) 해당 없음.

## ② 변경 파일 (수정 가능 경로 밖 0건)
`tests/qa/test_w2_gate.py` · `tests/frontend/e2e/qa_w2_gate/mobile_halves.spec.ts`(신규) · `tests/frontend/e2e/work_log_mobile/real/work_log_mobile.real.ts`(신규) · `tests/frontend/e2e/menu/support/sidebarRule.ts`(주석) · `tests/frontend/e2e/**` 역할 루프 케이스에 `test.slow()` 1줄(37곳+`roleCheck`, 단언 변경 없음, QA-D-063) · `docs/traceability/test_cases.csv`(16행) · `matrix.csv`(상태 열) · 생성 뷰 `TRACEABILITY_MATRIX.md` · `docs/orchestration/DEFECTS.md` · `results/QA-WO-229.md`·`RESULT-WO-229.md`·`QA-WO-229-case-corrections.py`·`w2_done_candidates.json` · `wo/WO-229.md`. `reports/junit-fe-WO-221-menu-before.xml` 을 `reports/archive-selfreports/` 로 이동(트레이스 오염 방지, 삭제 아님).

## ③ 실행 명령과 최초 실행 결과 (JUnit: `reports/w229/`)
| 명령 | 최초 결과 |
|---|---|
| `python -m pytest tests/backend tests/qa -p no:cacheprovider` | 2930건: 2928 통과·**1 실패**·1 xfail (둘 다 낡은 `tests/qa` 하네스, 정리함). `junit-be-first.xml` |
| 정리 후 `pytest tests/qa` | 66 통과·1 xfail(QA-D-053), ruff·mypy 0 |
| `npm test` / `typecheck` / `build` | 495/495 · 오류 0 · 성공 |
| 기본 구성 `npx playwright test` 1~4회차 | 1158: 1153/**4 실패**/1 skip · 1158: 1156/**1 실패** · 1158: 1155/**2 실패** · **1160: 1159/0/1 skip**. 실패 7건은 모두 역할 루프 30 s 타임아웃(QA-D-063; 단독 재실행 통과). 최초 실패는 그대로 기록 |
| 실백엔드 E2E(임시 스키마, `D:\` 경로) | WO-223 이월 3건 통과(데스크톱 4회+모바일 1회, 첫 실행부터), WO-221 5/5, WO-224 3/3, 메뉴 8/8 |
| `python -m app.db.sweep` | orphan 0 |
운영 `farm_db` `public` 은 읽지도 쓰지도 않았다(임시 스키마만, 세션마다 DROP). 비밀·개인정보 비기록(사용자·비밀번호는 세션별 난수, 프로세스 환경변수).

## ④ TC 통과표
W2 42 FR 364건: 최초 359 통과·5 실패(WORK-02-05·03-05·04-05·05-04 타임아웃, EQUIP-06-04 qa 첫 spec 오류), **최종 364 통과·0 실패·0 미증명**. FR별 표는 QA-WO-229 §8. 케이스 정정·재지정 16건(QA-WO-229 §4), 부분 PASS 판정 전부 PASS 로 확정(없던 모바일 반쪽 12 테스트를 qa 가 추가, SCR-COST-01 몫 4건은 W3 WO-321 이월).

## ⑤ 설계 공백·불일치 (가정 포함)
- 가정(보수적 기본값): PC 화면 OFFLINE 케이스는 명세 "오프라인: PC 미지원/전용"에 맞춰 "입력 보존·안내·복구 후 1회 반영"으로 재정의(검증 범위 축소 아님). 화면 명세 §1 "관련 FR" 열에 FR-MATERIAL-07·LABOR-07·EQUIP-05·PLAN-06(M-02) 누락 → 설계 문서 후속.
- 결정 필요: QA-D-053 사진 멱등 키(ADR), QA-D-055 작업일지 관리자 권한 코드, QA-D-058 현장 작업자 본인 일지 수정 경로, QA-D-059 하루 환산 시간 권한.
- 문서 드리프트: QA-D-060(알림 명세 필드명·DELETE), QA-D-062(작형 명세 3건).
- 사이드바 병합값은 규칙으로 산출되며 최종 FO 25·FM 22·SYS_ADMIN 18·FW 17(모의·실백엔드 일치).

## ⑥ 공유 파일 변경 요청·다음 WO 메모
`frontend/src/api/`(multipart·Blob, QA-D-054), `frontend/playwright.config.ts`(timeout, QA-D-063), 프런트 `fakeWork.ts` FW 금액 응답(QA-D-061). W3 초: 실백엔드 스펙 추가(222·225·226·228·227), WO-321 이 SCR-COST-01 케이스 4건 인계, WO-308/316 이 CYCLE-07-09·08-07 W3 부분 증명. 새 xfail(strict)는 QA-D-053 하나(고치면 마커 제거).

## ⑦ Evidence
커밋 전. 메인 세션이 W2 커밋 후 `python scripts/w2_fill_evidence.py <hash>`(후보 34 FR, 보류 8 FR 은 `w2_done_candidates.json` 의 `excluded`). 지금은 W2 42 FR 이 `In Progress/Passing`(Done 은 Evidence 필요).

## ⑧ 남은 일
QA-WO-229 §10 이월 목록(실백엔드 스펙 5종, ApiClient, 역할 루프 구조 개선, W3 케이스 인계, 결정 4건, Gate 5: DDL 26~28 운영 적용·실기기 푸시·NFR 실측).
