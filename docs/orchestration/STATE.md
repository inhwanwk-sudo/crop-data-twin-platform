# STATE — 구현 단계 진행 상태

마지막 갱신: 2026-11-18 (계획 작성 시점) · 갱신 담당: 메인 세션(WO 상태 변경마다) · 이 문서만 읽어도 재개할 수 있게 쓴다.

## 0. 상시 운영 규칙(사용자 지시 2026-11-19)

구현 중 사용자 승인이 필요한 사안은 메인 세션이 **PENDING_DECISIONS.md의 권장안으로 자동 승인**하고 사용자에게 묻지 않는다. 모든 구현 완료 후 결과만 보고한다. 하드 제약 유지: 운영 farm_db public 쓰기·DDL 금지(DDL 19·20 운영 적용은 Gate 5), 푸시는 요청 시에만, 비밀·개인정보 비기록, 결정은 ADR/BMD 먼저. 자동 승인한 항목은 §4에 '자동 승인(권장안)'으로 기록한다.

## 1. 한 줄 상태

**Gate 4 시작·마스터 플랜 승인 완료(2026-11-18). 현재 웨이브: W0. 발행된 WO: 12건(WO-000~010, 019; `wo/`). 즉시 실행 가능: WO-000(ready). 구현된 코드: 없음.**

## 2. 재개 방법 (세션이 끊긴 뒤)

1. `CLAUDE.md`를 읽는다(프로젝트 규칙: 결정은 ADR/BMD가 먼저, 설계 문서는 최신 버전만). 인계 문서 `HANDOFF.md`가 있으면 그 다음에 읽는다(규약: `HANDOFF_PROTOCOL.md`).
2. 이 문서(`STATE.md`)의 §3 다음 행동과 §6 WO 상태 표에서 `ready`/`running`/`submitted` 상태를 확인한다.
3. `PENDING_DECISIONS.md`에서 사용자 답변이 온 PD 항목을 확인하고, 답이 온 항목에 걸린 WO를 `blocked`→`ready`로 바꾼다.
4. `MASTER_PLAN.md`의 해당 WO 행(선행·경로·TC)과 `wo/WO-###.md`(발행된 경우), `results/RESULT-WO-###.md`(제출된 경우)를 읽는다.
5. WO 파일이 없으면 planner(product-planning-manager)에게 해당 웨이브의 WO 발행을 요청한다. WO가 있으면 담당 에이전트를 호출한다(진행 중이던 WO는 `## 진행 로그`를 읽고 같은 WO로 재호출). 서브에이전트는 서로 호출할 수 없다.
6. 결과서가 오면 qa-engineer에게 독립 검증을 맡기고, 통과 시 상태를 `verified`→`done`으로 바꾼다. 매트릭스는 qa만 갱신한다.
7. 사용자 보고 시점(웨이브 시작·종료·막힘·3회 FAIL·최종 완료)이 아니면 보고하지 않는다.

## 3. 다음 행동

(2026-11-20 갱신) W1은 게이트 조건부 PASS·W1 커밋 96246b1(Done 36 FR), 후속 WO-105b·111c 진행. **W2 WO 21건(WO-201~211, 216, 221~229)은 `wo/`에 발행 완료**, 모두 W1 후속(WO-105b·111c) 완료가 선행. 동시 실행은 3개 이내.

| # | 담당 | 행동 | 선행 |
|---|---|---|---|
| 1 | 메인 세션 | **ADR-0173(DDL 25: 알림 재시도 열·중복 방지 유일 제약·동기화 유일 제약·인덱스) 등록**(`ADR-0173_draft.md` → DECISIONS.md, 자동 승인) 후 `database/ddl/025_draft_adr0173.sql` 작성·임시 스키마 검증(운영 적용은 Gate 5) — WO-211 선행(WO-204는 DDL 있으면 유일 제약 활용). `work_plan` 예정일 열 이름 대조 | — |
| 2 | 메인 세션 | `pywebpush` 설치 승인·설치(PD-03: W2 직전, WO-211에서 인터페이스+스텁이면 없어도 진행), 개발용 VAPID 키 쌍 로컬 생성(`.env` 변수 이름만: `VAPID_PUBLIC_KEY`·`VAPID_PRIVATE_KEY`·`VAPID_SUBJECT`) | WO-211 전 |
| 3 | backend-developer | 단계 1 WO-201 → 단계 2 WO-202 → 단계 3 WO-203 ∥ WO-211 | W1 후속 완료 |
| 4 | backend-developer | 단계 4 WO-204 ∥ WO-205 ∥ WO-207 → 단계 5 WO-206 ∥ WO-208 ∥ WO-210 → 단계 6 WO-209 | 3 |
| 5 | qa-engineer | WO-216(BE 독립 검증 + PD-17 재지정 + 하네스 등록) | 4 |
| 6 | frontend-developer | 단계 8a WO-221 ∥ 222 ∥ 223 → 8b WO-224 ∥ 225 ∥ 226 → 8c WO-227 ∥ 228 (`PW_PORT` 분리) | 5 |
| 7 | qa-engineer | WO-229(W2 게이트) → 메인 세션 웨이브 종료 커밋 | 6 |
| 8 | 메인 세션 | W3 발행 요청(planner). W3 전: 금전·승인 WO용 `IdempotentRoute`·`require_operational_account` 지침 재확인 | WO-229 |

## 4. 결정 대기 현황

PD-01~05·11·20·21 응답, PD-19 잠정 적용(권장안), 나머지 미응답. 목록·선택지·권장안은 `PENDING_DECISIONS.md`. 답이 오면 이 표를 갱신한다.

| PD | 상태 | 답변 요약 | 반영한 WO |
|---|---|---|---|
| PD-01 | 응답 | 승인 | |
| PD-02 | 응답 | 로컬 PostgreSQL 15.18 사용(Docker 없음). 슈퍼유저 불필요(임시 스키마 방식) | WO-000·001 |
| PD-03 | 응답 | 묶음 설치 승인(W0·W1 필요분부터) | |
| PD-04 | 응답 | DDL 파일 러너 | |
| PD-05 | 응답 | 웨이브 종료마다 커밋 허용(푸시는 요청 시에만) | |
| PD-06 | 미응답 | | |
| PD-07 | 미응답 | | |
| PD-08 | 미응답 | | |
| PD-09 | 미응답 | | |
| PD-10 | 미응답 | | |
| PD-11 | 응답 | field_assignment 보조 구현(필지 WO) | |
| PD-12 | 미응답 | | |
| PD-13 | 미응답 | | |
| PD-14 | 미응답 | | |
| PD-15 | 미응답 | | |
| PD-16 | 미응답 | | |
| PD-17 | 미응답 | | |
| PD-18 | 미응답 | | |
| PD-19 | 잠정 | 잠정: 권장안(1) 적용 — tests/ 최상위, reports/junit-*.xml. 사용자 미응답, 이의 시 변경 | |
| PD-20 | 응답 | 화면설계 명세서 기준, 와이어프레임은 필요 화면만 로컬에 내려받아 참고 | |
| PD-21 | 응답(2026-11-18) | 기존 farm_db 사용, 테스트 격리는 farm_db 내 임시 스키마 test_<난수>, public 데이터 읽기·쓰기 금지, DDL19는 임시 스키마에만(public 적용은 Gate 5 별도 승인). 이전 잠정안(farm_dev/farm_test_*) 폐기 | WO-000·001·005·006·007·008·019 수정 반영 |


### 4-1. 자동 승인 기록(사용자 지시 2026-11-19: 권장안으로 모두 승인, 구현 완료 전 문의 금지)

| PD | 자동 승인 내용(권장안) |
|---|---|
| PD-06 | 권장 1: 구현은 DDL을 따름, 명세 표기 정정은 설계 담당 후속(이 계획은 명세 미수정) |
| PD-07 | 권장 1: 불일치는 RESULT에 보고, 정정은 qa-engineer가 사유 기록 후 test_cases.csv 반영 |
| PD-08 | 권장 1: FR-LABOR-07 대상 = POST /work-logs/{id}/labor, PATCH /labor-usages/{id} |
| PD-09 | recalculate는 (a) FR-PROFIT-01 보조 구현(PROFIT_VIEW), feedback은 (a) 제외, 조회성 API는 소속 FR WO에 포함 |
| PD-10 | 권장 1: 미연결 화면 2건은 연결 FR 확인 전 구현 보류, 매핑은 후속 |
| PD-11 | field_assignment 보조 구현(사용자 확정 2026-11-18). 나머지 미연결 테이블은 구현 금지 |
| PD-12 | 권장 1: 외부 연동은 인터페이스+스텁, 실연동은 Gate 5 수동 점검 |
| PD-13 | ADR-0158(OpenRouter)은 W4 시작 전 초안대로 Accepted 처리(권장), 키 없이 스텁 폴백 |
| PD-14 | 권장 1: Core 검증 후 Extended, Core는 NULL-safe |
| PD-15 | 권장 1: 잠정값은 '잠정' 표시 유지 |
| PD-16 | 권장 2: 첫 코드 생성 후 에이전트 정의 문구를 한 번에 갱신(W0 종료 시) |
| PD-17 | 권장 1: qa가 사유 기록 후 골격 케이스 화면·역할 재지정 |
| PD-18 | 권장 1: NFR 측정 환경은 로컬, 실기기 수동 점검표 ops_checks/ |
| PD-19·20·21 | 잠정안/사용자 확정안 유지 |
| PD-22·23 | ADR-0159로 해소(DDL 20, 하이픈 금지) |
| PD-28 | 권장 1: ADR-0164(DDL 21 `phone_otp`) 등록·적용(임시 스키마) 후 WO-103 시작 |
| PD-29 | 권장: ADR-0164의 `audit_log.entity_ref`(W2 WO-201 전) |
| PD-30 | 권장: 필지코드 `A01`~`Z99` 서버 채번, 하이픈 금지 |
| PD-31 | 권장: `GET /farm-businesses`·`GET /users` 전역은 `primary_role_code=SYS_ADMIN` 판정, 새 Permission 코드 없음 |
| PD-33 | 권장: 모듈 간 의존은 선행 모듈의 공개 서비스 함수(`__all__`)만 |
| PD-34 | 권장: ADR-0173(DDL 25) 등록·임시 스키마 검증, WO-211 선행 |
| PD-35 | 권장: SCR-HOME-M-01=WO-222 소유, 모바일 라우트 `/m/work/new`·`/m/work/conflicts`, 공유 파일 한정 예외(201 cancel.py, 211 worker, 221 field 어댑터) |
| PD-36 | 권장: 푸시 구독 UI 보류(PD-10) — 실사용 푸시 미동작 한계 기록, 구독 UI 요구 케이스는 정지·보고 |
| PD-37 | 권장: 라우트 린터 허용 목록·World.ids는 qa가 WO-216에서 등록 |
| PD-32 | 권장: 화면 소유 분할(WO-111/112/117) + 계정 탭 확장 지점(WO-112→115), SCR-ACCOUNT-04-M 보류(PD-10) |
| 사후 승인 | uvicorn, 요약 RESULT 증거 보존, 401 코드(ADR-0160) |

## 5. 웨이브 상태

| 웨이브 | 상태 | 완료 FR / 계획 FR | 통과 TC | 비고 |
|---|---|---|---|---|
| W0 기반 | 대기(WO 발행 준비) | 0 / 1 | 0 / BE 26·FE 3·DB 11 | |
| W1 계정·기준정보·필지·동의 | 계획됨 | 0 / 39 | 0 / BE 275·FE 85 | |
| W2 작형·작업계획·작업일지·자재·인력·장비 | 계획됨 | 0 / 42 | 0 / BE 257·FE 109 | |
| W3 비용·수확·판매·정산·손익·마감 (Core 완결) | 계획됨 | 0 / 44 | 0 / BE 276·FE 99 | |
| W4 Extended | 계획됨 | 0 / 29 | 0 / BE 229·FE 83 | |
| W5 통합·비기능·전수 감사 | 계획됨 | 0 / 2 | 0 / BE 94·FE 4·NFR 19 | |

매트릭스 현황(2026-11-18): MVP 157 FR 전부 BE·FE Not Started, Overall Done 0. 실행 증거가 있는 DB 검증 0/11.

## 6. WO 상태

상태 값: `planned`, `blocked(PD-xx)`, `ready`, `issued`, `running`, `submitted`, `verified`, `done`, `failed(n)`. 지금은 전부 `planned` 또는 `blocked`이며 WO 파일(`wo/`)은 없다. "막힘"은 이미 알려진 PD 의존이다(해당 PD가 풀리면 `planned`).

