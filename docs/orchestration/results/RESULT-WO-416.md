# RESULT-WO-416 — W4 백엔드 독립 검증(증분) · Core 회귀 · NULL-safe 역방향 · PD-17 재지정

## ① 요약
**조건부 PASS (qa, 독립 재실행).** W4 백엔드 229 케이스(WO-401~411) **229/229 통과**, 독립 교차 테스트·변이 검증(16/16)·정적 격리 검사 통과, 정지 조건 해당 없음(W4 BE WO 3회 FAIL 없음·운영 `public` 불변·고아 스키마 0·Core 가 Extended 없이 실패하지 않음·마스킹 위반 0·이중 처리 0).
**최초 단일 프로세스 전체 실행: 7096건 중 7088 통과 · 8 실패**(재시도로 지우지 않음). 실패 8 = 내 하네스 3(수정·통과) + **backend 소유 회귀 5**(QA-D-079·080·081; `tests/backend` 라 이 WO 가 고치지 않음). 따라서 **Core FR-AUTH-04·AUTH-12·MASTER-08 의 Test 가 Failing**(§③·QA-WO-416.md §10) — 작은 backend WO 1건(테스트만)으로 해소.
상세: `docs/orchestration/results/QA-WO-416.md`.

## ② 변경 파일 (수정 가능 경로 밖 0건)
- `tests/qa/test_permission_matrix.py`(W4 `World.ids` 10종·`MEMBERSHIP_ONLY`·FW 폐기 증빙 `fw_txn`·`FARM_OWNED_PARAMS` 9종), `tests/qa/route_lint.py`(reject 2건), `tests/qa/test_w3_gate.py`(approvals 단언 1곳 교체, 원문 QA-WO-416.md 부록 D)
- 신규 `tests/qa/test_w4_static.py`(11), `tests/qa/test_w4_gate.py`(21), `tests/qa/test_w4_cases.py`(13)
- `docs/traceability/test_cases.csv`(41행 정정·18행 재지정·13행 추가, 1,607→1,620; 원문은 Spec_Ref/부록; `gen_test_cases --force` 미사용, CRLF·BOM 유지), `docs/traceability/matrix.csv`(상태 열만, `trace_check.py --write`) + 그 **생성 뷰**(`docs/TRACEABILITY_MATRIX.md`, `docs/design/…테스트케이스정의서_v1.0.md`는 `trace_check --write`/`trace_render` 가 재생성 — 수기 편집 0)
- `docs/orchestration/DEFECTS.md`(QA-D-078~084 + 갱신 기록), `docs/orchestration/wo/WO-416.md`(진행 로그만), `docs/orchestration/results/`: `QA-WO-416.md`, `RESULT-WO-416.md`, `QA-WO-416-case-corrections.py`, `QA-WO-416-pd17-retarget.py`, `QA-WO-416-case-additions.py`, `QA-WO-416-audit.py`
- `reports/`: `junit-first-WO-416-be.xml`·`first-run-WO-416-be.log`(최초), `junit-be-final-WO-416.xml`·`final-run-WO-416-be.log`(최종), `junit-qa-WO-416-*.xml`
- 코드·DDL·ADR·명세·`tests/backend`·STATE.md **수정 0**(작업 트리를 되돌리는 git 명령 0, 커밋·푸시 0).

## ③ 실행 명령과 최초 실행 결과
| 명령 | 결과 | JUnit |
|---|---|---|
| `python -m pytest tests/backend tests/qa -p no:cacheprovider --tb=short -q --junitxml=reports/junit-first-WO-416-be.xml`(단일 프로세스, **최초**) | 7096 건 · **7088 통과 · 8 실패 · 0 오류 · 0 skip**(41분 08초) | `reports/junit-first-WO-416-be.xml` |
| 같은 명령(최종, 내 하네스 수정 + 신규 qa 테스트 포함) | 7138 건: 7133 통과 · 5 실패(backend 소유 QA-D-079·080·081) · 0 오류 · 0 skip(41분 45초); qa 교차 5개 파일은 별도 `reports/junit-qa-WO-416-cross.xml` 70건 69 통과·1 strict xfail(QA-D-085) | `reports/junit-be-final-WO-416.xml` |
| `ruff check tests/qa`·`ruff check backend tests` | 0건 | |
| `mypy backend/app`(`cd backend && mypy app`) | `Success: no issues found in 319 source files` | |
| `ruff check .` | 215건(내 파일 정리 후 W4 신규 0) — 잔여는 `scripts/`·`docs/**/QA-*.py` 일회성 스크립트(QA-D-069 Partial 유지) | |
| `python scripts/trace_check.py` / `--write` | dry-run 결함 3건(Core FR-MASTER-08·AUTH-04·AUTH-12 Failing = 위 5건, QA-D-079~081)·W4 Extended 결함 0; `--write` 로 matrix.csv 30행 갱신(Extended 27 FR BE Done·Overall In Progress, Core 3 FR Test Failing·Blocked, Done 전환 0) | |
| `python scripts/trace_render.py --check` | `--check` 불일치 → `trace_render.py` 로 생성 뷰 재생성 → `--check` 일치 | |
| `python -m app.db.sweep` | `orphan test_* schemas: 0`, 운영 public 기본 테이블 77개 불변(메타데이터만 조회, 데이터 읽기·쓰기 0), `--drop` 불필요 | |
보안: `--tb=short` 로 실행, JUnit·로그에 `postgresql://`·`JWT_SECRET`·`DATABASE_URL=` 0건(문자열 검색), 키·토큰·모델명 값 기록 0.

