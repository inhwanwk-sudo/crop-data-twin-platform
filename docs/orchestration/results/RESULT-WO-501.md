# RESULT-WO-501 — 삭제 금지 전수·정정/취소 사유 전수 (2026-12-04)

**첫 줄(릴리스 차단 항목): 삭제 금지 위반 없음.** 변경 라우트 140개 중 DELETE 는 본인 기기 푸시 구독 해제 1건(`is_active=false`, 행 유지)뿐, 앱 코드의 물리 DELETE 는 `idempotency_key` 2곳(ADR-0157)뿐, DB DELETE 권한도 그 1개 테이블뿐이다.

## ① 요약·판정
**조건부 PASS(결함 등록·strict xfail 고정).** 카탈로그 BE 94 케이스는 전부 통과(xfail 0). 보강 케이스 134건 추가(AUTH-25-95~228 + AUTH-05-05·06) 중 15건 상당의 테스트가 결함 때문에 strict xfail. 결함: QA-D-090(사유 없는 정정 4, 명세 충돌)·091(DDL 29 파생 교체 4)·092(include_cancelled 5)·093(수확 FIELD_WORKER 타인 기록, High)·094(@trace 누락)·095·096(설계 확인)·097(불안정 테스트, 정정·Closed). 이중 처리 0, 운영 public 불변, 고아 스키마 0.
FR-AUTH-05·25 Done 아님: BE `@trace` 없음(QA-D-094), xfail 케이스가 skip 으로 집계, FE(WO-502) 미완.

## ② 변경 파일 (수정 가능 경로 밖 0건)
`tests/backend/integration/xcut_audit/`(conftest, harness, targets, targets_extra, test_correction_endpoints, test_corrections_extra, test_no_delete, test_acceptance, test_derived_columns), `tests/qa/test_w5_calc_unit.py`, `tests/qa/w5_route_inventory.py`, `tests/qa/test_w2_gate.py`(QA-D-097 한 단언), `docs/traceability/test_cases.csv`(정정 10행·추가 135행, 스크립트 `results/QA-WO-501-case-corrections.py`·`-additions.py`), `docs/traceability/matrix.csv`·`TRACEABILITY_MATRIX.md`(trace_check 생성), `DEFECTS.md`, `results/QA-WO-501.md`, `reports/*`, WO-501 진행 로그.

## ③ 실행·최초 실행 결과
| 실행 | 결과 |
|---|---|
| 최초 `reports/junit-first-WO-501.xml`(xcut_audit+UT, `--runxfail`, 로그 first-run-WO-501.log) | 245건: 230 통과·**15 실패**(= 결함으로 고정한 xfail 15건)·0 skip |
| 최초 전체 단일 프로세스 `reports/junit-first-WO-501-full.xml`(로그 final-run-WO-501-be.log) | 7,436건: 7,420 통과·15 xfail·**1 실패**(QA-D-097, 무작위 id 가 "777" 포함) — 43분 16초 |
| 최종 `reports/junit-be-xcut-audit.xml`(xcut_audit+tests/qa) | 418 통과·15 xfail·0 실패 |
| ruff / mypy | 새 파일 0건 / 319 파일 0건 |
이전 기준(WO-429 7,150 통과) 대비 감소 0. `python -m app.db.sweep` 고아 0.

## ④ TC 통과표
FR-AUTH-25 BE 92: HAPPY 23·VALID 23·AUDIT 23·STATE 16·CLOSED(-21)·PERM(-87)·UT(-88, `tests/qa/test_w5_calc_unit.py`)·ACCEPT -91~-94 전부 통과. FR-AUTH-05 BE: -01·-04 통과. 보강: -95~-228·AUTH-05-05/06 중 xfail = -196·197·200·201(QA-D-090), -208·214(QA-D-093). 별첨 A 4묶음(테스트 ID 없음, 결함 QA-D-091)·include_cancelled 5(QA-D-092)는 strict xfail.

## ⑤ 설계 공백·가정
1. 카탈로그 외 라우트: 인벤토리 `reports/w5_route_inventory.json` — 정정류 67개 = 카탈로그 23 + 추가 점검 16 + 사유 없음 4 + 미점검 24(각각 사유는 `test_acceptance.NOT_SWEPT`; 사용량(자재)·승인·기준정보·동의 계열은 모듈 케이스가 증명, 후속 B-3 후보). 새 정정 라우트가 생기면 `test_every_correction_route…`가 실패한다.
2. 삭제 예외 표: ① `core/idempotency.py` DELETE 2곳 — ADR-0157(만료 정리·실패한 첫 호출의 처리 중 행) ② `DELETE /me/push-subscriptions/{id}` — ADR-0086 #3·ADR-0019(is_active=false). 그 밖 근거 없는 삭제 0.
3. UT -88 대상 함수: `cost.rules.summarize/is_included`·`profit.rules.realized_sales/confirmation_status`(취소 제외 합계의 순수 함수; 카탈로그에 함수명 없음).
4. 카탈로그 정정 10행(원문 QA-WO-501 부록 A): -01 역할 문장 오타·-04/07/10 PATCH 본문 예·-02/05/08/11/14/17 PATCH VALID(부분 수정).
5. ADR-0056 예외(손실추정액 첫 입력은 사유 없이)는 명세 안의 예외로 테스트 고정(-228).
6. 기준정보·메뉴는 전역이라 타 농가 단계 제외(QA-D-095). 월 마감은 순차라 -92 의 2027-11 은 직접 잠금.
7. PRD NFR-21 '손익확정'은 이 WO 범위 밖(WO-505).

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- backend: `@trace FR-AUTH-25`(core/cancel·audit·close_guard)·`@trace FR-AUTH-05`(notification DELETE 라우트)(QA-D-094).
- 수정 WO 요청: **B-1**(QA-D-091, ADR 불필요), **B-3**(QA-D-092·093 및 QA-D-090 결정 후 reason 필수화), 결정 요청 PPM: QA-D-090(권장 A: 명세 4행에 reason 필수)·095·096. 수정 후 WO-501 재호출로 xfail 표식 제거 확인.
- WO-502(FE)는 서버 계약 표 사용: 사유 필드 `reason`(작업일지 PATCH 는 `change_reason`), 오류 `VALIDATION_FAILED`+`field_errors`, 상태 `INVALID_STATE_TRANSITION`, 마감 `CLOSED_PERIOD`(메시지에 "재오픈").

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션(커밋 전: '구현 완료·Evidence 대기'). 매트릭스는 `trace_check --write` 1회 반영, `trace_render --check` 일치. `trace_check` 의 "Core 결함 1건"은 FR-AUTH-25 의 skip(xfail) 케이스 집계(의도).

## ⑧ 남은 일
결함 수정 WO·재호출, WO-502 FE, 미점검 24 라우트 보강(B-3), 정정 후 matrix 재계산.
