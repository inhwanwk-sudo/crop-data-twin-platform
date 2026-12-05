# W4 실행 순서·병렬 묶음 (WO-401~411, WO-416, WO-421~427, WO-429)

발행: PPM, 2026-11-30. 기준: MASTER_PLAN §W4 표(선행·병렬 L 열), W3_ORDER 규약, STATE 메모 93~104, 동시 실행 **3개 이내**(사용량 한도 대비 — MASTER_PLAN §6의 "백엔드 3 + 프런트 2"보다 보수적으로 적용). 선행 WO의 RESULT가 PASS(qa 검증 포함)이기 전에는 시작하지 않는다. 같은 단계의 WO는 수정 가능 경로가 겹치지 않는다.

**상태: 전 WO '발행됨(선행 대기)'.** 모든 W4 WO의 선행에 **WO-329(W3 게이트, Core 128 FR 완결)** 가 포함된다. WO-329가 PASS하기 전에는 어떤 W4 WO도 시작하지 않는다(BMD-0018, PD-14 — 겹침 없음).

```
단계 S0 [게이트]    : WO-329 PASS (W3 게이트: Core 128 FR 감사·스모크 5 시나리오·W4 시작 가능 판정)
단계 S1 [동시 3]    : WO-404(재해) ∥ WO-405(품질검사) ∥ WO-410(외부데이터 출처)
단계 S2 [동시 3]    : WO-406(품질 등급 변경 승인; 405 후) ∥ WO-407(저장 로트·재고·손익 loss_factors 배선; 404 후) ∥ WO-411(시장위험; 410 후)
단계 S3 [동시 3]    : WO-401(생육조사; 405 후) ∥ WO-402(병해충) ∥ WO-408(폐기 증빙·승인; 407 후)
단계 S4 [동시 2]    : WO-403(AI 병해충 조언; 402·401 후) ∥ WO-409(로트 배분 판매·FIFO; 407 후)
단계 S5 [단독]      : WO-416(qa W4 백엔드 독립 검증·Core 회귀·NULL-safe 역방향·PD-17 재지정)
단계 F1 [동시 3]    : WO-422(병해충·AI 화면) ∥ WO-423(재해 화면) ∥ WO-427(출처 배지·시장위험 화면)
단계 F2 [동시 3]    : WO-421(생육 화면) ∥ WO-424(품질 화면) ∥ WO-425(저장·폐기 화면)
단계 F3 [단독]      : WO-426(로트 배분 판매 화면)
단계 S9 [단독]      : WO-429(qa W4 게이트: Extended 29 FR 상태 갱신·Core 회귀)
```

의도: ① 가장 긴 사슬(품질검사 405 → 등급 변경 승인 406 → FE 승인 화면 424)을 S1·S2에 앞세웠다. ② 재해(404)를 저장(407)보다 먼저 두어 407이 손익 `loss_factors`(저장 손실 + 재해 손실)를 배선할 때 404의 공개 함수가 이미 있다. ③ 승인 대기 통합 목록 `approvals/sources.py`를 건드리는 WO(406 → 408 → 403)가 서로 다른 단계라 같은 파일 동시 수정이 없다. ④ 로트 배분 판매 409는 저장(407)·폐기(408)가 끝난 뒤(S4)에 시작해 재고 사건 모델이 안정된 상태에서 W3 `sales`에 확장점을 단다. ⑤ 생육(401)은 품질 요약 공개 함수가 필요해 405 이후(S3)에, AI(403)는 생육 단계 공개 함수가 필요해 401 이후(S4)에 둔다. 추정 합계(직렬 단계 기준): 약 16 에이전트-일(S1 2·S2 2·S3 2·S4 1·S5 2·F1 2·F2 2·F3 1·S9 2).

