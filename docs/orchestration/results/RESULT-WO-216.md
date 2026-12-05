# RESULT-WO-216 — W2 백엔드 독립 검증(증분)

## ① 요약
**판정: 조건부 PASS.** 백엔드 전체를 처음부터 재실행해(재시도 없음) **2,858건 중 2,855 통과·3 실패·skip 0**, 실패 3건은 모두 `tests/qa` 하네스(W2 라우트용 해석기·허용 목록 미등록, 구현 RESULT 가 예고한 것)이고 이 WO 에서 해소했다. 앱 결함으로 분류된 실패 0건, 케이스 모순으로 분류된 실패 0건. W2 BE 42 FR 의 BE 케이스 **255건 전부 통과**(최초 253 + 무태그였던 2건을 qa 독립 테스트로 통과시킴). 구현자 자기 보고(WO-201~211 + 204b·204c·206b·207b)의 통과 주장은 모두 재현됐다.
독립 리뷰로 **결함 12건(QA-D-041~052: Medium 6, Low 2, Info 4)** 을 새로 기록했다. **프런트 W2 착수를 구조적으로 막는 결함은 없다**(3회 FAIL WO 없음). 단 QA-D-041(FIELD_WORKER 에게 단가·표준일당 값이 동기화 충돌 응답으로 노출)은 WO-223 착수 전, QA-D-044(resolve-conflict reason 필수 ≠ ADR-0148)는 WO-224 착수 전 수정을 권고한다. `tests/backend/db` 의 **TC-DB-06-IT 는 qa 가 가드를 강화한 결과 의도적으로 FAIL**(QA-D-043: WO-211 이 가드를 피해 등록한 DELETE 라우트를 정상 데코레이터로 복원하면 통과). 케이스 정정 **49행**·PD-17 화면 재지정 **27행**, 하네스 해석기 11개·허용 목록 6개 등록. public 불변·고아 스키마 0.

## ② 변경 파일 (수정 가능 경로 밖 0건)
- 테스트 하네스: `tests/qa/route_lint.py`, `tests/qa/test_permission_matrix.py`, `tests/qa/conftest.py`(수정), `tests/qa/test_w2_gate.py`(신규 21건), `tests/backend/db/test_db_schema_cases.py`(TC-DB-06 가드 **강화**)
- 추적성: `docs/traceability/test_cases.csv`(해당 76행만; 원문은 QA-WO-216 부록), `matrix.csv`(상태 열·Test_IDs 파생, `trace_check --write`), 생성 뷰 `docs/TRACEABILITY_MATRIX.md`·`…테스트케이스정의서_v1.0.md`
- 스크립트: `scripts/w2_fill_evidence.py`(신규), 정정 스크립트 `docs/orchestration/results/QA-WO-216-case-corrections.py`·`QA-WO-216-pd17-retarget.py`
- 기록: `docs/orchestration/DEFECTS.md`(QA-D-041~052 추가·기존 결함 상태 갱신), `results/QA-WO-216.md`·`RESULT-WO-216.md`·`w2_done_candidates.json`, `wo/WO-216.md` 진행 로그, `reports/`(gitignore)
- 구현자 자기 보고 JUnit 36개를 `reports/archive-selfreports/selfreport-w2-*.xml` 로 이동(삭제 아님, 총 74개). 판정에는 `reports/w216/`(최초 실행 `junit-be-first.xml` + qa 재실행 파일)만 쓴다.
- 앱 코드·DDL·명세·PRD·DECISIONS·`.claude`·`CLAUDE.md` 수정 0건, 커밋·푸시·설치 0건, 작업 트리를 되돌리는 git 명령 0건, 운영 `farm_db` `public` 접근 0건, `.env` 값 비기록.

