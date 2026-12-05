# QA-WO-429 — W4 게이트: 독립 재실행·Extended 29 FR 감사·Core 회귀·사이드바·스모크 7 시나리오 (2026-12-04)

## 판정
**조건부 PASS — W5(통합·비기능·전수 감사) 시작 가능(조건 아래, 어느 것도 W5 착수를 막지 않음).** 독립 재실행에서 백엔드 최종 7,150건(전부 통과)·프런트 단위 1,033건·전체 Playwright(데스크톱+모바일) 3,020건 고유 케이스(실행 3,294회)·실백엔드 E2E 71건(21세션)이 모두 통과했고(실패 0), W4 스모크 7 시나리오(+보충 2건)가 통과했으며 이중 처리는 한 번도 발생하지 않았다. 정지 조건(W4 WO FAIL 3회·public 불변 위반·고아 스키마·스모크 이중 처리·Core 회귀 통과 수 감소)에는 해당하지 않는다.

**Extended 29 FR 중 27 FR 이 "전 계층 Done + 정의된 모든 케이스 통과"(커밋 Evidence 만 대기)** 이고 2 FR(FR-DISASTER-02·FR-STORE-03)은 **QA-D-088**(SCR-PROFIT-01 이 서버의 실제 `loss_factors` 객체를 읽지 못함) 때문에 보류한다 — 의도적으로 테스트 없는 케이스 2건을 추가했다.

조건(담당):
1. **frontend-developer**: QA-D-088 수정(`features/profit` 의 `parseLoss`·안내 문구, 객체 형태 모의 응답) 후 `TC-FR-DISASTER-02-08(E2E)`·`TC-FR-STORE-03-08(E2E)` 작성·통과 → 두 FR 이 Done 후보로 합류. W5 와 병행 가능.
2. **메인 세션**: 커밋 후 Evidence 기록 → 27 FR Done 전환(`results/w4_done_candidates.json`). 이 전에는 Overall 이 In Progress 다.
3. **메인 세션**: §10 설계 후속 목록을 PENDING_DECISIONS·ADR/명세 개정으로 옮긴다(막지 않음).
4. **권고(막지 않음)**: QA-D-083 완화로 재해·시장위험·폐기 요청 모바일 등록의 더블탭 FE 케이스 추가.

## 1. 최초 실행 — 단일 프로세스 `pytest tests/backend tests/qa` (재시도 없음)
| 실행 | 결과 | 비고 |
|---|---|---|
| **최초** `reports/junit-first-WO-429.xml`(로그 `reports/first-run-WO-429-be.log`) | **7,141건: 7,140 통과 · 1 실패 · 0 오류 · 0 skip**(69분 30초) | 이 실행은 전체 Playwright·실백엔드 E2E 일부와 **동시에** 돌았다(시간이 길어진 이유, 부하로 인한 실패는 없음). `--tb=short`, JUnit·로그에 접속 문자열·`JWT_SECRET` 0건(문자열 검색). 연결 소진·설정 오류 0 |
| 최종 `reports/junit-be-final-WO-429.xml`(로그 `reports/final-run-WO-429-be.log`) | **7,150건: 7,150 통과 · 0 실패 · 0 오류 · 0 skip**(41분 50초, 단독 실행) | 최초 실행 후 qa 정정 1건(아래) + 신규 `tests/qa/test_w4_smoke.py` 9건을 포함한 전체 재실행. 최초 결과를 대체하지 않는다 |
| `ruff check backend tests` / `mypy app` | 0건 / 319 파일 0건 | `reports/first-run-WO-429-ruff.log`·`-mypy.log` |

**최초 실행의 실패 1건**: `tests/qa/test_w4_gate.py::test_the_pending_list_is_membership_only_and_items_follow_each_sources_own_rights` 의 기대 `{"QUALITY_APPROVE","STORAGE_APPROVE"}` — WO-414(QA-D-082)가 응답 `type` 을 `STORAGE_DISPOSAL` 로 바꾼 뒤 남은 qa 소유 단언(WO 보충 1항이 예고한 건). 정정: 기대를 `STORAGE_DISPOSAL` 로 바꾸고 `STORAGE_APPROVE` 가 응답에 없음을 추가 단언(입력 별칭 3종 수용 단언은 그대로). 원문은 부록 A.

**WO-414 후 남은 3건의 판정**: ① 위 1건 = 정정 완료. ② `test_w2_gate` 의 `/files` FW 403 2건 — **단일 프로세스 최초·최종 모두 재현되지 않음**(통과). 원인은 가설(코드 읽기): 전역 파일 소유 확인 등록부를 `tests/backend/integration/files/conftest.py` 와 `work_log_photo/test_work_log_photo.py:432` 가 `clear_file_owner_checks()` 로 비운다. 폴더 부분 실행에서만 보이는 테스트 격리 위험(Info, DEFECTS 종결 블록에 기록; 권고: 해당 conftest 가 종료 시 등록부 복원).

### 구현 전 실패 JUnit(`reports/junit-first-WO-4xx.xml`) — 존재·실제 실패 확인
| WO | 파일 | 전체 | 실패+오류 |
|---|---|---|---|
| 421 | `junit-first-WO-421.xml`(+`-unit`) | 108 (+1) | 108 (+1) |
| 422 | `junit-first-WO-422.xml`(+`-unit`) | 140 (+2) | 140 (+2) |
| 423 | `junit-first-WO-423.xml`(+`-unit`) | 120 (+2) | 120 오류 (+2) |
| 424 | `junit-first-WO-424.xml`(+`-unit`) | 166 (+3) | 166 오류 (+3) |
| 425 | `junit-first-WO-425.xml`(+`-menu`·`-unit`) | 152 (+28 +2) | 152 오류 (+6 +2) |
| 426 | `junit-first-WO-426.xml` | 58 | 44 (나머지 14건은 기존 판매 화면이 우연히 만족하는 부정 케이스) |
| 427 | `junit-first-WO-427.xml`(+`-unit`) | 134 (+2) | 124 (+2) |
| 428 | `junit-first-WO-428.xml` | 284 | 19 (대상 5묶음 중 수정 대상 케이스만 실패) |
- **WO-426·428 은 단위 선실패 JUnit 이 없다**(WO-428 RESULT 는 E2E 선실패로 대체) — 정보, QA-D-089 에 수용 기록. 백엔드 WO-401~413 선실패는 QA-WO-416 §1 에 이미 기록(WO-412 없음·WO-414 는 N+1 건만).
- 단위 선실패 JUnit 은 421~425·427 에만 있고 실패 건수가 1~3건 규모(새 모듈 단위 파일 존재 여부로 실패); **WO-426 도 단위 선실패 JUnit 이 없다**(WO-428 과 함께 QA-D-089). 최종 단위 1,033건 통과로 대체 확인.