## 선행 요약 (MASTER_PLAN 표 + 게이트 + 순서상 보충)
| WO | 마스터 플랜 선행 | 추가(WO-329 + 순서상) |
|---|---|---|
| WO-401 | WO-329 | (순서) WO-405 — growth-summary의 품질 요약 공개 함수 |
| WO-402 | WO-329 | — |
| WO-403 | WO-402 | WO-329, (순서) WO-401 — AI 요청의 생육단계 공개 함수, ADR-0158(이미 Accepted) |
| WO-404 | WO-329 | — |
| WO-405 | WO-329 | — |
| WO-406 | WO-405 | WO-329 |
| WO-407 | WO-329 | (순서) WO-404 — 손익 `loss_factors` 배선용 공개 함수 |
| WO-408 | WO-407 | WO-329 |
| WO-409 | WO-407 | WO-329 |
| WO-410 | WO-329 | — |
| WO-411 | WO-410 | WO-329 |
| WO-416 | WO-401~411 | WO-329 |
| WO-421 | WO-416, WO-401 | WO-329 |
| WO-422 | WO-416, WO-402, WO-403 | WO-329 |
| WO-423 | WO-416, WO-404 | WO-329 |
| WO-424 | WO-416, WO-405, WO-406 | WO-329 |
| WO-425 | WO-416, WO-407, WO-408 | WO-329 |
| WO-426 | WO-416, WO-409 | WO-329 |
| WO-427 | WO-416, WO-410, WO-411 | WO-329 |
| WO-429 | WO-421~427 | WO-329, WO-416 |

## Playwright 포트 할당 (W4 FE — 고유, 동시 실행 충돌 방지)
| WO | `PW_PORT` | `PW_OUTPUT_DIR` | `PW_JUNIT_FILE` |
|---|---|---|---|
| WO-421 | 5191 | `test-results/WO-421` | `reports/junit-fe-WO-421.xml` |
| WO-422 | 5192 | `test-results/WO-422` | `reports/junit-fe-WO-422.xml` |
| WO-423 | 5193 | `test-results/WO-423` | `reports/junit-fe-WO-423.xml` |
| WO-424 | 5194 | `test-results/WO-424` | `reports/junit-fe-WO-424.xml` |
| WO-425 | 5195 | `test-results/WO-425` | `reports/junit-fe-WO-425.xml` |
| WO-426 | 5196 | `test-results/WO-426` | `reports/junit-fe-WO-426.xml` |
| WO-427 | 5197 | `test-results/WO-427` | `reports/junit-fe-WO-427.xml` |
| WO-416·WO-429(qa) | 5181~5183 | `test-results/qa-<WO>` | `reports/junit-fe-qa-<WO>.xml` |

실백엔드 E2E(`real/`)는 스펙 파일별로 분리 실행하고 `reports/junit-fe-real-WO-4xx-<spec>.xml`로 저장한다(로그인 IP 제한 429 회피, WO-330 사례). 백엔드 WO는 포트를 쓰지 않는다.

## 경로 충돌 방지
- 각 WO는 자기 `modules/<폴더>/`·`features/<폴더>/`·`tests/.../<폴더>/`만 수정한다(WO 본문 "수정 가능 경로").
- 모듈 간 호출은 선행 모듈 `__init__.py`의 `__all__` 공개 서비스 함수만(PD-33). Core(W1~W3) 모듈이 Extended 모듈을 import하지 않는다(예외는 아래 두 가지뿐, WO-416이 정적 검사).
- **공유 파일 예외(해당 WO만, 최소 변경·수정 직전 재읽기·RESULT 기록)**
  - WO-406 → WO-408 → WO-403: `backend/app/modules/approvals/sources.py`에 각자 소스 함수 1개 + `_SOURCES` 항목 1줄(단계 S2·S3·S4로 직렬화).
  - WO-407: `backend/app/modules/profit/service.py`·`dashboard/service.py`의 `loss_factors`만(+ 해당 테스트 폴더에 신규 파일 추가만). 로트·재해 행이 없으면 W3 동작 유지.
  - WO-409: `backend/app/modules/sales/`에 로트 모드 확장점(훅) + 422 전환, `tests/backend/integration/sales/`의 '로트 작형 409' 단언 1~2건을 422로 갱신(사유 기록).
  - WO-410: `backend/app/modules/data_source/`(POST 필수 강화)와 그 테스트의 요청 본문 필드 보강.
  - WO-426: `frontend/src/features/sales/`의 장착 지점(import·슬롯)만.
  - WO-427: `frontend/src/features/master/`의 `DataSourcePage`·api·types·rules 중 필요한 것만.
  - WO-416: `docs/traceability/test_cases.csv`(PD-17 재지정·사전 식별 불일치 정정만, 원문 보존)·matrix 상태 열(BE 층).
  - WO-429: matrix 상태 열.
