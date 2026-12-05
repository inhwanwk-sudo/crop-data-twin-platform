# Phase 0 기준선 점검 보고서 (자동 생성)

- ADR 정의 153개, 상태 종류: **Partially, Accepted, Partially, Superseded
- PRD FR 164개, 설계가 인용한 FR 164개
- API 엔드포인트 행 204개 (Core+Extended), DDL 테이블 75개
- 화면 명세 58개, 와이어프레임 파일 0개

| 점검 | 내용 | 결과 |
|---|---|---|
| C1 | ADR 정의↔색인 일치 | 통과 |
| C2 | 설계·DDL·CLAUDE 인용 ADR 이 정의되어 있음 | 통과 |
| C3 | Accepted 가 아닌 ADR (Superseded 제외) | 통과 |
| C4 | 설계가 인용한 FR 이 PRD v1.23 에 있음 | 통과 |
| C5 | PRD FR 중 설계가 참조하지 않는 것 (추적 공백, 정보) | 통과 |
| C6 | 화면 명세가 참조하는 엔드포인트가 API 명세에 있음 | 3건 |
| C7 | API 엔드포인트 중 어떤 화면 명세에도 없는 것 (정보) | 4건 |
| C8 | API 가 참조하는 테이블이 DDL 에 있음 | 통과 |
| C9 | API 권한 코드가 Permission 매핑표 v1.11 에 있음 | 통과 |
| C10 | 명세 화면 중 와이어프레임 없음 | 58건 |
| C11 | 와이어프레임 중 명세 미등재 (모바일 변형은 기본 화면 ID로 대조) | 통과 |
| C12 | 와이어프레임 dc-import 에 context 속성 없음 | 통과 |
| C13 | 낡은 상태 문구·미해결 표식 (TODO·미적용·제안) | 22건 |
| C14 | 화면설계 헤더의 API 버전이 현행과 다름 | 통과 |
| C15 | API §16 에 DDL 4·5·6 기록 | 통과 |

## C6 화면 명세가 참조하는 엔드포인트가 API 명세에 있음 (3건)
> '…/photos' 같은 약식 표기는 걸리지 않을 수 있음
- /farm-businesses/{}/verifications/{}
- /verifications/{}/approve
- /verifications/{}/reject

## C7 API 엔드포인트 중 어떤 화면 명세에도 없는 것 (정보) (4건)
> 행정·내부 API 포함. 화면과 연결이 필요한지 Phase 4에서 판정
- /close-periods/{}/reopen-requests
- /nav-menu-items
- /nav-menu-items/{}
- /nav-menu-items/{}/deactivate

## C10 명세 화면 중 와이어프레임 없음 (58건)
- SCR-ACCOUNT-01
- SCR-ACCOUNT-02
- SCR-ACCOUNT-03
- SCR-ACCOUNT-04
- SCR-ACCOUNT-05
- SCR-ACCOUNT-06
- SCR-AUTHROLE-01
- SCR-CLOSE-01
- SCR-CLOSE-02
- SCR-COMMON-01
- SCR-COST-01
- SCR-COST-02
- SCR-CYCLE-01
- SCR-CYCLE-02
- SCR-DISASTER-01
- SCR-DISASTER-M-01
- SCR-EQUIP-01
- SCR-FIELD-01
- SCR-FIELD-02
- SCR-GROW-01
- SCR-GROW-02
- SCR-GROW-M-01
- SCR-HARV-01
- SCR-HARV-M-01
- SCR-HOME-M-01
- SCR-HOME-PC-01
- SCR-LABOR-01
- SCR-MASTER-01
- SCR-MASTER-02
- SCR-MASTER-03
- SCR-MASTER-04
- SCR-MATERIAL-01
- SCR-MENU-01
- SCR-NOTIF-01
- SCR-NOTIF-M-02
- SCR-PEST-01
- SCR-PEST-02
- SCR-PEST-M-01
- SCR-PLAN-01
- SCR-PLAN-02
- SCR-PROFIT-01
- SCR-QUAL-01
- SCR-QUAL-02
- SCR-RISK-01
- SCR-RISK-M-01
- SCR-SALE-01
- SCR-SALE-02
- SCR-SALE-03
- SCR-SETTLE-01
- SCR-SETTLE-02
- SCR-STORE-01
- SCR-STORE-02
- SCR-STORE-03
- SCR-STORE-M-01
- SCR-WORK-01
- SCR-WORK-02
- SCR-WORK-M-01
- SCR-WORK-M-02