| WO | 웨이브 | 담당 | 제목 | 선행 | 상태 | 막힘 | RESULT | 커밋 |
|---|---|---|---|---|---|---|---|---|
| WO-000 | W0 | BE | 환경 구축·저장소 기준선(.gitignore, 잠금 파일, 도구 설치, 환경 점검  | — | done (check_env 32/32, 메인 세션 재실행 확인) | | | |
| WO-001 | W0 | BE | DB 실적용 검증 | WO-000 | done (TC-DB-01~11 통과 39건, 메인 세션 재실행 73 passed, public 77·고아 0) | | | |
| WO-002 | W0 | BE | 백엔드 스캐폴딩 | WO-001 | issued — 선행 대기(WO-001) | | | |
| WO-003 | W0 | BE | 인증 코어 | WO-002 | issued — 선행 대기(WO-002) | | | |
| WO-004 | W0 | BE | 권한 미들웨어 | WO-003 | issued — 선행 대기(WO-003) | | | |
| WO-005 | W0 | BE | 공통 기반 | WO-004 | issued — 선행 대기(WO-004) | | | |
| WO-006 | W0 | BE | Idempotency-Key 미들웨어(DDL 19), 같은 키·다른 본문·처리 중  | WO-005 | issued — 선행 대기(WO-005) | | | |
| WO-007 | W0 | BE | 파일 저장·GET /files/{file_id}(사진 3테이블 조회·권한 검사·취소 | WO-005 | issued — 선행 대기(WO-005) | | | |
| WO-008 | W0 | FE | 프런트 스캐폴딩 | WO-002 | done (vitest 56 passed·build·typecheck 메인 재실행 확인) | | | |
| WO-009 | W0 | BE | 메뉴 내비게이션 API | WO-004 | issued — 선행 대기(WO-004) | | | |
| WO-010 | W0 | FE | 프런트 셸·Sidebar(nav_menu 연동)·SCR-MENU-01(메뉴 관리) | WO-008, WO-009 | issued — 선행 대기(WO-008, WO-009) | | | |
| WO-019 | W0 | QA | W0 게이트 | WO-006, WO-007, WO-010 | issued — 선행 대기(WO-006, WO-007, WO-010) | | | |
| WO-101 | W1 | BE | 기준정보 | WO-005, WO-019 | issued — 선행 대기(WO-019 PASS) | | | |
| WO-102 | W1 | BE | 품종(신뢰등급)·외부데이터 소스 등록·기준정보 이력 | WO-101, WO-019 | issued — 선행 대기(WO-101) | | | |
| WO-103 | W1 | BE | 가입·휴대폰 OTP·위탁 고지·OTP 사업자 관리·임시 비밀번호·잠금 해제·사용자  | WO-005, WO-019 | issued — blocked(ADR-0164 DDL 21 + WO-019 PASS) | | | |
| WO-104 | W1 | BE | 영농경영계정·구성원·역할 부여/회수·준비계정 전환·외부식별정보 조회(마스킹+접근 기 | WO-005, WO-019 | issued — 선행 대기(WO-019 PASS) | | | |
| WO-105 | W1 | BE | 자격검증 | WO-104 | issued — 선행 대기(WO-104) | | | |
| WO-106 | W1 | BE | 사용자 초대 | WO-104 | issued — 선행 대기(WO-104) | | | |
| WO-107 | W1 | BE | 필지·재배구획·임대차·소유자 변경·필지 배정(field_assignment) | WO-104 | issued — 선행 대기(WO-104) [PD-11 승인] | | | |
| WO-108 | W1 | BE | 농가 데이터 이용 정책·동의 기록·철회(불변 기록) | WO-104 | issued — 선행 대기(WO-104) | | | |
| WO-116 | W1 | QA | W1 백엔드 독립 검증(qa 증분 재실행·PERM/STATE 보강) | WO-101, WO-102, WO-103, WO-104, WO-105, WO-106, WO-107, WO-108 | issued — 선행 대기(WO-101~108) | | | |
| WO-111 | W1 | FE | 로그인·가입·OTP·사용자 계정 관리·역할/권한 화면 | WO-116, WO-019, WO-103 | issued — 선행 대기(WO-116, WO-103) | | | |
| WO-112 | W1 | FE | 영농경영계정·구성원·역할·자격검증·준비계정 전환 화면 | WO-116, WO-019, WO-104, WO-105, WO-107 | issued — 선행 대기(WO-116, WO-104·105·107) | | | |
| WO-117 | W1 | FE | 사용자 초대 발송·수락 화면(PC·모바일) | WO-116, WO-019, WO-106 | issued — 선행 대기(WO-116, WO-106) | | | |
| WO-113 | W1 | FE | 기준정보 화면(코드·작물/품종·작업코드·외부데이터 소스) | WO-116, WO-019, WO-101, WO-102 | issued — 선행 대기(WO-116, WO-101·102) | | | |
| WO-114 | W1 | FE | 필지·구획·임대차 화면 | WO-116, WO-019, WO-107 | issued — 선행 대기(WO-116, WO-107) | | | |
| WO-115 | W1 | FE | 데이터 이용·동의 화면 | WO-116, WO-019, WO-108, WO-112 | issued — 선행 대기(WO-116, WO-108, WO-112) | | | |
| WO-119 | W1 | QA | W1 게이트 | WO-111, WO-112, WO-113, WO-114, WO-115, WO-117 | issued — 선행 대기(WO-111~115, 117) | | | |
| WO-201 | W2 | BE | 작형 | WO-107, WO-102, WO-101, WO-105b, WO-111c | issued — 선행 대기(W1 후속 WO-105b·111c) | | | |
| WO-202 | W2 | BE | 작업계획 | WO-201 | issued — 선행 대기(WO-201) | | | |
| WO-203 | W2 | BE | 작업일지 기본 | WO-202 | issued — 선행 대기(WO-202) | | | |
| WO-204 | W2 | BE | 오프라인 동기화 | WO-203 | issued — 선행 대기(WO-203) | | | |
| WO-205 | W2 | BE | 자재 투입 | WO-203 | issued — 선행 대기(WO-203) | | | |
| WO-206 | W2 | BE | 자재 재고·안전재고·자재비 요약(실거래/표준단가) | WO-205 | issued — 선행 대기(WO-205) | | | |
| WO-207 | W2 | BE | 인력 투입·표준일당(유효기간 버전)·현금/경영원가 이중 산출·일당/도급 | WO-203 | issued — 선행 대기(WO-203) | | | |
| WO-208 | W2 | BE | 장비 투입·장비비 계산·수정 연쇄(장비 분류 코드 사용) | WO-203 | issued — 선행 대기(WO-203) | | | |
| WO-209 | W2 | BE | 작업일지 정정·취소·수정이력·충돌 해결 + 투입→비용 자동 귀속(COST-02) | WO-205, WO-207, WO-208 | issued — 선행 대기(WO-205·207·208) | | | |
| WO-210 | W2 | BE | 작업일지 사진 | WO-203, WO-007 | issued — 선행 대기(WO-203, WO-007) | | | |
| WO-211 | W2 | BE | 알림함·웹 푸시 구독·VAPID·지연 작업계획 알림(스케줄러) | WO-007, WO-202, WO-105b, WO-111c | issued — blocked(ADR-0173 DDL 25 + W1 후속) | | | |
| WO-216 | W2 | QA | W2 백엔드 독립 검증(증분) | WO-201, WO-202, WO-203, WO-204, WO-205, WO-206, WO-207, WO-208, WO-209, WO-210, WO-211 | issued — 선행 대기(WO-201~211) | | | |
| WO-221 | W2 | FE | 작형 화면 | WO-216, WO-119, WO-201 | issued — 선행 대기(WO-216, WO-201) | | | |
| WO-222 | W2 | FE | 작업계획 화면(캘린더·재할당) + 계획 대비 실적 | WO-216, WO-119, WO-202, WO-203 | issued — 선행 대기(WO-216, WO-202·203) | | | |
| WO-223 | W2 | FE | 모바일 작업일지 빠른입력 + 오프라인 큐(IndexedDB)·충돌 확인 + 모바일  | WO-216, WO-119, WO-203, WO-204, WO-205, WO-207, WO-208, WO-210 | issued — 선행 대기(WO-216, WO-203·204·205·207·208·210) | | | |
| WO-224 | W2 | FE | 작업일지 PC 조회·정정·이력·사진 검토 | WO-216, WO-119, WO-209, WO-210 | issued — 선행 대기(WO-216, WO-209·210) | | | |
| WO-225 | W2 | FE | 자재 화면(재고·안전재고·투입) | WO-216, WO-119, WO-205, WO-206, WO-209 | issued — 선행 대기(WO-216, WO-205·206·209) | | | |
| WO-226 | W2 | FE | 인력 화면(표준일당·투입) | WO-216, WO-119, WO-207 | issued — 선행 대기(WO-216, WO-207) | | | |
| WO-228 | W2 | FE | 장비 화면(사용이력·비용 현황) | WO-216, WO-119, WO-208 | issued — 선행 대기(WO-216, WO-208) | | | |
| WO-227 | W2 | FE | 알림함·푸시 구독 UI | WO-216, WO-119, WO-211 | issued — 선행 대기(WO-216, WO-211) | | | |
| WO-229 | W2 | QA | W2 게이트 | WO-221, WO-222, WO-223, WO-224, WO-225, WO-226, WO-227, WO-228 | issued — 선행 대기(WO-221~228) | | | |
| WO-301 | W3 | BE | 비용 | WO-209 | planned | | | |
| WO-302 | W3 | BE | 공동비용 배분·재배분·보조금 3유형·보조금 유형 분류 | WO-301, WO-006 | planned | | | |
| WO-303 | W3 | BE | 수확 | WO-203 | planned | | | |
| WO-304 | W3 | BE | 판매 | WO-303, WO-006 | planned | | | |
| WO-305 | W3 | BE | 판매 확정(분리 승인 1단계)·승인 대기 통합 조회·채널별 비교 | WO-304 | planned | | | |
| WO-306 | W3 | BE | 정산 | WO-305 | planned | | | |
| WO-307 | W3 | BE | 입금 기록·미수금·입금 정정/취소 | WO-306 | planned | | | |
| WO-308 | W3 | BE | 손익 | WO-302, WO-307, WO-303 | planned | | | |
| WO-309 | W3 | BE | 상향 집계·역할별 대시보드(대표/관리자/현장작업자) | WO-308 | planned | | | |
| WO-310 | W3 | BE | 월마감·시즌마감·재오픈 요청/승인 + 마감 잠금 전수(작업·투입·비용·판매·정산·입 | WO-307, WO-301, WO-006 | planned | | | |
| WO-311 | W3 | BE | 횡단 권한 완결 | WO-306, WO-309, WO-310 | planned | | | |
| WO-316 | W3 | QA | W3 백엔드 독립 검증(증분) + Core 교차 의존 NULL-safe 점검(Ext | WO-301, WO-302, WO-303, WO-304, WO-305, WO-306, WO-307, WO-308, WO-309, WO-310, WO-311 | planned | | | |
| WO-321 | W3 | FE | 비용 화면(조회·등록·배분·보조금) | WO-316, WO-229, WO-301, WO-302 | planned | | | |
| WO-322 | W3 | FE | 수확 화면(PC·모바일) | WO-316, WO-229, WO-303 | planned | | | |
| WO-323 | W3 | FE | 판매 화면(등록·목록/확정·채널 비교) | WO-316, WO-229, WO-304, WO-305 | planned | | | |
| WO-324 | W3 | FE | 정산·입금 화면 | WO-316, WO-229, WO-306, WO-307 | planned | | | |
| WO-325 | W3 | FE | 손익 상세·관리자 홈 대시보드·역할별 홈 | WO-316, WO-229, WO-308, WO-309 | planned | | | |
| WO-326 | W3 | FE | 월마감·시즌마감·재오픈 화면 + 마감 거부 안내 UX | WO-316, WO-229, WO-310 | planned | | | |
| WO-327 | W3 | FE | 횡단 권한 FE 완결(민감정보 비노출·분리 승인·별도 권한 UI) | WO-316, WO-229, WO-311, WO-323, WO-324 | planned | | | |
| WO-329 | W3 | QA | W3 게이트 | WO-321, WO-322, WO-323, WO-324, WO-325, WO-326, WO-327 | planned | | | |
| WO-401 | W4 | BE | 생육조사 | WO-329 | planned | | | |
| WO-402 | W4 | BE | 병해충 발생 기록·분류 코드·사진 | WO-329 | planned | | | |
| WO-403 | W4 | AI | AI 병해충 조언 | WO-402 | blocked(PD-13) | | | |
| WO-404 | W4 | BE | 재해 기록·손실 연계·분류 코드·증빙 사진 | WO-329 | planned | | | |
| WO-405 | W4 | BE | 품질검사·등급 체계·상품화율/불량률·분류 코드 | WO-329 | planned | | | |
| WO-406 | W4 | BE | 품질등급 변경 이력·승인(요청자≠승인자) | WO-405 | planned | | | |
| WO-407 | W4 | BE | 저장 로트·재고 사건·손실 연계 | WO-329 | planned | | | |
| WO-408 | W4 | BE | 폐기 증빙·승인 | WO-407 | planned | | | |
| WO-409 | W4 | BE | 로트 배분 판매·FIFO 제안 | WO-407 | planned | | | |
| WO-410 | W4 | BE | 외부데이터 출처·라이선스 표시(수동 입력 전제) | WO-329 | planned | | | |
| WO-411 | W4 | BE | 시장위험 기록·판매 의사결정·위험 알림(수동 가격) | WO-410 | planned | | | |
| WO-416 | W4 | QA | W4 백엔드 독립 검증(증분) | WO-401, WO-402, WO-403, WO-404, WO-405, WO-406, WO-407, WO-408, WO-409, WO-410, WO-411 | planned | | | |
| WO-421 | W4 | FE | 생육조사 화면(PC·모바일·요약) | WO-416, WO-401 | planned | | | |
| WO-422 | W4 | FE | 병해충·AI 조언 화면(면책·신뢰도 상시 표시) | WO-416, WO-402, WO-403 | planned | | | |
| WO-423 | W4 | FE | 재해 화면 | WO-416, WO-404 | planned | | | |
| WO-424 | W4 | FE | 품질 화면(검사·등급 변경 승인) | WO-416, WO-405, WO-406 | planned | | | |
| WO-425 | W4 | FE | 저장·폐기 화면(PC·모바일) | WO-416, WO-407, WO-408 | planned | | | |
| WO-426 | W4 | FE | 로트 배분 판매 화면 | WO-416, WO-409 | planned | | | |
| WO-427 | W4 | FE | 외부데이터 출처 표시·시장위험 화면 | WO-416, WO-410, WO-411 | planned | | | |
| WO-429 | W4 | QA | W4 게이트 | WO-421, WO-422, WO-423, WO-424, WO-425, WO-426, WO-427 | planned | | | |
| WO-501 | W5 | QA | 삭제 금지 전수·정정/취소 사유 전수(전 엔드포인트 파라미터화 테스트) | WO-429 | planned | | | |
| WO-502 | W5 | FE | 삭제 금지·사유 입력 화면 규약 전수(모든 정정/취소 화면) | WO-501 | planned | | | |
| WO-503 | W5 | QA | 핵심 스모크 E2E 5 시나리오 전수·위험 기반 회귀(마감·분리 승인·멱등·오프라인 | WO-429 | planned | | | |
| WO-504 | W5 | QA | NFR 성능·부하(PERF 5, LOAD 1) | WO-429 | blocked(PD-18) | | | |
| WO-505 | W5 | QA | NFR 보안·운영·UX·E2E(SEC 4, OPS 5, UX 1, E2E 3) | WO-429 | blocked(PD-18) | | | |
| WO-506 | W5 | QA | 매트릭스 전수 감사·최종 보고(157 FR Overall, 결함 목록, 릴리스 게이 | WO-501, WO-502, WO-503, WO-504, WO-505 | planned | | | |

모든 WO는 추가로 **Gate 4 시작 승인**을 선행 조건으로 갖는다(위 표의 `planned`는 승인 후 `ready`가 된다).

## 7. 열린 설계 공백·불일치 (계획 단계 발견분. 이후 RESULT에서 올라온 것은 PENDING_DECISIONS.md에 PD-22부터 추가하고 구현 결함은 DEFECTS.md에 기록한다)

| # | 발견 WO | 내용 | 근거 | 처리 상태 |
|---|---|---|---|---|
| 1 | 계획 | FR-AUTH-26 API 명세 `user` ↔ DDL `app_user`, §0 로그인 "휴대폰번호" 문구 | PD-06 | 사용자 답변 대기 |
| 2 | 계획 | TC-FR-PLAN-02-12(400) ↔ API 명세(422), TC-FR-AUTH-16-04(70개) ↔ Permission v1.12(71개) | PD-07 | 답변 대기 |
| 3 | 계획 | field_assignment 엔드포인트가 API 명세 변경 이력에만 있고 FR 연결이 없음 | PD-11 | 답변 대기 |
| 4 | 계획 | FE 골격 케이스가 폐지 화면(SCR-ACCOUNT-02)·부적합 화면을 가리킴 | PD-17 | 답변 대기 |

## 8. 결정·변경 로그

| 날짜 | 내용 |
|---|---|
| 2026-11-18 | 계획 문서 초안 작성(MASTER_PLAN, PENDING_DECISIONS, STATE, ADR-0158 초안). 코드·WO 없음. |
| 2026-11-18 | 사용자 결정으로 DB 전략 변경(farm_db + 임시 스키마 test_<난수>, farm_dev 폐기). W0 WO 파일 수정 반영. |
| 2026-11-18 | Gate 4·마스터 플랜 승인. W0 WO 12건 발행(`wo/WO-000~010,019.md`). WO-000 ready, 나머지 선행 대기. |

## 9. 파일 위치

- 계획: `docs/orchestration/MASTER_PLAN.md` / 결정 대기: `PENDING_DECISIONS.md` / ADR 초안: `ADR-0158_draft.md`
- WO(승인 후 발행): `docs/orchestration/wo/WO-###.md` / 결과서: `docs/orchestration/results/RESULT-WO-###.md`
- 인계·기록: `HANDOFF_PROTOCOL.md`(규약), `HANDOFF.md`(인계 시 작성), `WORKLOG.md`(진행 이력), `DEFECTS.md`(결함)
- 매트릭스(SSOT, qa만 상태 갱신): `docs/traceability/matrix.csv`, 케이스: `docs/traceability/test_cases.csv`, 도구: `scripts/trace_check.py`, `scripts/trace_render.py`


## 후속 반영 메모(자동 승인, 2026-11-19)
- WO-008 보고: 로그인 응답 형식·현재 사용자 조회 엔드포인트·오프라인/일반 오류 문구·WCAG 등급은 명세에 없음 → WO-003 계약(실제 응답)에 프런트를 맞추고(WO-009/010에서 연동), WCAG 2.1 AA를 목표로 채택, 임시 문구는 잠정 표시 유지. 와이어프레임 export 없음 → 명세서 기준(PD-20). vue-tsc·happy-dom은 미승인 상태로 설치하지 않음(.vue 로직은 .ts 분리 유지).

## 후속 반영 메모 2 (자동 승인, 2026-11-19)
- WO-003: QA 조건부 PASS(케이스 01~05·09·10 통과). TC-FR-AUTH-13-06은 PD-24 권장안대로 qa가 재정의(검증은 WO-004 이후), 인증 API 계약은 ADR-0161로 확정.
- QA 결함 처리 방침(권장안): QA-D-001(프록시 뒤 IP 요청 제한) → Gate 5 전 X-Forwarded-For 규칙 ADR 작성(W5 WO-505 시 처리), QA-D-002(423이 계정 존재 노출) → 명세 준수로 수용, 수용 사유를 W5 감사에서 ADR로 기록, QA-D-003 → WO-004에서 처리, QA-D-004 → WO-004에서 재확인.

## 후속 반영 메모 3 (자동 승인, 2026-11-19)
- WO-004: 43/45 통과, TC-FR-AUTH-16-04 실패(시드 71개 vs 케이스 70개 = PD-07 승인분 + AUTH_ROLE_GRANT만 domain/action 코드 불일치). 방침(권장안): DDL 18 시드는 운영 적용분이라 수정하지 않고 qa가 케이스를 71개·예외 1건 명시로 정정(ADR-0155 §2, 사유 기록). 
- 설계 공백 자동 승인: SYS_ADMIN은 농가 범위 소속 우회 없음(보수적), 데이터 범위 의미는 구현 기준, 민감 필드는 구현된 4종, 목록 응답 {"items":[...]}. QA-D-003 기동 시 검증은 WO-005에서 main.py 배선. 로컬 .env에 개발용 JWT_SECRET_KEY 자동 생성(값 비기록, git 제외).

## 후속 반영 메모 4 (자동 승인, 2026-11-19)
- WO-008b(프런트 인증 계약 교체) 완료: 단위 67 통과(메인 재실행 확인), 모의 E2E 21 통과, 실백엔드 로그인 E2E 2건 통과(자기 보고). 새로고침 시 로그아웃(토큰 메모리 보관), refresh 네트워크 실패 시 세션 유지(ADR-0018 오프라인 우선 — 승인), /me 유형 현재 사용자·역할 조회 엔드포인트가 명세에 없음 → W1 SCR-COMMON/ACCOUNT WO 발행 시 설계 공백으로 처리(권장: GET /auth/me 를 ADR로 추가).

## 후속 반영 메모 5 (자동 승인, 2026-11-19)
- WO-005·WO-004b 완료(backend 자기 보고 191 passed, 메인 재실행으로 확인). QA-D-005·006 수정, QA-D-003 기동 배선 완료.
- 설계 공백 자동 승인(권장안): audit_log.entity_id가 UUID라 문자열 PK(crop_cycle) 감사 불가 → 해당 WO(WO-201 작형)에서 ADR + DDL 21(audit_log.entity_ref TEXT 추가)로 처리. action_type은 대문자 코드 형식 검증만, 취소 헬퍼의 updated_at 갱신 승인, 농가 미지정 호출은 가장 제한적 해석 승인.

## 후속 반영 메모 6 (자동 승인, 2026-11-19)
- WO-009(nav_menu API): backend 보고 11/12 케이스 통과, TC-FR-MENU-01-10은 명세·TC-14와 모순 → qa가 재정의(미로그인 401·변경 API 권한 403), TC-15는 시드 26개 기준으로 정정. 구현 기본값 자동 승인: 같은 부모의 활성 menu_key 중복 400, 비활성 항목 수정 409·없는 id 404, 그룹의 screen_prefix·하위의 icon 400, permission_code는 형식만 검사, GET은 permission 필터 없음, 비활성화=is_active false+deactivated_*+감사 CANCEL, 빈 PATCH는 200 no-op, POST 201, 그룹 비활성 시 자식 무전파.

## 후속 반영 메모 7 (자동 승인, 2026-11-19)
- WO-006(Idempotency-Key) 완료(backend 자기 보고 42 passed, 경쟁 테스트 100회 통과; qa 검증 필요). 기본값 자동 승인: 처리 중 행은 48시간 만료까지 재시도 시 409(크래시 복구 단축은 필요 시 별도 ADR, W5 위험 항목), 409 CLOSED_PERIOD만 저장·다른 409 미저장, 재생은 상태·JSON 본문만, request_path는 쿼리 제외, 키는 길이 1~128만 검사. 금전·승인 WO(W3)는 IdempotentRoute 라우터에 §0.5.3 엔드포인트만 둘 것. worker는 03:30 sweep 호출(권한 DELETE 확인). Gate 5: DDL 19 운영 적용 + DELETE 권한.

## 후속 반영 메모 8 (자동 승인, 2026-11-19)
- WO-007(파일·worker) 완료(backend 자기 보고 66 passed; qa 검증 필요). 메인 세션이 worker의 idempotency sweep 연결을 실제 시그니처 `sweep(conn, now)`로 보정. 기본값 자동 승인: HEIC→JPEG 변환 저장(원본 미보관), 413/415는 HTTP_ERROR 코드에 상태 실음, 업로드 형식은 바이트 판정, 파일 소유 검사기는 register_file_owner_check로 각 도메인 WO가 등록(미등록 테이블은 403), observation_photo에 cancelled_at 컬럼 없음 → W4(생육·병해충 사진 취소 필요 시) DDL 21/22 후보로 기록, worker 예약 작업명만 등록.

## 후속 반영 메모 9 (자동 승인, 2026-11-19)
- WO-010(프런트 셸·메뉴) 완료(frontend 자기 보고: vitest 82, E2E 43 통과·1 skip(모바일 전용 44px), 실백엔드 6건, axe 위반 0). 설계 공백 자동 승인: ① 현재 사용자·권한 조회는 ADR-0162 `GET /auth/me`로 확정(WO-003b 구현 후 프런트 탐침 제거), ② SCR-MENU-01 진입은 설계서 대신 TC-12의 보수적 해석(비허용 역할 차단) 채택, ③ nav_menu 시드의 permission_code는 NULL 유지, 각 화면 WO가 라우트 meta.permission으로 숨김, ④ 홈(`/`)을 셸 안으로 이동(frontend features/home/routes.ts withShell 적용, WO-010b로 수행), ⑤ 모바일 드로어·사용중지 메뉴 복구 UI 없음은 RESULT-WO-010 §5 기본값 승인.

## 후속 반영 메모 10 (자동 승인, 2026-11-19)
- WO-003b(`GET /auth/me`, ADR-0162) 완료(backend 자기 보고 18 테스트·전체 353 통과). 설계 공백 자동 승인(PD-26): CONSULTANT(READ_ONLY)는 서버 판정 기준으로 ACCOUNT_CREATE 제외(시드·Permission 매핑표 v1.12는 부여 — 서버 판정이 더 보수적이므로 그대로 두고, Permission 매핑표·시드 정정은 사용자 설계 문서 후속 조치로 기록), user.status는 "ACTIVE" 고정, display_name = app_user.username.
- **사고 기록**: 에이전트가 `git stash`를 실행해 작업 트리가 몇 초간 되돌려졌다가 즉시 pop 복구(메인 세션이 DECISIONS·API 명세·DDL 20·신규 파일 보존 확인). 이후 모든 에이전트 지시에 "작업 트리를 되돌리는 git 명령(stash/checkout/reset/clean 등) 금지"를 포함한다.

## 후속 반영 메모 11 (자동 승인, 2026-11-19)
- qa(WO-006·007·010) 판정: WO-006 조건부 PASS, WO-007 조건부 PASS(수정 권고), WO-010 PASS(자기보고 재현 확인, 실백엔드 E2E는 미재실행). FR-MENU-01 케이스 15건은 JUnit 통과, Evidence(커밋) 전이라 Done 보류. 결함 QA-D-010~018 처리: ADR-0163으로 일괄 결정 → WO-007b(backend)에 지시. QA-D-017은 W4 전 DDL 21. FR-MENU-01 케이스 수 15건(BE 12 + FE 3)이 정답(요청서 16건은 오기).

## 후속 반영 메모 12 (자동 승인, 2026-11-19)
- WO-010b 완료(frontend 자기 보고; 메인 재실행으로 vitest·typecheck·build 확인). 프런트는 /auth/me 기반, 홈은 셸 안, API 클라이언트 단일화. 기본값 자동 승인: 한 농가 두 역할은 어느 한쪽이 허용하면 UI 표시(서버가 최종, W3 분리 승인 화면은 별도 규칙), 소속 없음 안내 문구는 잠정(W1 SCR-ACCOUNT에서 확정), 업무 화면 WO는 access.activeFarmId로 farm_business_id 전달, Windows에서 실백엔드 E2E는 대문자 드라이브 경로(D:\)에서 시작.

## 후속 반영 메모 13 (자동 승인, 2026-11-19)
- WO-007b 완료(backend 보고 372 passed; 메인 재실행 확인). QA-D-010·011·012·013·014·016 수정, 015 문서화, 017 W4 DDL 21. PD-27 자동 승인(권장안): SYS_ADMIN 전역 코드 집합은 NAV_MENU_MANAGE·OTP_PROVIDER_MANAGE·AUTH_ROLE_GRANT·ACCOUNT_UNLOCK 유지, 기준코드(CODE_MASTER_*)·데이터소스(DATA_SOURCE_*) 코드는 W1 해당 WO에서 전역으로 추가, 계정 전역 조회(GET /farm-businesses, /users)는 W1 계정 WO에서 권한 코드 정의, 가입이 primary_role_code를 SYS_ADMIN으로 설정할 수 없다는 테스트를 W1 가입 WO에 포함.
- 잔여 기술 부채: `mypy backend/app` 6~14건(app/db/*, auth/service.py:175) → WO-019에서 정리.

## 후속 반영 메모 14 (자동 승인, 2026-11-19)
- WO-019a 완료(mypy 루트·backend 0건, ruff 통과: 메인 재실행 확인). W1 WO 16건 발행 완료(WO-101~108 BE, 111~115·117 FE, 116·119 QA), 모두 WO-019 PASS가 선행(WO-103은 DDL 21 선행).
- ADR-0164 등록(Accepted)과 `ddl/021_draft_adr0164.sql` 작성(메인 세션): phone_otp, audit_log.entity_ref, observation_photo 취소 열. 임시 스키마에서 78 테이블로 빌드됨. WO-020(backend)이 DB 테스트·core/audit 분기를 갱신. 운영 적용은 Gate 5. PD-28~32 자동 승인(필지코드 A01~Z99 농가 내 순차·하이픈 금지, 전역 조회는 primary_role_code 판정, SCR-ACCOUNT-04-M은 보류).

## 후속 반영 메모 15 (자동 승인, 2026-11-19)
- WO-020(DDL 21 검증·audit 분기) 완료(backend 보고 433 통과; 메인 재실행 수치는 WORKLOG 참조). 설계 공백 자동 승인: audit_log(entity_type, entity_ref) 인덱스는 crop_cycle 감사 조회가 필요한 W2에서 DDL 22 후보로 결정, core/cancel.py pk_value를 UUID|str로 넓히는 일은 작형 취소 WO(W2)에서 수행, DDL 21 케이스 TC-ID 매핑은 qa(WO-019/116)가 카탈로그 정정으로 처리.

## 후속 반영 메모 16 (자동 승인, 2026-11-19)
- WO-019(W0 게이트) qa 조건부 PASS(백엔드 457 통과, 프런트 vitest 101·E2E 77, 라우트 린터·권한 매트릭스 골격·CI 워크플로(미실행)·trace_check 연결, TC-DB-01 정정). W0 커밋 330b80b(푸시 안 함). 매트릭스 Evidence 기록은 W1 게이트(WO-116)의 qa가 커밋 해시로 처리(FR-MENU-01 Done 후보). 결함 QA-D-019(권한 domain_code 6건 불일치, 테스트가 고정)·020(FR-AUTH-16 @trace 추가 — 메인 처리 완료).
- W1 시작: WO-101 ∥ WO-103 ∥ WO-104 (WO-103 선행 DDL 21 충족).

## 후속 반영 메모 17 (자동 승인, 2026-11-19)
- WO-103(가입·OTP·재설정·검색) backend 보고: BE 26케이스 중 23 통과, 26-03·27-05(공개 API에 7역할 403 기대 — 명세와 모순)·28-07 후반(변경 강제 플래그·API 부재). ADR-0165 + DDL 22 초안 + `/auth/password/change` 명세 추가로 28-07은 WO-103b에서 구현. 26-03·27-05 재정의, 28-03·29-02 거부 역할 목록 정정은 qa(WO-116)가 수행. 자동 승인: OTP 확인 후 가입 유효 30분, 일 5회=롤링 24시간, 약관 버전 v1.0 상수, 가입 본문 미정의 필드 400, user_id 소문자·전화 숫자만, SYS_ADMIN 임시비번 발급은 대표자에게만, GET /users 전화 마스킹, 409/422 표준 코드 CONFLICT·UNPROCESSABLE 추가, FE 26-09 중복확인 엔드포인트는 WO-111에서 판단(명세 공백 시 ADR). 운영에서는 스텁 SMS 거부(fail-closed) — 실 발송 어댑터는 Gate 5.

## 후속 반영 메모 18 (자동 승인, 2026-11-19)
- WO-101(기준정보) backend 보고: 대상 52케이스 통과, authz 회귀 1건은 메인이 GLOBAL_CODES 8개로 테스트 갱신(41 통과). ADR-0166 등록: GET 조회는 CODE_MASTER_VIEW(전 역할), 변경은 MANAGE, ?selectable=true 표준, PATCH 누락 필드는 오류 아님, crop 비활성은 POST /crops/{id}/cancel. 케이스 문구 정정(01-05·01-10·01-12·05-02·07-03 PATCH 누락 400, 01-19, 01-22)은 qa(WO-116). A3(참조 중 코드 변경 409)·A7(POST 필수 필드)·A9(cultivation_type 하이픈은 작형 WO 자체 검사) 자동 승인.

## 후속 반영 메모 19 (자동 승인, 2026-11-19)
- WO-104(계정·소속·초대·역할) backend 보고: 대상 41케이스 통과(06-07은 W3 엔드포인트 연결 전 부분 PASS). 케이스↔명세 모순 정정은 qa(WO-116): AUTH-14-02(ACCOUNT_VERIFY는 FO·AM 허용), 23-03(CONSULTANT ACCOUNT_CREATE 서버 거부), 07-07/09-05(SYS_ADMIN은 농가 미지정 전역 조회 허용), 15-01(전환 본문 business_type 정식 4종). tests/qa 하네스(경로 {id} 라우트·소속 없는 최초 생성 라우트 가정) 갱신은 WO-116. WO-104b(core/audit 이벤트 entity_type, state_check core 이전) → WO-105 이어서 수행.
- W3 판매·정산·회계확정·마감 WO(304~311) 지시문에 `require_operational_account` state_check 적용 필수를 반영한다.

## 후속 반영 메모 20 (자동 승인, 2026-11-19)
- WO-103b 완료(backend 보고: 28-07 전체 통과, 26-03·27-05 모순으로 14 테스트 실패 유지→qa 재정의 대기). ADR-0165 §8 보완: 비밀번호 변경은 audit_log만 기록, 변경 후 재로그인, 현재 비밀번호 오류는 로그인 실패와 같은 잠금 계수. 오류 코드 3종을 API 명세 §0.5.2에 반영. 프런트(WO-111)는 PASSWORD_CHANGE_REQUIRED 처리·변경 화면 필요.

## 후속 반영 메모 21 (자동 승인, 2026-11-19)
- WO-101b·102·104b·105 backend 자기 보고 완료. ADR-0167 등록(FIELD_WORKER에 CODE_MASTER_VIEW, DDL 23 초안; ADR-0166과 시드의 불일치 해소), 품종 조회는 CODE_MASTER_VIEW·데이터소스 조회는 DATA_SOURCE_VIEW(FW 제외), 자격검증(WO-105) 가정 자동 승인: 비법인 자기신고(SELF_DECLARATION, JOINT_FARMING_ORG 전용)는 SYS_ADMIN(primary_role_code)만 승인·반려, 일반 검증은 ACCOUNT_VERIFY 보유자(요청자 제외), 자기신고 내용 비저장·중복검증 불가, PD-104(사용자↔자격검증 연결은 audit_log CREATE 행위자로 판정) 권장안 승인. 마스킹 함수 두 곳 중복은 W1 게이트(WO-119) 전 core 통합 후속(WO-105b).
- 케이스 정정 대기(qa WO-116): MASTER-01-01·01-06·01-19·09-01·09-12·02-01·02-10·03-01·03-04·03-08·02-05·09-15, AUTH-26-03·27-05·28-03·29-02·14-02·23-03·07-07·09-05·15-01.

## 후속 반영 메모 22 (자동 승인, 2026-11-19)
- WO-101c 완료(backend 보고: DDL 23 포함 임시 스키마 role_permission 190행, tests/backend/db 45 통과, master_code·variety·data_source 통과). DDL 23 영향으로 auth_me·authz_role_apis(18-05) 기대 갱신(WO-101d). qa(WO-116) 정정 대상 추가: MASTER-06-03·07-08·04-03(FW 허용), 01-19·09-12·02-10, 03-08·03-01·03-04(데이터소스).

## 후속 반영 메모 23 (자동 승인, 2026-11-19)
- WO-108(동의 기록·철회) 완료(backend 보고: 29 TC 통과·73 테스트, 최초 실패 73건 기록). 케이스↔명세 모순: CONSENT-02-04·03-04·04-03의 "사유 누락 400" vs API 명세 §14.1 `reason?` 선택 → 명세 우선(qa 정정, WO-116). 자동 승인 가정: consent_log에 revoked_by·reason 열 없음 → audit_log에서 조회해 processed_by·reason 반환(열 추가는 필요 시 후속 DDL), 중복 부여·미부여 상태 철회는 409 INVALID_STATE_TRANSITION, 철회 후 재부여 허용, 본문의 scope_type·scope_ref_id·terms_version·data_category는 400, 감사 action GRANT/REVOKE/UPDATE, 불변성은 앱 규칙만(DB 트리거 없음), PHYSICAL_AI는 동의 유형으로 거부(BMD-0021), AI 학습 적격 판정은 service 함수로 제공.

## 후속 반영 메모 24 (자동 승인, 2026-11-19)
- WO-106(사용자 초대) 완료(backend 보고: 82 테스트 중 80 통과, 11-05·11-06 문구 모순 2건은 의도적 실패 유지 → qa 정정: 11-05는 빈값·형식 위반만 400, 11-06은 사유 없이 200). 가정 자동 승인(WO-106b 메시지 참조). tests/qa route_lint 허용 목록에 초대 accept/decline 추가(qa WO-116). worker invitation_expiry_sweep 등록은 WO-106b.

## 후속 반영 메모 25 (자동 승인, 2026-11-19)
- WO-107(필지·구획·임대차·소유자 변경·배정) 완료(backend 보고: 44 TC 전부·111 테스트 통과, 최초 실패 111건 기록, QA-D-004·005 회귀를 실제 필지 라우트로 통과). ADR-0168 등록: 배정 단위는 작형+사용자(DDL 11 유지). 자동 승인 가정: 필지코드 A01~Z99 순차(취소분 비재사용, 소진 시 422), location GeoJSON Polygon, 임대(LEASED) 필지만 계약 등록, 진행 중 작형이 있으면 필지 취소 409, field_code 본문 전달 시 400(서버 채번), PATCH /fields 허용 열은 명세 열만(area_m2·soil_type·irrigation_type 수정 경로·GET /fields/{id} 단건은 명세 공백 → 화면 WO(WO-113)에서 필요 시 ADR). qa 정정(WO-116): FIELD-03-07, FIELD-02-02·03-02·04-03 단계①, FIELD-05-06 전반부, tests/qa 하네스(실제 행 기반).

## 후속 반영 메모 26 (자동 승인, 2026-11-19)
- WO-106b 완료(backend 보고: worker invitation_expiry_sweep 03:00 등록, 전체 회귀 1487 통과·16 실패 — 모두 qa 정정 대기 literal_case_text 테스트, mypy 0, ruff는 메인이 자동 수정해 통과). W1 백엔드 구현 완료 → WO-116(qa 독립 검증·케이스 정정·tests/qa 하네스 갱신·Evidence 기록) 시작. 프런트 WO-111~117은 WO-116 통과 후.

## 후속 반영 메모 27 (자동 승인, 2026-11-19)
- WO-116(qa) 조건부 PASS: 재실행 1507 통과·20 실패(케이스 모순 16, 하네스 4, 진짜 결함 0), 케이스 정정 40건, tests/qa 하네스 갱신(29 통과), FR-MENU-01 Overall=Done(Evidence 330b80b). PD-17 규칙 재지정 35건 메인이 적용(보류 9건: AUTH-02·03·04·05·12·13·16·19·28 — FE 착수 시 화면 확정). 결함 QA-D-021~030, 대응은 ADR-0169(QA-D-022 임시비번 대상 제한, 023 signup_token, 024 초대 역할 상한, 025 OTP IP 제한, 027 가입 감사, 026 수용, 26-09 사전 중복확인 API 미제공).
- 후속 지시: backend WO-103c(가입·OTP·사용자관리), WO-106c(초대) 및 literal 테스트 4개 재작성. 프런트 WO-111은 signup_token 반영, WO-112·117은 임시비번 UI 조건·초대 역할 선택지 제한 반영.

## 후속 반영 메모 28 (자동 승인, 2026-11-19)
- WO-103c 완료(backend 보고: 영향 폴더 265 중 264 통과 후 test_db_ddl21 기대 갱신으로 해소, mypy 0). QA-D-022(임시비번 대상 제한)·023(signup_token, DDL 24 초안: phone_otp.token_hash·token_purpose)·025(OTP 발송 IP 20/분)·027(가입 audit SIGNUP) 반영, 26-03·27-05 literal 테스트 재작성. DDL 24는 운영 미적용(Gate 5). 프런트 가입 흐름: send → verify(signup_token 보관) → signup(토큰 포함). 본인 비밀번호 재설정(본인 OTP) 엔드포인트는 아직 없음 — PASSWORD_RESET 용도값만 준비됨(FR-AUTH-28 본인 경로가 명세에 필요하면 W1 후반 WO-111에서 확인).

## 후속 반영 메모 29 (자동 승인, 2026-11-19)
- WO-106c 완료(backend 보고: 영향 폴더 971 통과, QA-D-024 초대 역할 상한, literal 테스트 11-05·11-06 재작성, qa 강화 단언 반영). W1 백엔드 전부 완료·qa 검증 + 후속 반영 끝. 남은 W1: 프런트 WO-111·112·113·114·115·117 → qa 프런트 검증 → WO-119 → 커밋. 초대 상한 판정은 발송 시점에만(수락 시점은 기존 역할 목록 재검증).

## 후속 반영 메모 30 (자동 승인, 2026-11-19)
- WO-114(필지·구획·임대차 화면) 완료(frontend 보고: FE 케이스 13건 PC·모바일 통과, 단위 140, 필지 E2E 84, axe 0, 실패 1건은 login_smoke 병렬 부하 비결정 — 단독 통과; 실백엔드 E2E 미실시). `frontend/playwright.config.ts`를 메인이 수정: 병렬 실행 격리용 환경변수 PW_PORT·PW_OUTPUT_DIR·PW_JUNIT_FILE 지원(기본값 불변). 프런트 병렬 에이전트는 이를 사용한다. 자동 승인: 필수 항목은 API 기준(위치·면적·토양), 위치 입력은 '경도, 위도' 줄 입력(지도 패키지 미승인), 수정 폼 면적·토양·관수 읽기 전용(PATCH 경로 부재, 후속 명세 보강), 구성원 목록 API 없음→로그인 ID 직접 입력, 배정 UI는 SCR-FIELD-01 상세 패널(ADR-0108), 필지 목록 필지코드 내림차순. `GET /crop-cycles`는 W2(WO-201)에서 제공 — 필지 화면의 작형 의존 부분은 모의였으므로 W2 완료 후 실백엔드 재확인(WO-114 후속).

## 후속 반영 메모 31 (자동 승인, 2026-11-19)
- WO-113(기준정보 화면 SCR-MASTER-01~04) 완료(frontend 보고: FE 22케이스 PC·모바일 통과, 단위 143, master E2E 164, 실백엔드 6 통과, axe 0; 기본 구성 전체 E2E는 포트 점유로 미실행 → qa/게이트에서 재실행). 메인이 shared `seedPermissions.ts`에 FIELD_WORKER×CODE_MASTER_VIEW(ADR-0167) 보정. 자동 승인: 데이터 소스 수정·사용 금지 API(PATCH /data-sources/{id})는 Extended(FR-DATASRC-01)라 버튼 비활성+사유, 화면 vs API 필수 필드는 API 기준(소스 URL·라이선스, 품종명, 작물명·대분류, 작업코드 생육단계), 대분류 생성은 category_code=group, 대분류 미사용 전환은 사유 필수(API 우선), SCR-MASTER-02~04는 상단 링크로 이동(nav_menu 행 추가는 관리자 몫), 작물·품종·작업코드 변경 이력 화면 없음.

## 후속 반영 메모 32 (자동 승인, 2026-11-20)
- WO-117(초대 화면) 완료(frontend 보고: FE 4케이스(AUTH-11-08·09, 24-05·06) 통과, 모의 E2E 46, 단위 19, 실백엔드 8, axe 0). 자동 승인: 초대 수락 `/invitations/:id`는 셸 밖 독립 카드(수신자가 보통 농가 소속 없음), 수신 초대 목록·단건 조회 API 없음(PD-106 #3) → 발송자 상세에 초대 링크 표시(최소 가정), SYS_ADMIN 감독 조회는 서버 403이라 화면은 안내만(소속 없는 SYS_ADMIN은 셸이 막음 — W1 게이트 후속), 회수 버튼은 PENDING·본인 발송분만(서버는 EXPIRED도 허용), 역할 한글 라벨 잠정, 사이드바 행은 관리자가 nav_menu에 SCR-ACCOUNT-03 접두사로 추가. 전체 E2E 14건 실패는 WO-111의 signup 스펙(구현 전 작성)으로 WO-111 완료 시 해소 예상. `reports/junit-fe-unit.xml`은 마지막 vitest 실행이 덮어씀 → W1 게이트에서 qa가 단독 재실행해 증거화.

## 후속 반영 메모 33 (자동 승인, 2026-11-20)
- WO-112(농가 계정·구성원·자격검증 화면, SCR-ACCOUNT-01) 완료(frontend 보고: FE 22케이스 PC·모바일 통과, 단위 219, 실백엔드 4, axe 0; 탭 확장 지점 `features/*/account-tabs.ts`+`collectAccountTabs()` 제공). 설계 공백은 ADR-0170으로 해결(구성원·검증 목록 API, SYS_ADMIN 승인 대기 목록, /auth/me primary_role_code) → WO-112b(backend) 후 프런트 후속(WO-112c). 자동 승인: 역할 부여는 "구성원·역할" 탭(AUTH_ROLE_GRANT 보유자에게만), SCR-AUTHROLE-01 소유는 WO-111이 MembersTab을 import하거나 탭 유지(WO-111 결과 확인 후 판단), 전환 시 서버 검증 선행조건은 경고만, owner-transfer는 PATCH representative_user_id. qa 재지정(WO-116 후속): AUTH-02-02/02-03(SCR-ACCOUNT-01), AUTH-01-07/01-08(구성원·역할 탭).

## 후속 반영 메모 34 (자동 승인, 2026-11-20)
- WO-111(로그인·가입·OTP·계정 관리·역할/권한·OTP 사업자 화면) 완료(frontend 보고: FE 16케이스 PC·모바일 통과, 모의 E2E 42, 단위 219, 실백엔드 5, axe 0). 회귀: TC-FR-MENU-01-15 첫 변형이 SCR-MASTER-05 SYS_ADMIN 전용 구현으로 26→25로 달라져 실패 2건 → qa 정정(FARM_OWNER는 25, SYS_ADMIN은 26). 공유 파일 변경 4건(auth store·router 전역 가드·mock 사용자·NoMembershipNotice 문구 확정). PD-17 보류 확정: AUTH-13-07→SCR-COMMON-01, AUTH-16-02→SCR-AUTHROLE-01, AUTH-28-04→SCR-ACCOUNT-06+비밀번호 변경 화면(화면 ID 없음), AUTH-02-02→SCR-AUTHROLE-01 제안(qa 반영). ADR-0171 등록(SYS_ADMIN 전역 접근: /auth/me global_permissions, SYS_ADMIN 임시비번 발급 경로) → backend WO-112b에 추가, 프런트 셸 반영은 WO-111b. 26-09 케이스·화면 명세 A-22는 ADR-0169 #6로 정정(qa). 본인 OTP 비밀번호 재설정 API는 명세 필요성만 기록(PD-111).

## 후속 반영 메모 35 (자동 승인, 2026-11-20)
- WO-115(동의 화면) 완료(frontend 보고: FE 9케이스 통과, E2E 80(PC·모바일), 단위 236, axe 0; 모의 API만, 실백엔드 미실행). 자동 승인: 동의 탭 UI는 사유를 항상 요구·전송(화면 명세, API는 선택이므로 호환), 시간은 KST 표시, ACCOUNT_MANAGER는 읽기 전용 안내, SYS_ADMIN은 동의 탭 없음, farm_business 컴포넌트 재사용(import만). 실백엔드 동의 E2E 1회는 W1 게이트(WO-119)에서 qa가 수행. ADR-0171 지시는 backend WO-112b 에이전트(a938b3fe…)에 재전달(처음엔 frontend 에이전트에 잘못 전달해 거부됨).

## 후속 반영 메모 36 (자동 승인, 2026-11-20)
- WO-112b(+ADR-0170·0171) 완료(backend 보고: 영향 폴더 495 통과(ADR-0171 이전 시작), ADR-0171 후 auth·user_admin·tests/qa 131 통과, authz·unit 157, ruff·mypy 0). 구성원 목록 권한은 시드에 ACCOUNT_VIEW가 없어 AUTH_ROLE_GRANT(FARM_OWNER·SYS_ADMIN)로 구현 → ACCOUNT_MANAGER는 구성원 목록 못 봄(설계 공백, 자동 승인: 현행 유지·W1 게이트 qa 확인·필요 시 후속 ADR로 ACCOUNT_VIEW). `core/permissions.py`에 `platform_admin_read=True` opt-in(GET 한정, 소속 없는 SYS_ADMIN이 지정 계정 1건 조회 허용). 구성원 응답에 user_farm_role_id·phone_number(마스킹)·granted_at 포함. 전체 회귀 재실행은 W1 게이트(WO-116b/119)에서. 후속: frontend WO-111b(셸 전역 접근)·WO-112c(목록 연동) 진행.

## 후속 반영 메모 37 (자동 승인, 2026-11-20)
- WO-111b·112c 완료(frontend 보고: vitest 248, farm_business E2E 216, 기본 구성 전체 E2E 733 통과·1 skip·2 실패(MENU-01-15 변형, qa 정정 대기), 실백엔드 8, axe 0; 편집 오류로 account_roles.spec.ts 8케이스를 삭제했다가 복원 — qa가 복원본 독립 검증). 자동 승인: 소속 없는 SYS_ADMIN은 전역 화면 허용·농가 종속 화면은 "농가 선택" 안내, SYS_ADMIN 가드는 primary_role_code 기준, /auth/me 실패 시 아무 권한도 부여하지 않음, ACCOUNT_MANAGER 구성원 목록 불가(PD-112c #1: ACCOUNT_VIEW 추가는 후속 ADR 후보 — W1 게이트 후 결정), 승인 대기 큐는 SCR-ACCOUNT-01 내부, 대표자 이전은 로그인 ID 입력 유지. 케이스 재서술(01-07·14-03·14-04·17-11)은 qa 정정. W1 프런트 전부 완료 → WO-119(qa 게이트) 시작.

## 후속 반영 메모 38 (자동 승인, 2026-11-20)
- **W1 게이트(WO-119) 조건부 PASS**: 백엔드 1606 통과, 프런트 vitest 248, 기본 구성 Playwright 736 중 731 통과·4 실패(MENU-01-15 모순 2건은 케이스 정정, AUTH-27-07 하네스 타임아웃 2건), 실백엔드 6세션 중 4 통과(account·menu는 낡은 기대값). 케이스 11건 정정. 결함 QA-D-031~040. W1 커밋 96246b1(푸시 안 함), Evidence 기록 후 **Done 36 FR**(MASTER-01~10, FIELD-01~05, AUTH-01·06·07·08·09·10·11·13·14·15·16·17·18·23·24·26·29, CONSENT-01~04). 보류: FR-AUTH-02(02-02 SCR-AUTHROLE-01 테스트 없음)·FR-AUTH-27(27-07 타임아웃)·FR-AUTH-28(QA-D-031 대표자 발급 화면)·FR-MENU-01(Blocked: QA-D-034).
- ADR-0172 등록(소유자 간 발급 금지·검증 승인 존재 비노출·클립보드 복사 금지·마스킹 통합·ACCOUNT_VIEW 보류). 후속 WO: backend WO-105b(QA-D-036·037, ADR-0172 §1 소유자 간 발급 금지), frontend WO-111c(QA-D-031·032·033·034, authrole 02-02 단언, 17-11 보강, 복원 8케이스 선언, 클립보드 버튼 제거) → W2 착수 전 완료.
- W2 BE 지시문에 QA-D-015(새 키 재시도 이중 처리 방지)·`World.ids` 해석기 등록·audit entity_ref(DDL 21) 반영.

## 후속 반영 메모 39 (자동 승인, 2026-11-20)
- W2 WO 21건 발행 완료(PPM): 백엔드 201~211, qa 216·229, 프런트 221~228. 병렬 묶음 동시 3개 이내. ADR-0173 등록(DDL 25: 알림 재시도 열·중복 방지, work_log 동기화 유일 제약, 조회 인덱스). DDL 25 초안 파일은 W1 후속(WO-105b·111c)이 DB 테스트 범위를 흔들지 않도록 `docs/orchestration/ddl025_pending.sql`에 보관 → 후속 완료 후 `database/ddl/025_draft_adr0173.sql`로 배치하고 backend가 DB 테스트(적용 범위·제약 단언) 갱신(WO-200). pywebpush 설치·개발용 VAPID 키는 WO-211 직전 메인이 처리(.env에는 변수 이름만). FR-PLAN-06은 SCR-NOTIF-M-02(푸시 구독 UI) 보류로 W2에서 Done이 못 될 수 있음(WO-227 정지·보고 → 보류 목록).

## 후속 반영 메모 40 (자동 승인, 2026-11-20)
- WO-111c 완료(frontend 보고: 기본 구성 전체 E2E 773 통과·1 skip·0 실패, vitest 254, 실백엔드 6스펙 40건 통과, axe 0). QA-D-031(대표자 임시 비밀번호 발급 UI)·033·034·039·032 해결, TC-FR-AUTH-02-02·17-11 보강. qa 후속 요청(WO-216에서 처리): ① QA 실백엔드 드라이버(`results/QA-WO-119-real-e2e-driver.py`)에 REP3 시드 추가, ② TC-FR-MENU-01-15 문구 "그룹 7개 모든 역할 공통"을 규칙 기반(권한으로 비는 그룹 숨김, FARM_OWNER·SYS_ADMIN 7, FARM_MANAGER·FIELD_WORKER 6)으로 명확화, ③ TC-FR-AUTH-28-05 문구(대표자 경로 반영), ④ 구성원 목록에 '타 농가 소속' 플래그 필요 여부는 후속 ADR 후보(28-04 ②). 고아 임시 스키마 2개(test_9071df52, test_8d86c46b)는 backend WO-105b 종료 후 `python -m app.db.sweep --drop`. W1 후속 완료(105b 대기) → 커밋 → DDL 25 배치 → W2 시작.

## 후속 반영 메모 41 (자동 승인, 2026-11-20)
- WO-105b 완료(backend 보고: QA-D-036 검증 승인 없는 id도 403, QA-D-037 `core/masking.py` 통합(전화 11자리만 `010-****-5678`·그 외 `****`, 식별번호는 항상 마스킹 — 기존 별표 포함 우회 제거), QA-D-038 FARM_OWNER 경로에서 활성 FARM_OWNER·대표자 대상 403, 영향 폴더 584 통과, 구현 전 실패 로그 `reports/wo105b-red.log`). 메인: flaky 테스트 태그를 영문자 전용으로 수정, 고아 스키마 정리, DDL 25 배치(`database/ddl/025_draft_adr0173.sql`) → WO-200(backend)이 DB 테스트 갱신·전체 회귀 → 통과 시 W1 후속 커밋 → W2 WO-201 시작.

## 후속 반영 메모 42 (자동 승인, 2026-11-20)
- WO-201(작형) 완료(backend 보고: 대상 42케이스 통과, 영향 폴더 207 통과, 전체 1779 통과·3 실패(qa 하네스 `World.ids` crop_cycle_id 해석기 미등록 2건 + 보조 테스트 단언 1건은 정정 후 통과), 구현 전 실패 JUnit 저장, 채번 12건 동시 요청 0001~0012 무충돌). ADR-0174 등록(순번은 접두사 전체 기준 전역 채번 수용). 자동 승인 가정: 기간 반개구간 겹침 거부(종료일=다음 시작일 허용), 구획·필지 면적 합 초과 409·자기 면적 초과 422, 상태 전이표(PLANNED→IN_PROGRESS/CANCELLED/FAILED, IN_PROGRESS→HARVESTED/CANCELLED/FAILED, HARVESTED→SETTLED, SETTLED→CLOSED, 종결: CLOSED·CANCELLED·FAILED), 알 수 없는 id는 타 계정 id와 같은 403·형식 불일치 404, FW는 배정 작형만 조회·target_revenue_amount도 숨김, POST는 `?farm_business_id=`·cultivation_type 필수. qa 정정(WO-216): CYCLE-05-06/05-07 상태 코드(겹침 409, 자기 면적 초과 422), CYCLE-07-02 단계①, 07-09·08-07 일부는 W3 재지정, 03-01·06-01 FW 배정 사전조건. 공개 서비스 함수: get_crop_cycle, get_cycle_scope, assert_cycle_status, ensure_cycle_access, visible_cycle_ids, transition_status(이력+감사, 커밋 안 함). `World.ids` 해석기: crop_cycle_id → qa가 WO-216에서 등록. core README 갱신(cancel 문자열 키). 다음: WO-202(작업계획).

## 후속 반영 메모 43 (자동 승인, 2026-11-20)
- WO-202(작업계획) 완료(backend 보고: 대상 22케이스 통과, 통합 86, 구현 전 실패 JUnit 저장; `tests/qa` 매트릭스 2건은 `World.ids`의 crop_cycle_id·work_plan_id 해석기 미등록으로 실패 → qa WO-216 등록). 자동 승인: PATCH 사유 선택(취소·재할당은 필수), FW에게 expected_cost_amount 숨김·본인 담당 계획만, "실행된 계획" 판정(상태가 PLANNED·DELAYED 아니거나 취소 안 된 work_log 연결 시 재할당 409), CLOSED·CANCELLED·FAILED 작형에는 계획 등록 409. DELAYED 규칙(자동 승인): 지연 알림 작업(WO-211)이 `work_plan.mark_delayed`(공개 서비스 함수, WO-211이 work_plan 모듈에 최소 추가 허용)로 PLANNED→DELAYED 전환, DELAYED 계획의 planned_date를 오늘 이후로 변경하면 PLANNED로 복귀. 정정 대기(qa): PLAN-02-12 400→422, PLAN-02-03 단계①. 공개 서비스: get_work_plan, complete_plan, revert_plan_completion, list_cycle_plans, is_assignee_candidate. pywebpush 2.5.0 설치·개발용 VAPID 키 3종을 로컬 `.env`에 생성(값 비기록), requirements 반영. 다음: WO-203(작업일지)·WO-211(알림·푸시) 병렬.

## 후속 반영 메모 44 (자동 승인, 2026-11-20)
- WO-203(작업일지 기본) 완료(backend 보고: 23 TC 통과(WORK-02-07 부분), work_log 통합·단위 105, 영향 폴더 301 통과·3 실패(WO-211 알림 라우트 린터 R3 1 + crop_cycle_id 해석기 2), 구현 전 실패 JUnit 저장; 첫 실행 setup 오류 81건은 병렬 WO-211과 겹친 일시 문제로 추정 — 원인 미확인). 자동 승인: KPI 정의(분모=취소 제외 전체 계획, 지연=늦은 완료+상태 DELAYED 미완료, 적기=완료−늦은 완료, 반올림 소수 첫째 자리 half up, 0건이면 null; **기한이 지난 PLANNED도 지연에 포함**(WO-211 지연 스캔과 일관) — 반영은 WO-209에서 work_log KPI 최소 수정), 계획 연결(타 작형·미존재 400, CANCELLED 409), actual_qty ≥ 0·단위 없으면 계획 target_unit·둘 다 없으면 400, CLOSED·CANCELLED·FAILED 작형 등록 불가(HARVESTED·SETTLED 허용), client_temp_id 중복은 409(멱등 재전송은 WO-204), FW는 배정 작형 일지 전체 조회·수정/취소는 본인 작성분(WO-209), FW KPI는 본인 담당 계획 기준. is_exception_work는 선택(기본 false). qa 정정(WO-216): WORK-02-07 하위 기록 문구(별도 GET /work-logs/{id}/materials 등으로), WORK-01-02·02-02·PLAN-03-02 필수 필드(is_exception_work 선택), PLAN-04-07 지연 정의. 공개 서비스: get_work_log, get_work_log_scope, get_log_date, ensure_log_access, count_live_logs_of_plan, LogScope. 다음: WO-204(오프라인 동기화)·WO-205(자재 투입) 시작, WO-211 진행 중.

## 후속 반영 메모 45 (자동 승인, 2026-11-20)
- WO-211(알림·푸시) 완료(backend 보고: 7 케이스(PLAN-06-01~05·09·10) 통과, notification·worker·work_plan·DB 영향 폴더 357 통과, 구현 전 실패 JUnit 저장(111 실패), 외부 네트워크 호출 없음·VAPID 비밀 비노출). 자동 승인: 재시도 1·5·15분 = 총 4회 후 FAILED, 404/410은 is_active=false 유지, 알림함은 본인 것만(타인·없는 id 404, 무토큰 401), 알림 본문 금액 금지, 활성 기기 없으면 동일 재시도 사다리 후 FAILED, VAPID 공개키 미설정이면 vapid_public_key null, 같은 endpoint를 다른 사용자가 제시하면 행 이전, 구독 목록은 subscription_id·push_service(호스트만)·is_active·created_at. worker는 간격 작업 지원(Job.interval_seconds·register_interval·IntervalTrigger) 추가. 공개 서비스: notification(create_notification, scan_overdue_plans, dispatch_pending, list_overdue_plans, retry_delay), work_plan.mark_delayed(+DELAYED→PLANNED 복귀). qa 처리(WO-216): `tests/qa` route_lint 허용 목록에 `/me/notifications`·`/me/push-config`·`/me/push-subscriptions*` 6개 라우트 추가, `World.ids` 해석기 `notification_id`·`subscription_id`, PLAN-06-05 케이스 재정의(본인 것만), **TC-DB-06 우회 정정**: WO-211이 `.delete(` grep 가드를 피하려고 `router.add_api_route(..., methods=["DELETE"])`를 쓴 것은 가드 회피이므로 qa가 DB 가드에 "푸시 구독 해제 DELETE는 is_active=false만 수행" 예외를 명시하고 정상 데코레이터로 복원하도록 요청. FR-PLAN-06 FE는 SCR-NOTIF-M-02 보류로 Done 불가(PD-10·36). WO-203/204 진행 중 `work_log_sync` 모듈 미완성이 `create_app`을 깨뜨릴 수 있음 — WO-204 완료 후 전체 회귀로 확인.

## 후속 반영 메모 46 (자동 승인, 2026-11-20)
- WO-204(오프라인 동기화) 완료(backend 보고: work_log_sync 108 통과·경쟁 테스트 반복 3회 통과, 구현 전 실패 JUnit 저장 106 실패; WORK-04-09(resolve-conflict)는 WO-209 담당·미구현, WORK-03-08 부분 PASS(자재·인력·장비 하위 기록은 205·207·208 후 후속 WO-204c)). 자동 승인: 충돌은 "같은 키·다른 내용"만(다른 임시 ID 동일 일자 항목은 정상 등록), 충돌 상태명은 DDL의 `SYNC_FAILED`(항목 결과 상태에만 `CONFLICT`), 배치 최대 100건·항목별 트랜잭션(advisory lock)·부분 성공, 취소된 일지의 충돌은 취소 행에 기록, 마감 월 다른 내용 재전송은 CLOSED_PERIOD로 거부, 요청 본문 `{items:[...]}`(`work_log` 별칭). `work_log.create_log`는 공개 서비스 함수로 노출(메인 수정, `work_log/__init__.py`) → WO-204b에서 work_log_sync가 복제한 규칙을 공개 함수 호출로 교체. qa 정정(WO-216): WORK-03-08·04-08(CONFLICT→SYNC_FAILED)·04-09(resolution 값 KEEP_SERVER|KEEP_LOCAL)·본문 이름. ruff 전체 9건은 WO-205 진행 중 파일.

## 후속 반영 메모 47 (자동 승인, 2026-11-20)
- WO-205(자재 투입) 완료(backend 보고: 21 케이스(MATERIAL-01·02·05·07) 통과, material_usage 77 통과, 영향 폴더 281 통과, 구현 전 실패 JUnit 저장, 한 번의 POST가 input_usage·material_detail·cost_log·material_stock_txn·감사를 한 트랜잭션으로 기록·강제 실패 시 전부 롤백). 자동 승인: 재고 정정은 USAGE_DEDUCTION 수량을 제자리 갱신(감사, 사용 1건당 차감 행 1개; ADJUSTMENT 전환은 ADR 필요), 원가 코드 SEED_COST·FERTILIZER_COST·PESTICIDE_COST(OTHER는 대분류 MATERIAL), 금액 정확 소수·소수 둘째 자리 half-up, 단가 없으면 원가 0 + UNIT_PRICE_MISSING 경고, 음수 재고는 입고·구매 이력 있는 품목만 NEGATIVE_STOCK 경고로 허용, material_name_key는 material_detail.extra_data에 저장(전용 열은 후속 DDL 후보), FW는 배정 작형의 모든 일지에 투입 추가·정정은 본인 작성 일지만, 세부 입력은 fertilizer_detail·pesticide_detail 중첩 객체, expected_updated_at 선택. FW에게 unit_price_amount·total_cost_amount·cost_amount 숨김, GET은 MATERIAL_VIEW(FO·FM·AM만). 공개 서비스: material_usage(create_usage, update_usage, cancel_usages_for_work_log(WO-209용), get_usage, list_usages_of_work_log, get_usage_scope, record_usage_deduction(WO-206 훅), material_name_key). qa 정정(WO-216): MATERIAL-05-06(422), 07-02(PATCH 부분 수정), 수량 0·-1 규정, 01-02(material_name 필수). WO-209는 일지 취소 시 cancel_usages_for_work_log 호출. WO-206 시작.

## 후속 반영 메모 48 (자동 승인, 2026-11-20)
- WO-204b 완료(backend 보고: work_log_sync가 공개 `work_log.create_log` 호출로 교체, 동작 불변, 409 통과 3건 실패는 기존과 동일(WO-211 린터·crop_cycle_id 해석기 qa 소관), 108 통과 반복). 다음: WO-208(장비) 시작.

## 후속 반영 메모 49 (자동 승인, 2026-11-20)
- WO-208(장비) 완료(backend 보고: 25 케이스 통과, 장비 통합·단위 61 통과, 구현 전 실패 JUnit 저장, 영향 폴더 159 통과, mypy 0). 자동 승인: 계산식(HOUR=시간×단가, AREA=면적㎡×단가(단가는 ㎡당), FLAT=단가, 소수 둘째 자리 half up), 감가·연료비는 FR-EQUIP-03(W3, WO-301), 임차 `EQUIPMENT_RENTAL_COST`·보유 상위 `EQUIPMENT_COST`(사용당 하위 코드 없음), recognition_basis MANAGEMENT만, 사용시간·면적 둘 다 0이면 취소 행(cost_log 0원+취소 표시, 재정정 409), 단가 없음은 총액 NULL·cost_log 0원·UNIT_RATE_MISSING 경고, 장비 코드 누락·미존재·다른 분류는 422(UUID 형식 위반은 400), equipment_name은 서버가 코드 명칭으로 채움, `extra_data.unit_label`은 영속 저장 안 함(열 없음 — 후속 DDL 후보), 요약 응답 `{crop_cycle_id, totals, by_ownership[], by_rate_basis[], by_equipment[]}`(취소 행·취소 일지 제외). 공개 서비스: equipment(create_equipment_usage, update_equipment_usage, cancel_equipment_for_work_log(WO-209용), get_equipment_usage, list_equipment_of_work_log, get_equipment_usage_scope, cost_summary_of_cycle). qa 정정(WO-216): EQUIP-01-02·05-02·06-02(코드 누락 422), 01-02·07-02 PATCH 부분 수정·usage_hours/면적 하나씩 제거, 0 정정 문구. `World.ids`: equipment_usage_id. WO-210(사진) 시작.

## 후속 반영 메모 50 (자동 승인, 2026-11-20)
- WO-207(인력) 완료(backend 보고: 42 케이스 통과, 통합+단위 219 통과, 구현 전 실패 JUnit 저장 103 실패). **결정**: 유급·도급 투입은 ADR-0110 §3에 따라 cost_log **1행**(MANAGEMENT, 현금 기준은 포함 항목표 ADR-0098로 판단) — WO-207이 구현한 CASH+MANAGEMENT 2행은 WO-207b로 정정. 자동 승인: 표준단가 없으면 금액 0·UNIT_RATE_MISSING 경고(행·cost_log는 생성), 환산 일수는 반올림 없이 저장·금액만 소수 둘째 자리 half up, CONTRACTED는 항상 JOB(SELF·FAMILY의 JOB·CONTRACTED의 DAY는 400), 표준일당 같은 시작일 409·이미 종료된 행 재종료 409, worker_id는 해당 계정 활성 구성원, FW 응답에서 unit_rate_amount 숨김(공통 민감 필드 목록에는 없어 라우터 숨김 목록 사용 — 후속: core sensitive 목록에 합류 검토). 공개 서비스: labor(create_labor_usage, update_labor_usage, cancel_labor_for_work_log(WO-209용), get_labor_usage, list_labor_of_work_log, get_labor_usage_scope, effective_standard_rate, cost_summary). `World.ids`: labor_usage_id, labor_rate_id. qa 정정(WO-216): LABOR-01-02·05-02(필수 필드 제거 vs 01-07), 0 정정 문구, 07-01 REVIEW_REQUIRED(PD-08 2개 엔드포인트). WO-206이 DDL 026 초안 파일을 추가함 → qa/DB 테스트 범위 갱신 필요(WO-216 선행: DB 테스트 기대값).

## 후속 반영 메모 51 (자동 승인, 2026-11-20)
- WO-207b 완료(backend 보고: 인력 cost_log 1행(MANAGEMENT)로 정정, 인력·work_log·material_usage 영향 폴더 357 통과, 이중 집계 방지 테스트 추가). **W3 집계 WO(비용 집계) 지시문에 반영할 점**: 인력의 현금 기준 금액은 cost_log가 아니라 `labor_usage.cash_cost_amount`(작형 기준, 취소 행·취소 일지 제외)에서 가져온다. 응답의 `cost_cash_amount`는 항상 null, `cost_management_amount` 유지, `cost_log_ids`는 1개.

## 후속 반영 메모 52 (자동 승인, 2026-11-20)
- WO-206(자재 재고) 완료(backend 보고: 22/23 케이스 통과, 08-12는 `material_usage/router.py`의 한 줄 호출이 필요해 의도적 실패 → WO-206b에서 패치 적용·확인, 90 테스트 중 89 통과, 영향 폴더 209 통과, 구현 전 실패 JUnit 저장). DDL 026 초안(`material_stock_txn.material_type`·`material_name_key`+인덱스) `database/ddl/pending/`에 보관 → WO-206b가 `database/ddl/026_...`로 승격 + DB 테스트 기대값 갱신(운영 적용 Gate 5). 자동 승인: 구매 비용은 작형 지정(`crop_cycle_id` 선택)이 있을 때만 CASH cost_log(구매일), 없으면 비용 행 없음·COST_NOT_ATTRIBUTED 경고(공동 비용 배분은 WO-209/W3), 안전재고 취소 엔드포인트 없음(PATCH로 교체, ADR 근거 없음), 구매 정정·취소 엔드포인트는 명세에 없어 만들지 않음(재고 오류는 부호 있는 ADJUSTMENT 행), `POST /materials/stock`은 IdempotentRoute 비대상(§0.5.3 14개에 없음), 표준가 테이블 없음→가격 출처 ACTUAL·STANDARD·UNKNOWN, 음수 재고 경고 허용, 수동 입력마다 월 마감 확인. `World.ids`: material_safety_stock_id. qa 정정(WO-216): MATERIAL-03/04/08의 material_type '테스트'→422, unit 필수, 08-11 material_name_key 서버 생성, 08-03 min_qty=0은 유효. WO-209: 일지 취소 시 `notify_after_decrease`·재고 연쇄, 동기화(WO-204c)도 같은 호출 필요.

## 후속 반영 메모 53 (자동 승인, 2026-11-20)
- WO-210(작업일지 사진) 완료(backend 보고: BE 14 케이스(WORK-10-01~11·15~17) 통과, 사진 테스트 34 통과, 영향 폴더 192 통과·`tests/qa` 3 실패(병렬 WO 라우트: crop_cycle_id 해석기·/me/notifications 허용 목록), 구현 전 실패 JUnit 저장, 한도 검사는 일지별 advisory lock). 자동 승인: 업로드는 FW 단독 보유자는 본인 일지만·FO·FM은 계정 내 모든 일지, 취소는 일지 작성자 또는 업로드자만(관리자 타인 사진 취소 경로 없음), 취소된 일지 업로드 409 INVALID_STATE_TRANSITION, 업로드 감사 CREATE, description 선택(보내면 공백 불가·500자 상한), 한도 오류는 409 CONFLICT + field_errors[].code PHOTO_LIMIT|PC_PHOTO_LIMIT(core/errors 코드 등록은 하지 않음), `files.process_image`·`make_relative_key`+`storage.write` 직접 호출(고아 파일 방지), 소유 검사기는 패키지 import 시점 등록. 공개 서비스: work_log_photo(list_photos, count_live_photos). `World.ids`: photo_id(저장소에 실제 파일 필요). qa 정정(WO-216): WORK-10-15(gif 415·11MB 413), WORK-10-04(description 선택). 공유 파일 요청(core/files `has_owner_check` 공개)은 보류(테스트가 비공개 `_checks`를 읽음 — W2 qa 게이트 리뷰 시 판단). 다음: WO-206b 완료 후 WO-209.

## 후속 반영 메모 54 (자동 승인, 2026-11-20)
- WO-206b 완료(backend 보고: 라우터 패치로 MATERIAL-08-12 통과, DDL 026 승격(`database/ddl/026_draft_adr0077_stock_txn_item_key.sql`, pending 폴더 제거), DB 테스트 기대값 001·004~026 갱신·제약 테스트 추가, 영향 폴더 409 통과). WO-209·WO-204c(동기화의 자재·인력·장비 하위 기록)는 `create_usage`·취소 연쇄를 직접 호출할 때 `notify_after_decrease`도 함께 호출해야 함. 다음: WO-209(정정·취소·이력·충돌 해결).

## 후속 반영 메모 55 (자동 승인, 2026-11-20)
- WO-209(정정·취소·이력·충돌 해결) 완료(backend 보고: 29 케이스(WORK-06·07·08, COST-02) 통과, 통합 362·영향 폴더 908 통과·`tests/qa` 3 실패(알림 라우트 R3·crop_cycle_id 해석기), 구현 전 실패 JUnit 저장 137, 연쇄 취소 3지점 실패 주입 롤백 확인, mypy 0). **W2 백엔드 구현 완료**(WO-201~211 + 후속). 자동 승인: 수정은 작성자·FO·FM, resolve-conflict는 FO·FM만(FW 403), 충돌 필드가 남아 있으면 해당 필드 PATCH 409, KEEP_SERVER는 버려진 로컬 값을 이력 reason에 보존, 해결 불가 상태(취소·이미 해결·충돌 없음)는 409, 취소 시 재고 복구는 USAGE_DEDUCTION 0 처리(재고 증가라 `notify_after_decrease` 호출 불필요), PATCH 변경 없음 400, 사유 필수(케이스·WO 우선; 명세는 선택 — qa 정정 검토), 본문 필드 `reason`/`change_reason` 둘 다 수용, KPI: 기한 지난 PLANNED는 지연(`compute_kpi(plans, today=None)`), 기존 KPI 통합 테스트의 열린 계획은 2099년 날짜로 고정. 공개 서비스: work_log_edit(update_work_log, cancel_work_log, resolve_conflict, list_history). qa 정정(WO-216): WORK-06-02·07-02(필수 필드 제거), 06-09·06-10(resolution KEEP_SERVER|KEEP_LOCAL, FW 403), 06-11(사유 필수 여부), 06-05(재고 복구 방식), PLAN-04-07 해소. ADR-0175 등록(DDL 27: usage 3테이블 `client_temp_id`+(work_log_id, client_temp_id) 부분 유일 인덱스) → WO-204c(동기화 하위 기록) → WO-216.

## 후속 반영 메모 56 (자동 승인, 2026-11-20)
- WO-204c 완료(backend 보고: 동기화 항목이 materials·labor·equipment 하위 기록 수용, 일지+하위 기록 한 트랜잭션(하나 실패 시 항목 전체 롤백), 하위 기록 키 (work_log_id, client_temp_id) 멱등·충돌, WORK-03-08 완전 통과, work_log_sync 128·db 63 통과, 영향 폴더 832 통과·3 실패(기존 동일), ruff·mypy 전체 0). 자동 승인: 항목당 종류별 최대 50행, 다른 내용의 하위 기록은 서버 수정 여부와 무관하게 충돌(충돌 키 `labor[<temp_id>].work_days` 형식으로 일지 sync_conflict_data 기록), 비교는 평면 필드만(중첩 비료·농약 상세·equipment_name 제외), 하위 기록의 client_temp_id는 같은 트랜잭션 UPDATE로 기록(공개 함수 인자 확장은 하지 않음), 사진은 WO-210 별도. **W2 백엔드 완료** → qa WO-216 시작.

## 후속 반영 메모 57 (자동 승인, 2026-11-20)
- **WO-216(W2 백엔드 독립 검증) 조건부 PASS**: 첫 재실행 2858 중 2855 통과·3 실패(모두 tests/qa 하네스: crop_cycle_id 해석기 2·/me/* 허용 목록 1 → 해소), 구현자 통과 주장 전부 재현, W2 BE 255 케이스 전부 통과(미태그 2건은 qa 독립 테스트로 보강), 케이스 정정 49건(+PD-17 재지정 27건; 보류 SCREEN 3·OFFLINE 6), 36개 자기보고 JUnit 보관 이동. 결함 QA-D-041~052. **ADR-0176 등록**(푸시 endpoint 검증, FIELD_WORKER 금액 입력 403, sync_conflict_data 금액 제거, resolve-conflict 사유 선택, 일지 취소 시 사진 연쇄, 재고 복구 현행 유지, DDL 28 cost_log 인덱스). 후속 WO-209b(backend: B1~B6 + ADR-0176) 시작. 프런트: WO-221·222·225·226·228은 즉시 시작 가능(동시 3개 이내), WO-223은 B1 후, WO-224는 B3 후(또는 reason 항상 전송). W2 게이트 전에 CI 적색 해소 필요(B2·B4·B5).

## 후속 반영 메모 58 (자동 승인, 2026-11-20)
- WO-222(작업계획 화면·모바일 홈) 완료(frontend 보고: 모의 E2E 50/50(PC·모바일), 단위 23·`npm test` 302 통과, axe 0, 구현 전 실패 JUnit 저장; 실백엔드 E2E 미실행(WO-229에서), 전체 E2E 회귀는 580초 제한으로 일부만 실행). 14케이스 중 11 완전 PASS·3 부분 PASS(PLAN-03-04·03-06은 WO-223 화면(`/m/work/new`) 필요, 04-06은 PD-17 보류 행). 자동 승인: 목표작업량·담당자는 UI에서 둘 다 필수(명세·API 충돌), FW는 WORK_PLAN_VIEW 보유라 SCR-PLAN-01 접근을 복합 가드로 제한, 담당자 후보는 작형의 현재 배정 목록으로 대체(최종 판정은 서버 422), 실적 있는 계획 취소 비활성은 서버 409 안내, 계획별 실적 비교 표는 KPI 건수로 대체, 홈 하단 탭 5개·알림 링크(WO-227 대기)·임시 저장 배지(WO-223 대기)는 미구현. **공유 테스트 갱신 규칙(자동 승인)**: 새 SCR-* 사이드바 항목을 추가하는 프런트 WO는 `tests/frontend/e2e/menu/support/sidebarRule.ts`의 `ROUTE_PERMISSION_BY_NAV_PREFIX`·`names`와 `menu_screen.spec.ts`의 W1 스냅샷(역할별 하위메뉴 수)을 의미를 지키며 갱신할 수 있다(RESULT 명시). 필요한 갱신: `SCR-PLAN: WORK_PLAN_CREATE`/영농계획, SYS_ADMIN 24→23·FIELD_WORKER 22→21(WO-222), WO-221의 `SCR-CYCLE`도 같은 방식.

## 후속 반영 메모 59 (자동 승인, 2026-11-20)
- WO-221(작형 화면) 완료(frontend 보고: FE 17케이스 PC·모바일 40/40 통과, 단위 25(전체 302), 필지 E2E 회귀 84 통과, 실백엔드 스모크 5 통과, axe 0, 구현 전 실패 JUnit 저장; 역할 루프 케이스 7개에 test.slow() 추가·재시도로 초록 — 정직 기록). 자동 승인: FW는 배정된 작형의 읽기 전용 목록·상세(명세 내 "접근 없음(B-19)" vs "담당 필지 작형만(v1.18 D8)" 충돌 → Permission seed·API·ROLE 케이스 우선, 명세 정정은 설계 후속), 계획 시작일·종료 예정일·재배면적을 선택 입력으로 추가(백엔드 수용 필드, FR-CYCLE-05 중복 검증에 필요), 품종은 API 기준 필수, 같은 조합은 거부 없이 순번(0002…) 부여(UI에 순번 안내; 명세 409는 정정 대상), 작형 중단은 수확완료 이후 비활성+사유(전이표), 모든 전이에 사유 요구(API), 맥락 헤더 생육단계·이력 처리자 미표시(W2 데이터 출처 없음), 확인은 인라인 확인 상자. 실백엔드 스모크 드라이버 시드 형식(`E2E_USERS_JSON {users, ids{field_a01, field_a01_name, plot_a, seed_cycle, other_cycle, crop_rice, variety}}`)은 WO-229 qa 드라이버에 반영. W1 `fakeField.ts`의 `COMPLETED` 상태값은 실제에 없음(실백엔드 스모크가 보완). WO-221b: 필지 화면 '작형 만들기' 링크 추가.

## 후속 반영 메모 60 (자동 승인, 2026-11-20)
- WO-222b 완료(frontend 보고: sidebarRule.ts에 SCR-PLAN 추가, W1_SNAPSHOT SYS_ADMIN 22·FIELD_WORKER 21(FARM_OWNER 25·FARM_MANAGER 22 유지; SYS_ADMIN은 SCR-CYCLE·SCR-PLAN 둘 다 못 봄), menu 28 통과(MENU-01-15 4건 포함), shell_me·shell_global·login_smoke 82건 81 통과·1 skip). WO-226(인력 화면) 시작.

## 후속 반영 메모 61 (자동 승인, 2026-11-20)
- WO-221b 완료(frontend 보고: 필지 상세 패널 '작형 만들기' 링크(올해 작형 없음·CROP_CYCLE_CREATE 권한 시, 취소·실패 작형만 있으면 재노출), 필지 E2E 88 통과(기존 84 회귀 0 + 신규 4), 단위 302). WO-228(장비 화면) 시작.

## 후속 반영 메모 62 (자동 승인, 2026-11-26)
- WO-209b 완료(backend 보고: 전체 backend+qa 2928 통과·1 실패·1 xfail, ruff·mypy(루트·backend) 0, 구현 전 실패 JUnit 저장(33 실패)). 반영: B1 `work_log.hide_conflict_money`(FW 응답 sync_conflict_data 금액 제거), B2 푸시 구독 해제 라우트를 정상 `@router.delete`로 복원(TC-DB-06 가드 예외 없음, 라우트 파일에 `.delete(`·`DELETE FROM` 문자열 금지), B3 resolve-conflict 사유 선택(빈 사유 400, 이력 문구 "동기화 충돌 해결: …"), B4·B5(TC-ID 마커 CYCLE-02-07·05-08 UT, EQUIP-01-07 IT, MATERIAL-03-07 UT), B6 DDL 28 DB 테스트·EXPLAIN 확인, ADR-0176 §1 푸시 endpoint(https 공개 도메인만, IP 리터럴·내부명 거부, 등록 시 외부 호출 없음, 발송기 재검증)·§2 FW 금액 입력 403(자재·인력·장비 create/patch·동기화 하위 포함, 타인 담당 계획 연결 거부 `work_log.create_log`)·§5 일지 취소 시 사진 연쇄(`work_log_photo.cancel_photos_for_work_log`, 응답 cascade.photos). 공개 서비스 추가: work_log(hide_conflict_money, reject_money_input), work_log_photo(cancel_photos_for_work_log). 기존 테스트에서 FW가 금액을 보내던 케이스는 FW를 파라미터에서 제외(동일 FR 케이스는 FO·FM으로 통과). **메인 조치**: `scripts/trace_check.py`가 `archive` 경로·`first`·`before-impl`이 들어간 JUnit(테스트 선행 실패 증거·자기보고 보관분)을 현재 결과로 읽지 않도록 수정. **qa WO-229에서 처리**: `tests/qa/test_w2_gate.py` FW 금액 헬퍼(금액 필드 제거)·xfail(strict) 해제(QA-D-041 해소), WORK-06-11 케이스 문구(reason 없으면 400 → 선택), 잔여 trace_check 결함(FR-MENU-01 Failing = 오래된 프런트 JUnit)은 전체 재실행으로 재산출.

## 후속 반영 메모 63 (자동 승인, 2026-11-26)
- WO-226(인력 화면) 완료(frontend 보고: 모의 E2E 36/36(PC·모바일), `npm test` 391·typecheck 0·build·axe 0, 구현 전 실패 JUnit 저장; 실백엔드 E2E 미실행(WO-229)). 구현은 명세 SCR-LABOR-01(`/labor`, 사이드바 '인력 관리', LABOR_MANAGE): 표준단가 목록·필터·상세·추가(직전 단가 자동 종료 안내)·적용 종료(사유 필수)·하루 환산 시간·일당/도급 입력 안내. 투입 이력·정정·인건비 요약은 명세에 없어 라우트에 올리지 않고 재사용 컴포넌트(`LaborUsageList`·`LaborUsageCorrectForm`·`LaborCostSummary`)와 API 함수로 제공(WO-223·224·228·W3 비용 화면이 마운트) → LABOR 05-06 등은 소유 화면이 마운트한 뒤 qa 합산 판정. 케이스 15건 중 완전 PASS 10, 부분 4(01-04·01-06·02-04·03-04), 미증명 1(05-06). 자동 승인: 하루 환산 시간 변경 권한은 API(ACCOUNT_MANAGE: FARM_OWNER·ACCOUNT_MANAGER)를 따르고 FARM_MANAGER는 저장 비활성+사유·기본 8시간 안내(명세 LABOR_MANAGE와 불일치 — 명세 정정 또는 별도 설정 API 후속), 변경 사유 입력 추가, PastOnly 제한 미적용(미래 시작일은 '적용 예정'), 이미 종료·시작 전 단가의 적용 종료는 비활성+사유. 사이드바 W1_SNAPSHOT SYS_ADMIN 20·FIELD_WORKER 19(병렬 WO 병합 후 게이트에서 최종 확인). 다음: WO-223(모바일 작업일지·오프라인) 시작.

## 후속 반영 메모 64 (자동 승인, 2026-11-26)
- WO-228(장비 화면) 완료(frontend 보고: FE 11케이스 E2E 22/22(PC·모바일), `npm test` 389·typecheck 0·build·axe 0, 구현 전 실패 JUnit 저장; 실백엔드 E2E 미실행(WO-229)). 부분 증명 4건: EQUIP-01-04(SCR-WORK-M-01, WO-223)·01-06·06-04(SCR-MASTER-01)·07-06(SCR-WORK-01, WO-224) — qa가 다른 WO 테스트와 합산 판정. 자동 승인: SCR-EQUIP-01(`/equipment`, EQUIPMENT_VIEW)에 사용 이력·인라인 정정을 둠(명세는 읽기 전용+정정은 SCR-WORK-01, WO가 정정 요구), 이력은 작업일지별(`GET /work-logs`·`GET /work-logs/{id}/equipment`; `GET /equipment-usages`는 W3), ACCOUNT_MANAGER는 WORK_LOG_VIEW가 없어 요약만, 금액은 COST_VIEW 보유자에게만 표시(정정 폼은 금액 없으면 단가·기준 필드 없음), 마감은 서버 409 후 잠금, '비용 추가' 버튼은 SCR-COST-01/02 라우트가 없어 비활성+사유, 기간·장비별 모드(FR-EQUIP-03)는 W3(WO-301). 사이드바 W1_SNAPSHOT은 225·226·228 병합본 — WO-229에서 규칙 값과 재확인. 다음: WO-224(작업일지 PC) 시작, WO-227(알림함)은 한 자리 비면.

## 후속 반영 메모 65 (자동 승인, 2026-11-26)
- WO-225(자재 화면) 완료(frontend 보고: FE 16케이스 통과(완전 12·부분 3·호스트 기준 1), 재고·메뉴 E2E 88/88, `npm test` 391·typecheck 0·build·axe 0, 구현 전 실패 JUnit은 E2E만 저장(단위는 순수 모듈과 동시 작성); 실백엔드 E2E는 한도 사정으로 미실행). 화면: SCR-MATERIAL-01(`/materials`, MATERIAL_MANAGE)에 탭 3개(재고·안전재고 기준·투입 이력/자재비)와 SCR-WORK-M-01 자재 행(`/m/work/:workLogId/materials`, MATERIAL_CREATE, 모바일 호스트 페이지·FW는 단가·금액 없음). 자동 승인: 명세에 이력·자재비 요약 화면이 없어 SCR-MATERIAL-01 구역 탭으로 배치, 잔량 초과 조정은 서버를 따름(경고만), 월 마감은 서버 409 후 재오픈 안내(시즌 마감·취소 행만 사전 비활성), 모바일 자재 행 라우트는 WO-223의 `UsageForm`에서 링크해야 함. 사이드바 W1_SNAPSHOT SYS_ADMIN 19·FIELD_WORKER 18(225 기준; 226·228과 병합본은 WO-229에서 규칙 값과 대조). 다음: WO-227(알림함·푸시 구독 UI) 시작 — **PD-10 보류 해제(자동 승인)**: SCR-NOTIF-M-02(푸시 구독 설정)를 FR-PLAN-06의 UI로 연결하고 구현한다(QA-D-052 해소; qa가 FR-PLAN-06 케이스의 대상 화면에 SCR-NOTIF-M-02를 반영).

66. WO-227 완료(자기보고, qa 미검증): SCR-NOTIF-01 알림함·SCR-NOTIF-M-02 푸시 설정 구현(목 E2E 22/22, 단위 495 통과, 실제 백엔드 1건 통과, 임시 스키마 정리·sweep 0). QA-D-052 해소(PD-10 해제 반영). 자동 승인(권장안): 모두 읽음=항목별 PATCH, 유형·기간 필터 클라이언트 처리, 푸시 핸들러는 sw-push.js 별도(sw.js에 importScripts 추가는 WO-223에 지시), 기기 목록은 호스트·등록일만 표시. qa(WO-229)에 넘길 불일치: SCR-NOTIF-M-02↔FR-PLAN-06 대상 화면 매핑, 명세 created_at vs occurred_at, id 없는 DELETE /me/push-subscriptions 표기. 실기기 푸시는 수동 점검표(ops_checks/push_manual_checklist.md, Gate 5). 다음: WO-223·WO-224 완료 대기 → WO-229.

67. WO-223 완료(자기보고, qa 미검증): 모바일 작업일지 입력(SCR-WORK-M-01)·오프라인 큐·충돌 화면(M-02). E2E 74/74, 회귀 152 통과, 단위 495, typecheck 0, build 성공, axe 0. sw.js importScripts·자재 행 링크 반영. 실백엔드 E2E 3건(온라인 등록, 오프라인→재연결→DUPLICATE, 충돌)은 WO-229 이월. 자동 승인(권장안): 온라인 저장도 /work-logs/sync 단일 경로, 저장 후 결과 패널 우선, 408·429는 재시도 대상, 충돌 일지 사진은 보류, 오프라인 새로고침 시 토큰 메모리뿐이라 재로그인 후 전송. 미해결(보수적 기본값=알려진 한계로 기록, WO-229 qa가 결함 등록): 사진 업로드 서버 멱등 키 부재(응답 유실 재시도 시 중복 가능), api client multipart 옵션 부재(transport.ts 우회), M-02 진입 링크는 알림 탭 소유 WO와 연결 필요. PARTIAL: WORK-05-03·05-07은 SCR-WORK-01(WO-224) 결합 후 판정. 다음: WO-224 완료 대기 → WO-229.

68. WO-224 완료(자기보고; 5시간 한도 중단 후 재개): SCR-WORK-01·02 구현, 모의 E2E 54/54, 실백엔드 3건 통과(sweep 고아 0). 총괄 독립 재실행: typecheck 0 오류, npm test 495/495 통과. 전체 PASS 11(WORK-05-03,06-13,06-14,06-17,07-10,07-11,08-03,08-04,10-13, LABOR-05-06, EQUIP-07-06), 부분 PASS 7(WORK-05-07,06-15,07-12,08-05,10-12,10-14,10-18). 자동 승인(권장안/보수적 기본값): 라우트 가드는 WORK_LOG_VIEW+WORK_PLAN_UPDATE 대용(전용 권한 코드는 설계 후속), '취소 포함' 필터 미구현(API 없음), 마감월은 409 CLOSED_PERIOD로 인지, 이름 조회는 FIELD_ASSIGN 없으면 '이름 확인 불가'. 후속 요청: ApiClient에 postForm·getBlob 추가(WO-223·224 우회 제거; W3 초 총괄 승인 하 소규모 WO로 처리), 사이드바 W1_SNAPSHOT는 224 기준 SYS_ADMIN 18·FIELD_WORKER 17(225는 19/18, 병합본 WO-229 대조). W2 프런트 WO-221~228 전부 자기보고 완료 → qa WO-229(W2 게이트) 발행.

69. WO-229(qa W2 게이트) 조건부 PASS 수용(총괄 독립 재확인: trace_check 결함 0, tests/qa 66 통과+1 xfail(QA-D-053), render 일치). W2 42 FR 케이스 364/364 통과, 신규 결함 QA-D-053~063. W2 커밋 655aee9(푸시 없음), w2_fill_evidence로 Done 34 FR 기록 → 누적 Done 71 FR/157. Done 보류 8 FR: CYCLE-07·08, MATERIAL-03, LABOR-02·03, EQUIP-02(SCR-COST-01 몫은 W3 WO-321이 같은 TC-ID로 증명), WORK-07(QA-D-058), WORK-10(QA-D-053). 자동 승인(권장안): (a) 사진 업로드 멱등 키: 서버 `Idempotency-Key` 헤더 지원 ADR 신규 등록(W3 선행 소규모 WO), (b) 작업일지 관리자 전용 권한 코드는 설계 후속(대용 유지, 기록), (c) 현장 작업자 본인 일지 수정 경로(QA-D-058)는 SCR-WORK-M-01 정정 모드로 W3 초 WO 처리, (d) FARM_MANAGER 하루 환산 시간 권한은 LABOR_MANAGE 허용으로 정렬(QA-D-059; ADR 등록 후), (e) ApiClient postForm·getBlob 추가·playwright timeout/fakeWork FW 금액 응답 정렬은 W3 초 공유 파일 WO. 실백엔드 E2E 미수행(WO-222·225·226·227·228)은 W3 초 추가. 다음: W3 WO 발행(PPM이 파일 작성 여부 확인).

70. ADR-0177 등록(WO-229 결함 대응 결정 8항, ADR-0176 §8 대체). W3 WO 파일 작성을 PPM(a57ae309…)에 발행(WO-230~232 사전 공통 + WO-301~329). 커밋 4197add(W2 Evidence 34 FR).

71. PPM이 W3 WO 파일 발행 완료(WO-230~232, 301~311, 316, 321~327, 329, W3_ORDER.md, results/PPM-W3-issue.md). 자동 승인: 가정 14건 권장안 수용; DDL 29 불필요(ADR-0177은 DDL 19 재사용); close-status API는 WO-310 소관(ADR-0177 §2); 취소 포함 필터 FE 연결은 후속 소규모 FE WO; 새 키 재시도 이중 처리 해석은 PPM안(상태 전이형 409, 생성형 보수적 상한) 수용. S0 시작: WO-230(BE)·WO-231(FE).

72. WO-230 완료(자기보고): 사진 업로드 Idempotency-Key(내용 해시, 같은 키+같은 내용=같은 file_id, 다른 내용 409), GET /work-logs?include_cancelled(WORK_PLAN_UPDATE만, 그 외 403·잘못된 값 400), FW 본인 일지 정정은 코드 변경 없이 테스트로 확인, FM LABOR_MANAGE의 labor_hours_per_day PATCH 허용. 회귀 805 통과, 단위 추가 59, sweep 0. 자동 승인: QA-D-059 읽기는 TC-FR-AUTH-06-04 보존을 위해 별도 `GET /farm-businesses/{id}/labor-settings`로 추가(백엔드 에이전트에 지시), FW 금전 필드는 400 거부 수용(qa가 케이스를 '거부'로 정렬), 오류 응답은 키에 저장 안 함, 재생 시 권한·마감 재검사 안 함, 요청 중단 시 키 48h 충돌 잔존. WO-232(qa)가 test_w2_gate 사진 멱등 xfail(strict)을 해제해야 함. 다음: WO-231 완료 대기 후 S1(WO-232·301·303).

73. WO-230 보강 완료(자기보고): GET /farm-businesses/{id}/labor-settings(LABOR_MANAGE) 추가, 8 테스트 선실패 후 통과, AUTH-06-04 보존, 고아 스키마 정리(sweep 0). S1 일부 시작: WO-301(비용 BE)·WO-303(수확 BE) 발행(WO-231 FE 진행 중, 동시 3개). WO-232(qa)는 WO-231 완료 후.

74. WO-231 완료(자기보고): ApiClient postForm·getBlob·timeoutMs(client.ts 1파일), 역할 루프 분할, playwright timeout 60s·workers 6(PW_WORKERS), fakeWork FW 금액 응답 실제 형태 정렬, 모바일 정정 모드(/m/work/mine, /m/work/:id/edit; 메모·사유만), 사진 Idempotency-Key=photo_id. npm test 511 통과, 기본 구성 Playwright 2회 연속 1281/1282(1 skip, 실패 0). 자동 승인: 정정 모드 라우트·범위 가정 수용, 화면명세에 정정 모드 정의 없음→qa 재지정+설계 후속. 이월(5항 실백엔드 사진 재시도)은 WO-232에 포함. WO-232(qa) 시작(포트 5183).

75. WO-303 완료(자기보고, qa 미검증): backend/app/modules/harvest 신규, 단위+통합 246 통과, 선실패 216. 자동 승인(보수적 기본값): 원물≤0은 400 VALIDATION_FAILED(API 명세 §11의 422는 정정 필요), 단계 일관성 규칙(원물>0, 건조후≤원물, 가공후≤건조후, 상품+비상품≤가공후), 수확 등록은 작형 PLANNED/IN_PROGRESS/HARVESTED만(HARVESTED 자동 전이 없음), 판매가능수량 합계는 약정량 미만 불가(409 CONFLICT), PATCH 낙관적 잠금 없음, include_cancelled·단건 GET 미제공, FW는 배정 작형 수확 정정·취소 가능(금액 필드 없음 — qa WO-316에서 재검토). qa WO-316 이월: TC-FR-HARV-05-01(네 단계 모두 100 예시가 HARV-03-08과 모순)·05-02(필수 필드 제거 vs PATCH) 정정, 권한 매트릭스 World.ids에 harvest_log_id 등록. 고아 스키마 5개는 병렬 WO 활성 가능성 → W3 병렬 종료 후 sweep --drop. 다음: WO-304(판매 BE) 시작.

76. 5시간 한도(09:20 해제)로 WO-301·232·304 에이전트 3개 동시 중단(작업 저장됨). HANDOFF.md 갱신, 해제 후 SendMessage 재개.

77. WO-301 완료(자기보고, qa 미검증): backend/app/modules/cost 신규(GET/POST/PATCH/cancel /cost-logs, /cost-logs/summary(명세 외 추가), GET /equipment-usages, /equipment/cost-summary). 회귀 406 통과, 선실패 86. 자동 승인: 편집 PATCH 누락 필드는 '변경 없음'(TC-FR-COST-08-02는 qa 정정), 현금/관리 총액은 ADR-0098 표(구매는 관리원가 제외, 보조금은 별도 보고), 장비 연결은 cost_log.source_table='equipment_code'(DDL 후속 검토), LAND_RENT_COST 시드 누락→DDL 29 시드 초안 항목, 비용 쓰기 API에 IdempotentRoute+require_operational_account 추가 지시(에이전트에 전달). qa 이월: tests/qa World.ids에 cost_log_id 등록, summary 엔드포인트 명세 반영(설계 후속), 선행 장비 모듈의 중복 라우트 정리. 다음: WO-301 추가분 완료 후 WO-302 시작.

78. WO-301 추가분 완료(자기보고): POST/PATCH/cancel /cost-logs에 IdempotentRoute+require_operational_account, 새 키 재시도 이중 처리 차단(중복 생성 409 CONFLICT, 두 번째 취소 409 INVALID_STATE_TRANSITION), 테스트 250 통과. 자동 승인: 중복 생성 규칙=같은 작형·항목·금액·일자·기준·장비 연결의 활성 수기 행. 한계: 멱등·운영계정 테스트는 선실패 JUnit 없음(RESULT에 기록; qa WO-316이 선실패 대용 변이 검증 요청), mypy 최종 줄바꿈 후 미재실행(qa 재실행), 고아 스키마 1개(test_2922e181). 주의: ruff가 backend/app/modules/sales/service.py 구문 오류 보고(WO-304 작업 중 파일, WO-304 완료 시 재확인). 다음: WO-302 시작.

79. WO-304 완료(자기보고, qa 미검증): backend/app/modules/sales 신규(판매 등록·정정·취소, GET /sales-logs, POST /sales-orders). 통합 269 통과, 선실패 236, 판매 FOR UPDATE 잠금+4병렬 초과 판매 차단, 확정 판매 취소 FARM_OWNER만, 저장 로트 있는 작형은 409(W4 WO-409), FW는 SALES 권한 없어 전부 403. 자동 승인(보수적 기본값): 초과 수량 422(TC-FR-SALE-06-09 따름), OTHER 채널명은 sales_channel_name을 응답·audit_log에만 보존(컬럼 추가는 DDL 29 초안 항목으로 총괄 기록), 새 키 재시도 이중 판매는 같은 내용 10분 내 409 CONFLICT, PENDING 정산 처리는 WO-306이 결정, POST /sales-orders는 0.5.3 목록 밖이라 멱등 키 없음. qa WO-316 이월: TC-FR-SALE-01-01(sales_channel '테스트' vs 01-08 모순)·SALE-07-02(필수 필드 제거 vs PATCH) 정정, World.ids sales_log_id·cost_log_id·harvest_log_id 등록, ruff 구문오류 재확인(sales 정상). 고아 스키마는 병렬 종료 후 sweep. 다음: WO-305(판매 확정) 시작.

80. WO-302 완료(자기보고, qa 미검증): cost_allocation(POST/PUT/cancel /cost-logs/allocations…)·subsidy(POST /cost-logs/subsidies) 신규. 221 통과, 선실패 78+수집오류 2, 멱등 5 시나리오·운영계정 403·FW 금액 403·롤백 포함. 자동 승인: 보조금 쓰기=FARM_OWNER만(TC-COST-04-01/03·07-01/03의 FARM_MANAGER 허용은 qa가 정정, FR·Permission 맵 v1.12 따름), 배분 기준 AREA/PERIOD/USAGE(USAGE는 allocated_amounts 필수), 단수는 0.01 버림+나머지 최대 가중 작형, 본문 추가 필드 incurred_date(기본 오늘 KST)·보조금 crop_cycle_id 필수, 배분 취소·보조금 POST에도 멱등+운영계정, 새 키 재시도 방어(PUT 409 CONCURRENT_UPDATE, 취소 409 INVALID_STATE_TRANSITION), 감사 entity_type=cost_log·entity_id=배분그룹. FR-COST-04는 WO-308이 손익 요약으로 같은 TC-ID를 증명할 때까지 Done 보류. qa 이월: World.ids allocation_group_id·cost_log_id 등록, 멱등 라우트에 Idempotency-Key 헤더 전송. WO-306 이후 직렬 구간이라 WO-232·305만 진행(동시 2).

81. WO-305 완료(자기보고, qa 미검증): sales_confirm(POST /sales-logs/{id}/confirm, GET /sales-logs/channel-summary)·approvals(GET /approvals/pending) 신규. 76 테스트 통과, 선실패 74(멱등 포함), 새 키 병렬 4건 중 확정 1건만 200. 자동 승인(보수적 기본값): 승인 대기 목록은 SALES_VIEW 선언(FW·CO·SA 403, FM·AM은 빈 목록 200 — ADR-0063 vs TC-FR-SALE-04-05는 qa 정정/설계 후속), 대기 목록에 본인 등록 판매 포함(ADR-0099 자기 확정 허용), 확정은 PENDING만·작형 IN_PROGRESS/HARVESTED/SETTLED, 확정 시각은 updated_at+audit(approved_at 열 없음), 알림 없음, 채널 비교는 순매출 내림차순·NULL 채널 UNSPECIFIED(케이스 기대 순서는 qa 확인). 이월: TC-FR-SALE-04-09의 정산 절반은 WO-306에서 증명. 판매 취소 시 PENDING 정산 처리는 WO-306에 지시(PENDING 정산 동반 취소, CONFIRMED 있으면 409). 다음: WO-306(정산) 시작, WO-232 진행 중(동시 2).

82. WO-232 완료(자기보고, qa 조건부 PASS): 사전 WO 독립 검증, 백엔드+qa 2999 중 2996 통과(실패 3=사진 멱등 xfail 해소 신호+World.ids cost_log_id QA-D-065 2건), 프런트 511·기본 Playwright 2회 연속 실패 0, 실백엔드 E2E 19건(W2 화면 대표 시나리오·사진 재시도·axe 0), sweep 0. 케이스 7행(WORK-07-10/11 재지정, 추가 WORK-07-14·06-18·10-19·10-20·LABOR-07-08; 총 1575). 결함 종결: QA-D-053·054·058·061·063, 057 BE. 신규 QA-D-064(SCR-LABOR-01 FM 하루 환산 입력 미표시, Medium), QA-D-065(Low). FR-WORK-07·WORK-10 Done 보류 해제(커밋 후 Evidence). 자동 승인: QA-D-064·057 FE는 소규모 FE WO-233으로 처리(발행·실행).

83. WO-233 완료(자기보고, qa 미검증): QA-D-064(SCR-LABOR-01 FM 하루 환산 읽기·저장: labor-settings GET + hours-only PATCH, SCR-WORK-01 UsagePanel도 동일)·QA-D-057 FE(취소 포함 필터, 취소 행 읽기 전용) 구현. 목 E2E 106 통과(선실패 5), vitest 512, typecheck 0, 실백엔드 labor 3/3(sweep 0). 주의: TC-FR-LABOR-04-06-E2E·07-04-E2E 단언을 'FM 저장 비활성'→'읽기·저장 가능'으로 변경(ADR-0177 §5 계약 변경, 케이스 ID 유지) — qa WO-316/329에서 정당성 확인·Spec_Ref 기록 필요. 미확인: 실백엔드에서 취소 포함 조회·FM 인력 정정 환산 시간 읽기(WO-224 real 스펙 시드 필요) → qa WO-329 이월. DEFECTS QA-D-064·057 FE Closed 갱신은 qa. WO-306 진행 중.

84. WO-306 완료(자기보고, 조건부 PASS, qa 미검증): backend/app/modules/settlement 신규(POST /sales-logs/{id}/settlement 즉시 CONFIRMED 201, POST /settlements/{id}/cancel). 정산 테스트 200 통과(선실패 194), 통합 678 통과+2(World.ids), sweep 0. 분리 승인=user_id 비교(SM+AM 겸직도 차단), 정산금액 서버 계산(판매−수수료−운송비−기타공제, 공제 초과 422). 자동 승인: 정산 POST는 PENDING 없이 바로 CONFIRMED(명세에 PENDING 확정 API 없음), 대기 목록=확정 판매 중 정산 없고 호출자가 확정하지 않은 것, settlement_amount는 서버 계산이라 입력 무시(TC-SETTLE-01-03·04-02 '제거 시 400'은 qa 정정), 판매 취소 시 PENDING 정산 연쇄 취소는 미구현(PENDING 정산이 API로 생성되지 않아 위험 낮음; 후속 항목), 입금 차단은 취소 안 된 payment_log만, 판매당 정산 1건은 FOR UPDATE로 보장. 후속 조치: approvals/sources.py 정산 소스 등록+가드 정교화를 a95eef34(WO-305 에이전트)에 지시, WO-307(입금) 시작.

85. approvals 정산 소스 등록 완료(자기보고): approvals/sources.py에 SETTLEMENT_CONFIRM 등록(settlement 공개 패키지만 import), 12 테스트(선실패 4), approvals·sales_confirm·settlement·route_lint 301 통과. 가드는 약화가 아니라 '단일 허용 지점(sources.py)' 방식으로 정교화(RESULT-WO-305 §9). 전체 권한 매트릭스는 World.ids 등록 전이라 미재실행(qa). TC-FR-SETTLE-01-01·01-05 BE 증명 완료 → 정산 FR 조건부 해소(qa 확인). 현재 진행 WO: 307 단독(직렬 구간: 308·310은 307 후).

86. WO-307 완료(자기보고, 조건부 PASS, qa 미검증): backend/app/modules/payment 신규(POST /settlements/{id}/payments, PATCH /payments/{id}, POST /payments/{id}/cancel, GET /settlements/{id}). payment 253 통과(선실패 253 전부), payment+settlement 453, sweep 0. 자동 승인(보수적 기본값): payment_log에 updated_at 없어 낙관적 잠금 값은 GREATEST(created_at, 최신 audit performed_at)로 파생(DDL 29 초안에 payment_log.updated_at·updated_by 추가 권장 기록), 입금 POST의 reason은 선택(TC-02-04·06-13 '없으면 400'은 qa 정정), PATCH 필수 필드 제거 케이스 TC-06-02 qa 정정, 초과 입금은 허용+경고+감사(OVERPAYMENT_WARNING; TC-06-18·명세 따름, WO 본문 '초과 거부' 폐기), 새 키 재시도 중복 판정=같은 정산·금액·paid_at·방법 10분 내 409, 입금 취소는 일반 라우트(0.5.3 목록 밖, 2회째 409), 잠금 순서 작형→정산→입금. WO-308이 입금 후 profit 재계산을 맡음(조회 시점 계산+upsert, 쓰기 훅은 공유 파일 변경 요청). qa 이월: World.ids settlement_log_id·payment_log_id. 다음: WO-308(손익)·WO-310(마감) 동시 시작.

87. WO-308 완료(자기보고, 조건부 PASS, qa 미검증): backend/app/modules/profit 신규(GET /crop-cycles/{id}/profit-summary, POST …/recalculate; PROFIT_VIEW). 단위 21+통합 95 통과(선실패 88+수집오류 2), WO 검증 849 통과+2(World.ids), sweep 0. 조회 시점 계산+두 기준 upsert(쓰기 훅 불필요). 자동 승인: 기본 기준 MANAGEMENT, basis/profit_basis 둘 다 허용(불일치 400 INVALID_QUERY), 손익분기는 확정 판매만(계산 불가 시 null+사유 코드), 목표 격차=실적−목표(목표 없으면 '목표 미설정'), loss_factors는 빈 목록(Extended 테이블 미접근), ADR-0101 §5 판매 전 예상값은 케이스 요구대로 null+사유(미구현). qa 이월: PERM 케이스 7건(01-03·02-02 등)의 '거부 역할'에 FO·FM·SM·AM 포함은 Permission 맵 v1.12(PROFIT_VIEW 부여)와 모순→케이스 정정, 명세 §13 loss_factors 예시(객체형) 설계 후속, World.ids profit 경로. WO-309(대시보드) 시작(WO-310 마감 진행 중).

88. WO-310 완료(자기보고, 조건부 PASS, qa 미검증): backend/app/modules/close_period 신규(close-monthly, close-season, reopen-requests POST/GET, reopen, GET close-status — QA-D-056 해소 후보). close_period 258 중 251 통과, 7 실패는 타 모듈(work_log·sales_confirm·settlement)이 close_guard보다 작형 상태를 먼저 검사해 INVALID_STATE_TRANSITION을 반환하는 문제. 선실패 235(87 실패+145 오류). 자동 승인 → ADR-0178 등록(마감 우선 판정, 시즌 마감은 SETTLED만·재오픈 시 SETTLED 복원, 월 마감 순서 규칙, 월·시즌 마감 FARM_OWNER, DDL 29 항목: payment_log.updated_at·updated_by·LAND_RENT_COST 시드·sales_channel_name·cost_log.equipment_code_id, 초과 입금 허용, 정산 즉시 CONFIRMED). 후속 WO-312(마감 우선 판정 3모듈+approvals 재오픈 소스 등록) 발행·시작. qa 이월: World.ids close_period_id, TC-FR-AUTH-22-10·22-01·22-13 정정, close-status SYS_ADMIN 불가·FW는 배정 작형만(CROP_CYCLE_VIEW) 수용.

89. WO-309 완료(자기보고, 조건부 PASS, qa 미검증): backend/app/modules/dashboard 신규(GET /dashboard/metrics, PROFIT_VIEW; scope=field|crop|farm_business, period=season_year). 신규 75 통과+profit 회귀 170, 선실패 74, sweep: 타 WO 스키마 3개만. 역할별 키만 제공(FO 손익·정산·미수금·작업·승인대기, FM 비용 합계·작업만, SM·AM 손익·정산·미수금), FW·CO·SA 403. 부분 정산 그룹은 PARTIALLY_CONFIRMED. 자동 승인: FW 대시보드는 별도 `GET /dashboard/worker`(WORK_LOG_VIEW, 배정 작형, 금액 키 없음)로 추가 지시(에이전트에 전달), /dashboard/metrics FW 403 유지, 케이스 03-02·05-02 vs 05-05 충돌은 qa 정정, 역할별 위젯 구성 보수적 기본값 수용, crop_cycle 목록 공개 함수 부재는 읽기 전용 SQL+소스 가드 수용(후속 list_cycles_of_farm). 다음: WO-311은 WO-312·309 후속 완료 후 시작(횡단 권한 모듈 중복 편집 방지).

90. WO-312 완료(자기보고): close_guard를 작형 상태 검사 앞으로 이동(work_log 등록·sales_confirm 확정·settlement 등록 + sales.create_order), approvals에 CLOSE_PERIOD_REOPEN 소스 등록(가드 불변), 실패 7건 해소(선실패 286 중 7), 회귀 1459 통과+2(qa World.ids close-monthly 해석기). 신규 재오픈 대기 테스트는 소스 등록과 같은 단계라 선실패 없음(RESULT 기록, qa 변이 검증). WO-311(횡단 권한) 시작(WO-309 /dashboard/worker 추가 병행).

91. WO-309 추가분 완료(자기보고): GET /dashboard/worker(WORK_LOG_VIEW, FW=배정 작형만, FO·FM=농장 전체 작형이되 본인 계획·일지만, 금액·단가·손익 키 없음), 신규 4 테스트 선실패 후 통과, dashboard 79 통과, ruff·mypy 0. 케이스 대응: 05-05 → /dashboard/worker(qa 재지정), 03-02·05-02 → /dashboard/metrics. WO-311 진행 중, 이후 qa WO-316.

92. WO-311 완료(자기보고, qa 미검증): 횡단 권한 214 신규 통합 테스트(tests/backend/integration/authz_xcut) 통과, 응용 코드 변경 0(금액 유출·권한 불일치 없음), 선실행 203 통과+10 실패(전부 테스트 오류, 약화 없이 수정), sweep 0. 확인: 승인 행위별 별도 권한 코드, FW 40+ 라우트 금액 키 없음, 38 W3 보호 라우트×7역할 시드 일치, 준비 계정 19 라우트 거부, 판매+정산 겸직자 정산 403. 공백: 손익확정 엔드포인트·권한 코드 없음(미추가, 설계 후속), '정지' 상태 DDL 없음(REMOVED·역할 회수·비활성 사용자로 대체), 본문 기반 라우트는 본문 오류 시 400이 준비 계정 403보다 먼저(결함 아님으로 수용), TC-FR-AUTH-19-05는 201(qa 정정). W3 백엔드 전부 자기보고 완료 → qa WO-316 시작.

93. WO-316 qa 조건부 PASS(독립 검증): W3 Core BE 312 케이스 통과(분할 실행 4960 통과·0 실패), ruff·mypy 0, sweep 0, 변이 10/10, 케이스 정정·재지정 39+PD-17 25+추가 10(1,585행), 신규 결함 QA-D-066~072. 총괄 조치: 낡은 중간 JUnit 3개 archive 이동 → trace_check 결함 0, trace_render 일치. 자동 승인(권장안): QA-D-066(approvals/pending 비권한자 빈 목록 vs 403)·071(순이익 정산공제 반영)은 설계 후속, QA-D-067·069·072 수정 WO-313(backend) 발행, FE WO-321~323(S10a) 시작.

94. WO-323 완료(자기보고, qa 미검증): FE 12 케이스(SCREEN 6·ROLE 6), E2E 106 통과, 단위 33, 실백엔드 2/2, 메뉴 28/28, sweep 0. 가정(자동 승인, PENDING 등록 대상): 구매자·채널 필수(API 기준), 기간/채널 필터는 클라이언트측, /auth/me에 business_type 추가 요청(후속), expected_updated_at 직접 전송, 마감 사전조회는 close-status API(ADR-0177) 활용 가능. WO-313(BE 후속) 발행.

95. WO-322 완료(자기보고, qa 미검증): FE 16 케이스 E2E 108 통과(데스크톱·모바일), axe 0, 단위 616, 실백엔드 2/2, sweep 0. 가정(자동 승인): 계량표 사진 미구현(업로드 API 없음), FW는 Permission seed 기준(명세와 충돌→설계 후속), 수분 필수(BE 기준), 판매량·마감 상태는 서버 409로 안내, 모바일은 온라인 전용+수동 재시도. 메뉴 spec·실백엔드 JUnit 미저장 → WO-329 qa 재실행. WO-324(정산·입금) 발행.

96. WO-321 완료(자기보고, qa 미검증): FE 20 케이스 + W2 반쪽 증명 4건(MATERIAL-03-04·LABOR-02-04·LABOR-03-04·EQUIP-02-04) E2E 136 통과(메뉴 28 포함), 단위 46, 실백엔드 3/3, axe 0. 실백엔드가 보조금 행 cost_detail_code_id null 반환 → 파서 수정. 가정(자동 승인): 인식기준 입력 없음(서버 기본 MANAGEMENT, 배지 표시), 배분그룹 GET 없음(목록 재구성), 준비계정 사전 비활성 불가(/auth/me 후속), 재오픈 링크는 WO-326 이후, 임차료(COST-06-04)는 mock만(LAND_RENT_COST 시드=DDL 29), 목록 500행 상한, SCR-EQUIP-01 '비용 추가' 연결은 equipment 폴더 후속. test_51bebc4d 고아 스키마는 병렬 WO 것으로 추정(WO-329에서 sweep). WO-325 발행.

97. WO-324 완료(자기보고, 조건부 PASS, qa 미검증): FE 12 케이스, E2E 128 통과, 단위 32, 실백엔드 4/4, 메뉴 28/28(병렬 병합 후 SYS_ADMIN 13·FARM_MANAGER 21·FIELD_WORKER 13 — WO-329 최종 대조). 조건: 정산 목록 API 없음 → ADR-0179 등록(GET settlements + /auth/me business_type), WO-314 발행(WO-313 종료 후 시작). SALES_MANAGER SETTLEMENT_VIEW 부재는 WO-327에서 점검(설계 후속). 임시 localStorage 대체는 후속 FE로 교체. WO-326 발행.

98. WO-325 완료(자기보고, 조건부 PASS, qa 미검증): FE 21 TC + COST-04-05의 SCR-PROFIT-01 몫 E2E 170 통과, 단위 26, 실백엔드 4/4, 메뉴 28/28(최종 SYS_ADMIN 13·FIELD_WORKER 13·FM 21·FO 25 — WO-329 대조). 자동 승인(권장안): ① 로그인 후 자동 랜딩은 WO-327에서 features/home/routes.ts+기존 3 spec 수정으로 처리(WO-325는 / 에 링크만), ② 현장작업자 홈은 /dashboard/worker 기준(명세 SCR-HOME-M-01과의 차이는 설계 후속), ③ period_type 대신 재배연도 선택, 기본 기준 CASH, ④ 순이익 정산공제(QA-D-071) 미결·서버값 표시, ⑤ 승인 카드 정산/마감 링크 파라미터는 WO-324·326 확정 후 WO-327에서 정합. WO-327 선행(WO-326) 대기, WO-314 선행(WO-313) 대기.

99. WO-326 완료(자기보고, qa 미검증): FE 9 TC(AUTH-20-06/07·21-04/05·22-14/15·WORK-09-02/03/04) E2E 80 통과, 단위 34, 실백엔드 6/6, 메뉴 28/28, 라우트 /close, /close/reopen?month= 또는 ?crop_cycle_id=. 자동 승인: 월마감 실행자는 ADR-0178·시드 기준 FARM_OWNER만(명세 FARM_MANAGER 기재는 설계 후속 정정), '마감 미리보기'는 안내문으로 대체, SYS_ADMIN은 메뉴 없음. 고아 test_* 스키마 48개(병렬 WO 잔재) → WO-329에서 sweep --drop. WO-327 발행(총괄 보충 6항).

100. WO-327 완료(자기보고, qa 미검증, 실백엔드 E2E 미실행 → WO-329에서): authz_xcut 104/104(9 TC, 7역할×10화면), 전체 E2E 회귀 2089 통과·1 skip(기존)·0 실패, 단위 710, typecheck·build 통과. 자동 승인: ① 마감 안내는 ClosedAwareBanner(26 PC 화면, 기존 문구 유지+재오픈 링크)로 대체(기존 단언 보존), ② 랜딩 / → /dashboard(PROFIT_VIEW·WORK_LOG_VIEW 보유자), 기존 4 spec 위치만 변경, ③ 승인 카드: 정산 /settlements, 재오픈 /close/reopen?close_period_id=, ④ SALES_MANAGER SETTLEMENT_VIEW 부재는 설계 후속(테스트가 현 상태 단언), ⑤ test_cases.csv SCREEN 4행(AUTH-03-02·04-02·12-02·19-02)의 대상 화면 재지정은 qa WO-329에서. 남은 W3: WO-313 진행 중 → WO-314 → WO-329.

101. WO-313 완료(자기보고): 단일 프로세스 `pytest tests/backend tests/qa` 4961 통과·0 실패·0 오류(1930초), ruff(대상 경로)·mypy 0, sweep --drop 98개 정리 후 0. QA-D-067·072 해결, 069 부분(잔여 154건은 일회성 스크립트 → CI 제외 경로, 자동 승인). WO-314 발행(ADR-0179).

102. WO-314 완료(자기보고): 단일 프로세스 4990 통과(4961+29 신규), ruff·mypy 0, 선실패 28/29. GET /farm-businesses/{id}/settlements(SETTLEMENT_VIEW, 서버계산 미수금), /auth/me business_type. 신규 케이스 제안 NEW-SETTLE-LIST-01~11·NEW-ME-BT-01~03(qa가 WO-329에서 catalog 추가). API 명세 Core v1.27 개정 필요(설계 후속). FE 대체 제거 WO-330 발행 → 이후 qa WO-329.

103. WO-330 완료(자기보고, qa 미검증): 정산 화면 서버 목록 전환(registry.ts 삭제·딥링크 유지), business_type(shell/me.ts·access.ts 최소 변경), 준비 계정 사전 비활성(판매·정산·비용), 전체 Playwright 2121 통과·1 skip(기존), 단위 721, 실백엔드 8/8(스펙 파일별 분리 실행 — 로그인 IP 제한 429), typecheck·build 통과. 신규 TC 제안 NEW-SETTLE-LIST-FE-01..04·NEW-PREP-FE-01..04. 후속(경미): 마감 화면 getFarmType→isPrepAccount, 목록 500행 상한. qa WO-329 발행.

104. ADR-0158(OpenRouter) 자동 승인·DECISIONS.md 등록(PD-13 해소): 보수적 기본값 — 모델명 미확정, 키·모델 설정 없으면 외부 호출 없이 스텁 모드, 제한값은 제안값 채택, 학습 비허용 옵션은 구현 시 공식 문서 확인(미확인 시 실호출 비활성). W4 WO는 PPM 발행(문서만) 후 W3 게이트(WO-329) 통과 뒤 실행(PD-14 겹침 없음).

105. PPM W4 WO 20개(WO-401~411·416·421~427·429)+W4_ORDER.md+PPM-W4-issue.md 발행 완료(문서만, 상태 '발행됨(선행 대기)', 선행 WO-329). 총괄 자동 승인: ADR-0180 등록(Core→Extended 예외 2건, loss_factors는 WO-407, 케이스-명세 6건 기본값, .env.example 변수명만 추가 허용). TC: BE 229·FE 83. 실행 순서 S1(404·405·410)→S2→S3→S4→S5(416)→F1~F3→S9(429), 동시 ≤3.

106. WO-329(qa W3 게이트) 조건부 PASS: 백엔드 단일 프로세스 4990 통과(52분), FE 단위 721·전체 Playwright 2121(1 skip 기존)·실백엔드 55 통과, 스모크 5 시나리오 이중 처리 0, sweep 0, public 77 불변, 사이드바 최종값 대조 일치. Core 감사: matrix Done 69/IP 58/NS 1, 커밋 Evidence만 없는 Done 후보 50 FR(w3_done_candidates.json; W2 보류 8 해소). test_cases 1,607행(22 추가, 4 재지정). 신규 결함 QA-D-073~077(Low). 총괄 조치: 낡은 JUnit(junit-fe-WO-327-matrix.xml) archive 이동 완료 → QA-D-075 해소. 후속 WO-331(BE: ID 정합·중복 라우트·@trace, core 주석 추가 승인)·WO-332(FE: ID 정합·profit.real 수정) 발행 → 완료 후 W3 커밋·Evidence·Done 전환 → W4 시작. 설계 후속 목록은 QA-WO-329.md §10(QA-D-066/071, SM 정산조회 권한, 명세-시드 차이 3, 계량표 업로드, API 명세 v1.27, 마감화면 isPrepAccount, 500행 상한).

107. W3 완료·커밋: ed8e46a(코드·문서, 467파일)·후속 Evidence 커밋. WO-331(BE: 단일 프로세스 5000 통과, ID 정합, 중복 라우트 제거, core @trace 주석)·WO-332(FE) 완료. matrix: Core 126/128 Done(남은 FR-AUTH-05·25는 W5 WO-501·502), 이번 55 FR Evidence 기록(scripts/w3_fill_evidence.py). trace_check 결함 0. 푸시 안 함. 다음: W4 S1(WO-404·405·410) 시작.

108. WO-410 완료(자기보고, 조건부 PASS, qa 미검증): data_source_ext(GET/PATCH /data-sources/{id}, source_badge·source_object·assert_selectable 공개 함수), data_source POST 필수 필드 강화(공유 파일 예외), 135 통과(신규 102), ruff·mypy 0. tests/qa 권한 매트릭스 2 실패는 World.ids에 source_id 해석기 미등록 때문 — WO-416에서 qa가 등록(404·405도 동일 예상, 의도된 대기). 자동 승인: DATASRC-02-02는 시드 기준(FM·SM·AM·CO 조회 가능), DATASRC-01-02는 PATCH 생략=무변경(qa 정정), 01-04/05 source_url 플레이스홀더→유효 URL, expected_updated_at 선택. WO-411(시장위험) 발행.

109. WO-405 완료(자기보고, qa 미검증): quality 모듈(POST/PATCH/cancel/GET /quality-tests, GET /crop-cycles/{id}/quality-rates), 공개 함수 get_quality_test·quality_rates_of_cycle·quality_summary_of_cycle, 227 통과(선실패 143F/40E/44P), ruff·mypy 0, 변이 2종 검출. 자동 승인: inspection_org·certificate_no는 DDL 컬럼 없음 → 400 거부 유지(DDL+ADR은 설계 후속, 보수적 기본값), QUAL-03-02 케이스 모순은 qa 정정(WO-416), 퍼센트 소수 1자리 반올림, 등급변경 PENDING 중 취소 409(WO-406이 공개 함수 제공 시 교체). 권한 매트릭스 해석기(quality_test_id)는 WO-416. WO-406 발행.

110. WO-411 완료(자기보고, qa 미검증): market_risk 모듈(unit-cost 2종, /market-risks CRUD·cancel), 276 통과(선실패 278F), ruff·mypy 0, HIGH 알림 수신자 SM·FM·FO(rules.ALERT_ROLES). 설계 공백: market_risk_log에 farm_business_id 없음 → ADR-0181 등록(DDL 29: market_risk_log.farm_business_id + ADR-0178 §5 네 항목; 초안·운영 적용 Gate 5), WO-412 발행(WO-404·406 종료 후 시작). 케이스-명세 차이(RISK-02-07 시드 기준, 02-11 PARTIAL_SALE, 01-03·04-04 플레이스홀더)는 WO-416 qa 정정. 가정(반올림 2자리, reference_gap 읽기 시 계산)은 수용.

111. WO-406 완료(자기보고, qa 미검증): quality_change 모듈(POST /quality-tests/{id}/grade-changes, GET /quality-grade-changes, GET /quality-tests/{id}/history, approve/reject — IdempotentRoute·준비계정 차단·마감→요청자≠승인자→PENDING 순), approvals/sources.py에 QUALITY_APPROVE 1건(가드 유지), 374 통과(선실패 70F/47E), 변이 2종 검출, 공개 함수 pending_grade_changes_for_caller·has_pending_change. 미적용: QA-D-066(approvals/router.py의 SALES_VIEW 403 → 빈 목록) — 허용 경로 밖·W3 테스트 영향 → 별도 소규모 BE WO(WO-413)로 처리 예정(자동 승인: ADR-0063 항목 4·ADR-0180 §3 기준 빈 목록, W3 케이스는 qa 정정). WO-405의 취소 시 PENDING 확인 쿼리는 import 순환 때문에 유지. WO-402 발행.

112. WO-404 완료(자기보고, qa 미검증): disaster 모듈 7 라우트(POST multipart 1~5장·PATCH·cancel·evidence-photos(멱등)·목록/상세·GET /crop-cycles/{id}/disaster-loss), 169 통과(선실패 114F), 변이 8종 검출, 공개 함수 disaster_loss_of_cycle 등. 자동 승인: evidence_photo.description 컬럼 없음 → ADR-0181 항목 3으로 DDL 29에 추가(서비스 반영은 후속), 증빙 사진 소유 확인 훅은 WO-407/408이 disaster의 공개 등록 함수로 inventory_txn 위임 등록 허용, 케이스-명세 차이(01-05/06 multipart, 01-02/03 PATCH 본문, 01-13/02-03 역할)는 WO-416 qa 정정, WO-404의 FW '본인 기록만' 규칙에 맞춘 resolver는 WO-416. WO-407(저장·loss_factors)·WO-412(DDL 29) 발행.

113. WO-412 완료(자기보고, 조건부 PASS, qa 미검증): database/ddl/029_draft_adr0178_0181.sql(market_risk_log.farm_business_id 백필→NOT NULL+인덱스, payment_log.updated_at/updated_by, sales_log.sales_channel_name, cost_log.equipment_code_id, LAND_RENT_COST 시드, evidence_photo.description), 001+004~029 임시 스키마 빌드 성공·시드 데이터 적용 검증, market_risk 서비스가 열 기준으로 변경(기존 단언 불변), 팩토리는 glob이라 변경 없음. 폴더 회귀(market_risk 276·db 64·payment 275·cost 100·sales 269·disaster 169·notification 111·material_stock 49·profit 95·settlement 200) 통과. 변경 단언 3곳(test_db_schema_cases: code_detail 106→107, cost 코드 25→26·14→15, 적용 파일 목록 029까지) — DDL 29 반영 정당. 후속: W3 파생 방식 교체 WO(payment updated_at·sales_channel_name·cost equipment link), 운영 적용(Gate 5) 전 market_risk_log 0행 확인. 신규 케이스 제안 NEW-RISK-FARM-01~04·NEW-DB-29-01(qa). WO-401 발행.

114. WO-402 완료(자기보고, qa 미검증): pest 모듈(POST/PATCH/cancel/photos/목록/상세, PEST-04는 Core /code-details 재사용), 175 통과(선실패 153F), 변이 3종 검출, 공개 함수 get_pest_log·pest_context_for_ai(conn,id)·link_ai_response(conn,id,resp)·register_ai_summary_provider·register_observation_target_check. 자동 승인: observation_photo 소유 확인은 pest 훅으로 위임(WO-401에 지시 완료), AI 조언 연결은 WO-403이 register_ai_summary_provider로 등록(PD-33 준수), growth_stage_code는 WO-401 공개 함수 후 WO-403이 연결, 케이스 차이(PEST-01-13 occurred_at→occurred_date, 플레이스홀더, RICE-DISEASE-* 미시드)는 qa 정정. 전체 repo ruff·mypy는 병렬 WO(storage·market_risk) 코드의 오류 표시 — WO-416에서 확인.

115. WO-401 완료(자기보고, qa 미검증): growth 모듈 8 엔드포인트(growth-stages 10단계, 관찰 CRUD·cancel·사진, growth-summary), 202 통과(선실패 201F), 변이 3종 검출, 공개 함수 growth_stage_at(conn, cycle, date)·list/get. 자동 승인: GROW-04-07/08은 명세(422)를 따름(qa 정정), 정상 본문에 측정값 1개 추가, '최고분얼기' 시드 없음→분얼기만 분얼수 필수, 마감 기준일 observed_date, 취소 시 사진 유지. 충돌: pest의 growth 사진 훅 테스트 1건 실패(훅 대상당 1개) → WO-403(총괄 보충)에서 해당 테스트만 pop/복원으로 수정 허용. WO-403(AI, 스텁 LLM) 발행.

116. WO-407 완료(자기보고, qa 미검증): storage 모듈 8 라우트(/storage-lots CRUD·cancel, transactions, transfers, GET /crop-cycles/{id}/storage-loss), 188 신규 통과·회귀 1,637 통과(선실패 189/190F), mypy 0, loss_factors 배선(손실요인 객체는 활성 로트 또는 재해 로그가 있을 때만, 순이익 불변). 자동 승인: ① loss_factors는 W3 가드(profit이 Extended import 금지) 때문에 직접 호출이 아닌 공급자 등록 훅(profit.register_loss_factors_provider, storage 로드 시 등록)으로 구현 — ADR-0180 §1의 의도와 동일하다고 해석(프로세스에서 storage가 import되지 않으면 [] 유지, 앱은 라우터 자동 로드로 항상 import), ② 재고 증빙 사진 소유 확인은 WO-408이 register_stock_evidence_check()를 로드 시 호출하고 재해 테스트 1건을 pop/복원으로 수정(허용), ③ W3 결함: harvest committed_quantity가 로트 입고를 이중 계산(initial_qty+INBOUND) → WO-409에서 선실패 테스트 후 수정. 케이스 차이(STORE-01-02 필수 필드, 02-13 inventory-txns, PERM 02-09·03-03)는 qa 정정. WO-408(폐기 증빙·승인)·WO-409(로트 배분 판매·FIFO) 발행.

117. WO-403 완료(자기보고, qa 미검증): integrations/llm(LlmClient·스텁·폴백·OpenRouter 어댑터·설정 팩토리, 키+모델 2개 모두 있어야 활성), pest_ai 5 라우트(POST /pest-logs/{id}/ai-advice, GET /ai-responses/{id}, PATCH review, review-history, feedback), 237 통과(선실패 95F/144E), 소켓 가드로 외부 호출 0, 요청 본문 6항목 화이트리스트+전송 직전 검사, 요청자≠검토자 403, REVIEWED는 source_ref 필수, 제한 30/일·5/분(429), 월 예산 상한(옵션), 둘 다 실패 시 503. 자동 승인(사후 승인): pest 테스트 test_pest_public.py 2건도 같은 시작 시 등록 충돌 수정(단언 약화 없음) 허용. 실호출은 DATA_COLLECTION_OPT_OUT_VERIFIED=False로 잠김(OpenRouter 문서 미확인) — Gate 5에서 공식 문서로 옵션명·엔드포인트 확인 후 해제(ADR-0158 보수적 기본값과 일치). 후속: pest 모듈에 범위 조회 공개 함수 추가(현재 pest_ai가 pest_disease_log 4열 직접 읽기). .env.example 변수 이름만 추가됨.

118. WO-409 완료(자기보고, qa 미검증): sales_lot 모듈(GET /sales-logs/{id}/allocations, /allocation-suggestion[FIFO 제안]; 쓰기는 Core sales에 allocations 형태로 연결, sales/lot_hook.py 확장점 — Core는 Extended import 안 함), 신규 193 통과·회귀 1,214 통과(선실패 155건 중 124F/2E), harvest committed_quantity 이중 계산 수정(GREATEST(initial_qty, ΣINBOUND)), W3 단언 1건 변경(로트 작형 판매 409→422, SALE-03-13·API 명세 Extended §6 근거). 결정: 로트 잔량 초과는 ADR-0180 §3에 따라 409(에이전트에 상수 2개 변경 지시), SALE-03-03·04 케이스 문구·SALE-03-11 정정은 WO-416. 한계: 훅 미등록 테스트 환경에서 배분된 판매의 PATCH/취소는 Core 방식으로 진행(앱은 항상 등록).

119. WO-408 완료(자기보고, qa 미검증): storage_disposal 모듈(POST /storage-lots/{id}/disposals[증빙 1~5장·PENDING], POST /inventory-txns/{id}/evidence-photos, approve·reject[IdempotentRoute·준비계정 403·마감 우선·요청자≠승인자·잔량 음수 409]), 176 통과·회귀 732 통과(선실패 124F/48E), 변이 2종 검출, 공개 함수 record_disposal_request·apply_disposal_decision·pending_disposals_for_caller, 로드 시 register_stock_evidence_check(), approvals/sources.py 1건, disaster 테스트 1건 pop/복원 수정(허용). 미처리: type 별칭(STORAGE_DISPOSAL/DISPOSAL)·QA-D-066는 approvals/router.py 수정 필요 → WO-413 발행(자동 승인: ADR-0063 항목 4·ADR-0180 §3 기준 빈 목록, 별칭 매핑, pest 범위 조회 공개 함수로 pest_ai 직접 SQL 제거). STORE-04-14↔04-01 모순은 qa 정정. inventory_txn updated_at 없음→로트 updated_at 기준 잠금 유지(이력 행 잠금은 DDL+ADR 필요, 후속). W4 백엔드 구현 11/11(자기보고) 완료 → WO-413 후 qa WO-416.
120. WO-409 후속 완료: 로트 잔량 초과 409 CONFLICT 반영(sales_lot·sales 회귀 461 통과, ruff 0), 합계 불일치·중복·무효 로트는 422 유지. SALE-03-11 케이스 정정은 WO-416.

121. WO-413 완료(자기보고, qa 미검증): approvals GET /pending 소속 멤버 200·빈 목록(QA-D-066 해소 시도; 린터 R3 유지, 소속 없음·타 농가 403, SALES_VIEW 없는 호출자 응답 amount 제거), type 별칭 STORAGE_DISPOSAL/DISPOSAL→STORAGE_APPROVE, pest.pest_scope 공개 함수·pest_ai 직접 SQL 제거, 회귀 1,502 통과·0 실패, W3 단언 6곳 최소 수정(원문·사유 RESULT §③; ADR-0063 항목 4·ADR-0180 §3 근거). qa 이월: tests/qa/test_w3_gate.py·test_permission_matrix.py의 해당 라우트 예외 등재, SALE-04-05·AUTH-22-13·SETTLE-01-05 케이스 정정, QA-D-066 종결. W4 백엔드 구현 12/12 완료(자기보고) → qa WO-416 발행(총괄 보충 9항).

122. WO-416(qa W4 BE 게이트) 조건부 PASS: W4 BE 229/229 독립 통과(최종 JUnit 기준 qa 추가 포함 241/241), 최초 단일 프로세스 7096건 7088 통과·8 실패(41분; 3건 하네스 수정, 5건 backend 소유 회귀 QA-D-079~081) → 최종 7138건 7133 통과·5 실패(그 5건), 변이 16종 모두 탐지, NULL-safe 역방향·보안(AI 요청 본문·소켓 가드·실호출 잠금·비밀 0)·sweep 0·public 77 불변·DDL 029 빌드 확인. 케이스 CSV 1,607→1,620(정정 41·PD-17 재지정 18·신규 13), matrix 30행 갱신(Extended 27 FR BE Done·Overall In Progress, Core AUTH-04·AUTH-12·MASTER-08 Test Failing → 수정 후 복구), 신규 결함 QA-D-078~087(QA-D-066 Closed). 자동 승인: ADR-0180 §6 보완(approvals/sources.py=승인 소스 단일 import 허용 지점, QA-D-078 해소), QA-D-083(등록 POST 중복 제출)·084(PENDING_REVIEW 출처 선택 기준)·082 일부는 설계 후속, 후속 BE WO-414(079·080·081·082·085·086·087)와 FE F1(WO-422·423) 병행 발행, WO-427은 슬롯 확보 후.

123. WO-414 완료(자기보고, 조건부, qa 미검증): QA-D-079(MASTER-08-06 14→15+LAND_RENT_COST 단언), 080(authz_xcut intersection 최소 수정), 081(fw_scene W4 기록 6종, authz_xcut 214 통과), 082(approvals 응답 type STORAGE_APPROVE→STORAGE_DISPOSAL, 입력 필터·KNOWN_TYPES 불변), 085(growth·pest·disaster·market_risk 목록 N+1 제거, strict xfail 표식 제거 후 통과), 086(ruff 0, mypy 319 파일 0), 087(@trace FR-QUAL-05·06), 083은 설계 후속 유지. 회귀 2,807 통과·3 실패: ① tests/qa/test_w4_gate.py:637가 STORAGE_APPROVE 기대(QA-D-082 후속 → qa가 STORAGE_DISPOSAL로 정정), ②③ test_w2_gate의 /files FW 403 2건은 files 폴더와 같은 프로세스에서만 실패(전역 소유 확인 등록 순서 추정 → WO-429 단일 프로세스에서 재확인). 자동 승인: 응답 type 값은 Extended 명세 v1.10에 따라 STORAGE_DISPOSAL(ADR-0180 §7 추가, ADR-0063·Core 명세 표기는 후속 정렬), WO-425·427에 반영. 선실패 JUnit은 N+1 건만 있고 나머지는 WO-416 기록 인용(증거 갭 수용). qa 이월: trace_check --write(AUTH-04·12·MASTER-08·QUAL-05·06). WO-427 발행.

124. WO-422 완료(자기보고, qa 미검증): SCR-PEST-M-01(/m/pest/new)·SCR-PEST-01(/pest)·SCR-PEST-02(/pest/ai-reviews)·AiAdviceCard(참고용 배너·신뢰도·검토 상태·면책 고정 순서), FE 13 케이스, E2E 140/140(데스크톱·모바일), axe 0, 단위 59(전체 870), 실백엔드 5/5(스펙 2개 분리), 메뉴 28/28, sweep 0. 자동 승인: 사진 description은 화면이 기본값 '병해충 현장 사진' 전송(서버 필수·명세 없음), 상세 ai_advice 요약은 상세 열 때 1회 추가 조회, FR-PEST-04는 Core 코드 엔드포인트 재사용(04-06·04-07 증명, 04-08 OFFLINE '해당 없음'), FW가 /pest 진입 시 /m/pest/new로 리다이렉트, 피드백 rating은 HELPFUL/NOT_HELPFUL. 후속(shell·home 동결 → WO-429/별도 FE WO): FW에게만 SCR-PEST 메뉴 숨김 규칙(shell), MobileHomePage 병해충 빠른입력 → /m/pest/new 연결. NFR-PEST-01 TC는 qa/W5. WO-421(생육 화면) 발행.

125. WO-423 완료(자기보고, qa 미검증): SCR-DISASTER PC(/disaster)·모바일(/m/disaster/new)·증빙 사진 모달, FE 13 케이스, E2E 124/124(PW_WORKERS=3 3회 연속), 단위 51, 실백엔드 4/4, 메뉴 28/28, axe 0, sweep 0. 실백엔드 발견: disaster-loss 금액이 Decimal 문자열("1000")·기록은 숫자 → types.ts가 둘 다 허용(API 명세 Extended 개정 목록에 금액 직렬화 형식 추가). 자동 승인: PC에 생성 버튼 없음(명세 v1.15), OFFLINE 골격 4건은 ADR-0065 근거 '해당 없음'+같은 TC-ID로 저장 차단·입력 보존·재시도 단언(qa 확인), 작성자 열 '본인/다른 사용자', 사진 설명은 입력만(DDL 29 반영 후 표시). FW는 손실액 관련 UI·요청 전부 없음. 공유 파일 후속은 WO-428(소규모 FE 통합 WO, F2 이후)로 묶음: MobileHomePage 병해충·재해 빠른입력 링크 활성화(+home_mobile.spec 단언), features/profit '재해 손실 보기' 링크, shell FW용 SCR-PEST 메뉴 숨김. WO-424(품질 화면) 발행.

126. WO-427 완료(자기보고, 조건부 PASS, qa 미검증): SCR-MASTER-04 Extended 필드 활성(이용범위·확인일·제한사항 필수, 재확인 PATCH+사유, 사용 금지), SourceBadge 공통 배지, SCR-RISK-01(/market-risks 목록·기록·HIGH 알림 확인·정정·취소)·SCR-RISK-M-01(/m/market-risks/:riskId 읽기 전용), FE 16 케이스 E2E 136/136, W1 master E2E 164→164(감소 0), 메뉴 28/28, 단위 47(전체 878; 1파일 실패는 병렬 WO-421 테스트), 실백엔드 3스펙 8/8, sweep 0. 자동 승인: W1 master 테스트 1건(TC-FR-MASTER-03-05) Extended 필드 disabled→enabled 반전(Extended 명세 요구), 검토 상태 라벨 '제한 활용'/'승인'→'제한 사용'/'사용 가능'(명세 §0.7), FM은 시드 기준 조회 전용, OFFLINE 골격 4건은 PC 폼·재확인 대화상자·모바일 알림 화면에서 입력 보존·재시도 증명(qa 확인). 후속 WO-428에 추가: features/notification/rules.ts의 MVP-Extended 차단 해제(시장위험 알림 열기)와 해당 W2 테스트 정합(TC-FR-RISK-04-07 SCR-NOTIF-01 구간). trace_check가 junit-first-WO-427*.xml·junit-fe-WO-427-run1.xml 때문에 DATASRC-01·02를 Failing으로 표시할 수 있음 → qa WO-429에서 정리·재계산. WO-425(저장·폐기 화면) 발행.

127. WO-421 완료(자기보고, qa 미검증): SCR-GROW-M-01(/m/growth/new)·SCR-GROW-01(/growth)·SCR-GROW-02(/growth/summary), FE 13 케이스 E2E 108/108, axe 0, 단위 29(전체 907; 3파일 실패는 병렬 WO-424), 실백엔드 5/5, 메뉴 28/28, sweep 0. 필수 항목은 서버 required_fields(잠정 표시), 마감은 close-status 사전 확인(ADR-0177)+서버 409 최종. 자동 승인: 사진 description 기본값 '생육조사 현장 사진', 측정 항목 7개(서버·ADR-0056 기준), FW 본인 기록 정정 모바일 화면은 명세 없어 미구현(correctionAccess 단위 테스트만; 설계 후속), OFFLINE 골격 4건 '해당 없음'(01-13·03-06·04-06 입력 보존·저장 차단·복구 후 1건 증명, 02-06 읽기 화면 재시도 안내; qa 확인), 품질 링크 /quality(미등록 시 비활성). WO-428 추가 항목: FW용 SCR-GROW 메뉴 숨김, 모바일 홈 생육 빠른입력 → /m/growth/new. WO-426(로트 배분 판매 화면) 발행.

128. WO-424 완료(자기보고, qa 미검증): SCR-QUAL-01·02(품질검사·등급 변경 승인), FE 12 케이스 E2E 166/166(데스크톱·모바일), 단위 43, 메뉴 28/28, 실백엔드 8/8(스펙 2개 분리), axe 0, sweep 0. 승인·반려 의도당 Idempotency-Key 1개, 요청자 본인 비활성+사유, 준비 계정 사전 비활성, 승인 후 '기존 판매 단가 불변' 안내, 승인 대기 목록은 GET /quality-grade-changes?status=PENDING(통합 /approvals/pending 아님 → QA-D-082 영향 없음). 자동 승인: inspection_org·certificate_no 입력칸 없음(DDL 열 없음), 수분율 필수(API 기준), 등급 변경 대기 중 측정값 정정은 서버 허용을 따름(취소만 비활성), '요청 취소(요청자 본인)'는 API 없어 미구현, 변경 요청 폼은 SCR-QUAL-01 링크(?test=<id>)로 SCR-QUAL-02 폼 오픈, 반려 사유는 audit_log에만(이력 미표시), 거래처 등급 코드 없음, 코드 조회 권한 없는 조회 전용 역할의 등급명은 코드값 대체 표시(실백엔드 미확인 → WO-429 확인), OFFLINE '해당 없음'(PC·온라인 전용). 사이드바 스냅샷 최종 대조는 WO-429. 설계 후속: 1·4·6 항목.

129. WO-426 완료(자기보고, qa 미검증): features/sales_lot(LotAllocationSection·SaleAllocations), SCR-SALE-01 로트 배분 입력·합계 검증·FIFO 제안(입력란만 채움)·서버 422/409 표시, SCR-SALE-02 배분 내역·정정(전체 allocations 전송)·취소 시 재고 복원 안내, FE 4 케이스(SALE-03-08·03-09·08-04·08-05), W3 판매 e2e 106 기준선→최종 164(감소 0), 단위 1,027, 메뉴 28/28, 실백엔드 3/3, 접근성 0, sweep 0. 장착 지점 2파일 최소 변경(SaleRegisterPage +20/-14, SaleDetail +18/-6), W3 단언 불변. 자동 승인·후속: SALES_MANAGER는 시드상 STORAGE_VIEW가 없어 GET /storage-lots 403 → 제안 조회로 로트 파악(재고 0 로트만 있는 작형은 '로트 없음'으로 보임; 권한 부여 또는 판매 쪽 로트 조회 제공은 설계 후속·ADR 필요), 품질등급 선택(quality_grade_detail_id)은 WO 범위 밖 → 설계 후속, 정정 폼 제안 버튼 없음, 판매 화면 PC 전용이라 OFFLINE '해당 없음'. 남은 프런트: WO-425 → WO-428(단독) → qa WO-429.

130. WO-425 완료(자기보고, qa 미검증): SCR-STORE-01·02·03(PC)·SCR-STORE-M-01(모바일) 4 라우트, FE 12 케이스 E2E 154/154(PW_WORKERS=3), 단위 51(전체 1,027), 메뉴 28/28, 실백엔드 11/11(스펙 2개 분리), typecheck 0, build, sweep 0. 구현 결함 3건 발견·수정(이동 뒤 도착 로트 초기화, lotId 변경 재조회 누락, 승인 409 뒤 안내 배너 소실; run1 JUnit 이력 보존). 폐기 승인·반려 의도당 키 1개, 요청자 본인 비활성+사유, 잔량·승인 대기 폐기량은 서버 값 별도 표시, 금액은 PROFIT_VIEW만. 자동 승인: M-01 증빙 1~5장(API·ADR-0106 기준, 명세 1장은 정정 후속), /approvals/pending 항목에 로트 id·수량·사유·사진 없음 → title 파싱+보충 조회(항목 확장은 설계 후속), 본인 요청은 목록에서 제외돼 '본인 승인 비활성'은 딥링크로만 확인, 입고 가능 수량 읽기 API 없음(규칙 안내+서버 409), CONSULTANT 금액 비표시, OFFLINE 4건(01-10·02-12·03-06·04-17) '저장 차단+입력 유지+재시도 1건' 단언. 승인 시 잔량 부족·마감 월 409는 실백엔드 미확인(모의만) → WO-429 확인. WO-428에 홈 폐기 진입점·승인 대기 카드 연결 추가. W4 FE 구현 7/7 완료(자기보고) → WO-428 발행.

131. WO-428 완료(자기보고, qa 미검증): 모바일 홈 +기록 4개 버튼 링크화(growth·pest·disaster·storage 폐기, 권한 없으면 사유와 비활성), 손익 '재해 손실 보기'→/disaster?crop_cycle_id=, shell(navTree.ts·SidebarNav.vue) FW만의 SCR-PEST·SCR-GROW 메뉴 숨김(모든 활성 역할이 FW일 때만), 알림 시장위험 열기(MARKET_RISK_VIEW 보유 시), PC 홈 승인 카드 STORAGE_DISPOSAL→/storage/disposals·QUALITY_APPROVE→/quality/grade-changes. 전체 Playwright 3,077 통과·1 skip(기존)·0 실패(A 1,148·B 498·C 736·D 695), vitest 1,033, typecheck·build. 변경 단언(홈 PLAN-04-04, 알림 PLAN-06-07, 손익 rules.test, menu_screen 이름 루프) 원문·사유 RESULT §② 기록. 사이드바 최종 스냅샷: FO 25·FM 21·FW 8(10→8)·SA 6. *.real.ts(menu_real·smoke_roles_real)는 미실행(FW 기대 8) → WO-429 재확인. 단위 선실패 JUnit 없음(E2E 선실패로 대체). 알림 모바일 오프라인 TC-FR-PLAN-06-08이 선실패 실행에서 1회 실패(원인 불명, 이후 미재현) → WO-429 확인. W4 FE 구현 8/8(자기보고) → qa WO-429 발행(W4 게이트).

132. PPM W5 WO 6개(WO-501~506)·W5_ORDER.md·PPM-W5-issue.md 발행 완료(문서만, '발행됨(선행 대기)', 선행 WO-429). 자동 승인(권장안): ① Gate 4 종료 판정은 PERF·LOAD·SEC·E2E 미달=미완료, 로컬로 판정 불가한 NFR 4건(NFR-13 월 가용성, NFR-15 백업 스케줄 산출물, NFR-16 로그 회전·보관, NFR-WORK-01 현장 사용자 5회)은 통과로 만들지 않고 사유 기록 skip으로 두어 nfr_gate가 미통과로 세게 함 → Gate 5/6 이월(약화 금지), ② 성능 측정은 로컬 기준(워커 2, 3회 모두 충족, 로그인 제한 우회 금지), ③ k6는 PD-03 권장안에 따라 WO-504 전 메인 세션이 로컬 설치(미설치면 WO-504 정지), 대체 도구로 통과 금지, ④ PRD NFR-21 '손익확정' 감사 대상은 API에 행위 없음 → 존재하는 4종(판매확정·정산확정·월마감·권한변경)만 검증, 공백은 PM 후속, ⑤ 케이스 오류(TC-NFR-09-01 400 vs 413, AUTH-25 오타·UT-88)는 qa 정정, ⑥ 후속 수정 WO 후보 B-1(BE: payment updated_at·sales_channel_name·cost equipment_code_id·evidence_photo.description 파생 방식 교체; ADR 추가 불요), B-2(FE: 등록 POST 중복 제출 버튼 비활성), B-3~B-5(위반·미달 수정)는 해당 qa WO 결과 후 총괄이 발행, ⑦ ADR이 필요한 설계 후속(SALES_MANAGER STORAGE_VIEW·SETTLEMENT_VIEW, QA-D-071, Idempotency-Key 확장, inspection_org·certificate_no, API 명세 개정)은 현행 유지로 WO-506 이월표에, ⑧ 실백엔드 E2E는 reports/real-backend-8000.lock 잠금으로 1 WO씩, ⑨ GitHub Actions 첫 실행·운영 DDL 적용·배포·AI 실호출·실 SMS·CLAUDE.md 낡은 문장 정정 목록은 WO-506 Gate 5 인계표. 포트: Playwright 5201~5208, uvicorn 8104·8105. 실행 순서 S1 WO-501∥503∥505 → S2 WO-504(단독) → S3 WO-502+후속 → S4 WO-506.

133. WO-429(qa W4 게이트) 조건부 PASS: 백엔드 단일 프로세스 7,150/7,150(최초 7,141건 중 1 실패=qa 소유 test_w4_gate:637 STORAGE_APPROVE→STORAGE_DISPOSAL 정정, 이후 전부 통과), ruff·mypy 0, 단위 1,033·Playwright 3,020 고유(1 skip 기존)·실백엔드 21세션 71건 통과, 스모크 W4 9건, 사이드바 실브라우저 FO 25·FM 21·FW 8·SA 6 일치(SM 8·AM 10·CO 9는 시드 재계산 일치), sweep 0, public 77 불변. 케이스 1,620→1,622, 모바일 OFFLINE 골격 20행 재정의(ADR-0065: 저장 차단·안내·입력 보존·재시도 1건, 원문 보존). 신규 결함 QA-D-088(Medium: SCR-PROFIT-01이 loss_factors 객체를 못 읽음, 모의 서버가 목록 형태만 써서 통과) → WO-434, QA-D-089(Info). 총괄 조치: W4 커밋 3824d8d(424파일, 푸시 안 함)·Evidence 커밋(27 FR, scripts/w4_fill_evidence.py). Done 153/157 = Core 126/128 + Extended 27/29. 보류: FR-DISASTER-02·FR-STORE-03(QA-D-088→WO-434), FR-AUTH-05·25(W5). trace_check 결함 0. 설계 후속 23항은 QA-WO-429.md §10. WO-434 발행, W5 S1은 WO-434(FE)와 파일 충돌 없는 WO-501(BE qa)부터.

134. WO-434 완료(자기보고, qa 미검증)·커밋: SCR-PROFIT-01 parseLoss가 서버 loss_factors 객체(5키)를 한국어 라벨·단위로 표시(저장 손실 수량 kg·금액 원·kg당 생산원가·재해 손실 추정액+추정값 태그, null은 '산출 불가', []·구 목록형 호환), 모의 서버를 실제 객체 형태로 맞춤, 단위 6·모의 E2E 14·실백엔드 3 통과, profit E2E 188/188(기존 174 유지)·메뉴 30/30·단위 1,039, 선실패 확인. TC-FR-DISASTER-02-08·TC-FR-STORE-03-08 E2E 작성(같은 TC-ID, 모의 서버 응답으로 증명). 남은 일: matrix 재계산(FR-DISASTER-02·FR-STORE-03 Test Written→Passing)과 Evidence는 WO-501(qa)이 matrix를 만지는 중이라 WO-501 종료 후 총괄이 trace_check --write + w4_fill_evidence로 처리. W5 S1 WO-503·505 발행.

135. WO-503 완료(qa, 자기보고·독립 재실행 포함): 스모크 5 시나리오+Extended 변형을 smoke_w5_chain.real.ts 한 실백엔드 스펙으로 연속 실행(가입 스텁 OTP→준비 계정→필지·작형→전환→작업·비용→수확→판매→정산→입금→손익→월마감→재오픈, 4회 연속 통과·이중 처리 0·22초), 위험 회귀 21 프로브(마감·분리 승인·멱등·오프라인·권한) 21/21, 변이 15규칙 19프로브 전부 검출, tests/qa 190 통과(WO-429 기준 감소 0), 사이드바 FO 25·FM 21·FW 8·SM 8·AM 10(SA 6·CO 9 시드 재계산), 구현 결함 0. 신규 결함 QA-D-097(Medium, CI 배선 공백): PR 단계 smoke는 login_smoke·shell_me뿐이고 ci_select_tests.py는 백엔드 통합만 선택 → 시험 전략 §6의 5 시나리오가 PR에서 안 돌음. .github/**는 qa WO가 수정 불가 → 총괄이 CI 배선 소규모 WO(WO-435)로 처리(자동 승인; 첫 GitHub Actions 실행은 원격·푸시가 필요해 사용자 몫). 기타: 준비 계정의 금액 읽기 허용 여부 합격 기준 미정(현재 200, 단언 안 함), 409 CLOSED_PERIOD 응답이 멱등 저장돼 재오픈 후 같은 키 재시도는 낡은 409(설계 ADR-0157, 마감 화면은 4xx 후 새 키), trace_render --check 불일치는 WO-501이 csv를 병렬 수정 중이어서(WO-506 항목). 

136. WO-435 완료(자기보고, 정적 검증만): ci.yml에 smoke-real 잡(postgis 서비스 컨테이너·scripts/ci_real_smoke.sh → real_driver.py → smoke_w5_chain.real.ts, 실패 시 잡 실패, JUnit 아티팩트 junit-frontend-real-smoke, trace 잡이 smoke-real 대기), 시크릿 불사용(무작위 비밀번호·JWT 키 db_bootstrap.sh), 로그인 IP 제한 우회 없음, 정적 테스트 tests/qa/test_ci_smoke_wiring.py 6건+test_ci_tools 12 통과. 첫 실제 실행은 원격·푸시 필요 → 사용자 몫(Gate 5 인계표): npx.cmd shim, DDL 적용 권한, 포트 5201·8000 기동 시간 확인, uvicorn 출력이 DEVNULL이라 실패 시 로그 빈약(후속 WO 후보). QA-D-097은 첫 원격 실행 통과 후 종결.

137. WO-501 완료(qa, 조건부 PASS, 자기보고): 변경 라우트 140개 중 DELETE는 DELETE /me/push-subscriptions/{id}(is_active=false) 1건뿐, 앱 코드 물리 DELETE는 core/idempotency.py 2곳(ADR-0157), DB DELETE 권한은 idempotency_key 1개 테이블뿐 → 삭제 금지 위반 0. 카탈로그 BE 94건 전부 통과, 보강 TC-FR-AUTH-25-95~228·AUTH-05-05·06 추가, 정정 10행, 최초 전체 단일 프로세스 7,436건 중 7,420 통과·15 xfail·1 실패(QA-D-097 qa 정정·Closed), 최종 418 통과·15 xfail, 감소 0. 신규 결함 QA-D-090(Medium: lease-contracts·work-plans·crop-cycles·fields PATCH 사유 없이 200), 091(Medium: DDL 29 열 4개 미사용), 092(Medium: include_cancelled 5개 목록 무시), 093(High: FW가 타인 수확 기록 PATCH·취소 가능), 094(Low: @trace 없음), 095·096(Info) — strict xfail 15건으로 고정. 자동 승인: ADR-0182 등록(결정 1 사유 필수 권장안 A, 2 FW 본인 기록, 3 include_cancelled, 4 DDL 29 열 사용, 5 @trace, 6 095·096 현행 유지), WO-436(BE: 090~094, WO-505 종료 후 시작), WO-437(FE: 4개 정정 폼 사유 입력, WO-436 후). FR-AUTH-05·25는 BE @trace(QA-D-094)·FE(WO-502) 후 Done.

138. WO-505 완료(qa, 조건부 PASS, 자기보고): NFR 13건 중 9 통과(NFR-09 업로드 10MiB/413/415·NFR-19 Argon2id·JWT 15분/14일·회전·NFR-20 236 라우트 가드·NFR-21 감사 4종+시즌마감·재오픈·NFR-14 로컬 복구 리허설 2.17초·NFR-17 감사·접속 로그 삭제 불가·NFR-WORK-02 10/10·NFR-DATASRC-01·NFR-PEST-01), 4 사유 기록 skip(NFR-13 월 가용성·NFR-15 백업 스케줄·NFR-16 로그 회전·NFR-WORK-01 현장 사용자 5회) → nfr_gate 미통과로 Gate 5/6 이월, 실패 0. axe 전수 14/14(7역할·데스크톱+모바일, 26 사이드바 라우트+10 /m/* 라우트) serious·critical 0. 케이스 정정 TC-NFR-09-01(400→413, 원문 보존). 신규 결함 QA-D-098(Low: auth 토큰 응답에 Cache-Control: no-store 없음), 099(Low: 인증 전 60MiB 멀티파트 본문 수신 후 401 → 프록시·본문 크기 제한 Gate 5), 기존 QA-D-001·002·026 Open·010~025 일부 수정 확인. 자동 승인: 098은 WO-436에 포함(기존 단언 불변), 099는 Gate 5 프록시로 이월, NFR 카탈로그 분리(로컬/배포·현장)는 선택 사항으로 WO-506 인계표, pip-audit·npm audit는 네트워크·설치 필요 → WO-506 인계. 로컬 리허설은 소규모 데이터(79 테이블·587행)라 운영 복구 시간 증거 아님. WO-436(BE 수정) 발행.

139. k6 설치(PD-03 권장안): winget MSI는 관리자 승인 대기로 멈춰 취소하고, 공식 릴리스 zip을 포터블로 받아 D:\WKS\tools\k6\k6-v2.4.0-windows-amd64\k6.exe(저장소 밖)에 설치, k6 v2.4.0 동작 확인. WO-504 총괄 보충에 경로 기록. 점검: WO-436 진행 중(단계4 QA-D-091 진행, 로그 05:33).

140. WO-436 완료(자기보고): QA-D-093(FW 타인 수확 기록 403, FO·FM 무제한)·090(필지·작형·작업계획·임대차 PATCH reason 필수 400)·092(include_cancelled 5개 목록, 기본 제외·합계는 살아 있는 행만)·091(DDL 29 열 직접 사용: payment updated_at/updated_by 낙관적 잠금·sales_channel_name 저장·cost equipment_code_id[구 source_table 행도 읽음]·evidence_photo.description)·094(@trace 주석)·098(auth 응답 Cache-Control: no-store·Pragma: no-cache) 구현. WO-501 xfail 15건+WO-505 098 xfail 1건 모두 통과로 전환(표식만 제거), 회귀 방지 4건 추가, xcut_audit 248 통과, 영향 폴더 A 2,013·B 2,935 통과(xfail 4건=QA-D-001·002·026·099 열린 결함), ruff·mypy·sweep 0. 정정된 기존 테스트(원문·사유 RESULT-WO-436 ③): PATCH 본문 reason 추가, FW 행은 본인 작성 수확 기록으로 시험, COST-08-11 source_table 단언→열 단언. Gate 5 선결 조건: 코드가 DDL 29 열을 직접 쓰므로 운영 farm_db에 DDL 29(019~029 전부) 적용 후에만 배포 가능(운영 public에는 아직 없음). API 명세 후속 개정: 4행 reason(필수)·include_cancelled 5개·사진 description. WO-437(FE: 정정 폼 사유 입력·등록 중복 제출 방지·실백엔드 스펙 보정) 발행, 이어서 WO-502→WO-504(성능, 단독)→WO-506.

141. WO-437 완료(자기보고, qa 미검증)·W5 중간 커밋: 필지 수정(SCR-FIELD-01)·작형 목표 수정(SCR-CYCLE-02) 사유 선택→필수(변경이 있을 때만 검사; 바뀐 게 없으면 요청 없이 '변경된 내용이 없습니다.'), 임대차 수정(SCR-FIELD-02) 사유 입력란 신설, 작업계획 정정은 기존 구현을 테스트로 증명, 재해(모바일)·시장위험·저장 입고·폐기(모바일)·품질 등록 5폼 더블클릭 POST 1건 증명(e2e/xcut_dupsubmit), 모의 서버 fakeField·fakeCycle이 사유 없는 PATCH를 400으로 거절, 전체 E2E 3,080 통과·4 skip(기존 1+NFR 사유 skip)·0 실패, 단위 1,042, build·tsc 0(테스트 tsc는 다른 WO의 e2e/nfr·smoke의 node:* 타입 오류 TS2591·TS2559). 실백엔드 PATCH 직접 호출처 0건이라 보정 불요. 선실패 E2E 8·단위 3. W5 중간 커밋 완료(WO-501·503·505·435·436·437, 126파일; hash는 git log), 푸시 안 함. Evidence 기록(FR-FIELD-01·04, CYCLE-07, PLAN-02 등 재계산 Done 유지·FR-AUTH-05·25)은 WO-506 이후. 다음: WO-502(FE, 5202대) → WO-504(성능, 단독, k6 포터블) → WO-506.

142. WO-504(성능·부하 NFR qa, 자기보고) 판정 FAIL(릴리스 게이트 2건): 측정은 한도 중단 전에 이미 끝나 있어(PERF 5건×3회 + LOAD 30분) 재측정 없이 수집. 환경: i7-1360P 12코어/16스레드·15.7GB·PG 15.18(shared_buffers 128MB 기본)·uvicorn 워커 2·k6 v2.4.0·시드 사용자 500·농가 200·작형 1,195(한 농가 200). 통과: NFR-04(일반 조회 p95 120ms/2s)·05(등록·수정 29ms/3s)·06(코드·기준정보 12ms/1s)·08(손익 50ms/5s). 실패: NFR-07 대시보드 p95 60,001ms(타임아웃; VU 1명도 3.2초)·NFR-03 혼합 부하(전체 5xx·타임아웃 0.55%지만 대시보드 클래스 30%, 도착률 유지 실패). 원인: 대시보드 요청 1건당 SQL 3,406문장(그중 profit_summary UPSERT 400 — 읽기 경로 쓰기, 작형별 손익·계획·판매 N+1), 동시 요청 직렬 증가(요청당 ≈3.2초 가산), 워커 1/2/4 개선 없음(Python CPU 병목), dashboard_metric은 쓰는 코드 없음. 결함 QA-D-100·101(High), 102(Medium: /work-logs·/work-plans·/harvest-logs·/work-plans/overdue가 limit 무시, 합격 기준 없음), 103(Low Closed: 하네스 반복 PATCH 400), 104(Info: 측정 중 Edge·Chrome 유휴). nfr_gate: 13/19 통과·6 미통과(WO-504 2건+WO-505 사유 skip 4건). 참고: 성능 수치는 단일 호스트 값이라 Gate 5/6 배포 환경 재측정 필요, 혼합 비율(읽기 60·코드 10·쓰기 18·손익 7·대시보드 5%)은 qa 가정. 자동 승인: ADR-0183 등록(읽기 경로 쓰기 제거·농가 단위 집계 SQL·인덱스 전용 DDL 30 허용·합격 기준 약화 금지·QA-D-102는 현행 유지 설계 후속), WO-438(BE 대시보드 성능) 발행, 이후 qa WO-504 재호출로 재측정 → WO-502 → WO-506.

143. WO-438 완료(자기보고)·커밋: GET /dashboard/metrics·/dashboard/worker가 SQL 13문장(작형 20·200 동일)·쓰기 0·profit_summary 불변, 응답 필드·값·손익 정의 불변, profit-summary·recalculate 동작 불변(UPSERT는 여기서만), 소유 모듈별 읽기 전용 배치 공개 함수 추가(cost·labor·subsidy·sales·settlement·payment·harvest[marketable_qty_of_cycles]·disaster·storage·work_plan·profit; 대시보드가 타 모듈 테이블 직접 조회·Extended import 금지 가드 때문), loss_factors는 profit 배치 훅, DDL 30 불필요(미작성). k6 사전 측정(대시보드만 1회, 사용자 500·농가 200·작형 1,195·대농가 200작형·워커 2): p95 60,001ms→252ms(5xx 0), 요청당 SQL 3,406→13. 신규 5 테스트(wo438: 배치=작형별 손익 일치·합계 일치·문장 수 상수·쓰기 0·profit 저장 유지), 기존 W3 대시보드 79·W4 loss_factors 위젯 통과, 회귀 2,782 통과·실패 0, ruff·mypy 0, 기존 단언 약화 없음(harvest 공개 API 정확 일치 단언의 기대 집합에 새 함수 1개 추가). 미측정: 혼합 부하(LOAD 30분)·손익 p95(2.4초는 대시보드 혼잡 영향 추정). 총괄: 커밋 완료, qa WO-504 재호출(대시보드·혼합 부하 정식 재측정, 측정 격리 위해 단독) → WO-502 → WO-506.

144. WO-504 재측정 PASS(qa, 자기보고): WO-438(ADR-0183) 반영 후 NFR-07 대시보드 p95 262/291/258ms(한도 3초, 1 VU 기준선 121ms←이전 3,206ms)·NFR-03 혼합 20명 30분(10→15→20 TPS) 요청 27,069건 5xx·타임아웃·예상 밖 상태 0%·누락 반복 0, 클래스 p95 읽기 76·쓰기 37·코드 13·대시보드 125·손익 46ms(이전 혼합 2,391ms). NFR-04·05·06·08은 재측정하지 않고 첫 측정값(120/29/12/50ms) 이월(junit-nfr-perf.xml에 표기; WO-438은 대시보드만 변경, 같은 클래스가 LOAD에서 재확인). nfr_gate 19건 중 15 통과·4 미통과(WO-505 사유 skip: NFR-13·15·16·WORK-01 → Gate 5/6). 보조: 대농가 200작형에서 /dashboard/metrics 합계가 작형별 profit-summary 200건 합과 CASH·MANAGEMENT 모두 일치, profit_summary 2,390행 해시 호출 전후 동일(읽기 경로 쓰기 0), 이전 응답 원본은 미저장(직접 비교 불가 — 바뀌지 않은 작형별 경로 기준), DDL 30 불필요. 측정 환경: i7-1360P·15.7GB·PG 15.18 기본 설정·워커 2·k6 2.4.0, 시작 시 CPU ≈27%·유휴 Edge/Chrome/MCP node(QA-D-104 유지). QA-D-100·101 Closed, QA-D-102(limit 미적용 목록)·104 Open. trace_check --write 후 Core 결함 4건 표시(exit 1; 이번 측정과 무관한 AUTH-25 skip 등 → WO-506 정리). 이전 측정은 reports/archive-perf-WO-504-run1/ 보존. 성능 수치는 단일 호스트 값이라 Gate 5/6 배포 환경 재측정이 최종 판정. 다음: WO-502(FE 규약 전수, 포트 5207) → WO-506.

145. WO-502 완료(자기보고, qa 미검증): 인벤토리 기반 파라미터화 E2E(xcut_audit) 데스크톱·모바일 604 통과·16 skip(마감이 잠그지 않는 8개 정정·취소 액션×2 프로젝트, 사유 표기)·0 실패, 삭제 금지·사유 입력 규약 위반 0, 소스 전체 '삭제' 라벨 스캔은 허용 목록 1건뿐(작업일지 모바일 빠른 입력의 저장 전 초안 행 제거 버튼 5개), 카탈로그 TC-FR-AUTH-05-02·05-03·25-89·25-90 통과, 음성 대조 엔진 자가 시험(R1·R2·R4·R5 위반 감지), 등록 중복 제출 10개 폼 더블탭 요청 1건씩(QA-D-083 ①), 실백엔드 6/6, 단위 1,042, tsc 0·build. 한계: 77개 정정·취소·종료·회수 액션 중 규칙 엔진이 직접 감사하는 것은 29개, 나머지 48개는 기존 스펙을 증거로 열거(RESULT ⑤-6; 확장 여부는 WO-506 또는 후속). 선실패 496건 중 2 실패는 하네스 오류. 관찰(PPM 질문) 자동 결정: ① 비용 정정·취소(SCR-COST-01)·시장위험 취소(SCR-RISK-01)는 마감 409 뒤 폼이 닫혀 사유 유실 → 고침, ② SCR-PLAN-01은 '취소 포함' 토글 대신 상태 필터 '취소' 사용(레지스터 CG-01 미반영) → 현행 유지·설계 후속, ③ 필지·저장 로트·시장위험 취소 후 '취소 포함' 보기 부재 → 설계 후속, ④ 초안 행 '삭제' 문구 → '행 제거'로 변경. WO-439(FE: ①④) 발행, 이후 WO-506. 참고: WO-501의 작업일지 PATCH가 change_reason을 보낸다는 노트는 부정확(화면은 reason 전송, 서버는 둘 다 읽음).

146. WO-439 완료(자기보고)·W5 커밋 0ccda47: 비용 상세 패널(SCR-COST-01)·시장위험 취소 대화상자(SCR-RISK-01)가 마감 409 뒤에도 폼·사유 유지하고 재오픈 안내 표시, 모바일 작업일지 초안 행 '삭제'→'행 제거'(5개 버튼 라벨·aria-label), xcut_audit R1 허용 목록 0건·소스 전체 스캔 허용 0·위반 0, R5 엔진에 사유 유지 검사·음성 대조 추가, 1,001/1,052 첫 대상 실행(실패는 부하 시간초과: 35분 vs 평소 7분, 브라우저 ≈120개 상주) 재실행 490·53·202·24 모두 통과, 단위 1,042, tsc 0, build. 참고: RiskCorrectForm(시장위험 정정)은 마감 409에 사유 대화상자를 닫음(폼 필드는 유지) — 일관성 후속 후보. 미확인: 깨끗한 전체 1회 실행(WO-506에서 저부하 기준 확인). 최종 WO-506(qa, 전체 재실행·157 FR 전수 감사·릴리스 판정·FINAL-REPORT-GATE4.md·Gate 5 인계표) 발행(총괄 보충 7항).

147. WO-506(최종 qa) 완료(자기보고): Gate 4 판정 '조건부 완료'(정지 조건 없음: 통과 수 감소 0·이중 처리 0·운영 public 77 불변·고아 스키마 0·비밀 파일 기록 0). 처음부터 재실행(최초, 재시도 없음; 중간 JUnit 270개는 reports/archive-selfreports/pre-WO-506/로 이동+manifest): 백엔드 단일 프로세스 7,513건(tests/backend·tests/qa·tests/nfr/sec·ops) 7,506 통과·3 skip(NFR-13·15·16 사유)·4 strict xfail(QA-D-001·002·026·099)·0 실패(45분37초, 기준 7,150), vitest 1,042, build·mypy 0, Playwright 모의 3,706건 중 3,686 통과·20 skip(사유)·0 실패(묶음 8~11분, 타임아웃 없음), 실백엔드 46세션(최초 156 통과·3 실패=낡은 스펙 settlement.real·master_real QA-D-107, 7세션은 qa 하네스의 잘못된 드라이버 → harness JUnit 보존 후 올바른 드라이버로 재실행 20 통과). 157 FR: Core 126 Done+AUTH-25 후보+AUTH-05 보류, Extended 27 Done+DISASTER-02·STORE-03 후보. 케이스 1,758(BE 1,333/1,333·FE 394/394·DB 12/12·NFR 15/19), NFR skip 4건은 Gate 5/6. 조건부 사유: ① FR-AUTH-05 FE @trace 없음(QA-D-108), ② Medium 보안 Open: QA-D-001(프록시 IP 버킷, 배포 설정), QA-D-105(pip-audit 55건 취약·7패키지, pillow 42건 → 13.0.0; npm audit 0) = 릴리스 차단 후보, ③ CI 첫 원격 실행이 실패할 것(QA-D-106: ruff 2건 dashboard/service.py:7 E501·xcut_audit/test_derived_columns.py:18 F401, 프런트 테스트 tsc 11건), ④ NFR skip 4건, ⑤ Evidence는 총괄 몫. 결함 110건 분류: 종결 78·수용 13·차단 후보 1·Gate 5 이월 4·설계 후속 12·수정 WO 2; Open 32 = High 0·Medium 5(001·097·055·102·105)·Low 11·Info 16. 설계 후속 25항(RESULT §⑥), Gate 5 인계표 G-01~G-18(최종 보고서 §⑧). 산출: FINAL-REPORT-GATE4.md·w5_final_audit.csv·w5_done_candidates.json. 보안 위생: 개발용 VAPID 개인키 일부가 도구 출력에 노출(개발용·.env git-ignored; 파일 기록 없음) → 회전. 주의: git remote origin URL이 저장소 이름 없이 '…/.git'로 끝나고 origin/main 참조가 없음(푸시된 적 없음) → 푸시·첫 CI 전 URL 확인(사용자 몫). 총괄 조치: WO-440(BE: pillow 등 의존성 갱신·ruff 2건·VAPID 회전)·WO-441(FE: AUTH-05 @trace·테스트 tsc 11건·낡은 실백엔드 스펙 2건) 병렬 발행, 이후 trace 재계산→Evidence→최종 보고.

148. WO-441 완료(자기보고): QA-D-108(PushSettingsPage.vue @trace에 FR-AUTH-05 추가, 주석만), QA-D-106(@types/node@24.19.4 devDependency 정확 고정, tests/frontend/tsconfig.json types=["node"]+typeRoots, nfr_work_input_time.spec.ts test.skip 인자 순서 수정 → npm run typecheck 앱·tests 모두 0 오류, npm audit --omit=dev 0), QA-D-107(master_real.real.ts 출처 등록에 이용범위·확인일·제한사항 입력 추가, settlement.real.ts의 FW /approvals/pending 기대 403→200+빈 목록+금액 키 0으로 더 엄격하게; 실백엔드 settlement 4/4·master 6/6 통과), build·vitest 1,042·Playwright 모의 361 통과/3 skip(기존 사유)/0 실패. 선 증거는 WO-506 최초 실행 JUnit 사본(스펙 수정 전 별도 재실행 없음). 드라이버 w441_driver.py는 저장소 밖(QA-D-109 Info 유지). WO-440(BE) 대기 후 trace 재계산·Evidence.

149. WO-440 부분 완료(자기보고): QA-D-105 해소 — backend/requirements.txt·requirements.lock 핀 상향(pillow 12.3.0→13.0.0, pillow_heif 1.8.1→1.9.0, cryptography 49.0.0→51.0.1, pyasn1 0.6.4→0.6.5, dnspython 2.8.0→2.9.2, certifi 2026.6.17→2026.11.20), 미사용 python-jose·ecdsa·rsa 제거(잠금 해제불가 2건 포함; 코드는 PyJWT 사용, 미참조 확인), 활성 환경 동기화·pip check 정상, `pip-audit -r backend/requirements.lock --no-deps` 취약점 0건(74 패키지, reports/pip-audit-WO-440.json), 앞뒤 부분 회귀(전 308 통과/4 xfail → 후 855 통과/4 xfail/실패 0), 코드 변경 불요·단언 약화 없음. QA-D-106(ruff) 해소 — dashboard/service.py E501(독스트링 재줄바꿈)·test_derived_columns.py F401(미사용 import 제거), CI 명령 ruff 0건·mypy 0건(tests/nfr 포함 전체 `ruff check backend tests`는 선행 38건 잔존·CI 범위 밖). 개발용 VAPID 회전은 .env 접근이 권한 분류기에 막혀 미수행(우회 안 함) → 총괄 결정: 사용자 조치로 이관(개발용·git-ignored·파일 기록 없음, 노출은 도구 출력에 한정), 단일 프로세스 전체 pytest 1회·RESULT 작성을 에이전트에 재지시.

150. Gate 4 종료: WO-440 완료(전체 pytest 최초 1회 7,506 통과·3 skip·4 xfail·0 실패 = 기준 대비 감소 0, pip-audit 0건, ruff·mypy CI 범위 0, sweep 0; 개발용 VAPID 회전은 사용자 조치로 이관) → trace_check --write(결함 0, render 일치) → 커밋 fb4ea69(최종 감사·마무리 수정·CLAUDE.md 현행화) → w5_fill_evidence.py로 FR-AUTH-05·25·DISASTER-02·STORE-03 Evidence 기록(커밋 5eafb93) → **MVP 157/157 FR Done**(Core 128·Extended 29), Out of MVP 7(Not Started 4·N/A 3). 모든 WO(W0~W5 + 후속 WO-313·314·330~332·412~414·434~441)와 최종 감사 WO-506 완료 → 사용자 최종 보고 단계. 30분 점검 cron 종료. 푸시 안 함.

151. (2026-12-05) 사용자 답변 수신(Gate 4 최종 보고 후). 조치: ① **운영 `farm_db` DDL 19~29 적용 완료**(사용자 명시 승인 — `ops/prod/apply_ddl_prod.py`; 사전 점검: 업무 데이터 0행·가드 0·DDL 19~29 흔적 없음; 백업 `D:\WKS\backups\farm_db_public_pre_ddl19-29_20261205-153614.dump`(695 항목 확인); 019→029 순서 한 파일씩 전부 성공; 사후 public 테이블 77→79, 시드 code_detail 106→107·role_permission 189→190, 새로 빌드한 임시 스키마와 열·트리거 동일, farm_app_user 권한 정상; 결과서 `results/PROD-DDL-APPLY-2026-12-05.md`). **배포는 사용자 승인 전 금지(재확인)**. ② origin 주소 오류 진단(`git ls-remote` → Repository not found; 주소가 저장소 이름 없이 끝남) + DDL 001 안의 DB 계정 비밀번호 글자 그대로 포함(푸시 시 공개) → 사용자 선택 대기. ③ 개발용 VAPID 회전용 `ops/dev/rotate_vapid.py` 작성(값 비출력, --dry-run 확인, 키 생성·pywebpush 로드 검증, .env 미변경)·사용자 실행/선택 대기. ④ 로컬 배포 요소 설명서 `results/LOCAL-DEPLOY-PLAN.md` 작성(승인 전 설치·기동 없음). ⑤ QA-D-001·099는 로컬 배포 환경(리버스 프록시) 후 해소, AI 실호출은 다음 과제로 기록(`NEXT_TASKS.md` T-05). ⑥ 설계 후속 25항이 ADR·명세로 정리되지 않은 이유 보고. 푸시 안 함.