## ③ 실행 명령과 최초 실행 결과
세부 표는 `results/QA-WO-216.md`. 요약:
| 명령 | 결과 |
|---|---|
| `python -m pytest tests/backend/unit tests/backend/integration tests/backend/db tests/qa -p no:cacheprovider --junitxml=reports/w216/junit-be-first.xml` | **2858건: 2855 passed / 3 failed / 0 skipped**, 1,383.9 s. 실패 3건 = `test_permission_matrix` 2(`crop_cycle_id` 해석기 없음)·`test_route_lint` 1(`/me/*` 6개 R3) |
| `python -m ruff check backend tests` | All checks passed |
| `python -m mypy backend/app`(루트) / `cd backend && python -m mypy app`(CI) | Success 168 files / **3 errors**(QA-D-045) |
| 하네스 갱신 후 `tests/qa` 매트릭스·린터 | 첫 실행 22/23(사진 취소 작성자 한정 — 하네스 한계) → 23/23 |
| 신규 `tests/qa/test_w2_gate.py` | 최종 20 passed·1 xfailed(QA-D-041). 첫 실행 1 실패는 내 테스트 오류(키 정규식 오탐) |
| `pytest tests/qa tests/backend/db`(최종) | 128건: 126 passed, 1 xfailed, **1 failed(TC-DB-06-IT, QA-D-043 의도적)** |
| `python -m app.db.sweep` | orphan 0 |
| `trace_check.py` → `--write` → `trace_render.py` → `--check` | 일치. Core 결함 4건 = QA-D-046(정의되지 않은 TC-ID 마커) |
- W2 FR 상태(`trace_check --write` 후): BE_Status=Done 42/42(`@trace` 자동 계산), FE_Status=Not Started, Test_Status=Not Written(FE 케이스 109건 미작성 — 의도), **Overall 은 전부 In Progress**. `w2_done_candidates.json`: **Done 후보 0건**(46건 제외, 사유는 JSON). FR-WORK-09·FR-EQUIP-03 은 W3, FR-MATERIAL-06·FR-EQUIP-04 는 POST-MVP.

## ④ TC 통과표 — W2 BE 42 FR (BE 케이스, 최초/최종)
| FR | BE 케이스 | 최초 실행 통과 | 최종 통과 |
|---|---|---|---|
| FR-CYCLE-01 | 4 | 4 | 4 |
| FR-CYCLE-02 | 5 | 5 | 5 |
| FR-CYCLE-03 | 7 | 7 | 7 |
| FR-CYCLE-04 | 4 | 4 | 4 |
| FR-CYCLE-05 | 6 | 6 | 6 |
| FR-CYCLE-06 | 3 | 3 | 3 |
| FR-CYCLE-07 | 7 | 7 | 7 |
| FR-CYCLE-08 | 6 | 6 | 6 |
| FR-EQUIP-01 | 5 | 5 | 5 |
| FR-EQUIP-02 | 5 | 5 | 5 |
| FR-EQUIP-05 | 4 | 4 | 4 |
| FR-EQUIP-06 | 4 | 3 | 4 |
| FR-EQUIP-07 | 6 | 6 | 6 |
| FR-LABOR-01 | 4 | 4 | 4 |
| FR-LABOR-02 | 5 | 5 | 5 |
| FR-LABOR-03 | 5 | 5 | 5 |
| FR-LABOR-04 | 6 | 6 | 6 |
| FR-LABOR-05 | 6 | 6 | 6 |
| FR-LABOR-06 | 11 | 11 | 11 |
| FR-LABOR-07 | 5 | 5 | 5 |
| FR-MATERIAL-01 | 4 | 4 | 4 |
| FR-MATERIAL-02 | 4 | 4 | 4 |
| FR-MATERIAL-03 | 6 | 6 | 6 |
| FR-MATERIAL-04 | 6 | 6 | 6 |
| FR-MATERIAL-05 | 5 | 5 | 5 |
| FR-MATERIAL-07 | 8 | 8 | 8 |
| FR-MATERIAL-08 | 11 | 11 | 11 |
| FR-PLAN-01 | 4 | 4 | 4 |
| FR-PLAN-02 | 11 | 11 | 11 |
| FR-PLAN-03 | 4 | 4 | 4 |
| FR-PLAN-04 | 6 | 6 | 6 |
| FR-PLAN-05 | 7 | 7 | 7 |
| FR-PLAN-06 | 7 | 7 | 7 |
| FR-WORK-01 | 5 | 5 | 5 |
| FR-WORK-02 | 5 | 5 | 5 |
| FR-WORK-03 | 4 | 4 | 4 |
| FR-WORK-04 | 6 | 5 | 6 |
| FR-WORK-05 | 3 | 3 | 3 |
| FR-WORK-06 | 13 | 13 | 13 |
| FR-WORK-07 | 10 | 10 | 10 |
| FR-WORK-08 | 4 | 4 | 4 |
| FR-WORK-10 | 14 | 14 | 14 |
| **합계(42 FR)** | **255** | **253** | **255** |