## C13 낡은 상태 문구·미해결 표식 (TODO·미적용·제안) (22건)
- 영농경영플랫폼_API명세_MVP-Core_v1.25.md:174: - **DDL 상태 정정**: DDL 4(2026-10-05), DDL 5(2026-10-04), DDL 6(2026-10-0
- 영농경영플랫폼_API명세_MVP-Extended_v1.9.md:298: | FR-QUAL-05/06 | QUALITY_GRADE_SYSTEM (공식 4단계, ADR-0039) | CODE_MASTE
- DECISIONS.md:728: - 전환율 미확인 항목은 `TODO: FIELD_VALIDATION_REQUIRED`로 표시한다.
- DECISIONS.md:967: - 공식 근거가 없는 작물별 수치는 `TODO: FIELD_VALIDATION_REQUIRED`로 표시한다.
- DECISIONS.md:1804: `QUALITY_GRADE_CODE`(대분류 `OFFICIAL` 소속)를 `PREMIUM`(특) / `GRADE1`(상) / 
- DECISIONS.md:1813: - 등급별 정량 기준(완전미율%, 수분율% 등)은 별도 확인 후 채워질 때까지 `TODO: FIELD_VALIDATION_RE
- DECISIONS.md:2185: 4. 재배방식 코드값은 무안지역 실제 재배 관행에 대한 현장 검증 전이므로 `TODO: FIELD_VALIDATION_REQU
- DECISIONS.md:2631: | 생육조사 필수값(FR-GROW-03) | 필수 = 작형·조사일·생육단계 + **측정값 최소 1개**. 생육단계별 필수 항목
- DECISIONS.md:2874: 1. **DDL 4(개요 — 승인 후 SQL 작성, 2026-10-05 승인·적용 완료)**:
- DECISIONS.md:3802: - **화면설계 Extended v1.7**: SCR-GROW-M-01, SCR-GROW-01의 필드 규칙에서 `TODO: F
- DECISIONS.md:3910: - **결정자**: 프로젝트 의사결정권자(2026-10-07 승인: 제안 상태 ADR-0081~0087·0093 승인)
- DECISIONS.md:3962: - **결정자**: 프로젝트 의사결정권자(2026-10-07 승인: 제안 상태 ADR-0081~0087·0093 승인)
- DECISIONS.md:4012: - **결정자**: 프로젝트 의사결정권자(2026-10-07 승인: 제안 상태 ADR-0081~0087·0093 승인)
- DECISIONS.md:4062: - **결정자**: 프로젝트 의사결정권자(2026-10-07 승인: 제안 상태 ADR-0081~0087·0093 승인)
- DECISIONS.md:4112: - **결정자**: 프로젝트 의사결정권자(2026-10-07 승인: 제안 상태 ADR-0081~0087·0093 승인)
- DECISIONS.md:4163: - **결정자**: 프로젝트 의사결정권자(2026-10-07 승인: 제안 상태 ADR-0081~0087·0093 승인)
- DECISIONS.md:4211: - **결정자**: 프로젝트 의사결정권자(2026-10-07 승인: 제안 상태 ADR-0081~0087·0093 승인)
- DECISIONS.md:4516: - **결정자**: 프로젝트 의사결정권자(2026-10-07 승인: 제안 상태 ADR-0081~0087·0093 승인)
- core_spec:698: 중요한 경계: 이 화면의 Permission(NAV_MENU_MANAGE)은 제안 상태다. PRD 163건 FR 어디에도 없는
- core_spec:828: ADR-0136~0149 화면별 수정 일괄 반영(사용자 점검 요청 기반, 14건). SCR-COMMON-01: CI 로고 추가
- core_spec:837: ADR-0144 Permission/PRD 정식화 반영: SCR-MENU-01의 NAV_MENU_MANAGE가 더 이상 제안 
- ext_spec:407: Phase 4 반영: API 명세 Extended v1.7 기준 현행화. (1) SCR-GROW-M-01, SCR-GROW-0