## ④ TC 통과표
W4 BE **229/229** (WO 별 표는 QA-WO-416.md §1). qa 추가 13건(TC-FR-RISK-01-17~23·RISK-04-12·13·DATASRC-01-11~13·TC-DB-12): 13/13 통과(최종·교차 JUnit 모두). 실패 TC(backend 소유, 최종 실행에도 빨강): TC-FR-AUTH-04-01·04-04(QA-D-081), TC-FR-AUTH-12-01·12-04(QA-D-080), TC-FR-MASTER-08-06(QA-D-079).

## ⑤ 설계 공백·불일치(가정 포함)
1. **사전 식별 불일치 4건 최종 판정**(QA-WO-416.md §7): (a) RISK-04-10 수신자 SM·FM·FO 로 케이스 정정 (b) SALE-03-11 정정(합계 불일치 422·잔량 초과 409)·SALE-03-13 유지 (c) DISASTER-01-18 403 으로 정정(명세의 422 는 설계 후속) (d) QA-D-066 종결(소속 구성원 200+빈 목록)·QUAL-04-13·STORE-04-14 등 5행 통일 정정, 응답 type 값 불일치는 QA-D-082.
2. 신규 결함: QA-D-078(Core→Extended 허용 목록)·079·080·081(회귀)·082(type 값)·083(중복 제출)·084(출처 선택 가능 상태, 합격 기준 미정의)·085(목록 4개 N+1)·086(린트 3곳)·087(FR-QUAL-05·06 `@trace` 없음) — `DEFECTS.md`.
3. 설계 후속 취합: QA-WO-416.md §11(명세 개정 10항·DDL/ADR 7항·Gate 5).
4. **가정**: 케이스 정정은 명세·ADR·시드가 있는 항목에서만 했고 근거는 각 행 Spec_Ref 에 쓴다. 근거가 없는 항목(PENDING_REVIEW 출처 선택 가능 여부 등)은 "합격 기준 미정의"로 두고 결함이 아니라 후속 결정 항목으로 올렸다. 모바일 OFFLINE 골격 13행은 모바일 입력 화면이 없어 재정의하지 않고 보류(FE WO 가 "해당 없음" 근거를 올릴 것).

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- **backend 소규모 WO**(QA-D-079·080·081 테스트, 086 린트 3곳, 087 `@trace` 2줄, 085 N+1 4곳): `tests/backend/integration/master_code/test_master_code_details.py:369`(14→15, LAND_RENT_COST 의미 주석), `authz_xcut/test_xcut_intersection.py`(approvals/pending 소속 구성원 200), `authz_xcut/xcut_fixtures.py`(W4 경로 해석기: 각 RESULT-WO-401~411 §⑥; FW 본인 기록은 `created_by`=FW). 수정 후 해당 폴더 재실행 → qa 가 `trace_check --write`.
- QA-D-085: 4개 목록의 행별 SELECT 를 일괄 조회로(`_view_row` → `ANY(:ids)`, `source_objects`), strict xfail 표식 제거.
- 메인 세션(설계): QA-D-078 ADR-0180 §1 보완, QA-D-082 type 값, QA-D-083 중복 제출, QA-D-084 합격 기준.
- **W4 FE 시작 가능 판정: 가능(조건부)** — 조건: ① 위 backend 테스트 WO 는 FE 와 병행 가능(제품 동작 영향 없음) ② FE WO-421~427 은 정정된 `test_cases.csv`(PD-17 재지정 18행·정정 41행·추가 13행)를 읽고 시작 ③ FE 가 서버가 주는 승인 불가 사유·`affects_existing_sales`·`farm_business_id`(시장위험, 계정 2개 이상)·`PARTIAL_SALE`·`Idempotency-Key` 계약을 그대로 쓰고 등록 버튼 진행 중 비활성(QA-D-083) ④ 폐기 승인 대기 응답 `type` 은 `STORAGE_APPROVE` 로 구현(QA-D-082 결정 전까지) ⑤ DDL 29·AI 실호출은 Gate 5.
- 다음: S6 이후 FE F1(WO-422·423·427) — 시작 가능. W4 게이트 WO-429 는 위 backend 테스트 수정 후 `trace_check` Core 결함 0 을 확인해야 한다.

## ⑦ Evidence
`reports/junit-first-WO-416-be.xml`(최초), `reports/junit-be-final-WO-416.xml`(최종), `reports/junit-qa-WO-416-cross.xml`, 로그 `reports/first-run-WO-416-be.log`·`final-run-WO-416-be.log`, `docs/orchestration/results/QA-WO-416.md`(부록 A 정정 전 원문 41행·B PD-17·C 변이 로그·D 수정한 qa 단언 원문). 변이 러너·수집 스크립트는 scratchpad(저장소 밖)이며 로그 요약을 부록 C 에 남겼다. 커밋은 메인 세션이 판정 후(이 WO 는 커밋·푸시·되돌리기 git 0).

## ⑧ 남은 일
- backend: QA-D-079·080·081 테스트 수정 → qa 재확인(`trace_check --write`, Core FR-AUTH-04·AUTH-12·MASTER-08 Test 복구).
- 메인 세션: 설계 후속(QA-WO-416.md §11), W4 FE F1~F3 발행·실행, WO-429(W4 게이트)에서 Extended 29 FR 의 FE 층 포함 상태 갱신 — **Extended FR 은 FE 미완이므로 Done 전환 금지**(이 WO 는 BE·Test 층만).
- Gate 5: DDL 29 운영 적용(전 `market_risk_log` 0행 확인)·AI 실호출 점검.