## 2. 프런트 독립 재실행
| 대상 | 결과 | JUnit·로그 |
|---|---|---|
| 단위 `npm test`(vitest) | 84 파일 · **1,033 통과**(WO-428 자기보고와 같음) | `reports/junit-first-WO-429-fe-unit.xml`(=`junit-fe-unit-WO-429.xml`), `first-run-WO-429-fe-unit.log` |
| `npm run typecheck` / `npm run build` | 오류 0 / 통과 | `first-run-WO-429-typecheck.log`·`-build.log` |
| 전체 Playwright(모의 API, 데스크톱 1280×800 + 모바일 390×844, 포트 5181, PW_WORKERS=3, 4묶음, axe 포함) | **3,294회 실행 통과 · 1 skip(기존 `login_smoke` 모바일 전용) · 0 실패** — A 1,148 · B 714 · C 736 · D 695(+1 skip) | `reports/junit-first-WO-429-fe-e2e-{A,B,C,D}.xml`(=`junit-fe-e2e-WO-429-{A..D}.xml`), 로그 `first-run-WO-429-fe-e2e-*.log` |

**실행 횟수 설명**: `npx playwright test --list` 가 전체 **3,020개**(1,510 케이스 × 2 프로젝트)를 센다. 묶음 인자는 경로 정규식 필터라 `account`·`cost`·`sales`·`master` 등이 `farm_business/account_*`·`sales_lot/`·… 까지 맞춰 일부가 두 묶음에서 중복 실행됐다(274회 중복). 4개 JUnit 의 고유(클래스·이름) 합은 1,510 × 2 = 3,020 으로 **전체 목록을 빠짐없이 덮는다**. WO-428 자기보고(A 1,148·B 498·C 736·D 695 = 3,077회)와 비교하면 B 만 다르다(498 vs 714) — B 의 `account` 인자가 `farm_business/account_*` 까지 맞춘 겹침으로 추정(미확인, 통과 수는 감소가 아니라 증가).
**부하 기록**: 전체 Playwright 는 백엔드 최초 실행과 같은 시간대에 돌았다(워커 3). 실패·재시도 0, WO-428 이 기록한 "알림 모바일 오프라인 `TC-FR-PLAN-06-08` 선실패 1회(원인 불명)"는 재현되지 않았다(이번 실행 통과).

## 3. 실백엔드 E2E(실제 uvicorn + 임시 스키마 `test_<hex>`, 스펙 파일별 분리: 로그인 IP 제한 429 회피)
드라이버는 저장소 밖 스크래치(`q429/*.py` — 각 W4 WO 의 드라이버 복사본에서 JUnit 경로·산출 폴더만 `WO-429` 로 바꿈, 스텁 LLM, 사용자·비밀번호는 프로세스 환경변수 `E2E_USERS_JSON` 으로만 전달). 각 세션 뒤 스키마 삭제. JUnit `reports/junit-fe-real-WO-429-<스펙>.xml`, 로그 `reports/first-run-WO-429-real-*.log`, 상태표 `first-run-WO-429-real.status`.
| 스펙(WO) | 결과 | 확인한 내용(요점) |
|---|---|---|
| growth_manager·growth_worker(421) | 3 + 2 통과 | 단계 정정(422→저장)·취소·요약, 마감 월 비활성+재오픈 링크, 직접 호출 409 CLOSED_PERIOD, 상담역 조회만, FW 입력 |
| pest_worker·pest_review(422) | 2 + 3 통과 | 병해충 등록·사진·AI 조언(스텁) 표시 규칙·피드백, 요청자≠검토자 |
| disaster(423) | 4 통과 | 재해 등록·증빙·금액은 대표·관리자만 |
| quality·quality_guard(424) | 4 + 4 통과 | 검사·등급 변경·승인, 요청자 본인 비활성, 마감 월 승인 안내 |
| storage_disposal·storage_lots(425) | 6 + 5 통과 | 로트·입출고·폐기 요청·승인(요청당 키 1개), 본인 승인 403 |
| sales_lot_owner·sales_lot_roles(426) | 1 + 2 통과 | 로트 배분 판매·취소 재고 복원, 역할별 차단 |
| alert_mobile·datasource·market_risk(427) | 2 + 3 + 3 통과 | 시장위험 HIGH 알림 열기, 출처 배지, 마감 월 안내 |
| menu(WO-322 메뉴 실백엔드, **WO-428 이 미실행**) | **8 통과** | **FW 기대값 8 포함**: FO 25·FM 21·FW 8·SA 6 = `W1_SNAPSHOT` = 규칙값 |
| smoke_w3(S1~S4)·smoke_roles(S5)·smoke_profit | 4 + 6 + 4 통과 | Core 스모크 5 시나리오 재확인(§7) |
| sales(WO-426 이 건드린 W3 판매 화면) | 2 통과 | 마감 월 안내 포함 |
| home_mobile·notification(WO-428 이 건드린 W2 화면) | 1 + 2 통과 | 모바일 홈·알림 |
합계 **71건 통과·0 실패**. **재실행 이력**: growth 2세션은 처음 실행에서 통과(3·2건)했으나 W4 드라이버(WO-421 복사본)가 JUnit 파일을 쓰지 않아(CLI `--reporter` 가 설정을 덮음, WO-422 §⑤-9 와 같은 원인) JUnit 만 얻으려고 환경변수 `PLAYWRIGHT_JUNIT_OUTPUT_FILE` 을 추가해 다시 실행했다 — 결과 동일(3·2 통과). 그 밖의 세션은 1회.

