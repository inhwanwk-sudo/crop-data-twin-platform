# RESULT-WO-439 — W5 화면 규약 후속(프런트) (자기보고, qa 미검증)
**요약**: 목표 1·2 완료, 3은 변경 없이 재기록. 백엔드·matrix/test_cases·운영 DB 변경 없음. 커밋·푸시 안 함.

## ① 마감 409 뒤 사유 유지 (SCR-COST-01, SCR-RISK-01)
- 비용: `features/cost/components/CostDetailPanel.vue` — CLOSED_PERIOD 응답에도 `mode`를 닫지 않음(폼·입력값 유지, 안내 배너는 폼 안, `locked` 이벤트는 유지해 폼을 나가면 행 동작이 사유와 함께 비활성).
- 시장위험: `ChangeConfirmDialog.vue`에 `closed`/`closedMonth`/`closedCycleId` 속성 추가(ClosedAwareBanner로 재오픈 링크 표시), `MarketRiskPage.vue` 취소 대화상자를 닫지 않고 사유 유지, 쓰이지 않게 된 `pageClosed` 제거.
- 테스트(단언 약화 없음): `cost_list.spec.ts` 마감 케이스에 "폼·값 유지" 단언 추가 후 '돌아가기' 뒤 비활성 단언 유지, `risk_screen.spec.ts` 마감 취소 케이스에 "대화상자·사유 유지" 단언 추가. `xcut_audit`: audit_rules R4 스펙이 어노테이션이던 "입력 유지"를 expect로 격상(전 28 드라이버, 폼 재시작 분기 제거), `engine.closedProblems`에 R5(사유 유지) 검사 추가, 음성 대조 1건 추가(폼을 닫는 가짜 화면을 R5로 검출).

## ② '삭제' → '행 제거' (SCR-WORK-M-01)
- `WorkLogQuickPage.vue` 5개 버튼 문구·aria-label을 `자재/인력/장비/사진 N 행 제거`로 변경.
- `xcut_audit` R1 허용 목록 비움, 소스 전체 스캔이 허용 0건·위반 0건으로 통과(마지막 "허용 항목 사용 중" 단언은 모순이라 삭제), 인벤토리 LOCAL 예외 제거·항목명 '작성 중 행 제거'.
- 선택자 보정(의미 불변): `work_log_quick.spec.ts`('사진 5 행 제거'), `qa_w2_gate/mobile_halves.spec.ts`('사진 2 행 제거').

## ③ 설계 후속(변경 안 함, 재기록)
- '취소 포함' 보기 부재: 구획 취소(SCR-FIELD-01)·저장 로트 취소(SCR-STORE-01)·시장위험 기록 취소(SCR-RISK-01).
- SCR-PLAN-01은 '취소 포함' 토글(레지스터 CG-01) 대신 상태 필터 '취소' 사용.
- 비고: 시장위험 정정 폼(RiskCorrectForm)은 마감 409에서 사유 확인 대화상자는 닫고 폼 필드는 유지(사유만 재입력) — 이번 범위 밖, 일관성 후속 후보.

## 검증
- 선실패: `reports/junit-first-WO-439.xml` — 196건 중 5종 실패(×2 프로젝트: cost 마감 폼 유지, risk 마감 취소 대화상자 유지, 모바일 선택자 2종, R1 허용 0건).
- 구현 후: 대상 폴더(xcut_audit·cost·market_risk·work_log_mobile·mobile_halves, 데스크톱+모바일) 1,052건 1회차 `reports/junit-WO-439-targeted.xml` 1,001 통과·16 skip(기존: 마감이 잠그지 않는 8동작×2)·실패 35건은 모두 과부하 시간초과(이 머신이 이번 실행 중 느림, 35분; 브라우저 120개 상주 — 기존 7분 기준)로 판단 — 실패 항목을 재실행해 전부 통과: `…-rerun2.xml`(확대 508건, 490 통과·4 skip), `…-rerun3.xml`(1워커 53/53), `…-offline-mobile.xml`(오프라인 5개 폴더+quick+중복제출, 데스크톱·모바일 202 통과, 2건 로그인 시간초과는 단독 재실행 `…-rerun4.xml` 4/4 통과), `…-selftest.xml` 스크립트(자가시험·인벤토리 24/24).
- 유일한 진짜 실패 1건(R1 스펙의 모순 단언)은 수정 후 통과. 기존 케이스 감소 0(삭제·skip 추가 없음).
- 단위 1,042 통과(`junit-WO-439-unit.xml`), `tsc`(앱) 0, build 통과. 테스트 tsconfig의 TS 오류 11건은 기존 nfr/smoke의 node 타입 문제(WO-437 기록과 동일, 이번 변경 파일 0건).
- 한계: 1회차 전체를 한 번에 녹색으로 얻지 못했고 실패분을 저부하 재실행으로 증명했다. WO-506 전체 재실행 때 저부하 기준선 확인 권장.
