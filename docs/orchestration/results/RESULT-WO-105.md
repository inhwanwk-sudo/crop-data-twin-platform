# RESULT-WO-105 — 자격검증 요청·승인·반려 (FR-AUTH-08·10·17)

## ① 요약: 조건부 PASS (자기 보고, qa 재검증 전)
대상 BE 케이스 31개 TC-ID(08: 01~09·12·13, 10: 01~09·12, 17: 01~09·12)를 모두 구현·통과(skip 0). 케이스 문구와 명세·시드가 다른 곳은 없으나, **승인 권한 주체가 시드에서 모호**(§5-1)해 보수적 해석으로 구현했다(정지 조건 "모호함"에 해당하는 부분은 외부 동작을 좁히는 방향으로만 해석). DDL·명세·matrix·케이스·DECISIONS 수정 0건, 커밋·푸시·설치 0건, git 되돌리기 0건, 운영 public 접근 0건(임시 스키마), `.env` 값 비기록. 테스트는 구현 코드와 함께 작성했고 구현 전 실패 실행은 따로 저장하지 않았다.

## ② 변경 파일 (수정 가능 경로 밖 0건)
`backend/app/modules/verification/{__init__,schemas,masking,service,router}.py`, `tests/backend/integration/verification/{conftest.py,ver_tcmark.py,test_verification_flow.py}`, `docs/orchestration/wo/WO-105.md`(진행 로그), 이 파일. 공유 파일 수정 0건.

## ③ 실행 명령과 실제 출력
- 최초 실행: `python -m pytest tests/backend/integration/verification -p no:cacheprovider --junitxml=reports/junit-it-verification.xml -q -x` → `83 passed in 166.04s`(실패 0). 재확인 실행 `83 passed in 105.85s`.
- `ruff check backend tests/backend` → `All checks passed!` · `mypy backend/app` → `Success: no issues found in 86 source files` · `mypy backend/app/modules/verification` → 오류 0.
- route_lint 관점: 세 엔드포인트 모두 `ACCOUNT_VERIFY`를 선언(`require_permission` 또는 `.permission_code` 게이트)해 R3 위반 없음.

## ④ TC 통과표 (IT, `@trace FR-AUTH-08/10/17`)
| FR | TC-ID | 결과 |
|---|---|---|
| FR-AUTH-08 | 01, 02, 03, 04, 05, 06, 07, 08, 09, 12, 13 | PASS 11/11 |
| FR-AUTH-10 | 01, 02, 03, 04, 05, 06, 07, 08, 09, 12 | PASS 10/10 |
| FR-AUTH-17 | 01, 02, 03, 04, 05, 06, 07, 08, 09, 12 | PASS 10/10 |

(동일 동작 케이스는 한 테스트에 TC-ID를 함께 파라미터화.) 추가 테스트: 원문 부재(응답·DB·감사·로그), 요청자 본인 403(승인·반려 모두), 이미 처리된 건 409(승인↔반려 교차), 없는 id(권한 없는 호출자 403/권한자 404), 계정 내 SYS_ADMIN 역할은 자기신고 승인 불가.

## ⑤ 설계 공백·불일치(가정 포함)
1. **승인 권한 주체(정지 조건 해당 부분)**: 명세 승인·반려의 Permission은 `ACCOUNT_VERIFY`(시드: FARM_OWNER, ACCOUNT_MANAGER)인데 BMD-0016·FR-AUTH-17은 비법인 조직을 "SYS_ADMIN이 수동 승인"한다. SYS_ADMIN에는 ACCOUNT_VERIFY 시드가 없다. 구현: 일반 검증은 해당 계정의 ACCOUNT_VERIFY 보유자(요청자 제외), **`SELF_DECLARATION`(비법인 자기신고)은 플랫폼 SYS_ADMIN(`primary_role_code`, 활성)만**(계정 소속 불필요, 새 Permission 코드·core 집합 수정 없음; FO·AM은 403). 시드에 SYS_ADMIN×ACCOUNT_VERIFY를 넣지 않는 한 이 해석이 BMD-0016을 만족하는 최소 구현이다. 설계 확인 요청.
2. **요청자 판정(PD-104)**: DDL에 요청자 열이 없어 `audit_log`의 CREATE 행 행위자를 요청자로 본다(API가 만든 행만 해당; 감사 행이 없는 행은 요청자 미상으로 보고 막지 않음). 요청자 본인 승인·반려 403.
3. **유형 규칙(FR-AUTH-10)**: 명세에 유형×계정유형 매트릭스가 없다. 최소 규칙만 구현: `SELF_DECLARATION`은 `JOINT_FARMING_ORG`만(그 외 400), `JOINT_FARMING_ORG`는 `CORP_REG_NO`(법인격) 또는 `SELF_DECLARATION`(비법인)만(그 외 400). 나머지 조합은 제한하지 않음(준비 계정 포함).
4. **자기신고 내용 저장 불가**: BMD-0016은 조직 개요(조직명·구성원 명단·대표자 신원) 입력을 정하지만 DDL에 담을 열이 없다. 자기신고는 `external_id_value_masked`를 NULL로 두고 입력값은 저장하지 않는다(형식 검증만). 개요 저장 열(또는 테이블)은 설계 공백 — DDL 22 이후 후보.
5. **중복 검증 불가**: ADR-0030은 외부 식별번호를 "중복검증 전용"으로 쓰라 하나 마스킹 값만 저장되어 동일 번호 중복 판정을 할 수 없다(해시 열 부재). 구현하지 않음. 설계 공백.
6. 입력 형식: `external_id_value`는 영문·숫자·하이픈 4~30자(공백 제거 후), 형식 외는 400. 저장 마스킹: 주민등록번호형(`RESIDENT_ID`)은 전부 `*`, 그 외는 끝 4자(8자 미만은 절반)만 남김. 응답·감사·로그에 원문 없음.
7. 검증 결과의 계정 반영: `farm_business`에 검증 상태 컬럼이 없어 컬럼 추가 없이 "계정의 최신 검증 행 상태"로 `GET /farm-businesses`의 `verification_status`가 파생된다(WO-104 구현과 일치, 승인 후 값 변화 테스트로 확인).
8. 반려: 승인과 같이 `verified_by/verified_at`에 결정자를 기록, 사유는 `audit_log.reason`에만 저장(전용 열 없음). 승인·반려 후 되돌리기 없음(409).
9. 같은 계정·유형의 PENDING 중복 요청은 막지 않았다(명세 없음).

## ⑥ 공유 파일 변경 요청·다음 WO 메모
- 마스킹 함수는 `verification/masking.py`(저장용)와 `user_role/masking.py`(출력용)로 두 곳에 있다(모듈 간 import 금지). core로 합치는 것을 권장(저장·출력 규칙 일원화).
- WO-112(FE): 자기신고 승인은 플랫폼 SYS_ADMIN 화면에서만 가능하다는 점을 반영.

## ⑦ Evidence
커밋 없음(웨이브 종료 시 메인). JUnit: `reports/junit-it-verification.xml`.

## ⑧ 남은 일
qa 독립 검증, 설계 확인(§5-1, 4, 5), W1 게이트(WO-116)에서 TC 상태 반영.