## 4. W4 스모크 7 시나리오 (`tests/qa/test_w4_smoke.py`, 백엔드 API 수준·실제 앱·임시 스키마; 최종 JUnit 에 포함, 별도 `reports/junit-qa-WO-429-smoke.xml` 9건 통과)
각 시나리오는 요청 값에서 숫자를 손으로 재계산하고, FW 금액 비노출·마감 월 409+재오픈 안내·같은 키 재생·새 키 재시도를 해당되는 곳마다 확인한다. (브라우저 쪽 같은 흐름은 §3 의 실백엔드 스펙이 증명.)
| # | 시나리오 | 결과 | 확인한 내용(요점) |
|---|---|---|---|
| S1 | 병해충 기록 → AI 조언(스텁 200 / 실패 503) → 검토 | 통과 | FW 등록 201, 응답에 신뢰도 A/B/C·면책 문구, 새 답은 REVIEWED 아님, FW 의 검토 403, 출처 없는 REVIEWED 400/422, 공식 출처 입력 시 REVIEWED(DB 확인), 모델 없음 503 이고 `ai_response_log` 0행, 마감 월 병해충 등록 409 |
| S2 | 재해 기록(증빙 2장) → 손익 `loss_factors` | 통과 | 기록 없으면 `[]`, 있으면 객체(`disaster_estimated_loss_amount` 750,000, 추정 표시 true), **순이익 불변**, FW 는 금액 없이 등록 201·금액 전송 403·읽기 응답 금액 키 0·손익 403, 마감 월 취소 409 |
| S3 | 생육조사 → growth-summary | 통과 | 두 조사의 초장 18·24 가 요약에 반영, FW 응답 금액 키 0, 취소 후 목록 1건, 마감 월 409 |
| S4 | 품질검사 → 등급 변경 요청 → 승인(요청자≠승인자) → 기존 판매 불변 | 통과 | PENDING 목록에 요청, 요청자 본인 승인 403, 승인 `affects_existing_sales:false`, 기존 판매 단가·금액 불변, 같은 키 재생 200·**새 키 409**, 승인 감사 1건, 마감 월 승인 409 |
| S5 | 로트 → 입고·감모 → 폐기 요청 → 승인 → 잔량 | 통과 | 입고 +100·감모 −300 → 잔량 800(API=사건 합), 초과 감모 409/422, 출고는 판매로만(txn_type 400), FW 요청은 잔량 불변·승인 대기 목록에 표시, 요청자 본인 403, 승인 후 700, 같은 키 재생 200·**새 키 409**, 대기 650 승인 후 잔량 50 에서 다른 대기 100 은 **409 이고 잔량 음수 없음**, 마감 월 반려 409 |
| S6 | 로트 배분 판매(FIFO 제안·409/422) → 취소 후 재고 복원 | 통과 | 제안은 오래된 로트 600 → 다음 100(재고 불변), 합계 불일치 422·잔량 초과 409·배분 없는 로트 작형 422(행 0), 같은 키 재생 같은 판매·**새 키 409**(행 1), 재고 (0,300), FW 배분 조회 403, 취소 후 (600,400) **한 번만** 복원·재취소 409, 마감 월 배분 판매 409 |
| S7 | 외부 출처 → 시장위험 HIGH(알림 수신자 SM·FM·FO) → 알림 열기 | 통과 | FW 조회·등록 403, HIGH 상승 시 수신자 집합 = {SM,FM,FO}(FW·AM 없음), 알림 1건·열기 200, 같은 HIGH 재요청은 알림 증가 0(총 3건), 사용 금지 출처 거부, 마감 월 등록 409 |
| S8 | (보충) WO-424 가정 8 | 통과 | QUALITY_VIEW 보유 역할은 모두 CODE_MASTER_VIEW 보유(시드) → "코드 조회 권한 없는 조회 전용 역할"이 시드에 없어 등급명 대체 표시는 현 시드에서 도달하지 않음, 각 역할 `/code-details` 200 |
| S9 | (보충) 사이드바 | 통과 | §6 |
**이중 처리 0**: 같은 키 재생(등급 승인·폐기 승인·배분 판매)과 새 키 재시도(등급 승인·폐기 승인·배분 판매·판매 재취소·잔량 부족 폐기 승인)는 모두 행/상태 1회로 끝난다. **내 테스트 작성 오류 5건(최초 실행의 실패, 제품 결함 아님)**: S1 확인일이 미래(오늘이 2026-12-04 라 `2027-05-01` 거부), S3 응답 키 이름(`observation_id`), S5 출고(OUTBOUND)를 사건 API 로 만들려 함(서버가 판매 전용이라 400), S8 역할 테이블 이름, S9 정규식의 백스페이스 문자 — 모두 테스트 쪽을 고쳤고 제품은 명세대로 동작했다.