통과표 밖 보조: `TC-FR-WORK-04-09(IT)`·`TC-FR-EQUIP-06-06(IT)` 는 구현자가 태그하지 않아 최초 JUnit 에 없었다 → qa 독립 테스트(`test_w2_gate.py`, `@tc(...)` 로 TC-ID 를 이름에 포함)로 통과시켰다. `TC-FR-CYCLE-07-09`·`TC-FR-CYCLE-08-07` 은 W2 부분만 증명(나머지는 W3 같은 TC-ID, 아래 ⑤).

## ⑤ 설계 공백·불일치 (가정 포함) — 메인 세션이 PENDING_DECISIONS 에 올릴 것
1. **[결정 필요 · 보안] 푸시 구독 endpoint 허용 대상**(QA-D-042). 현재 https 이기만 하면 루프백·사설·링크로컬도 201. 권장: 알려진 웹 푸시 서비스 도메인 허용 목록(ADR) 또는 전송 시 DNS 해석 결과 검사. 운영 푸시 연동(Gate 5) 전 해결.
2. **[결정 필요] FIELD_WORKER 의 금액 입력**(QA-D-047). FW 가 보낸 단가·일당이 그대로 원가에 반영된다. 권장: FW 호출의 금액 필드는 무시하고 표준단가로 채우거나 거부, `worker_id`·타 담당 계획 연결 범위 정의.
3. **[결정 필요] 일지 취소 시 재고 복구 방식·사진**(QA-D-050·051). API 명세는 "ADJUSTMENT(+) 복원", 구현은 `USAGE_DEDUCTION` 행을 0 으로 제자리 갱신(원장 변조, 이력은 audit_log 에만). 취소된 일지의 사진은 계속 제공된다. 권장: 보정 행 방식 ADR, 사진 연쇄 여부 명시.
4. **resolve-conflict `reason`**(QA-D-044): ADR-0148·API 명세는 선택, 구현은 필수. 권장 = ADR 우선(구현 수정). 반대로 필수를 원하면 ADR-0148·명세를 먼저 정정.
5. **PD-17 보류**: SCREEN 3행(MATERIAL-07-06, LABOR-07-03, EQUIP-05-04 — 화면설계서에 FR 의 화면이 없음)과 OFFLINE 6행(PLAN-04-06, PLAN-06-08, WORK-05-05, WORK-06-15, WORK-07-12, WORK-08-05 — 모바일 입력 화면이 없는 FR 의 "오프라인 입력 보존" 골격). 설계서가 대안을 정하지 않아 보수적으로 보류. 권장: planner 가 해당 FR 의 화면을 지정하거나 OFFLINE 골격을 "PC 화면은 오프라인 큐 대상 아님(ADR-0065)"으로 정리.
6. **W3 이월**: `TC-FR-CYCLE-07-09`(profit-summary '목표 미설정')·`TC-FR-CYCLE-08-07`(수확·판매·손익의 같은 crop_cycle_id)는 W2 부분만 증명 가능 → FR-CYCLE-07·08 의 Done 은 WO-308/316 이 같은 TC-ID 로 증명한 뒤.
7. **푸시 구독 UI 부재**(QA-D-052): TC-FR-PLAN-06-11(E2E "알림 화면과 푸시 설정")은 SCR-NOTIF-M-02 보류(PD-10·36) 때문에 WO-227 에서 정지·보고. FR-PLAN-06 Done 불가 가능.
8. **성능**: `cost_log(source_table, source_id)` 인덱스 부재(QA-D-048) → DDL 28(ADR) 후보. 목록 API 무페이지(QA-D-049 Info).
9. **수용된 위험 재확인**: ADR-0174(순번으로 타 농가 존재 추측) — 결함 아님.
10. **BE 케이스 수**: 이 WO 가 센 W2 42 FR 의 BE 케이스는 255건(MASTER_PLAN 표기 257과 2건 차이 — 집계 범위 차이로 추정, 카탈로그 불변).

