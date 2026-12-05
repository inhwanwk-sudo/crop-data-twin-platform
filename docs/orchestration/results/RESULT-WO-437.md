# RESULT-WO-437 — W5 감사 결과 수정(프런트): 정정 폼 사유 입력·등록 중복 제출 방지 (ADR-0182 결정 1, QA-D-083 ①, 2026-12-04)

## ① 요약 (자기보고, qa 미검증)
- 정정 4개 폼 중 필지 수정·작형 목표 수정은 사유 입력란이 있었으나 선택이었다 → **필수**로 변경(빈 값이면 요청 전 차단+필드 옆 안내, 서버 400 `field_errors[reason]`은 사유 필드 옆 표시). 임대차 수정은 사유 입력란이 없었다 → **신설**(필수). 작업계획 정정은 이미 사유 필수(변경 사유, 클라이언트 검증) → 코드 변경 없음, 기존 plan_screen 케이스(TC-FR-PLAN-…, `변경 사유를 입력해 주세요`)가 증명.
- 사유 문구·컴포넌트는 기존 패턴 그대로(BaseInput 라벨 '변경 사유'/'수정 사유', 문구 '…사유를 입력해 주세요.'). 사유 검사는 **바뀐 내용이 있을 때만**(바뀐 게 없으면 기존처럼 요청 없이 '변경된 내용이 없습니다.').
- QA-D-083 ①: growth·pest는 기존 dblclick 케이스 유지. disaster(모바일)·market_risk·storage 입고·storage 폐기(모바일)·quality 등록 5개 폼은 가드 코드가 이미 있어 **소스 변경 없이 증명 테스트만 추가**(더블클릭 → POST 1건). 응답 유실 후 재시도 확인은 기존 *_offline 스펙이 이미 증명. 서버 키·중복 방지는 건드리지 않음.
- 실백엔드 E2E 보정: `smoke_w5_chain.real.ts`·`real_driver.py`·기존 `*.real.ts`에는 4개 PATCH(`/fields/{id}`·`/crop-cycles/{id}`·`/work-plans/{id}`·`/lease-contracts/{id}`)를 직접 부르는 곳이 없고, UI로 수정하는 `cycle_real.real.ts`는 이미 '수정 사유'를 입력한다(변경 불요). 따라서 보정 대상 0건. 실백엔드는 미실행(변경 없음).

## ② 변경 파일
- 소스: `frontend/src/features/field/rules.ts`(validateFieldForm·validateLeaseForm에 before 인자와 reason 검사, LeaseForm.reason, buildLeasePatch reason), `field/components/FieldForm.vue`, `field/pages/FieldLeasePage.vue`(사유 입력란), `crop_cycle/rules.ts`(validateTargetForm reason), `crop_cycle/pages/CycleDetailPage.vue`.
- 테스트: `tests/frontend/e2e/field/field_screen.spec.ts`, `e2e/field/support/fakeField.ts`, `e2e/crop_cycle/cycle_screen.spec.ts`, `e2e/crop_cycle/support/fakeCycle.ts`, `e2e/xcut_dupsubmit/dup_submit.spec.ts`(신규), `unit/field/rules.test.ts`, `unit/crop_cycle/rules.test.ts`.