## 5. trace_check · 매트릭스(qa 만 갱신, 상태 열)
- 낡은 중간 JUnit 정리: `reports/archive-selfreports/` 로 이동(원본 보존) — `junit-be-final-WO-416.xml`(최종 5 실패, 이후 수정됨)·`junit-WO-414.xml`(3 실패, 이후 수정됨)·`junit-fe-WO-421-unit-full.xml`·`junit-fe-WO-423-run2-5login-flakes.xml`·`junit-fe-WO-423-unit-full.xml`·`junit-fe-WO-424-unit-full.xml`·`junit-fe-WO-425-run1.xml`·`junit-fe-WO-427-rerun1.xml`·`junit-fe-WO-427-run1.xml`·`junit-fe-unit-WO-427-full.xml`. test-first 증거(`junit-first-*`)는 이동하지 않고 §1 표에 경로·수치를 보존했다.
- **자기 과실(기록)**: 작업 중 `npx playwright test --list`(전체 목록 세기)가 기본 JUnit 경로 `reports/junit-fe-e2e.xml` 을 3,020건 전부 skip 으로 덮어썼다. 그 파일은 git 추적 밖(`reports/` 무시)이라 저장소 데이터 손실은 없고, 같은 기능의 새 JUnit(`junit-fe-e2e-WO-429-*`)이 전체를 덮는다. 덮인 파일은 `archive-selfreports/junit-fe-e2e-OVERWRITTEN-by-playwright-list-WO-429.xml` 로 옮겼다(이것이 `trace_check` 에 126건 결함 "skip 은 통과로 인정하지 않음"을 일으켰고 이동 뒤 해소). 교훈: 목록 확인은 `PW_JUNIT_FILE` 을 지정해서 한다(§10-22).
- `python scripts/trace_check.py`: **결함 0**. `--write`: `matrix.csv` **32행** 변경 — `BE_Status`·`FE_Status`·`Test_Status`·`Overall`·`Test_IDs` 열만(구조 열 변경 0): ① Core `FR-MASTER-08`·`FR-AUTH-04`·`FR-AUTH-12` Blocked → Done(수정·재실행 뒤 복구) ② Extended 29 FR FE `Not Started` → `Done`(프런트 `@trace` 반영), 27 FR Test `Passing`, FR-DISASTER-02·FR-STORE-03 Test `Not Written`(케이스 2건 추가), FR-QUAL-05·06 BE `Done`(QA-D-087 해소 — `@trace` 반영 확인). `Test_IDs` 열은 추가 케이스 반영.
- `python scripts/trace_render.py` 로 뷰 재생성 후 `--check` **일치**. `test_cases.csv`: 1,620 → **1,622**(2행 추가), 20행 정정(OFFLINE), CRLF·BOM 유지, `gen_test_cases --force` 미사용.
- 현재 matrix: Core 128 FR 중 **126 Done**(+AUTH-05·AUTH-25 는 W5 WO-501·502), Extended 29 FR 전부 In Progress(27 = 커밋 Evidence 만 대기, 2 = QA-D-088).

## 6. Extended 29 FR 감사표 (스크립트 `results/QA-WO-429-audit.py`, 읽기 전용, trace_check 와 같은 집계)
케이스는 BE·DB·FE 전 계층. **최초 실행**은 `junit-first-WO-429*`(BE)·`junit-first-WO-429-fe-*`(FE), **최종**은 `junit-be-final-WO-429`·`junit-fe-e2e-WO-429-*`·`junit-fe-unit-WO-429`.
| FR | BE·DB 케이스 | FE 케이스 | 최초 실행 통과 | 최종 통과 |
|---|---|---|---|---|
| FR-GROW-01 | 11 | 4 | 15/15 | 15/15 |
| FR-GROW-02 | 4 | 3 | 7/7 | 7/7 |
| FR-GROW-03 | 5 | 3 | 8/8 | 8/8 |
| FR-GROW-04 | 5 | 3 | 8/8 | 8/8 |
| FR-PEST-01 | 11 | 4 | 15/15 | 15/15 |
| FR-PEST-02 | 7 | 3 | 10/10 | 10/10 |
| FR-PEST-03 | 7 | 3 | 10/10 | 10/10 |
| FR-PEST-04 | 6 | 3 | 9/9 | 9/9 |
| FR-DISASTER-01 | 16 | 4 | 20/20 | 20/20 |
| FR-DISASTER-02 | 4 | 4 | 7/8 | 7/8 |
| FR-DISASTER-04 | 6 | 3 | 9/9 | 9/9 |
| FR-DISASTER-05 | 6 | 3 | 9/9 | 9/9 |
| FR-QUAL-01 | 8 | 2 | 10/10 | 10/10 |
| FR-QUAL-02 | 4 | 2 | 6/6 | 6/6 |
| FR-QUAL-03 | 5 | 2 | 7/7 | 7/7 |
| FR-QUAL-04 | 16 | 2 | 18/18 | 18/18 |
| FR-QUAL-05 | 6 | 2 | 8/8 | 8/8 |
| FR-QUAL-06 | 7 | 2 | 9/9 | 9/9 |
| FR-STORE-01 | 8 | 3 | 11/11 | 11/11 |
| FR-STORE-02 | 11 | 3 | 14/14 | 14/14 |
| FR-STORE-03 | 4 | 4 | 7/8 | 7/8 |
| FR-STORE-04 | 17 | 3 | 20/20 | 20/20 |
| FR-SALE-03 | 11 | 2 | 13/13 | 13/13 |
| FR-SALE-08 | 5 | 2 | 7/7 | 7/7 |
| FR-DATASRC-01 | 10 | 3 | 13/13 | 13/13 |
| FR-DATASRC-02 | 3 | 4 | 7/7 | 7/7 |
| FR-RISK-01 | 20 | 3 | 23/23 | 23/23 |
| FR-RISK-02 | 8 | 3 | 11/11 | 11/11 |
| FR-RISK-04 | 10 | 3 | 13/13 | 13/13 |
| **합계** | 241 | 85 | 324/326 | 324/326 |