## ⑥ 공유 파일 변경 요청·다음 WO 메모
### backend 요청 (구현 수정 — qa 는 앱 코드를 고치지 않았다)
| # | 결함 | 요청 | 비고 |
|---|---|---|---|
| B1 | QA-D-041 | `work_log_sync` 응답에서 FIELD_WORKER 에게 `sync_conflict_data` 의 금액 키(`materials[..].unit_price_amount`·`labor[..].unit_rate_amount`·`equipment[..].unit_rate_amount`·비용 합계) 제거(키 접미 필드명을 숨김 목록과 비교) 또는 `_diff` 에서 FW 금액 비교 제외 | 통과하면 `test_field_worker_sync_conflict_does_not_reveal…` 의 `xfail` 마커를 제거(strict 라 반드시 알림) |
| B2 | QA-D-043 | `notification/router.py` 의 푸시 구독 해제 라우트를 `@router.delete("/me/push-subscriptions/{subscription_id}", status_code=204)` 데코레이터로 복원, 우회 주석 삭제 | TC-DB-06-IT 가 통과해야 함 |
| B3 | QA-D-044 | resolve-conflict `reason` 선택(자동 이력 문구), `test_wle_resolve.py` 의 06-11 단언을 정정된 케이스에 맞춤 | 정정된 TC-FR-WORK-06-11 기준 |
| B4 | QA-D-045 | `cd backend && mypy app` 3건(`webpush/__init__.py:120`, `material_stock/summary.py:69`, `safety.py:43`)의 불필요한 `# type: ignore` 제거, **루트·backend 양쪽에서** 확인 | CI 위치는 backend |
| B5 | QA-D-046 | 정의되지 않은 TC-ID 마커 4개를 카탈로그 Level 에 맞추거나 중복 마커 제거(단언 불변) | `trace_check` exit 0 |
| B6 | QA-D-048 | (메인 ADR/DDL 후) `cost_log(source_table, source_id)` 부분 인덱스 | W3 전 |
| B7 | WO-210 제안 | `core/errors` 에 `PHOTO_LIMIT`·`PC_PHOTO_LIMIT` 코드 등록은 **불필요**로 판단(API 명세는 409 만 정함, 현재 `CONFLICT`+`field_errors.code` 로 충분 — 프런트는 이 field code 로 분기). `core/files.has_owner_check` 공개는 테스트가 비공개 `_checks` 를 읽는 취약점이라 **권고(낮음)** | 공유 파일 변경은 메인 판단 |
- 결정이 나면 반영할 항목: QA-D-042(endpoint 허용 대상)·QA-D-047(FW 금액 입력)·QA-D-050/051(취소 연쇄·재고 복구) — planner 결정 → ADR → backend.
### frontend 요청·유의
- WO-223(모바일 작업일지): sync 응답의 `sync_conflict_data` 에 금액이 섞여 있을 수 있으므로 B1 전에는 충돌 화면에 그 값을 표시하지 말 것(표시해도 FW 응답에만 해당). 항목 `ERROR`+4xx 는 재시도 금지·SYNC_FAILED 표시(ADR-0085).
- WO-224(PC 정정): resolve-conflict 는 B3 전까지 `reason` 을 **항상 전송**(양쪽 호환). 정정 PATCH 는 `reason`(별칭 `change_reason`) 필수, 취소는 `{reason}` 필수. 사진 취소는 **일지 작성자 또는 사진 등록자만**(관리자도 타인 사진 취소 불가 — 버튼 비활성+사유).
- WO-225/226/228: GET `/work-logs/{id}/materials|labor|equipment` 는 MATERIAL·LABOR·EQUIPMENT_VIEW(FO·FM·AM)만(FW 403), POST·PATCH 응답은 FW 에서 금액이 빠진다. 0 정정은 취소 표시(`is_cancelled`). 응답 `warnings[]` 를 화면에 보여줄 것.
- WO-227: 구독 UI 보류(QA-D-052) — TC-FR-PLAN-06-11 요구 시 정지·보고. `GET /me/push-config` 는 공개키만(미설정이면 `null`).
- WO-221/222: PD-17 재지정 케이스(`results/QA-WO-216.md` 부록 B)를 대상 화면 기준으로 구현. 보류 9건은 화면 확정 전 구현 금지.
### 공유 파일 변경 요청(동결 영역)
없음(qa 는 `core/**`·`main.py` 를 건드리지 않았고 요청할 것도 없다. 위 B7 은 선택 사항).
### 프런트 W2 착수 전 걸림돌
1. **차단 결함 없음** — WO-221·222·225·226·228 은 즉시 착수 가능.
2. WO-223 은 B1(QA-D-041) 후 착수 권고, WO-224 는 B3(QA-D-044) 후(또는 사유 항상 전송으로 호환), WO-227 은 PD-10·36 한계 인지.
3. CI: B2(TC-DB-06 red)·B4(mypy)·B5(trace_check exit 1)가 정리돼야 GitHub Actions 가 초록이다 — 프런트 착수와는 독립이지만 W2 게이트(WO-229) 전 필요.
4. 보류 PD-17 9건·W3 이월 2건의 처리 방침(⑤-5·6).

