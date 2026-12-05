# W3 실행 순서·병렬 묶음 (WO-230~232, WO-301~311, WO-316, WO-321~327, WO-329)

발행: PPM, 2026-11-27. 기준: MASTER_PLAN §W3 표(선행·병렬 L 열), STATE 메모 69, 동시 실행 **3개 이내**(사용량 한도 대비 — MASTER_PLAN §6의 "백엔드 3 + 프런트 2"보다 보수적으로 적용). 선행 WO의 RESULT가 PASS(qa 검증 포함)이기 전에는 시작하지 않는다. 같은 단계 안의 WO는 수정 가능 경로가 겹치지 않는다.

```
단계 S0 [사전·동시 2]: WO-230(BE, ADR-0177 등록 후) ∥ WO-231(FE; 5항 사진 멱등 키 전송만 WO-230 PASS 후)
단계 S1 [동시 3]    : WO-232(qa: 이월 실백엔드 E2E + 사전 WO 독립 검증) ∥ WO-301(비용) ∥ WO-303(수확)
단계 S2 [동시 2~3]  : WO-302(공동비용·보조금; 301 후) ∥ WO-304(판매; 303 후)   (232 잔여가 있으면 3번째로 허용)
단계 S3 [동시 2]    : WO-305(판매 확정; 304 후) ∥ WO-302 잔여
단계 S4 [단독]      : WO-306(정산; 305 후)
단계 S5 [단독]      : WO-307(입금; 306 후)
단계 S6 [동시 2]    : WO-308(손익; 302·307·303 후) ∥ WO-310(마감; 307·301 후)
단계 S7 [단독]      : WO-309(대시보드; 308 후)
단계 S8 [단독]      : WO-311(횡단 권한; 306·309·310 후)
단계 S9 [단독]      : WO-316(qa W3 백엔드 독립 검증 + NULL-safe 점검 + PD-17 재지정)
단계 S10a [동시 3]  : WO-321(비용) ∥ WO-322(수확) ∥ WO-323(판매)
단계 S10b [동시 3]  : WO-324(정산·입금) ∥ WO-325(손익·대시보드) ∥ WO-326(마감)
단계 S11 [단독]     : WO-327(횡단 권한 FE; 311·323·324 후)
단계 S12 [단독]     : WO-329(qa W3 게이트: 스모크 5 시나리오·Core 128 FR 감사)
```

## 선행 요약 (MASTER_PLAN 표 + 사전 WO)
| WO | 선행 |
|---|---|
| WO-230 | WO-229, ADR-0177 등록(+DDL 29 초안, 총괄) |
| WO-231 | WO-229 (5항: WO-230) |
| WO-232 | WO-229, WO-230, WO-231 |
| WO-301 | WO-209 |
| WO-302 | WO-301, WO-006 |
| WO-303 | WO-203 |
| WO-304 | WO-303, WO-006 |
| WO-305 | WO-304 |
| WO-306 | WO-305 |
| WO-307 | WO-306 |
| WO-308 | WO-302, WO-307, WO-303 |
| WO-309 | WO-308 |
| WO-310 | WO-307, WO-301, WO-006 |
| WO-311 | WO-306, WO-309, WO-310 |
| WO-316 | WO-301~311 |
| WO-321 | WO-316, WO-229, WO-301, WO-302 |
| WO-322 | WO-316, WO-229, WO-303 |
| WO-323 | WO-316, WO-229, WO-304, WO-305 |
| WO-324 | WO-316, WO-229, WO-306, WO-307 |
| WO-325 | WO-316, WO-229, WO-308, WO-309 |
| WO-326 | WO-316, WO-229, WO-310 |
| WO-327 | WO-316, WO-229, WO-311, WO-323, WO-324 |
| WO-329 | WO-321~327 |

WO-232는 사전 WO(230·231) 검증과 W3 백엔드 착수를 겹치지 않도록 S1에 두되, 232가 `tests/qa/`를 수정하는 동안 WO-301·303은 `tests/qa/`를 수정하지 않는다(백엔드 WO는 원래 금지). WO-316은 `tests/qa/`를 쓰므로 232가 끝난 뒤에만 시작한다.

## 경로 충돌 방지
- 각 WO는 자기 `modules/<폴더>/`·`features/<폴더>/`·`tests/.../<폴더>/`만 수정한다(WO 본문 "수정 가능 경로").
- 모듈 간 호출은 선행 모듈 `__init__.py`의 `__all__` 공개 서비스 함수만. 선행 모듈 수정이 필요하면 RESULT "공유 파일 변경 요청" → 총괄이 소규모 후속 WO 발행(예: 손익 재계산 훅, 마감 `close_guard` 미연결 모듈).
- 공유 파일 예외(해당 WO만): WO-230 = `work_log`(include_cancelled·FW 정정 보강)·`farm_business`(환산 시간 필드 권한)·`work_log_photo`; WO-231 = `frontend/src/api/`(postForm·getBlob 추가)·`playwright.config.ts`·W2 e2e 역할 루프 분할; WO-232 = `tests/qa/`·W2 화면 `real/` 폴더·`test_cases.csv`(보강 행).
- **사이드바·메뉴 공유 테스트 파일**(`tests/frontend/e2e/menu/support/sidebarRule.ts`, `menu_screen.spec.ts`): 새 SCR 사이드바 항목을 추가하는 WO(WO-321·322·323·324·325·326)만, **수정 직전 재읽기 후 병합**(같은 단계의 병렬 WO가 먼저 병합했을 수 있음). 최종 값 대조는 WO-329.
- 프런트 포트: S0·232는 5181~5183, W3 FE는 5191~5197(WO별 고유), `PW_OUTPUT_DIR`·`PW_JUNIT_FILE`도 WO별로 분리.

## 모든 W3 WO 공통 필수 (각 WO 본문에 반영됨)
테스트 우선(`reports/junit-first-<WO>.xml` 저장) · qa만 matrix 상태 갱신 · 금전·승인 API는 IdempotentRoute + `require_operational_account`(+ 같은 키 재생·다른 본문 409·키 없음 400·**새 키 재시도 이중 처리 없음**·준비 계정 403 케이스) · 노무 현금 금액은 `labor_usage.cash_cost_amount` · cost_log는 `recognition_basis`별 단일 행(ADR-0110 §3) · FIELD_WORKER 금액 비노출·금액 전송 403(ADR-0176) · 임시 스키마 `test_<hex>` 실백엔드 E2E와 `python -m app.db.sweep` · 운영 farm_db public 쓰기·DDL 금지 · 작업 트리를 되돌리는 git 명령·가드 테스트 우회 금지 · 커밋·푸시 금지 · 비밀 비기록 · 사이드바 공유 테스트 파일은 재읽기 후 병합.

## 총괄이 WO 발행 전에 처리할 것
1. ADR-0177(QA-D-053 사진 업로드 멱등 키) 등록 + 필요 시 DDL 29 초안 파일 준비 → WO-230 시작 조건. QA-D-057(`include_cancelled`)·058(FW 정정)·059(FM 환산 시간 권한)의 계약 문구도 같은 ADR 또는 연속 ADR로 등록.
2. 마감 상태 조회 API(QA-D-056)의 경로·응답을 ADR/API 명세에 둘지 결정 → WO-310·326 입력.
3. 각 W3 WO 완료 후 WO-316 시작 전: 자기보고 JUnit 보관(이름에 `first`/`archive`), `tests/qa` 경로 충돌 없음 확인.