| 구분 | FR 수 | 목록 | 비고 |
|---|---|---|---|
| **Done 후보 — 모든 케이스 통과·BE·FE·DB Done, 커밋 Evidence 만 없음** | **27** | GROW-01~04, PEST-01~04, DISASTER-01·04·05, QUAL-01~06, STORE-01·02·04, SALE-03·08, DATASRC-01·02, RISK-01·02·04 | `results/w4_done_candidates.json`. 메인 세션이 커밋 후 Evidence 와 함께 Done 으로 전환 |
| **보류 — 케이스 정의가 비어 있어 추가, FE 구현 대기** | **2** | FR-DISASTER-02, FR-STORE-03 | QA-D-088. `TC-FR-DISASTER-02-08(E2E)`·`TC-FR-STORE-03-08(E2E)` 가 통과해야 후보가 된다(7/8) |
각 FR 의 BE·FE·DB·Test 열은 matrix.csv 에서 확인(`FR-SALE-08` DB 는 N/A). 참고: W4 모의 E2E 의 FE 케이스가 대부분 "화면 흐름"이라 **같은 TC-ID 를 쓰는 실백엔드 증거는 §3(보조 증거, TC-ID 미주장)** 로 따로 둔다.

## 7. Core 회귀·사이드바
| 항목 | W3 게이트 시점(QA-WO-329) | 이번(W4 게이트) | 감소 |
|---|---|---|---|
| 백엔드 단일 프로세스 | 4,990 통과 | **7,150 통과**(최초 7,140 + 정정 1 + 신규 9) | 0 |
| 프런트 단위 | 721 | **1,033** | 0 |
| 전체 Playwright | 2,121 통과·1 skip | **3,020 고유**(3,294회 실행) 통과·1 skip | 0 |
| 실백엔드 E2E | 55(W3 전체 스펙) | 이번에는 W4 전 스펙 + W4 가 건드린 Core 스펙만 실행: **71**(menu 8·smoke 4+6+4·sales 2·home 1·notification 2 포함). **harvest·cost·settlement·close_period·labor·material·equipment·work_log_* 등 나머지 Core 실백엔드 스펙은 재실행하지 않음**(W4 가 건드리지 않은 화면, 전체 모의 E2E·백엔드 7,150건으로 회귀 확인) | 비교 불가(부분 재실행), 실패 0 |
- **Core 스모크 5 시나리오 재실행**: `smoke_w3.real.ts` S1~S4 4/4, `smoke_roles.real.ts` S5 6/6, 참고 `smoke_profit.real.ts` 4/4 통과. 시나리오 ②(판매→정산→입금→손익)의 **Extended 변형**(로트 배분 판매 + `loss_factors`)은 §4 S6·S2 와 `test_w4_gate.py` 의 end-to-end 흐름(수확→품질→로트→배분 판매→확정→정산→입금→손익)이 API 수준에서, `sales_lot_owner.real.ts` 가 브라우저 수준에서 증명한다. 이중 처리 0.
- **Core 126 FR 유지**: matrix Core Done 126.
- **사이드바 최종 스냅샷 대조(실백엔드 기준)**: `menu_real.real.ts` 8/8(FARM_OWNER 25·SYS_ADMIN 6·FARM_MANAGER 21·FIELD_WORKER 8 — 실제 브라우저, 실서버 `/auth/me`) = `W1_SNAPSHOT`. 브라우저로 로그인하지 않는 SM·AM·CO 는 **DDL 18+23 시드에서 규칙을 독립 재계산**(`test_w4_smoke.py` s9 — 프런트 미러가 아닌 시드 기준, 미러와 7역할 모두 일치 확인): **SALES_MANAGER 8 · ACCOUNT_MANAGER 10 · CONSULTANT 9**. (WO-428 이 FW 의 SCR-PEST·SCR-GROW 를 숨기는 규칙 FIELD_WORKER_ONLY_HIDDEN 을 반영한 값.)
- 접근성(axe): 전체 Playwright 3,294회 안에 포함 — 심각 위반 0(별도 axe 실패 없음). 모바일 뷰포트 케이스(390×844 프로젝트) 전부 통과.

## 8. 미배정 UI 점검·AI/외부데이터 상시 표시 사전 점검
### 8-1. SCR-PROFIT-01 `loss_factors` (WO 4항) — **결함 QA-D-088(Medium)**
어느 W4 FE WO 도 SCR-PROFIT-01 의 손실 요인 표시를 명시하지 않았고(FR-STORE-03·DISASTER-02 FE 케이스는 SCR-STORE/DISASTER 만 가리킴 = 정상), W3 에서 만든 표시는 서버의 실제 형태와 다르다. 서버(WO-407)는 `loss_factors` 를 **객체**(`storage_loss_qty`·`storage_loss_amount`·`unit_cost_per_kg`·`disaster_estimated_loss_amount`·`disaster_is_estimate`)로 보내는데(S2 가 확인) 화면의 `parseLoss` 는 객체를 `Object.entries` 로 풀어 **영문 키를 그대로 이름으로** 쓴다. 같은 5개 키를 `parseLoss` 에 넣으면 `storage_loss_qty → 50`(원이 붙어 표시), `disaster_is_estimate → 값 없음` 이 된다. 모의 테스트는 서버가 보내지 않는 목록 형태만 써서 전부 통과한다 → **모의 서버와 실서버의 형태 불일치**가 만든 결함. 상세·담당은 DEFECTS QA-D-088, 케이스 2건 추가(§9).
### 8-2. AI 면책·신뢰도 상시 표시 사전 점검 (NFR-PEST-01 — 최종 판정은 W5 WO-505)
- 모든 AI 응답 표면이 **단일 컴포넌트 `AiAdviceCard`**: SCR-PEST-M-01(`PestQuickPage`)·SCR-PEST-01 상세(`PestPage`)·SCR-PEST-02(`PestReviewPage`). 카드는 고정 순서(참고용 배너 → 신뢰도 배지 A/B/C → 검토 상태 배지 → 면책 문구 → 본문)로 항상 먼저 표시하고, 신뢰도·면책이 응답에 없으면 고정 대체 문구(`신뢰도 확인 불가`·`DISCLAIMER_FALLBACK`)로 채워 **빠뜨리지 않는다**. 미검토 농약·비료 수치는 `미검토` 표시.
- 백엔드: 응답 본문에 `confidence_level`·면책 표기(S1, `test_w4_gate`), AI 요청 본문 6항목 이내·소켓 가드(WO-416 재확인, 최종 실행 통과). 실백엔드 `pest_worker.real.ts`/`pest_review.real.ts` 가 배너·신뢰도·면책·`mark` 미검토 표시를 브라우저에서 확인.
- **한계**: `TC-NFR-PEST-01-01(E2E)`(릴리스 게이트)는 이 ID 를 쓰는 테스트가 아직 없다(`pest_ai.spec.ts`·위 실백엔드 스펙은 FR 케이스 ID 로 증명). W5 WO-505 가 전수 표면 테스트에 NFR ID 를 붙인다.
### 8-3. 외부데이터 출처 배지 상시 표시 사전 점검 (NFR-DATASRC-01)
- 공통 컴포넌트 `SourceBadge`(출처명·라이선스·검토 상태 텍스트, 접힘·숨김 없음, 출처 없는 옛 데이터는 `출처 미연결`)가 SCR-MASTER-04(목록 모든 행·상세)·SCR-RISK-01(목록 행·상세·등록 폼·정정 폼)·SCR-RISK-M-01(알림 상세)에 쓰인다. 전용 테스트 `market_risk/badge_always.spec.ts`(4건: 눈에 보임·`details`/`hidden`/`aria-hidden` 밖) 통과, 실백엔드 `datasource.real.ts`·`market_risk.real.ts` 통과.
- MVP 시세는 수기 입력만: 자동 동기화 경로 없음(BE 시장위험은 출처 id 필수·`price_source` 필수, `PROHIBITED` 출처 거부 — S7). 자동 연동 단축 경로 발견 0.
- **한계**: `TC-NFR-DATASRC-01-01(E2E)` 는 위와 같은 이유로 W5 에서 ID 연결.