## ⑦ Evidence
- 커밋은 웨이브 종료 시 메인 세션이 수행. 이 WO 시점 워크트리 기준 JUnit: `reports/w216/junit-be-first.xml`(최초), `junit-qa-harness-first.xml`/`-second.xml`, `junit-qa-w2gate-first~fifth.xml`, `junit-db06-strengthened.xml`, `junit-qa-db-final.xml`/`-final2.xml`. 내 테스트 오류로 실패한 TC 주장 1회(`qa-tc-first-qa-test-bug.xml`)는 판정 오염 방지를 위해 `junit*` 패턴 밖으로 옮겼다(삭제 아님).
- Evidence(커밋 해시) 기록은 W2 프런트가 끝난 뒤: `python scripts/w2_fill_evidence.py --make-candidates --junit <파일,…>` → 후보 JSON → `python scripts/w2_fill_evidence.py <commit_hash>`(Evidence 기록 후 `trace_check --write`·`trace_render`·`--check`). 지금은 Done 후보 0건.

## ⑧ 남은 일
- backend B1~B6, 결정 4건(⑤-1~3·4), PD-17 보류 9건, W3 이월 2건(FR-CYCLE-07·08 Done 조건).
- WO-229(W2 게이트): 프런트 109 케이스 + 실백엔드 E2E(드라이버에 W2 시드·REP3 시드 필요), QA-D-031·033·034·039 재검증, `w2_fill_evidence.py` 실행.
- qa 후속 확인: B1 수정 후 xfail 마커 제거 확인, B2 후 TC-DB-06 통과 확인, B3 후 TC-FR-WORK-06-11 단언 확인.
