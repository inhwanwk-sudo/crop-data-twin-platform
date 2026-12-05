# RESULT-WO-119 — W1 게이트 (qa-engineer, 2026-11-20)

## ① 요약
**판정: 조건부 PASS.** W1 백엔드·프런트를 독립 재실행한 결과 BE 1606 통과·0 실패, FE 단위 248 통과, 타입체크·빌드·ruff·mypy 통과, 기본 구성 Playwright 736건 중 731 통과·4 실패·1 skip. 실패 4건은 **케이스 모순 2건(정정 완료)·하네스 2건**이고 앱 결함으로 분류된 실패는 0건. 실백엔드 E2E는 5+1 세션 중 3세션이 전부 통과, 2세션(account·menu)은 구현이 아니라 **낡은 보조 스펙**(ADR-0171·W1 화면 이후 갱신 안 됨)으로 실패. 코드 리뷰·재현으로 신규 결함 QA-D-031~040(Medium 3, Low 4, Info 3, 앱 코드 변경 0)을 기록했다. W1 39 FR 중 **36 FR이 Done 후보**(모든 층 Done + 정의된 케이스 전부 통과), FR-AUTH-02·27·28 3건은 보류, W0의 FR-MENU-01은 **Done→Blocked**로 되돌아갔다. 어느 WO도 FAIL 3회에 이르지 않았고 W2 착수를 막는 결함은 없다(아래 ⑥). 판정 근거가 "조건부"인 이유: 보류 FR 3건과 FR-MENU-01 회복은 frontend 테스트 수정 + 재실행이 필요하다.

## ② 변경 파일 (수정 가능 경로 밖은 요청된 스크립트와 도구 한 줄 수정뿐)
- `tests/qa/test_w1_gate.py`(신규, 15건) — 스모크 + ADR-0169/0170/0171 독립 재검증.
- `scripts/w1_fill_evidence.py`(신규, 요청 사항) — 커밋 해시를 받아 Done 후보의 Evidence를 채우고 `trace_check --write`·`trace_render`·`--check`를 실행. `--dry` 지원. 임시 복사본으로 실제 반영 경로를 시험(36건 Done, 이후 복원)했다.
- `scripts/trace_check.py` — **한 줄 수준 수정(보고)**: `scan_junit_results`의 병합을 "마지막 항목이 이김"에서 "fail > skip > pass"로(QA-D-028). 같은 TC가 PC·모바일·여러 변형으로 나올 때 실패가 가려지지 않는다.
- `docs/traceability/test_cases.csv` — 11행 정정/재지정(원문은 `QA-WO-119.md` 부록 A, 수는 1,570 불변). `docs/traceability/matrix.csv` — `trace_check --write` 결과(상태 열·Test_IDs). `docs/TRACEABILITY_MATRIX.md`·`docs/design/…테스트케이스정의서_v1.0.md` — `trace_render.py` 재생성물.
- `docs/orchestration/DEFECTS.md`(QA-D-031~040), `results/QA-WO-119.md`, `results/RESULT-WO-119.md`, `results/w1_done_candidates.json`, `results/QA-WO-119-real-e2e-driver.py`(실백엔드 드라이버, 비밀 없음)·`QA-WO-119-case-corrections.py`(정정 스크립트).
- `reports/`(gitignore): `w119/` 신설(로그·JUnit), 구현자 자기 보고 JUnit 20개를 `reports/archive-selfreports/`로 추가 이동(총 38개, 삭제 아님).
- 앱 코드·DDL·명세·PRD·DECISIONS·에이전트 정의 수정 0건, 커밋·푸시·설치 0건, git 되돌리기 명령 0건, `.env` 값 비기록, 운영 `public` 접근 0건, 임시 프로브 테스트는 실행 후 삭제.