## 9. 케이스 정리
- **구 제안 ID(`NEW-*`) 잔존 점검(QA-D-074 방식)**: `tests/`·`frontend/src`·`backend/app` 에서 `NEW-` 로 시작하는 케이스 이름 0건(W3 의 낡은 docstring 2건 — `test_auth_me_business_type.py`·`test_settlement_list.py` — 과 무관한 `NEW-VAR` 변수명만 남음). WO-425·427 이 제안한 `NEW-STORE-*`·`NEW-RISK-*`·`NEW-DATASRC-*`·`NEW-NFR-DATASRC-*` 9건은 **구현이 이미 기존 정식 TC-ID(STORE-04-15·16·17, STORE-02-10·11, QUAL-04-14·15, RISK-01-13·02-10·04-09, DATASRC-02-05·07 …)의 테스트에 흡수**했다(테스트 이름에 `NEW-*` 없음) — 별도 카탈로그 행을 추가하면 이름 없는 케이스가 되어 FR 이 Done 에서 내려가므로 추가하지 않았다. 단 `badge_always.spec.ts` 는 케이스 ID 없이 NFR 전용 증명이므로 W5(§8-3)에서 NFR ID 와 연결한다.
- **OFFLINE 골격 '해당 없음' 근거(WO-421~427 RESULT)의 타당성 → 타당. 20행 재정의**(`results/QA-WO-429-case-corrections.py`, 원문은 부록 A): 카탈로그의 "복구 후 전송"은 작업일지 outbox(ADR-0018·0085·0095, NFR-WORK-02)의 문구인데 **ADR-0065 결정 2 가 생육·병해충·재해·폐기 요청·시장위험 등을 온라인 전용**(저장 비활성+"연결 후 저장하세요", 입력 화면에 유지, 큐 없음)으로 못박았고 BE 는 `POST /work-logs/sync` 가 Extended 유형을 거부한다(`test_w4_gate`). 새 Expected: 저장 차단+안내, 입력(사진 포함) 보존, 큐·동기화 요청 없음, 복구 후 사용자가 다시 저장하면 1건만(응답 유실에도 중복 없음). 약화가 아니다 — 원문은 ADR 이 제외한 기능을 요구했고, 의도(입력 유실 없음·중복 없음)는 유지했다. 구현 테스트(같은 TC-ID)가 이미 이 단언들을 하고 통과한다.
- **케이스 추가 2행**(`results/QA-WO-429-case-additions.py`): `TC-FR-DISASTER-02-08(E2E)`·`TC-FR-STORE-03-08(E2E)`(QA-D-088 — 손익 화면 `loss_factors` 표시 기준). 테스트 없음으로 두어 FR 이 Done 에서 보류된다(ADR-0155).
- **PD-17 FE 재지정 마무리**: WO-416 이 보류한 7행(`GROW-04-04`·`PEST-04-06`·`DISASTER-04-06`·`DISASTER-05-06`·`QUAL-05-06`·`QUAL-06-06`·`DATASRC-02-03`)은 구현이 같은 TC-ID 로 해당 화면에서 흐름을 증명하고 통과해(§6 표) **현 대상 화면 유지로 확정**했다(화면 설계서가 FR 을 직접 표기하지 않는 케이스는 구현 증거로 충분, 카탈로그 변경 없음). FR-PEST-04 는 별도 화면이 없고 Core 코드 엔드포인트를 재사용한다는 WO-422 §⑤-3 해석을 수용한다.
- **코드 조회 권한 없는 조회 전용 역할의 등급명 표시(WO-424 가정 8)**: 시드에 그런 역할이 없다(QUALITY_VIEW 보유 4역할 모두 CODE_MASTER_VIEW 보유, S8) → 현 시드에서 도달 불가, 실패 시 코드값 대체 표시는 모의에서만 확인된 방어 동작으로 수용.
- **승인 시 잔량 부족·마감 월 409(WO-425 가정 8)의 실백엔드 확인**: **서버 쪽은 확인**(S5: 대기 650 승인 뒤 다른 대기 100 승인은 409·잔량 50 유지, 마감 월 반려 409+재오픈 안내, 백엔드 `field_errors[insufficient_stock]` 계약). **브라우저 쪽 표시**는 모의 서버로만 확인 — 실백엔드 스펙(`storage_disposal.real.ts`)은 입고 한도 409·재승인 409·본인 403 까지 확인하고 잔량 부족 승인 409 는 포함하지 않는다(W5 선택 항목).
- **WO-424·427 의 문구 정렬 제안**(`DATASRC-02-07` Expected '선택 목록에서 제외' → '선택 불가(비활성+사유)'): 구현(별도 비활성 그룹+안내)이 케이스 의도(사용 금지 출처는 선택 불가)를 충족하고 통과 중이므로 카탈로그는 변경하지 않았다(문구 차이만, 설계 후속 §10-12).

