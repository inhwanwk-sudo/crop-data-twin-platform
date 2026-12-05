# RESULT-WO-429 — W4 게이트(qa): Extended 29 FR 상태 갱신·Core 회귀 (2026-12-04)

## ① 요약·PASS/FAIL
**조건부 PASS — W5 시작 가능.** 독립 재실행: 백엔드 최초 7,141건(7,140 통과·1 실패 = qa 소유 단언 1건), 정정 후 최종 7,150건 전부 통과, 프런트 단위 1,033·typecheck·build 통과, 전체 Playwright 3,020 고유 케이스(3,294회 실행) 통과·0 실패, 실백엔드 E2E 71건(21세션) 통과, W4 스모크 7 시나리오(+2) 통과, 이중 처리 0, 운영 `public` 기본 테이블 77개 불변·고아 스키마 0. Extended 29 FR 중 **27 FR 은 전 계층 Done·모든 케이스 통과(커밋 Evidence 만 대기)**, 2 FR(FR-DISASTER-02·FR-STORE-03)은 신규 결함 **QA-D-088**(SCR-PROFIT-01 이 서버의 `loss_factors` 객체를 못 읽음)로 보류. 상세는 `results/QA-WO-429.md`. 정지 조건 해당 없음.

## ② 변경 파일 (수정 가능 경로 밖 0건)
- `tests/qa/test_w4_smoke.py`(신규, 9건), `tests/qa/test_w4_gate.py`(637행 단언 1곳 정정 — 원문 QA-WO-429 부록 A-2)
- `docs/traceability/matrix.csv`(상태 열 32행: BE·FE·Test·Overall·Test_IDs), `docs/traceability/test_cases.csv`(OFFLINE 20행 정정, 2행 추가: 1,620→1,622; 원문 보존, `gen_test_cases --force` 미사용)
- 생성 뷰(수기 편집 0): `docs/TRACEABILITY_MATRIX.md`, `docs/design/영농경영플랫폼_테스트케이스정의서_v1.0.md`(`trace_render.py`)
- `docs/orchestration/DEFECTS.md`(QA-D-088·089 + 종결 블록), `docs/orchestration/results/{QA-WO-429.md, RESULT-WO-429.md, QA-WO-429-audit.py, QA-WO-429-case-corrections.py, QA-WO-429-case-additions.py, w4_done_candidates.json}`, `docs/orchestration/wo/WO-429.md`(진행 로그)
- `reports/`: 최초·최종 JUnit·로그, 낡은 중간 JUnit 10건을 `archive-selfreports/` 로 이동
- 변경 없음: `backend/`·`frontend/`·`database/ddl/`·`docs/prd`·`docs/design`(생성 뷰 제외)·ADR/BMD·STATE.md·CLAUDE.md. 커밋·푸시·되돌리기 git 0.

## ③ 실행 명령과 최초 실행 결과
| 명령 | 최초 실행 결과 | JUnit·로그 |
|---|---|---|
| `python -m pytest tests/backend tests/qa -p no:cacheprovider --tb=short -q`(단일 프로세스, 재시도 없음) | **7,141건: 7,140 통과 · 1 실패 · 0 오류 · 0 skip**(69분 30초; Playwright 와 동시 구간 포함) | **`reports/junit-first-WO-429.xml`**, `first-run-WO-429-be.log` |
| 같은 명령, 정정+신규 9건 포함 최종 | **7,150건 전부 통과**(41분 50초) | `reports/junit-be-final-WO-429.xml`, `final-run-WO-429-be.log` |
| `ruff check backend tests` · `mypy app` | 0건 · 319 파일 0건 | `first-run-WO-429-ruff.log`·`-mypy.log` |
| `npm test`(vitest) · `npm run typecheck` · `npm run build` | 84 파일 1,033 통과 · 0 · 통과 | `junit-first-WO-429-fe-unit.xml`, `first-run-WO-429-*.log` |
| `npx playwright test`(PW_PORT=5181, PW_WORKERS=3, 4묶음 A~D) | 3,294회 통과·1 skip(기존)·0 실패(고유 3,020) | `junit-first-WO-429-fe-e2e-{A..D}.xml` |
| 실백엔드 E2E 21세션(스펙 파일별) | 71 통과·0 실패 | `junit-fe-real-WO-429-*.xml`, `first-run-WO-429-real*.log` |
| `python scripts/trace_check.py` · `trace_render.py --check` · `python -m app.db.sweep` | 결함 0 · 일치 · orphan 0 | — |
- 최초 실행 실패 1건: `test_w4_gate.py:637`(STORAGE_APPROVE 기대) = WO-414 가 응답 type 을 STORAGE_DISPOSAL 로 바꾼 뒤 남은 qa 단언 → 정정. 구현 실패 아님.
- 선실패 JUnit(WO-421~428): 모두 존재·실제 실패(§QA-WO-429 §1). WO-426·428 단위 선실패 JUnit 없음(QA-D-089, 수용).
- 같은 키 재생·새 키 재시도 이중 처리 0, FW 금액 비노출, 마감 월 409+재오픈 안내: 스모크 S1~S7.