## ③ 실행 명령과 최초 실행 결과 (재시도 없음)
| 명령 | 결과 |
|---|---|
| `python -m pytest tests/backend/unit tests/backend/integration tests/backend/db tests/qa -p no:cacheprovider -q --junitxml=reports/w119/junit-be-first.xml` | **1606 passed / 0 failed / 0 skipped / 0 xfail**, 1083 s |
| `python -m ruff check backend tests` · `python -m mypy backend/app` | All checks passed · no issues in 100 files |
| `cd frontend && npm test` · `npm run typecheck` · `npm run build` | 248 passed (25 files) · 오류 0 · 성공 |
| `cd frontend && npx playwright test`(기본 구성, 5174) | **736건 중 731 passed / 4 failed / 1 skipped**(skip = 기존 모바일 전용 44px 케이스), 7.5분, `reports/junit-fe-e2e.xml` |
| 실패 4건 | TC-FR-MENU-01-15 첫 변형 PC·모바일(케이스 모순: 26→25), TC-FR-AUTH-27-07 PC·모바일(하네스 타임아웃, 단독 12.6 s 통과) |
| `python -m pytest tests/qa/test_w1_gate.py` | 첫 실행 14 pass·1 fail(내 테스트 오류, 본문 필드 누락) → 수정 후 15 pass |
| 실백엔드 E2E(드라이버 `QA-WO-119-real-e2e-driver.py`, 대문자 `D:\` 경로, 임시 스키마 생성→DROP) | account 3/5(2 낡은 탐침) · global 8/8 · master 6/6 · invitation 8/8 · farm 4/4 · menu 2/6(낡은 기대값). 세션마다 orphan 0 (`python -m app.db.sweep`) |
| `trace_check.py --write` → `trace_render.py` → `--check` | 일치. 결함 2건(FR-AUTH-27·FR-MENU-01 Failing) |

판정에 쓴 JUnit 파일(`**/junit*.xml` 전부, 이 목록이 전부다): `reports/w119/junit-be-first.xml`(BE 1606), `reports/junit-fe-e2e.xml`(FE E2E 736), `reports/junit-fe-unit.xml`(FE 단위 248), `reports/w119/junit-qa-w1gate-first.xml`·`junit-qa-w1gate-second.xml`(tests/qa 신규, TC-ID 없음). 실백엔드 E2E는 CLI `--reporter=list`를 써서 JUnit이 아니라 로그(`reports/w119/real-*.log`, 재실행 전 로그 `*.run1.log`)로 보존했고 TC 판정에 쓰지 않았다. 구현자 자기 보고 JUnit은 전부 `reports/archive-selfreports/`.

## ④ TC 통과표 (W1 39 FR, 첫 실행 = 최종, `scripts`의 any-fail 병합 기준)
총계: **BE 289 케이스 289 통과**(W1 BE 275 + W0 횡단 AUTH-13·16·18 14), **FE 85 케이스 84 통과·1 실패(TC-FR-AUTH-27-07)**. 모든 FR의 정의된 케이스가 JUnit에 TC 이름으로 존재(미작성 0).
| FR | BE 통과/정의 | FE 통과/정의 | Test_Status | Overall(커밋 전) |
|---|---|---|---|---|
| MASTER-01 / 02 / 03 / 04 / 05 | 22/22 · 13/13 · 6/6 · 5/5 · 6/6 | 3/3 · 2/2 · 2/2 · 2/2 · 2/2 | Passing | In Progress |
| MASTER-06 / 07 / 08 / 09 / 10 | 4/4 · 10/10 · 5/5 · 14/14 · 5/5 | 3/3 · 2/2 · 2/2 · 2/2 · 2/2 | Passing | In Progress |
| FIELD-01 / 02 / 03 / 04 / 05 | 6/6 · 11/11 · 7/7 · 13/13 · 5/5 | 3/3 · 3/3 · 2/2 · 2/2 · 2/2 | Passing | In Progress |
| AUTH-01 / 02 / 06 / 07 / 08 | 8/8 · 2/2 · 6/6 · 9/9 · 11/11 | 2/2 각 | Passing | In Progress |
| AUTH-09 / 10 / 11 / 13 / 14 | 6/6 · 10/10 · 10/10 · 8/8 · 4/4 | 2/2 각 | Passing | In Progress |
| AUTH-15 / 16 / 17 / 18 / 23 | 4/4 · 2/2 · 10/10 · 4/4 · 4/4 | 2/2 각 | Passing | In Progress |
| AUTH-24 / 26 / 28 / 29 | 6/6 · 6/6 · 6/6 · 4/4 | 2/2 · 3/3 · 2/2 · 2/2 | Passing | In Progress |
| **AUTH-27** | 10/10 | **2/3 (27-07 실패)** | **Failing** | **Blocked** |
| CONSENT-01 / 02 / 03 / 04 | 7/7 · 7/7 · 7/7 · 6/6 | 3/3 · 2/2 · 2/2 · 2/2 | Passing | In Progress |
(Overall이 "In Progress"인 이유는 Evidence(커밋 해시) 공란뿐. 매트릭스의 BE/FE/DB는 모두 Done, DB는 AUTH-02·16만 N/A.) 추가: **FR-MENU-01**(W0, 15 케이스): FE 케이스 TC-15 첫 변형 실패 → Test_Status Failing, Overall **Done→Blocked**(Evidence는 330b80b로 남아 있음).

### Done 후보 FR (36건) — `results/w1_done_candidates.json`
MASTER-01~10, FIELD-01~05, AUTH-01·06·07·08·09·10·11·13·14·15·16·17·18·23·24·26·29, CONSENT-01~04. 조건: 매트릭스 BE·FE·DB(N/A 제외) Done + 그 FR의 정의된 케이스 전부 JUnit 통과 + (Evidence는 커밋 후).
**보류 3건**: ① FR-AUTH-02 — 02-02를 SCR-AUTHROLE-01+SCR-ACCOUNT-01로 재지정했는데 AUTHROLE 부분을 이름으로 검증하는 테스트가 없다. ② FR-AUTH-27 — 27-07 하네스 타임아웃(QA-D-033), 수정 후 전체 재실행 필요. ③ FR-AUTH-28 — 대표자 발급 화면 없음(QA-D-031), 28-04는 SYS_ADMIN 경로만 통과.
**재확인 필요 1건**: FR-MENU-01(W0) — 테스트 수정·재실행 후 복귀(QA-D-034).
커밋 후 메인 세션 실행: `python scripts/w1_fill_evidence.py <commit_hash>`(Evidence를 채우고 trace_check·render·--check까지 한 번에; 마지막에 Overall=Done 목록 출력. 기대값 36건).

### 속도 재보정 자료 (WO별 케이스 수·재작업)
WO별 자기 보고 기준(구현→qa 지적 반영 횟수): WO-101 BE 52건(재작업 101b·101c 2회), WO-102 38(1), WO-103 26(103b·103c 2회, QA-D-022~025 반영), WO-104 41(104b 1회), WO-105 31(0), WO-106 16(106b·106c 2회), WO-107 44(0), WO-108 27(0); FE: WO-111 16(111b 1회), WO-112 22(112c 1회, 사고 1건), WO-113 22(0), WO-114 13(0), WO-115 9(0), WO-117 4(0), 추가 backend 보완 WO-112b 1건. 단위 케이스당 평균 재작업은 백엔드 계정 쪽(103·106)과 프런트 계정 쪽(111·112)에 몰렸고 기준정보·필지·동의는 0~2회. W1 게이트 소요: BE 전체 18분, FE E2E 7.5분, 실백엔드 6세션 약 5분.

## ⑤ 설계 공백·불일치·가정 (메인 세션이 PENDING_DECISIONS에 올릴 것)
1. **결정 필요(설계)**: QA-D-038(같은 농가 FARM_OWNER끼리 임시 비밀번호 발급 허용 여부), QA-D-035(플랫폼 SYS_ADMIN의 Sidebar 가시성 규칙), ACCOUNT_VIEW 신설 여부(PD-112c #1, 회계담당자가 구성원 목록을 못 봄 — 현행 유지가 권장안이나 사용성 영향은 있음), 대표자 구성원 임시 비밀번호 화면 위치(QA-D-031은 명세 SCR-ACCOUNT-01 매핑과 일치하므로 구현 요청).
2. **명세 정정 요청(설계 담당, qa는 명세를 수정하지 않음)**: 화면설계명세서 A-22·SCR-ACCOUNT-05 필드 규칙의 "포커스 아웃 중복 조회" 문구(ADR-0169 #6과 모순), SCR-ACCOUNT-06 "조회전용" 문구(임시 비밀번호·잠금 해제 포함), API 명세 `/auth/me` 표 행의 `primary_role_code`·`global_permissions`, 자기신고의 `external_id_value` 필요 여부(QA-D-040).
3. **가정**: Done 후보 판정은 "정의된 케이스 전부 통과 + 층 Done"이라는 ADR-0155 규칙만 쓴다. 보류 3건은 케이스 문구와 테스트 범위의 불일치(재지정으로 생긴 검증 공백)를 근거로 내가 판단한 것이며, 해당 테스트가 보강되면 후보로 올릴 수 있다. 14-03의 "조회 이력"은 BE 케이스로만 검증되도록 정정했다(사유는 부록 A·QA-WO-119 §1).
4. `tests/qa` 하네스 규칙은 WO-116 §⑤-4와 같다. 새 {경로 파라미터}·공개 라우트 추가 시 `World.ids`·`NO_PERMISSION_ROUTES` 등록.
5. DDL 20~24는 운영 미적용(Gate 5). 임시 스키마와 운영 `role_permission`이 DDL 23로 1행 다름은 계속 유의.

## ⑥ 공유 파일 변경 요청·요청 사항·다음 WO 메모
**backend-developer**
1. QA-D-036: 알 수 없는 검증 id와 타 농가 검증 id의 응답을 일치(403 또는 404)시킬 것 + 회귀 테스트.
2. QA-D-037(WO-105b): `mask_phone` 2곳·식별번호 마스킹 2곳을 `core`로 통합(출력 동일성 테스트 포함).
3. (선택) 임시 비밀번호 발급에서 FARM_OWNER끼리 허용 여부는 QA-D-038 결정 후 반영.
**frontend-developer**
1. **QA-D-033**: `otp_provider.spec.ts`의 TC-FR-AUTH-27-07을 타임아웃에 안전하게(역할별 분할 또는 `test.setTimeout`) 고치고 기본 구성 전체 재실행. 같은 형태의 다역할 루프 테스트를 점검.
2. **QA-D-034**: `menu_screen.spec.ts:170`(TC-FR-MENU-01-15 첫 변형)과 `menu/real/menu_real.real.ts`(TC-15, TC-12)를 정정된 규칙("시드 26 − 권한 없는 화면 항목", W1 수치 FO 25·SA 24·FM 22·FW 22)으로 수정. 사용중지 단계는 보이는 항목 1개를 골라 −1을 단언.
3. **QA-D-031**: SCR-ACCOUNT-01 구성원·역할 탭에서 대표자가 구성원에게 임시 비밀번호를 발급하는 UI(1회 표시, 다른 농가에도 소속된 구성원·SYS_ADMIN은 비활성+사유)와 TC-FR-AUTH-28-04 ② 검증 테스트.
4. **TC-FR-AUTH-02-02**: authrole 스펙에 이름 `TC-FR-AUTH-02-02-E2E`로 "역할·데이터 범위 조합 표시" 단언 추가(FR-AUTH-02 후보 편입).
5. **QA-D-032**: `account_real.real.ts`의 낡은 탐침 수정 후 `*.real.ts` 전체(account·farm 포함) 재실행. 구현자가 재실행하지 않은 `farm_business/real`은 이번에 4/4 통과.
6. 8케이스 복원본(account_roles.spec.ts) 동일성 선언 + 17-11 SYS_ADMIN 분기의 승인 큐 단언 보강(QA-WO-119 §2 한계).
7. QA-D-039(클립보드)·QA-D-035(Sidebar)는 결정에 따라.
**메인 세션**
1. W1 커밋 → `python scripts/w1_fill_evidence.py <commit_hash>` → 36건 Done 확인. `reports/`는 gitignore라 JUnit은 커밋되지 않는다(Evidence 설명에 파일 경로만 남음).
2. PD 등록(⑤ 1·2), 위 요청들을 W2 시작 전 backend·frontend 후속 WO(예: WO-119b)로 발행. DDL 20~24 운영 적용은 Gate 5.
3. W2 BE 지시문에 반영: QA-D-015(W3 금전 API의 새 키 재시도 이중 처리 방지), `World.ids` 해석기 등록.

**W2 착수 전 걸림돌**: (1) 필수 아님 — 결함 중 W2 착수를 막는 것은 없다(미해결 High 0, Medium 3은 모두 frontend 테스트·화면 후속). (2) 권고: FR-MENU-01 Blocked를 풀지 않으면 W2 화면 WO가 사이드바 케이스를 신뢰하기 어려우므로 QA-D-034 수정을 W2 FE 착수(WO-221~) 전에 끝낼 것. (3) W2 FE는 SYS_ADMIN의 농가 종속 화면 접근 규칙(QA-D-035)과 `GET /crop-cycles`가 필지 화면의 모의 부분을 대체하는 시점에 필지 실백엔드 재확인(WO-114 후속). (4) 3회 FAIL 규칙: W1 WO 중 FAIL 3회 도달 없음(최대 재작업 2회).

## ⑦ Evidence
커밋은 웨이브 종료 시 메인 세션(PD-05). 현재 매트릭스: In Progress 39, Blocked 2(FR-AUTH-27, FR-MENU-01), Not Started 120, N/A 3, Done 0. 커밋 후 위 스크립트로 36건 Done. JUnit 목록은 ③. 케이스 정정 원문 `results/QA-WO-119.md` 부록 A, 결함 `DEFECTS.md` QA-D-031~040.

## ⑧ 남은 일
frontend 테스트 수정(27-07, MENU-01-15, real 스펙, 02-02 단언, 대표자 발급 UI) 후 기본 구성 전체 재실행 → 보류 FR 3건과 FR-MENU-01 재판정(qa), backend 소규모 정리(QA-D-036·037), 설계 결정·명세 정정(⑤), Gate 5 전 운영 적용 점검(DDL 19~24, DELETE 권한, 프록시 IP 규칙 QA-D-001, 실 SMS 어댑터). 이 WO에서 하지 않은 것: 부하·타이밍·실기기·SMS·프록시 환경, `me_real`/`login_real` 재실행, 필지 실백엔드 UI 스펙(없음).