- **사이드바·메뉴 공유 테스트 파일**(`tests/frontend/e2e/menu/support/sidebarRule.ts`, `menu_screen.spec.ts`): 새 SCR 사이드바 항목을 추가하는 WO(WO-421·422·423·424·425·427)만, **수정 직전 재읽기 후 병합**(같은 단계의 병렬 WO가 먼저 병합했을 수 있음). 최종 값 대조는 WO-429(WO-329가 대조한 값에서 출발).
- 팩토리는 `tests/backend/factories/`에 **자기 WO 이름의 새 파일**.

## 모든 W4 WO 공통 필수 (각 WO 본문에 반영됨)
테스트 우선(`reports/junit-first-<WO>.xml` 저장, 실제 실패) · qa만 matrix 상태 갱신 · 마감 우선 판정(`close_guard`가 상태 전이 검사보다 먼저, ADR-0178 §1) · 승인 API(품질 등급 변경·재고 폐기)는 IdempotentRoute + `require_operational_account` + 요청자≠승인자 + 새 키 재시도 이중 처리 없음 · FIELD_WORKER 금액 비노출·금액 전송 403(ADR-0176 §2) · 사진 업로드 멱등(ADR-0177 §1)·5장/PC 3장(ADR-0150) · 생육·병해충·재해·폐기 등록은 온라인 전용(ADR-0065) · 테스트 날짜는 호출 시점(모듈 상수 금지) · 단일 프로세스 pytest 연결 해제 훅(WO-313) · 실백엔드 E2E 스펙 파일별 분리·JUnit 저장 · 임시 스키마 `test_<hex>`와 `python -m app.db.sweep` · 운영 farm_db public 쓰기·DDL 금지 · 작업 트리를 되돌리는 git 명령·가드 테스트 우회 금지 · 커밋·푸시 금지 · 비밀 비기록(`OPENROUTER_API_KEY` 등 이름만).

## 사전 식별된 케이스·명세 불일치 (해당 WO가 가정으로 진행, 정정은 WO-416 qa)
| # | 내용 | 영향 WO | 처리 |
|---|---|---|---|
| 1 | W3 `sales`는 로트 작형 판매를 409 `CONFLICT`로 막지만 API Extended §6·`TC-FR-SALE-03-13`은 422 | WO-409 | 422로 전환(W3 단언 1~2건 갱신·사유 기록) |
| 2 | 로트 잔량 초과: 명세 §6은 409, `TC-FR-SALE-03-11`은 422 | WO-409 | 케이스를 따름(422), RESULT 기록 |
| 3 | 시장위험 HIGH 알림 수신자: 케이스 `RISK-04-10`은 SM·FM뿐, 명세 v1.10(HG-19)은 FARM_OWNER 추가 | WO-411 | 시작 시점 케이스를 따르고 수신자를 상수 한 곳에 둠 — 총괄이 WO-411 시작 전 qa 정정을 요청하면 상수만 변경 |
| 4 | FW의 재해 손실추정액 전송: 명세 422·케이스 '무시/403' vs ADR-0176 §2 403 | WO-404 | 403 |
| 5 | 승인 대기 `type`: 명세 `STORAGE_DISPOSAL` vs 기존 `KNOWN_TYPES` `STORAGE_APPROVE` | WO-408 | 기존 값 우선·별칭 허용 |
| 6 | `GET /approvals/pending`의 비권한자 응답: 케이스는 403, W3 QA-D-066은 빈 목록(설계 후속) | WO-406·408·403 | 기존 동작 불변, 충돌 시 정지·보고 |

## 총괄이 WO 발행(착수) 전에 처리할 것
1. **WO-329 PASS 확인**(Core 128 FR 감사표·W4 시작 가능 판정) — 이 전에는 W4 착수 금지.
2. WO-329에서 구현자 자기보고 JUnit 보관(`first`/`archive` 이름), `tests/qa` 경로 충돌 없음 확인(W3_ORDER와 동일).
3. WO-403 착수 전: `.env.example` 등에 `OPENROUTER_API_KEY`·`AI_ADVICE_MODEL`·`AI_ADVICE_FALLBACK_MODEL` **이름만** 추가해도 되는지 확인(값·모델명은 Gate 5 — ADR-0158). 실호출 수동 점검은 W4 범위 밖.
4. 불일치 3(FARM_OWNER 알림)을 qa 정정 대상으로 올릴지 결정(WO-411 시작 전이 이상적).
5. WO-416 시작 전: W4 BE WO 자기보고 JUnit 보관, 낡은 중간 JUnit archive 이동.