## ④ TC 통과표
Extended 29 FR 케이스 326건(BE·DB 241 + FE 85): **324 통과 / 2 정의만 있음**(TC-FR-DISASTER-02-08·TC-FR-STORE-03-08, 테스트 없음 = QA-D-088). FR별 최초·최종 표는 `QA-WO-429.md` §6. Core 126 FR Done 유지(FR-MASTER-08·AUTH-04·AUTH-12 Blocked → Done 복구), 통과 수 감소 0(백엔드 4,990→7,150, 단위 721→1,033, Playwright 2,121→3,020 고유).

## ⑤ 설계 공백·불일치(가정 포함)
1. **QA-D-088(Medium)**: SCR-PROFIT-01 의 손실 요인 표시가 서버의 객체 형태를 읽지 못함(영문 키 노출·수량에 원). 모의 서버(목록 형태)와 실서버(객체) 불일치가 원인 — 모의 테스트가 못 잡음. 담당 frontend-developer + API 명세 `loss_factors` 형태 확정(설계 후속).
2. **OFFLINE 케이스 20행 재정의**: 카탈로그 "복구 후 전송"은 작업일지 outbox 문구, ADR-0065 결정 2 가 Extended 입력을 온라인 전용으로 함 → 새 Expected(저장 차단·안내·입력 보존·재시도 1건). 원문은 Spec_Ref·부록에 보존, 의도 약화 아님.
3. 가정: 사이드바 SM 8·AM 10·CO 9 는 DDL 18+23 시드와 프런트 규칙에서 독립 계산한 값(브라우저 로그인 없음).
4. 가정: 낡은 중간 JUnit 10건은 이후 같은 케이스가 통과해 낡은 것으로 판정하고 archive 로 이동(원본 보존).
5. 자기 과실: `npx playwright test --list` 가 기본 JUnit(`reports/junit-fe-e2e.xml`, git 추적 밖)을 덮어써 `trace_check` 에 126건 결함(skip)을 일으켰다 → 해당 파일을 archive 로 옮기고 새 JUnit 으로 대체, 결함 0 복구. 저장소 데이터 손실 없음.
6. 그 밖의 설계 후속 23항은 `QA-WO-429.md` §10(WO-416 §11 과 중복 제외).

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- **공유 파일 변경 요청 없음**(동결 파일 변경 필요 없음).
- frontend-developer: QA-D-088 수정(`features/profit`) 후 `TC-FR-DISASTER-02-08`·`TC-FR-STORE-03-08` 통과.
- 메인 세션: 커밋 후 `results/w4_done_candidates.json` 의 27 FR 에 Evidence 기록·Done 전환(`scripts/w3_fill_evidence.py` 방식), 설계 후속(QA-WO-429 §10)을 PENDING_DECISIONS 로, backend 소규모: `/files` 소유 확인 등록부 테스트 격리(Info).
- W5: NFR 릴리스 게이트(`TC-NFR-PEST-01-01`·`TC-NFR-DATASRC-01-01` 에 ID 연결), NFR-04~08, FR-AUTH-05·25.

## ⑦ Evidence
보고서·JUnit 경로는 ③. 커밋은 웨이브 종료 시 메인 세션(이 WO 는 커밋·푸시 0, matrix 의 Evidence 열 미기록 — 커밋 전이므로 '구현 완료·Evidence 대기').

## ⑧ 남은 일
- QA-D-088 수정과 케이스 2건 통과(2 FR), 27 FR Evidence 기록, 설계 후속 PENDING 등록, QA-D-083(FE 더블탭 케이스 권고)·084(합격 기준) 결정, 브라우저 수준 잔량 부족 승인 409(선택), W5 전수 감사.