## ③ 기존 단언 정정 목록 (원문·사유; 약화 없음)
모의 서버(fakeField·fakeCycle)가 WO-436의 서버 동작대로 사유 없는 PATCH를 400으로 거절하도록 맞춘 뒤, 해당 폼을 거치는 기존 케이스에는 **사유 입력 단계만 추가**했다(기존 단언 원문 유지).
- `field_screen.spec.ts` TC-FR-FIELD-01-05-E2E 실패 경로: 주소 입력 후 `변경 사유` 입력 한 줄 추가(500 안내 단언 불변).
- 같은 파일 TC-FR-FIELD-05-04-E2E: 필지명 수정 뒤 `변경 사유` 입력 추가(`field_code` 미포함 단언 불변).
- 같은 파일 TC-FR-FIELD-04-11-E2E: 계약 수정에 `변경 사유` 입력 추가. **PATCH 본문 단언만 변경**: 원문 `{ is_renewed: false, contract_end_date: '2031-03-31' }` → `{ …, reason: '계약 연장' }`(본문에 reason이 실리는 것이 이 WO의 요구).
- `cycle_screen.spec.ts` TC-FR-CYCLE-07-06-E2E: 목표수익 비우기 수정은 사유 없이 저장하던 흐름 → 먼저 빈 사유가 차단됨을 단언(`수정 사유를 입력해 주세요.`, aria-invalid, 이전 요청 본문 그대로)한 뒤 사유 입력. 본문 원문 `{ target_revenue_amount: null }` → `{ target_revenue_amount: null, reason: '목표 미설정으로 전환' }`.
- `unit/field/rules.test.ts` '가 수정 모드…' 케이스: `validateFieldForm(f,'edit')` → `validateFieldForm(f,'edit',field())`(바뀐 게 없으면 사유 불요, 호출이 편집 대상 레코드를 넘김; 단언 값 불변).

## ④ 신규 케이스 (같은 TC-ID 재사용 + 접미사)
- E2E: 필지 수정 사유 필수·차단·본문 `{name, reason(trim)}`, 임대차 수정 사유 입력란·차단·본문 reason, 서버 400 사유 필드 옆 표시(3건×2 프로젝트).
- 단위: 필지·임대차·작형 사유 필수 3건. 중복 제출 증명 E2E 5건×2 프로젝트(dup_submit.spec.ts).

## ⑤ 실행 증거
| 항목 | 파일 | 결과 |
|---|---|---|
| 선실패 E2E | `reports/junit-first-WO-437.xml` | 구현 5개 파일을 작업 트리 밖에 백업해 HEAD 원본으로 임시 대체하고 실행: 8 실패(필지 수정·임대차 수정(신규)·임대차 흐름·작형 흐름 ×2 프로젝트), 중복 제출 증명 5건·서버400 표시 1건은 원래 통과(증명만). 이후 복원 |
| 선실패 단위 | `reports/junit-first-WO-437-unit.xml` | 3 실패 |
| 단위 | `reports/junit-WO-437-unit.xml` | 1,042 통과(1,039+3) |
| 전체 E2E(데스크톱+모바일, PW_PORT 5191, 워커 3) | `reports/junit-WO-437-full.xml`, 로그 `reports/WO-437-full.log` | 3,080 통과, 4 skip(기존 1 + WO-503/505의 사유 기록 NFR skip 3), 0 실패. 메뉴 30/30 포함. 기존 케이스 감소 0(WO-434 기준 3,077 통과) |
| typecheck | — | frontend tsc 0 오류. 테스트 tsc는 타 WO 파일(`e2e/nfr/*`, `smoke_w5_chain.real.ts`)의 `node:*` 타입 TS2591·nfr_work_input_time TS2559만(본 WO 변경 파일 오류 0, 사전 존재) |
| build | — | 성공 |
| 실백엔드 | — | 미실행(보정 대상 없음, 위 ①) |

## ⑥ 한계·인계
- 자기보고, qa 미검증. matrix/test_cases 미수정(규칙). FR-FIELD-01·04, FR-CYCLE-07, FR-PLAN-02 Evidence는 총괄 몫.
- 현장작업자는 위 4개 폼을 쓰지 않음(권한 없음), 금액 필드 영향 없음.
- 사유 검사를 '바뀐 내용이 있을 때만'으로 한 것은 권장안 판단(바뀐 게 없으면 요청 자체가 없음). 모든 경우 필수로 바꾸려면 validate 함수의 changed 판정만 제거하면 된다.
- 서버 측 등록 중복 방지(Idempotency-Key 확장)는 설계 후속으로 미변경.