## 10. 설계 후속 목록(취합 — 메인 세션이 PENDING_DECISIONS·ADR/명세 개정으로; QA-WO-416 §11 과 중복 제외)
1. **QA-D-088 + API 명세 `loss_factors` 형태**: 명세(Core v1.26 §13 예·Extended)의 응답 형태를 구현의 객체 5키로 확정하거나 목록 형태로 구현을 바꾼다. 어느 쪽이든 단위(수량 kg / 금액 원)·`disaster_is_estimate` 의미를 명세에 쓴다.
2. **SALES_MANAGER 의 `STORAGE_VIEW` 부재**(WO-426 ⑤-1): 로트 목록 403 → 제안 조회로 우회(재고 0 로트만 있는 작형은 "로트 없음"으로 보임). 권한 부여 또는 판매 쪽 로트 조회 제공 결정(ADR).
3. **품질등급 선택(`quality_grade_detail_id`)을 판매 입력에 두는지**(WO-426): 이번 범위 밖으로 미구현.
4. **FW 본인 기록 정정 모바일 화면**(WO-421 ⑤-2): 명세에 없음(SCR-GROW-01 "FW 접근 없음" vs 모바일 정정) — 명세 개정 또는 폐기 결정. 다른 Extended 모듈(병해충·재해·폐기)도 같은 질문.
5. **QA-D-083 + 서버 멱등**: 확장 POST(생육·병해충·재해·로트·사건·이동·폐기·시장위험·출처 등록)에 `Idempotency-Key` 를 적용할지. FE 는 진행 중 비활성+"저장본 탐색 후 재전송"으로 완화(WO-423·425·427). 결정 전 FE 더블탭 케이스 추가 권고.
6. **`inspection_org`·`certificate_no`**(WO-424 ⑤-1): DDL 열+ADR 또는 명세 삭제. 현재 400 거부·입력칸 없음.
7. **승인 대기 응답의 항목 상세**(WO-425 ⑤-2): STORAGE_DISPOSAL 항목에 로트 id·수량·사유·사진이 없어 화면이 title 파싱+보충 조회 — API 확장.
8. **사진 `description` 필수**(WO-421·422·425·423): 서버는 필수, 화면 명세엔 없음 → 명세에 필드를 넣거나 서버를 선택으로. 표시 열은 DDL 29 초안 반영 뒤.
9. **SCR-STORE-M-01 증빙 1장 vs 1~5장**(WO-425 ⑤-1): 명세 정정(API·ADR-0106 은 1~5장). **사유 필수 범위**(⑤-5)·**입고 가능 수량 읽기 API 없음**(⑤-4)·**단위 코드 마스터**(⑤-6)·**`GET /storage-lots/<built-in function id>` 없음**(⑤-10)도 명세·API 후속.
10. **등급 변경 요청 취소 API**(WO-424 ⑤-4)·**반려 사유 열**(⑤-7, QA-WO-416 §11-6 ① 과 연결)·**대기 중 측정값 정정 허용 여부**(⑤-3, 명세 409 vs 서버 허용).
11. **시장위험 명세 정렬**(WO-427): FARM_MANAGER 입력 권한(명세 입력 vs 시드 `MARKET_RISK_CREATE` 에 FM 없음, ⑤-2) — 시드 또는 명세 정정; `price_source` 필수 여부(⑤-3)·위험등급 제안 기준 수치 부재(HG-16, ⑤-6)·내부원가 기준 선택 파라미터 없음(⑤-7)·응답 `source` 4키(⑤-16)·준비 계정 사전 비활성 정책(⑤-11).
12. **케이스 문구 정렬**: `DATASRC-02-07`("선택 목록에서 제외" vs 비활성 그룹), SCR-RISK-01 의 검토 상태 라벨('제한 사용/사용 가능' — 명세 §0.7 로 정렬 완료, W1 문구와 다름).
13. **API 명세 Extended 개정 추가분**(WO-416 §11-5 에 더해): 금액 직렬화 형식 혼재(`disaster-loss` 합계는 문자열, 기록은 숫자 — WO-423 ⑤-8)·AI 피드백 `rating` 값 집합(`HELPFUL`/`NOT_HELPFUL` 임의 선택, WO-422 ⑤-5)·병해충 상세 `ai_advice` 요약에 `review_source`·태그 없음(⑤-2).
14. **QA-D-082 잔여**: 응답 `type` 값 `STORAGE_DISPOSAL` 를 ADR-0063 항목 2·Core 명세 표기와 정렬(ADR-0180 §7 반영 완료).
15. **사이드바**: 시드 `nav_menu` 에 '폐기 승인(SCR-STORE-03)' 항목이 없어 SCR-STORE-01·02 링크·홈 승인 카드로만 진입(WO-425 ⑤-13) — 별도 메뉴 항목 여부 결정.
16. **테스트 격리(Info)**: `files/conftest.py`·`work_log_photo` 테스트가 전역 파일 소유 확인 등록부를 비운 뒤 복원하지 않음 → 폴더 부분 실행에서 `/files` 케이스가 순서 의존(backend 소규모).
17. **Gate 5(AI)**: QA-WO-416 §11-7 과 같음(OpenRouter 학습 비허용 옵션·모델·수동 점검 1회·개인정보처리방침). 이번 게이트에서도 실호출 0(소켓 가드, 스텁 LLM).
18. **생육 필수 항목(ADR-0078) 검증**: 표는 '잠정'·'최고분얼기' 시드 없음(WO-416 §11-6 ④) — 공식 기준서 검증 필요(서버가 판정, 화면은 `required_fields` 표시만).
19. **명세 v1.10 vs 케이스 불일치 잔여분**: WO-416 §7 판정 외에 새로 발견한 것 = OFFLINE 20행(이 WO 에서 정정), `DATASRC-02-07` 문구(위 12), SCR-STORE-M-01 증빙 장수(위 9). 그 밖의 잔여 불일치 없음.
20. **`GET /approvals/pending` / QA-D-066**: **Closed 유지** — 소속 구성원 200·빈 목록, 타 농가·무소속 403, 무토큰 401(`test_w4_gate` 통과).
21. **FE 드라이버·CI 재현성**: 실백엔드 E2E 드라이버가 저장소 밖 스크래치(WO별 복사본)다 — Gate 5 CI 용으로 `ops/` 아래 표준 스크립트로 옮기고 JUnit 출력 경로를 공통화(현재 일부 드라이버가 JUnit 을 안 씀).
22. **Playwright 기본 JUnit 경로 공유 위험**: `playwright test --list` 도 `PW_JUNIT_FILE` 기본값(`reports/junit-fe-e2e.xml`)을 덮어쓴다 — CI 에서는 목록 확인에 별도 경로를 지정(`trace_check` 가 skip 을 실패로 세므로 126건 결함처럼 보임).
23. **묶음 인자 필터 중복**: 전체 Playwright 를 폴더 인자로 나눌 때 정규식 부분 일치로 일부가 중복 실행된다(`account`→`farm_business/account_*`) — CI 는 `--shard` 또는 프로젝트별 설정으로 분할.

