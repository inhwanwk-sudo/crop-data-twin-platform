# RESULT-WO-414 — W4 백엔드 후속 (QA-D-079·080·081·082·085·086·087)

## 요약
수정 7건 완료, 설계 후속 1건(083) 미변경. 회귀(영향 폴더+tests/qa) 2,807 통과 / 3 실패(아래 §4: 의도된 qa 이월 1 + 순서 오염 2). `ruff check backend tests` 0, `mypy backend` 0(319 파일). 커밋·푸시·public 쓰기·DDL 없음.

## 1. 항목별 변경
| 결함 | 변경 | 근거 |
|---|---|---|
| QA-D-079 | `master_code/test_master_code_details.py` 비용 항목 `== 14` → `== 15`, 사유 주석(DDL 18 의 14 + DDL 29 `LAND_RENT_COST`), `LAND_RENT_COST` 존재 단언 추가(기존 4개 이름 단언 유지). 약화 아님 | ADR-0181 |
| QA-D-080 | `authz_xcut/test_xcut_intersection.py`: `GET /approvals/pending` 만 "시드 비허용 역할 403" 대신 "200·빈 목록·금액 키 0" 분기(`MEMBERSHIP_ONLY_ROUTE`). 타 농가 403 단언 불변. 원문: 모든 비허용 역할 403 | ADR-0063 항목 4, ADR-0180 §3 |
| QA-D-081 | `test_xcut_fw_sensitive.py` `fw_scene` 에 W4 레코드 6종(생육·병해충·재해·저장 로트·본인 폐기 요청·AI 응답, 작성자=FW) 추가, AI 조언 라우트용 `StubLlmClient`(monkeypatch, 네트워크 0), `xcut_fixtures.MONEY_FREE` 에 `heading_rate_pct`(출수율 %, `rate_pct` 정규식 오탐; tests/qa 와 같은 분류). 금액 키 검사 자체는 불변 | WO-416 방식 |
| QA-D-082 | `approvals/router.py` `RESPONSE_TYPES={"STORAGE_APPROVE":"STORAGE_DISPOSAL"}` — **응답 항목 type 만** 변환. 내부 키·`KNOWN_TYPES`·필터·별칭·`sources` 불변. backend 단언 2곳 값 갱신(`test_pending_membership_alias`, `test_disposal_pending`), 매핑 고정 단언 1줄 추가 | API 명세 Extended v1.10 §10, ADR-0180 §3 |
| QA-D-085 | growth/pest/disaster: `_view_rows(conn, ids)` = `ANY(CAST(:ids AS uuid[]))` 1문(순서 보존). market_risk: `data_source_ext.source_objects(conn, ids)` 신설(공개 함수, 4키 일괄) + `_present(..., sources)`. `tests/qa/test_w4_gate.py` strict xfail 표식만 제거(단언 불변) → 통과 | WO-313 패턴 |
| QA-D-086 | market_risk E501 줄 분리, storage 테스트 RUF015(`next`)·I001 | |
| QA-D-087 | `quality/service.py` 에 `# @trace FR-QUAL-06`(`_grade_views`)·`# @trace FR-QUAL-05`(`quality_rates_of_cycle`) | ADR-0155 |
| QA-D-083 | 변경 없음(설계 후속: 중복 제출 방어 결정 대기) | |

## 2. 증거
- 선: `reports/junit-first-WO-414.xml`(N+1 strict xfail 상태), 나머지 5건의 선 증거는 QA 의 `reports/junit-first-WO-416-be.xml`. 한계: 079~081 은 수정 전 재실행 JUnit 을 만들지 못했다(수정 먼저 진행).
- 후: `reports/junit-WO-414.xml` 2,810건(2,807 통과). `authz_xcut` 단독 214 통과, approvals+storage_disposal 229 통과.

## 3. 결정이 필요한 문서 불일치 (QA-D-082)
ADR-0063 항목 2 와 Core API 명세 v1.26 §18 은 type 6값에 `STORAGE_APPROVE` 를 적고, Extended v1.10 §10 은 `STORAGE_DISPOSAL` 을 적는다. WO 지시대로 응답을 `STORAGE_DISPOSAL` 로 했으나 ADR-0063/Core 명세 문구와 어긋난다 → 메인 세션이 문서를 하나로 정리해야 한다. 되돌리려면 `RESPONSE_TYPES` 를 비우면 된다. FE(WO-425)는 응답 type 으로 `STORAGE_DISPOSAL` 을 써야 한다.

## 4. 남은 실패 3건 (재시도로 지우지 않음)
1. `tests/qa/test_w4_gate.py:637` `{"QUALITY_APPROVE","STORAGE_APPROVE"} <= types` — 의도된 변경의 결과. WO 가 tests/qa 수정을 xfail 표식으로 한정해 미수정. **qa 이월**: 기대값을 `STORAGE_DISPOSAL` 로 변경.
2. 3. `tests/qa/test_w2_gate.py` 의 `/files/{id}` FW 403 2건 — `tests/backend/integration/files` 와 이 파일을 한 프로세스에서 함께 돌릴 때만 실패(owner_check 전역 등록 순서 오염 추정). w2_gate 단독 27 통과, files 외 다른 폴더(authz_xcut·storage·disaster·growth·pest)와 조합 시 통과. 내가 수정하지 않은 files/core 와의 상호작용이며 WO-429 단일 프로세스 실행에서 재확인 필요.

## 5. 이월
- qa: `trace_check --write`(FR-AUTH-04·12, MASTER-08, QUAL-05·06), 위 §4-1 기대값 수정, §4-2 순서 오염 확인.
- 설계: QA-D-082 문서 정리, QA-D-083.
- sweep --drop 은 실행하지 않음.