## 11. 결함 요약 (자세한 내용은 `DEFECTS.md`)
- **신규**: QA-D-088(Medium, SCR-PROFIT-01 `loss_factors` 형태 불일치), QA-D-089(Info, test-first 증거 일부 공백 — 수용).
- **종결**: QA-D-078·079·080·081·082·085·086, QA-D-066·072 유지, QA-D-087(`trace_check` 로 확인: FR-QUAL-05·06 BE Done). **Open 유지**: QA-D-083(설계 후속)·084(합격 기준 미정의). 그 밖의 이전 Open 항목(QA-D-001·055·071 등)은 이번 범위 밖이라 변경 없음.
- 정보: `/files` 순서 의존(결함 번호 없음).

## 12. W5 시작 가능 판정
**조건부 PASS — 시작 가능.** 막는 항목 없음. W5 에서 이어 볼 것: ① NFR 릴리스 게이트(`TC-NFR-PEST-01-01`·`TC-NFR-DATASRC-01-01` 에 ID 연결, 부하·1분 입력 예산 측정 NFR-04~08) ② 남은 Core FR-AUTH-05·25(WO-501·502) ③ QA-D-088 FE 수정 후 두 FR Done ④ 목록 응답 시간(W4 목록 16종은 N+1 없음 확인, 시간은 W5 측정) ⑤ 브라우저에서의 잔량 부족 승인 409 표시(선택).

## 13. 실행하지 않은/확인 못 한 항목
- 실 LLM 호출·수동 점검(Gate 5, 잠금), 운영 `farm_db` 에 DDL 19~29 적용(Gate 5 별도 승인) — 하지 않았다. `public` 은 메타데이터만 조회(기본 테이블 77개 불변), 고아 `test_*` 스키마 0(`python -m app.db.sweep`).
- NFR-04~08 부하·사람 기준 1분 입력 측정(W5).
- 변이 검증 재실행: WO-416 의 16종은 이번 WO 범위가 아니다(코드 변경 없음 — 최종 실행이 같은 수정 없는 구현 위에서 통과).
- 브라우저 수준 잔량 부족 승인 409(§9).

## 부록 A. 정정 전 원문
### A-1. `test_cases.csv` OFFLINE 20행(공통 원문; 20행 모두 같다)
대상: TC-FR-GROW-01-13, TC-FR-GROW-02-06, TC-FR-GROW-03-06, TC-FR-GROW-04-06, TC-FR-PEST-01-12, TC-FR-PEST-02-07, TC-FR-PEST-03-08, TC-FR-PEST-04-08, TC-FR-DISASTER-01-16, TC-FR-DISASTER-02-06, TC-FR-DISASTER-04-08, TC-FR-DISASTER-05-08, TC-FR-STORE-01-10, TC-FR-STORE-02-12, TC-FR-STORE-03-06, TC-FR-STORE-04-17, TC-FR-DATASRC-02-05, TC-FR-RISK-01-13, TC-FR-RISK-02-10, TC-FR-RISK-04-09 (각 `(E2E)`).
- 변경 전 Title: 모바일 — 네트워크 불안정 시 입력 보존·재시도 (유지)
- 변경 전 Preconditions: 모바일 뷰포트, 네트워크 차단/복구
- 변경 전 Steps: 입력 중 네트워크 차단 → 저장 → 복구
- 변경 전 Expected: 입력값 유실 없음, 복구 후 전송, 중복 등록 없음
- 변경 전 Spec_Ref: ADR-0018 · NFR-WORK-02 (새 Spec_Ref 앞부분에 보존)
- 변경 전 Status: Defined
- 새 값: `results/QA-WO-429-case-corrections.py` 의 `NEW_PRE`·`NEW_STEPS`·`NEW_EXP`·`Status`(`Corrected(WO-429; …)`). 정정 전 파일 전체는 스크래치 `test_cases.before429.csv`(git `HEAD` 에도 있음).
### A-2. `tests/qa/test_w4_gate.py:637` 정정 전
```python
    assert {"QUALITY_APPROVE", "STORAGE_APPROVE"} <= types, types
```
정정 후: `assert {"QUALITY_APPROVE", "STORAGE_DISPOSAL"} <= types and "STORAGE_APPROVE" not in types, types` (사유: QA-D-082 → WO-414, ADR-0180 §7).
