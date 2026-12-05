<!-- Created: 2026-09-14 -->
# 기술적 의사결정 기록 (ADR)

이 문서는 Crop Data Twin Platform의 기술적 의사결정(Architecture Decision Record)을 기록하는 단일 인덱스다.

## 운영 원칙

- 기술 결정은 구현 전에 이 문서에 기록한다.
- 상태가 `Proposed`인 내용은 확정된 기술 기준으로 사용하지 않는다.
- 상태가 `Accepted`가 되면 관련 소스 문서와 설정·스키마·코드에 같은 결정을 반영한다.
- 결정 변경은 기존 기록을 삭제하지 않고 새 ADR로 남긴다. 기존 ADR의 상태는 `Superseded`로 변경하고 대체 ADR을 연결한다.
- 결정과 직접 관련된 소스 파일은 ADR의 `관련 소스`에 상대 경로로 기록한다.
- ADR과 관련 소스의 내용이 달라지면 구현보다 먼저 두 문서를 동기화한다.
- 문서의 요구사항과 기술 결정이 충돌하면 충돌 내용을 기록하고, 요구사항 소유자의 확인 없이는 임의로 확정하지 않는다.

## 상태

- `Proposed`: 검토·질문이 남아 있음
- `Accepted`: 기술 기준으로 확정됨
- `Rejected`: 채택하지 않음
- `Superseded`: 후속 ADR로 대체됨

## 결정 목록

| ID | 제목 | 상태 | 결정일 | 관련 소스 | 대체/관련 ADR |
|---|---|---|---|---|---|
| ADR-0001 | 기술적 의사결정 기록과 관련 소스 동기화 규칙 | Accepted | 2026-09-14 | `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx` | - |
| ADR-0002 | 라이선스 제한 자료를 활용한 개발 착수 | Accepted with constraints | 2026-09-14 | `docs/DECISIONS.md`, `docs/BUSINESS_MODEL_DECISIONS.md`, `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`, `docs/analysis/영농경영플랫폼_첨부문서_통합분석보고서_v1.1.docx` | BMD-0002 |
| ADR-0003 | 저장·판매·정산 분리형 기준 업무 모델 채택 | Accepted | 2026-09-14 | `docs/DECISIONS.md`, `docs/BUSINESS_MODEL_DECISIONS.md`, `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`, `docs/analysis/영농경영플랫폼_첨부문서_통합분석보고서_v1.1.docx` | BMD-0003 |
| ADR-0004 | 표준 작업코드·작형별 작업계획·실제 작업일지 3단계 모델 채택 | Accepted | 2026-09-14 | `docs/DECISIONS.md`, `docs/BUSINESS_MODEL_DECISIONS.md`, `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`, `docs/analysis/영농경영플랫폼_첨부문서_통합분석보고서_v1.1.docx` | BMD-0004 |
| ADR-0005 | 공통 투입 사건과 작물별 상세 투입의 계층 구조 채택 | Accepted | 2026-09-14 | `docs/DECISIONS.md`, `docs/BUSINESS_MODEL_DECISIONS.md`, `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`, `docs/analysis/영농경영플랫폼_첨부문서_통합분석보고서_v1.1.docx` | BMD-0005 |
| ADR-0006 | crop_cycle 업무 의미와 식별 규칙 확정 | Accepted | 2026-09-14 | `docs/DECISIONS.md`, `docs/BUSINESS_MODEL_DECISIONS.md`, `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`, `docs/analysis/영농경영플랫폼_첨부문서_통합분석보고서_v1.1.docx` | BMD-0006 |
| ADR-0007 | 업무 사용자·이해관계자·시스템 역할 분리 | Accepted | 2026-09-14 | `docs/DECISIONS.md`, `docs/BUSINESS_MODEL_DECISIONS.md`, `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`, `docs/analysis/영농경영플랫폼_첨부문서_통합분석보고서_v1.1.docx` | BMD-0007 |
| ADR-0008 | 수확일 단일 날짜 및 날짜별 수확 사건 유지 | Accepted | 2026-09-14 | `docs/DECISIONS.md`, `docs/BUSINESS_MODEL_DECISIONS.md`, `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`, `docs/analysis/영농경영플랫폼_첨부문서_통합분석보고서_v1.1.docx` | BMD-0008 |
| ADR-0009 | Frontend 최신 기준 확정 | Accepted | 2026-09-14 | `docs/DECISIONS.md`, `docs/BUSINESS_MODEL_DECISIONS.md`, `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`, `docs/analysis/영농경영플랫폼_첨부문서_통합분석보고서_v1.1.docx` | BMD-0009 |
| ADR-0010 | crop_cycle 생성 시점 및 상태전이 모델 | Accepted | 2026-09-16 | `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`(8장 질문7) | ADR-0006(관련) |
| ADR-0011 | 수확량 다단계 수량 구분 모델 | Accepted | 2026-09-16 | `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`(7장, 8장 질문10) | ADR-0008(관련) |
| ADR-0012 | 자재·인력·장비 비용 계산 및 배분 모델 | Accepted | 2026-09-16 | `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`(7장) | BMD-0013 |
| ADR-0013 | 품질-판매단가-손익 연결 모델 | Accepted | 2026-09-16 | `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`(7장) | 없음 |
| ADR-0014 | 저장·판매·정산 세부 사건 확장 모델 | Accepted | 2026-09-16 | `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`(7장, 8장 질문12) | ADR-0003(확장) |
| ADR-0015 | 경영 대시보드 및 손익분석 집계 모델 | Accepted | 2026-09-16 | `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`(7장, 8장 질문13) | BMD-0012 |
| ADR-0016 | market_risk_log 시장위험 로그 모델 | Accepted | 2026-09-16 | `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`(7장) | 없음 |
| ADR-0017 | 작물 확장 데이터 구조 모델 | Accepted | 2026-09-16 | `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`(7장) | BMD-0011 |
| ADR-0018 | 오프라인 동기화 및 Data Twin 실시간성 모델 | Accepted | 2026-09-16 | `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`(7장) | 없음 |
| ADR-0019 | 화면별 권한 상세 모델 | Accepted | 2026-09-16 | `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`(7장) | ADR-0007(확장) |
| ADR-0020 | 인증·보안·감사로그 정책 | Accepted | 2026-09-16 | `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`(7장) | BMD-0015(관련) |
| ADR-0021 | 요구사항 추적성 체계 | Accepted | 2026-09-16 | `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`(7장) | 없음 |
| ADR-0022 | 자재 투입 기록 범위 한정(구매·입고·재고관리 제외) | Accepted | 2026-09-17 | `docs/DECISIONS.md`, `docs/prd/영농경영플랫폼_요구사항정의서_v1.1.docx`(FR-MATERIAL-04) | ADR-0005(관련) |
| ADR-0023 | 자재 상세정보 자유텍스트 등록 원칙 | Accepted | 2026-09-17 | `docs/DECISIONS.md`, `docs/prd/영농경영플랫폼_요구사항정의서_v1.1.docx`(FR-MATERIAL-06) | ADR-0027(정합화) |
| ADR-0024 | 인력 마스터 미운영, 작업일지 매건 직접입력 원칙 | Accepted | 2026-09-17 | `docs/DECISIONS.md`, `docs/prd/영농경영플랫폼_요구사항정의서_v1.1.docx`(FR-LABOR-04) | ADR-0005(관련) |
| ADR-0025 | 장비 정비이력 관리 범위 제외 | Accepted | 2026-09-17 | `docs/DECISIONS.md`, `docs/prd/영농경영플랫폼_요구사항정의서_v1.1.docx`(FR-EQUIP-04) | 없음 |
| ADR-0026 | 장비 대분류 분류 기준(작물특화/공통) 확정 | Accepted | 2026-09-17 | `docs/DECISIONS.md`, `docs/prd/영농경영플랫폼_요구사항정의서_v1.1.docx`(FR-EQUIP-06), `docs/analysis/영농경영플랫폼_기준정보_데이터정의서_v0.2.docx`(RDD-002) | 없음 |
| ADR-0027 | 자재 대분류·상세정보 코드화 범위 정합화(FR-MATERIAL-05/06 모순 해소) | Accepted | 2026-09-17 | `docs/DECISIONS.md`, `docs/prd/영농경영플랫폼_요구사항정의서_v1.1.docx`(FR-MATERIAL-05, FR-MATERIAL-06), `docs/analysis/영농경영플랫폼_기준정보_데이터정의서_v0.2.docx`(RDD-002) | ADR-0023 |
| ADR-0028 | 벼 생육단계 코드 10개 확정(유수형성기 추가, 정산기 제외) | Accepted | 2026-09-17 | `docs/DECISIONS.md`, `docs/analysis/draft_data/00.Wiki관련자료/벼 Wiki 상세판.docx`(§4.1, §15), `docs/prd/영농경영플랫폼_요구사항정의서_v1.3.docx`(FR-MASTER-08) | ADR-0010(관련) |
| ADR-0029 | 벼 비용항목 코드 14개 확정 | Accepted | 2026-09-17 | `docs/DECISIONS.md`, `docs/analysis/draft_data/00.Wiki관련자료/벼 Wiki 상세판.docx`(§7.1, §15), `docs/prd/영농경영플랫폼_요구사항정의서_v1.3.docx`(FR-MASTER-08) | ADR-0014(관련) |
| ADR-0030 | 영농경영계정(Farm Business Account) 및 사용자·조직 모델 확정 | Accepted | 2026-09-18 | `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_사용자 접근 범위 관리 방안.docx`, `docs/prd/영농경영플랫폼_요구사항정의서_v1.4.docx`(FR-AUTH-06) | ADR-0006(확장), ADR-0007(확장) |
| ADR-0031 | Permission 기반 권한 모델 및 Approval Policy 확정 | Accepted | 2026-09-18 | `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_사용자 접근 범위 관리 방안.docx` | ADR-0019(확장), ADR-0020(확장), ADR-0030 |
| ADR-0032 | 귀농·창농 준비자(FARM_STARTUP_PREP) 계정 모델 확정 | Accepted | 2026-09-18 | `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_사용자 접근 범위 관리 방안.docx`, `docs/prd/영농경영플랫폼_요구사항정의서_v1.4.docx`(FR-AUTH-06) | ADR-0007(관련), ADR-0030 |
| ADR-0033 | 작물·비용항목·단위 대분류 코드 확정 | Accepted | 2026-09-18 | `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_결정필요요구사항_검토및추천안_v1.1.docx`(①), `docs/prd/영농경영플랫폼_요구사항정의서_v1.5.docx`(FR-MASTER-07) | ADR-0006(관련), ADR-0029(관련) |
| ADR-0034 | 확장 4개 작물 상세코드 확정 | Accepted | 2026-09-18 | `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_결정필요요구사항_검토및추천안_v1.1.docx`(②), `docs/prd/영농경영플랫폼_요구사항정의서_v1.5.docx`(FR-MASTER-09) | BMD-0011(관련), ADR-0033 |
| ADR-0035 | 자재 상세코드 마스터 도입 시점 유예 원칙 | Accepted | 2026-09-18 | `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_결정필요요구사항_검토및추천안_v1.1.docx`(③), `docs/prd/영농경영플랫폼_요구사항정의서_v1.5.docx`(FR-MATERIAL-06) | ADR-0023(확장), ADR-0027(관련) |
| ADR-0036 | 장비 대분류·상세코드 확정 | Accepted | 2026-09-18 | `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_결정필요요구사항_검토및추천안_v1.1.docx`(④), `docs/prd/영농경영플랫폼_요구사항정의서_v1.5.docx`(FR-EQUIP-06) | ADR-0026(확장) |
| ADR-0037 | 보조금 유형 코드 확정 및 처리 범위 확정 | Accepted | 2026-09-18 | `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_결정필요요구사항_검토및추천안_v1.1.docx`(⑤), `docs/prd/영농경영플랫폼_요구사항정의서_v1.5.docx`(FR-COST-07) | ADR-0012(확장) |
| ADR-0038 | 재해 대분류·상세코드 확정 | Accepted | 2026-09-18 | `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_결정필요요구사항_검토및추천안_v1.1.docx`(⑥), `docs/prd/영농경영플랫폼_요구사항정의서_v1.5.docx`(FR-DISASTER-05) | 없음 |
| ADR-0039 | 품질등급(공식규격) 상세코드 확정 | Accepted | 2026-09-18 | `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_결정필요요구사항_검토및추천안_v1.1.docx`(⑦), `docs/prd/영농경영플랫폼_요구사항정의서_v1.5.docx`(FR-QUAL-06) | ADR-0013(확장) |
| ADR-0040 | Permission 명명규칙 확정 | Accepted | 2026-09-18 | `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_결정필요요구사항_검토및추천안_v1.1.docx`(⑧), `docs/prd/영농경영플랫폼_요구사항정의서_v1.5.docx`(FR-AUTH-16) | ADR-0031(확장) |
| ADR-0041 | Data Scope 값 체계 확정 | Accepted | 2026-09-18 | `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_결정필요요구사항_검토및추천안_v1.1.docx`(⑩), `docs/prd/영농경영플랫폼_요구사항정의서_v1.5.docx`(FR-AUTH-18) | ADR-0019(확장), ADR-0031(관련) |
| ADR-0042 | crop_cycle 목표수확량·목표수익 입력 모델 확정 | Accepted | 2026-09-18 | `docs/DECISIONS.md`, `docs/prd/영농경영플랫폼_요구사항정의서_v1.6.docx`(E2E 재검토) | ADR-0006(관련), ADR-0010(관련) |
| ADR-0043 | 월마감·시즌마감 데이터 잠금 규칙 확정 | Accepted | 2026-09-18 | `docs/DECISIONS.md`, `docs/prd/영농경영플랫폼_요구사항정의서_v1.6.docx`(E2E 재검토) | ADR-0010(관련), ADR-0020(관련), ADR-0030(관련) |
| ADR-0044 | 최초 영농경영계정 생성(자기 회원가입) 절차 확정 | Accepted | 2026-09-18 | `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_사용자 접근 범위 관리 방안.docx`(§13), `docs/prd/영농경영플랫폼_요구사항정의서_v1.6.docx`(E2E 재검토) | ADR-0030(확장), ADR-0032(관련) |
| ADR-0045 | PC 작업일지 정정(조회·수정) 및 변경이력 관리 모델 확정 | Accepted | 2026-09-19 | `docs/DECISIONS.md`, `docs/prd/영농경영플랫폼_요구사항정의서_v1.7.docx`(사용자 검토 의견) | ADR-0009(관련), ADR-0018(실행), ADR-0043(관련) |
| ADR-0046 | 작업유형별 입력항목 확장 모델 원칙 및 전용 테이블 대상 확정 | Accepted | 2026-09-22 | `docs/DECISIONS.md`, `docs/analysis/draft_data/00.Wiki관련자료/벼 Wiki 상세판.docx`(§4.2, §6.2), `docs/prd/영농경영플랫폼_요구사항정의서_v1.8.docx`(사용자 검토 의견) | ADR-0005(확장), ADR-0017(관련) |
| ADR-0047 | 표준 작업코드(작업영역 15종·상세 28종) 공식 채택 | Accepted | 2026-09-22 | `docs/DECISIONS.md`, `docs/analysis/draft_data/00.Wiki관련자료/벼 Wiki 상세판.docx`(§5.1, §5.2), `docs/prd/영농경영플랫폼_요구사항정의서_v1.9.docx`(E2E 재검토) | ADR-0004(실행), ADR-0033(관련) |
| ADR-0048 | 병해충 코드(대분류 2종·상세 9종) 공식 채택 | Accepted | 2026-09-22 | `docs/DECISIONS.md`, `docs/analysis/draft_data/00.Wiki관련자료/벼 Wiki 상세판.docx`(§9.1, §9.2), `docs/prd/영농경영플랫폼_요구사항정의서_v1.9.docx`(E2E 재검토) | ADR-0038(관련), ADR-0046(관련) |
| ADR-0049 | 작형ID 체계(crop_cycle_id/crop_cycle_no) 및 재배방식 코드 확정 | Superseded | 2026-09-22 | `docs/DECISIONS.md`, `docs/prd/영농경영플랫폼_요구사항정의서_v1.10.docx`(사용자 결정) | ADR-0006(확장), ADR-0033(관련), **ADR-0050(대체)** |
| ADR-0050 | crop_cycle_id 단일 식별자 체계로 통합(crop_cycle_no 폐지) | Accepted | 2026-09-22 | `docs/DECISIONS.md`, `docs/prd/영농경영플랫폼_요구사항정의서_v1.11.docx`(사용자 결정) | ADR-0006(부분 대체), ADR-0049(대체) |
| ADR-0051 | 작업계획 재할당 권한 범위 확정 | Accepted | 2026-09-27 | `docs/DECISIONS.md`, `docs/prd/영농경영플랫폼_요구사항정의서_v1.12.docx` | 없음 |
| ADR-0052 | 알림 기능을 신규 도메인 없이 기존 도메인에 편입 | Accepted | 2026-09-27 | `docs/DECISIONS.md`, `docs/prd/영농경영플랫폼_요구사항정의서_v1.12.docx` | ADR-0016(후속) |
| ADR-0053 | 장비비 세부 비용항목 코드 5종 확정 | Accepted | 2026-09-28 | `docs/DECISIONS.md`, `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.2.md` | ADR-0029(부분 보강) |
| ADR-0054 | 기록 데이터의 정정·취소 정책(물리삭제 금지) | Accepted | 2026-09-28 (2026-09-29 Extended 확장) | `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.4.md`, `docs/design/영농경영플랫폼_API명세_MVP-Extended_v1.1.md`, `database/ddl/001_create_tables.sql` | ADR-0019(구체화) |
| ADR-0055 | Extended 손익·판매 연계 규칙(손실 요인 표시, 판매 모델 공존, 품질등급별 판매단가) | Accepted | 2026-09-29 | `docs/design/영농경영플랫폼_API명세_MVP-Extended_v1.1.md`, `database/ddl/001_create_tables.sql` | ADR-0011·ADR-0013·ADR-0014(구체화), BMD-0018 |
| ADR-0056 | Extended 입력·승인 규칙(필수값·발생정도·위험등급·AI 조언 검토·폐기 승인·등급변경 승인·외부데이터 추적) | Accepted | 2026-09-29 | `docs/design/영농경영플랫폼_API명세_MVP-Extended_v1.1.md`, `docs/design/영농경영플랫폼_Permission매핑표_v1.5.docx`, `database/ddl/001_create_tables.sql` | ADR-0002·ADR-0013·ADR-0014·BMD-0014(구체화) |
| ADR-0057 | 행 단위 CRUD 버튼 표준과 취소(D) 처리 규칙 | Accepted (1항 부분 Superseded by ADR-0061) | 2026-09-30 | `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.5.md`, `docs/design/영농경영플랫폼_API명세_MVP-Extended_v1.3.md` | ADR-0054(적용 범위 확장), ADR-0056(보강) |
| ADR-0058 | API 공통 운영 규칙(/api/v1, 표준 오류, 감사 필드, idempotency·낙관적 잠금) | Accepted | 2026-10-03 | `docs/baseline/영농경영플랫폼_UIUX_API_화면설계_와이어프레임_통합개선가이드.docx`, `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.5.md` | ADR-0019, ADR-0054 |
| ADR-0059 | 상태 모델·Action 경로·권한 명칭(현행 유지, 가이드 명칭은 표시용) | Accepted | 2026-10-03 | `docs/design/영농경영플랫폼_Permission매핑표_v1.6.docx`, `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.5.md` | ADR-0003, ADR-0014, ADR-0040 |
| ADR-0060 | 신규 데이터 항목 도입 원칙(재해 발생 위치·계근표 사진 채택, 나머지 보류) | Accepted | 2026-10-03 | `database/ddl/001_create_tables.sql` | ADR-0005, ADR-0014, ADR-0038 |
| ADR-0061 | 행 단위 버튼 표현 개정(행 클릭 + 주 Action + 더보기)과 업무별 취소 명칭 (ADR-0057 1항 대체) | Accepted | 2026-10-04 | `docs/design/`(단계 B 승인 후 갱신), `docs/baseline/영농경영플랫폼_UIUX_API_화면설계_와이어프레임_통합개선가이드.docx` | ADR-0057(1항), ADR-0019, ADR-0054, ADR-0059 |
| ADR-0062 | 맥락 헤더 적용 범위(작형 맥락 · 작형 필터 시 · 필지 예외 · 계정명만 · 헤더 없음) | Accepted | 2026-10-04 | `docs/design/`(화면설계명세서 0.5절), `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.5.docx`, `docs/design/영농경영플랫폼_화면설계명세서_MVP-Extended_v1.3.docx` | ADR-0050, ADR-0041, ADR-0061 |
| ADR-0063 | 승인 대기 통합 조회 API(GET /approvals/pending, 조회 전용) | Accepted | 2026-10-04 | `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.6.md`(§18), `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.6.docx` | ADR-0054, ADR-0056, ADR-0057, ADR-0059, ADR-0061 |
| ADR-0064 | 작업계획 완료 전이 규칙(complete_plan, 취소 역전) | Accepted | 2026-10-04 | `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.7.md`(§0.5, §4, §5) | ADR-0004, ADR-0051, ADR-0052, ADR-0054 |
| ADR-0065 | 현장 입력 오프라인 범위(MVP는 작업일지만 오프라인) | Accepted | 2026-10-04 | `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.7.md`(§0.5), `docs/design/영농경영플랫폼_API명세_MVP-Extended_v1.4.md`(§0) | ADR-0009, ADR-0058, ADR-0064 |
| ADR-0066 | 안전재고 기준과 부족 알림(MVP, 기준 수량 방식) | Accepted | 2026-10-04 | `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.9.md`(§4), `database/ddl/001_create_tables.sql`(DDL 5 제안, 미적용) | ADR-0022, ADR-0052, ADR-0060, ADR-0014 |
| ADR-0067 | 인건비 단가 유형과 시간 입력 처리(MVP) | Accepted | 2026-10-04 | `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.9.md`(§4, §5), `database/ddl/001_create_tables.sql`(DDL 5 제안, 미적용) | ADR-0024, ADR-0054, ADR-0060, ADR-0053 |
| ADR-0068 | 판매 로트 FIFO 추천 방식(추천만 제공, 자동 확정 금지) | Accepted | 2026-10-05 | `docs/design/영농경영플랫폼_API명세_MVP-Extended_v1.4.md`(§6), `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.11`(초안) | ADR-0014, ADR-0054, ADR-0055, ADR-0060 |
| ADR-0069 | 월마감 단위를 농장 단위로 확정(경로 `/farm-businesses/{id}/close-monthly`) | Accepted | 2026-10-05 | `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.10.md`(§14, §0.4), `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.11`(초안, SCR-CLOSE-01), `database/ddl/001_create_tables.sql`(변경 없음) | ADR-0043(보완), ADR-0062(4차), ADR-0054 |
| ADR-0070 | 월마감 잠금 범위를 판매·입금 기록까지 확장 | Accepted | 2026-10-05 | `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.11.md`(§0 마감 잠금), `database/ddl/001_create_tables.sql`(변경 없음, `sales_log.sold_at`·`payment_log.paid_at` 사용) | ADR-0043(확장), ADR-0069, ADR-0054 |
| ADR-0071 | 초대받은 사람의 거절 API 추가(`POST /invitations/{id}/decline`) | Accepted | 2026-10-05 | `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.11.md`(§14), `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.11`(SCR-ACCOUNT-04, SCR-ACCOUNT-03), `database/ddl/001_create_tables.sql`(변경 없음, `DECLINED`·`responded_at` 기존 사용) | ADR-0030, ADR-0054, FR-AUTH-11 |
| ADR-0072 | 초대 만료 정책(발송 후 6일, `expires_at` 추가, 지연 전환) | Accepted | 2026-10-05 | `database/ddl/001_create_tables.sql`(`farm_business_invitation.expires_at`), `database/ddl/006_addendum_adr0072_0073.sql`(DDL 6), `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.12.md`(§14) | ADR-0071, ADR-0054, FR-AUTH-11 |
| ADR-0073 | 정산 확정·취소의 마감 잠금 기준을 판매일로 확정 | Accepted | 2026-10-05 | `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.12.md`(§0, §12), `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.12`(SCR-SETTLE-01 §2), `database/ddl/001_create_tables.sql`(변경 없음) | ADR-0070, ADR-0069, ADR-0043 |
| ADR-0074 | 농가 데이터 이용 동의 기록 모델(기존 `farm_data_policy`·`consent_log` 사용, 철회는 새 행) | Accepted | 2026-10-05 | `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.13.md`(§14), `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.13`(SCR-ACCOUNT-02), `database/ddl/001_create_tables.sql`(변경 없음) | BMD-0015, BMD-0019, ADR-0020 |
| ADR-0075 | 화면 소속 단계와 기능 활성 단계 분리(Core 화면 유지, 확장 기능은 기능 단계로 게이트) | Accepted | 2026-10-05 | `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.13`(SCR-SALE-01·02, SCR-PROFIT-01, SCR-MASTER-04, SCR-HOME-M-01, SCR-NOTIF-01, SCR-HARV-01), `docs/BUSINESS_MODEL_DECISIONS.md`(BMD-0018 예외) | BMD-0018, ADR-0055, ADR-0068 |
| ADR-0076 | 장비 분류·상세의 단일 원천을 code_detail(EQUIPMENT_TYPE)로 확정(방안 A) | Accepted | 2026-10-05 | `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.13.md`(§8 장비), `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.13`(SCR-EQUIP-01, SCR-MASTER-01, 작업 입력 화면), `database/ddl/001_create_tables.sql`(변경 없음) | ADR-0026, ADR-0036, ADR-0053, FR-EQUIP-05, FR-EQUIP-06 |
| ADR-0077 | 자재 대분류 고정 분류 사용과 안전재고 품목 키 정규화(방안 A) | Accepted | 2026-10-05 | `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.13.md`(§6 자재·안전재고), `database/ddl/007_draft_adr0076_0078.sql`(DDL 7, 실DB 적용 완료 2026-10-05), PRD v1.19(FR-MATERIAL-05 문구 반영) | ADR-0023, ADR-0027, ADR-0035, ADR-0066 |
| ADR-0078 | 벼 생육단계별 필수 조사 항목(제안안 채택, 출수율·등숙·도복은 열로 추가) | Accepted | 2026-10-05 | `docs/design/영농경영플랫폼_API명세_MVP-Extended_v1.7.md`(§1 생육조사), `database/ddl/007_draft_adr0076_0078.sql`(DDL 7, 실DB 적용 완료 2026-10-05), `docs/analysis/영농경영플랫폼_첨부문서_통합분석보고서_v1.1.docx`(RICE-GROW-003·004) | ADR-0028, ADR-0056, FR-GROW-03 |
| ADR-0079 | 역할×권한 매트릭스 v1.8 기준선 및 FIELD_WORKER 화면 접근 불허 | Accepted | 2026-10-05 | `docs/design/영농경영플랫폼_역할권한매트릭스_v1.8.docx`, `docs/design/영농경영플랫폼_Permission매핑표_v1.8.docx`, `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.14.docx`, `docs/design/tools/role_check.py` | ADR-0031, ADR-0040, ADR-0041, ADR-0054, ADR-0056, ADR-0074 |
| ADR-0080 | 마감 재오픈 요청 권한 코드(CLOSE_PERIOD_REOPEN_REQUEST) 신설 | Accepted | 2026-10-05 | `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.14.md`(§14), `docs/design/영농경영플랫폼_Permission매핑표_v1.8.docx`, `database/ddl/008_draft_adr0080.sql`(DDL 8, 실DB 적용 완료 2026-10-05) | ADR-0043, ADR-0054, ADR-0079 |
| ADR-0081 | 인증·세션 정책: JWT 15분, 리프레시 14일 회전·재사용 감지, Argon2id, 5회 실패 잠금(제안) | Accepted | 2026-10-05 | `docs/design/영농경영플랫폼_아키텍처_운영설계서_v1.0.docx`(§3), `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.16.md`, `database/ddl/009_draft_adr0081_0087.sql` | ADR-0020, ADR-0019, ADR-0041 |
| ADR-0082 | 배포·백업·복구·로그 보관 정책 및 감사로그 아카이브 분리(제안) | Accepted | 2026-10-05 | `docs/design/영농경영플랫폼_아키텍처_운영설계서_v1.0.docx`(§2·§4·§5·§12) | ADR-0009, ADR-0019, ADR-0020, ADR-0081 |
| ADR-0083 | 스케줄러(worker)와 알림 발송 큐(제안) | Accepted | 2026-10-05 | `docs/design/영농경영플랫폼_아키텍처_운영설계서_v1.0.docx`(§6) | ADR-0052, ADR-0072, ADR-0086 |
| ADR-0084 | 파일(사진·증빙) 저장 방식과 상대 키, 권한 검사 제공(제안) | Accepted | 2026-10-05 | `docs/design/영농경영플랫폼_아키텍처_운영설계서_v1.0.docx`(§7), `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.16.md` | ADR-0041, ADR-0082, ADR-0087 |
| ADR-0085 | 현장 입력 오프라인 클라이언트 구조(IndexedDB outbox, 멱등 동기화)(제안) | Accepted | 2026-10-05 | `docs/design/영농경영플랫폼_아키텍처_운영설계서_v1.0.docx`(§8), `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.16.docx`(SCR-WORK-M-01·02) | ADR-0018, ADR-0065 |
| ADR-0086 | 웹 푸시 알림 구조(VAPID, 구독 만료, 본문 정책)(제안) | Accepted | 2026-10-05 | `docs/design/영농경영플랫폼_아키텍처_운영설계서_v1.0.docx`(§9), `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.16.docx`(SCR-NOTIF-M-02) | ADR-0009, ADR-0052, ADR-0083 |
| ADR-0087 | 사진 첨부 기능의 FR 명시(신규 FR-WORK-10, 취소 규칙)(제안) | Accepted | 2026-10-05 | `docs/prd/영농경영플랫폼_요구사항정의서_v1.19.docx`(FR-WORK-02, FR-WORK-10 제안), `database/ddl/009_draft_adr0081_0087.sql` | ADR-0054, ADR-0019, ADR-0084 |
| ADR-0088 | PostgreSQL 15 + PostGIS를 표준 DB 버전으로 채택(ADR-0009 버전 부분 개정) | Accepted | 2026-10-05 | `database/ddl/001_create_tables.sql`, `docs/design/영농경영플랫폼_아키텍처_운영설계서_v1.0.docx`(§2), `CLAUDE.md` | ADR-0009, ADR-0082 |
| ADR-0089 | 감사로그·접속기록 3년 경과 물리 삭제 원칙, 실행 잠정 보류(ADR-0082 아카이브 안 폐기) | Accepted | 2026-10-05 | `docs/design/영농경영플랫폼_아키텍처_운영설계서_v1.0.docx`(§4·§5), `docs/prd/영농경영플랫폼_요구사항정의서_v1.19.docx`(NFR-17 정정 예정) | ADR-0019, ADR-0020, ADR-0082, ADR-0081 |
| ADR-0090 | 로그인 식별자는 사용자 ID, 휴대폰번호는 대표자 연락처 참조 항목(ADR-0020 식별자 부분 개정) | Accepted | 2026-10-05 | `database/ddl/001_create_tables.sql`(app_user), `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.16.md`(§14), `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.16.docx`(SCR-COMMON-01) | ADR-0020, ADR-0081, ADR-0072, ADR-0031 |
| ADR-0091 | 비밀번호 재설정(대표자 임시 재설정)과 계정 잠금 해제(시스템 관리자) 정책 | Accepted | 2026-10-05 | `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.16.md`(§14), `docs/design/영농경영플랫폼_Permission매핑표_v1.9.docx`, `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.16.docx`(SCR-COMMON-01) | ADR-0081, ADR-0020, ADR-0090 |
| ADR-0092 | 회원가입 진입(로그인 화면), 입력 필드 9개 제한(사용자 이름 추가 2026-10-06), OTP 본인 확인, 동의 기록 | Accepted | 2026-10-05 | `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.16.docx`(SCR-COMMON-01, SCR-ACCOUNT-05), `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.16.md`(§14), `database/ddl/001_create_tables.sql`(app_user) | ADR-0090, ADR-0072, ADR-0030, ADR-0031, ADR-0081, ADR-0093, BMD-0019 |
| ADR-0093 | 회원가입 OTP 문자 발송 수단, 발송 규칙, 개인정보 위탁 고지(사업자·비용 부담 확정 대기) | Accepted | 2026-10-05 | `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.16.md`(§14), `docs/design/영농경영플랫폼_아키텍처_운영설계서_v1.0.docx`(§3·§9), `docs/BUSINESS_MODEL_DECISIONS.md`(BMD-0015) | ADR-0092, ADR-0081, ADR-0082 |
| ADR-0094 | 영농경영계정 대표자 속성 모델(representative_user_id, 1명, 연락처·이름은 사용자 참조), 필지 소유주 사용자 참조(owner_id). ADR-0030·0031 대표자 처리 보완 | Accepted | 2026-10-06 | `database/ddl/001_create_tables.sql`(farm_business, field, app_user), `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.16.docx`(SCR-ACCOUNT-02, SCR-FIELD-01), `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.16.md`(§14) | ADR-0030, ADR-0031, ADR-0090, ADR-0092, ADR-0072 |
| ADR-0095 | 현장 입력 오프라인 범위 확장: 작업일지의 자재·인력·장비 기록 포함, 사진은 별도 큐(ADR-0065 개정) | Accepted | 2026-10-06 | `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.16.md`(§0.5.5), `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.16.docx`(SCR-WORK-M-01, SCR-WORK-M-02) | ADR-0065, ADR-0085, ADR-0084, ADR-0058 |
| ADR-0096 | 현장 작업 권한 범위: 담당자 후보는 필지 배정자 중 FIELD_WORKER·FARM_MANAGER, 대리 입력 기록의 본인 기준은 입력자(created_by). 배정 구조는 확인 필요 | Accepted | 2026-10-06 | `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.16.docx`(SCR-PLAN-02, SCR-WORK-M-02), `docs/design/영농경영플랫폼_역할권한매트릭스_v1.8.docx` | ADR-0041, ADR-0051, ADR-0031, ADR-0079 |
| ADR-0097 | 자재 구매 단가의 비용 인식 시점: 현금 기준은 구매일, 경영원가 기준은 사용일(ADR-0012 보완) | Accepted | 2026-10-06 | `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.16.docx`(SCR-MATERIAL-01, SCR-COST-01), `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.16.md`(`POST /materials/stock`, `POST /cost-logs`) | ADR-0012, ADR-0098, ADR-0067, ADR-0053, ADR-0054, ADR-0055 |
| ADR-0098 | 현금 기준과 경영원가 기준의 포함 항목표와 조정 규칙 | Accepted | 2026-10-06 | `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.16.docx`(SCR-COST-01) | ADR-0097, ADR-0067, ADR-0053, ADR-0012, ADR-0029, ADR-0055 |
| ADR-0099 | 판매 등록자 본인의 판매 확정 허용(BMD-0017 정산 분리 유지) | Accepted | 2026-10-06 | `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.16.docx`(SCR-SALE-02) | BMD-0017, ADR-0031, ADR-0054 |
| ADR-0100 | 판매 채널 코드 목록 확정(DIRECT·AUCTION_MARKET·WHOLESALE_MARKET·ONLINE·OTHER) | Accepted | 2026-10-06 | `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.16.docx`(SCR-SALE-01, SCR-SALE-03), `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.16.md`(`POST /sales-logs`) | ADR-0013, ADR-0029, ADR-0012 |
| ADR-0101 | 손익분기 지표 정의(손익분기 수량·단가, 목표 대비 편차, 기준별 계산) | Accepted | 2026-10-06 | `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.16.docx`(SCR-PROFIT-01), `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.16.md`(`GET /crop-cycles/{id}/profit-summary`) | ADR-0098, ADR-0055, ADR-0097, ADR-0012 |
| ADR-0102 | 마감 실행·재오픈 통제: 시즌 마감은 농장주만 실행, 재오픈 요청자 본인 승인 금지 | Accepted | 2026-10-06 | `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.16.docx`(SCR-CLOSE-01, SCR-CLOSE-02), `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.16.md`(close-season, reopen) | ADR-0080, ADR-0043, ADR-0054, ADR-0069, ADR-0070, ADR-0031 |
| ADR-0103 | AI 병해충 조언의 외부 전송 데이터 범위(필지·재무·사용자 정보 제외, 요청 번호 사용) 및 요청자 검토 금지 | Accepted | 2026-10-07 | `docs/design/영농경영플랫폼_화면설계명세서_MVP-Extended_v1.8.docx`(SCR-PEST-M-01, SCR-PEST-02), `docs/design/영농경영플랫폼_API명세_MVP-Extended_v1.7.md`(ai-advice, review) | BMD-0014, ADR-0048, ADR-0056, ADR-0081, BMD-0015 |
| ADR-0104 | 재해 기록 진행 중 허용(종료일 선택), 피해면적 필수, 증빙사진 최대 5장(별도 테이블) | Accepted | 2026-10-07 | `docs/design/영농경영플랫폼_화면설계명세서_MVP-Extended_v1.8.docx`(SCR-DISASTER-M-01, SCR-DISASTER-01), `docs/design/영농경영플랫폼_API명세_MVP-Extended_v1.7.md`(`POST /disaster-logs`), `database/ddl/001_create_tables.sql`(disaster_log) | ADR-0038, ADR-0055, ADR-0056, ADR-0084, ADR-0057 |
| ADR-0105 | 품질등급 변경 승인이 기존 판매 단가에 영향 없음(등록 당시 단가 유지) | Accepted | 2026-10-07 | `docs/design/영농경영플랫폼_화면설계명세서_MVP-Extended_v1.8.docx`(SCR-QUAL-02), `docs/design/영농경영플랫폼_API명세_MVP-Extended_v1.7.md`(grade-changes approve) | ADR-0013, ADR-0054, ADR-0055 |
| ADR-0106 | 현장 증빙사진 기준 통일: 폐기 포함 최대 5장, 별도 증빙 테이블(ADR-0014 개정) | Accepted | 2026-10-07 | `docs/design/영농경영플랫폼_화면설계명세서_MVP-Extended_v1.8.docx`(SCR-STORE-M-01), `docs/design/영농경영플랫폼_API명세_MVP-Extended_v1.7.md`(disposals), `database/ddl/001_create_tables.sql`(inventory_txn) | ADR-0014, ADR-0104, ADR-0084 |
| ADR-0107 | 작물 단위 시장위험의 내부원가는 작형 원가의 생산량 가중평균 | Accepted | 2026-10-07 | `docs/design/영농경영플랫폼_화면설계명세서_MVP-Extended_v1.8.docx`(SCR-RISK-01), `docs/design/영농경영플랫폼_API명세_MVP-Extended_v1.7.md`(unit-cost) | ADR-0098, ADR-0101, ADR-0055, ADR-0012 |
| ADR-0108 | 필지 배정 구조(field_assignment 신설, 종료일 방식, 현재 배정 기준) | Accepted | 2026-10-07 | `docs/prd/영농경영플랫폼_요구사항정의서_v1.21.docx`(FR-PLAN-02), `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.16.docx`(SCR-PLAN-02, SCR-FIELD-01) | ADR-0096, ADR-0041, ADR-0031, ADR-0030 |
| ADR-0109 | 농장주 단독 계정의 재오픈 승인: 시스템 관리자 승인 경로(ADR-0102 보완) | Accepted | 2026-10-07 | `docs/prd/영농경영플랫폼_요구사항정의서_v1.21.docx`(FR-AUTH-22), `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.16.docx`(SCR-CLOSE-02) | ADR-0102, ADR-0080, ADR-0043 |
| ADR-0110 | cost_log 인식 기준 열(recognition_basis CASH/MANAGEMENT) 추가(ADR-0097·0098 보완) | Accepted | 2026-10-07 | `database/ddl/001_create_tables.sql`(cost_log), `docs/prd/영농경영플랫폼_요구사항정의서_v1.21.docx`(FR-COST-01, FR-MATERIAL-03) | ADR-0097, ADR-0098, ADR-0101 |
| ADR-0111 | UI 컴포넌트·패턴 표준 채택(3층 구조: Pattern→Component→Field Binding) | Accepted (2026-11-02 사용자 일괄 승인) |  | `docs/baseline/설계단계_영농경영플랫폼_UIUX_API_화면설계_와이어프레임_검토결과.docx`, `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.17.docx`(§0.12), `_Extended_v1.9.docx`(§0.12) | ADR-0009, ADR-0057, ADR-0059, ADR-0061, ADR-0062, ADR-0075, ADR-0078 |
| ADR-0112 | 코드 대분류(category_group) 생성 UI 지원 — SCR-MASTER-01 '대분류 추가' 액션 신설 | Accepted (2026-11-02 사용자 일괄 승인) |  | `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.18.docx`(SCR-MASTER-01), Artifact `project/SCR-MASTER-01.dc.html`, `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.17.md`(L231~232) | ADR-0047, ADR-0057, ADR-0061, ADR-0111 |
| ADR-0113 | SCR-MASTER-01 레이아웃 전환 — 대분류/상세코드 마스터-디테일 2단 구성 | Partially Superseded by ADR-0114 (결정1·6만) | 2026-10-14 | `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.19.docx`(SCR-MASTER-01), Artifact `project/SCR-MASTER-01.dc.html`, `project/_TemplateMasterDetail_v1.dc.html`(신규) | ADR-0111, ADR-0112, ADR-0061 |
| ADR-0114 | SCR-MASTER-01 레이아웃 재전환 — 대분류/상세코드 트리형 중첩 아코디언 (ADR-0113 결정1·6 부분 대체) | Superseded by ADR-0116 | 2026-10-14 | `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.20.docx`(SCR-MASTER-01), Artifact `project/SCR-MASTER-01.dc.html`, `project/_TemplateTree_v1.dc.html`(신규) | ADR-0113, ADR-0111, ADR-0112 |
| ADR-0115 | PC 목록형 화면 표준 셸 — 좌 목록·우 상세패널, 전역 사이드바 중첩메뉴, 브레드크럼, 라벨형 필터(SCR-FIELD-01 파일럿 → SCR-SALE-02 → Core 12개 → Extended 6개 → 누락분 SCR-NOTIF-01 → SCR-CLOSE-02·SCR-ACCOUNT-03·SCR-AUTHROLE-01·SCR-RISK-01로 확대, 총 25개 화면 — MASTER-01만 ADR-0116 탭 변형) | Accepted (2026-11-02 사용자 일괄 승인) |  | `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.27.docx`(18개 화면), `_Extended_v1.12.docx`(7개 화면), Artifact `project/SCR-FIELD-01.dc.html` 외 24개, `project/_TemplatePC_v3.dc.html`(공용) | ADR-0061, ADR-0111, ADR-0062, ADR-0019 |
| ADR-0116 | SCR-MASTER-01 레이아웃 3차 전환 — 탭(대분류 관리/상세코드 관리) + ADR-0115 PC 표준 셸 적용 (ADR-0114 대체) | Accepted (2026-11-02 사용자 일괄 승인) |  | `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.22.docx`(SCR-MASTER-01), Artifact `project/SCR-MASTER-01.dc.html`, `project/_TemplateTabbedSplit_v1.dc.html`(신규) | ADR-0115, ADR-0114, ADR-0113, ADR-0112 |
| ADR-0117 | 계정·초대 관리 화면군 재구성 — SCR-COMMON-01 회원가입 버튼 보완, SCR-ACCOUNT-01+02 통합(데이터 범위로 자가관리/SYS_ADMIN 전역관리 구분), SCR-ACCOUNT-03 초대 생성 UX 2단계화, SCR-ACCOUNT-04 PC·모바일 용도 분리, 신규 SCR-ACCOUNT-06(사용자 계정 관리) | Accepted (전체 결정 1~6, 2026-11-02 사용자 일괄 승인) | 2026-10-18 | `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.28.docx`(SCR-COMMON-01, SCR-ACCOUNT-01~04, SCR-ACCOUNT-06 신규) → v1.31(2026-11-02, §1 요약표·API↔화면 대응표·CRUD 매핑표 동기화 정정), `영농경영플랫폼_API명세_MVP-Core_v1.20.md`, `영농경영플랫폼_요구사항정의서_v1.22.docx`(FR-AUTH-29 신규), Artifact `project/SCR-COMMON-01.dc.html` 외 5개 | ADR-0115, ADR-0092, ADR-0090, ADR-0030, ADR-0031, ADR-0032, ADR-0041, ADR-0072, ADR-0054, ADR-0094 |
| ADR-0118 | Design Token v1.0 — Deep Forest Green 브랜드 토큰 체계(색상 13종·Spacing·Radius·Shadow·Typography 9종·Component Height·Touch Target·Z-index) 확정. 기존 PC(블루)·모바일(그린) 두 디자인 시스템을 하나로 통합하는 기준. 템플릿·화면 미반영(2단계 작업) | Partially Superseded by ADR-0119(Typography만) | 2026-10-27 | `docs/design/ui/design-tokens.css`(신규), `docs/design/ui/component_catalog.md`(ADR-0111 연계) | ADR-0111, ADR-0115 |
| ADR-0119 | Typography Foundation v1.0 — Page Title 24px 등 11개 타이포 역할 수치 확정(ADR-0118 결정5 개정), Reset/Visual Foundation 기초 규칙(line-height·letter-spacing·contrast·disabled·placeholder·ellipsis·tooltip 적용기준). 4개 라이브 템플릿에 폰트 통일·타이포 스케일 적용(색상·레이아웃·업무기능 변경 없음) | Accepted (2026-11-02 사용자 일괄 승인) |  | `docs/design/ui/styles/tokens.css`, `reset.css`, `typography.css`(신규), Artifact 4개 라이브 템플릿 | ADR-0118, ADR-0111 |
| ADR-0120 | 색상 적용 — PC 블루(`#2F5FE3`)→Deep Forest Green Primary(`#1E5631`) 전환, 모바일 중립색·Primary·Link 색 PC와 통일, Success/Danger/Warning 상태배지 border 토큰 정리(ADR-0118 결정 1·3·4 적용). 레이아웃·업무기능 변경 없음 | Accepted (2026-11-02 사용자 일괄 승인) |  | Artifact 4개 라이브 템플릿 | ADR-0118, ADR-0119 |
| ADR-0121 | Danger 버튼 자동 적용 — 버튼 라벨 키워드(취소/반려/회수/중단/종료/폐기/거절/철회)로 위험 Action을 감지해 4개 라이브 템플릿에서 자동으로 Danger 색(#B91C1C) 렌더링. 화면 데이터 파일(57개) 변경 없음 | Accepted (2026-11-02 사용자 일괄 승인) |  | Artifact 4개 라이브 템플릿 | ADR-0118, ADR-0120, ADR-0057, ADR-0061 |
| ADR-0122 | v3/TabbedSplit 상태배지 복원(라벨·값 키워드 판별, ADR-0121과 같은 방식) + 인라인 스타일→타이포그래피 클래스 추출(대표 패턴: 제목·라벨·본문·헬퍼, 시각적 동일성 확인됨) | Accepted (2026-11-02 사용자 일괄 승인) |  | Artifact 4개 라이브 템플릿 | ADR-0118, ADR-0119, ADR-0120, ADR-0121 |
| ADR-0123 | Button Component System v1.0 — Weight(filled/outline)×Intent(neutral/danger)×Size(sm28/md36/lg44) 3축 체계 확정. Size 토큰(ADR-0118) 최초 실제 적용, Hover/Active 실제 CSS 가상클래스 도입, Icon-only 모디파이어, PC sm 터치타깃 예외 명시 | Accepted (2026-11-02 사용자 일괄 승인) |  | `component_catalog.md`(CMP-BTN-001 신규), `docs/design/ui/styles/*.css`, Artifact 4개 라이브 템플릿 | ADR-0111, ADR-0118, ADR-0120, ADR-0121, ADR-0122 |
| ADR-0124 | Button Component System Phase 4·5 — 4개 라이브 템플릿에 `.btn` 클래스 체계 실제 적용(v2 행 Action은 레이아웃 보존을 위해 레거시 치수 유지하는 예외 포함), 행 단위 Action에 `aria-disabled` 연결(`aria-busy`/Loading은 명세만 유지) | Accepted (2026-11-02 사용자 일괄 승인) |  | Artifact 4개 라이브 템플릿 | ADR-0123, ADR-0121, ADR-0122 |
| ADR-0125 | Form Component System v1.0 — 8-상태 체계, 조회/수정 모드 분리(ViewField), LOCKED 상태 신설, `input.css`/`select.css`/`form.css` + Vue 컴포넌트 설계 문서, 대상 화면 4개(SCR-ACCOUNT-05, SCR-CYCLE-02, SCR-COST-02, SCR-GROW-M-01) 적용 | Accepted (2026-11-02 사용자 일괄 승인) |  | `docs/design/ui/styles/{input,select,form}.css`, `docs/design/ui/vue_component_spec.md`, `component_catalog.md`, Artifact 라이브 템플릿 2개 + 화면 4개 | ADR-0111, ADR-0118, ADR-0119, ADR-0123 |
| ADR-0126 | Table/List & Master-Detail Pattern System v1.0 — DataTable(폰트·행높이·Border·Hover·Selected Row Accent), Pagination·MobileCardList·MoreActionMenu 신규, Master-Detail 상세패널 Read/Edit 모드 분리(ADR-0125 `fieldMode` 재사용), `table.css`/`master-detail.css`, SCR-FIELD-01을 Master-Detail 표준 Reference로 지정, 대상 화면 4개(SCR-FIELD-01, SCR-MATERIAL-01, SCR-EQUIP-01, SCR-STORE-01) 적용 | Accepted (2026-11-02 사용자 일괄 승인) |  | `docs/design/ui/styles/{table,master-detail}.css`, `component_catalog.md`, Artifact 라이브 템플릿 4개 + 화면 4개 | ADR-0111, ADR-0115, ADR-0061, ADR-0123, ADR-0125 |
| ADR-0127 | SCR-MASTER-01 현대화 — ADR-0116 탭+셸 구조 그대로 유지, 대분류 상세정보에 Read/Edit 모드(ADR-0125 `fieldMode`) 적용, 필터 "조회" 버튼 Weight를 `filled`→`outline`로 하향(Primary는 등록/수정만, `_TemplatePC_v3`·`_TemplateTabbedSplit_v1` 전역 적용) | Accepted (2026-11-02 사용자 일괄 승인) |  | Artifact 라이브 템플릿 2개 + 화면 1개(SCR-MASTER-01) | ADR-0116, ADR-0123, ADR-0125, ADR-0126 |
| ADR-0128 | Pagination(CMP-CTN-008) 전면 적용 — `_TemplatePC_v2`·`_TemplateTabbedSplit_v1`·`_TemplateMobile_v2`에 신규 배선(기존엔 `_TemplatePC_v3`만 가짐), `totalCount` 명시 prop 도입(캡션 문구 파싱은 하위호환 유지), 60개 화면 전수 검토 후 15개 화면에 현실적 건수 반영 | Accepted (2026-11-02 사용자 일괄 승인) |  | Artifact 라이브 템플릿 4개 + 화면 15개 | ADR-0126, ADR-0111 |
| ADR-0129 | Dashboard/경영분석 패턴 v1.0 — KPI Delta(전기 대비 증감), Exception 우선순위 배너, Chart(구성비·비교) 공통 컴포넌트 신설, `dashboard.css`/`analytics.css`, 대상 화면 6개(SCR-HOME-PC-01, SCR-COST-01, SCR-SALE-03, SCR-PROFIT-01, SCR-GROW-02, SCR-RISK-01)를 단순 Table 나열에서 의사결정 중심 UI로 전환 | Accepted (2026-11-02 사용자 일괄 승인) |  | `docs/design/ui/styles/{dashboard,analytics}.css`, `component_catalog.md`, Artifact 라이브 템플릿 2개 + 화면 6개 | ADR-0111, ADR-0118, ADR-0126 |
| ADR-0130 | Status/Workflow UI 표준화 v1.0 — StatusBadge 6-Bucket(Neutral/Info/Success/Warning/Danger/Slate, 아이콘+텍스트 필수), WorkflowStepper·ApprovalPanel·DiffViewer·AuditTimeline 신설, 전이 Action을 일반 수정 Button과 시각적으로 분리, `status.css`/`workflow.css`, 대상 화면 5개(SCR-SALE-02, SCR-SETTLE-01, SCR-QUAL-02, SCR-STORE-03, SCR-CLOSE-02) | Accepted (2026-11-02 사용자 일괄 승인) |  | `docs/design/ui/styles/{status,workflow}.css`, `component_catalog.md`, Artifact 라이브 템플릿 3개 + 화면 5개 | ADR-0111, ADR-0118, ADR-0123, ADR-0126 |
| ADR-0131 | 모바일 현장화면 패턴 v1.0 — Primary Action `xl`(48px) 신설, PhotoCTA 대형화, Offline/Sync 4-상태(오프라인/동기화 대기·완료·실패) 배너, 2~5개 선택지 Segmented 전환(2건), Bottom Nav(오늘·농장·+기록·알림·더보기)·Context Line·Sticky Bottom Action 기존 구조 재확인, `mobile-entry.css`, 대상 화면 7개(SCR-HOME-M-01, SCR-WORK-M-01, SCR-HARV-M-01, SCR-GROW-M-01, SCR-PEST-M-01, SCR-DISASTER-M-01, SCR-STORE-M-01) | Accepted (2026-11-02 사용자 일괄 승인) |  | `docs/design/ui/styles/mobile-entry.css`, `component_catalog.md`, `docs/design/ui/styles/tokens.css`, Artifact 라이브 템플릿 1개 + 화면 7개 | ADR-0111, ADR-0118, ADR-0123, ADR-0065 |
| ADR-0132 | 반응형 레이아웃 시스템 v1.0 — 고정 Artboard(1280×800/390×844) 중심이던 설계 CSS를 4단 Breakpoint(Mobile 0~767/Tablet 768~1023/Desktop 1024~1439/Wide ≥1440, 선택)로 재정의. `layout.css`(신규, App Shell: Sidebar+Main, ADR-0115 PC 표준 셸을 Breakpoint 기반으로 공식화) · `responsive.css`(신규, Breakpoint 단일 소스+가시성 유틸+`.form-grid`) · `master-detail.css`(확장, Desktop `clamp()` 비율·Tablet Detail 비율 축소·Mobile 480→768px 경계 정정). Artifact 라이브 템플릿/Artboard는 미변경(사용자 지시) — 구현 단계 선행 CSS 자산 | **Partially Superseded by ADR-0134**(결정4 파일 배치: 평면 구조 → `components/`·`patterns/` 하위폴더. Breakpoint·App Shell·Master-Detail 비율 결정 자체는 그대로 유효) | 2026-10-30 | `docs/design/ui/styles/layout.css`(신규), `docs/design/ui/styles/responsive.css`(신규), `docs/design/ui/styles/master-detail.css` | ADR-0115, ADR-0126, ADR-0118, ADR-0131 |
| ADR-0133 | 5-Layer UI 아키텍처 공식화 + 전체 60개 화면 Pattern 분류·전파 현황 — Design Token→Base Component→Domain Component→UI Pattern→Page 5단 계층을 기존 CSS 파일에 매핑(신규 CSS 없음). Pattern 11종(MasterDetail/Analytics/Approval/Workflow/Calendar/Tree/Form/SimpleList/Auth/MobileQuickEntry/MobileUtility) 정의, BMD-0018 기준 P0/P1/P2 선정, 60개 화면 전체를 Screen ID\|Pattern\|Main Components\|Responsive Rule\|Migration Status 표로 분류. 결과: 58/60 화면이 ADR-0115~0132로 이미 전파 완료, 진짜 공백은 SCR-PLAN-01(캘린더 뷰 미구현)·SCR-WORK-M-02(동기화 충돌 UI 미정의) 2건과 전체 화면 공통의 ADR-0132 Responsive 미배선뿐 — 둘 다 신규 Pattern 정의가 필요해 이번 ADR 범위에서 만들지 않고 차기 ADR 과제로 남김(사용자의 "화면마다 새 CSS 금지" 원칙 준수) | Accepted (2026-11-02 사용자 일괄 승인) |  | `docs/design/ui/component_catalog.md`(5-Layer 설명 추가) | ADR-0111, ADR-0115, ADR-0118, ADR-0126, ADR-0129, ADR-0130, ADR-0131, ADR-0132, BMD-0018 |
| ADR-0134 | CSS 리팩터링 v1.0 — 16개 평면 CSS 파일을 `styles/{tokens,reset,typography,layout,responsive,utilities}` + `components/`(11개) + `patterns/`(7개) 구조로 재편(ADR-0132 결정4의 평면 배치를 이 범위에서 Partially Supersede). 신규 `components/card.css`(표면 3속성 7곳 중복 제거)·`badge.css`(Intent 색 10개 변형 중 8개를 4개 그룹 선언으로 통합)·`form.css`(필드상태 override 2파일 중복 제거, `.form-grid` 2곳 모순 정의 1곳으로 통일), `workflow.css`/`approval.css` 분리(ADR-0133 Pattern 분류 반영), `button.css`에 `.btn-xl` 통합 + 하드코딩 hex(`#991616`) → 신규 토큰(`--color-danger-hover/-active`), `mobile-entry.css` 하드코딩 radius(9px) 토큰화, Stale 480px Breakpoint 7개 파일을 767px로 통일. Live 템플릿(Artifact)은 비변경(사용자 선택) — Inline Style 개수는 이번 범위(CSS 파일) 밖. `modal/drawer/navigation/toolbar/calendar` 5개는 근거 ADR이 없어 내용 없는 예약 파일로만 생성 | Accepted (2026-11-02 사용자 일괄 승인) |  | `docs/design/ui/styles/**`(16→24개 파일, 전면 재구성), `docs/design/ui/styles/tokens.css`(토큰 2종 추가), `docs/design/ui/component_catalog.md`(경로 갱신) | ADR-0123, ADR-0125, ADR-0126, ADR-0129, ADR-0130, ADR-0131, ADR-0132, ADR-0133 |
| ADR-0135 | Accessibility/Usability QA 자동수정 v1.0 — 20개 체크리스트 전수 감사(WCAG 공식 기반 실측) 결과 중 자동수정 가능 3건만 적용: (1) `--color-border-default/-strong` 1.26:1/1.53:1→3.08:1/3.39:1(WCAG 1.4.11 미달 보정, 7개 Surface Card+Input+Select+Badge 경계 전체 영향), (2) `--color-placeholder-text` 2.43:1→4.09:1(Text Contrast 개선, AA 4.5:1은 의도적으로 미적용 — 보조 힌트 텍스트), (3) `components/button.css`에 모바일(≤767px) `.btn-sm`/`.btn-md` 44px 터치 플로어 추가(Live 모바일 템플릿 전수 확인 결과 현재 실사용 0건, 방어적 조치). Form Label 연결·Error aria-describedby·아이콘 aria-label·Dropdown 키보드·PLAN-01 Calendar 등 사람 판단이 필요한 나머지 항목은 미적용(차기 과제로 명시) | Accepted (2026-11-02 사용자 일괄 승인) |  | `docs/design/ui/styles/tokens.css`(토큰 3종 값 변경), `docs/design/ui/styles/components/button.css` | ADR-0118, ADR-0123, ADR-0125, ADR-0134 |
| ADR-0136 | 잔여 Accessibility/Responsive 스펙 보완 v1.0(잔여작업 1순위) — (1) Tablet(768~1023px) 터치타깃 정책 결정: "터치 기기로 단정 불가"가 아니라 "터치일 수도 있다"는 비대칭 위험을 근거로 `--touch-target-mobile` 44px 플로어를 Tablet까지 확장(`components/{input,select,table,button,form}.css`의 터치타깃 전용 @media만 1023px로 확장, 레이아웃 전용 규칙은 767px 유지), (2) Form Label `for`/`id`·`aria-labelledby` 연결 규칙, (3) Error `aria-describedby`+`aria-invalid` 연결 규칙, (4) 아이콘 전용 버튼 `aria-label` 표준(Sidebar 토글은 `navToggleLabel`로 이미 존재 확인, Pagination ‹/›는 전 템플릿 공통 공백으로 확인돼 "이전/다음 페이지" 라벨 지정), (5) Dropdown/Select 키보드 상호작용(ArrowUp/Down·Enter·Esc·Home/End) 규칙. (2)(3)(5)는 정적 와이어프레임이라 지금 적용 불가 — 규칙만 확정하고 구현 단계로 넘김. (4)는 라벨 문구만 정의, Live 템플릿 마크업 삽입은 범위 밖(별도 작업) | Accepted (2026-11-02 사용자 일괄 승인) |  | `docs/design/ui/styles/components/{input,select,table,button,form}.css`(Tablet 확장), `docs/design/ui/component_catalog.md`(접근성 규칙 4종 추가) | ADR-0125, ADR-0130, ADR-0135 |
| ADR-0137 | 오프라인 동기화 충돌 UI v1.0(잔여작업 2순위) — SCR-WORK-M-02의 미해결 공백 CG-12~14를 기존 컴포넌트 재사용으로 해결: DiffViewer(CMP-CPX-003, SCR-QUAL-02와 동일 컴포넌트, 읽기전용·선택 버튼 없음 — ADR-0065 "PC에서만 해결" 유지)로 로컬/서버 값 비교(CG-13), 4xx 전송 실패 카드에만 "다시 보내기" Action 추가(CG-12), 본인 항목=created_by 기준(ADR-0096) notice 반영(CG-14). State Banner(ADR-0131) 재사용해 전송 실패를 상단에 우선 노출. CG-15(SCR-NOTIF-01 알림 유형)는 다른 화면 작업이라 명시적으로 범위 밖 처리. 신규 Pattern 미생성(기존 3개 컴포넌트로 충분) | Accepted (2026-11-02 사용자 일괄 승인) |  | Artifact `project/_TemplateMobile_v2.dc.html`(DiffViewer+재전송 Action 신규 배선), `project/SCR-WORK-M-02.dc.html` | ADR-0065, ADR-0096, ADR-0130, ADR-0131, ADR-0133 |
| ADR-0138 | Calendar Pattern v1.0(잔여작업 3순위) — SCR-PLAN-01(제목 "목록/캘린더"이지만 실제론 목록뿐이던 ADR-0133 지적 공백)에 월 단위 캘린더 그리드 추가. 목록↔캘린더 토글(opt-in, `calendarItems` 없는 기존 화면은 전혀 영향 없음), 42칸 그리드(6주×7일), 날짜별 최대 3개 점+초과 "+N" — 점 색은 기존 `statusBucketOf`(StatusBadge 6-Bucket, ADR-0130) 함수를 그대로 재사용(신규 색상 없음). Detail 패널·Pagination(Calendar 모드에서는 비표시)·KPI 등 기존 구조는 전혀 변경하지 않음 | Accepted (2026-11-02 사용자 일괄 승인) |  | Artifact `project/_TemplatePC_v3.dc.html`(Calendar 신규 배선, 전역 공유·opt-in), `project/SCR-PLAN-01.dc.html` | ADR-0115, ADR-0126, ADR-0130, ADR-0133 |
| ADR-0139 | Responsive Breakpoint 실제 배선 v1.0(잔여작업 4순위, 설계는 ADR-0132) — PC 템플릿 3개(`_TemplatePC_v2/v3`, `_TemplateTabbedSplit_v1`)의 고정 1280×800 Artboard를 `width:100%;height:100%`로 전환, Sidebar에 `app-sidebar` 클래스 부여 후 Mobile(≤767px) 완전 숨김·Tablet(768~1023px) 64px 레일 강제(`!important`, 인라인 JS 스타일을 덮어쓰는 정당한 사용), Master-Detail(`_TemplatePC_v3`/`TabbedSplit_v1`)에 `md-layout`/`md-list-pane`/`md-detail-pane` 클래스 부여 후 Tablet 비율 축소(68:32)·Mobile 단일 컬럼. 생성자에 `typeof window!=='undefined' && window.innerWidth<=1023` 점진적 개선 추가(Node/render.js에서는 항상 거짓이라 기존 정적 렌더와 완전히 동일, 실제 브라우저에서만 Tablet 기본 접힘 적용). 알려진 한계: 펼침/접힘 전환 시 Nav 항목 텍스트 라벨 자체는 아직 반응형이 아님(별도 과제로 명시) | Accepted (2026-11-02 사용자 일괄 승인) |  | Artifact `project/_TemplatePC_v2.dc.html`, `project/_TemplatePC_v3.dc.html`, `project/_TemplateTabbedSplit_v1.dc.html`(3개 전역 템플릿, 영향 51개 PC 화면) | ADR-0115, ADR-0126, ADR-0132 |
| ADR-0140 | SCR-SETTLE-02 Master-Detail 전환 v1.0 — 사용자 점검 요청으로 발견된 공백("입금기록/미수금 현황"이라는 제목인데 연결된 판매·정산 건과 미수금 계산 근거를 보여줄 상세 패널이 없었음, `_TemplatePC_v2`의 평면 목록뿐)을 해소. `_TemplatePC_v2`→`_TemplatePC_v3` 전환, 상세 패널에 `[연결 판매]`(작형·판매일·판매금액)·`[연결 정산]`(정산건·수수료·운송비·정산금액)·`[미수금 계산]`(입금누계·미수금) 9개 읽기전용 필드 추가 — 전부 기존 `sales_log`→`settlement_log`→`payment_log` FK와 ADR-0014 공식(미수금=정산금액−입금액)만 쓴다, 신규 API·DB 필드 없음(SCR-SETTLE-01의 S-0012 표본과 숫자 일치시켜 화면 간 정합성 확보). 부수적으로 기존 미해결 공백 EG-20(필터 없음)·EG-22(결제수단 자유입력)도 함께 해소 | Accepted (2026-11-02 사용자 일괄 승인) |  | Artifact `project/SCR-SETTLE-02.dc.html` | ADR-0003, ADR-0014, ADR-0054, ADR-0115, ADR-0126, ADR-0133 |
| ADR-0141 | 상세 패널 스크롤 가시성 개선 v1.0 — SCR-SETTLE-02가 12개 필드로 늘어난 뒤 "상세정보가 많으면 스크롤로 볼 수 있게" 요청. 조사 결과 `overflow-y:auto`+`min-height:0` 스크롤 메커니즘 자체는 ADR-0115 결정8부터 이미 존재(List/Detail 각각 독립 스크롤) — 실제 공백은 OS/브라우저 기본 스크롤바가 스크롤 중에만 보이는 환경에서 "내용이 더 있다"는 게 안 보이는 가시성 문제였다. `.md-pane-body`(List+Detail 공용)/`.app-sidebar`/`.app-main`에 항상 보이는 얇은 스크롤바(`scrollbar-width:thin`+`::-webkit-scrollbar`) 추가, PC 템플릿 3개 전체에 일관 적용 | Accepted (2026-11-02 사용자 일괄 승인) |  | Artifact `project/_TemplatePC_v2.dc.html`, `project/_TemplatePC_v3.dc.html`, `project/_TemplateTabbedSplit_v1.dc.html` | ADR-0115, ADR-0140 |
| ADR-0142 | SCR-PLAN-01↔SCR-PLAN-02 프로세스 정합성 수정 v1.0 — 사용자 요청으로 점검한 결과 7건의 공백 발견 후 수정: (1) PLAN-01에 `navLinks` 누락(단방향 연결) → 추가, (2) PLAN-02 `entryPath`가 PLAN-01에 없는 라벨("일정 변경") 참조 → "수정"으로 정정, (3) "담당 바꾸기"가 이 프로젝트에 없는 "모달"을 참조(ADR-0134로 Modal 컴포넌트 0개 확인됨) → PLAN-02를 `formMode=reassign`으로 여는 것으로 재설계, 모달 참조 제거, (4) "재할당"인데 필드가 전부 열려 있어 ADR-0051("work_plan만 변경") 위반 → `fieldMode`(ADR-0125 기존 메커니즘)로 모드별 Edit/View 분리(register: 전체 Edit / edit: 예정일·목표량·사유 / reassign: 담당자·사유), (5) "작형" 필드에 `component` 누락(CG-05 방치) → 추가+ADR-0050 인용, (6) PLAN-01 "수정" Action이 언급한 "목표량" 필드가 PLAN-02에 없음(CG-06) → 추가, (7) CG-08(마감 작형 등록 제한) PLAN-01에 미반영 → actionNotes로 연동 의도 명시. 신규 Modal·신규 컴포넌트 없음, 기존 fieldMode 재사용만 | Accepted (2026-11-02 사용자 일괄 승인) |  | Artifact `project/SCR-PLAN-01.dc.html`, `project/SCR-PLAN-02.dc.html` | ADR-0050, ADR-0051, ADR-0096, ADR-0108, ADR-0125, ADR-0134 |
| ADR-0143 | PC Sidebar 전역 메뉴 통일 v1.0(메뉴 내비게이션 구조 개선 1단계) — 사용자 점검 요청으로 발견: Sidebar 메뉴(`GROUPS`)가 화면 데이터가 아니라 템플릿 3개 각각에 독립적으로 하드코딩돼 있었고 서로 드리프트돼 있었다. `_TemplatePC_v3`(7그룹·24개 Screen Prefix 전체 커버·`[prefix,label]` 쌍으로 정밀 활성 표시)를 기준으로 `_TemplatePC_v2`(그룹명 다름, "경영"은 prefix 2개/하위라벨 3개, "관리"는 prefix 4개/하위라벨 5개로 개수 불일치, 하위 항목 활성 표시 자체가 없었음)와 `_TemplateTabbedSplit_v1`(자재·인력·장비·수확·품질·저장·판매·정산 8개 Prefix가 메뉴 어디에도 없었음, 하위 활성 표시가 `SCR-MASTER` 하나만 하드코딩)을 전부 동일한 GROUPS 배열·매칭 로직으로 교체. "설정" 그룹(기존에 비어 있던 자리)에 2단계에서 만들 SCR-MENU-01을 위한 prefix를 미리 배정 | Accepted (2026-11-02 사용자 일괄 승인) |  | Artifact `project/_TemplatePC_v2.dc.html`, `project/_TemplatePC_v3.dc.html`, `project/_TemplateTabbedSplit_v1.dc.html` | ADR-0115, ADR-0116 |
| ADR-0144 | 메뉴 내비게이션 DB화 + 메뉴 관리 화면 설계 v1.0(메뉴 내비게이션 구조 개선 2단계) — ADR-0143이 통일한 Sidebar GROUPS를 신규 `nav_menu` 테이블(DDL 12 draft)로 옮기는 설계. 신규 Screen `SCR-MENU-01`(완전히 새로운 도메인, MASTER 계열 아님) — 기존 `_TemplateTabbedSplit_v1`(SCR-MASTER-01이 현재 쓰는 탭+좌우분할 컴포넌트, ADR-0116) 재사용, 그룹/하위메뉴를 등록·수정·사용중지(물리삭제 없음, ADR-0019/0057)하는 CRUD. API `GET/POST/PATCH /nav-menu-items` 신설(API 명세 v1.21 반영). **중요한 경계**: 이 FR은 PRD 162건 어디에도 없는 새 업무 범위라, Permission 코드(제안: `NAV_MENU_MANAGE`)·역할권한매트릭스·PRD FR 신설은 이 ADR에서 확정하지 않고 "제안" 상태로만 남긴다 — PRD는 product-planning-manager 소유이고 사용자 승인이 필요하다(CLAUDE.md 원칙). Live 템플릿 3개의 실제 GET 호출 배선은 구현 단계로 넘긴다(ADR-0143이 이미 주석으로 남김) | Accepted (2026-11-02 사용자 일괄 승인) |  | `database/ddl/012_draft_adr0144_navmenu.sql`(신규), `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.21.md`, Artifact `project/SCR-MENU-01.dc.html`(신규), `project/_TemplateTabbedSplit_v1.dc.html` | ADR-0019, ADR-0057, ADR-0116, ADR-0127, ADR-0143 |
| ADR-0145 | 로그인 화면(PC+모바일) CI 로고 추가 v1.5 — v1.4에서 사용자가 비교 시안 3종(① 데이터 기반 농업형, ② 영농경영·수익형, ③ 스마트 플랫폼형=농지+디지털 그리드/AI 심볼) 중 "3안"을 직접 선택해 확정한 직후(2026-11-07), 반영된 실물을 보고 "격자 선이 눈에 잘 안 들어온다, 밝게"·"발광 강도가 약하다, 개선"이라고 구체적으로 피드백해 색·강도만 미세조정. 형태(3×3 격자, 강조 칸 위치, 새싹 모양)는 v1.4와 동일, 색·수치만: 격자선 `#6FAE85`(옅음)→`#B9E8CB`(밝은 민트, opacity 0.55→0.85), 발광 노드 반경 2.6→4.4·blur `stdDeviation` 1.4→2.1·필터 여유 영역 확대·색 `#2F5FE3`→더 밝은 `#4C8DFF`·opacity 0.6→0.85, 중심 점에 흰 테두리 링 추가. PC(`cdtpLogoGrad`/`cdtpLogoGlow`)·모바일(`cdtpLogoGradM`/`cdtpLogoGlowM`) 양쪽 동일 적용, opt-in 구조·배지 컨테이너·워드마크·그리드/새싹 형태는 무변화. v1.4까지와 달리 v1.5는 반영된 실물에 대한 사용자의 구체적 피드백이 반영 근거(추측 아님) | Accepted | 2026-11-07 | Artifact `project/SCR-COMMON-01.dc.html`, `project/_TemplatePC_v2.dc.html`, `project/SCR-COMMON-01-M.dc.html`, `project/_TemplateMobile_v2.dc.html`, 비교용 신규 Artifact(CI 마크 시안 3종) | ADR-0009, ADR-0127 |
| ADR-0146 | SCR-WORK-01 상세정보 완성 v1.0 — 사용자가 SCR-WORK-M-01↔WORK-01 관리 항목 일치 여부를 점검해 달라 요청, 이어서 SCR-WORK-M-02·SCR-WORK-02까지 포함해 재점검. WORK-01 상세정보(기존 3필드: 작업내용·분류·수정사유)에 읽기전용 9필드 추가(작형·작업코드·작업일·작업계획·계획 작업량·실적 작업량·작성자·동기화 상태·자재·인력·장비·사진 요약) — 식별 FK가 통째로 빠져 있던 공백을 ADR-0142(SCR-PLAN-02)와 동일한 패턴으로 해소. 필터에 "동기화 상태" 추가(CG-16 일부 해소). **중요한 발견**: `_TemplatePC_v3`에 `navLinks`를 렌더링하는 마크업이 애초에 없었다 — ADR-0142가 SCR-PLAN-01에 `navLinks`를 추가했다고 기록했지만 템플릿이 그 prop을 읽지 않아 실제로는 화면에 아무것도 보이지 않는 죽은 데이터였다. 이번에 `_TemplatePC_v3`에 navLinks 렌더 블록(`_TemplatePC_v2`와 동일 패턴)을 신설해, SCR-WORK-01↔SCR-WORK-02 연결과 SCR-PLAN-01의 기존 설정을 함께 살렸다. 자재·인력·장비·사진은 건수 요약만 표시하고 상세 수정은 각 도메인 화면 책임으로 명시(ADR-0046) | Accepted | 2026-11-03 | Artifact `project/SCR-WORK-01.dc.html`, `project/_TemplatePC_v3.dc.html` | ADR-0019, ADR-0046, ADR-0050, ADR-0061, ADR-0115, ADR-0125, ADR-0142, ADR-0147, ADR-0148 |
| ADR-0147 | 작업일지 실적 작업량(actual_qty/actual_unit) 컬럼 신설 v1.0(CG-09 사후 결정화) — ADR-0146 점검 중 발견: API 명세(v1.17~v1.21, 5개 버전)가 `actual_qty`/`actual_unit`를 `POST /work-logs` 요청 필드로 적어 두고 근거를 "CG-09"(화면점검 등록부 코드)로만 달았는데, 이 결정을 뒷받침하는 ADR이 없고 `work_log` 테이블에 저장할 컬럼도 없었다 — CLAUDE.md "모든 결정은 ADR/BMD에만 존재한다" 원칙이 5개 버전 동안 지켜지지 않은 상태로 방치되어 있었다. DDL 13으로 `work_log.actual_qty NUMERIC`·`actual_unit TEXT`를 신설해 이 결정을 공식화한다(선택 입력, 계획 단위와 일치 권장) | Accepted | 2026-11-03 | `database/ddl/013_draft_adr0147_0148_worklog_actual.sql`(신규), `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.22.md` | ADR-0046, ADR-0146 |
| ADR-0148 | 동기화 충돌 PC 해결 파이프라인 v1.0 — ADR-0146 점검 중 발견: ADR-0065 결정 6이 "서버가 충돌 항목을 돌려주면 관리자 검토 큐(SCR-WORK-01, G9)로 보낸다"고 명시했는데, SCR-WORK-01에는 ① 동기화 상태 필터가 없었고(ADR-0146에서 해소), ② 로컬/서버 값을 비교하는 UI가 없었고, ③ 비교·수정해야 할 `actual_qty`(ADR-0147) 자체가 안 보였다 — "PC에서 해결한다"는 약속을 지킬 화면이 사실상 없었다. 또한 서버가 충돌 감지 시 거부된 로컬 값을 버리기만 해서, PC가 "로컬 값이 뭐였는지" 알 방법 자체가 없었다(SCR-WORK-M-02의 DiffViewer는 모바일 로컬 캐시로만 비교 가능, 서버·PC는 못 봄). DDL 13으로 `work_log.sync_conflict_data JSONB`(충돌 필드만 `{필드명:{local,server}}`로 임시 보관, 해결되면 NULL)를 추가하고, 신규 `POST /work-logs/{id}/resolve-conflict`(resolution=KEEP_LOCAL\|KEEP_SERVER)로 해결 경로를 만들었다. SCR-WORK-01은 신규 컴포넌트를 만들지 않고 `_TemplatePC_v3`에 이미 있던 DiffViewer(`hasDiff`/`diffItems`, CMP-CPX-003, ADR-0130 — SCR-QUAL-02가 이미 쓰던 것과 동일 컴포넌트, 이번에 처음 발견해 재사용)를 그대로 가져다 썼다. "로컬 값 유지"/"서버 값 유지" 2개 Action은 `isApprovalLabel`(승인/반려 전용 패널로 분리하는 필터) 패턴에 걸리지 않아 일반 detailActions 버튼으로 자연스럽게 렌더된다 | Accepted | 2026-11-03 | `database/ddl/013_draft_adr0147_0148_worklog_actual.sql`, `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.22.md`, Artifact `project/SCR-WORK-01.dc.html` | ADR-0019, ADR-0046, ADR-0057, ADR-0065, ADR-0096, ADR-0130, ADR-0137, ADR-0146, ADR-0147 |
| ADR-0149 | 작업일지 첨부사진 PC 조회 공백 해소 v1.0(ADR-0146 정정) — 사용자가 "SCR-WORK-M-01에서 첨부한 사진을 PC 어디서 리뷰·관리하는지" 질문, 점검 결과 **ADR-0146의 결정이 틀렸음을 확인**: 사진을 자재·인력·장비와 같은 "건수 요약만, 상세는 각 도메인 화면에서"로 묶었는데, 자재·인력·장비는 SCR-MATERIAL-01·SCR-LABOR-01·SCR-EQUIP-01이라는 "각 화면"이 실제로 있지만 **사진은 그런 화면이 어디에도 없다** — PC 61개 화면 전체를 확인해도 `work_log_photo`를 보여주는 화면이 없고, API에도 `GET /work-logs/{id}/photos`(목록 조회) 자체가 없이 `POST`(업로드)·`POST .../cancel`만 있어 PC가 사진이 몇 장 있는지조차 알 방법이 없었다. 신규 `GET /work-logs/{id}/photos` 추가(API 명세 v1.23), SCR-WORK-01의 "자재·인력·장비·사진" 통합 필드를 "자재·인력·장비"(요약만, 기존 유지)와 "첨부 사진"(CMP-FIL-002, 이 GET으로 조회, 읽기전용 — SCR-STORE-03의 증빙사진 필드와 같은 재사용 패턴)으로 분리 | Accepted | 2026-11-03 | `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.23.md`, Artifact `project/SCR-WORK-01.dc.html` | ADR-0046, ADR-0084, ADR-0087, ADR-0104, ADR-0146 |
| ADR-0150 | PC 사진 등록 확장 + PhotoReviewModal v1.0 — 사용자 요청: 범위는 "플랫폼 전역의 모든 첨부사진 화면", 상한은 "업무 PK당 최대 3장(PC 채널), 기존 전체 최대 5장은 유지". 레거시 `growth_stage_photo`(대응 FR 없음)·`harvest_log.weighing_slip_photo_url`(단일 URL)은 제외하고, 다중 사진 테이블 3개(`work_log_photo`·`observation_photo`·`evidence_photo`)에 전부 적용. ① DDL 14: 3개 테이블에 `upload_channel`(MOBILE/PC) 신설, `observation_photo`는 이번에 처음 전체 5장 상한 도입(기존엔 상한 자체가 없었다). ② PC 채널 추가 API: 기존 사진 엔드포인트에 `channel` 파라미터 추가(work_log_photo/observation_photo는 기존 엔드포인트 확장), `evidence_photo`는 disaster_log는 기존 `POST /disaster-logs/{id}/evidence-photos`(ADR-0104/0106, 그동안 변경 이력에만 있고 본문 표에 없었던 걸 같이 정정) 재사용, inventory_txn(폐기)은 신규 `POST /inventory-txns/{id}/evidence-photos`(기존엔 최초 등록 시에만 첨부 가능, 추가 경로 자체가 없었음) — PC 채널 업무당 3장, 전체 업무당 5장(모바일+PC 합산) 초과 시 409. ③ **PhotoReviewModal(CMP-CPX-009) — 이 프로젝트에서 실제 템플릿에 처음 배선되는 Modal**: 카탈로그엔 ReasonModal·ConfirmModal(CMP-CTN-002/003)이 먼저 있었지만 60개 화면 전수에서 한 번도 실제로 쓰인 적이 없다(ADR-0134) — `_TemplatePC_v3`에 opt-in으로 신설(photoModal prop, 미설정 화면은 무변화), "사진 보기" 트리거+그리드+MOBILE/PC 배지+"사진 추가(PC)" 버튼. 대상 화면 5개: SCR-WORK-01·SCR-GROW-01·SCR-PEST-01·SCR-DISASTER-01·SCR-STORE-03. 점검 중 Extended API 명세의 해묵은 드리프트 2건도 함께 정정: `POST /disaster-logs`가 ADR-0104(1~5장 전환) 이전 "증빙 1장" 문구로 남아 있었고, `GET /storage-lots/{id}/transactions`·`GET /disaster-logs/{id}`가 DDL 11의 `evidence_photo` 분리 이후에도 응답 설명을 갱신하지 않은 상태였다 | Accepted | 2026-11-03 | `database/ddl/014_draft_adr0150_photo_channel.sql`(신규), `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.24.md`, `docs/design/영농경영플랫폼_API명세_MVP-Extended_v1.9.md`, `docs/design/ui/component_catalog.md`(CMP-CPX-009), Artifact `project/_TemplatePC_v3.dc.html`, `project/SCR-WORK-01.dc.html`, `project/SCR-GROW-01.dc.html`, `project/SCR-PEST-01.dc.html`, `project/SCR-DISASTER-01.dc.html`, `project/SCR-STORE-03.dc.html` | ADR-0046, ADR-0056, ADR-0087, ADR-0104, ADR-0106, ADR-0123, ADR-0134, ADR-0146, ADR-0149 |
| ADR-0151 | PC Sidebar 메뉴 트리 접기/펴기 v1.0 — 사용자 요청: 왼쪽 메뉴를 트리 형태로 바꾸고 접기/펴기를 제공하며, 화면 OPEN 시 기본값은 "메뉴 1레벨로 접힌 상태"로 한다. 그룹(1레벨)마다 `expandedGroups` state로 독립 토글(아코디언 아님 — 한 그룹을 펴도 다른 그룹은 그대로 접힌 채 유지), 기본값은 빈 객체라 전부 접힘. 쉐브론 ▸(접힘)/▾(펼침) 아이콘, 자식이 없는 "홈" 그룹은 커서·쉐브론 자체를 숨김. **작업 중 발견**: `_TemplatePC_v2`에는 이미 동일한 기능(심지어 같은 "ADR-0151" 번호를 주석에 남긴 채)이 완전히 구현돼 있었고, `_TemplateTabbedSplit_v1`은 마크업(onClick/쉐브론)만 먼저 바뀌어 있고 그 뒤를 받치는 JS(`expandedGroups` state, `navItems`의 `hasChildren`/`expanded`/`toggle` 등)가 없어 — 모든 그룹이 항상 접힌 채 펼 방법이 전혀 없는 상태로 방치돼 있었다(다른 세션·다른 writer가 작업 중이었던 것으로 보임, CLAUDE.md "다른 writer가 publish할 수 있다" 경고와 일치). `_TemplatePC_v3`는 아직 손대지 않은 상태였다. 이 ADR은 ① TabbedSplit의 JS를 완성하고, ② v3를 v2와 동일한 패턴(쉐브론 조건부 표시, `cursorStyle`, `toggle` 내부 가드)으로 새로 작성하고, ③ 세 템플릿 모두에 `role="button"`·`aria-expanded` 접근성 속성을 추가(기존 v2/TabbedSplit에는 없었다)해 셋을 완전히 통일한다 | Accepted | 2026-11-03 | Artifact `project/_TemplatePC_v2.dc.html`, `project/_TemplatePC_v3.dc.html`, `project/_TemplateTabbedSplit_v1.dc.html` | ADR-0115, ADR-0132, ADR-0136, ADR-0139, ADR-0143 |
| ADR-0152 | PC Sidebar 메뉴 트리 기본 펼침 대상 변경 v1.0(ADR-0151 개정) — 사용자 요청: "해당 화면의 2레벨 메뉴가 선택된 상태의 세부 메뉴가 펴지게". ADR-0151이 "기본값은 예외 없이 전부 접힘"으로 구현했던 걸, "사용자가 아직 손대지 않은 그룹은 현재 화면이 속한 그룹(activeGroup)이면 기본 펼침, 아니면 기본 접힘"으로 바꾼다. 구현: `expanded = expandedGroups.hasOwnProperty(g.key) ? expandedGroups[g.key] : active` — 한 번이라도 클릭한 그룹은 `expandedGroups`에 명시적으로 기록되어 이 기본값을 덮어쓰므로, 사용자가 활성 그룹을 직접 접거나 다른 그룹을 펴는 것도 그대로 된다. 세 템플릿(`_TemplatePC_v2`·`_TemplatePC_v3`·`_TemplateTabbedSplit_v1`) 동일 적용 | Accepted | 2026-11-03 | Artifact `project/_TemplatePC_v2.dc.html`, `project/_TemplatePC_v3.dc.html`, `project/_TemplateTabbedSplit_v1.dc.html` | ADR-0151 |
| ADR-0153 | 차별화 로드맵 스키마 훅 — work_log 입력방식·원문·추출신뢰도 컬럼 3개, field_alias 테이블 신규. 전부 nullable/기존 기본값이라 현재 어떤 화면·API도 바꾸지 않음. 기능 구현(음성 인식·확인카드 화면 등)은 BMD-0020에 따라 MVP 완성 후 | Accepted | 2026-11-03 | `database/ddl/015_draft_adr0153_diff_hooks.sql`(신규, draft) | BMD-0020, ADR-0003, ADR-0014, ADR-0046, ADR-0057 |
| ADR-0154 | 동의 모델 확장 스키마 훅 — `consent_log`에 약관 버전(`terms_version`)·데이터 범주(`data_category`)·적용 범위(`scope_type`·`scope_ref_id`) 컬럼 4개 추가. 전부 nullable/기본값이라 현재 어떤 화면·API도 바꾸지 않음(ADR-0074 결정 1~7 유지, 화면은 SCR-ACCOUNT-01 섹션 그대로). 피지컬 AI 영농 대비(BMD-0021) | Accepted | 2026-11-12 | `database/ddl/016_draft_adr0154_consent_hooks.sql`(live 적용 완료 2026-11-14) | BMD-0021, ADR-0074, ADR-0153 |
| ADR-0155 | 테스트 우선 원칙과 구현 완료 정의 — 테스트 전략·케이스 정의가 구현(Gate 4) 착수의 선행 조건이고, FR 구현 완료는 `test_cases.csv`에 정의된 그 FR의 케이스(UT·IT·E2E)를 전부 통과 + `@trace`/TC-ID 표기 + Evidence가 있을 때만 인정(skip·삭제로 우회 불가). 케이스 원본은 `docs/traceability/test_cases.csv`, 정의된 케이스가 없는 MVP FR은 Core 결함, NFR 케이스는 릴리스 게이트. 사용자 지시(2026-11-14) | Accepted | 2026-11-14 | `docs/design/영농경영플랫폼_테스트전략_v1.0.md`(신규), `docs/traceability/test_cases.csv`(신규), `docs/traceability/CONVENTION.md`, `scripts/trace_check.py` | ADR-0058, ADR-0019, ADR-0057, ADR-0148 |
| ADR-0156 | FR 문장 대비 설계 공백 보강(1안: DDL·API 보강) — field.drainage_type(배수상태)·address·lot_number, field_plot·crop_cycle.field_plot_id(재배구획), PATCH /fields 소유자 변경(FARM_OWNER·SYS_ADMIN, 사유 필수), otp_provider_config·OTP 사업자 API·OTP_PROVIDER_MANAGE·SCR-MASTER-05 신설(FR-AUTH-27), 수익률 profit_rate_pct(순이익÷총매출), 보조금 유형별 손익 필드·계산식(ADR-0037), disaster_log.symptom_detail_id(ADR-0038 원인+증상), 기준정보·work_code 28·권한·Data Scope 시드(018)와 ADR-0048 ETC 코드 중복 정정 | Accepted | 2026-11-14 | `database/ddl/017_draft_adr0156_gap_fill.sql`, `database/ddl/018_seed_adr0156_master_data.sql`, API Core v1.26·Extended v1.10, 화면 Core v1.33·Extended v1.15, Permission매핑표 v1.12, 역할권한매트릭스 v1.11 | ADR-0006, ADR-0012, ADR-0037, ADR-0038, ADR-0048, ADR-0050, ADR-0054, ADR-0074, ADR-0144, ADR-0155 |
| ADR-0157 | 구현 착수 전 확정 사항 — ① Idempotency-Key 저장소는 PostgreSQL `idempotency_key`(48시간 보관, 같은 키+다른 본문·처리 중 중복은 409, 4xx는 미저장, worker 정리 작업) ② `file_id` = 사진 행 PK UUID(work_log_photo·observation_photo·evidence_photo 조회, 취소 사진 404, 레거시·계근표는 MVP 미제공) ③ 테스트 도구·CI(pytest·Vitest·Playwright·k6·axe, GitHub Actions) ④ 테스트 전략·케이스정의서 승인 | Accepted | 2026-11-14 | `database/ddl/019_draft_adr0157_idempotency.sql`(초안·미적용), 아키텍처·운영 설계서 v1.2, API Core v1.26, 테스트 전략 | ADR-0058, ADR-0083, ADR-0084, ADR-0149, ADR-0150, ADR-0155 |
| ADR-0159 | crop_cycle_id 형식 CHECK와 핵심 속성 변경 차단 트리거를 DB에서 강제(DDL 20 초안). ADR-0050 불변 원칙의 DB 수준 이행. 운영 적용은 Gate 5 별도 승인 | Accepted | 2026-11-19 | `database/ddl/020_draft_adr0159_crop_cycle_id.sql`(초안·미적용), TC-DB-04 | ADR-0006, ADR-0019, ADR-0050, ADR-0057 |
| ADR-0160 | 인증 실패 401 코드 보완 — 토큰 없음·변조 AUTH_REQUIRED, 만료 TOKEN_EXPIRED(프런트 자동 갱신 구분) | Accepted | 2026-11-19 | API 명세 Core §0.5.2 | ADR-0020, ADR-0058, ADR-0081 |
| ADR-0161 | 인증 API 세부 계약 확정(로그인 응답 본문, 로그아웃 204, 토큰 해시, user_id 형식, 재사용 시 계보 폐기, 요청 제한 저장소) | Accepted | 2026-11-19 | API 명세 Core §14 | ADR-0020, ADR-0081, ADR-0090, ADR-0160 |
| ADR-0162 | 현재 사용자·권한 조회 `GET /auth/me`(소속 농가별 역할·데이터 범위·권한 코드, 서버 계산, 토큰에 역할 미포함) | Accepted | 2026-11-19 | API 명세 Core §14 | ADR-0031, ADR-0041, ADR-0143, ADR-0144, ADR-0161 |
| ADR-0163 | QA 반영 규칙 — SYS_ADMIN 전역 자원은 농가 소속 없이 허용(농가 종속 자원은 유지), Idempotency 키 범위에 쿼리 포함·재생 시 권한 재평가 안 함(수용), 이미지 화소 상한·MPO·COM 제거, observation_photo 취소 컬럼은 W4 전 DDL 21 | Accepted | 2026-11-19 | `backend/app/core/permissions.py`·`idempotency.py`·`files.py` | ADR-0031, ADR-0041, ADR-0084, ADR-0117, ADR-0157 |
| ADR-0164 | DDL 21 — phone_otp(OTP 발급 이력, FR-AUTH-27), audit_log.entity_ref(문자열 키 감사, crop_cycle), observation_photo 취소 열(ADR-0163 §4). 운영 적용은 Gate 5 별도 승인 | Accepted | 2026-11-19 | `database/ddl/021_draft_adr0164.sql`(초안·미적용) | ADR-0057, ADR-0093, ADR-0163 |
| ADR-0165 | 임시 비밀번호 변경 강제 — app_user.must_change_password·password_changed_at(DDL 22), POST /auth/password/change, 변경 전 403 PASSWORD_CHANGE_REQUIRED, GET /users 전화번호 마스킹, 409/422 표준 코드 추가 외 W1 계정 API 기본값 | Accepted | 2026-11-19 | `database/ddl/022_draft_adr0165.sql`(초안·미적용), API 명세 Core §14 | ADR-0081, ADR-0091, ADR-0093, ADR-0161 |
| ADR-0166 | 기준정보 조회는 CODE_MASTER_VIEW(전 역할), 등록·수정·비활성은 CODE_MASTER_MANAGE 유지, 전역 자원 처리, ?selectable=true 필터 승인 | Accepted | 2026-11-19 | API 명세 Core 기준정보 절, DDL 18 시드 | ADR-0031, ADR-0156, ADR-0163 |
| ADR-0167 | FIELD_WORKER에 CODE_MASTER_VIEW 부여(DDL 23 시드 보완, 운영 적용은 Gate 5), 품종 조회 CODE_MASTER_VIEW·데이터소스 조회 DATA_SOURCE_VIEW | Accepted | 2026-11-19 | `database/ddl/023_draft_adr0167_fieldworker_master_view.sql`(초안·미적용) | ADR-0041, ADR-0156, ADR-0166 |
| ADR-0168 | field_assignment 배정 단위 확정 — 작형(crop_cycle_id)+사용자 단위(DDL 11 유지), ASSIGNED_FIELDS는 배정 작형의 필지 집합으로 계산, 해제는 취소 패턴 | Accepted | 2026-11-19 | DDL 11(운영 적용) | ADR-0041, ADR-0051, ADR-0108, ADR-0156 |
| ADR-0169 | W1 qa 보안 결함 대응 — 임시 비밀번호 발급 대상 제한(타 농가 소속 사용자 금지), 가입 signup_token, 초대 역할 상한(FARM_OWNER 외는 FIELD_WORKER·CONSULTANT만), OTP 발송 IP 제한, 가입 감사, 수용 위험 | Accepted | 2026-11-19 | `backend/app/modules/signup·otp·user_admin·invitation` | ADR-0081, ADR-0091, ADR-0093, ADR-0165 |
| ADR-0170 | 계정 화면 지원 API 보완 — `GET /farm-businesses/{id}/members`·`/verifications`, SYS_ADMIN 승인 대기 `GET /verifications?status=PENDING`, `/auth/me` user.primary_role_code | Accepted | 2026-11-20 | API 명세 Core §14 | ADR-0094, ADR-0117, ADR-0162, ADR-0163 |
| ADR-0171 | SYS_ADMIN 전역 접근 보완 — /auth/me global_permissions, SYS_ADMIN의 임시 비밀번호 발급은 소속 무관 SYS_ADMIN 경로(대표자 대상), 소속 없는 SYS_ADMIN의 전역 화면 진입 | Accepted | 2026-11-20 | API 명세 Core §14, 프런트 셸 | ADR-0091, ADR-0162, ADR-0163, ADR-0169, ADR-0170 |
| ADR-0172 | 임시 비밀번호 발급 정책 보완 — 소유자 간 발급 금지, 검증 승인 존재 비노출(403), 임시 비밀번호 클립보드 복사 금지, 마스킹 함수 core 통합, ACCOUNT_VIEW·SYS_ADMIN 사이드바는 보류 | Accepted | 2026-11-20 | `backend/app/modules/user_admin·verification`, 프런트 SCR-ACCOUNT-01 | ADR-0091, ADR-0165, ADR-0169, ADR-0171 |
| ADR-0173 | DDL 25 — notification_log 재시도 열(attempt_count·next_attempt_at·last_error)·지연 계획 알림 중복 방지 유일 인덱스, work_log 동기화 유일 제약, 조회 인덱스(audit_log entity_ref 등). 운영 적용은 Gate 5 | Accepted | 2026-11-20 | `database/ddl/025_draft_adr0173.sql`(초안·미적용) | ADR-0018, ADR-0052, ADR-0083, ADR-0148, ADR-0164 |
| ADR-0174 | crop_cycle_id 작형순번 채번 범위 — 접두사 전체 기준 전역 순번 수용(형식·DDL 불변, 접두사 advisory lock), 순번 의미 변경 안내, 타 농가 존재 추측 위험 수용 | Accepted | 2026-11-20 | `backend/app/modules/crop_cycle` | ADR-0006, ADR-0050, ADR-0159 |
| ADR-0175 | 오프라인 하위 기록(자재·인력·장비) 동기화 멱등 키 — usage 3테이블 `client_temp_id` + (work_log_id, client_temp_id) 부분 유일 인덱스, 일지+하위 기록 한 트랜잭션 | Accepted | 2026-11-20 | `database/ddl/027_draft_adr0175_usage_sync_key.sql`(초안·미적용) | ADR-0018, ADR-0148, ADR-0173 |
| ADR-0176 | W2 qa 결함 대응 — 푸시 endpoint https·내부망 차단, FIELD_WORKER 금액 입력 403, sync_conflict_data 금액 제거, resolve-conflict 사유 선택, 일지 취소 시 사진 연쇄 취소, 재고 복구 현행 유지, cost_log(source_table, source_id) 인덱스(DDL 28) | Accepted | 2026-11-20 | `database/ddl/028_draft_adr0176_cost_log_source_index.sql`(초안·미적용) | ADR-0054, ADR-0084, ADR-0110, ADR-0148, ADR-0173 |

## ADR-0001. 기술적 의사결정 기록과 관련 소스 동기화 규칙

- **상태**: Accepted
- **결정일**: 2026-09-14
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`

### 문맥

프로젝트의 기술 기준, 요구사항 분석, 데이터 모델, 외부 자료가 여러 문서에 나뉘어 있다. 결정 로그와 실제 기준 문서가 분리되면 구현자가 서로 다른 기준을 참조할 수 있다.

### 결정

모든 기술적 의사결정은 이 문서에 ADR로 기록하고, 확정 즉시 결정의 영향을 받는 요구사항·데이터 사전·API·화면·테스트·설정·코드 등 관련 소스 파일을 함께 갱신한다. 관련 소스가 아직 존재하지 않으면 ADR에 신규 작성 대상으로 기록한다.

### 영향

- 결정의 근거와 변경 이력을 추적할 수 있다.
- ADR만 수정하고 코드 또는 기준 문서를 수정하는 불일치를 방지한다.
- 아직 확정되지 않은 기술 항목은 `Proposed`로 남아 구현 기준과 구분된다.

### 후속 작업

- 후속 기술 결정은 `ADR-0010`부터 추가한다.
- 각 ADR에는 최소한 문맥, 고려한 선택지, 결정, 이유, 영향, 관련 소스, 검증 방법을 기록한다.

## ADR-0002. 라이선스 제한 자료를 활용한 개발 착수

- **상태**: Accepted with constraints
- **결정일**: 2026-09-14
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**:
  - `docs/DECISIONS.md`
  - `docs/BUSINESS_MODEL_DECISIONS.md`
  - `docs/DATA_SOURCE_LICENSE_POLICY.md`
  - `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`
  - `docs/analysis/영농경영플랫폼_첨부문서_통합분석보고서_v1.1.docx`
- **관련 비즈니스 결정**: BMD-0002

### 문맥

벼 작황정보와 NCPMS 병해충 자료에는 상업적 이용 또는 재공개 제한이 있을 수 있다. 그러나 해당 자료의 활용 가능성을 전제로 플랫폼 개발을 착수하기로 결정했다.

### 결정

라이선스 제한 자료의 사용 가능성을 감안하여 개발을 착수한다. 단, 이 결정은 해당 자료의 상업적 이용·재공개 권한이 확보되었다는 의미가 아니다.

- 개발 단계에서는 출처·라이선스·사용 조건을 기록한 상태로 제한적으로 활용한다.
- 제한 자료를 상업 서비스에 노출하거나 원문·가공 데이터를 재배포하는 기능은 별도 검토 없이 확정하지 않는다.
- 운영·공개·유료 서비스 전환 전에 제공기관의 이용 조건, 허가 필요 여부, 대체 자료를 재확인한다.
- 라이선스 조건이 충족되지 않으면 해당 자료를 제거하거나 허용된 대체 자료로 전환할 수 있어야 한다.

### 결정 이유

자료의 실무적 가치와 개발 착수 필요성을 인정하되, 개발 착수와 상업적 운영 허가를 동일하게 보지 않아 법적·운영상의 오해를 줄인다.

### 영향

- 개발 일정은 라이선스 확인 완료까지 중단하지 않는다.
- 외부 자료를 사용하는 기능과 데이터에는 출처 및 검토 상태가 필요하다.
- 상업 운영 전환에는 별도 라이선스 확인과 승인 절차가 필요하다.
- 라이선스 변경 또는 사용 불가 판정에 대비한 대체 자료 검토가 필요하다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [x] 비즈니스 모델 결정 로그
- [x] 분석 보고서의 라이선스 결정 상태
- [x] 외부 자료 라이선스 운영 기준
- [ ] 외부 자료별 라이선스 확인 기록
- [ ] 상업 운영 전환 전 법무·제공기관 확인 결과

### 검증 방법

개발에 사용한 외부 자료마다 출처, 이용 조건, 확인일, 허용 범위, 제한 사항을 기록한다. 상업 운영 또는 외부 공개 전에 최신 이용 조건을 재확인하고 BMD-0002의 상태와 관련 소스를 갱신한다.

## ADR-0003. 저장·판매·정산 분리형 기준 업무 모델 채택

- **상태**: Accepted
- **결정일**: 2026-09-14
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**:
  - `docs/DECISIONS.md`
  - `docs/BUSINESS_MODEL_DECISIONS.md`
  - `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`
  - `docs/analysis/영농경영플랫폼_첨부문서_통합분석보고서_v1.1.docx`
- **관련 비즈니스 결정**: BMD-0003

### 문맥

분석 자료에는 `storage_log` 단일 구조와 `storage_lot`·`inventory_txn` 분리 구조가 공존한다. 판매도 `sales_log` 단일 구조와 `sales_order`·`sales_log`·`settlement_log` 분리 구조가 공존한다. 플랫폼은 저장손실·재고·판매수익·미수금·손익을 분석해야 하므로 단순 이력과 기준 업무 모델을 구분할 필요가 있다.

### 결정

플랫폼의 기준 업무 모델은 Wiki 최종본·What의 분리형 구조를 채택한다.

- 저장 물리 단위는 `storage_lot`으로 관리한다.
- 저장 수량의 변동 사건은 `inventory_txn`으로 관리한다. 입고·출고·감모·폐기·이동·조정을 구분한다.
- 실제 판매·출고·매출 사건은 `sales_log`로 관리한다.
- 주문·계약·예약이 실제 업무에 존재하는 경우 `sales_order`를 선택적으로 연결한다.
- 실제 입금·미수금·정산 사건은 `settlement_log`로 관리한다.
- 판매와 저장 로트가 다대다로 연결될 가능성을 고려하여 판매 물량 배분 개념을 유지한다.
- `storage_log` 단일 구조는 간편 입력 또는 과거 참고 모델로만 취급하며 기준 모델로 사용하지 않는다.

### 결정 이유

저장 재고의 변화, 판매 확정, 실제 입금은 서로 다른 업무 사건이다. 이를 하나의 이력에 합치면 재고 잔량·감모·분할 판매·분할 입금·미수금·손익과 현금흐름을 정확히 구분하기 어렵다.

### 영향

- 손익분석은 판매 확정 금액과 실제 입금액을 구분할 수 있다.
- 저장손실률과 로트별 잔여재고를 추적할 수 있다.
- 주문 없는 즉시 판매와 주문 기반 분할 판매를 모두 수용할 수 있다.
- 초기 입력 화면은 단순하게 유지하되 내부 업무 사건은 분리해야 한다.
- 판매와 저장 로트 연결을 위한 물량 배분 구조는 상세 설계 시 검토한다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [x] 비즈니스 모델 결정 로그
- [x] 분석 결과 DOCX
- [x] 통합분석 v1.1 DOCX
- [ ] 통합 데이터 사전·ERD
- [ ] 저장·판매·정산 요구사항 및 업무 규칙
- [ ] API·화면·테스트 명세

### 검증 방법

수확부터 저장 입고, 감모, 부분 출고, 판매, 분할 입금, 미수금, 손익 집계까지의 업무 사례를 기준으로 각 사건과 잔량·금액을 재현할 수 있는지 검증한다.

## ADR-0004. 표준 작업코드·작형별 작업계획·실제 작업일지 3단계 모델 채택

- **상태**: Accepted
- **결정일**: 2026-09-14
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**:
  - `docs/DECISIONS.md`
  - `docs/BUSINESS_MODEL_DECISIONS.md`
  - `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`
  - `docs/analysis/영농경영플랫폼_첨부문서_통합분석보고서_v1.1.docx`
- **관련 비즈니스 결정**: BMD-0004

### 문맥

How와 5W1H에서는 작업계획을 계획 대비 실행과 수익성 관리의 핵심으로 다루지만, 벼 상세판의 주요 테이블 후보에는 `work_plan`이 누락되어 있다. 표준 작업코드, 계획, 실제 작업을 하나로 취급하면 업무 정의와 실행 실적을 구분하기 어렵다.

### 결정

작업관리의 기준 업무 모델은 다음 3단계로 채택한다.

```text
표준 작업코드 → 작형별 작업계획 → 실제 작업일지
```

- 표준 작업코드는 작업의 종류·업무 정의·생육단계·기본 검증 기준을 관리한다.
- 작형별 작업계획은 특정 `crop_cycle`에서 해당 작업을 언제, 어떤 목표로 수행할지 관리한다.
- 실제 작업일지는 작업이 언제, 어떻게, 얼마나 수행되었는지 기록한다.
- `work_plan`은 공식 업무 엔티티로 포함한다.
- 하나의 계획은 여러 실제 작업일지로 실행될 수 있으므로 계획과 실적은 1:N 관계를 기본으로 검토한다.
- 계획 없이 발생한 긴급·예외 작업도 작업일지로 기록할 수 있으며, 계획 대비 분석에서는 별도로 표시한다.

### 결정 이유

플랫폼은 작업 기록뿐 아니라 계획 대비 실행, 작업 적기 준수, 계획비용 대비 실제비용, 목표 대비 생산량을 관리해야 한다. `work_plan`이 없으면 플랫폼은 계획관리와 성과분석이 아닌 작업 기록 시스템에 머물게 된다.

### 영향

- 벼 상세판의 19개 테이블 목록은 작업계획을 포함하도록 보완 대상이 된다.
- 표준 작업코드와 작형별 계획의 관계를 별도로 정의해야 한다.
- 실제 작업일지는 계획을 참조하되 계획 입력을 작업 기록의 전제조건으로 강제하지 않는다.
- 계획·실적 비교를 위해 예정기간, 실제기간, 목표량, 실적량, 상태·지연 기준을 후속 결정해야 한다.
- 계획비용과 실제비용을 비교하여 수익성 분석에 연결할 수 있다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [x] 비즈니스 모델 결정 로그
- [x] 분석 결과 DOCX
- [x] 통합분석 v1.1 DOCX
- [ ] 작업계획 요구사항·업무 규칙
- [ ] 통합 데이터 사전·ERD
- [ ] API·화면·테스트 명세

### 검증 방법

표준 작업코드 하나를 특정 작형의 계획에 연결하고, 계획 작업을 여러 차례의 실제 작업일지로 기록한 뒤 완료·부분완료·지연·미수행과 계획 대비 비용·수량을 재현할 수 있는지 확인한다.

## ADR-0006. crop_cycle 업무 의미와 식별 규칙 확정

- **상태**: Accepted
- **결정일**: 2026-09-14
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**:
  - `docs/DECISIONS.md`
  - `docs/BUSINESS_MODEL_DECISIONS.md`
  - `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`
  - `docs/analysis/영농경영플랫폼_첨부문서_통합분석보고서_v1.1.docx`
- **관련 비즈니스 결정**: BMD-0006

### 문맥

문서마다 `crop_cycle_id`를 필지·작물·품종·재배방식 중심으로 표현하거나 농장·작형까지 포함하여 표현하고 있다. `farm`과 `crop_cycle`의 업무 의미 및 식별 규칙을 분리하지 않으면 농장 변경, 필지 분할, 복수 작형, 품종 변경 시 이력 추적이 불안정해진다.

### 결정

- `farm`은 소유·권한·경영 범위를 나타내는 조직 또는 관리 단위로 정의한다.
- `field`는 실제 재배 공간인 필지 단위로 정의한다.
- `crop_cycle`은 특정 재배연도에 특정 필지 또는 재배구획에서 특정 작물·품종·재배방식으로 수행하는 하나의 독립적인 재배 경영 단위로 정의한다.
- `작형`은 `crop_cycle` 자체를 의미하며, `crop_cycle_id`의 별도 구성요소로 다시 포함하지 않는다.
- `crop_cycle_id`는 별도의 불변 식별자로 관리한다. 사람이 읽는 조합명과 식별자를 동일시하지 않는다.
- 업무상 중복 방지 기준은 다음 구성요소를 사용한다.

```text
재배연도 + 필지 또는 재배구획 + 작물 + 품종 + 재배방식 + 작형 순번
```

- `farm_id`는 기본적으로 `field`와 `crop_cycle`의 소유·관리 관계로 연결하며, 식별자 문자열에 중복 포함하지 않는다.
- 같은 필지라도 비용·작업·수확·손익을 독립적으로 관리해야 하면 별도 `crop_cycle`로 구분한다.
- 주요 식별 속성이 변경되면 단순 수정이 아니라 작형 변경 이력 또는 신규 작형 생성 여부를 판단한다.
- 농장 소유·관리 주체의 변경만으로 기존 `crop_cycle_id`를 변경하지 않는다.

### 결정 이유

농장과 필지는 소유·공간 단위이고, 작형은 계획부터 작업·투입·수확·판매·손익까지 연결하는 재배 경영 단위다. 이를 분리하면 농장 이전이나 권한 변경이 과거 재배 이력의 식별자를 흔들지 않고, 필지별·작형별 성과를 독립적으로 분석할 수 있다.

### 영향

- 모든 작업계획, 작업일지, 투입, 비용, 수확, 판매, 정산, 손익 데이터는 `crop_cycle_id`에 연결한다.
- 필지 일부 재배, 복수 작형, 혼작·윤작·후작을 처리하려면 재배구획 또는 작형 순번의 업무 기준을 추가로 정의해야 한다.
- 품종·재배방식 변경 시 기존 이력 보존과 신규 작형 생성 기준이 필요하다.
- 표시용 작형명과 시스템 식별자를 분리해야 한다.

> **[2026-09-22 갱신 — ADR-0050 참고]** "`crop_cycle_id`는 별도의 불변 식별자(UUID)로 관리하며 사람이 읽는 조합명과 동일시하지 않는다"는 위 조항과 "표시용 작형명과 시스템 식별자를 분리해야 한다"는 영향 항목은 **ADR-0050으로 대체**되었다. 이후 `crop_cycle_id` 자체가 재배연도+필지코드+작물+품종+재배방식+순번으로 구성된 사람이 읽는 식별자로 생성된다. 이 문서의 나머지 결정(farm/field/crop_cycle 업무 정의, 중복 방지 구성요소, 변경 이력 판단 원칙)은 그대로 유효하다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [x] 비즈니스 모델 결정 로그
- [x] 분석 결과 DOCX
- [x] 통합분석 v1.1 DOCX
- [ ] crop_cycle 업무 요구사항·상태 규칙
- [ ] 필지·재배구획 관계 정의
- [ ] 통합 데이터 사전·ERD
- [ ] 작형 중복·변경·종료 규칙

### 검증 방법

동일 필지의 복수 작형, 필지 일부 재배, 농장 이전, 품종 변경, 재배 실패 후 재시작 사례에서 `crop_cycle_id`가 과거 작업·비용·수확·손익 이력을 훼손하지 않고 독립적으로 식별되는지 확인한다.

## ADR-0007. 업무 사용자·이해관계자·시스템 역할 분리

- **상태**: Accepted
- **결정일**: 2026-09-14
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**:
  - `docs/DECISIONS.md`
  - `docs/BUSINESS_MODEL_DECISIONS.md`
  - `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`
  - `docs/analysis/영농경영플랫폼_첨부문서_통합분석보고서_v1.1.docx`
- **관련 비즈니스 결정**: BMD-0007

### 문맥

분석 문서의 사용자 그룹 수가 7·8·9개로 다르고, How 문서에는 별도의 7개 RBAC 역할이 정의되어 있다. 이는 이해관계자, 업무 사용자, 시스템 권한 역할을 하나의 목록에서 집계하면서 발생한 차이다.

### 결정

- 업무 사용자 유형은 8개로 관리한다: 경영 책임자, 농장 관리자, 현장 작업자, 판매·정산 담당자, 회계 담당자, 농업 컨설턴트, 귀농·창농 준비자, 농업법인·공동영농 운영 담당자.
- 시스템 RBAC 역할은 7개를 기본으로 유지한다: `SYS_ADMIN`, `FARM_OWNER`, `FARM_MANAGER`, `FIELD_WORKER`, `SALES_MANAGER`, `ACCOUNT_MANAGER`, `CONSULTANT`.
- 이해관계자는 업무 사용자와 별도 목록으로 관리하며, 개발자·운영자·공공·지역기관·데이터 제공기관 등을 포함할 수 있다.
- 농업법인·공동영농 조직은 개인 사용자 역할이 아니라 조직·접근 범위로 관리한다.
- 개발자·운영자는 일반 영농 업무 사용자와 분리하고 `SYS_ADMIN` 또는 별도 운영 접근정책의 대상으로 본다.
- 귀농·창농 준비자는 실제 계획·시뮬레이션 기능 사용 여부에 따라 제한 사용자 또는 별도 역할을 추가 검토한다. 현재 기본 RBAC 역할에는 직접 포함하지 않는다.
- 한 사용자는 업무상 필요에 따라 여러 RBAC 역할을 가질 수 있다.
- 최종 접근권한은 `사용자 역할 + 조직·농장 범위 + 데이터 범위`로 판단한다. 조직, 농장, 필지, 작형, 배정 작업 범위를 분리한다.

### 판매·정산 담당자와 회계 담당자의 승인 책임

| 구분 | 판매·정산 담당자 | 회계 담당자 |
|---|---|---|
| 핵심 책임 | 판매 거래 사실 확인 | 금액·입금·회계 확정 |
| 보는 기준 | 판매처, 판매수량, 단가, 품질등급, 출하내역 | 입금액, 수수료, 운송비, 포장비, 미수금, 증빙 |
| 승인 대상 | 판매등록, 출하내역, 거래처, 단가, 수량 | 정산금액, 입금확인, 비용차감, 증빙, 회계상태 |
| 수정 권한 | 판매정보 수정 | 정산·입금·비용 정보 수정 |
| 민감정보 접근 | 판매단가, 판매처, 채널별 실적 | 입금액, 미수금, 비용, 손익 |
| 최종 결과 | 판매확정 | 정산확정 또는 회계확정 |

판매·정산 담당자의 판매확정과 회계 담당자의 정산확정·회계확정은 서로 다른 승인 단계로 관리한다.

### 결정 이유

업무 사용자는 수행 업무와 책임을 표현하고, RBAC는 시스템 권한 묶음을 표현한다. 조직은 권한을 적용할 범위이며, 이해관계자는 로그인 사용자와 다를 수 있으므로 세 개념을 분리해야 권한·책임·데이터 범위를 정확히 관리할 수 있다.

### 영향

- 문서의 사용자 그룹 수는 업무 사용자 8개와 RBAC 7개로 각각 표시한다.
- 판매·정산 담당자는 판매 거래 사실을 확인하고 판매확정한다.
- 회계 담당자는 금액·입금·비용·증빙을 확인하고 정산확정 또는 회계확정한다.
- 조직 내부 사용자의 역할과 조직·농장·필지·작형 접근범위를 함께 관리해야 한다.
- 귀농·창농 준비자의 접근정책과 농업법인 조직 모델은 후속 업무 결정 대상이다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [x] 비즈니스 모델 결정 로그
- [x] 분석 결과 DOCX
- [x] 통합분석 v1.1 DOCX
- [ ] 사용자 유형·RBAC 매핑표
- [ ] 조직·농장·필지·작형 접근범위 규칙
- [ ] 판매·회계 역할의 책임·승인 규칙
- [ ] 인증·권한 세부 정책

### 검증 방법

개인 농가, 농업법인, 공동영농 조직, 컨설턴트, 귀농 준비자 사례에서 업무 사용자와 RBAC 역할을 분리하고, 각 사용자가 허용된 조직·농장·필지·작형·기능만 접근하는지 검증한다.

## ADR-0008. 수확일 단일 날짜 및 날짜별 수확 사건 유지

- **상태**: Accepted
- **결정일**: 2026-09-14
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**:
  - `docs/DECISIONS.md`
  - `docs/BUSINESS_MODEL_DECISIONS.md`
  - `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`
  - `docs/analysis/영농경영플랫폼_첨부문서_통합분석보고서_v1.1.docx`
- **관련 비즈니스 결정**: BMD-0008

### 문맥

문서에는 수확이 여러 날에 걸칠 수 있어 기간 기록이 필요하다는 관점과 `harvest_date` 단일 날짜 스키마가 공존한다.

### 결정

- `harvest_date`는 단일 날짜 필드로 유지한다.
- `harvest_date`는 하나의 수확 사건이 실제 발생한 날짜를 의미한다.
- 한 작형의 수확이 여러 날에 걸치면 날짜별 수확 사건을 여러 건 기록한다.
- 날짜별 수확 사건마다 수확량, 수분율, 품질등급, 저장 로트 연결 여부를 기록할 수 있다.
- 작형의 전체 수확기간은 날짜별 수확 사건의 최솟값·최댓값으로 해석할 수 있으나, 별도 기간 필드를 기준 데이터로 추가하지 않는다.
- 단일 수확 기록을 등록하는 경우 해당 날짜는 실제 수확 사건의 날짜이며 시작일·완료일·대표일을 혼용하지 않는다.

### 결정 이유

단일 날짜 스키마를 유지하면서도 여러 날에 걸친 실제 수확을 날짜별 사건으로 표현할 수 있다. 이 방식은 수확량·수분율·품질·저장 로트와 날짜를 연결하고, 기존 단일 `harvest_date` 기준과도 일관된다.

### 영향

- `harvest_date`의 의미가 수확 사건 발생일로 고정된다.
- 동일 `crop_cycle`에 여러 수확 기록을 허용해야 한다.
- 작형 단위 총수확량은 날짜별 수확 사건의 합계로 산출한다.
- 수확기간 조회는 날짜별 사건을 집계하여 제공한다.
- 수확 사건별 품질·저장·비용 연결 규칙은 후속 요구사항에서 상세화한다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [x] 비즈니스 모델 결정 로그
- [x] 분석 결과 DOCX
- [x] 통합분석 v1.1 DOCX
- [ ] 수확 업무 규칙·요구사항
- [ ] 수확·품질·저장 데이터 사전
- [ ] 수확 사건 집계·검증 규칙

### 검증 방법

하루 수확, 여러 날 수확, 중단 후 재개 수확 사례에서 수확 사건별 날짜·수량·품질·저장 연결을 기록하고 작형 총수확량과 수확기간이 정확히 집계되는지 검증한다.

## ADR-0009. Frontend 최신 기준 확정

- **상태**: Accepted
- **결정일**: 2026-09-14
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**:
  - `docs/DECISIONS.md`
  - `docs/BUSINESS_MODEL_DECISIONS.md`
  - `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`
  - `docs/analysis/영농경영플랫폼_첨부문서_통합분석보고서_v1.1.docx`
- **관련 비즈니스 결정**: BMD-0009

### 문맥

Where 문서는 Vue 3 또는 React를 선택지로 제시하지만, How 문서는 Vue 3 + TypeScript + Vite를 기술 기준으로 제시한다. 사용환경 요구사항과 실제 구현 기술 결정을 구분할 필요가 있다.

### 결정

- Frontend UI Framework는 Vue 3를 사용한다.
- 프로그래밍 언어는 TypeScript를 사용한다.
- 빌드 도구는 Vite를 사용한다.
- 모바일 제공 방식은 PWA로 한다.
- 데스크톱·관리·분석 제공 방식은 PC Web으로 한다.
- Where의 “Vue 3 또는 React”는 초기 기술 선택지로 해석하고, 현재 최신 구현 기준은 How의 “Vue 3 + TypeScript + Vite”로 한다.
- React로 변경하려면 별도 기술 의사결정과 관련 문서 갱신이 필요하다.

### 결정 이유

현장 모바일 PWA와 사무실 PC Web을 하나의 Frontend 기술 체계로 지원하고, TypeScript로 업무 데이터와 API 계약의 불일치를 줄이며, Vite로 개발·빌드 기준을 통일한다.

### 영향

- Vue Router, 상태관리, UI 컴포넌트, PWA 오프라인·업데이트 정책은 후속 설계 대상이다.
- Frontend 테스트는 Vue 기준으로 세부화한다.
- React 전환은 단순 설정 변경이 아니라 별도 기술 결정으로 관리한다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [x] 비즈니스 모델 결정 로그
- [x] 분석 결과 DOCX
- [x] 통합분석 v1.1 DOCX
- [ ] Frontend 상세 개발 규칙
- [ ] PWA 오프라인·캐시·업데이트 정책
- [ ] Vue 화면·상태·테스트 규칙

### 검증 방법

Vue 3 + TypeScript + Vite 기준으로 모바일 PWA와 PC Web 제공 요구를 충족하는지, 업무 데이터 타입과 화면·API 계약이 일관되는지 확인한다.

## ADR-0005. 공통 투입 사건과 작물별 상세 투입의 계층 구조 채택

- **상태**: Accepted
- **결정일**: 2026-09-14
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**:
  - `docs/DECISIONS.md`
  - `docs/BUSINESS_MODEL_DECISIONS.md`
  - `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`
  - `docs/analysis/영농경영플랫폼_첨부문서_통합분석보고서_v1.1.docx`
- **관련 비즈니스 결정**: BMD-0005

### 문맥

공통 모델의 자재·인력·장비 투입 구조와 벼 특화 모델의 비료·농약 기록 구조가 병존한다. 하나의 실제 투입을 공통 기록과 특화 기록에 각각 중복 저장하면 비용과 수량이 중복 집계될 수 있다.

### 결정

현재 단계의 투입 업무 모델은 다음 계층으로 채택한다.

```text
작업일지(work_log)
    ├── 자재·투입 사건(input_usage)
    │      └── 자재 상세(material_detail)
    │             ├── 비료 상세(fertilizer_detail)
    │             ├── 농약 상세(pesticide_detail)
    │             └── 종자·기타 자재 상세
    ├── 인력 투입 사건(labor_usage)
    └── 장비 사용 사건(equipment_usage)
```

- 공통 투입 사건을 비용·수량·작형 집계의 기준 원본으로 사용한다.
- 자재 상세는 자재 유형별 농업 업무 정보를 보완한다.
- 비료·농약·종자·기타 자재 상세는 공통 투입 사건에 연결하며, 별도 원본으로 중복 저장하지 않는다.
- 인력과 장비는 각각 별도 투입 사건으로 관리한다.
- 공통 투입 사건과 상세 정보의 비용은 하나의 실제 투입에 대해 한 번만 집계한다.
- 상세 구조와 필드는 작물별 업무 검토에 따라 확장할 수 있으나, 공통 원본과 비용 집계 원칙은 유지한다.

### 결정 이유

공통 구조는 작형별·작물별 비용과 투입량을 일관되게 집계하고, 상세 구조는 비료·농약 등 작물별 농업 의미와 검증 기준을 보존한다. 두 계층을 연결하면 확장성과 현장 표현력을 동시에 확보할 수 있다.

### 영향

- `material_use_log`·`labor_log`·`equipment_use_log`와 `fertilizer_log`·`pesticide_log`의 관계는 공통 사건과 상세 정보의 관계로 재해석한다.
- `input_usage`·`material_detail`·`labor_usage`·`equipment_usage`의 업무 정의를 후속 데이터 사전에 명시해야 한다.
- 계획 투입과 실제 투입을 비교하려면 작업계획과 각 투입 사건을 연결해야 한다.
- 자재 구매·재고·실제 사용 비용을 분리할지 여부는 후속 업무 결정 대상이다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [x] 비즈니스 모델 결정 로그
- [x] 분석 결과 DOCX
- [x] 통합분석 v1.1 DOCX
- [ ] 공통·작물별 투입 데이터 사전
- [ ] 비용 집계·중복 방지 업무 규칙
- [ ] 작업계획·작업일지·투입 연결 규칙

### 검증 방법

하나의 비료·농약·인력·장비 투입을 작업일지에 연결하고, 공통 투입 사건과 상세 정보가 함께 조회되면서도 비용과 수량이 한 번만 집계되는지 확인한다.

## ADR-0010. crop_cycle 생성 시점 및 상태전이 모델

- **상태**: Accepted
- **결정일**: 2026-09-16
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`(8장 질문7)
- **관련 ADR**: ADR-0006(crop_cycle 식별 규칙)과 함께 적용

### 문맥

ADR-0006은 `crop_cycle`의 식별 규칙을 정했지만, 작형을 계획 단계에서 생성하는지 실제 재배 시작 시 생성하는지, 그리고 취소·중단된 작형을 어떻게 표현하는지는 정하지 않았다.

### 결정

- `crop_cycle`은 계획 단계에서 생성한다. 실제 작업일지가 최초 등록되면 상태를 `IN_PROGRESS`로 전환한다.
- `crop_cycle.status`는 `PLANNED`, `IN_PROGRESS`, `HARVESTED`, `SETTLED`, `CLOSED`, `CANCELLED`, `FAILED`로 관리한다.
- 계획 취소, 중단, 재배 실패 이력은 삭제하지 않고 `crop_cycle_history`에 상태 전이 이력으로 저장한다.

### 결정 이유

계획·실행·결산을 동일 작형에서 추적하려면 작형은 실적이 발생하기 전, 계획 단계에서 먼저 존재해야 한다. 상태값으로 취소·실패를 보존하면 과거 이력이 삭제로 사라지지 않는다.

### 영향

- 작업계획(work_plan)은 `PLANNED` 상태의 crop_cycle에도 등록할 수 있어야 한다.
- 대시보드·목록 화면은 상태별 필터링(계획/진행/수확완료/정산완료/종료/취소/실패)을 지원해야 한다.
- 상태 전이 규칙(예: SETTLED 이후 IN_PROGRESS로 되돌릴 수 있는지)은 후속 업무 규칙에서 상세화한다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [x] 분석 결과 DOCX(8장 질문7)
- [ ] crop_cycle 데이터 사전(status, crop_cycle_history)
- [ ] 작형 상태 전이 업무 규칙

### 검증 방법

계획 등록 → 작업일지 최초 등록 → 수확 → 정산 → 종료의 정상 흐름과, 계획 취소·재배 실패의 예외 흐름 모두에서 상태와 이력이 올바르게 기록되는지 확인한다.

## ADR-0011. 수확량 다단계 수량 구분 모델

- **상태**: Accepted
- **결정일**: 2026-09-16
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`(7장 "수확량의 조곡·정곡·상품량 전환 규칙", 8장 질문10)
- **관련 ADR**: ADR-0008(수확일 처리)과 함께 적용

### 문맥

수확량을 조곡·정곡·상품량 중 하나로 단일화할지가 미결이었다. 수확·품질·저장·판매·손익 각 단계가 서로 다른 수량 개념을 사용하므로 하나로 고정하면 단계 간 연결이 끊어진다.

### 결정

- 수확량을 하나의 값으로 단순화하지 않고 원물수확량·건조후수량·가공후수량·상품량·비상품량·판매가능수량으로 구분한다.
- `harvest_log`에는 원물수확량(`raw_harvest_qty`)을 저장한다.
- 품질·저장·판매 단계에서 건조후수량(`dried_qty`), 가공후수량(`processed_qty`), 상품량(`marketable_qty`), 판매수량(`sold_qty`)을 연결한다.
- 전환율(원물→건조후→가공후 등)은 공식자료 또는 현장검증값으로 관리하며, 확인되지 않은 값은 추정으로 표시한다.
- 손익분석의 기본 수량 기준은 판매가능수량 또는 실제 판매수량으로 한다.

### 결정 이유

농산물 표준규격은 포장·등급 기준의 상품화된 농산물을 규정하므로, 수확 직후 원물량과 실제 판매 가능한 수량은 다르다. 단계별 수량을 구분해야 상품화율·저장손실률·손익을 정확히 산출할 수 있다.

### 영향

- 손익분석·KPI(상품화율, 불량률)는 이 다단계 수량 구조를 전제로 산출식을 정의해야 한다.
- 품질검사·저장·판매 화면은 각 단계에서 어떤 수량 필드를 다루는지 명확히 구분해야 한다.
- 전환율 미확인 항목은 `TODO: FIELD_VALIDATION_REQUIRED`로 표시한다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [x] 분석 결과 DOCX(7장, 8장 질문10)
- [ ] harvest_log/quality_test/storage_lot/sales_log 수량 필드 데이터 사전
- [ ] 전환율 기준값 및 출처 기록

### 검증 방법

원물수확 → 건조 → 가공 → 상품량 확정 → 판매까지 수량이 단계별로 감소·전환되는 사례를 재현하고, 각 단계의 수량과 최종 손익 기준 수량이 문서와 일치하는지 확인한다.

## ADR-0012. 자재·인력·장비 비용 계산 및 배분 모델

- **상태**: Accepted
- **결정일**: 2026-09-16
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`(7장 "비용 자동계산" 및 "비용 배분 기준")
- **관련 BMD**: BMD-0013

### 문맥

비용 자동계산의 단가 기준과, 필지·작형·농장 단위 비용 배분 기준이 미결이었다. 두 항목은 손익분석의 정확도에 직접 영향을 준다.

### 결정

- 비용 자동계산은 "수량 × 단가"를 기본으로 하며, 단가는 실제 거래단가와 표준단가를 구분해 관리한다.
- 자재비는 사용량 × 실제 구매단가, 인건비는 작업시간·작업일수 × 인력단가, 장비비는 사용시간·작업면적·임차단가 중 선택하여 계산한다.
- 보유장비는 감가상각·연료비·수리비·보험료를 분리하고, 임차장비는 실제 임차료를 기준으로 한다.
- 비용은 기본적으로 `crop_cycle_id`에 직접 귀속시킨다.
- 공동비용(필지 공통비, 농장 공통비, 장비 공통비, 저장고 비용, 운송비)은 면적·사용기간·작업시간·매출비중·저장량·출하량 등 명시된 배분 기준에 따라 배분한다.
- 보조금은 비용차감, 기타수익, 투자보조 중 하나로 정책을 선택해 처리한다.

### 결정 이유

단가와 배분 기준을 명확히 하지 않으면 작형별 비용이 왜곡되어 손익 비교가 무의미해진다. 실제 거래단가와 표준단가를 구분해야 현금흐름 분석과 경영원가 분석을 모두 지원할 수 있다(BMD-0013).

### 영향

- `cost_log`는 비용 유형별 계산 기준(단가 유형, 배분 기준)을 컬럼 또는 참조로 가져야 한다.
- 공동비용 배분 정책은 회계 정책 문서로 별도 관리하고 변경 이력을 남긴다.
- 보조금 처리 정책은 후속 업무 결정으로 확정한다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [x] 분석 결과 DOCX(7장)
- [ ] cost_log 데이터 사전
- [ ] 공동비용 배분 정책 문서
- [ ] 보조금 처리 정책 결정

### 검증 방법

자가노동·고용노동·보유장비·임차장비가 혼재된 작형에서 비용이 유형별로 올바르게 계산되고, 필지 공통비와 농장 공통비가 관련된 모든 crop_cycle에 배분 기준대로 분배되는지 확인한다.

## ADR-0013. 품질-판매단가-손익 연결 모델

- **상태**: Accepted
- **결정일**: 2026-09-16
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`(7장 "품질 결과가 판매단가와 손익에 반영되는 규칙")
- **관련 ADR**: 없음

### 문맥

품질 결과가 판매단가·상품화율·손익분석에 어떻게 연결되는지, 그리고 공식 등급과 거래처 등급을 어떻게 구분할지가 미결이었다.

### 결정

- 품질등급은 공식 표준규격 등급과 거래처 자체 등급체계를 구분해 저장한다.
- 판매단가는 품질등급별로 기록한다.
- 상품화율 = 상품량 ÷ 총수확량, 불량률 = 비상품량 ÷ 총수확량으로 산출한다.
- 손익 반영은 실제 판매단가와 판매가능수량(ADR-0011) 기준으로 한다.
- 품질등급 변경은 변경 이력과 승인을 필요로 한다.

### 결정 이유

농산물 표준규격은 포장·등급 기준에 따라 상품화된 농산물을 규정한다. 품질과 등급을 판매단가·손익과 명시적으로 연결해야 등급별 수익성 차이를 분석할 수 있다.

### 영향

- `quality_test`는 공식 등급 코드와 거래처 등급 코드를 별도 필드로 가져야 한다.
- 손익분석(ADR-0015)은 품질등급별 판매단가를 반영해야 한다.
- 등급 변경 승인 절차는 화면 권한 모델(ADR-0019)과 연결된다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [x] 분석 결과 DOCX(7장)
- [ ] quality_test 데이터 사전
- [ ] 등급 변경 승인 업무 규칙

### 검증 방법

동일 작형에서 등급이 다른 두 판매 건의 단가와 손익 반영액이 등급에 따라 다르게 계산되는지, 등급 변경 시 이력이 남는지 확인한다.

## ADR-0014. 저장·판매·정산 세부 사건 확장 모델

- **상태**: Accepted
- **결정일**: 2026-09-16
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`(7장 "저장 감모와 폐기량", "판매·정산·입금·미수금의 업무적 구분", 8장 질문12)
- **관련 ADR**: ADR-0003(저장·판매·정산 분리형 모델)을 세부 확장

### 문맥

ADR-0003은 `storage_lot`/`inventory_txn`/`sales_log`/`sales_order`/`settlement_log`의 큰 구조를 정했지만, 저장 감모·폐기가 손익에 반영되는 방식과, 정산·입금·미수금을 어떤 엔티티로 분리하는지는 정하지 않았다.

### 결정

- 저장 감모·폐기는 `inventory_txn`의 사건 유형(감모, 폐기)으로 기록하고, 판매가능수량 감소 및 폐기손실로 손익에 반영한다.
- 폐기에는 사진, 폐기사유, 승인자 기록을 증빙으로 남긴다.
- 판매(`sales_log`), 정산(`settlement_log`), 입금(`payment_log`)을 분리한다.
  - `sales_log`: 판매수량·단가·매출
  - `settlement_log`: 수수료·운송비·차감 후 정산금액
  - `payment_log`: 실제 입금일·입금액
- 미수금 = 정산금액 - 입금액으로 계산한다.
- 손익 확정은 정산 및 입금 상태가 반영된 후 이루어진다.

### 결정 이유

판매 확정, 정산 확정, 실제 입금은 시점과 금액이 다를 수 있다. 이를 분리해야 매출·현금흐름·미수금을 각각 정확히 추적할 수 있다.

### 영향

- 정산과 입금을 분리했으므로 부분 입금·지연 입금 사례를 표현할 수 있다.
- 회계 담당자는 `settlement_log`와 `payment_log`를 각각 확인·승인해야 한다(ADR-0007의 승인 분리와 연결).
- 저장 감모·폐기 증빙 요구사항은 화면 설계에 반영해야 한다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [x] 분석 결과 DOCX(7장, 8장 질문12)
- [ ] inventory_txn/settlement_log/payment_log 데이터 사전
- [ ] 미수금 집계 및 손익확정 업무 규칙

### 검증 방법

판매 확정 후 정산금액이 확정되고, 입금이 여러 번에 걸쳐 부분적으로 이루어지는 사례에서 미수금이 정확히 줄어들고, 감모·폐기 사건이 판매가능수량과 손익에 반영되는지 확인한다.

## ADR-0015. 경영 대시보드 및 손익분석 집계 모델

- **상태**: Accepted
- **결정일**: 2026-09-16
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`(7장 "dashboard_metric의 집계 단위", 8장 질문13)
- **관련 BMD**: BMD-0012(핵심 성과지표)

### 문맥

대시보드 지표를 농장·필지·작형 중 어느 단위로 집계할지가 미결이었다. 집계 기준이 불명확하면 대시보드 수치가 서로 다른 기준으로 섞여 표시될 위험이 있다.

### 결정

- 손익·작업·수확·판매의 기본 집계 단위(원천)는 `crop_cycle_id`로 한다.
- `profit_summary`는 `crop_cycle_id` 단위로 생성한다.
- `dashboard_metric`은 `crop_cycle_id` 원천 데이터를 `field_id`(필지별), `crop_code`(작물별), `farm_id`(농장 전체)로 상향 집계한다.
- 집계 기간은 일간, 월간, 시즌, 연간으로 구분한다.
- 모든 대시보드 수치에는 집계 기준(단위·기간·상태)을 함께 표시한다.

### 결정 이유

작형(crop_cycle)이 계획·실행·비용·수확·판매·손익이 실제로 연결되는 최소 단위이므로, 이를 원천으로 삼아야 상위 집계(필지·작물·농장)가 왜곡 없이 산출된다.

### 영향

- BMD-0012에서 정한 최상위 KPI(작형별 순이익)는 이 집계 모델을 기반으로 산출한다.
- 대시보드 화면은 집계 단위·기간을 선택할 수 있는 UI를 가져야 한다.
- 원천 데이터가 변경되면 집계 데이터가 재계산 가능해야 한다(ADR-0018의 원천 우선 원칙과 연결).

### 관련 소스 갱신

- [x] 기술 결정 로그
- [x] 분석 결과 DOCX(7장, 8장 질문13)
- [ ] profit_summary/dashboard_metric 데이터 사전
- [ ] 대시보드 화면 설계

### 검증 방법

동일 필지에 복수 작형이 있는 경우, 필지 단위 집계가 각 작형 데이터의 정확한 합으로 산출되는지, 농장 단위 집계가 다시 그 합으로 산출되는지 확인한다.

## ADR-0016. market_risk_log 시장위험 로그 모델

- **상태**: Accepted
- **결정일**: 2026-09-16
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`(7장 "market_risk_log의 의미와 필드")
- **관련 ADR**: 없음

### 문맥

`market_risk_log`의 의미와 필드가 정의되지 않아, 외부 시장가격과 내부 원가·재고·판매계획을 비교하는 기능을 설계할 수 없었다.

### 결정

- 시장위험은 외부 가격정보와 내부 원가·재고·판매계획의 차이를 기록하는 의사결정 로그로 관리한다.
- `market_risk_log`는 다음 필드를 가진다: `risk_id`, `crop_cycle_id`, `crop_code`, `observed_date`, `market_price`, `price_source`(예: KAMIS), `internal_cost_per_kg`, `target_price`, `risk_type`(가격하락/가격급등/저장손실/판로부족), `risk_level`(낮음/보통/높음), `decision_action`(즉시판매/저장유지/분할판매/계약검토), `note`.
- 시장가격은 KAMIS 등 외부 기준값으로 수집하며, 실제 판매 의사결정은 내부 생산비·재고·판매전략과 함께 비교한 결과로 내린다.

### 결정 이유

시장가격 자체는 참고자료일 뿐이며, 실제 판매 시점·방식 결정은 내부 원가와 재고 상황을 함께 고려해야 한다. 이를 로그로 남겨야 판매 의사결정의 근거를 추적할 수 있다.

### 영향

- 판매 의사결정 화면은 이 로그를 조회·입력할 수 있어야 한다.
- KAMIS 연동 여부(로드맵 참고)는 이 로그의 `price_source` 자동 수집 여부에 영향을 준다.
- risk_level에 따른 알림 기능은 후속 요구사항으로 검토한다.
- (2026-09-27 갱신) 알림 기능은 ADR-0052로 후속 결정되었다. 신규 알림 전담 도메인을 만들지 않고, 본 ADR의 시장위험 알림은 DOM-22(시장위험·판매의사결정 지원)에 FR-RISK-04로 편입한다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [x] 분석 결과 DOCX(7장)
- [ ] market_risk_log 데이터 사전
- [ ] 판매 의사결정 화면 설계

### 검증 방법

내부 생산비보다 시장가격이 낮은 상황과 높은 상황 각각에서 risk_type·risk_level이 적절히 판정되고, decision_action이 기록·조회되는지 확인한다.

## ADR-0017. 작물 확장 데이터 구조 모델

- **상태**: Accepted
- **결정일**: 2026-09-16
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`(7장 "벼 이외 4개 작물의 업무 규칙과 확장 데이터")
- **관련 BMD**: BMD-0011(벼 MVP 1차 범위 및 5작물 확장 구조)

### 문맥

BMD-0011에서 1차 구현은 벼로 한정하되 공통 구조는 5작물 확장을 전제로 하기로 했다. 이를 기술적으로 어떻게 구현할지가 정해지지 않았다.

### 결정

- 공통 데이터 모델(crop_cycle, work_plan, work_log, cost_log, harvest_log, sales_log 등)은 작물에 관계없이 유지한다.
- 작물별 특화 데이터는 확장 구조(작물별 상세 테이블 또는 `extra_data` JSONB)로 관리한다.
- 작물별 특화 항목 예시: 양파(조생/중만생, 월동, 도복, 저장로트, 부패율, 판매시기), 마늘(종구, 파종, 월동, 건조, 저장손실, 종구비 비중), 고구마(종순, 삽식, 큐어링, 상품화율, 저장온습도, 직거래), 고추(육묘, 지주/유인, 반복수확, 방제비, 건조수율, 수확회차), 벼(물관리, 중간낙수, 출수, 수분율, 건조비).
- 공식 근거가 없는 작물별 수치는 `TODO: FIELD_VALIDATION_REQUIRED`로 표시한다.

### 결정 이유

작물마다 세부 항목은 다르지만 공통 코드·단위·작형 구조를 유지해야 데이터 표준화와 확장이 가능하다. 확장 시 공통 테이블을 다시 설계하지 않아도 되도록 한다.

### 영향

- `crop_master`는 5개 작물 코드를 초기 등록한다(BMD-0011).
- 확장 작물 착수 시 작물별 상세 테이블 또는 extra_data 스키마를 신규로 설계해야 한다.
- 공통 API와 작물 특화 API의 분리 원칙(BMD-0011)을 유지한다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [x] 분석 결과 DOCX(7장)
- [ ] 작물별 확장 데이터 사전(양파/마늘/고구마/고추)
- [ ] extra_data 스키마 확장 전략 문서

### 검증 방법

두 번째 확장 작물(예: 양파) 착수 시, crop_cycle·work_plan·work_log 등 공통 테이블을 변경하지 않고 작물별 특화 데이터만 추가하여 업무를 표현할 수 있는지 확인한다.

## ADR-0018. 오프라인 동기화 및 Data Twin 실시간성 모델

- **상태**: Accepted
- **결정일**: 2026-09-16
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`(7장 "오프라인 입력 충돌", "Data Twin의 동기화 주기")
- **관련 ADR**: 없음

### 문맥

모바일 현장 입력의 오프라인 임시저장·재전송·충돌 처리 기준과, Data Twin의 동기화 주기·실시간성 의미가 모두 미결이었다. 두 항목은 모두 "현장 데이터가 서버에 언제·어떻게 반영되는가"를 다루므로 함께 정의한다.

### 결정

- MVP 단계의 Data Twin은 실시간 자동제어가 아니라, 작형 중심 영농 업무 데이터의 준실시간 디지털 복제 모델로 정의한다.
- 모바일 현장 입력은 오프라인 임시저장을 허용한다. 임시 데이터는 `client_temp_id`로 식별한다.
- 동기화 상태는 `LOCAL_SAVED`, `SYNC_PENDING`, `SYNCED`, `SYNC_FAILED`로 관리한다.
- 온라인 입력은 즉시 동기화하고, 오프라인 입력은 네트워크 회복 시 동기화한다.
- 중복 검증은 사용자, 작형, 작업일, 작업유형, 임시ID 기준으로 수행하며, 서버 데이터와 다르면 관리자 검토로 충돌을 처리한다.
- 사진은 업로드 전 압축하고 재전송 큐로 관리하며, 실패 시 재시도 횟수와 마지막 오류를 저장한다.
- 주요 데이터 수정 시 변경 전/후 값과 사유를 기록한다.
- 원천 데이터(작업일지, 수확, 판매, 정산)를 우선하며, 대시보드 등 집계 데이터는 원천에서 재계산 가능해야 한다.
- 센서 연계는 이번 결정 범위에 포함하지 않고 후속 확장 영역으로 둔다.

### 결정 이유

논밭 현장은 네트워크가 불안정하므로 오프라인 저장 없이는 데이터 유실 위험이 크다. 동시에 MVP 단계에서 완전한 실시간 자동제어를 요구하면 개발 범위가 과도해지므로, "준실시간 데이터 수집" 수준으로 실시간성을 정의한다.

### 영향

- 프런트엔드 모바일 화면은 오프라인 저장·동기화 상태 표시·재전송 큐를 구현해야 한다.
- 백엔드는 `client_temp_id` 기반 중복 검증과 충돌 검토 API를 제공해야 한다.
- 집계 데이터(ADR-0015의 dashboard_metric)는 원천 데이터 변경 시 재계산 가능한 구조로 설계해야 한다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [x] 분석 결과 DOCX(7장)
- [ ] 오프라인 동기화 API 명세
- [ ] 충돌 처리 업무 규칙 및 관리자 검토 화면

### 검증 방법

네트워크 단절 상태에서 작업일지를 여러 건 입력하고, 네트워크 회복 시 정상 동기화·중복 미발생·충돌 시 관리자 검토로 이어지는지 현장 시나리오로 검증한다.

## ADR-0019. 화면별 권한 상세 모델

- **상태**: Accepted
- **결정일**: 2026-09-16
- **개정(2026-10-05, ADR-0089)**: 물리 삭제 금지는 업무 기록(판매·정산·작업·비용 등)에 적용한다. 감사로그·접속기록은 3년 경과 시 물리 삭제 원칙(ADR-0089, 실행 잠정 보류)을 따른다.
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`(7장 "화면별 읽기·쓰기·승인 권한")
- **관련 ADR**: ADR-0007(사용자·역할 분리)을 화면 단위로 확장

### 문맥

ADR-0007은 업무 사용자·RBAC 역할·승인 책임을 분리했지만, 화면 단위의 조회·등록·수정·삭제·승인 권한을 어떻게 판단할지는 정하지 않았다.

### 결정

- 권한은 업무 역할, 농장 범위, 데이터 민감도, 승인 책임을 조합해 정의한다.
- 조회는 역할과 농장 범위 기준, 등록은 담당 업무 범위 기준, 수정은 상태값과 작성자·승인여부 기준으로 판단한다.
- 삭제는 원칙적으로 제한하며, 비활성화 또는 취소 처리로 대체한다.
- 판매확정, 정산확정, 월마감 등은 별도 승인 권한으로 관리한다(ADR-0007의 승인 분리와 연결).
- 판매단가, 입금액, 손익 등 민감정보는 접근을 제한한다.
- Frontend의 메뉴 숨김과 별도로 Backend가 모든 요청을 재검증한다.

### 결정 이유

메뉴 숨김만으로는 권한을 강제할 수 없으며, 화면 단위 권한을 역할·범위·민감도·승인 책임의 조합으로 판단해야 실제 업무 분리(예: 현장 작업자에게 손익 비노출)가 시스템적으로 보장된다.

### 영향

- 모든 화면·API는 권한 판단 로직(역할+농장범위+데이터범위+승인상태)을 공통으로 사용해야 한다.
- 삭제 대신 비활성화·취소 상태를 사용하는 데이터 모델 원칙이 전체 테이블에 적용되어야 한다.
- 프런트엔드 라우터의 메뉴 제어는 참고용이며 최종 판단은 항상 백엔드가 수행한다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [x] 분석 결과 DOCX(7장)
- [ ] 화면×RBAC 권한 매핑표
- [ ] 공통 권한 판단 로직 설계

### 검증 방법

FIELD_WORKER 역할이 손익·정산 화면에 접근할 수 없는지, 삭제 요청이 실제로는 비활성화로 처리되는지, Frontend 메뉴를 우회한 API 직접 호출도 Backend에서 차단되는지 확인한다.

## ADR-0020. 인증·보안·감사로그 정책

- **상태**: Accepted
- **결정일**: 2026-09-16
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`(7장 "JWT·비밀번호·감사로그·보관 정책")
- **관련 BMD**: BMD-0015(데이터 소유권 정책)와 연계

### 문맥

인증 방식, 비밀번호 저장, 감사로그, 접속기록, 보관·파기 정책이 정해지지 않았다. `database/ddl/001_create_tables.sql`에 비밀번호가 평문으로 하드코딩된 상태로 남아 있어 이 정책의 확정이 시급하다.

### 결정

- 인증은 JWT의 Access Token + Refresh Token 구조를 사용한다.
- 비밀번호는 평문 저장을 금지하고 안전한 해시로 저장한다.
- 권한 부여·변경·말소 이력을 보관한다.
- 판매확정, 정산확정, 손익확정, 월마감, 권한변경은 감사로그를 필수로 남긴다.
- 접속기록은 사용자, 일시, IP, 수행업무를 기록한다.
- 보관·파기 정책은 업무·회계·보안 목적별 보관기간을 정의하고, 목적 달성 또는 보관기간 경과 시 파기한다.

### 결정 이유

개인정보의 안전성 확보조치 기준은 접근권한 관리, 접속기록 보관·점검, 암호화 조치를 요구한다. 판매·정산·손익 등 경영 민감정보를 다루는 플랫폼은 최소한 이 수준의 통제를 갖추어야 한다.

### 영향

- 현재 `database/ddl/001_create_tables.sql`의 평문 비밀번호(`<비밀번호 — 보안상 기록 삭제, 2026-12-05 회전>` 등)는 이 결정에 위반되므로 스키마·시크릿 관리 방식을 재작업해야 한다.
- 감사로그 대상 행위(판매확정 등)는 ADR-0007·ADR-0019의 승인 권한과 연결되어야 한다.
- 보관·파기 정책은 개인정보 처리방침(BMD-0015)에도 반영해야 한다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [x] 분석 결과 DOCX(7장)
- [ ] 인증/JWT 설계 문서
- [ ] 감사로그·접속기록 데이터 사전
- [ ] 보관·파기 정책 문서
- [ ] DDL의 평문 비밀번호 제거 및 시크릿 관리 방식 변경

### 검증 방법

비밀번호가 DB에 해시로만 저장되는지, 판매확정·정산확정 등 지정된 행위마다 감사로그가 생성되는지, 보관기간이 지난 로그가 파기 정책대로 처리되는지 확인한다.

## ADR-0021. 요구사항 추적성 체계

- **상태**: Accepted
- **결정일**: 2026-09-16
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_자료분석_요구사항및미결정사항_2026-09-14.docx`(7장 "요구사항-업무-데이터-화면-검증 항목의 추적 기준")
- **관련 ADR**: 없음

### 문맥

요구사항ID에서 테스트ID까지 추적 가능한 체계가 정해지지 않아, 로드맵 v2.0이 요구하는 `docs/TRACEABILITY_MATRIX.md`의 컬럼 구조를 확정할 수 없었다.

### 결정

- 모든 핵심 기능은 다음 체인으로 추적 가능해야 한다: Requirement ID → Business Process → Wiki ID → Data Entity → Table/Column → API ID → Screen ID → Function Code → Validation Rule → Test Case ID.
- 관리 컬럼은 `requirement_id`, `business_process_id`, `wiki_id`, `entity_name`, `table_name`, `api_id`, `screen_id`, `function_code`, `validation_id`, `test_id`, `trace_status`(COMPLETE/PARTIAL/MISSING/REVIEW_REQUIRED)로 구성한다.

### 결정 이유

스마트농업법의 스마트농업데이터 표준화 취지에 맞추어, 플랫폼의 데이터·코드·화면·테스트 추적성을 처음부터 관리해야 후속 변경 시 영향 범위를 빠르게 파악할 수 있다.

### 영향

- `docs/TRACEABILITY_MATRIX.md`는 이 컬럼 구조를 기준으로 작성해야 한다(로드맵 v2.0 6장과 일치).
- 신규 요구사항·ADR·BMD는 이 체계에 맞춰 ID를 부여해야 한다.
- `trace_status`가 MISSING 또는 REVIEW_REQUIRED인 행은 구현 착수 전 우선 해소 대상으로 관리한다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [x] 분석 결과 DOCX(7장)
- [ ] docs/TRACEABILITY_MATRIX.md 최초 작성
- [ ] 요구사항ID 부여 규칙(REQ-{도메인코드}-{순번}) 적용

### 검증 방법

임의의 요구사항 하나를 선택해 Requirement ID부터 Test Case ID까지 전 구간을 문서에서 실제로 추적할 수 있는지 확인한다.

## ADR-0022. 자재 투입 기록 범위 한정(구매·입고·재고관리 제외)

- **상태**: Accepted
- **결정일**: 2026-09-17
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/prd/영농경영플랫폼_요구사항정의서_v1.1.docx`(FR-MATERIAL-04)
- **관련 ADR**: ADR-0005(공통 투입 사건과 작물별 상세 투입의 계층 구조)

### 문맥

문서 충돌·정합성 감사 과정에서, PRD v1.1의 FR-MATERIAL-04에 "자재의 사용량만 기록하도록 함"이라는 결정 문구가 태그 체계에 없는 "결정완료"로 직접 기입되어 있었다. 이 결정은 `docs/DECISIONS.md`/`docs/BUSINESS_MODEL_DECISIONS.md` 어디에도 등록되지 않은 상태였다. 이번 ADR은 PRD에 먼저 기입된 결정을 결정 로그로 역등록하는 것이다.

### 결정

DOM-06 자재 투입 관리의 MVP 범위는 자재의 실제 사용량 기록(input_usage/material_detail, ADR-0005)으로 한정한다. 자재의 구매·입고·재고 수량을 별도로 관리하는 기능(자재 입고, 재고 잔량 추적, 발주)은 MVP 범위에 포함하지 않는다.

### 결정 이유

MVP의 핵심 목표는 작형별 비용·손익 분석이며, 이는 "얼마를 썼는가"(사용량×단가)만으로 충족된다. 구매·입고·재고 관리는 사용량 기록과 독립적인 별도의 재고관리 업무 영역으로, 벼 재배 현장의 1차 파일럿 규모(BMD-0010)에서 우선순위가 낮다.

### 영향

- `input_usage`/`material_detail`(ADR-0005)은 사용 시점의 수량·단가만 기록하며, 재고 잔량 컬럼이나 입고 이벤트 테이블을 설계 단계에서 추가하지 않는다.
- 자재 재고관리는 POST-MVP 확장 과제로 별도 관리한다.
- PRD FR-MATERIAL-04의 "결정완료" 태그는 "출처"로 교체하고 본 ADR을 출처로 인용한다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [ ] PRD FR-MATERIAL-04 태그·출처 갱신
- [ ] PRD 6.1절에서 FR-MATERIAL-04 제외(이미 결정된 항목이므로 미결정 목록에서 제거)

### 검증 방법

자재 사용 기록 입력 시 재고 잔량 조회·입고 등록 기능이 요구되지 않는지, 비용 집계(cost_log)가 사용량×단가만으로 정상 산출되는지 확인한다.

## ADR-0023. 자재 상세정보 자유텍스트 등록 원칙

- **상태**: Accepted
- **결정일**: 2026-09-17
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/prd/영농경영플랫폼_요구사항정의서_v1.1.docx`(FR-MATERIAL-06)
- **관련 ADR**: ADR-0027(자재 대분류·상세정보 코드화 범위 정합화, 본 ADR과 FR-MATERIAL-05의 관계를 정리)

### 문맥

PRD v1.1의 FR-MATERIAL-06에 "자재 상세코드는 코드 기반이 아닌 TEXT형태(예: 재초매트)로만 등록한다"는 결정이 "결정완료" 태그로 직접 기입되어 있었으나 결정 로그에는 없었다. 동시에 같은 문서의 FR-MATERIAL-05는 자재를 "대분류+상세코드로 구분 관리"한다고 서술하여 겉보기에 모순되는 상태였다(ADR-0027에서 정합화).

### 결정

자재 상세정보(개별 자재명)는 상세코드 마스터를 두지 않고 자유텍스트로 등록한다. 기준정보_데이터정의서_v0.2(RDD-002)가 제안한 `material_master`(상세코드 마스터)는 MVP 단계에서 운영하지 않는다.

### 결정 이유

벼 MVP 1차 파일럿 규모에서 자재 품목의 다양성과 변경 빈도가 높아, 상세코드 마스터를 사전에 전수 등록·유지보수하는 비용이 얻는 이득보다 크다고 판단한다. 자유텍스트 등록은 현장 입력 부담을 줄인다.

### 영향

- `material_detail`(ADR-0005)의 자재명 필드는 자유텍스트로 설계한다.
- 자재별 비용 집계·비교 분석은 상세코드가 아닌 대분류(자재유형, ADR-0027) 단위로 수행한다.
- 향후 자재 소비 패턴이 안정화되면 상세코드 마스터 도입을 POST-MVP 과제로 재검토한다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [ ] PRD FR-MATERIAL-06 태그·출처 갱신
- [ ] PRD 6.1절에서 FR-MATERIAL-06 제외

### 검증 방법

동일 자재를 여러 작업일지에서 서로 다른 표기(예: "제초매트"/"잡초매트")로 입력한 사례에서, 비용 집계가 대분류(자재유형) 단위로는 정확히 합산되는지, 상세명 표기 차이가 집계 오류를 일으키지 않는지 확인한다.

## ADR-0024. 인력 마스터 미운영, 작업일지 매건 직접입력 원칙

- **상태**: Accepted
- **결정일**: 2026-09-17
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/prd/영농경영플랫폼_요구사항정의서_v1.1.docx`(FR-LABOR-04)
- **관련 ADR**: ADR-0005, ADR-0012(비용 계산 및 배분 모델)

### 문맥

PRD v1.1의 FR-LABOR-04에 "매번 작업일지에 입력"이라는 결정이 "결정완료" 태그로 직접 기입되어 있었으나 결정 로그에는 없었다.

### 결정

작업자 인력 정보(성명·표준 일당 등)를 관리하는 별도의 인력 마스터는 MVP 범위에서 운영하지 않는다. 인력 투입 기록(`labor_usage`, ADR-0005/0012)은 작업일지 등록 시점마다 노동유형·작업시간·단가를 직접 입력하는 방식으로 한다.

### 결정 이유

1차 파일럿 규모(BMD-0010, 1~3개 농가)에서 고정 인력 명부를 별도로 유지·관리하는 것보다, 작업일지 입력 시점에 직접 기록하는 것이 현장 입력 부담과 개발 범위를 동시에 줄인다.

### 영향

- `labor_usage`(ADR-0005/0012)는 작업자 마스터를 참조(FK)하지 않고, 노동유형·작업시간·단가 등을 매 레코드에 직접 저장하는 구조로 설계한다.
- 인력 규모가 커지거나 고용 인력 비중이 높아지면 인력 마스터 도입을 POST-MVP 과제로 재검토한다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [ ] PRD FR-LABOR-04 태그·출처 갱신
- [ ] PRD 6.1절에서 FR-LABOR-04 제외

### 검증 방법

동일 인력이 여러 작업일지에 반복 투입되는 사례에서, 표준 일당 변경 시 과거 기록이 영향받지 않고 매 건 독립적으로 유지되는지 확인한다.

## ADR-0025. 장비 정비이력 관리 범위 제외

- **상태**: Accepted
- **결정일**: 2026-09-17
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/prd/영농경영플랫폼_요구사항정의서_v1.1.docx`(FR-EQUIP-04)
- **관련 ADR**: 없음

### 문맥

PRD v1.1의 FR-EQUIP-04에 "장비 정비이력 요건 불필요"라는 결정이 "결정완료" 태그로 직접 기입되어 있었으나 결정 로그에는 없었다.

### 결정

장비의 정비·수리 이력을 관리하는 기능은 이 플랫폼의 범위에 포함하지 않는다(MVP·POST-MVP 모두 제외). 장비 사용 기록(`equipment_usage`, ADR-0005/0012)은 사용시간·작업면적·비용만 관리한다.

### 결정 이유

정비이력 관리는 농기계 자산관리 업무이며, 이 플랫폼의 목적(crop_cycle 단위 비용·손익 분석)과 직접 관련이 없다. 범위를 벗어난 기능으로 명확히 제외해 향후 요구사항 논의에서 반복 검토되지 않도록 한다.

### 영향

- `equipment_usage`는 정비이력 관련 필드·테이블을 설계 단계에서 포함하지 않는다.
- 향후 장비 자산관리가 별도 사업 범위로 채택되면 새로운 ADR로 재검토한다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [ ] PRD FR-EQUIP-04 태그·출처 갱신, 우선순위를 "범위 제외"로 명확화
- [ ] PRD 6.1절에서 FR-EQUIP-04 제외

### 검증 방법

요구사항 목록에 장비 정비이력 관련 화면·API가 설계 단계 이후에도 등장하지 않는지 확인한다.

## ADR-0026. 장비 대분류 분류 기준(작물특화/공통) 확정

- **상태**: Accepted
- **결정일**: 2026-09-17
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/prd/영농경영플랫폼_요구사항정의서_v1.1.docx`(FR-EQUIP-06), `docs/analysis/영농경영플랫폼_기준정보_데이터정의서_v0.2.docx`(RDD-002, `equipment_type_master`)
- **관련 ADR**: 없음

### 문맥

RDD v0.2(RDD-002)는 장비 대분류(`equipment_type_master`)·상세코드(`equipment_master`)가 완전 신규 정의 대상이라고 지적했다. PRD v1.1의 FR-EQUIP-06에는 "작물에 특화된 장비와 공통 영역의 장비를 분류하여 관리하도록 함"이라는 분류 기준이 "결정완료" 태그로 직접 기입되어 있었으나 결정 로그에는 없었고, 실제 대분류 코드값 목록(트랙터/이앙기/콤바인/건조기/드론 등)은 여전히 확정되지 않았다.

### 결정

장비 대분류(`equipment_type_master`)는 "작물특화 장비"(예: 벼 이앙기·콤바인·건조기)와 "공통 장비"(예: 트랙터·드론·관리기 등 여러 작물에 공용으로 쓰이는 장비) 두 축으로 우선 구분하는 것을 분류 원칙으로 확정한다. 실제 대분류 코드값 전체 목록과 상세코드 채번규칙은 이 원칙 위에서 후속 확정한다(6.1절 [결정필요] 유지).

### 결정 이유

벼 외 4개 작물(BMD-0011) 확장을 고려할 때, 장비를 작물특화/공통으로 먼저 나누면 확장 작물마다 공통 장비 목록을 반복 정의하지 않고 재사용할 수 있다. 이는 RDD v0.2가 다른 기준정보(작업유형 등)에 이미 적용한 확장성 원칙과 일치한다.

### 영향

- `equipment_type_master`는 `scope_type`(CROP_SPECIFIC/COMMON) 성격의 구분을 대분류 설계에 반영한다.
- 대분류 코드값 전체 목록(트랙터/이앙기/콤바인/건조기/드론 등 확정)과 상세코드 채번규칙은 여전히 [결정필요]로 남으며, 이는 FR-EQUIP-06의 요구사항 문장 자체로 PRD에 유지한다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [ ] PRD FR-EQUIP-06 태그를 "출처"로, 관련 근거에 ADR-0026 추가(단, 코드값 목록 확정 전까지 [결정필요] 유지)
- [ ] 기준정보_데이터정의서_v0.2 RDD-002의 [결정필요] 항목에 분류 원칙 확정 사실 반영

### 검증 방법

두 번째 확장 작물(양파 등) 착수 시, 공통 장비 대분류가 재정의 없이 재사용되고 작물특화 장비만 신규 추가되는지 확인한다.

## ADR-0027. 자재 대분류·상세정보 코드화 범위 정합화 (FR-MATERIAL-05/06 모순 해소)

- **상태**: Accepted
- **결정일**: 2026-09-17
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/prd/영농경영플랫폼_요구사항정의서_v1.1.docx`(FR-MATERIAL-05, FR-MATERIAL-06), `docs/analysis/영농경영플랫폼_기준정보_데이터정의서_v0.2.docx`(RDD-002)
- **관련 ADR**: ADR-0023(자재 상세정보 자유텍스트 등록 원칙)

### 문맥

2026-09-17 문서 충돌 감사에서, PRD v1.1 §2.6 DOM-06의 두 요구사항이 서로 모순되는 것을 확인했다.

- FR-MATERIAL-05: "자재를 대분류(자재유형: 종자/비료/농약/기타)와 **상세코드**(개별 자재)로 구분하여 관리" (MVP, 출처)
- FR-MATERIAL-06: "자재 상세코드는 코드 기반이 아닌 **TEXT형태**로만 등록" (POST-MVP, 결정완료)

동일한 "자재 상세" 데이터에 대해, 한쪽은 구조화된 코드 마스터를 전제하고 다른 쪽은 코드화하지 않는 자유텍스트를 전제하여 양립할 수 없었다.

### 결정

두 요구사항의 대상 레벨을 분리하여 정합화한다.

- **대분류(자재유형)**: `material_type_master`(SEED/FERTILIZER/PESTICIDE/OTHER)는 MVP부터 코드로 관리한다(ADR-0005의 `input_usage.material_type`과 일치).
- **상세(개별 자재명)**: ADR-0023에 따라 자유텍스트로 관리하며, 별도의 상세코드 마스터(`material_master`)는 MVP 범위에서 운영하지 않는다.

FR-MATERIAL-05는 "대분류(자재유형)는 코드로, 상세 자재명은 자유텍스트로 구분하여 관리"하는 것으로 문구를 정정한다. FR-MATERIAL-06의 "채번규칙과 초기 Seed 목록 확정"은 POST-MVP에서 상세코드 마스터 도입이 실제로 결정될 경우에만 유효한 과제로 유지한다.

### 결정 이유

대분류 수준의 코드화는 비용 집계·작물 확장(ADR-0017)에 필수적이므로 포기할 수 없고, 상세 수준의 코드화는 ADR-0023의 이유(현장 입력 부담, 품목 다양성)로 MVP에서 보류한다. 두 레벨을 분리해서 보면 애초에 모순이 아니라 "어느 레벨까지 코드화하는가"의 범위 확정 문제였다.

### 영향

- PRD FR-MATERIAL-05의 요구사항 문구를 "대분류(자재유형, 코드)로 구분 관리하고, 상세 자재명은 자유텍스트로 기록"으로 수정해야 한다.
- FR-MATERIAL-06은 POST-MVP 상세코드 마스터 도입 여부에 대한 [결정필요] 과제로 재분류한다.
- 이 정합화는 DOM-01의 "모든 기준정보는 대분류/상세 분리형으로 관리"라는 일반 원칙(FR-MASTER-06, RDD v0.2)에 대한 **자재 영역 한정 예외**임을 명시한다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [ ] PRD FR-MATERIAL-05 문구 수정, FR-MATERIAL-06 태그·우선순위 재정리
- [ ] 기준정보_데이터정의서_v0.2에 "자재 영역은 상세코드 마스터 미운영(ADR-0027)" 각주 추가

### 검증 방법

FR-MATERIAL-05·06을 함께 읽었을 때 동일한 자재 데이터 모델을 전제하는지(모순 없음) 재검토하고, 설계 단계에서 `material_detail`이 자유텍스트 자재명 컬럼과 코드화된 `material_type` 컬럼을 함께 갖는지 확인한다.

## ADR-0028. 벼 생육단계 코드 10개 확정 (유수형성기 추가, 정산기 제외)

- **상태**: Accepted
- **결정일**: 2026-09-17
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/analysis/draft_data/00.Wiki관련자료/벼 Wiki 상세판.docx`(§4.1 생육단계 코드 후보, §15 TSV Seed), `docs/prd/영농경영플랫폼_요구사항정의서_v1.3.docx`(FR-MASTER-08)
- **관련 ADR**: ADR-0010(crop_cycle 상태전이 모델)

### 문맥

`벼 Wiki 상세판` 내부에서 생육단계 코드 목록이 두 곳에서 서로 다르게 존재했다. §4.1(본문 서술)은 11개(작형계획기~정산기)를 제시하지만, §15(실제 Seed 데이터용 TSV)에는 9개만 있고 유수형성기(RICE-STAGE-PANICLE)와 정산기(RICE-STAGE-SETTLE) 2개가 빠져 있었다. 현장 중심 관점에서 두 항목을 개별 검토했다.

### 결정

벼 생육단계 코드를 다음 10개로 확정한다.

```text
RICE-STAGE-PLAN(작형계획기) → RICE-STAGE-SEED(종자·육묘기) → RICE-STAGE-FIELD(본답준비기)
→ RICE-STAGE-TRANSPLANT(이앙기) → RICE-STAGE-ROOTING(활착기) → RICE-STAGE-TILLERING(분얼기)
→ RICE-STAGE-PANICLE(유수형성기) → RICE-STAGE-HEADING(출수기) → RICE-STAGE-RIPENING(등숙기)
→ RICE-STAGE-HARVEST(수확기)
```

- §15 TSV에서 빠졌던 RICE-STAGE-PANICLE(유수형성기)을 분얼기와 출수기 사이에 정식 추가한다. 기존 작업코드 RICE-FERT-001(이삭거름 검토/시용)이 이미 "유수형성기 양분 관리"로 서술되어 있어, 이 단계가 없으면 이삭거름 시비 시점을 생육단계 기준으로 계획·조사할 수 없었다.
- §4.1에 있던 RICE-STAGE-SETTLE(정산기)은 생육단계 코드에서 제외한다. 정산기는 식물의 생물학적 생육단계가 아니라 업무 진행상태이며, 이미 ADR-0010이 `crop_cycle.status`의 `SETTLED` 값으로 동일 개념을 확정해 두었다. 생육단계와 작형 상태에 같은 개념을 중복 관리하지 않는다.

### 결정 이유

생육단계 코드는 생육조사(DOM-10)·작업계획(DOM-04)이 실제 작물의 생리적 단계에 맞춰 동작하도록 하는 기준정보다. 유수형성기 누락은 벼 재배에서 수량·도복에 직접 영향을 주는 이삭거름 시비 시점을 추적할 수 없게 하는 현장 공백이었다. 반대로 정산기는 애초에 "생육"의 정의에 해당하지 않으며, 이미 결정된 crop_cycle 상태 모델과 중복되므로 포함할 이유가 없다.

### 영향

- 기준정보 Seed 데이터(GROWTH_STAGE_CODE)는 이 10개를 기준으로 작성한다.
- §4.2(생육단계별 영농 작업 표)의 유수형성기 행과 RICE-FERT-001 작업코드가 정식으로 연결된다.
- crop_cycle의 "정산 완료" 여부는 생육단계가 아니라 ADR-0010의 status 값으로만 판단한다.
- 작물 확장(ADR-0017) 시 다른 작물의 생육단계 코드도 "생물학적 단계만 포함, 업무상태는 crop_cycle.status로 별도 관리"하는 동일 원칙을 따른다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [ ] PRD FR-MASTER-08 태그·내용 갱신(결정필요 → 출처)
- [ ] 벼 Wiki 상세판 §15 TSV Seed 보완(유수형성기 추가, 정산기 삭제)
- [ ] growth_stage 관련 기준정보 Seed SQL 작성 시 10개 기준 적용(설계 단계)

### 검증 방법

이삭거름 작업계획을 유수형성기 기준으로 등록·조회할 수 있는지, crop_cycle 목록·대시보드에서 "정산 완료" 상태가 생육단계가 아닌 crop_cycle.status로 정확히 표시되는지 확인한다.

## ADR-0029. 벼 비용항목 코드 14개 확정

- **상태**: Accepted
- **결정일**: 2026-09-17
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/analysis/draft_data/00.Wiki관련자료/벼 Wiki 상세판.docx`(§7.1 비용항목 코드 후보, §15 TSV Seed), `docs/prd/영농경영플랫폼_요구사항정의서_v1.3.docx`(FR-MASTER-08)
- **관련 ADR**: ADR-0014(저장·판매·정산 세부 사건 확장 모델), ADR-0012(비용 계산 및 배분 모델)

### 문맥

`벼 Wiki 상세판` 내부에서 비용항목 코드 목록도 두 곳이 달랐다. §7.1(본문)은 14개를 제시하지만 §15(TSV Seed)에는 10개만 있어, 품질검사비(QUALITY_TEST_COST)·포장비(PACKING_COST)·운송비(TRANSPORT_COST)·기타비용(OTHER_COST) 4개가 빠져 있었다.

### 결정

벼 비용항목 코드를 §7.1 기준 14개로 확정한다.

```text
SEED_COST(종자비), SEEDLING_COST(육묘비), FERTILIZER_COST(비료비), PESTICIDE_COST(농약비),
LABOR_COST(인건비), EQUIPMENT_COST(장비비), WATER_COST(관수비), HARVEST_COST(수확비),
DRYING_COST(건조비), STORAGE_COST(저장비), QUALITY_TEST_COST(품질검사비), PACKING_COST(포장비),
TRANSPORT_COST(운송비), OTHER_COST(기타비용)
```

TSV에서 빠졌던 4개(품질검사비·포장비·운송비·기타비용)를 정식 추가한다.

### 결정 이유

4개 항목 모두 벼 재배 현장에서 실제로, 그것도 자주 발생하는 비용이다. 특히 운송비는 ADR-0014가 이미 `settlement_log.transport_cost_amount`로 정산 단계의 차감 항목을 확정해 두었으므로, 작형 단위 생산비를 집계하는 cost_item 마스터에도 대응 코드가 있어야 두 모델이 정합적이다. 기타비용 항목이 없으면 분류되지 않는 잡비가 다른 항목에 잘못 합산되어 kg당 생산비·손익분석(GOAL-03, GOAL-08)의 정확도가 떨어진다.

### 영향

- 기준정보 Seed 데이터(COST_ITEM_CODE)는 이 14개를 기준으로 작성한다.
- cost_log(ADR-0012)의 비용 집계는 14개 항목을 모두 대상으로 한다.
- **후속 확인 필요**: cost_log의 TRANSPORT_COST(작형 단위 생산비 관점)와 settlement_log.transport_cost_amount(개별 판매건 정산 차감 관점)가 같은 운송비를 이중 집계하지 않도록, 설계 단계에서 두 값의 관계(동일 운송비를 한 번만 계상하는 규칙)를 별도로 정의해야 한다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [ ] PRD FR-MASTER-08 태그·내용 갱신(결정필요 → 출처)
- [ ] 벼 Wiki 상세판 §15 TSV Seed 보완(품질검사비·포장비·운송비·기타비용 추가)
- [ ] 비용항목 Seed SQL 작성 시 14개 기준 적용, cost_log ↔ settlement_log 운송비 이중계상 방지 규칙 수립(설계 단계)

### 검증 방법

품질검사비·포장비·운송비·기타비용이 실제 발생한 작형 손익분석 사례에서 각각 올바른 항목으로 집계되는지, 동일 운송비가 cost_log와 settlement_log에 중복 계상되지 않는지 확인한다.

## ADR-0030. 영농경영계정(Farm Business Account) 및 사용자·조직 모델 확정

- **상태**: Accepted
- **결정일**: 2026-09-18
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_사용자 접근 범위 관리 방안.docx`(2026-09-18 갱신판), `docs/prd/영농경영플랫폼_요구사항정의서_v1.4.docx`(FR-AUTH-06)
- **관련 ADR**: ADR-0006(farm/field 정의 확장), ADR-0007(사용자·RBAC 분리 확장)

### 문맥

ADR-0006은 `farm`을 "소유·권한·경영 범위를 나타내는 조직 또는 관리 단위"로 정의했지만, 실제 영농경영주체 유형(개인/개인사업자/법인/공동영농)별 자격 검증 기준과 사용자-농장 간 다대다 소속 구조는 정의하지 않았다. ADR-0007도 귀농·창농 준비자와 농업법인·공동영농 조직의 접근정책을 "후속 검토 대상"으로 남겨두었다(FR-AUTH-06). 사용자가 제공한 검토문서가 이를 구체화했다.

### 결정

- 영농경영플랫폼의 이용자는 귀농·창농 준비자, 개인 농업인, 개인사업자 농업인, 농업법인, 공동영농조직과 해당 영농경영주체로부터 권한을 부여받은 사용자로 한다.
- 영농경영주체 유형은 `INDIVIDUAL_FARMER`(개인 농업인), `SOLE_FARM_BUSINESS`(개인사업자 농업인), `AGRI_CORPORATION`(농업법인), `JOINT_FARM_ORG`(공동영농조직), `FARM_STARTUP_PREP`(귀농·창농 준비자)로 구분한다. `FARM_STARTUP_PREP`은 정식 영농경영계정이 아니라 준비계정으로 별도 관리한다(ADR-0032).
- 공동영농조직(`JOINT_FARM_ORG`)은 법인격 보유 조직(`LEGAL_ENTITY`, 법인등록번호로 검증)과 비법인 조직(`NON_LEGAL_ENTITY`, 대표자+구성원+조직승인 방식으로 검증)으로 구분한다.
- 기존 ADR-0006의 `farm`을 "영농경영계정(farm_business)" 개념으로 구체화한다. 새 엔티티를 병렬로 두지 않고 `farm` 엔티티 자체를 이 모델로 확장한다.
- `farm_business_id`는 플랫폼이 독자 발급하는 비식별 내부키로 생성한다. 농업경영체 등록번호·사업자등록번호·법인등록번호·주민등록정보 등 외부 식별정보는 자격 검증·중복검증 전용으로만 사용하며 내부 ID 생성키로 사용하지 않는다.
- `farm_business_id`는 필지·작형·작업·투입·비용·생육·수확·저장·판매·정산·손익 등 모든 영농 데이터의 접근 경계(Tenant 경계)로 사용한다.
- 사용자와 영농경영계정의 관계는 N:M으로 관리한다(하나의 사용자가 여러 영농경영계정에, 각기 다른 역할로 소속될 수 있음).
- 신규 사용자는 영농경영계정 대표자(`FARM_OWNER`) 또는 관리자의 초대를 받아 소속(membership)을 생성하는 것을 기본으로 한다.

### 결정 이유

주민등록번호 등 외부 식별정보를 내부 ID로 사용하면 개인정보보호법 제24조의2 위반 소지가 있다. 농업경영체 등록제도(국립농산물품질관리원)가 이미 농업인·농업법인을 별도 등록번호로 관리하고 있으므로, 이를 자격검증 전용으로 활용하고 내부 ID는 독립적으로 발급하는 것이 법적·구조적으로 안전하다. N:M 소속 구조가 있어야 농업법인 임직원, 공동영농 조직원, 여러 농가를 담당하는 컨설턴트의 다중 소속을 정확히 표현할 수 있다.

### 영향

- DOM-02(농장·필지 관리)의 `farm` 엔티티는 설계 단계에서 이 모델(유형·검증상태·법인격 구분)로 확장되어야 한다.
- DOM-19(인증·권한)의 사용자-역할 배정은 "사용자-영농경영계정-역할" 3자 관계로 재정의된다.
- 현재 `database/ddl/001_create_tables.sql`의 `farm`/`user_role` 테이블은 이 결정을 반영하지 못한 구버전 구조이며, 설계 단계에서 재작업이 필요하다.
- 비법인 공동영농조직의 구체적 가입·검증 기준은 별도 확정이 필요하다(PRD FR-AUTH-17, [결정필요]).

### 관련 소스 갱신

- [x] 기술 결정 로그
- [ ] PRD FR-AUTH 계열 갱신(FR-AUTH-06 및 신규 FR-AUTH-07~11)
- [ ] ADR-0006 본문에 본 ADR로의 상호참조 추가
- [ ] database/ddl `farm`/`user_role` 재설계(설계 단계)

### 검증 방법

개인 농업인, 임직원이 여러 명인 농업법인, 비법인 공동영농조직, 여러 농장에 소속된 컨설턴트 사례에서 각 사용자의 소속·역할이 정확히 분리되어 관리되는지, 외부 식별정보가 내부 ID 생성에 관여하지 않는지 확인한다.

## ADR-0031. Permission 기반 권한 모델 및 Approval Policy 확정

- **상태**: Accepted
- **결정일**: 2026-09-18
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_사용자 접근 범위 관리 방안.docx`(2026-09-18 갱신판)
- **관련 ADR**: ADR-0019(화면별 권한 상세 모델 확장), ADR-0020(인증·보안 확장), ADR-0030

### 문맥

ADR-0019는 권한을 "역할+농장범위+데이터민감도+승인책임"의 조합으로 판단한다고 정했지만, 구체적 산정 공식과 동일 사용자가 여러 역할을 겸직할 때 승인 절차를 어떻게 분리할지는 정의하지 않았다.

### 결정

- 권한 체계는 `Role → Permission → Menu/Screen/Button/API/Data Scope` 계층을 따른다. Permission은 기능 단위로 정의한다(예: `SALES_CONFIRM`, `SETTLEMENT_CONFIRM`, `CROP_CYCLE_READ`, `CROP_CYCLE_CREATE`, `WORK_LOG_CREATE`, `COST_READ`, `PROFIT_READ`, `USER_ROLE_MANAGE`).
- 사용자의 최종 접근권한(Effective Permission)은 "사용자 역할 권한 ∩ 영농경영계정 범위 ∩ 데이터 범위 ∩ 업무 상태별 제한"의 교집합으로 산정한다. 역할의 단순 합집합으로 산정하지 않는다.
- 판매확정, 정산확정, 회계확정, 손익확정, 월마감, 시즌마감 등 중요 승인행위는 일반 RBAC 권한과 별도의 Approval Policy를 적용한다. 동일 사용자가 관련된 여러 역할(예: `SALES_MANAGER`+`ACCOUNT_MANAGER`)을 겸직하더라도, 판매입력→판매확정→정산확정의 전 단계를 혼자 승인하지 못하도록 Approval Policy로 통제할 수 있어야 한다.
- 인증(Authentication, "누구인가"), 자격 검증(Eligibility Verification, "이 영농경영계정을 대표·참여할 자격이 있는가"), 인가(Authorization, "무엇을 할 수 있는가")를 서로 다른 절차로 분리한다. 로그인 성공이 특정 영농경영계정의 데이터 접근권한을 의미하지 않는다.
- 민감한 외부 식별정보(주민등록정보, 사업자등록번호, 법인등록번호 등)는 일반 사용자 화면·로그 출력·API 응답에서 기본 제외하고, 노출이 필요한 경우 마스킹 표시하며, 관리자 조회에도 조회 이력을 남긴다.

### 결정 이유

ADR-0019의 "역할+범위" 원칙을 실제 계산 가능한 공식으로 명확히 해야, 대표가 동시에 관리자·판매담당인 것처럼 여러 역할을 겸직하는 실제 농가 상황에서도 정확한 권한을 산정할 수 있다. 인증-자격검증-인가 분리는 로그인만으로 임의 영농경영계정의 데이터에 접근하는 것을 구조적으로 차단한다.

### 영향

- Permission 코드 전체 목록과 화면·API 매핑은 설계 단계 과제로 남는다(PRD FR-AUTH-16, [결정필요]).
- Approval Policy의 구체적 임계값(예: 고액 판매 승인 기준)은 사업책임자 확정이 필요하다(PRD FR-AUTH-19, [결정필요]).
- Data Scope 값 체계와 역할별 매핑표(ALL_FARM/ASSIGNED_FIELDS 등)도 별도 확정이 필요하다(PRD FR-AUTH-18, [결정필요]).

### 관련 소스 갱신

- [x] 기술 결정 로그
- [ ] PRD FR-AUTH 계열 갱신(신규 FR-AUTH-12~14, FR-AUTH-16, FR-AUTH-18, FR-AUTH-19)
- [ ] Permission 코드 레지스트리 작성(설계 단계)

### 검증 방법

`SALES_MANAGER`+`ACCOUNT_MANAGER`를 겸직한 사용자가 자신이 등록한 판매 건을 혼자 판매확정과 정산확정까지 처리하지 못하고 Approval Policy에 의해 제지되는지, 로그인 직후 별도 자격검증 없이 임의 영농경영계정 데이터에 접근할 수 없는지 확인한다.

## ADR-0032. 귀농·창농 준비자(FARM_STARTUP_PREP) 계정 모델 확정

- **상태**: Accepted
- **결정일**: 2026-09-18
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_사용자 접근 범위 관리 방안.docx`(2026-09-18 갱신판), `docs/prd/영농경영플랫폼_요구사항정의서_v1.4.docx`(FR-AUTH-06)
- **관련 ADR**: ADR-0007(사용자·RBAC 분리), ADR-0030(영농경영계정 모델)

### 문맥

ADR-0007은 귀농·창농 준비자를 "현재 기본 RBAC 역할에 직접 포함하지 않으며, 실제 계획·시뮬레이션 기능 사용 여부에 따라 제한 사용자 또는 별도 역할을 후속 검토한다"고 남겨두었다(PRD FR-AUTH-06, [결정필요]).

### 결정

- 귀농·창농 준비자는 정식 RBAC Role이 아니라 계정 유형(`FARM_STARTUP_PREP`) + Permission Profile로 관리한다.
- 허용 기능: Wiki·작물정보 조회, 작물별 재배계획, 가상/계획 필지, 예상비용 계산, 예상수익 시뮬레이션, 작형 시뮬레이션, 귀농사업계획.
- 제한 기능: 실제 농업경영체 데이터 등록(제한적 허용), 실제 판매·정산, 회계확정, 공동영농 조직관리는 정식 영농경영계정 전환 전까지 금지한다.
- 전환 절차: 회원가입 → 본인인증 → `FARM_STARTUP_PREP` 계정 생성 → 교육·계획·시뮬레이션 이용 → 농업경영체 등록 확인 → 정식 영농경영계정 전환(ADR-0030의 유형 중 하나로 전환, `FARM_OWNER` 역할 부여).

### 결정 이유

귀농 준비자는 아직 농업경영체 등록번호가 없어 ADR-0030의 정식 자격검증을 통과할 수 없다. 그렇다고 이 사용자군을 배제하면 Who 문서가 정의한 8개 업무 사용자 중 하나를 지원하지 못하게 된다. 제한된 준비계정으로 우선 유입시키고 정식 등록 후 전환하는 구조가 실제 귀농 준비 과정(계획→준비→등록)과도 일치한다.

### 영향

- PRD FR-AUTH-06을 이 결정으로 해소한다(결정필요 → 출처).
- 전환 시 시뮬레이션 단계에서 입력한 계획 데이터(가상 필지·예상비용 등)를 정식 계정 전환 후 재사용할지 여부는 설계 단계 과제로 남는다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [ ] PRD FR-AUTH-06 태그·내용 갱신, 신규 FR-AUTH-15 추가

### 검증 방법

귀농 준비자 계정으로 시뮬레이션을 진행하다가 농업경영체 등록 후 정식 계정으로 전환하는 흐름에서, 전환 전에는 판매·정산 기능이 실제로 차단되고 전환 후에는 정상 이용되는지 확인한다.

## ADR-0033. 작물·비용항목·단위 대분류 코드 확정

- **상태**: Accepted
- **결정일**: 2026-09-18
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_결정필요요구사항_검토및추천안_v1.1.docx`(①), `docs/prd/영농경영플랫폼_요구사항정의서_v1.5.docx`(FR-MASTER-07)
- **관련 ADR**: ADR-0006(관련), ADR-0029(비용 상세코드 관련)

### 문맥

RDD v0.2(기준정보_데이터정의서)가 대분류/상세 분리형 구조(ADR 결정 완료)를 채택했지만, 작물·비용항목·단위 대분류의 실제 값 목록은 [결정필요]로 남아있었다.

### 결정

- `CROP_CATEGORY_CODE`(작물 대분류): `GRAIN`(식량작물) / `VEGETABLE`(채소류) / `TUBER`(서류) 3종
- `COST_CATEGORY_CODE`(비용항목 대분류): `MATERIAL`(자재비) / `LABOR`(인건비) / `EQUIPMENT`(장비비) / `POST_HARVEST`(수확후관리비) / `LOGISTICS`(유통비) / `ETC`(기타비용) 6종
- `UNIT_TYPE_CODE`(단위 대분류): `WEIGHT`(중량) / `PACKAGING`(포장) / `AREA`(면적) / `LENGTH`(길이) / `RATE`(비율) / `TIME`(시간) / `AMOUNT`(금액, 신규) 7종
- 코드 표기는 RDD v0.2 표3-1/3-2 구조(문자열 `major_code`/`major_code_name` + 단순 정수 `sort_order`)를 따르며, 숫자만으로 된 코드는 사용하지 않는다.

### 결정 이유

벼+확장 4작물 규모에서는 대분류를 세분화할 실익이 적어 최소 구성으로 확정했다. 비용항목 대분류는 이미 확정된 14개 상세코드(ADR-0029)를 자연스럽게 묶는 수준으로 정했다. 금액 단위(`AMOUNT`)는 비용·매출 계산에 필수인데 기존 TSV 9종에 빠져 있어 추가했다.

### 영향

- `crop_master`, `cost_item_master`, `unit_master` 상세코드는 이 대분류를 FK로 참조한다.
- 기준정보 Seed 데이터 작성 시 이 목록을 기준으로 한다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [ ] PRD FR-MASTER-07 태그·내용 갱신(결정필요 → 출처)

### 검증 방법

각 상세코드(예: 비용항목 14종)가 정확히 하나의 대분류에 매핑되는지, 집계 화면에서 대분류 단위 합산이 정확한지 확인한다.

## ADR-0034. 확장 4개 작물 상세코드 확정

- **상태**: Accepted
- **결정일**: 2026-09-18
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_결정필요요구사항_검토및추천안_v1.1.docx`(②), `docs/prd/영농경영플랫폼_요구사항정의서_v1.5.docx`(FR-MASTER-09)
- **관련 ADR**: BMD-0011(관련), ADR-0033

### 문맥

BMD-0011이 5개 작물 코드를 초기 등록하기로 결정했으나 실제 코드값은 없었다.

### 결정

`crop_master` 상세코드를 `RICE`(벼, 대분류 GRAIN, 기확정) / `ONION`(양파, VEGETABLE) / `GARLIC`(마늘, VEGETABLE) / `SWEETPOTATO`(고구마, TUBER) / `PEPPER`(고추, VEGETABLE) 5종으로 확정한다.

### 결정 이유

PRD 여러 곳(FR-CYCLE-01 답변 등)에서 이미 동일 코드가 반복 언급되어 왔으므로 문서 일관성을 위해 그대로 채택한다.

### 영향

- `crop_master` Seed 데이터는 이 5종으로 작성한다. 벼 외 4종은 화면·업무 상세를 BMD-0011대로 벼 MVP 검증 후 순차 확장한다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [ ] PRD FR-MASTER-09 태그·내용 갱신(결정필요 → 출처)

### 검증 방법

5개 작물 코드가 crop_category_master(ADR-0033)의 대분류와 정확히 연결되는지 확인한다.

## ADR-0035. 자재 상세코드 마스터 도입 시점 유예 원칙

- **상태**: Accepted
- **결정일**: 2026-09-18
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_결정필요요구사항_검토및추천안_v1.1.docx`(③), `docs/prd/영농경영플랫폼_요구사항정의서_v1.5.docx`(FR-MATERIAL-06)
- **관련 ADR**: ADR-0023(확장), ADR-0027(관련)

### 문맥

ADR-0023/0027로 MVP 단계 자재 상세는 자유텍스트로 확정됐으나, POST-MVP 상세코드 마스터 도입 여부·시점은 미정이었다.

### 결정

지금 상세코드 값을 확정하지 않는다. 대신 "파일럿 운영 3개월 후 자재명 자유텍스트 입력 데이터를 집계하여, 입력 빈도 상위 품목부터 상세코드로 승격 검토한다"를 재검토 조건으로 확정한다.

### 결정 이유

실제 입력 패턴을 모른 채 상세코드 목록을 미리 추측하는 것은 비현실적이다. 재검토 시점과 기준(빈도 기반)을 정해두면 이후 판단이 자의적이지 않게 된다.

### 영향

- `material_master`(RDD v0.2 제안) 도입은 파일럿 데이터 축적 이후로 이연된다.
- 설계 단계에서는 자재 상세를 자유텍스트 컬럼으로만 설계한다(ADR-0023 유지).

### 관련 소스 갱신

- [x] 기술 결정 로그
- [ ] PRD FR-MATERIAL-06 태그·내용 갱신(결정필요 유지하되 재검토 조건 명시)

### 검증 방법

파일럿 3개월 시점에 자재명 입력 데이터 빈도 집계 리포트를 실제로 산출할 수 있는지 확인한다.

## ADR-0036. 장비 대분류·상세코드 확정

- **상태**: Accepted
- **결정일**: 2026-09-18
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_결정필요요구사항_검토및추천안_v1.1.docx`(④), `docs/prd/영농경영플랫폼_요구사항정의서_v1.5.docx`(FR-EQUIP-06)
- **관련 ADR**: ADR-0026(확장)

### 결정

- `EQUIPMENT_TYPE_CODE`(대분류): `COMMON`(공통장비) / `RICE_SPECIFIC`(벼특화장비)
- `EQUIPMENT_CODE`(상세): `TRACTOR`(트랙터)/`DRONE`(드론)/`CULTIVATOR`(관리기)/`TRUCK`(운반차량) — `COMMON` 소속; `TRANSPLANTER`(이앙기)/`COMBINE`(콤바인)/`DRYER`(건조기) — `RICE_SPECIFIC` 소속. 총 7종.

### 결정 이유

벼상세판의 `EQUIPMENT_COST`("트랙터, 이앙기, 콤바인, 드론") 및 `DRYING_COST`("건조기") 서술에서 이미 후보가 도출되어 있어 별도 조사 없이 채택 가능하다.

### 영향

- 확장 작물 도입 시 해당 작물특화 장비만 `EQUIPMENT_CODE`에 추가하고 `COMMON` 목록은 재사용한다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [ ] PRD FR-EQUIP-06 태그·내용 갱신(결정필요 → 출처)

### 검증 방법

장비 사용 기록 등록 시 대분류·상세코드가 올바르게 선택되고 비용 집계가 정확한지 확인한다.

## ADR-0037. 보조금 유형 코드 확정 및 처리 범위 확정

- **상태**: Accepted
- **결정일**: 2026-09-18
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_결정필요요구사항_검토및추천안_v1.1.docx`(⑤), `docs/prd/영농경영플랫폼_요구사항정의서_v1.5.docx`(FR-COST-07)
- **관련 ADR**: ADR-0012(확장)

### 결정

`SUBSIDY_TYPE_CODE`를 `OPERATING_OFFSET`(운영비보전형) / `INCOME_OFFSET`(소득보전형) / `ASSET_INVESTMENT`(자산성투자지원) 3종으로 확정한다. 보조금 "명칭"은 자유텍스트 입력으로 열어두고, 등록 시 이 3유형 중 하나를 필수 선택하도록 한다. 전체 보조금 프로그램명 목록은 별도로 관리하지 않는다.

### 결정 이유

정부·지자체 보조사업은 매년·지역별로 바뀌어 프로그램명을 전수 나열하면 유지보수 부담만 커진다. 손익분석에 실제로 필요한 것은 "이 보조금이 비용차감/기타수익/투자보조 중 무엇으로 반영되는가"이므로 유형 분류만 강제하는 것으로 충분하다.

### 영향

- 보조금 등록 화면은 명칭(자유텍스트)+유형(3종 선택) 구조로 설계한다.
- 손익분석은 유형별로 비용차감/기타수익/손익계산 제외 처리를 다르게 적용한다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [ ] PRD FR-COST-07 태그·내용 갱신(결정필요 → 출처)

### 검증 방법

3개 유형의 보조금이 각각 손익분석에 올바르게(차감/수익계상/계산제외) 반영되는지 확인한다.

## ADR-0038. 재해 대분류·상세코드 확정

- **상태**: Accepted
- **결정일**: 2026-09-18
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_결정필요요구사항_검토및추천안_v1.1.docx`(⑥), `docs/prd/영농경영플랫폼_요구사항정의서_v1.5.docx`(FR-DISASTER-05)
- **관련 ADR**: 없음

### 결정

- `DISASTER_TYPE_CODE`(대분류): `WEATHER`(기상재해) / `GROWTH_DAMAGE`(생육장해)
- `DISASTER_CODE`(상세): `FLOOD`(침수)/`DROUGHT`(가뭄)/`TYPHOON`(태풍)/`HEAT`(고온) — `WEATHER` 소속; `LODGING`(도복) — `GROWTH_DAMAGE` 소속.

### 결정 이유

현장에서 "도복"은 독립된 재해 원인이 아니라 태풍·집중호우 등 기상 원인의 결과(피해 증상)다. 원인과 결과를 같은 레벨로 묶으면 재해 원인 분석이 부정확해진다. 두 레벨로 분리하면 "태풍(원인)으로 도복(결과)이 발생했다"를 두 필드로 정확히 기록할 수 있다.

### 영향

- 재해 기록 화면은 재해유형(원인)과 피해증상을 함께 입력받을 수 있는 구조로 설계한다.
- 손실 추정 집계 시 원인별·증상별 분석이 모두 가능해진다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [ ] PRD FR-DISASTER-05 태그·내용 갱신(결정필요 → 출처)

### 검증 방법

태풍으로 인한 도복 피해 사례에서 재해유형(TYPHOON)과 피해증상(LODGING)이 함께 기록되고, 기상재해/생육장해 각각의 집계가 정확한지 확인한다.

## ADR-0039. 품질등급(공식규격) 상세코드 확정

- **상태**: Accepted
- **결정일**: 2026-09-18
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_결정필요요구사항_검토및추천안_v1.1.docx`(⑦), `docs/prd/영농경영플랫폼_요구사항정의서_v1.5.docx`(FR-QUAL-06)
- **관련 ADR**: ADR-0013(확장)

### 결정

`QUALITY_GRADE_CODE`(대분류 `OFFICIAL` 소속)를 `PREMIUM`(특) / `GRADE1`(상) / `GRADE2`(보통) / `SUBSTANDARD`(등외) 4종으로 확정한다. 단, 각 등급을 가르는 정량 기준(완전미율·수분율 등)은 `TODO: FIELD_VALIDATION_REQUIRED`로 표시하고 국립농산물품질관리원의 최신 고시로 별도 확인하기 전까지 확정하지 않는다. 거래처등급(`BUYER` 소속)은 자유코드로 유지한다(ADR-0013 유지).

### 결정 이유

품질등급 코드 체계 자체는 업무 흐름(품질검사→판매단가 연동)에 필요하지만, 정량 기준 수치는 가격에 직결되는 항목이라 미검증 상태로 확정하면 리스크가 크다. 코드 체계와 정량 기준을 분리해 결정하면 개발은 지금 진행하면서 정량 기준은 안전하게 별도 검증할 수 있다.

### 영향

- `quality_test.official_grade_code`는 이 4종 값을 사용한다.
- 등급별 정량 기준(완전미율%, 수분율% 등)은 별도 확인 후 채워질 때까지 `TODO: FIELD_VALIDATION_REQUIRED` 상태로 관리한다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [ ] PRD FR-QUAL-06 태그·내용 갱신(결정필요 → 출처, 단 정량기준 확인은 별도 후속 항목으로 관리)

### 검증 방법

품질검사 등록 화면에서 4개 등급 중 선택이 가능한지, 정량 기준 미확인 상태가 화면에 명시적으로 표시되는지 확인한다.

## ADR-0040. Permission 명명규칙 확정

- **상태**: Accepted
- **결정일**: 2026-09-18
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_결정필요요구사항_검토및추천안_v1.1.docx`(⑧), `docs/prd/영농경영플랫폼_요구사항정의서_v1.5.docx`(FR-AUTH-16)
- **관련 ADR**: ADR-0031(확장)

### 결정

Permission 코드는 `{도메인코드}_{동작}` 명명규칙을 따른다(예: `SALES_CONFIRM`, `SETTLEMENT_CONFIRM`, `CROP_CYCLE_CREATE`). Permission 코드 전체 목록의 확정은 이번 분석 단계에서 다루지 않고 설계 단계(TRACEABILITY_MATRIX 작업)로 공식 이관한다.

### 결정 이유

전 도메인 Permission 전체를 지금 나열하는 것은 화면·API 설계를 선행하는 것과 같아, 분석 단계 원칙("화면·API 설계는 다루지 않는다")에 위배된다. 명명규칙만 먼저 확정하면 설계 단계에서 일관된 방식으로 전체 목록을 파생시킬 수 있다.

### 영향

- 설계 단계에서 도메인별 FR-ID를 Permission 코드로 매핑할 때 이 규칙을 따른다.
- FR-AUTH-16은 규칙 확정으로 종결하되, 전체 목록 산출은 설계 단계 과제로 별도 이관한다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [ ] PRD FR-AUTH-16 태그·내용 갱신(결정필요 → 출처, 전체 목록은 설계 단계 과제로 명시)

### 검증 방법

설계 단계에서 임의의 도메인 기능(예: 정산확정)에 이 규칙을 적용했을 때 일관된 Permission 코드가 도출되는지 확인한다.

## ADR-0041. Data Scope 값 체계 확정

- **상태**: Accepted
- **결정일**: 2026-09-18
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_결정필요요구사항_검토및추천안_v1.1.docx`(⑩), `docs/prd/영농경영플랫폼_요구사항정의서_v1.5.docx`(FR-AUTH-18)
- **관련 ADR**: ADR-0019(확장), ADR-0031(관련)

### 결정

`DATA_SCOPE_CODE`를 `ALL_FARM`(전체농장) / `ASSIGNED_FIELDS`(배정필지) / `SALES_DATA`(판매데이터) / `FINANCIAL_DATA`(재무데이터) / `READ_ONLY`(조회전용) 5종으로 확정한다. 역할별 매핑: `FARM_OWNER`·`FARM_MANAGER`=`ALL_FARM`, `FIELD_WORKER`=`ASSIGNED_FIELDS`, `SALES_MANAGER`=`SALES_DATA`, `ACCOUNT_MANAGER`=`FINANCIAL_DATA`, `CONSULTANT`=`READ_ONLY`.

### 결정 이유

참고문서(영농경영플랫폼_사용자 접근 범위 관리 방안, v1)가 제시한 초안이 이미 실무적이고 다른 결정과 충돌이 없어 그대로 채택한다.

### 영향

- ADR-0031의 Effective Permission 산정 공식(역할∩계정범위∩데이터범위∩업무상태)에서 "데이터범위" 항은 이 5종 값을 사용한다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [ ] PRD FR-AUTH-18 태그·내용 갱신(결정필요 → 출처)

### 검증 방법

FIELD_WORKER가 배정되지 않은 필지의 데이터를 조회할 수 없는지, CONSULTANT가 조회 외 등록·수정을 시도할 때 차단되는지 확인한다.

## ADR-0042. crop_cycle 목표수확량·목표수익 입력 모델 확정

- **상태**: Accepted
- **결정일**: 2026-09-18
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/prd/영농경영플랫폼_요구사항정의서_v1.6.docx`(비즈니스 모델 End-to-End 재검토)
- **관련 ADR**: ADR-0006(crop_cycle 정의), ADR-0010(crop_cycle 상태전이)

### 문맥

What 문서 5장은 작형(crop_cycle) 입력데이터로 `target_yield_qty`(목표수확량)를 명시했고, GOAL-02(생산성향상)의 핵심 KPI는 "필지별 목표수확량 달성 여부 추적"이다. 그러나 ADR-0006/ADR-0010이 확정한 crop_cycle 모델과 `database/ddl/001_create_tables.sql`의 `crop_cycle` 테이블 어디에도 목표값 필드가 없었다. 2026-09-18 비즈니스 모델 End-to-End 재검토에서 발견되었다.

### 결정

- `crop_cycle`에 목표수확량(`target_yield_qty`)과 목표수익(`target_profit_amount`) 항목을 추가한다.
- 두 값은 작형 등록 시 **선택 입력**으로 하며, 계획 확정 전까지 수정할 수 있다.
- 목표값이 입력된 작형에 한해 수량편차율(=(실제수확량-목표수확량)/목표수확량)과 손익편차(실제순이익-목표수익)를 산출한다.
- 목표값이 입력되지 않은 작형은 해당 지표를 "목표 미설정"으로 표시하고 편차율을 계산하지 않는다.

### 결정 이유

GOAL-02의 핵심 KPI는 목표값 없이는 산출 자체가 불가능하다. 다만 계획 초기 단계에는 목표를 정확히 정하지 못하는 농가도 있으므로, 필수 입력으로 강제하지 않고 선택 입력으로 하여 현장 등록 부담을 낮춘다.

### 영향

- 설계 단계에서 `crop_cycle` 스키마에 `target_yield_qty`, `target_profit_amount` 컬럼을 추가해야 한다.
- DOM-18(손익분석·대시보드)에 목표 대비 실적 지표가 추가된다.
- DOM-03(작형관리)의 작형 등록 화면에 목표값 입력 항목이 필요하다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [ ] PRD에 FR-CYCLE-07, FR-PROFIT-08 신규 추가
- [ ] database/ddl crop_cycle 컬럼 추가(설계 단계)

### 검증 방법

목표수확량을 입력한 작형과 입력하지 않은 작형 각각에서 수량편차율이 정확히 계산되거나 "목표 미설정"으로 표시되는지 확인한다.

## ADR-0043. 월마감·시즌마감 데이터 잠금 규칙 확정

- **상태**: Accepted
- **결정일**: 2026-09-18
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/prd/영농경영플랫폼_요구사항정의서_v1.6.docx`(비즈니스 모델 End-to-End 재검토)
- **관련 ADR**: ADR-0010(crop_cycle 상태전이), ADR-0020(감사로그), ADR-0030(대표자 책임)
- **후속 결정**: ADR-0069(월마감 농장 단위 실행), ADR-0070(월마감 잠금 범위에 판매·입금 추가)

### 문맥

ADR-0030(대표자 책임에 "시즌마감" 포함), 참고문서(BR-USER-AUTH-001, "월마감·시즌마감 등 중요 승인행위"), PRD NFR-21(감사로그 대상에 "월마감" 포함)이 마감을 반복 언급했지만, 마감이 실제로 어떤 데이터를 잠그는지 정의된 적이 없었다. 이 공백 상태로 설계에 들어가면 테이블별 잠금 규칙이 사후에 재작업될 위험이 크다.

### 결정

- **월마감(MONTHLY_CLOSE)**: 특정 연월에 발생일이 속하는 작업일지(work_log), 투입 사건(input_usage/labor_usage/equipment_usage), 비용(cost_log) 기록의 신규 등록·수정·삭제를 잠근다.
- **시즌마감(SEASON_CLOSE)**: 특정 작형(crop_cycle)에 연결된 모든 데이터(작업계획·작업일지·투입·비용·생육·병해충·재해·수확·품질·저장·판매·정산·손익)의 쓰기를 잠그고, `crop_cycle.status`를 종료(`CLOSED`, ADR-0010)로 전환한다.
- 마감 수행 권한은 `FARM_OWNER` 이상으로 한정한다.
- 마감된 데이터의 재오픈(잠금 해제)은 `FARM_OWNER`의 별도 승인과 사유 입력을 필수로 하며, 감사로그(ADR-0020)에 기록한다.
- 마감 이후에도 조회(읽기)는 항상 허용한다. 잠기는 것은 쓰기 권한뿐이다.

### 결정 이유

마감 개념이 여러 문서에 산발적으로 언급되지만 실제 구현 규칙이 없으면 설계 단계에서 임의로 해석되어 재작업 위험이 크다. 확정된 과거 실적·회계 기록이 임의로 바뀌지 않는다는 보장은 손익분석(DOM-18)의 신뢰성에도 직결된다.

### 영향

- 설계 단계에서 `work_log`/`input_usage`/`labor_usage`/`equipment_usage`/`cost_log` 등 주요 실적 테이블이 월/작형 마감 상태를 참조해 쓰기 가능 여부를 판단하는 구조가 필요하다.
- ADR-0031의 Approval Policy(승인 권한 체계)와 연계하여 마감·재오픈 권한을 관리한다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [x] PRD에 FR-AUTH-20~22 반영(v1.19에서 FR-AUTH-20 문구 보강)
- [ ] database/ddl 마감 상태 컬럼·이력 테이블 설계(설계 단계)

### 검증 방법

월마감 후 해당 월 작업일지 수정 시도가 차단되는지, 시즌마감 후 crop_cycle 상태가 CLOSED로 전환되고 전체 데이터 쓰기가 차단되는지, 재오픈 시 감사로그가 남는지 확인한다.

## ADR-0044. 최초 영농경영계정 생성(자기 회원가입) 절차 확정

- **상태**: Accepted
- **결정일**: 2026-09-18
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/analysis/영농경영플랫폼_사용자 접근 범위 관리 방안.docx`(§13 가입·승인 프로세스), `docs/prd/영농경영플랫폼_요구사항정의서_v1.6.docx`(비즈니스 모델 End-to-End 재검토)
- **관련 ADR**: ADR-0030(영농경영계정 및 사용자·조직 모델, 확장), ADR-0032(귀농·창농 준비자 계정 모델, 관련)

### 문맥

ADR-0030의 근거 문서(§13 가입·승인 프로세스)는 "개인 농업인: 회원가입→본인인증→농업경영체정보입력→자격검증→영농경영계정생성→FARM_OWNER부여"라는 최초 가입 흐름을 이미 제시했다. 그러나 FR-AUTH-11(초대 기반 가입)은 "기존 영농경영계정에 신규 사용자가 합류"하는 절차만 다루어, "맨 처음 영농경영계정 자체를 만드는" 절차가 결정 로그·PRD 어디에도 FR로 명시되지 않았다.

### 결정

- 신규 사용자의 최초 영농경영계정 생성 절차: 회원가입(로그인 계정 생성) → 본인인증 → 영농경영주체 유형 선택 및 정보 입력(ADR-0030의 5유형) → 자격검증(ADR-0030의 유형별 검증기준) → 검증 통과 시 신규 `farm_business_id` 발급 및 해당 사용자에게 `FARM_OWNER` 역할 자동 부여.
- 이 절차는 FR-AUTH-11(기존 계정에 합류하는 초대 절차)과 별개의 절차로 관리한다.
- 자격검증에 실패했거나 보류 상태인 사용자는 `FARM_STARTUP_PREP`(ADR-0032)으로 우선 전환할 수 있다.

### 결정 이유

"합류"와 "최초 생성"은 전제가 다른 별개 절차다(합류는 이미 존재하는 영농경영계정이 필요하지만, 최초 생성은 그 자체가 아직 없는 상태에서 시작한다). 근거 문서에 이미 서술된 내용을 결정 로그·FR로 공식 반영하지 않으면 설계 단계에서 회원가입 화면·API를 설계할 근거가 없다.

### 영향

- DOM-19(인증·권한·감사 관리)에 신규 FR이 추가된다.
- 회원가입 화면·API는 설계 단계에서 이 절차를 기준으로 구체화한다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [ ] PRD에 FR-AUTH-23 신규 추가

### 검증 방법

개인 농업인이 회원가입부터 자격검증까지 통과했을 때 자동으로 FARM_OWNER 역할과 함께 신규 영농경영계정이 생성되는지, 검증 실패 시 FARM_STARTUP_PREP으로 전환되는지 확인한다.

## ADR-0045. PC 작업일지 정정(조회·수정) 및 변경이력 관리 모델 확정

- **상태**: Accepted
- **결정일**: 2026-09-19
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/prd/영농경영플랫폼_요구사항정의서_v1.7.docx`(사용자 검토 의견, DOM-05)
- **관련 ADR**: ADR-0009(Frontend PC/모바일 역할분리, 관련), ADR-0018(데이터 수정이력 원칙, 실행), ADR-0043(월마감·시즌마감 잠금, 관련)

### 문맥

FR-WORK-01~05는 모바일 현장 입력·오프라인 동기화만 다루고, 잘못 입력된 작업일지를 사후에 정정하는 기능이 없었다. 그러나 ADR-0009는 이미 "PC는 관리자·분석 중심"이라는 역할 원칙을 정해뒀고, ADR-0018은 "주요 데이터 수정 시 변경 전/후 값과 사유를 기록한다"는 원칙을 정해뒀음에도 둘 다 작업일지 정정 기능으로 구체화되지 않았다. 모바일 현장 입력은 구조적으로 오타·오선택 오류가 발생할 수밖에 없어, 손익분석(GOAL-03, GOAL-08)의 정확도를 위해 정정 경로가 필요하다.

### 결정

- PC Web 관리 화면에서 작업일지를 조회·수정할 수 있다(모바일은 현장 신규 입력 중심 역할을 유지, ADR-0009 원칙 실행).
- 수정 권한(A안): `FIELD_WORKER`는 본인이 작성한 작업일지에 한해, 해당 월이 마감되기 전까지 직접 수정할 수 있다. `FARM_MANAGER`·`FARM_OWNER`는 자신의 영농경영계정 범위 내 모든 작업일지를 수정할 수 있다.
- 마감된(월마감/시즌마감, ADR-0043) 작업일지는 일반 수정 권한으로 수정할 수 없으며, ADR-0043의 재오픈 절차(승인·사유·감사로그)를 거쳐야 한다.
- 작업일지 수정 시 변경 전/후 값, 수정자, 수정일시, 수정사유를 이력으로 기록한다(ADR-0018 원칙의 최초 FR 실행).

### 결정 이유

PC/모바일 역할 분리(ADR-0009)에서 "PC=관리" 역할에는 현장 데이터의 사후 관리·정정이 자연스럽게 포함된다. 데이터 수정이력(ADR-0018)은 이미 원칙으로 정해져 있었으나 어느 도메인에도 구체적으로 실행되지 않고 있었다. 마감 규칙(ADR-0043)과 결합하면 "마감 전 경정정 / 마감 후 승인 기반 재오픈"이라는 이중 안전장치가 자연스럽게 완성된다. FIELD_WORKER에게 본인 기록에 한해 수정권을 주는 A안은 ADR-0007의 유연한 복수역할·현장 편의성 원칙과 부합하며, 이력이 항상 남으므로 신뢰성 훼손 위험도 낮다.

### 영향

- DOM-05(모바일 작업일지)에 PC 조회·수정 화면이 신규로 필요하다(설계 단계 Screen Gap 해소 대상).
- `work_log`는 설계 단계에서 변경이력을 저장할 구조(이력 테이블 또는 감사로그 연계)가 필요하다.
- ADR-0031의 Permission 모델에 `WORK_LOG_UPDATE` 계열 권한이 추가되어야 한다.
- ADR-0043의 재오픈 절차(FR-AUTH-22)가 작업일지 마감 후 수정의 유일한 경로가 된다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [ ] PRD에 FR-WORK-06~09 신규 추가
- [ ] database/ddl work_log 변경이력 구조 설계(설계 단계)

### 검증 방법

FIELD_WORKER가 본인이 작성한 마감 전 작업일지를 PC에서 수정할 수 있는지, 타인이 작성한 기록이나 마감된 기록은 수정이 차단되는지, 모든 수정 건에 변경 전/후 값과 사유가 이력으로 남는지 확인한다.

## ADR-0046. 작업유형별 입력항목 확장 모델 원칙 및 전용 테이블 대상 확정

- **상태**: Accepted
- **결정일**: 2026-09-22
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/analysis/draft_data/00.Wiki관련자료/벼 Wiki 상세판.docx`(§4.2 생육단계별 영농 작업 표, §6.2 작업별 입력항목 상세), `docs/prd/영농경영플랫폼_요구사항정의서_v1.8.docx`(사용자 검토 의견)
- **관련 ADR**: ADR-0005(공통 투입 사건과 작물별 상세 투입의 계층 구조, 확장), ADR-0017(작물 확장 데이터 구조, 관련)

### 문맥

벼상세판 §6.2는 작업코드마다(RICE-HARV-001의 수확량·수분율, RICE-PEST-001의 병해충명·발생정도, RICE-GROW-004의 등숙상태·도복여부 등) 서로 다른 입력항목을 요구한다는 것을 보여준다. ADR-0005는 이 문제를 자재·인력·장비 투입(공통 사건+상세 테이블 계층)에 대해서만 풀어뒀고, 생육조사·병해충·물관리·재해·육묘·건조처럼 관찰·측정 결과를 기록하는 작업유형에는 같은 원칙이 확장되지 않은 상태였다. 이 상태로 설계에 들어가면 작업유형마다 구조화 여부가 임의로 결정될 위험이 있어, 사용자 요청으로 원칙을 먼저 정리했다.

### 결정

- 작업유형별 데이터 구조는 다음 4가지 기준 중 **1개 이상 해당하면 전용 상세 테이블**을 두고, 모두 해당하지 않으면 공통 `work_log`와 ADR-0005의 `input_usage`/`labor_usage`/`equipment_usage`, 그리고 `work_log.extra_data`(JSONB)로 흡수한다.
  1. KPI/집계 필요성: 결과값이 대시보드 KPI나 손익분석에 직접 집계되는가.
  2. 시계열/다건성: 같은 작형에서 여러 날짜에 걸쳐 반복 기록되어 추이 조회가 필요한가.
  3. 서버 검증 필요성: 값 자체에 범위·필수조합 같은 서버 검증 규칙이 걸리는가.
  4. 타 도메인 연결: 결과가 다른 도메인(품질·저장·손익 등)과 FK로 연결돼야 하는가.
- 위 기준에 따라 다음 6개 작업유형군을 전용 테이블 대상으로 확정한다: 육묘(`seedling_log`), 물관리(`water_log`), 병해충(`pest_disease_log`), 생육조사(`growth_observation`), 건조(`drying_log`), 재해(`disaster_log`).
- 본답준비·이앙·제초·시비 등 자재·장비·인력 투입 위주 작업은 별도 테이블 없이 공통 구조로 관리한다(중복 저장 금지, ADR-0005 원칙 유지).
- 수확(`harvest_log`, ADR-0008/0011), 품질(`quality_test`, ADR-0013), 저장(`storage_lot`/`inventory_txn`, ADR-0003), 판매(`sales_log`, ADR-0003), 손익(`profit_summary`, ADR-0015)은 이미 전용 구조로 확정되어 있으므로 이 결정으로 변경되지 않는다.
- 확장 작물(ADR-0017) 도입 시에도 이 판단기준을 동일하게 적용해 전용 테이블 여부를 결정한다.

### 결정 이유

ADR-0005가 이미 검증한 "공통 사건 + 상세 테이블" 패턴을 관찰형 작업까지 일관되게 확장하면, 작업유형이 늘어나도(확장 작물 포함) 매번 새로 논쟁하지 않고 동일한 기준으로 판단할 수 있다. 반대로 빈도가 낮고 집계 가치가 적은 작업(본답준비 등)까지 전부 테이블화하면 스키마만 늘어나고 실익이 적다.

### 영향

- 설계 단계에서 `seedling_log`, `water_log`, `pest_disease_log`, `growth_observation`, `drying_log`, `disaster_log` 6개 테이블을 신규로 설계해야 한다(현재 DDL에는 없음).
- DOM-10(생육조사)·DOM-11(병해충)·DOM-12(재해) 관련 FR의 근거 규칙으로 이 ADR을 추가 인용한다.
- 본답준비·이앙·제초·시비 등은 별도 FR·테이블 변경 없이 기존 구조를 유지한다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [ ] PRD FR-GROW-01, FR-PEST-01, FR-DISASTER-01, FR-WORK-02의 관련 규칙에 ADR-0046 추가
- [ ] database/ddl에 6개 신규 테이블 추가(설계 단계)

### 검증 방법

생육조사·병해충·물관리·재해 기록이 각각 전용 구조로 저장되어 시계열 조회·집계가 가능한지, 본답준비 같은 단순 작업은 별도 테이블 없이 공통 구조로 정상 기록되는지 확인한다.

## ADR-0047. 표준 작업코드(작업영역 15종·상세 28종) 공식 채택

- **상태**: Accepted
- **결정일**: 2026-09-22
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/analysis/draft_data/00.Wiki관련자료/벼 Wiki 상세판.docx`(§5.1 작업코드 명명규칙, §5.2 작업코드 목록), `docs/prd/영농경영플랫폼_요구사항정의서_v1.9.docx`(벼 Life-Cycle E2E 재검토)
- **관련 ADR**: ADR-0004(표준 작업코드·작형별 작업계획·실제 작업일지 3단계 모델, 실행), ADR-0033(작물·비용·단위 대분류, 관련)

### 문맥

벼상세판 §5.1/5.2에 작업영역 대분류 15종과 상세 작업코드 28종이 이미 정의되어 있었으나, ADR-0004는 "표준 작업코드→작업계획→작업일지"의 3단계 **구조**만 확정했을 뿐 실제 코드 목록을 공식 채택한 적이 없었다. DOM-04·DOM-05가 참조하는 가장 기초적인 마스터 데이터임에도 근거 ADR이 없는 상태였다. 벼 Life-Cycle End-to-End 재검토(2026-09-22)에서 발견했다.

### 결정

- `WORK_AREA_CODE`(작업영역 대분류, 15종): `PLAN, SEED, FIELD, PLANT, WATER, WEED, FERT, PEST, GROW, HARV, DRY, STORE, QUAL, SALE, PROFIT`
- `WORK_TYPE_CODE`(상세 작업코드, 28종): 벼상세판 §5.2의 `RICE-PLAN-001`(작형 계획 수립)부터 `RICE-PROFIT-001`(손익분석)까지 28개 전체를 그대로 공식 채택한다.
- 코드 표기는 기존 기준정보 원칙(대분류/상세 분리형, RDD v0.2·ADR-0033)을 따른다.

### 결정 이유

이미 현장 업무 흐름(작형계획→종자육묘→본답준비→이앙→물관리→제초→시비→병해충→생육조사→수확→건조→저장→품질→판매→손익)에 맞춰 상세하게 설계된 코드 체계이며, 벼 MVP는 이 28개 작업코드를 기준으로 화면·API·테스트 후보까지 이미 갖춰져 있다. 새로 설계하기보다 그대로 채택하는 것이 합리적이다.

### 영향

- `work_code` 마스터 Seed 데이터는 이 15+28개를 기준으로 작성한다(설계 단계).
- DOM-04(작업계획)·DOM-05(작업일지) FR의 근거 규칙으로 이 ADR을 추가 인용한다.
- 확장 작물(ADR-0017) 도입 시에도 동일한 명명 규칙(`{작물코드}-{작업영역}-{순번}`)을 적용한다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [ ] PRD FR-PLAN-01, FR-WORK-01의 관련 규칙에 ADR-0047 추가
- [ ] database/ddl work_code Seed SQL 작성(설계 단계)

### 검증 방법

작형별 작업계획 수립 시 28개 작업코드 중에서만 선택 가능한지, 새 작업코드가 이 목록 밖에서 임의로 생성되지 않는지 확인한다.

## ADR-0048. 병해충 코드(대분류 2종·상세 9종) 공식 채택

- **상태**: Accepted
- **결정일**: 2026-09-22
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/analysis/draft_data/00.Wiki관련자료/벼 Wiki 상세판.docx`(§9.1 주요 병해 후보, §9.2 주요 해충 후보), `docs/prd/영농경영플랫폼_요구사항정의서_v1.9.docx`(벼 Life-Cycle E2E 재검토)
- **관련 ADR**: ADR-0038(재해 대분류·상세코드 확정, 관련), ADR-0046(작업유형별 전용 테이블, 관련: pest_disease_log)

### 문맥

벼상세판 §9.1/9.2의 병해충 후보코드는 PRD FR-PEST-04("기존 후보코드를 상세코드로 정식화할 수 있어야 한다")에서 이미 정식화 대상으로 언급됐으나, 실제로 이를 실행하는 ADR이 없었다. 같은 성격의 재해 코드(ADR-0038)는 이미 정식화됐는데 병해충만 누락되어 있었다.

### 결정

- `PEST_DISEASE_TYPE_CODE`(대분류, 2종): `DISEASE`(병해) / `PEST`(해충)
- `PEST_DISEASE_CODE`(상세, 9종):
  - `DISEASE` 소속: `BLAST`(도열병), `SHEATH`(잎집무늬마름병), `GRAIN`(세균성벼알마름병), `BLIGHT`(흰잎마름병), `ETC`(기타 병해)
  - `PEST` 소속: `PLANTHOPPER`(멸구류), `LEAFROLLER`(혹명나방), `STEMBORER`(이화명나방류), `ETC`(기타 해충)

### 결정 이유

벼상세판이 이미 제시한 후보를 그대로 정식화하면 FR-PEST-04의 요구사항이 실제로 충족되고, ADR-0038(재해)과 동일한 수준으로 병해충 영역의 기준정보 공백이 해소된다.

### 영향

- `pest_disease_master` Seed 데이터(설계 단계)는 이 9종을 기준으로 작성한다.
- ADR-0046이 정한 전용 테이블 `pest_disease_log`가 이 코드를 참조한다.
- 확장 작물 도입 시 작물별 병해충 후보는 이 구조(대분류 DISEASE/PEST 유지, 상세만 작물별 추가)를 그대로 따른다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [ ] PRD FR-PEST-01, FR-PEST-04의 관련 규칙에 ADR-0048 추가
- [ ] database/ddl pest_disease_master Seed SQL 작성(설계 단계)

### 검증 방법

병해충 예찰·방제 기록 등록 시 9개 상세코드 중에서만 선택 가능한지, 각 코드가 대분류(DISEASE/PEST)와 정확히 연결되는지 확인한다.

## ADR-0049. 작형ID 체계(crop_cycle_id/crop_cycle_no) 및 재배방식 코드 확정

> **[2026-09-22 갱신] 이 ADR은 ADR-0050으로 대체(Superseded)되었다.** 아래 결정 중 "crop_cycle_id(UUID) + crop_cycle_no(읽기용, 신설)" 이원 식별자 구조는 폐기되고, `crop_cycle_id` 하나로 통합되었다. 재배방식 코드 4종(TRANSPLANT_GENERAL/TRANSPLANT_ECO/DIRECT_DRY/DIRECT_WET)과 `field.field_code` 신설 결정은 그대로 유효하며 ADR-0050에 그대로 승계된다. 원문은 변경 이력 보존을 위해 그대로 남겨둔다.

- **상태**: Superseded (대체: ADR-0050)
- **결정일**: 2026-09-22
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/prd/영농경영플랫폼_요구사항정의서_v1.10.docx`(사용자 결정, 2026-09-22)
- **관련 ADR**: ADR-0006(crop_cycle 업무 의미와 식별 규칙, 확장), ADR-0033(대분류 코드 체계, 관련)

### 문맥

ADR-0006은 crop_cycle의 중복 방지 기준을 "재배연도+필지+작물+품종+재배방식+작형 순번"으로 정하고, `crop_cycle_id`는 사람이 읽는 조합명과 동일시하지 않는 불변 기술 식별자(UUID)로 관리하기로 했다. 그러나 실제로 사람이 인식할 수 있는 작형 식별번호를 어떻게 생성할지, 그리고 그 구성요소 중 하나인 재배방식(cultivation_type)의 코드값은 정의된 적이 없었다. 사용자는 작형ID 체계를 ADR-0006의 구성요소 순서 그대로 따르도록 명시적으로 요청했다.

### 결정

1. **작형ID 체계**: 기술적 불변 식별자 `crop_cycle_id`(UUID, ADR-0006 유지)는 그대로 FK·조인의 기준으로 사용한다. 이와 별도로 사람이 읽는 작형번호 `crop_cycle_no`를 다음 구성으로 시스템이 자동 생성한다.

   ```text
   crop_cycle_no = {재배연도}-{필지코드}-{작물코드}-{품종코드}-{재배방식코드}-{작형순번 4자리}
   예: 2027-A01-RICE-SDJ-TRANSPLANT_GENERAL-0001
   ```

   구성 순서는 ADR-0006의 중복 방지 기준(재배연도+필지+작물+품종+재배방식+순번)을 그대로 따른다. `crop_cycle_no`는 최초 생성 후 값이 바뀌지 않으며, `crop_cycle_id`를 대체하지 않는다.
2. `crop_cycle_no` 구성에 필요한 필지코드를 위해 `field`에 농장 내에서 유일한 짧은 코드 `field_code`(예: `A01`)를 추가한다.
3. **재배방식(cultivation_type) 코드 확정**: 자유텍스트 대신 `CULTIVATION_TYPE_CODE`(상세 4종)로 관리한다 — `TRANSPLANT_GENERAL`(일반이앙), `TRANSPLANT_ECO`(친환경이앙), `DIRECT_DRY`(건답직파), `DIRECT_WET`(무논직파).
4. 재배방식 코드값은 무안지역 실제 재배 관행에 대한 현장 검증 전이므로 `TODO: FIELD_VALIDATION_REQUIRED`로 표시하고, 현장 확인 후 목록을 보완·조정할 수 있다.

### 결정 이유

crop_cycle_id를 UUID로 유지하는 기존 결정(ADR-0006)은 기술적으로는 안전하지만, 현장·화면·보고서에서 작형을 사람이 바로 인식하기 어렵다는 한계가 있다. crop_cycle_no를 별도로 두면 기술적 안정성과 업무 가독성을 동시에 satisfy할 수 있다. 다만 crop_cycle_no가 실제로 구성 가능하려면 재배방식이 반드시 코드화되어야 하며(자유텍스트로는 발번 자체가 오염됨), 필지도 짧은 코드가 있어야 한다 — 이 두 가지는 crop_cycle_no의 필수 선행 조건이므로 같은 결정에 포함했다.

### 영향

- 설계 단계에서 `crop_cycle`에 `crop_cycle_no` 컬럼(생성 규칙 포함), `field`에 `field_code` 컬럼을 추가해야 한다.
- `crop_cycle_no`의 유일성은 결국 ADR-0006이 이미 정의한 DB `UNIQUE(season_year, field_id, crop_id, variety_id, cultivation_type, cycle_seq)` 제약과 동일한 조합에서 파생되므로, 별도의 유일성 검증 로직을 새로 만들 필요는 없다.
- `cultivation_type`은 `crop_cycle` 스키마에서 자유텍스트 컬럼이 아니라 코드 컬럼(FK 또는 CHECK 제약)으로 변경되어야 한다.
- 재배방식 코드 4종은 현장 검증 전 잠정값이므로, 검증 결과에 따라 후속 ADR로 목록이 조정될 수 있다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [ ] PRD에 FR-CYCLE-08(작형번호 자동생성), FR-FIELD-05(필지코드 부여), FR-MASTER-10(재배방식 코드 관리) 신규 추가, FR-CYCLE-02 관련 규칙에 ADR-0049 추가
- [ ] database/ddl crop_cycle.crop_cycle_no, field.field_code, crop_cycle.cultivation_type 코드화(설계 단계)

### 검증 방법

동일 필지에 서로 다른 재배방식으로 등록된 두 작형이 서로 다른 crop_cycle_no를 받는지, 같은 재배연도·필지·작물·품종·재배방식 조합에서 순번만 다른 두 작형의 crop_cycle_no가 순번 부분만 다르게 생성되는지 확인한다.

## ADR-0050. crop_cycle_id 단일 식별자 체계로 통합 (crop_cycle_no 폐지)

- **상태**: Accepted
- **결정일**: 2026-09-22
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/prd/영농경영플랫폼_요구사항정의서_v1.11.docx`(사용자 결정, 2026-09-22)
- **관련 ADR**: ADR-0006(crop_cycle 업무 의미와 식별 규칙, 해당 조항 부분 대체), ADR-0049(작형ID 체계, 전체 대체)

### 문맥

ADR-0049는 기술적 불변 식별자 `crop_cycle_id`(UUID)와 사람이 읽는 작형번호 `crop_cycle_no`를 이원으로 운영하는 방식을 확정했다. 그러나 사용자는 두 식별자를 화면·API·FK 등 전 영역에서 혼용해야 하는 부담을 줄이기 위해, `crop_cycle_no`를 사용하지 않고 `crop_cycle_id` 하나로 일관되게 적용할 것을 명시적으로 요청했다.

### 결정

- `crop_cycle_no` 필드를 폐지한다. 작형 식별자는 `crop_cycle_id` 하나로 통합한다.
- `crop_cycle_id`는 더 이상 시스템이 임의로 발급하는 UUID가 아니라, ADR-0006/ADR-0049가 정한 구성 규칙을 그대로 따르는 사람이 읽는 식별자로 생성한다.

  ```text
  crop_cycle_id = {재배연도}-{필지코드}-{작물코드}-{품종코드}-{재배방식코드}-{작형순번 4자리}
  예: 2027-A01-RICE-SDJ-TRANSPLANT_GENERAL-0001
  ```

- `crop_cycle_id`는 최초 생성 후 값이 바뀌지 않으며, 이 값을 화면 표시·API·FK·로그 등 전 영역에서 동일하게 사용한다.
- ADR-0049가 정한 재배방식 코드 4종(`TRANSPLANT_GENERAL`/`TRANSPLANT_ECO`/`DIRECT_DRY`/`DIRECT_WET`)과 `field.field_code` 신설 결정은 변경 없이 그대로 유지한다(crop_cycle_id 구성에 그대로 사용됨).
- 핵심 식별 속성(재배연도·필지·작물·품종·재배방식) 변경이 필요한 경우, 기존 `crop_cycle_id`를 수정하지 않고 새 `crop_cycle_id`로 신규 작형을 생성한다(ADR-0006의 "단순 수정이 아니라 변경이력 또는 신규 작형 생성 여부를 판단한다" 원칙 그대로 적용).

### 결정 이유

단일 식별자를 쓰면 두 값 사이의 매핑·동기화 부담이 없고, 화면·API·로그 어디서나 같은 값을 참조할 수 있어 운영과 디버깅이 단순해진다. 다만 구성요소(재배방식 명칭, 필지코드 등)가 이후 바뀌면 식별자 자체를 변경할 수 없다는 제약이 생기므로, 이런 경우는 식별자를 수정하는 대신 새 작형(새 crop_cycle_id)을 생성하는 것을 원칙으로 한다. 이는 ADR-0006이 이미 정한 "주요 식별 속성 변경 시 신규 작형 생성 여부 판단" 원칙과 정확히 일치한다.

### 영향

- `crop_cycle` 테이블의 PK가 UUID가 아니라 구성 규칙을 따르는 문자열이 된다. 설계 단계에서 컬럼 타입·길이·충돌 처리 방식을 재정의해야 한다.
- `crop_cycle_id`를 FK로 참조하는 모든 테이블(`work_plan`, `work_log`, `cost_log`, `harvest_log`, `storage_lot`, `sales_order`, `sales_log`, `profit_summary`, `market_risk_log`, `ai_response_log` 등)의 FK 컬럼 타입도 함께 재검토해야 한다(설계 단계).
- `crop_cycle_no`라는 용어·필드는 PRD·용어집·DDL 어디에도 남기지 않는다.
- ADR-0006의 "crop_cycle_id는 UUID, 조합명과 동일시하지 않는다" 조항과 "표시용 작형명과 시스템 식별자를 분리해야 한다"는 영향 항목은 이 ADR로 대체된다(ADR-0006 본문에 상호 참조 표기 완료).

### 관련 소스 갱신

- [x] 기술 결정 로그
- [ ] PRD FR-CYCLE-08 문구 수정(crop_cycle_no → crop_cycle_id 생성 규칙), 용어집에서 crop_cycle_no 항목 제거
- [ ] database/ddl crop_cycle 및 FK 참조 테이블 전체 재검토(설계 단계)

### 검증 방법

작형 등록 시 `crop_cycle_id` 하나만 생성되고, 화면·API·FK 어디에도 별도의 `crop_cycle_no`가 나타나지 않는지 확인한다. 동일 구성요소 조합에서 순번만 다른 두 작형이 서로 다른 `crop_cycle_id`를 받는지 확인한다.

## ADR-0051. 작업계획 재할당 권한 범위 확정

- **상태**: Accepted
- **결정일**: 2026-09-27
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/prd/영농경영플랫폼_요구사항정의서_v1.12.docx`(사용자 결정, 2026-09-27)
- **관련 ADR**: ADR-0004(작업추적 3단계: 표준작업코드→work_plan→work_log), ADR-0031(Permission 기반 권한모델), ADR-0045(작업일지 정정이력)

### 문맥

FR-PLAN-01/02는 작업계획(work_plan)에 담당자 필드를 두고 변경 이력을 보존하도록 이미 정했으나, "관리자가 이미 할당된 작업을 다른 작업자에게 재할당"하는 기능과 권한 주체가 명시되지 않았다. 또한 이미 실행되어 기록된 작업일지(work_log)의 작성자까지 재할당 대상에 포함되는지 범위가 불명확했다(ADR-0045는 work_log 수정을 "본인이 마감 전까지 직접 수정" + "정정 이력"으로 이미 별도 규정하고 있어, 재할당과 충돌할 위험이 있었다).

### 결정

- 재할당은 아직 실행되지 않은 계획 단계 데이터인 `work_plan`의 담당자(assignee) 변경에만 적용한다. 이미 등록된 `work_log`(실행 실적)의 작성자 변경은 재할당 대상이 아니며, 그 정정은 기존 ADR-0045 절차(본인 수정 + 정정이력, `work_log_history`)를 그대로 따른다.
- 재할당 권한은 FARM_OWNER/FARM_MANAGER 역할(Permission: `PLAN_REASSIGN`, ADR-0040 명명규칙)에 한정한다.
- 재할당 시 FR-PLAN-02가 이미 정한 변경 이력 보존 규칙에 따라 변경 전/후 담당자, 재할당자, 재할당 일시를 이력으로 남긴다.

### 결정 이유

`work_plan`(계획)과 `work_log`(실적)는 ADR-0004가 못박은 서로 다른 생명주기를 가진 별개 레코드다. 계획 단계 담당자 변경은 단순 배정 조정이지만, 이미 발생한 실적의 작성자를 바꾸는 것은 "누가 실제로 그 일을 했는가"라는 사실 기록을 왜곡할 위험이 있어 ADR-0045의 정정이력 절차와는 다른 성격의 문제다. 범위를 `work_plan`으로 한정하면 두 절차가 충돌하지 않는다.

### 영향

- PRD DOM-04(작업계획 관리)에 FR-PLAN-05(재할당) 신규 추가.
- Permission 목록(설계 Step 2)에 `PLAN_REASSIGN` 코드 추가 필요.
- `work_plan_history`(기존 ERD 개요에 포함됨)에 재할당 사유 컬럼 반영 여부는 설계 단계(Work Item 1)에서 확정.

### 관련 소스 갱신

- [ ] PRD DOM-04에 FR-PLAN-05 추가
- [x] 기술 결정 로그
- [ ] Permission 목록에 PLAN_REASSIGN 반영(설계 Step 2)

### 검증 방법

재할당 권한이 없는 역할(FIELD_WORKER 등)이 재할당을 시도하면 거부되는지, 재할당 후 변경 이력에 재할당자·일시가 남는지, 이미 work_log가 등록된 계획을 재할당해도 기존 work_log의 작성자가 바뀌지 않는지 확인한다.

## ADR-0052. 알림(Notification) 기능을 신규 도메인 없이 기존 도메인에 편입

- **상태**: Accepted
- **결정일**: 2026-09-27
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, `docs/prd/영농경영플랫폼_요구사항정의서_v1.12.docx`(사용자 결정, 2026-09-27)
- **관련 ADR**: ADR-0016(market_risk_log, "risk_level에 따른 알림 기능은 후속 요구사항으로 검토한다" 조항의 후속 결정), ADR-0009(기술 스택: PWA), ADR-0004(작업계획-작업일지 3단계)

### 문맥

ADR-0016은 시장위험 알림을 "후속 요구사항으로 검토"로 유보했다. 이후 별도로 "할당된 작업자에게 미진행 작업을 알려야 한다"는 요구가 추가되면서, 두 알림 요구를 하나의 신규 전담 도메인(예: DOM-23 알림)으로 만들지, 기존 도메인에 나눠 편입할지 결정이 필요했다.

### 결정

- 알림 전담 신규 도메인을 만들지 않는다. 두 알림 기능은 각각의 발생 맥락에 속한 기존 도메인에 편입한다.
  - 미진행 작업 알림(work_plan 예정일 경과 + 대응 work_log 없음) → DOM-04(작업계획 관리)에 FR-PLAN-06으로 추가.
  - 시장위험 알림(ADR-0016 risk_level 기준) → DOM-22(시장위험·판매의사결정 지원)에 FR-RISK-04로 추가.
- 알림 발송 채널은 ADR-0009가 정한 모바일 PWA 기반으로 하며, 세부 발송 방식(웹 푸시 표준, 디바이스 토큰 저장 방식, 재시도 정책 등)은 설계 단계 API 명세(Step 3)에서 확정한다.
- 알림 이력 저장 여부·구조는 설계 단계 ERD(Work Item 1)에서 함께 확정한다(신규 테이블이 필요하면 도메인 소속은 트리거 도메인을 따른다: 작업계획 알림→DOM-04 소관, 시장위험 알림→DOM-22 소관).

### 결정 이유

두 알림은 트리거 조건과 대상 데이터(`work_plan` vs `market_risk_log`)가 완전히 달라 공통 로직으로 묶을 실익이 적고, 현재 파일럿 규모(1~3개 농가)에서 별도 알림 도메인·화면을 만들 만큼 알림 종류가 많지 않다. 각 발생 도메인에 편입하면 해당 도메인 FR·화면·권한 설계와 자연스럽게 함께 진행할 수 있어 설계 단계 작업 순서(도메인별 순차 진행 원칙)와도 맞는다.

### 영향

- PRD DOM-04에 FR-PLAN-06, DOM-22에 FR-RISK-04 신규 추가(FR-RISK-04는 BMD-0018에 따라 MVP-Extended).
- 설계 단계 ERD에 알림 관련 테이블(가칭 `notification_log` 또는 도메인별 내장 컬럼) 반영 필요 여부는 Work Item 1에서 결정.
- 향후 알림 종류가 늘어나 공통화가 필요해지면 이 ADR을 Superseded 처리하고 별도 알림 도메인 ADR을 새로 만든다.

### 관련 소스 갱신

- [ ] PRD DOM-04에 FR-PLAN-06, DOM-22에 FR-RISK-04 추가
- [x] 기술 결정 로그(ADR-0016 영향 항목에 상호 참조 추가)
- [ ] 설계 단계 ERD에 알림 저장 구조 반영(Work Item 1)

### 검증 방법

work_plan 예정일이 지나고 work_log가 없는 경우 담당 작업자에게 알림이 발생하는지, risk_level이 임계값 이상인 market_risk_log 등록 시 담당자에게 알림이 발생하는지 확인한다.

## ADR-0053. 장비비 세부 비용항목 코드 5종 확정 (감가상각비/연료비/수리비/보험료/임차료)

- **상태**: Accepted
- **결정일**: 2026-09-28
- **결정자**: 프로젝트 의사결정권자 확인 필요
- **관련 소스**: `docs/DECISIONS.md`, 설계 단계 Task 4-A(화면 설계, DOM-08 검토)
- **관련 ADR**: ADR-0029(비용항목 코드 14개 확정, 부분 보강), ADR-0033(COST_CATEGORY_CODE 6종), ADR-0012(비용 계산·배분 모델)

### 문맥

Task 4-A(화면 설계) 진행 중 DOM-08(장비 관리)에 전용 화면이 없는 것이 적절한지 재검토하다가, FR-EQUIP-03
("보유 장비의 감가상각·연료비·수리비·보험료를 임차 장비의 임차료와 구분하여 집계할 수 있어야 한다")이
현재 스키마로 충족되지 않음을 발견했다. ADR-0029가 확정한 비용항목 코드 14개에는 `EQUIPMENT_COST`(장비비)
하나만 있어 장비비 내부를 감가상각/연료비/수리비/보험료/임차료로 나눠 볼 방법이 없었다. `equipment_usage`
테이블에도 `total_cost_amount` 한 컬럼만 있을 뿐 비용 구성요소별 컬럼은 없다(Task 1 DDL 확인 완료).

### 결정

- `EQUIPMENT_COST`를 새 대분류로 대체하거나 `equipment_usage`에 컬럼을 추가하지 않는다. 대신 Task
  1이 이미 만든 `code_detail.parent_detail_id` 자기참조 구조를 그대로 활용해, `EQUIPMENT_COST`
  상세코드 아래에 5개의 하위 상세코드를 추가한다(3단계 깊이 — code_category(대분류) → code_detail
  `EQUIPMENT_COST`(14개 항목 중 하나) → code_detail 하위 5종).
  ```text
  DEPRECIATION_COST(감가상각비), FUEL_COST(연료비), REPAIR_COST(수리비),
  INSURANCE_COST(보험료), EQUIPMENT_RENTAL_COST(임차료)
  ```
- 이 5종은 `cost_log.cost_detail_code_id`에 직접 들어가며(부모인 `EQUIPMENT_COST` 자체는 집계용
  상위 분류로만 쓰이고 개별 비용 기록에는 하위 5종을 사용한다), `equipment_usage.total_cost_amount`는
  건드리지 않는다 — 그 컬럼은 사용시간 기반 변동비(장비 사용 이벤트당 비용)만 담당하고, 감가상각비 등
  주기적·고정적 비용은 `POST /cost-logs`(수기 등록, DOM-09)를 통해 별도로 기록된다.
- ADR-0029의 14개 목록 자체는 변경하지 않는다 — `EQUIPMENT_COST`가 이 5종의 상위 분류로 유지된다.

### 결정 이유

Task 1의 `code_detail` 설계가 이미 임의 깊이의 자기참조 계층을 지원하므로, 스키마 변경이나 ADR-0029
재개정 없이 하위 상세코드 추가만으로 FR-EQUIP-03을 충족할 수 있다. `equipment_usage`에 컬럼을 추가하는
대안(사용 이벤트마다 4개 비용을 나눠 입력)은 현장 작업자에게 현실적이지 않다 — 감가상각비 등은 사용
1건마다 계산하는 게 아니라 월/분기 단위로 한 번 계상하는 성격의 비용이기 때문이다.

### 영향

- DOM-08 전용 화면(`SCR-EQUIP-01`, Task 4-A)이 `GET /equipment/cost-summary`를 장비 단위로 조회할 때
  이 5종 상세코드로 비용을 분해해 보여준다.
- Task 3-A API 명세의 `/equipment/cost-summary`에 `equipment_code_id`/기간 그룹핑 파라미터 추가 필요
  (Task 4-A 검토에서 확인, API 명세 v1.2에 반영).
- `code_detail` Seed 데이터 작성 시(구현 단계) `EQUIPMENT_COST`를 부모로 하는 이 5개 행을 포함해야 한다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [ ] Task 3-A API 명세 `/equipment/cost-summary` 파라미터 보강(설계 단계에서 반영 완료 예정)
- [ ] `code_detail` Seed 데이터 작성 시 반영(구현 단계)

### 검증 방법

장비 사용이력·비용 현황 화면(`SCR-EQUIP-01`)에서 특정 장비의 비용을 조회했을 때 감가상각비·연료비·
수리비·보험료(보유 장비)와 임차료(임차 장비)가 서로 다른 항목으로 분리되어 표시되는지, `EQUIPMENT_COST`
합계가 5개 하위 항목의 합과 일치하는지 확인한다.

## ADR-0054. MVP-Core 기록 데이터의 정정·취소 정책 (물리삭제 금지, 3가지 정정 패턴)

- **상태**: Accepted
- **결정일**: 2026-09-28
- **결정자**: 프로젝트 의사결정권자(2026-09-28 승인, 2026-09-29 Extended 확장 승인, 확정 건 취소 권한·초과입금 처리 방식 회신 반영. 같은 날 2차 회신으로 정산확정 역할에 ACCOUNT_MANAGER 추가, 자재·인력·장비 사용기록 정정과 공동비용 재배분을 범위에 추가)
- **관련 소스**: `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.2.md`, `database/ddl/001_create_tables.sql`, 설계 단계 Task 4-A(와이어프레임 CRUD 검토, 2026-09-28)
- **관련 ADR/BMD**: ADR-0019(삭제 제한·비활성/취소 대체 원칙 — 이 ADR은 그 원칙의 기록별 구체 규칙이다), ADR-0057(2026-09-30: '취소'를 모든 행 데이터로 확장 — 이 ADR의 패턴 B 기록도 취소 가능해짐), ADR-0040(Permission 명명), ADR-0003·ADR-0014(판매/정산/입금 분리 이벤트 모델), BMD-0017(판매확정자≠정산확정자), ADR-0031(업무상태 제한), FR-AUTH-20~22(월/시즌 마감·재오픈), FR-WORK-06/07(작업일지 정정이력)

### 문맥

Task 4-A 와이어프레임 검토에서 화면별 수정·삭제 버튼이 없다는 지적이 나왔다. 원인을 추적한 결과, API 명세
v1.2는 ADR-0019(삭제는 원칙적으로 제한, 비활성화·취소로 대체)에 따라 업무 기록의 DELETE 엔드포인트를 두지
않았지만(유일한 DELETE는 본인 기기의 푸시 구독 해제 `/me/push-subscriptions`), 그 "대체 수단"인 취소·수정
경로가 아래 기록에는 정의되지 않았다. 이 상태로는 현장에서 잘못 입력한 값을 고칠 방법이 없다.

| 기록 | 테이블 | 현재 API | 오입력 시 영향 |
|---|---|---|---|
| 판매기록 | `sales_log` | 등록·조회·확정만 | 확정 전(PENDING)인데도 수량·단가 정정 불가 → 잔여 판매가능수량·손익 왜곡 |
| 정산기록 | `settlement_log` | 등록만 | 수수료 오입력 시 정정 불가 → 미수금 왜곡 |
| 입금기록 | `payment_log` | 등록만 | 입금액 오입력 시 미수금 왜곡 |
| 비용기록(수기) | `cost_log` | 등록·조회만 | 금액 오입력 시 손익 왜곡 |
| 수확기록 | `harvest_log` | 등록·조회만 | 수확량 오입력이 판매가능수량 한도(FR-SALE-06)에 그대로 반영 |
| 인력 표준단가 | `labor_rate_standard` | 등록·조회만 | 단가 변경 이력 관리 불가 |
| 사용자 초대 | `farm_business_invitation` | 발송·수락만 | 잘못 보낸 초대를 회수할 방법 없음 |
| 자재·인력·장비 사용 (2차 추가) | `input_usage`/`labor_usage`/`equipment_usage` | 등록·조회만 | 수량·시간·단가 오입력 시 여기서 자동 생성된 직접비(`cost_log` DIRECT)와 자재 재고차감(`material_stock_txn` USAGE_DEDUCTION)까지 틀어지지만 고칠 경로가 없음 |
| 공동비용 배분 (2차 추가) | `cost_log`(ALLOCATED) | 배분 등록만 | 배분 결과 N개 행 중 한 행만 고치면 배분 합계가 깨지고, 어떤 행들이 같은 배분에서 나왔는지 식별할 컬럼도 없음 |

한편 기준코드(`is_active`/DEPRECATED), 작형(실패·취소 상태 유지), 작업일지(`work_log_history` 정정이력),
자재재고(`ADJUSTMENT` 거래)는 이미 "삭제 대신 상태·이력으로 정정"하는 방식이 정해져 있다. 이번 결정은 이
원칙을 나머지 기록에 일관되게 확장한다.

### 고려한 선택지

1. 물리삭제(DELETE) 허용 — 단순하지만 판매·정산·손익의 감사추적이 끊기고, 이미 확정된 금액이 흔적 없이 사라질 수 있다.
2. 모든 정정을 역분개(음수 보정 행 추가)로 처리 — 회계적으로 엄격하지만 농가 사용자에게 "마이너스 행"은 이해하기 어렵고 화면이 복잡해진다.
3. 기록 성격에 따라 3가지 패턴을 나눠 적용하고, 물리삭제는 전면 금지 — **채택**.

### 결정

**원칙**: MVP-Core의 업무 기록은 물리삭제하지 않는다(ADR-0019, API에 업무 기록 DELETE 엔드포인트를 두지 않는다). 모든 정정은
아래 3가지 패턴 중 하나로 처리하며, 마감된 기간(FR-AUTH-20/21)의 기록은 어떤 패턴으로도 바꿀 수 없다
(`409`). 마감된 기록을 고치려면 기존 재오픈 절차(FR-AUTH-22)를 먼저 거친다.

**패턴 A — 상태 취소** (상태 컬럼이 있는 기록)

| 기록 | 취소 가능 조건 | 취소 권한 |
|---|---|---|
| `sales_log` | PENDING → CANCELLED<br>CONFIRMED → CANCELLED: 연결된 `settlement_log`가 CONFIRMED가 아닐 때만 | PENDING: 등록자 본인 또는 `SALES_CONFIRM` 보유자<br>CONFIRMED: `SALES_CANCEL` 보유자(FARM_OWNER만), 사유 필수 |
| `settlement_log` | PENDING → CANCELLED<br>CONFIRMED → CANCELLED: 연결된 `payment_log`가 0건일 때만 | PENDING: `SETTLEMENT_CONFIRM` 보유자<br>CONFIRMED: `SETTLEMENT_CANCEL` 보유자(FARM_OWNER만), 사유 필수 |
| `farm_business_invitation` | PENDING → CANCELLED | 초대 발송 권한(`ACCOUNT_INVITE`) 보유자 |

- **확정과 확정취소의 권한을 분리한다**(2026-09-28 회신): 판매확정(`SALES_CONFIRM`)은 FARM_OWNER와 SALES_MANAGER,
  정산확정(`SETTLEMENT_CONFIRM`)은 FARM_OWNER·SALES_MANAGER·ACCOUNT_MANAGER가 할 수 있다(ACCOUNT_MANAGER는
  2차 회신으로 추가 — PRD FR-SETTLE-01의 "회계 담당자"와 ADR-0031의 겸직 예시에 부합). 이미 확정된 판매·정산의 취소는 FARM_OWNER만 할 수 있으며, 이를 위해
  ADR-0040 명명규칙에 따른 Permission 코드 `SALES_CANCEL`·`SETTLEMENT_CANCEL`을 신설해 FARM_OWNER에게만 배정한다.
  BMD-0017(같은 판매 건의 판매확정자 ≠ 정산확정자)은 그대로 적용된다.
- 취소된 판매는 잔여 판매가능수량 계산과 손익 집계에서 제외한다.
- 취소는 되돌릴 수 없다. 다시 필요하면 새로 등록한다.

**패턴 B — 마감 전 수정 + 감사이력** (상태 없는 사건 기록)

| 기록 | 수정 가능 필드 | 추가 검증 |
|---|---|---|
| `sales_log` (PENDING일 때만) | sold_qty, unit_price_amount, buyer_name, sales_channel, sold_at | sold_qty는 잔여 판매가능수량 이하(FR-SALE-06) |
| `payment_log` | paid_amount, paid_at, payment_method | Σ입금액이 정산금액을 넘으면 **저장은 허용하고 경고만** 반환하며, 초과 사실을 `audit_log`에 기록한다(2026-09-28 회신). 등록(POST)에도 같은 규칙을 적용한다 |
| `cost_log` (수기 등록분만: `source_table IS NULL`) | cost_detail_code_id, amount, incurred_date | 자재·인력·장비 사용에서 자동 생성된 행(DIRECT)은 직접 수정 불가 — 원천 기록을 고쳐야 한다 |
| `harvest_log` | 수확일, 원물·건조·가공·판매가능·비판매 수량, 수분율 | raw_harvest_qty > 0 유지(FR-HARV-04). 판매가능수량 감소로 기존 판매량이 한도를 넘게 되면 `409` |
| `input_usage` (2차 추가) | quantity, unit, unit_price_type, unit_price_amount | 서버가 total_cost_amount를 재계산하고, 연결된 `cost_log`(source_table='input_usage') 금액과 `material_stock_txn` USAGE_DEDUCTION 수량을 같은 트랜잭션에서 함께 갱신 |
| `labor_usage` (2차 추가) | labor_type, paid_yn, work_hours, work_days, unit_rate_amount | 서버가 현금/경영원가(cash/management_cost_amount)를 재계산하고 연결된 `cost_log`를 함께 갱신 |
| `equipment_usage` (2차 추가) | ownership_type, usage_hours, usage_area_m2, rate_basis, unit_rate_amount | 서버가 total_cost_amount를 재계산하고 연결된 `cost_log`를 함께 갱신 |

- 모든 수정은 사유(`reason`) 입력을 필수로 하고, 변경 전/후 값을 기존 `audit_log`(before_value/after_value JSONB)에 기록한다.
- 이 기록들에 연결된 `profit_summary`는 기존 자동 재계산 규칙(API 명세 v1.2 DOM-18)에 따라 즉시 갱신된다.
- 사용 기록(자재·인력·장비)의 수정 권한은 상위 작업일지 수정 규칙을 그대로 따른다(FR-WORK-06/07): 관리자는 농장
  범위 전체, FIELD_WORKER는 본인이 작성한 작업일지의 사용 기록만. 자재 품목 자체를 잘못 고른 경우처럼 행을
  "없애야" 하는 정정은 수량(또는 시간)을 0으로 정정하고 올바른 행을 새로 추가한다 — 행은 남고 비용은 0이 된다.

**패턴 B' — 공동비용 배분 단위 재배분** (2차 추가)

- 배분으로 생성된 `cost_log`(ALLOCATED) 행은 개별 수정할 수 없고, **배분 1건 단위로만** 다시 계산한다. 배분
  총액·배분기준·대상 작형 목록을 새로 받으면 서버가 같은 배분에 속한 모든 행을 한 트랜잭션에서 재계산한다.
  대상에서 빠진 작형의 행은 금액 0으로 정정해 남기고(삭제하지 않음), 새로 추가된 작형은 행을 추가한다.
- 대상 작형 중 하나라도 마감되어 있으면 재배분 전체를 거부한다(`409`) — 일부만 바뀌어 합계가 깨지는 것을 막는다.
- 같은 배분에 속한 행을 식별하기 위해 `cost_log`에 배분 묶음 식별자 컬럼이 필요하다(DDL 변경, 아래 영향 참고).

**패턴 C — 유효기간 버전관리** (기준값 성격)

- `labor_rate_standard`: 기존 단가 행을 수정하지 않는다. 새 단가를 새 행(effective_start_date)으로 등록하면,
  서버가 직전 행의 effective_end_date를 자동으로 닫는다. 이미 작업일지 인건비 계산에 쓰인 과거 단가는 그대로 보존된다.

**[2026-09-29 확장] MVP-Extended 기록 적용** (Task 3-B 검토, 사용자 승인)

위 원칙(물리삭제 금지, 마감 후 `409`, 사유 필수 + `audit_log`)을 Extended 기록에도 적용한다. 공통 규칙 FR-AUTH-25가
이미 "업무 기록의 모든 정정·취소"를 다루므로 Extended용 FR은 따로 추가하지 않는다.

| 기록 | 패턴 | 규칙 |
|---|---|---|
| `growth_observation`, `pest_disease_log`, `disaster_log`, `market_risk_log` | B | 마감 전 수정. FIELD_WORKER는 본인 작성분만(FR-WORK-07과 같은 소유자 검증), 관리자는 농장 범위 전체 |
| `quality_test` 측정값(검사일·수분율·불량률·상품률·완전미율) | B | 등급(공식/거래처)은 이 경로로 바꿀 수 없고 FR-QUAL-04 변경요청→승인 흐름으로만 바꾼다(ADR-0056) |
| `storage_lot` 속성(lot_code·location) | B | 수량(initial_qty)은 입고 당시 기록이라 수정하지 않는다. 잔량 정정은 `inventory_txn` ADJUSTMENT로만 |
| `inventory_txn` | 불변 | 잘못 기록한 사건은 ADJUSTMENT(사유 필수)로 상쇄한다. 승인대기 DISPOSAL은 반려(REJECTED)할 수 있다(ADR-0056) |
| `data_source_registry` | B | Extended API의 PATCH(감사이력 포함) |

**[2026-09-29 확장] 저장로트 배분판매(FR-SALE-03)의 출고·정정·취소**

- **출고 시점**: 판매 **등록(PENDING) 시점**에 로트별 `inventory_txn`(OUTBOUND)을 기록해 재고를 확보한다. 확정 시점에
  출고하면 대기 중에 같은 재고가 중복 판매될 수 있기 때문이다. 출고 행은 `related_sales_log_id`로 판매 건과 연결한다.
- **PENDING 판매 수정**: 서버가 로트별 배분량 차이를 계산해 `sales_lot_allocation.allocated_qty`를 갱신(빠진 로트는 0,
  행은 남김)하고, 차이만큼 OUTBOUND(추가 출고) 또는 ADJUSTMENT(+, 복원) 행을 `related_sales_log_id`와 함께 기록한다.
- **판매 취소**(위 패턴 A 규칙 그대로): 서버가 배분된 로트마다 ADJUSTMENT(+) 행을 자동 기록해 재고를 복원한다.
  `sales_lot_allocation` 행은 이력으로 남는다.

### 결정 이유

- 판매·정산·입금·손익은 분리승인(BMD-0017)과 미수금 추적(ADR-0014)의 근거 데이터이므로, 삭제가 가능하면
  "누가 언제 무엇을 없앴는지"를 증명할 수 없다.
- 이미 상태 컬럼(`approval_status`의 CANCELLED)과 범용 `audit_log` 테이블이 DDL에 있어서, 패턴 A·B는
  대부분 기존 스키마로 구현할 수 있다.
- 역분개를 전면 적용하지 않은 것은 사용자 부담 때문이다. 대신 마감 잠금 + 감사이력으로 추적성을 확보한다.

### 영향

- **API 명세 v1.3**: 아래 엔드포인트 추가(2차 회신분 포함).
  - `POST /sales-logs/{id}/cancel`, `PATCH /sales-logs/{id}`
  - `POST /settlements/{id}/cancel`, `PATCH /payments/{id}`
  - `PATCH /cost-logs/{id}`, `PATCH /harvest-logs/{id}`
  - `POST /invitations/{id}/cancel`
  - `labor_rate_standard`는 기존 등록 API에 직전 행 자동 종료 동작만 추가
  - (2차) `PATCH /material-usages/{id}`, `PATCH /labor-usages/{id}`, `PATCH /equipment-usages/{id}`
  - (2차) `PUT /cost-logs/allocations/{allocation_group_id}` — 아래 DDL 2번에 의존(반영 완료)
- **DDL** (Task 0 규칙에 따라 개요 → 승인 → SQL 2단계):
  1. `farm_business_invitation.status` CHECK에 `'CANCELLED'` 추가 — 2026-09-28 승인·반영·실DB 검증 완료.
  2. (2차) `cost_log`에 배분 묶음 식별자 `allocation_group_id UUID NULL` 추가 + 인덱스 — 2026-09-29 승인·반영·실DB 검증 완료.
- **Permission 매핑표 v1.3**: `SALES_CANCEL`·`SETTLEMENT_CANCEL` 신설(FARM_OWNER 전용), 역할 배정 명시 —
  `SALES_CONFIRM`=FARM_OWNER·SALES_MANAGER, `SETTLEMENT_CONFIRM`=FARM_OWNER·SALES_MANAGER·ACCOUNT_MANAGER.
  사용 기록 정정은 `MATERIAL_CREATE`/`LABOR_CREATE`/`EQUIPMENT_CREATE`, 재배분은 `COST_CREATE`를 재사용한다. 나머지 수정은 각 도메인의 기존 `*_CREATE`
  코드를 재사용한다(등록 권한자가 마감 전 정정). 인력 표준단가는 기존 `LABOR_MANAGE`, 초대 회수는 `ACCOUNT_INVITE`.
- **화면설계명세서 v1.1 / 와이어프레임**: 화면별 CRUD 매트릭스에 "삭제" 대신 취소/수정/새 단가 등록을
  표기하고, 행 단위 작업 버튼·취소 확인창·마감 잠금 비활성 상태를 반영한다.

### 관련 소스 갱신

- [x] 기술 결정 로그(2026-09-28 Accepted)
- [x] API 명세 MVP-Core v1.3
- [x] DDL 1: `farm_business_invitation.status` CHECK 보강(실 PostgreSQL 반영·검증 완료)
- [x] DDL 2: `cost_log.allocation_group_id`(2026-09-29 실 PostgreSQL 반영·검증 완료)
- [x] Permission 매핑표 v1.3
- [x] PRD v1.15: FR 12건 추가(FR-MATERIAL-07, FR-LABOR-05/06, FR-EQUIP-07, FR-COST-08/09, FR-HARV-05,
  FR-SALE-07, FR-SETTLE-05/06, FR-AUTH-24/25)
- [ ] 화면설계명세서 v1.1 CRUD 매트릭스 / 와이어프레임

### 검증 방법

- 판매 PENDING 건을 수정·취소한 뒤 잔여 판매가능수량과 손익이 즉시 반영되는지 확인한다.
- CONFIRMED 정산이 있는 판매를 취소하려 하면 차단되는지 확인한다.
- 마감된 기간의 비용·수확·입금 기록을 수정하려 하면 `409`가 반환되는지 확인한다.
- SALES_MANAGER·ACCOUNT_MANAGER가 확정된 판매·정산을 취소하려 하면 `403`이 반환되는지 확인한다.
- 자재 사용 수량을 정정하면 해당 `cost_log` 금액과 재고 차감 수량이 함께 바뀌는지 확인한다.
- 공동비용을 재배분하면 같은 배분의 모든 행이 한 번에 바뀌고 합계가 새 배분 총액과 일치하는지 확인한다.
- 입금 합계가 정산금액을 넘는 입금을 저장하면 저장은 되고 경고가 반환되며 `audit_log`에 초과 기록이 남는지 확인한다.
- 모든 수정·취소 건에 대해 `audit_log`에 사유와 변경 전/후 값이 남는지 확인한다.

## ADR-0055. Extended 손익·판매 연계 규칙 (손실 요인 표시, 판매 모델 공존, 품질등급별 판매단가)

- **상태**: Accepted
- **결정일**: 2026-09-29
- **결정자**: 프로젝트 의사결정권자(Task 3-B 검토 권장안 승인, 2026-09-29)
- **관련 소스**: `docs/design/영농경영플랫폼_API명세_MVP-Extended_v1.1.md`, `database/ddl/001_create_tables.sql`
- **관련 ADR/BMD**: ADR-0011(수량 기준), ADR-0013(품질등급·판매단가), ADR-0014(감모·폐기 손익 반영), ADR-0003(저장·판매 분리), BMD-0018(Core/Extended)

### 문맥

Task 3-B(Extended API 명세)에서 "수확→품질→저장→판매→정산→손익" 확장 경로를 점검한 결과 두 곳이 끊겨 있었다.
① ADR-0014는 감모·폐기를 "폐기손실로 손익에 반영"하라고 했으나 금액 환산 기준과 반영 위치가 없고, 재해 추정손실
(FR-DISASTER-02)도 같은 문제가 있었다. ② ADR-0013은 "판매단가는 품질등급별로 기록"하라고 했으나 `sales_log`에
품질등급 컬럼이 없었다. 또한 Core 직접차감 판매(FR-SALE-06)와 로트 배분 판매(FR-SALE-03)가 한 서비스에 공존하는
기준, 상품화율·불량률의 기준 출처(수확기록 계산값 vs 품질검사 저장값)가 정해지지 않았다.

### 결정

1. **손실은 순이익에 다시 빼지 않고 "손실 요인"으로 따로 보여준다.**
   - 저장손실액 = (LOSS + 승인된 DISPOSAL 수량) × 작형의 kg당 생산원가(총비용 ÷ Σ판매가능수량).
   - 재해손실 = `disaster_log.estimated_loss_amount` 합계, 추정치임을 표시한다.
   - 손익 조회 응답에 `loss_factors`로 포함하고 `net_profit_amount` 계산에는 넣지 않는다. `profit_summary`에 컬럼을
     추가하지 않고 조회 시 계산한다.
   - ADR-0014의 "손익에 반영"은 이 방식(손익 화면에서 손실 원인으로 드러냄)으로 구체화한다. ADR-0014는 유효하다.
2. **판매 모델은 작형 단위로 정한다.** 작형에 `storage_lot`이 1건이라도 있으면 그 작형의 신규 판매는 로트 배분
   (FR-SALE-03)이 필수이고, 없으면 Core 직접차감(FR-SALE-06)이다.
   - 저장 입고 한도 = Σ판매가능수량 − 이미 Core 방식으로 판매된 수량(취소 제외). 작형이 중간에 로트 방식으로
     바뀌어도 수량이 이중으로 잡히지 않는다.
3. **품질등급별 판매단가**: `sales_log.quality_grade_detail_id`(선택)를 추가한다. Core 판매에서는 비워 둔다.
4. **상품화율·불량률의 KPI 기준 출처는 `harvest_log`다** — 상품화율 = Σmarketable_qty ÷ Σraw_harvest_qty,
   불량률 = Σnon_marketable_qty ÷ Σraw_harvest_qty(분모는 원물). `quality_test`의 marketable_rate·defect_rate는
   "검사 표본 기준" 값으로 따로 부르고 KPI에 쓰지 않는다.

### 결정 이유

- ADR-0011은 손익의 수량 기준을 판매가능수량 또는 실제 판매수량으로 정했다. 감모·폐기된 물량은 팔리지 않았으므로 그
  영향은 이미 매출 감소로 순이익에 들어가 있다. 손실액을 한 번 더 빼면 이중 차감이다. 재해 손실액은 추정치라 현금
  기준 손익에 섞으면 안 된다.
- 한 작형 안에서 두 판매 모델을 섞으면 판매가능수량 계산이 두 갈래가 되어 초과판매를 막을 수 없다.
- 수확기록은 모든 작형에 있고 품질검사는 선택이므로, 모든 작형에서 계산 가능한 쪽을 KPI 기준으로 삼는다.

### 영향

- DDL: `sales_log.quality_grade_detail_id` 추가.
- Extended API v1.1: Core `GET /crop-cycles/{id}/profit-summary` 응답에 `loss_factors` 추가(Extended 활성 시), 판매 모드 판단, 입고 한도 계산.
- 화면: 손익 상세(SCR-PROFIT-01)에 손실 요인 영역이 필요하다(Task 4-B에서 반영).

### 관련 소스 갱신

- [x] 기술 결정 로그
- [x] DDL
- [x] Extended API 명세 v1.1
- [ ] 화면 설계(Task 4-B)

### 검증 방법

- 폐기 승인 후 손익 조회 시 순이익은 그대로이고 `loss_factors.storage_loss_amount`만 늘어나는지 확인한다.
- 저장 로트가 있는 작형에서 로트 배분 없이 판매를 등록하면 `422`가 반환되는지 확인한다.
- Core 방식으로 일부 판매된 작형에 저장 입고 시 남은 판매가능수량을 넘으면 `409`가 반환되는지 확인한다.

## ADR-0056. Extended 입력·승인 규칙

- **상태**: Accepted
- **결정일**: 2026-09-29
- **결정자**: 프로젝트 의사결정권자(Task 3-B 검토 권장안 승인, 2026-09-29. 재해 손실추정액 입력 주체는 Task 4-B 화면 목록 검토에서 추가 승인)
- **관련 소스**: `docs/design/영농경영플랫폼_API명세_MVP-Extended_v1.1.md`, `docs/design/영농경영플랫폼_Permission매핑표_v1.5.docx`, `database/ddl/001_create_tables.sql`
- **관련 ADR/BMD**: ADR-0002(외부데이터 라이선스), ADR-0013(등급변경 승인), ADR-0014(폐기 증빙·승인), ADR-0016(시장위험), ADR-0040(Permission 명명), BMD-0014(AI 조언 참고용), BMD-0017(분리승인 원칙)

### 문맥

Task 3-B에서 Extended FR을 테이블과 1:1로 대응시키는 과정에서 입력 규칙과 승인 주체가 정해지지 않은 항목,
그리고 표현할 컬럼이 없는 항목이 발견되었다(Extended API v1.0 §11).

### 결정

| 항목 | 결정 |
|---|---|
| 생육조사 필수값(FR-GROW-03) | 필수 = 작형·조사일·생육단계 + **측정값 최소 1개**. 생육단계별 필수 항목(예: 출수기의 출수일)은 현장 검증 전까지 `TODO: FIELD_VALIDATION_REQUIRED`로 두고 강제하지 않는다. **[2026-10-05 갱신] ADR-0078(제안안 채택)로 대체되어 단계별 필수 항목을 강제한다.** |
| 생육·병해충 사진(FR-GROW-01, FR-PEST-01) | 새 테이블 `observation_photo` — `growth_observation_id`·`pest_log_id` 중 정확히 하나만 값을 가진다(FK 유지) |
| 병해충 발생정도(FR-PEST-01) | LOW/MEDIUM/HIGH 3단계(시장위험 등급과 같은 체계) |
| AI 조언 검토상태 변경(FR-PEST-03) | Permission `PEST_DISEASE_APPROVE` 신설, FARM_OWNER·FARM_MANAGER에 배정. CONSULTANT에는 배정하지 않는다 |
| 완전미율(FR-QUAL-01) | `quality_test.whole_grain_rate` 추가 |
| 품질등급 변경(FR-QUAL-04) | `quality_test_history`에 등급구분(OFFICIAL/BUYER)·변경 전후 등급 FK·사유·승인상태(PENDING/APPROVED/REJECTED)·승인자·승인일시 추가. 승인되어야 `quality_test`의 등급이 바뀐다. **[2026-09-30 보강] 변경을 요청한 사람은 그 요청을 승인할 수 없다**(폐기 승인과 동일, ADR-0057) |
| 재고 이동(FR-STORE-02) | `inventory_txn.counterpart_storage_lot_id` 추가. 이동 1건 = 출발 로트(−)와 도착 로트(+) 두 행을 한 트랜잭션으로 기록 |
| 폐기 승인(FR-STORE-04) | `inventory_txn.approval_status`(DISPOSAL만, PENDING/APPROVED/REJECTED). 승인 역할 FARM_OWNER·FARM_MANAGER(`STORAGE_APPROVE`). **폐기를 등록한 사람은 자기 폐기를 승인할 수 없다.** 승인 전 폐기량은 잔량에서 빼지 않는다 |
| 시장위험 등급(FR-RISK-01) | MVP에서는 사용자가 선택한다. 시스템은 시장가와 원가·목표가의 차이를 참고값으로만 보여준다 |
| 외부데이터 추적(FR-DATASRC-02) | `data_source_registry.review_status` 추가, `market_risk_log.price_source_id`·`weather_data.source_id` FK 추가(기존 텍스트 컬럼은 유지) |
| 재해 손실추정액 입력(FR-DISASTER-01) **[2026-09-29 Task 4-B 추가]** | 현장 작업자(모바일)는 재해유형·기간·피해면적·사진만 입력한다. `estimated_loss_amount`는 FARM_OWNER·FARM_MANAGER가 PC에서 입력한다. FIELD_WORKER가 금액을 보내면 `422`. 처음 입력(값 없음→값)은 사유 없이 가능하고, 이미 입력된 금액을 바꾸는 것은 정정(사유 필수, ADR-0054 확장)이다 |

### 결정 이유

- 필수값·발생정도는 현장 입력 검증(FR-GROW-03, FR-PEST-01)에 필요한 최소 규칙만 정하고, 정량 기준은 FR-QUAL-06과 같은 방식으로 현장 검증 대상으로 남긴다.
- 폐기 자기승인 금지는 판매확정자와 정산확정자를 분리한 BMD-0017과 같은 취지다 — 손실 처리를 한 사람이 혼자 완결하지 못하게 한다.
- 승인 전 폐기량을 잔량에서 빼면 반려 시 되돌리는 규칙이 추가로 필요하다. 승인 시점에 반영하면 반려는 상태 변경만으로 끝난다.
- 시장가격 자동수집이 POST-MVP(FR-RISK-03)라 입력값 기반 자동 판정은 신뢰할 수 없다.
- 재해 손실추정액: FR-DISASTER-01은 현장 작업자도 손실추정을 기록한다고 했지만, FR-AUTH-04는 현장 작업자에게 금액을 노출하지 않는다. 입력은 가능한데 조회는 불가능한 상태를 없애기 위해 금액 입력을 관리자로 옮겼다.
- 외부데이터 사용처가 레지스트리를 참조해야 "이 데이터의 출처와 라이선스 상태"를 표시할 수 있다(ADR-0002).

### 영향

- DDL: `observation_photo` 신설, `quality_test`·`quality_test_history`·`inventory_txn`·`pest_disease_log`·`data_source_registry`·`market_risk_log`·`weather_data` 컬럼·제약 추가.
- Permission 매핑표 v1.5: `PEST_DISEASE_APPROVE` 신설.
- PRD: FR-GROW-03·FR-PEST-01·FR-STORE-04 문구 보강(v1.16), FR-DISASTER-01 문구 보강(v1.17).

### 관련 소스 갱신

- [x] 기술 결정 로그
- [x] DDL
- [x] Permission 매핑표 v1.5
- [x] Extended API 명세 v1.1
- [x] PRD v1.16, v1.17(FR-DISASTER-01)
- [x] Extended API 명세 v1.2(재해 손실추정액 입력 주체)

### 검증 방법

- 폐기 등록자가 같은 건을 승인하면 `403`, 다른 FARM_MANAGER가 승인하면 잔량이 그때 줄어드는지 확인한다.
- 사진 행이 두 대상 모두에 연결되거나 어디에도 연결되지 않으면 DB가 거부하는지 확인한다.
- 등급 변경 요청이 승인 전에는 `quality_test`의 등급을 바꾸지 않는지 확인한다.

## ADR-0057. 행 단위 CRUD 버튼 표준과 취소(D) 처리 규칙

- **상태**: Accepted (1항 부분 Superseded by ADR-0061 — 행 버튼 배치와 D 라벨 규칙만 대체, 2~5항 유지)
- **결정일**: 2026-09-30
- **결정자**: 프로젝트 의사결정권자(Task 4-B 확인사항 회신: "Core 및 Extended 화면의 행 데이터는 C 생성, R 조회, U 수정, D 취소 버튼으로 처리")
- **관련 소스**: `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.5.md`, `docs/design/영농경영플랫폼_API명세_MVP-Extended_v1.3.md`, `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.2.docx`, `docs/design/영농경영플랫폼_화면설계명세서_MVP-Extended_v1.1.docx`
- **관련 ADR**: ADR-0019(삭제 제한), ADR-0054(정정·취소 정책 — 이 ADR이 "취소" 적용 범위를 모든 행 데이터로 넓힌다), ADR-0043(마감 잠금)

### 문맥

ADR-0054는 상태 컬럼이 있는 기록(판매·정산·초대)만 "취소"를 두고, 나머지는 마감 전 수정으로 처리하게 했다. 사용자는
화면의 모든 행 데이터에 대해 생성·조회·수정·취소 버튼을 일관되게 제공하도록 지시했다. 확인해 보니 행으로 표시되는
테이블 중 13개(`crop_master`, `field`, `field_lease_contract`, `work_log`, `cost_log`, `harvest_log`, `payment_log`,
`growth_observation`, `pest_disease_log`, `disaster_log`, `quality_test`, `storage_lot`, `market_risk_log`)에는 취소를
표현할 컬럼이 없다.

### 결정

1. **버튼 표준**: 행 데이터를 보여주는 화면은 목록 상단에 **생성(C)**, 각 행에 **조회(R)·수정(U)·취소(D)** 버튼을 둔다.
   - 해당 동작이 불가능한 행/역할/상태에서는 버튼을 숨기지 않고 **비활성 + 사유 툴팁**으로 보여준다(예: 확정된 정산은
     "취소 후 재등록"). 단, 권한 자체가 없는 역할에는 버튼을 숨긴다.
   - 집계·이력·알림처럼 사용자가 만든 업무 기록이 아닌 행은 조회(R)만 둔다.
   - 물리삭제는 여전히 없다(ADR-0019). **D 버튼의 라벨은 "취소"** 로 통일하고, 실제 처리 방식은 아래 표를 따른다.
2. **취소(D) 처리 방식**

| 구분 | 대상 | 취소 시 처리 | 스키마 |
|---|---|---|---|
| 상태 취소 | `sales_log`, `settlement_log`, `farm_business_invitation`, `crop_cycle`, `work_plan` | 상태를 CANCELLED로 전환 | 기존 컬럼 |
| 비활성화 | `code_detail`, `work_code`(is_active=false), `crop_variety`(DEPRECATED), `data_source_registry`(PROHIBITED) | 사용 중지 — 신규 선택 목록에서 제외, 과거 기록은 유지 | 기존 컬럼 |
| 적용 종료·회수 | `labor_rate_standard`(effective_end_date=오늘), `user_farm_role`(revoked_at) | 이후 적용 중지 | 기존 컬럼 |
| 상쇄 기록 | `material_stock_txn`, `inventory_txn` | 반대 방향 ADJUSTMENT 행 기록 | 기존 컬럼 |
| 승인 반려 | `quality_test_history`, 승인대기 DISPOSAL | REJECTED | 기존 컬럼 |
| 0 처리 | `input_usage`, `labor_usage`, `equipment_usage` | 수량·시간 0으로 정정(ADR-0054), 연결 비용·재고차감 자동 갱신 | 기존 컬럼 |
| 재오픈 | `close_period` | 재오픈 요청(FR-AUTH-22). **재오픈 요청 자체를 반려·취소하는 기능은 두지 않는다**(2026-09-30 확정) — SCR-CLOSE-02 행의 취소 버튼은 비활성 | 기존 컬럼 |
| **취소 표시(신규)** | 위 13개 테이블 | `cancelled_at`·`cancelled_by`·`cancel_reason` 기록 | **DDL 3** |

3. **취소 표시 공통 규칙**(신규 13개 테이블)
   - 사유 필수, `audit_log` 기록, 마감 기간이면 `409`, 되돌릴 수 없다(다시 필요하면 새로 등록).
   - 취소된 행은 모든 집계(비용·손익·판매가능수량·재고·KPI)에서 제외하고, 목록에서는 기본으로 숨기고 "취소 포함" 필터로 볼 수 있다.
   - FIELD_WORKER는 본인 작성분만 취소할 수 있다. 권한은 수정과 같은 코드를 쓴다(기준정보는 *_MANAGE, 필지는 FIELD_UPDATE, 임대차는 FIELD_LEASE_MANAGE).
4. **연쇄·차단 규칙**
   - `work_log` 취소: 소속 자재·인력·장비 사용에서 생긴 비용(`cost_log` DIRECT)을 함께 취소하고, 자재 재고차감은 ADJUSTMENT(+)로 복원한다.
   - `cost_log` 취소: 수기 등록분만 개별 취소. 자동 생성분은 원천(작업일지·사용기록)에서, 배분분은 배분 묶음(`allocation_group_id`) 단위로 취소한다.
   - `harvest_log` 취소: 취소 후 판매가능수량 합계가 이미 판매·입고된 수량보다 작아지면 `409`.
   - `payment_log` 취소: 미수금 재계산. ADR-0054의 "입금 0건일 때만 정산 취소"는 취소되지 않은 입금 기준으로 센다.
   - `field` 취소: 진행 중 작형(PLANNED/IN_PROGRESS/HARVESTED)이 있으면 `409`. `crop_master` 취소: 취소되지 않은 작형이 참조하면 `409`.
   - `quality_test` 취소: 대기 중 등급 변경 요청이 있으면 `409`.
   - `storage_lot` 취소: 입고(INBOUND) 외의 재고 사건이나 판매 배분이 있으면 `409`. 취소된 로트는 잔량 계산에서 제외.
5. **품질등급 변경 자기승인 금지**(같은 회신): 변경을 요청한 사람은 그 요청을 승인할 수 없다(ADR-0056 폐기 승인 규칙과 동일). ADR-0056 표에 반영.

### 결정 이유

- 사용자 지시에 따라 모든 행 화면의 조작 방식을 하나로 통일해 학습 부담을 줄인다.
- ADR-0019(물리삭제 금지)는 유지해야 하므로 D는 삭제가 아닌 "취소"이고, 이미 상태·비활성·상쇄 수단이 있는 테이블은 그것을 쓰고, 없는 13개 테이블에만 같은 형태의 취소 표시 컬럼을 추가한다.
- 버튼을 숨기지 않고 비활성+사유로 보여주는 것은 "왜 안 되는지"를 사용자가 바로 알게 하기 위함이다(권한이 아예 없는 역할만 숨김).

### 영향

- **DDL 3(2026-09-30 승인·반영·실DB 검증 완료)**: 13개 테이블에 `cancelled_at TIMESTAMPTZ`, `cancelled_by UUID`(app_user FK), `cancel_reason TEXT`와 CHECK(취소 시 사유 필수) 추가.
- **API**: Core v1.5 / Extended v1.3에 취소 엔드포인트 추가(13개 테이블분은 DDL 3 승인 후 유효), 작업계획 취소·표준단가 적용 종료·역할 회수 엔드포인트 추가(기존 컬럼), 품질등급 승인 자기승인 `403`.
- **PRD v1.18**: FR-QUAL-04(자기승인 금지), FR-AUTH-25(취소된 기록의 집계 제외) 문구 보강.
- **화면 명세·와이어프레임**: CRUD 매트릭스 반영, 모든 행 화면에 C/R/U/D 버튼.
- Permission 코드 신설 없음(기존 코드 재사용).

### 관련 소스 갱신

- [x] 기술 결정 로그
- [x] DDL 3(2026-09-30 실 PostgreSQL 반영·검증 완료)
- [x] Core API v1.5, Extended API v1.3
- [x] PRD v1.18
- [x] 화면설계명세서 Core v1.2 / Extended v1.1, 와이어프레임

### 검증 방법

- 모든 행 화면에서 C/R/U/D 버튼이 보이고, 불가능한 경우 비활성+사유가 표시되는지 확인한다.
- 작업일지를 취소하면 연결 비용이 함께 취소되고 손익·재고가 즉시 갱신되는지 확인한다.
- 판매된 수량보다 판매가능수량이 작아지는 수확기록 취소가 `409`로 차단되는지 확인한다.
- 품질등급 변경 요청자가 같은 요청을 승인하면 `403`인지 확인한다.

## ADR-0058. API 공통 운영 규칙 (버전 접두사, 표준 오류, 감사 필드, 중복·동시성 방지)

- **상태**: Accepted
- **결정일**: 2026-10-03
- **결정자**: 프로젝트 의사결정권자(통합 개선 가이드 권장안 승인, 2026-10-03)
- **관련 소스**: `docs/baseline/영농경영플랫폼_UIUX_API_화면설계_와이어프레임_통합개선가이드.docx`(§5.1), `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.5.md`, `docs/design/영농경영플랫폼_API명세_MVP-Extended_v1.3.md`, `database/ddl/001_create_tables.sql`
- **관련 ADR**: ADR-0019(삭제 제한), ADR-0054(정정·취소·감사이력), ADR-0057(취소 표준)

### 문맥

현행 API 명세에는 버전 접두사, 표준 오류 응답 구조, 상태 변경 감사 필드(이전·다음 상태, 행위자 역할, 행위 시각), 중복 요청 방지(idempotency), 동시 수정 충돌 방지(낙관적 잠금) 규칙이 없다. 승인·금전 기록이 같은 자원을 동시에 고치거나 네트워크 재전송으로 두 번 기록될 위험이 있다.

### 결정

1. **버전 접두사**: 모든 API 경로는 `/api/v1` 접두사를 쓴다. 리소스 명칭은 현행을 유지한다(ADR-0059). 명세 전체 반영은 설계 단계 2에서 한다.
2. **표준 오류 응답**: `{ "error_code", "message", "field_errors": [{field, message}], "correlation_id" }`. `error_code`는 기계 판독용 대문자 코드, `message`는 사용자 표시용 한글 문장이다.
3. **감사 필드**: 상태를 바꾸는 모든 API는 `current_status`, `next_status`, `actor_id`, `actor_role`, `reason`, `action_at`을 감사로그에 남긴다.
   - 기존 `audit_log`의 `before_value`/`after_value`(JSONB)에 상태값을 담고, `performed_by`·`performed_at`·`reason`을 그대로 쓴다.
   - `actor_role`은 기존 컬럼이 없으므로 ADR-0060의 DDL 4 항목으로 추가한다.
4. **중복 요청 방지(idempotency)**: 아래 금전·승인 API는 `Idempotency-Key` 헤더를 필수로 받는다. 같은 키의 재전송은 최초 응답을 그대로 돌려준다.
   - 판매 확정, 정산 확정·취소, 입금 기록·정정, 공동비용 배분·재배분, 마감 실행, 재오픈 승인, 등급 변경 승인·반려, 폐기 승인·반려
   - 키 보관 기간과 저장 위치는 구현 단계에서 정한다.
5. **동시 수정 충돌 방지(낙관적 잠금)**: 위 4번 API의 수정 요청은 조회 시점의 `updated_at`을 함께 보내고, 서버는 값이 다르면 `409`(`error_code=CONCURRENT_UPDATE`)를 반환한다. `updated_at`이 없는 테이블(`payment_log` 등)은 명세 단계 2에서 대안을 정한다.
6. **적용 범위 제한**: 4·5번은 금전·승인 API에만 적용한다(권장안 4번). 나머지 API는 표준 오류 구조와 감사 필드만 적용한다.

### 결정 이유

- 금전·승인 기록은 한 번만 반영되어야 하고, 두 사람이 같은 건을 동시에 확정하면 안 된다(ADR-0014, BMD-0017).
- 감사 필드를 표준으로 두면 "누가 어떤 역할로 무엇을 바꿨는지" 증명이 모든 상태 변경에서 같은 방식으로 된다.
- 기존 `audit_log`와 `updated_at`을 재사용하므로 스키마 변경은 `actor_role` 한 개뿐이다.

### 영향

- API 명세 Core·Extended 각 버전에 공통 규칙 절을 추가한다(단계 2).
- DDL 4: `audit_log.actor_role TEXT` 추가(ADR-0060).
- 프론트엔드는 오류 코드별 메시지와 `CONCURRENT_UPDATE` 시 "다른 사용자가 먼저 수정했습니다" 안내를 표시한다(단계 3 이후 화면 명세).

### 관련 소스 갱신

- [x] 기술 결정 로그
- [ ] API 명세 Core v1.6 / Extended v1.4 공통 규칙 절(단계 2)
- [x] DDL 4 `audit_log.actor_role` 적용 완료(2026-10-05, 004_addendum_adr0060.sql)

### 검증 방법

- 같은 `Idempotency-Key`로 판매 확정을 두 번 보내면 두 번째 응답이 첫 응답과 같고 `sales_log`는 한 번만 바뀌는지 확인한다.
- 두 요청이 같은 `updated_at`을 가지고 정산 확정을 보내면 하나만 성공하고 나머지는 `409 CONCURRENT_UPDATE`인지 확인한다.
- 상태 변경 한 건마다 `audit_log`에 이전·다음 상태, 역할, 사유가 모두 남는지 확인한다.

## ADR-0059. 상태 모델·Action 경로·권한 명칭 (현행 유지, 가이드 명칭은 표시용)

- **상태**: Accepted
- **결정일**: 2026-10-03
- **결정자**: 프로젝트 의사결정권자(통합 개선 가이드 권장안 승인, 2026-10-03)
- **관련 소스**: `docs/baseline/영농경영플랫폼_UIUX_API_화면설계_와이어프레임_통합개선가이드.docx`(§5, §9), `docs/design/영농경영플랫폼_Permission매핑표_v1.6.docx`(§2.7), `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.5.md`, `database/ddl/001_create_tables.sql`
- **관련 ADR**: ADR-0003·0014(판매·정산·입금 분리), ADR-0040(권한 명명 규칙), ADR-0054(취소 정책), FR-AUTH-22(마감 재오픈)

### 문맥

통합 개선 가이드는 판매·정산·등급·마감의 상태명과 리소스 경로, 권한 코드를 새로 제시했다. 현행 DDL·API·매핑표와 이름이 달라 그대로 채택하면 DDL 변경과 권한 체계 재정비가 함께 필요해진다.

### 결정

1. **리소스 명칭 유지**: `/sales-logs`, `/sales-orders`, `/sales-logs/{id}/settlement`, `/crop-cycles/{id}/close-monthly` 등 현행 경로를 유지한다. 가이드의 `/sales`, `/closings`는 채택하지 않는다.
2. **상태값 유지**: 판매·정산은 `PENDING / CONFIRMED / CANCELLED`, 등급 변경은 `PENDING / APPROVED / REJECTED`, 마감은 `close_period.is_active` 방식을 그대로 쓴다. 가이드의 `DRAFT·SUBMITTED·PARTIAL·PAID·REQUESTED·CLOSED·REOPENED`는 채택하지 않는다.
   - 화면 표시는 한글 명칭으로 한다: `PENDING`→대기, `CONFIRMED`→확정, `CANCELLED`→취소, `APPROVED`→승인, `REJECTED`→반려
3. **Action 경로**: 상태 전이는 `/confirm`, `/cancel`, `/approve`, `/reject`, `/close-*`, `/reopen` 같은 명시적 Action 경로로 쓴다. 현행 경로가 이미 이 형태이므로 추가 변경은 없고, 명세 정리는 단계 2에서 한다.
4. **정산 재오픈 불채택**: 정산은 재오픈이 아니라 취소(ADR-0054)로 처리한다. 재오픈은 마감 기간에만 쓴다(FR-AUTH-22).
5. **권한 코드 유지**: 현행 코드를 그대로 쓴다. 가이드 명칭은 화면 표시와 문서 별칭으로만 쓰며, 매핑표 v1.6 §2.7에 대응표를 둔다.

| 가이드 명칭 | 현행 코드(채택) |
|---|---|
| PAYMENT_CREATE | SETTLEMENT_CREATE |
| QUALITY_GRADE_APPROVE | QUALITY_APPROVE |
| CLOSE_REOPEN_APPROVE | CLOSE_PERIOD_REOPEN |

### 결정 이유

- 판매와 정산을 분리한 이벤트 모델(ADR-0003/0014)과 ADR-0040 명명 규칙을 깨지 않고, 기존 DDL 상태 제약을 바꾸지 않기 위해서다.
- 권한 코드를 바꾸면 Permission 매핑표·role_permission 시드·화면 노출 규칙이 모두 흔들린다. 표시용 명칭만 가이드를 따르면 사용자 경험 개선과 체계 안정을 함께 얻는다.

### 영향

- DDL 변경 없음(상태 제약 그대로).
- 화면 명세와 와이어프레임의 상태 배지·버튼 명칭은 한글 표시 기준으로 바꾼다(단계 1·3).
- 가이드 §9의 Action↔API↔Permission 표는 현행 코드·경로로 치환해 쓴다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [x] Permission 매핑표 v1.6 §2.7 별칭 대응표
- [ ] API 명세 Action 경로 정리(단계 2)
- [ ] 화면 상태 배지 한글화(단계 1·3)

### 검증 방법

- 판매·정산·등급·마감 각 상태에 대해 화면 배지 한글명과 DDL 상태값이 1:1로 대응하는지 확인한다.
- 가이드 §9의 모든 권한 명칭이 매핑표 v1.6의 현행 코드 또는 별칭으로 찾아지는지 확인한다.

## ADR-0060. 신규 데이터 항목 도입 원칙 (계근표 사진·재해 발생 위치 채택, 나머지는 별도 결정)

- **상태**: Accepted
- **결정일**: 2026-10-03
- **결정자**: 프로젝트 의사결정권자(통합 개선 가이드 권장안 승인, 2026-10-03)
- **관련 소스**: `docs/baseline/영농경영플랫폼_UIUX_API_화면설계_와이어프레임_통합개선가이드.docx`(§8: SCR-HARV-M-01, SCR-DISASTER-M-01, SCR-LABOR-01, SCR-MATERIAL-01, SCR-SALE-01, SCR-PROFIT-01), `database/ddl/001_create_tables.sql`
- **관련 ADR**: ADR-0005(사용 기록), ADR-0014(증빙), ADR-0038(재해 분류), ADR-0054(감사이력), ADR-0056(Extended 입력 규칙), ADR-0055(손익 요인)

### 문맥

가이드 §8이 요구한 항목 중 현행 DDL에 없는 것이 여섯 가지 있다. 이 중 현장 증빙과 기록에 직접 필요한 것은 도입하고, 정책·산출 규칙이 먼저 정해져야 하는 것은 보류한다.

| 항목 | 현행 | 결정 |
|---|---|---|
| 재해 발생 위치(GPS) | `disaster_log`에 없음 | **채택** |
| 계근표 사진 | `harvest_log`에 없음 | **채택** |
| 안전재고·부족 상태 | DDL·ADR 모두 없음 | 보류 — 별도 ADR |
| 판매 FIFO 로트 추천 | ADR 없음(정책 미정) | 보류 — 별도 ADR |
| 인건비 단가 유형(시간·일·작업·도급) | `labor_rate_standard`에 단가 기준 없음 | 보류 — 별도 ADR |
| 전년 대비 손익 증감 원인 | `profit_summary`에 비교값 없음 | 보류 — 산출 규칙 ADR 후 결정 |

### 결정

1. **DDL 4(개요 — 승인 후 SQL 작성, 2026-10-05 승인·적용 완료)**:
   - `disaster_log.incident_location geometry(Point, 4326)` NULL 허용 — 재해 발생 지점. 현장 입력 시 GPS 자동 채움 또는 지도 선택.
   - `harvest_log.weighing_slip_photo_url TEXT` NULL 허용 — 계근표 사진 1장(재해 증빙과 같은 단일 URL 방식).
   - `audit_log.actor_role TEXT` NULL 허용 — ADR-0058 감사 필드.
2. **보류 항목**: 안전재고, 판매 FIFO 추천, 인건비 단가 유형, 전년 대비 증감 원인 산출 규칙은 각각 별도 ADR을 쓴 뒤에만 DDL과 API에 넣는다. 이 ADR들은 이번에 정하지 않는다.
3. **도입 원칙**: 신규 컬럼은 모두 NULL 허용으로 추가하고, 기존 컬럼은 변경·삭제하지 않는다.

### 결정 이유

- 재해 위치와 계근표 사진은 현장 기록의 근거를 남기는 항목이라 지금 없으면 입력 화면을 설계할 수 없다.
- 안전재고·FIFO·단가 유형·증감 원인은 업무 규칙이 정해지지 않은 상태에서 컬럼만 추가하면 나중에 의미가 바뀌어 재작업이 생긴다.

### 영향

- DDL 4는 개요만 제시하고, 실제 SQL은 사용자 승인 후 작성·실DB 검증한다(Task 0 규칙).
- 단계 3 P0 화면 명세에서 SCR-HARV-M-01(계근표 사진)과 SCR-DISASTER-M-01(발생 위치)에 이 두 항목을 반영한다.
- 보류 항목을 쓰는 화면(SCR-MATERIAL-01, SCR-LABOR-01, SCR-SALE-01, SCR-PROFIT-01)은 해당 기능을 "후속 ADR 대기"로 표시한다.

### 관련 소스 갱신

- [x] 기술 결정 로그
- [x] DDL 4 SQL 적용 완료(2026-10-05, `database/ddl/004_addendum_adr0060.sql`, 실DB 검증: 세 컬럼 NULL 허용, 기존 행 수 불변)
- [ ] API 명세 반영(단계 2)
- [ ] 화면 명세 반영(단계 3)

### 검증 방법

- DDL 4 적용 후 세 컬럼이 NULL 허용으로 생기고 기존 행 값이 바뀌지 않았는지 실DB에서 확인한다.
- 보류 항목이 DDL·API·화면 명세 어디에도 실제 필드로 나타나지 않는지 확인한다.

## ADR-0061. 행 단위 버튼 표현 개정과 업무별 취소 명칭 (ADR-0057 1항 부분 대체)

- **상태**: Accepted
- **결정일**: 2026-10-04
- **결정자**: 프로젝트 의사결정권자(통합 개선 가이드 검토 후 ADR-0057 개정 승인, 2026-10-04)
- **관련 소스**: `docs/baseline/영농경영플랫폼_UIUX_API_화면설계_와이어프레임_통합개선가이드.docx`(원칙 5·6, 버튼 표준). 하위 문서 반영은 설계 단계 B 승인 후 진행하며, 대상은 `docs/design/` 화면설계명세서(Core v1.4 → v1.5, Extended v1.2 → v1.3)와 와이어프레임 템플릿이다
- **관련 ADR**: ADR-0057(1항 부분 대체, 2~5항 유지), ADR-0019(물리삭제 금지), ADR-0054(정정·취소 정책), ADR-0059(현행 명칭 유지, 가이드 명칭은 표시용)

### 문맥

ADR-0057 1항은 행 데이터 화면마다 `조회(R)·수정(U)·취소(D)` 버튼을 두고, D 라벨을 "취소"로 통일하도록 했다. 통합 개선 가이드는 (a) 행마다 조회·수정·취소 버튼을 반복 배치하지 말고 조회는 행 클릭으로 기본화할 것, (b) 취소는 입력취소·업무취소·사용종료·반려·중단을 구분할 것을 요구한다.

현황 진단(2026-10-03)에서 Core 화면 39개 중 30개가 행마다 세 버튼을 두고 있었다. 행마다 버튼이 3개씩 반복되면 밀도가 높아지고 오조작 위험이 커지며, 모바일 현장 입력 목표(1분·3단계)에도 맞지 않는다. 또 "취소"라는 라벨은 판매 취소인지 입금 취소인지 업무 결과를 전달하지 못한다.

### 결정

1. **행 버튼 배치(ADR-0057 1항 대체)**
   - 행 데이터 화면에서 **행 클릭 = 조회(상세 보기)**다. 별도 조회 버튼은 두지 않는다.
   - 행마다 표시하는 버튼은 **주 Action 1개**(현재 업무 상태에서 다음 단계 1개, 없으면 생략)와 **[더보기]** 메뉴뿐이다. 수정·업무 취소 등 나머지 Action은 [더보기] 안에 둔다.
   - 목록 상단의 **생성 Action**은 유지한다(ADR-0057 1항의 생성 부분은 그대로).
   - 조회 전용 행(집계·이력·알림)은 행 클릭만 둔다.
2. **유지되는 규칙**: 불가능한 Action은 숨기지 않고 비활성 + 사유 툴팁으로 보여준다. 권한이 없는 역할에는 숨긴다. 이 두 규칙은 [더보기] 안의 항목에도 똑같이 적용한다(ADR-0057 1항 후반부).
3. **D 라벨 규칙 대체**: "취소" 라벨 통일을 폐기하고, 각 업무의 결과를 드러내는 명칭을 쓴다(아래 표). 명칭은 **화면 표시용**이며 API 경로·권한 코드·상태값·DB 컬럼은 바꾸지 않는다(ADR-0059).
4. **처리 방식은 유지**: ADR-0057 2항(테이블별 취소 처리 방식)과 3항(취소 표시 공통 규칙), 4항(연쇄·차단 규칙)은 그대로 적용한다. 물리삭제는 없다(ADR-0019).

#### 업무별 취소 명칭

| 업무·화면 | 명칭 | 처리 방식(ADR-0057 2항) | 주체 |
|---|---|---|---|
| 판매 (SCR-SALE-02) | 판매 취소 | 상태 취소 → CANCELLED | 판매 확정 후에는 FARM_OWNER만 (`SALES_CANCEL`) |
| 정산 (SCR-SETTLE-01) | 정산 취소 | 상태 취소 → CANCELLED | FARM_OWNER만 (`SETTLEMENT_CANCEL`) |
| 입금 (SCR-SETTLE-02) | 입금 취소 | 취소 표시(DDL 3) | 정산 권한 보유자 (`SETTLEMENT_CREATE`) |
| 작형 (SCR-CYCLE-02) | 작형 중단 | 상태 전이 → CANCELLED 또는 FAILED | 작형 수정 권한 (`CROP_CYCLE_UPDATE`) |
| 작업계획 (SCR-PLAN-01) | 계획 취소 | 상태 취소 → CANCELLED | 작업계획 수정 권한 |
| 인력 표준단가 (SCR-LABOR-01) | 적용 종료 | `effective_end_date`에 오늘 날짜 기록 | `LABOR_MANAGE` |
| 사용자 초대 (SCR-ACCOUNT-03) | 초대 취소 | 상태 취소 → CANCELLED | `ACCOUNT_INVITE` |
| 품질등급 변경 요청 (SCR-QUAL-02) | 요청 취소(요청자) / 반려(승인자) | 요청자: 대기 요청 취소 · 승인자: `REJECTED` | 요청자 `QUALITY_CREATE`, 승인자 `QUALITY_APPROVE`(요청자 본인 승인 금지) |
| 폐기 승인 (SCR-STORE-03) | 반려 | 승인 반려 → REJECTED | `STORAGE_APPROVE`(요청자 본인 승인 금지) |
| 시장위험 기록 (SCR-RISK-01) | 기록 취소 | 취소 표시(DDL 3) | `MARKET_RISK_CREATE` |

- 작형 명칭은 "작형 중단"으로 정한다. "작형 취소"는 기록이 사라지는 것처럼 읽힐 수 있어 채택하지 않는다. 상태 CANCELLED와 FAILED는 화면에서 모두 "중단"으로 묶어 표시하고, 상세 상태 배지에서 구분한다.
- 시장위험 명칭은 "기록 취소"로 정한다. 취소 표시 컬럼(`cancelled_at`)을 쓰는 테이블이므로 "사용 종료"보다 실제 처리에 맞는다.
- 명칭은 ADR-0059의 "가이드 명칭은 표시용"을 따른다. 이 표에 없는 업무는 설계 단계 B·C에서 같은 기준(업무 결과가 드러나는 명칭)으로 정한다.

### 결정이유

- 행마다 버튼을 세 개씩 두면 화면 밀도와 오조작 위험이 커진다. 행 클릭과 주 Action 1개로 줄이면 Primary Action이 명확해진다(가이드 원칙 5, 7).
- "취소" 라벨은 업무 결과를 드러내지 못한다. 명칭을 업무별로 나누면 사용자가 되돌릴 수 있는 범위와 영향을 바로 알 수 있다(가이드 원칙 6).
- 데이터 무결성은 바뀌지 않는다. 물리삭제 금지, 사유 필수, 집계 제외, 마감 `409`, 권한 주체는 모두 ADR-0057이 정한 대로 유지된다.

### 영향

- **화면설계명세서**: 0.4절 CRUD 공통 규칙, 각 화면의 '화면 동작 표준' 표, §5 CRUD 매트릭스의 버튼 표기를 바꾼다. 단계 B 승인 후 Core v1.5, Extended v1.3으로 올린다.
- **API 명세**: 엔드포인트·요청·응답은 바뀌지 않는다. 취소 Action의 설명 명칭만 갱신한다.
- **권한 매핑표**: 권한 코드는 바뀌지 않는다. §2.7 별칭표에 명칭 대응만 추가하는 것을 검토한다.
- **요구사항(PRD v1.18)**: FR 본문에 버튼 배치 문구가 있으면 단계 B에서 확인한다. FR 번호와 의미는 바뀌지 않는다.
- **와이어프레임**: 템플릿이 이미 행 Action 배열(rowActions)·숨김(hiddenFor)·비활성(disabledRows)을 지원하므로 구조 변경 없이 행 Action 구성만 바꾼다.
- **ADR-0057**: 1항만 대체된다. 상태 줄에 부분 대체를 표시하고, 2~5항은 그대로 Accepted다.

### 검증 방법

- 단계 B·C에서 P0 16개 화면의 행 버튼이 최대 2개(주 Action + [더보기])인지 확인한다.
- 설계서·와이어프레임·API 명세에서 행 라벨 "취소(D)"와 "조회(R)·수정(U)" 행 버튼 표기가 남아 있지 않은지 검색한다.
- 업무별 명칭이 화면 표시와 설계서 표에서 같은 문구인지 대조한다.

## ADR-0062. 맥락 헤더(Context Header) 적용 범위

- **상태**: Accepted
- **결정일**: 2026-10-04
- **결정자**: 프로젝트 의사결정권자(0.5 적용 범위 검토 회신, 2026-10-04)
- **관련 소스**: `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.5.docx`(0.5절), `docs/design/영농경영플랫폼_화면설계명세서_MVP-Extended_v1.3.docx`(0.5절), 와이어프레임 템플릿 `_TemplatePC`·`_TemplateMobile`(Version 22 이후)
- **관련 ADR**: ADR-0050(crop_cycle_id 구성·표시), ADR-0041(FIELD_WORKER 담당 필지 범위), ADR-0061(행 버튼 표현), ADR-0059(상태 명칭 표시용)

### 문맥

통합 개선 가이드는 업무 화면 상단에 농장 맥락(연도·필지·작물·품종·생육단계·상태)을 항상 보이도록 요구한다. 그러나 55개 화면 중에는 작형 하나를 다루지 않는 화면(홈, 정산·판매 목록, 필지 관리, 계정·기준정보 등)이 있어서 모든 화면에 같은 헤더를 붙이면 목록 화면과 충돌하고, 잘못된 작형 맥락을 보여줄 위험이 있다.

### 결정

1. **작형 맥락 헤더**는 다음 화면에 표시한다.
   - 화면이 하나의 작형(crop_cycle_id)을 다루는 경우(20개 화면, 설계서 0.5절 표 "작형 맥락 (A)").
   - 목록 화면은 작형 필터를 고른 상태에서 표시한다. 필터를 해제하면 계정명만 표시한다(7개 화면, "작형 필터 선택 시 (C)").
   - 표시 항목: 영농경영계정명 · 필지명 · 작형 표시명 · 생육단계 · 작형 상태 배지.
2. **필지 화면**(FIELD-01, FIELD-02)은 영농경영계정명과 현재 연도의 최근 작형 1건(작형 표시명)만 표시한다. 필지는 작형 키가 아니므로 헤더에 필지명을 넣지 않는다.
3. **계정명만 표시**하는 화면은 나머지 업무 화면(12개)이다. 여러 작형·계정을 섞어 보는 대시보드, 판매·정산 목록, 승인·검토 대기 목록, 자재 재고, 알림 설정 등이 해당한다.
4. **헤더 없음**: 로그인, 알림함, 기준정보(인력 표준단가 포함), 계정·역할 관리, 마감 화면(14개)은 헤더를 두지 않는다.
5. **시즌 마감**은 작형 단위로 처리한다(`POST /crop-cycles/{id}/close-season`). 마감 화면에는 헤더 대신 마감 확인 창에 대상 작형 목록(작형 표시명·상태)을 보여준다.
6. **식별자 표시**: 기술 식별자 crop_cycle_id는 운영 UI의 1차 식별 표현으로 쓰지 않고 상세 패널·툴팁·설계 모드에만 표시한다. 식별자 체계(ADR-0050)는 바뀌지 않는다.
7. **역할 범위**: FIELD_WORKER가 헤더에서 작형을 바꿀 때는 담당 필지의 작형만 선택할 수 있다(ADR-0041).

### 결정이유

- 헤더는 화면이 실제로 다루는 작형과 일치할 때만 의미가 있다. 여러 작형을 섞어 보는 화면에 한 작형을 표시하면 잘못된 맥락을 줄 수 있다.
- 목록 화면은 필터로 작형이 확정될 때 헤더를 바꾸면, 사용자가 어느 작형에서 작업하는지 헷갈리지 않는다(가이드 원칙 11).
- 필지 화면은 필지 목록 자체가 주인공이므로 필지명을 헤더에 넣으면 본문과 중복되고, 최근 작형 1건을 보여주면 현장 맥락을 유지할 수 있다.
- 마감은 작형 단위 처리이지만 화면 목적이 마감 승인이므로, 헤더 대신 확인 창에서 대상 작형을 보여주는 쪽이 오조작을 줄인다.

### 영향

- **화면설계명세서**: Core v1.5, Extended v1.3의 0.5절과 0.1 개정 이력에 반영(완료). 화면 본문은 단계 C·E에서 화면별 헤더 구분을 확인한다.
- **와이어프레임**: `_TemplatePC`·`_TemplateMobile`에 화면 ID별 헤더 구분을 적용한다(템플릿 변경 후 게시).
- **API·DB·권한·PRD**: 변경 없음. 마감 확인 창의 작형 목록은 기존 작형 조회 API로 충분하다.
- **기존 0.5 기준**(로그인·알림함·계정·역할만 계정 전용)은 이 ADR로 대체된다. 기준정보와 마감을 헤더 없음 범위에 추가했다.

### 2차 보완 (2026-10-04)

검토 회신에 따라 아래를 보완한다. 1차 결정 중 이 항목과 충돌하는 부분은 대체된다.

1. **목록 화면의 작형 필터(C 그룹 7개)**: 필터를 고르기 전에는 계정명만 표시한다. 필터를 고르면 작형 맥락 헤더로 바뀐다. 와이어프레임에서는 필터 선택 상태를 별도 화면으로 만들지 않고, 템플릿의 `cycleFilterOn` 값으로 두 상태를 전환한다.
2. **작형 필터가 있는 화면은 항상 작형 맥락 헤더를 표시한다.** 현재 명세에서 작형 필터가 있는 화면은 SCR-SALE-03(채널별 순수익)이며, 이 화면을 계정명만 그룹에서 작형 맥락 상시 그룹으로 옮긴다. 판매·정산·승인 목록(SCR-SALE-02, SCR-SETTLE-01 등)은 명세에 작형 필터가 없으므로 계정명만 그룹에 둔다.
3. **분류 집계 갱신**: 작형 맥락 상시 21(A 20 + SCR-SALE-03), 작형 필터 선택 시 7(C), 필지 예외 2, 계정명만 11, 헤더 없음 14. 합계는 55개다.

### 3차 보완 (2026-10-04)

1. **마감 화면(SCR-CLOSE-01, SCR-CLOSE-02)은 헤더 없음 대상에서 제외하고 계정명만 표시한다.** 마감은 농장 단위 기간 마감이며, 재오픈 요청은 대표자 승인 대기 목록으로 처리한다(2차 보완 3번 분류 집계에서 헤더 없음 14 → 12, 계정명만 11 → 13).
2. **시즌 마감의 작형 단위 처리는 유지한다.** 마감 확인 창에 대상 작형 목록(작형 표시명·상태)을 보여준다. 헤더 표시와는 별개다.
3. **분류 집계 갱신**: 작형 맥락 상시 21, 작형 필터 선택 시 7, 필지 예외 2, 계정명만 13, 헤더 없음 12. 합계는 55개다.

### 4차 보완 (2026-10-04)

1. **마감 화면 CLOSE-01, CLOSE-02는 작형을 고르면 작형 맥락 헤더를 표시한다.** 3차 보완의 "계정명만"을 대체한다. 시즌 마감과 작형 단위 재오픈은 작형 단위로 처리되므로, 작형 선택 전에는 계정명만 보이고 작형을 고르면 작형 맥락으로 바뀐다. 월 마감은 농장 단위이므로 작형을 고르지 않는 상태가 기본이다.
2. **분류 집계 갱신**: 작형 맥락 상시 21, 작형 선택 시 9(C, CLOSE-01·02 포함), 필지 예외 2, 계정명만 11, 헤더 없음 12. 합계는 55개다.
3. 판매·정산 화면(SCR-SALE-02, SCR-SETTLE-01)에 작형 필터를 추가하는 안은 기능 변경이므로 이 ADR에서 결정하지 않는다. 제안으로 분리해 별도 승인을 받는다.

### 5차 보완 (2026-10-04)

1. **판매·정산 목록(SCR-SALE-02, SCR-SETTLE-01)은 필터를 고르지 않은 기본 상태에서 영농경영계정명만 표시한다.** 작형 필터를 고르면 작형 맥락 헤더(계정·필지·작형·생육단계·상태 배지)로 바뀐다. 4차 보완의 "작형 필터가 있는 화면은 항상 표시"를 이 두 화면에 대해 대체한다. 이 규칙은 C 그룹(작형 선택 시)과 같다.
2. **분류 집계 갱신**: 작형 맥락 상시 21(A 20 + SCR-SALE-03), 작형 선택 시 11(C 9 + SCR-SALE-02, SCR-SETTLE-01), 필지 예외 2, 계정명만 9, 헤더 없음 12. 합계는 55개다.

### 검증 방법

- 0.5절 표의 화면 수 합계가 55개인지 확인한다(A 20 + C 7 + 필지 2 + B 12 + 제외 14).
- 와이어프레임 PC·모바일 화면이 같은 구분을 따르는지 단계 C 검토 때 확인한다.
- 목록 화면에서 작형 필터를 고르면 헤더가 바뀌고, 필터를 해제하면 계정명만 남는지 수동 UX 테스트 항목으로 둔다.

## ADR-0063. 승인 대기 통합 조회 API (GET /approvals/pending)

- **상태**: Accepted
- **결정일**: 2026-10-04
- **결정자**: 프로젝트 의사결정권자(단계 C 배치 1 제안 G3 승인, 2026-10-04)
- **관련 소스**: `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.6.md`(§18), `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.6.docx`(SCR-HOME-PC-01, SCR-SALE-02, SCR-SETTLE-01)
- **관련 ADR**: ADR-0054(정정·취소 정책), ADR-0056(승인 규칙·자기 승인 금지), ADR-0057(행 단위 Action), ADR-0059(Action 경로 현행 유지), ADR-0061(행 Action 표현)

### 문맥

홈(SCR-HOME-PC-01)과 판매·정산 화면(SCR-SALE-02, SCR-SETTLE-01)은 "승인 대기" 항목을 보여줘야 한다. 그러나 현재 API 명세에는 승인 대기 건을 한 번에 모으는 조회가 없다. 판매 확정 대기, 정산 확정 대기, 등급 변경 승인 대기, 폐기 승인 대기, 마감 재오픈 승인 대기가 각각 다른 목록에 흩어져 있어, 화면마다 여러 번 조회해야 한다.

### 결정

1. **신규 엔드포인트**: `GET /api/v1/approvals/pending`. 승인 권한을 가진 사용자가 자신이 처리할 수 있는 승인 대기 건을 한 목록으로 받는다.
2. **쿼리**: `type`(처리 유형), `crop_cycle_id`(작형 필터, 선택). 유형 값은 `SALES_CONFIRM`, `SETTLEMENT_CONFIRM`, `QUALITY_APPROVE`, `STORAGE_APPROVE`, `PEST_DISEASE_APPROVE`, `CLOSE_PERIOD_REOPEN`이다.
3. **응답**: 각 항목은 `type`, `target_id`, `title`(업무 명칭), `crop_cycle_id`, `amount`(해당 시), `requested_at`, `requested_by`를 포함한다. 기술 식별자 crop_cycle_id는 응답에 있지만 화면은 작형 표시명을 쓴다(ADR-0050, ADR-0062).
4. **권한**: 엔드포인트 자체는 로그인 사용자에게 열려 있다. 응답 항목은 사용자가 가진 승인 Permission과 Data Scope로 걸러진다. 요청자 본인이 올린 건은 목록에서 제외한다(ADR-0056 자기 승인 금지). 승인 권한이 하나도 없으면 빈 목록을 반환한다(403이 아님).
5. **상태 전이는 만들지 않는다**: 이 API는 조회 전용이다. 실제 승인·반려는 기존 Action API(`/sales-logs/{id}/confirm`, `/settlements/...`, `/quality-grade-changes/{history_id}/approve`, `/inventory-txns/{id}/approve`, `/close-periods/{id}/reopen`)를 그대로 쓴다(ADR-0059).
6. 응답에는 금액 필드를 담지 않는 역할에 대해 `amount`를 생략한다(FR-AUTH-04).

### 결정이유

- 홈과 정산 화면이 승인 대기를 같은 기준으로 보여 주어야 사용자가 빠진 건을 놓치지 않는다(가이드 원칙 6, Exception First).
- 조회 전용 신규 API라서 기존 상태 전이 규칙(ADR-0054, ADR-0056)을 바꾸지 않는다.

### 영향

- **API 명세**: Core v1.6 §18 신설. 기존 엔드포인트는 변경하지 않는다.
- **화면**: SCR-HOME-PC-01 승인 목록, SCR-SALE-02 확정 대기, SCR-SETTLE-01 정산 대기가 이 API를 쓴다(갭 G3 해소).
- **Permission**: 신규 권한 코드 없음. 기존 승인 권한 코드를 그대로 쓴다.
- **DDL·PRD**: 변경 없음.

### 검증 방법

- FARM_OWNER 계정으로 호출하면 모든 유형이 나오고, FIELD_WORKER 계정으로 호출하면 빈 목록이 나오는지 확인한다.
- 요청자 본인이 올린 판매 확정 대기 건이 자기 목록에 나오지 않는지 확인한다.
- 금액 필드가 FIELD_WORKER 응답에 없는지 확인한다.

## ADR-0064. 작업계획 완료 전이 규칙 (작업일지 기록과 계획 상태 연동)

- **상태**: Accepted
- **결정일**: 2026-10-04
- **결정자**: 프로젝트 의사결정권자(단계 D 착수 승인, 2026-10-04; 규칙 본문 확정 회신, 2026-10-04)
- **관련 소스**: `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.7.md`(§0.5, §4, §5), `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.9.docx`(SCR-WORK-M-01, SCR-PLAN-01, SCR-HOME-M-01)
- **관련 ADR**: ADR-0004(3단계 작업 구조), ADR-0051(담당 재할당은 work_plan만), ADR-0052(지연 알림), ADR-0054(취소·정정 연쇄)

### 문맥

작업계획(work_plan)과 실적(work_log)은 1:N이다. 현장에서 작업을 마쳤을 때 계획이 완료로 바뀌는 규칙이 API 명세에 없어, 홈 카드와 계획 목록의 완료 상태가 실적과 맞지 않았다(갭 G5).

### 결정

1. **완료 기록 요청 필드**: `POST /work-logs`에 `complete_plan`(boolean, 기본값 false)을 추가한다. 화면의 "작업 완료 기록" Action은 `complete_plan=true`로 보낸다. "계획 없이 작업 기록"과 중간 진행 기록은 `false`로 보낸다.
2. **전이**: `complete_plan=true`이고 `work_plan_id`가 있으면, 같은 트랜잭션에서 계획 상태를 `COMPLETED`로 바꾼다. 허용 시작 상태는 `PLANNED`와 `DELAYED`다. 다른 상태면 `409`로 거부한다.
3. **이력**: 상태가 바뀔 때 `work_plan_history`에 `changed_field='status'` 행을 남기고, `audit_log`에 기록한다. 사유는 "작업일지 {id}로 완료 기록"으로 자동 채운다.
4. **중간 기록**: `complete_plan=false`는 실적만 추가하고 계획 상태는 바꾸지 않는다.
5. **취소 역전**: `POST /work-logs/{id}/cancel`로 취소한 뒤, 같은 계획에 취소되지 않은 작업일지가 하나도 남지 않았고 계획이 `COMPLETED`이면 계획을 `PLANNED`로 되돌린다. 이력과 감사 기록을 남긴다. 남은 작업일지가 있으면 계획 상태는 그대로 둔다.
6. **지연 상태**: `DELAYED`는 기한 경과 배치(ADR-0052)가 붙이는 상태이며 사용자가 직접 설정하지 않는다.
7. **권한**: 작업일지 등록 권한(`WORK_LOG_CREATE`)으로 충분하다. 계획 상태 변경을 별도 권한으로 두지 않는다. 현장 작업자가 완료 기록을 남길 수 있어야 하기 때문이다.
8. **DDL**: 변경 없음. 완료 여부는 `work_plan.status`와 `work_plan_history`로 판단한다.

### 결정이유

- 현장에서 1분 안에 "작업 완료"를 누르는 흐름과 계획 상태가 한 번에 맞아야 한다(UX-04).
- 부분 실적과 완료를 구분해야 계획 완료율(KPI)과 지연 알림이 정확해진다.
- 취소 역전 규칙은 ADR-0054(정정·취소 연쇄)와 같은 방식이다.

### 영향

- **API**: `POST /work-logs`에 `complete_plan` 필드 추가. `POST /work-logs/{id}/cancel`에 계획 역전 규칙 추가. 두 항목 모두 Core API v1.7 §5에 기록한다.
- **화면**: SCR-WORK-M-01의 "저장"과 "작업 완료 기록" 구분, SCR-PLAN-01의 완료 행 상태, SCR-HOME-M-01 카드 상태가 이 규칙을 따른다.
- **KPI**: 완료율(`GET /work-plans/kpi`)과 지연율은 계획 상태 기준으로 계산한다.
- **DDL·PRD**: 변경 없음.

### 검증 방법

- 계획 PLANNED 상태에서 `complete_plan=true` 기록 → 계획이 COMPLETED, 이력 1행 생성.
- `complete_plan=false` 기록 → 계획 상태 유지.
- COMPLETED 계획에 `complete_plan=true` 기록 → 409.
- 완료 기록을 취소 → 남은 실적이 없으면 계획이 PLANNED로 복귀.

---

## ADR-0065. 현장 입력의 오프라인 저장·동기화 범위 (MVP)

- **상태**: Accepted
- **결정일**: 2026-10-04
- **결정자**: 프로젝트 의사결정권자(단계 D 착수 승인, 2026-10-04; 규칙 본문 확정 회신, 2026-10-04)
- **관련 소스**: `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.7.md`(§0.5), `docs/design/영농경영플랫폼_API명세_MVP-Extended_v1.4.md`(§0), `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.9.docx`, `docs/design/영농경영플랫폼_화면설계명세서_MVP-Extended_v1.5.docx`
- **관련 ADR**: ADR-0009(모바일 PWA), ADR-0064(완료 전이), ADR-0058(중복·동시성 방지)
- **개정(2026-10-06, ADR-0095)**: 결정 1의 오프라인 범위를 작업일지와 그 하위 기록(자재·인력·장비)으로 넓혔다. 결정 2의 온라인 전용 목록은 유지한다.

### 문맥

작업일지(`work_log`)만 오프라인 임시 저장과 동기화 규칙(`client_temp_id`, `sync_status`, 충돌 처리)이 정의되어 있다. 수확, 생육, 병해충, 재해, 폐기, 비용 입력의 오프라인 범위는 명세에 없었다(갭 G8).

### 결정

1. **MVP 오프라인 범위는 작업일지(`work_log`)로 한정한다.** `POST /work-logs/sync`와 SCR-WORK-M-02의 충돌 처리만 오프라인 저장을 지원한다.
2. **그 밖의 현장 입력은 온라인 전용**이다. 수확(`harvest_log`), 생육(`growth_observation`), 병해충(`pest_disease_log`), 재해(`disaster_log`), 폐기 요청(`inventory_txn`), 비용(`cost_log`)은 연결이 없으면 저장 버튼을 비활성화하고 "연결 후 저장하세요" 안내를 표시한다. 입력 중 내용은 화면에 남긴다.
3. **확장**: 다른 입력을 오프라인으로 바꾸려면 동기화 규칙, 충돌 처리, 동기화 엔드포인트를 정하는 별도 ADR이 필요하다.
4. **검증 필요**: 농장 현장의 통신 상태와 현장 작업자의 실제 입력 흐름은 현장 검증이 필요하다([REVIEW_REQUIRED]). 이 결정은 현장 검증 결과에 따라 재검토할 수 있다.

### 결정이유

- 오프라인 동기화 충돌 규칙은 작업일지에서만 검증되었다. 범위를 넓히면 검증되지 않은 규칙이 여러 곳에 생긴다.
- MVP 단계에서 입력 화면의 복잡도와 테스트 범위를 줄이기 위한 결정이다.

### 영향

- **API**: 동기화 엔드포인트는 `POST /work-logs/sync` 하나로 유지한다. 다른 동기화 엔드포인트는 추가하지 않는다.
- **화면**: 모바일 입력 화면 중 작업일지 외의 화면은 온라인 상태를 표시하고, 연결이 끊기면 저장을 막는다. SCR-HARV-M-01, SCR-GROW-M-01, SCR-PEST-M-01, SCR-DISASTER-M-01, SCR-STORE-M-01이 해당한다.
- **DDL·PRD**: 변경 없음.

### 검증 방법

- 네트워크를 끊은 상태에서 작업일지 저장 → 임시 저장되고 연결 후 동기화.
- 같은 상태에서 수확 기록 저장 → 저장 버튼 비활성, 안내 표시, 입력 내용 유지.

## ADR-0066. 안전재고 기준과 부족 알림 (MVP 범위)

- **상태**: Accepted
- **결정일**: 2026-10-04
- **결정자**: 프로젝트 의사결정권자(권장안 확정 회신, 2026-10-04; DDL 5 승인, 2026-10-04)
- **관련 소스**: `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.9.md`(§4 자재), `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.11`(초안, SCR-MATERIAL-01), `database/ddl/001_create_tables.sql`(DDL 5 제안, 미적용)
- **관련 ADR**: ADR-0022(자재 재고 관리), ADR-0052(알림 패턴), ADR-0060(보류 항목), ADR-0014(재고 사건 원장)

### 문맥

ADR-0060에서 안전재고는 보류되었다. 재고는 `material_stock_txn` 이벤트 합산으로만 구하고, 기준 수량이 없어 부족 상황을 알 수 없다. 현장에서는 자재가 떨어진 뒤에야 알게 된다.

### 결정

1. **기준 수량 방식(안 A)을 MVP에 넣는다.** 농장마다 자재별 최소 재고 수량(안전재고)을 등록한다. 작형 계획 기반 예측(안 C)은 이번 결정에서 제외하고, 필요하면 별도 ADR로 정한다.
2. **자재 식별**: 상세코드가 있으면 상세코드로, 없으면 자재명과 단위의 조합으로 묶는다(상세코드 승격 전 현행 방식, ADR-0022).
3. **판정 규칙**: 현재 잔량 < 최소 수량이면 "부족"이다. 자재의 단위가 기준의 단위와 다르면 판정하지 않고 "단위 확인 필요"로 표시한다.
4. **알림 시점**: 재고가 줄어드는 거래(사용 차감, 폐기 승인, 조정으로 감소)로 잔량이 기준 아래로 내려가는 순간 한 번 알린다. 입고로는 알리지 않는다. 알림은 ADR-0052 패턴(`notification_log`)을 따른다.
5. **권한**: 기준 설정·변경은 FARM_OWNER·FARM_MANAGER(`MATERIAL_MANAGE`). 현장 작업자는 기준을 보지 않는다.
6. **이력**: 기준 값을 바꿀 때 기존 행을 고치지 않고 `effective_start_date` 방식으로 새 행을 남긴다(ADR-0054 패턴 C). 과거 판정은 그 시점 기준으로 다시 계산하지 않는다.

### DDL 5 (2026-10-04 적용 완료, 005_addendum_adr0066_0067.sql)

- 신설 `material_safety_stock`: `material_safety_stock_id`(UUID PK), `farm_business_id`(FK), `material_detail_code_id`(NULL 허용, FK), `material_name`(TEXT), `unit`(TEXT), `min_qty`(NUMERIC >= 0), `effective_start_date`(DATE), `effective_end_date`(DATE NULL), `created_at`, `created_by`. 유니크: (farm_business_id, material_name, unit, effective_start_date).
- 기존 테이블 변경 없음.

### 결정이유

- 부족을 미리 아는 것이 현장 입력 흐름(구매·입고 등록)을 앞당긴다.
- 기준 방식은 장부 구조를 바꾸지 않고, 농장이 직접 정할 수 있어 현장 검증이 쉽다.
- 계획 기반 예측은 자재 소요량 모델이 먼저 필요해서 범위를 나눈다.

### 영향

- **API**: §6에 기준 조회·등록·변경 엔드포인트 추가(DDL 5·7 적용 완료, 2026-10-04·10-05).
- **화면**: SCR-MATERIAL-01에 기준 수량과 부족 배지, 기준 설정 [더보기] 항목.
- **알림**: `notification_log`의 트리거 도메인에 자재 부족을 추가하는 것은 `OTHER`로 처리한다(ADR-0052 범위 내).
- **Permission**: 신규 코드 없음(`MATERIAL_MANAGE`).

### 검증 방법

- 기준 10, 잔량 12에서 사용 차감으로 잔량 9가 되면 부족 알림이 한 번 발생하는지 확인.
- 입고로 잔량이 기준 위로 올라가도 알림이 나오지 않는지 확인.
- 단위가 다른 기준은 판정하지 않고 "단위 확인 필요"로 표시되는지 확인.

---

## ADR-0067. 인건비 단가 유형과 시간 입력 처리 (MVP 범위)

- **상태**: Accepted
- **결정일**: 2026-10-04
- **결정자**: 프로젝트 의사결정권자(권장안 확정 회신, 2026-10-04; DDL 5 승인, 2026-10-04)
- **관련 소스**: `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.9.md`(§4 인력, §5 작업일지), `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.11`(초안, SCR-LABOR-01), `database/ddl/001_create_tables.sql`(DDL 5 제안, 미적용)
- **관련 ADR**: ADR-0024(인력 표준 일당), ADR-0054(정정·재계산), ADR-0060(보류 항목), ADR-0053(장비 비용 구성)

### 문맥

`labor_rate_standard`는 인력 유형별 일당 하나만 가진다. 단가 유형(일·시간·작업·도급)이 없어서, 외주 인력의 비용과 시간 입력을 어떻게 계산할지 정해져 있지 않다(ADR-0060 보류).

### 결정

1. **인력 유형별 비용 기준**

| 인력 유형 | 비용 기준 | 현금 기준 | 경영원가 기준 |
|---|---|---|---|
| 자가 (SELF) | 표준 일당 × 작업 일수 | 0원 | 표준 일당 × 작업 일수 |
| 가족 (FAMILY) | 표준 일당 × 작업 일수 | 0원 | 표준 일당 × 작업 일수 |
| 고용 (HIRED) | 실지급 일당 × 작업 일수 | 실지급액 | 실지급액 |
| 외주·도급 (CONTRACTED) | 작업 단위 실제 계약 금액 | 계약 금액 | 계약 금액 |

2. **표준 단가 대상**: `labor_rate_standard`는 SELF, FAMILY, HIRED만 대상이다. CONTRACTED는 표준 단가를 등록하지 않는다. 도급 금액은 작업일지의 인력 투입 행에 실제 금액으로 입력한다.
3. **시간 입력**: 작업 시간(`work_hours`)은 기록만 하고 비용 계산에 쓰지 않는다. 비용은 작업 일수 기준이다.
4. **시간 → 일 환산**: 농장 설정 `labor_hours_per_day`(기본 8)을 두고, 시간을 입력하면 일 수를 제안만 한다(사용자가 확인). 제안 값을 저장할지는 사용자가 정한다.
5. **단가 적용**: 작업일지 저장 시점의 유효 단가를 행에 고정해 저장한다. 과거 인건비는 바뀐 단가로 재계산하지 않는다(FR-LABOR-06, ADR-0054).
6. **정정**: 인력 투입 행의 정정은 사유와 함께 하며, 인건비를 다시 계산한다(FR-LABOR-05).
7. **보류 해제**: ADR-0060의 "인건비 단가 유형" 보류를 이 ADR로 해제한다.

### DDL 5 (2026-10-04 적용 완료, 005_addendum_adr0066_0067.sql)

- `labor_usage.pay_basis TEXT NULL CHECK (pay_basis IN ('DAY', 'JOB'))`. 기존 행은 NULL을 DAY로 해석한다(기존 데이터 보존).
- `farm_business.labor_hours_per_day NUMERIC NULL DEFAULT 8`. 농장 설정.
- `labor_rate_standard`: 변경 없음. 적용 대상은 API 검증으로 제한한다(CONTRACTED 거부).

### 결정이유

- 자가·가족 노동은 현금 비용이 없고 경영원가만 있어야 한다는 기존 요구(FR-LABOR-03)와 맞는다.
- 외주는 일당이 아니라 작업 금액으로 지급되므로, 표준 일당을 억지로 적용하면 실제 비용과 달라진다.
- 시간을 비용에 쓰지 않으면 입력 기준이 하나로 정해져 계산이 흔들리지 않는다.

### 영향

- **API**: 작업일지 인력 투입(Core §5)에 `pay_basis` 추가, 표준 단가 등록(Core §7)에 CONTRACTED 거부, 농장 설정(Core §2)에 `labor_hours_per_day` 추가(DDL 5 적용 완료, 2026-10-04).
- **화면**: SCR-LABOR-01은 SELF·FAMILY·HIRED만 표시. SCR-WORK-M-01의 인력 입력에 "일 / 도급" 선택과 시간 → 일 제안을 표시.
- **Permission**: 신규 코드 없음.

### 검증 방법

- 자가 1인 3일: 경영원가 = 표준 일당 × 3, 현금 = 0.
- 외주 도급 500,000원: 현금·경영원가 모두 500,000원.
- 시간 8시간 입력 시 1일 제안이 나오고, 비용은 저장한 일 수 기준으로만 계산되는지 확인.
- 표준 단가 등록에서 CONTRACTED를 보내면 거부되는지 확인.

## ADR-0068. 판매 로트 선입선출(FIFO) 추천 방식 (추천만 제공)

- **상태**: Accepted
- **결정일**: 2026-10-05
- **결정자**: 프로젝트 의사결정권자(권장안 A 확정 회신, 2026-10-05)
- **관련 소스**: `docs/design/영농경영플랫폼_API명세_MVP-Extended_v1.4.md`(§6 판매 로트 배분, 추천 조회 추가), `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.11`(초안, SCR-SALE-01)
- **관련 ADR**: ADR-0014(재고 사건 원장), ADR-0055(저장 로트 판매 배분), ADR-0054(정정·취소 시 재고 복원), ADR-0060(FIFO 보류 항목)

### 문맥

ADR-0060에서 판매 FIFO 추천은 정책 미정으로 보류되었다. 로트 배분 판매(FR-SALE-03)에서 어느 로트를 먼저 팔지 판단할 기준이 없고, 오래된 로트가 저장 중 손실되는 위험이 있다.

### 결정

1. **추천만 제공한다(안 A).** 시스템은 판매 등록 화면에서 로트의 추천 순서와 추천 배분량을 보여 준다. 배분은 사용자가 확정하며, 추천과 다르게 고칠 수 있다.
2. **추천 기준**: 입고일(`storage_lot`의 입고일)이 오래된 순서. 같은 입고일이면 로트 식별자 순서. 잔량이 0 이하인 로트와 폐기 승인 대기 중인 로트는 제외한다.
3. **추천 배분량**: 판매 수량을 추천 순서대로 잔량에서 채운다. 합계가 판매 수량과 같아야 하며, 잔량이 모자라면 모자란 수량을 명시한다.
4. **자동 확정 금지**: 추천 결과로 재고가 차감되지 않는다. 차감은 사용자가 확정한 배분으로만 일어난다(ADR-0054).
5. **추천 조회**: 읽기 전용 엔드포인트 `GET /sales-logs/allocation-suggestion?crop_cycle_id=&sold_qty=`를 추가한다. 상태를 바꾸지 않는다.
6. **DDL 변경 없음.**

### 결정이유

- 추천만 하면 재고가 사용자 확인 없이 줄어드는 위험이 없다.
- 오래된 로트부터 쓰면 저장 손실과 품질 저하를 줄일 수 있다.
- 자동 배분(안 B)은 현장 확인 없이 재고를 차감해서 정정 비용이 크다. 추천 없음(안 C)은 기준이 없어 판단이 흔들린다.

### 영향

- **API**: Extended §6에 추천 조회 엔드포인트 추가(읽기 전용).
- **화면**: SCR-SALE-01의 로트 배분 영역에 추천 패널, "추천 적용"으로 채우기, 그대로 두기 선택.
- **권한**: `SALES_VIEW`(조회)로 충분하다. 확정은 기존 `SALES_CREATE`·`SALES_CONFIRM` 규칙을 따른다.

### 검증 방법

- 로트 A(입고 5일 전, 잔량 50), 로트 B(입고 2일 전, 잔량 80)에서 판매 60을 추천하면 A 50, B 10 순서인지 확인.
- 추천 조회 후 재고 잔량이 바뀌지 않는지 확인.
- 폐기 승인 대기 로트가 추천에서 빠지는지 확인.

## ADR-0069. 월마감 단위를 농장 단위로 확정

- **상태**: Accepted
- **결정일**: 2026-10-05
- **결정자**: 프로젝트 의사결정권자(A안 승인 회신, 2026-10-05)
- **관련 소스**:
  - `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.10.md`(§14 `close-monthly` 경로, §0.4 마감 행)
  - `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.11`(초안, SCR-CLOSE-01 G12 종결)
  - `database/ddl/001_create_tables.sql`(`close_period`: MONTHLY_CLOSE의 `crop_cycle_id` NULL 허용, 변경 없음)
- **관련 ADR**: ADR-0043(월마감 잠금 범위, 보완), ADR-0062 4차(마감 화면 맥락), ADR-0054(마감 후 409)
- **대체 ADR**: 없음(ADR-0043을 대체하지 않고 실행 경로만 정함)

### 문맥

ADR-0043은 월마감을 "특정 연월에 발생일이 속하는 작업일지·투입·비용 기록"의 잠금으로 정했다. 잠금 대상은 작형을 가로지르므로 실행 단위도 농장이어야 한다. 그런데 API 명세 v1.9는 월마감을 `POST /crop-cycles/{id}/close-monthly`로 두었다. 경로는 작형 하나를 마감하는 것처럼 읽히고, 요청 본문에는 작형이 없다. DDL의 `close_period`는 월마감 행에 `crop_cycle_id`가 NULL이어도 되도록 이미 농장 단위로 설계되어 있다. 화면설계(ADR-0062 4차)도 "마감은 농장 단위 기간 마감"으로 적었다. 경로만 불일치 상태였고, 설계 갭 G12로 기록되어 있었다.

### 고려한 선택지

1. **A (채택)**: `POST /farm-businesses/{id}/close-monthly`, 본문 `period_year_month`. 같은 연월의 농장 내 모든 작형 기록을 한 번에 잠근다.
2. B: 현행 작형 경로를 유지하고 서버가 농장 내 모든 작형에 적용. 경로가 작형 단위처럼 읽혀 혼동이 남는다.
3. C: 작형별 월마감. 한 달 안에 일부 작형만 잠기는 상태가 생기므로 ADR-0043의 연월 단위 잠금과 맞지 않는다.

### 결정

1. 월마감(MONTHLY_CLOSE)은 농장 단위로 실행한다. 경로는 `POST /farm-businesses/{id}/close-monthly`, 본문은 `period_year_month`(YYYY-MM)이다. 권한은 `CLOSE_PERIOD_CLOSE`로 그대로 둔다.
2. 잠금 범위는 ADR-0043 그대로다(작업일지·투입·비용의 발생일이 해당 연월인 기록). 판매·입금 등 다른 기록의 잠금 범위는 이 ADR에서 바꾸지 않는다.
3. 시즌마감(SEASON_CLOSE)은 작형 단위를 유지한다(`POST /crop-cycles/{id}/close-season`).
4. 재오픈은 `close_period_id` 기준으로 그대로 둔다(`POST /close-periods/{id}/reopen`). 농장 월마감과 작형 시즌마감 모두 같은 경로를 쓴다.
5. DDL은 변경하지 않는다. 월마감 행은 `farm_business_id`를 채우고 `crop_cycle_id`를 NULL로 둔다.

### 결정이유

- 잠금 대상이 연월 기준이므로 실행 단위도 연월 기준이어야 한다. 작형 단위로 실행하면 같은 달의 다른 작형 기록이 열린 채 남는다.
- 경로와 요청 본문, DDL, 화면 설계가 모두 농장 단위 전제로 일치한다. 불일치를 없애는 가장 작은 변경이다.

### 영향

- **API 명세 Core v1.9 → v1.10**: §14의 월마감 행 경로·설명 변경, §0.4 마감 행 변경. 시즌마감·재오픈 행은 변경 없음.
- **화면설계 Core v1.11(초안)**: SCR-CLOSE-01 API 갭 G12 종결. 와이어프레임 노트의 "경로 미확정" 문구 제거.
- **DDL**: 변경 없음.
- **권한**: 변경 없음.
- **잠금 범위 확장**(판매·입금 포함)은 본 ADR 대상이 아니다. 필요하면 ADR-0043 개정으로 따로 정한다.

### 검증 방법

- 농장 A의 2027-10 월마감 실행 후, 같은 달 작형 X·Y의 작업일지·비용 수정이 모두 `409 CLOSED_PERIOD`로 막히는지 확인한다.
- `close_period`에 `farm_business_id`가 채워지고 `crop_cycle_id`가 NULL인 행이 생기는지 확인한다.
- 재오픈 후 같은 연월의 작형 X·Y 기록 수정이 다시 가능해지는지 확인한다.

## ADR-0070. 월마감 잠금 범위를 판매·입금 기록까지 확장

- **상태**: Accepted
- **결정일**: 2026-10-05
- **결정자**: 프로젝트 의사결정권자(확인 회신, 2026-10-05: "월마감은 판매·입금까지 넓힐 것")
- **관련 소스**:
  - `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.11.md`(§0 마감 잠금 공통 규칙)
  - `database/ddl/001_create_tables.sql`(`sales_log.sold_at DATE`, `payment_log.paid_at DATE`; 변경 없음)
- **관련 ADR**: ADR-0043(월마감 잠금 범위 — 확장), ADR-0069(월마감 농장 단위), ADR-0054(마감 기간 쓰기 `409`)
- **대체 ADR**: 없음. ADR-0043 본문은 그대로 두고 잠금 범위만 넓힌다.

### 문맥

ADR-0043은 월마감을 작업일지·투입·비용 기록의 잠금으로 정했다. 그러나 판매와 입금은 월 단위로 마감되지 않아, 마감된 달에도 판매를 등록·확정·취소하거나 입금을 수정할 수 있었다. 이 상태에서는 마감된 달의 손익·비용 기준이 판매 쪽에서 계속 바뀌어 "마감된 기록은 바뀌지 않는다"는 원칙(ADR-0043 검증 방법)이 깨진다. 확인 회신으로 판매·입금까지 잠금에 포함하기로 했다.

### 결정

1. 월마감(MONTHLY_CLOSE)의 잠금 대상에 다음을 추가한다.
   - **판매 기록**(`sales_log`): 판매일(`sold_at`)이 마감 연월에 속하는 판매의 등록·수정·확정·취소.
   - **입금 기록**(`payment_log`): 입금일(`paid_at`)이 마감 연월에 속하는 입금의 등록·수정·취소.
2. 기준일은 **업무가 발생한 날짜**(`sold_at`, `paid_at`)다. 확정 처리나 입금 수정을 하는 날짜가 아니다. 그래서 열린 달에 한 판매를 마감된 달에 확정하려 하면 `409`가 된다.
3. 마감된 연월에 속하는 판매·입금의 쓰기 요청은 모두 `409 CLOSED_PERIOD`로 거부하고, 재오픈(FR-AUTH-22) 안내를 반환한다.
4. 재오픈은 ADR-0069와 같이 `close_period_id` 기준이다. 재오픈하면 판매·입금 쓰기도 함께 열린다.
5. **정산(`settlement_log`)은 이번 확장에 넣지 않는다.** 사용자 회신은 "판매·입금"이었다. 정산 확정일 기준 잠금 여부는 별도 확인 대상이다(아래 "확인 필요").
6. 시즌마감의 잠금 범위(작형 전체, 판매·정산 포함, ADR-0043)는 그대로 둔다.
7. DDL은 변경하지 않는다.

### 결정이유

- 판매·입금은 손익과 미수금의 원천이다. 마감된 달의 비용·작업만 잠기면 손익이 한쪽에서만 고정되는 불일치가 생긴다.
- 발생일 기준은 ADR-0069의 "연월 단위 잠금"과 같은 축이다. 기록 날짜만 보면 어느 달이 잠기는지 항상 명확하다.

### 고려한 선택지

1. **A (채택)**: 판매·입금을 발생일 기준으로 잠금. 정산은 제외.
2. B: 판매·입금 외에 정산까지 잠금. 정산 확정일 기준이 아직 정해지지 않아 보류.
3. C: 잠금을 바꾸지 않고 판매·입금은 마감 후에도 자유롭게 수정. 사용자 회신과 맞지 않는다.

### 영향

- **API 명세 Core v1.11**: §0 마감 잠금 규칙에 판매·입금을 명시. `sales-logs`의 등록·수정·확정·취소와 `payments`의 등록·수정·취소가 해당 연월이면 `409`.
- **화면설계**: SCR-SALE-02, SCR-SETTLE-02는 마감된 달의 행을 읽기 전용으로 표시한다. SCR-CLOSE-01 설명에 판매·입금 포함을 적는다.
- **권한**: 변경 없음.
- **DDL**: 변경 없음.

### 확인 필요

- 정산(`settlement_log`) 확정·취소를 판매일 기준으로 잠글지, 정산일 기준으로 잠글지, 또는 잠금에서 뺄지. 사용자 확인 후 ADR-0070 개정 또는 후속 ADR로 정한다.

### 검증 방법

- 농장 A의 2027-10 마감 후, 2027-10-15에 발생한 판매의 확정·취소와 2027-10-20 입금의 수정이 `409`인지 확인.
- 2027-11 판매를 열린 달에 확정하면 성공하는지 확인.
- 재오픈 후 2027-10 판매·입금 쓰기가 다시 가능한지 확인.

## ADR-0071. 초대받은 사람의 거절 API 추가

- **상태**: Accepted
- **결정일**: 2026-10-05
- **결정자**: 프로젝트 의사결정권자(확인 회신 요청에 따라 검토, 2026-10-05 추가 여부 판단)
- **관련 소스**:
  - `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.11.md`(§14 초대 관련 행)
  - `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.11`(SCR-ACCOUNT-04 거절 Action, SCR-ACCOUNT-03 상태 표시)
  - `database/ddl/001_create_tables.sql`(`farm_business_invitation.status`에 `DECLINED`, `responded_at` 이미 존재; 변경 없음)
- **관련 ADR**: ADR-0030(소속 초대), ADR-0054(상태 전이·정정 패턴), FR-AUTH-11(초대-수락), FR-AUTH-24(초대 회수)
- **대체 ADR**: 없음

### 문맥

초대 흐름은 발송(`POST /farm-businesses/{id}/invitations`), 수락(`POST /invitations/{id}/accept`), 발송자 회수(`POST /invitations/{id}/cancel`)만 정의되어 있었다. DDL에는 초대받은 사람의 거절을 뜻하는 `DECLINED` 상태와 `responded_at` 컬럼이 이미 있다. 그러나 거절을 실행하는 API가 없었다. E1 화면설계는 SCR-ACCOUNT-04에 거절 Action을 두었고, 설계 갭 G13으로 기록되어 있었다.

### 고려한 선택지

1. **A (채택)**: `POST /invitations/{id}/decline` 추가. 초대받은 사람이 `PENDING` 초대를 `DECLINED`로 바꾼다.
2. B: 거절 API를 두지 않는다. 받은 사람은 아무 조치도 못 하고, 발송자는 초대를 회수할 때까지 "대기"를 본다. 같은 번호에 대기 중인 초대가 있으면 재초대도 막힌다(409). 현장에서 잘못 보낸 초대가 정리되지 않는다.
3. C: 거절을 수락 API의 파라미터로 처리한다(`accept` + `decision`). 수락 행의 의미가 흐려지고 권한 검사가 섞인다.

### 결정

1. `POST /invitations/{id}/decline`을 추가한다. 본문은 선택 항목 `reason`이다.
2. **본인만 가능**: 로그인 사용자의 휴대폰번호가 `invited_phone_number`와 같아야 한다. 아니면 `403 PERMISSION_DENIED`.
3. **상태 조건**: `status='PENDING'`일 때만 가능하다. 그 밖의 상태는 `409 INVALID_STATE_TRANSITION`.
4. **효과**: `status='DECLINED'`, `responded_at` 기록, `audit_log` 기록. 소속(`user_farm_business`)과 역할(`user_farm_role`)은 만들지 않는다.
5. **재초대**: `DECLINED`는 대기 중 초대로 세지 않는다. 발송자는 같은 번호로 다시 초대할 수 있다.
6. **권한 코드**: 별도 Permission을 두지 않는다(수락과 같이 본인 인증만 필요). FR-AUTH-11 범위다.
7. **DDL 변경 없음.**

### 결정이유

- 받는 사람이 거절할 수 없으면 초대 상태가 현실과 어긋나고, 발송자는 해결 방법이 회수뿐이다. 사용자 흐름에서 빠진 부분이다.
- DDL이 이미 `DECLINED`를 두었으므로, API만 추가하는 것이 설계 의도와 맞다.
- 수락과 같은 권한 범위(본인 인증)라서 보안 위험이 늘지 않는다.

### 영향

- **API 명세 Core v1.11**: §14에 거절 행 추가.
- **SCR-ACCOUNT-04**: 거절 Action이 실제 API와 연결된다. G13 종결.
- **SCR-ACCOUNT-03**: `DECLINED`를 읽기 전용 상태로 표시한다(E1 화면설계에 이미 있음).
- **알림**: 발송자에게 거절 알림은 두지 않는다. 필요하면 후속 결정(알림 채널은 ADR-0052 범위).

### 연계로 확인된 갭 (이번 ADR에서 결정하지 않음)

- **G14(초대 만료)**: `farm_business_invitation`에 만료 시각(`expires_at`) 컬럼이 없다. 따라서 `EXPIRED` 상태를 만들 수 없고, E1 화면설계의 "만료된 초대" 안내가 실제로 나올 수 없다. 만료 기간 정책과 DDL 추가(DDL 6 후보)는 별도 결정이 필요하다.

### 검증 방법

- 초대받은 사람이 거절하면 `status=DECLINED`, `responded_at`이 기록되고 `user_farm_business`가 생기지 않는지 확인.
- 다른 휴대폰번호 계정이 거절을 호출하면 `403`인지 확인.
- 거절된 번호로 재초대하면 `409` 없이 새 초대가 생기는지 확인.
- `ACCEPTED`/`CANCELLED` 초대에 거절을 호출하면 `409`인지 확인.

## ADR-0072. 초대 만료 정책 (발송 후 6일, `expires_at`, 지연 전환)

- **상태**: Accepted
- **결정일**: 2026-10-05
- **결정자**: 프로젝트 의사결정권자(확인 회신, 2026-10-05: "발송 후 6일과 expires_at를 DDL에 추가")
- **관련 소스**:
  - `database/ddl/001_create_tables.sql`(`farm_business_invitation.expires_at TIMESTAMPTZ NOT NULL DEFAULT now() + interval '6 days'`)
  - `database/ddl/006_addendum_adr0072_0073.sql`(DDL 6: 기존 행 백필 + NOT NULL, 2026-10-05 실 DB 적용 완료)
  - `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.12.md`(§14 초대 행)
- **관련 ADR**: ADR-0071(초대 거절, G14 연계), ADR-0054(상태 전이·정정 패턴), FR-AUTH-11(초대-수락)
- **대체 ADR**: 없음

### 문맥

`farm_business_invitation`에는 만료 시각이 없었다. 그래서 `EXPIRED` 상태를 만들 수 없었고(설계 갭 G14), 화면설계 SCR-ACCOUNT-04의 "만료된 초대" 안내도 실제로 나올 수 없었다. 오래된 초대가 영원히 "대기"로 남아 같은 번호의 재초대를 막는 문제도 있었다. 확인 회신으로 발송 후 6일 만료를 정했다.

### 결정

1. **만료 기간**: 발송 시각(`invited_at`)부터 6일(144시간). 만료 시각은 `expires_at`에 저장한다. 서버가 발송 시 `invited_at + 6 days`로 계산해 넣는다.
2. **DDL**: `farm_business_invitation.expires_at TIMESTAMPTZ NOT NULL`을 추가한다. 기본값은 `now() + interval '6 days'`다. 기존 DB 적용은 DDL 6(`006_addendum_adr0072_0073.sql`)에서 백필 후 NOT NULL로 바꾼다.
3. **지연 전환(lazy expiry)**: 별도 배치 없이, 초대를 처리하는 시점에 판정한다. `PENDING`이고 현재 시각이 `expires_at`을 넘으면 `accept`·`decline` 호출은 `status='EXPIRED'`로 바꾸고 `409 INVALID_STATE_TRANSITION`을 반환한다(메시지: "초대가 만료되었습니다").
4. **조회**: 초대 목록(발송자 화면)은 `expires_at`이 지난 `PENDING`을 `EXPIRED`로 표시한다. 조회 시점에 상태를 다시 쓰지 않는다. 단, 목록 조회가 행을 바꾸지 않도록 판정만 한다.
5. **재초대**: `EXPIRED`는 대기 초대로 세지 않는다. 같은 번호로 새로 보낼 수 있다.
6. **취소**: 만료된 `PENDING`도 발송자가 `cancel`로 회수할 수 있다. 상태는 `CANCELLED`로 바뀐다.

### 결정이유

- 6일은 현장 확인과 수락에 충분한 기간이면서, 오래된 초대가 같은 번호를 막는 기간을 줄인다.
- 배치 작업은 운영 부담을 늘리므로, 처리 시점 판정으로 충분하다. 상태 정합성은 `accept`·`decline`·`cancel`이 막는다.
- 행을 조회 중에 바꾸지 않으면 조회 API에 부작용이 생기지 않는다.

### 고려한 선택지

1. **A (채택)**: 발송 후 6일, `expires_at` 컬럼, 처리 시점 판정.
2. B: 만료 없음. 대기 초대가 무한히 남는다. 기각(G14의 원인).
3. C: 배치로 주기적 `EXPIRED` 전환. 운영 작업이 늘고, 배치 실패 시 상태가 틀어진다.

### 영향

- **DDL**: `001_create_tables.sql`의 `farm_business_invitation`에 `expires_at`을 추가한다. `006_addendum_adr0072_0073.sql`로 기존 DB 적용 방법을 기록한다. 실제 DB 적용은 승인 후 별도 실행한다.
- **API 명세 Core v1.12**: 초대 발송 응답에 `expires_at`을 포함하고, `accept`·`decline`의 만료 규칙을 명시한다.
- **화면설계**: SCR-ACCOUNT-03 상태 "만료(EXPIRED)"와 SCR-ACCOUNT-04 "만료된 초대" 안내가 실제로 동작한다. G14 종결.
- **권한**: 변경 없음.

### 검증 방법

- 발송 시각 6일 후의 `accept` 호출이 `409`이고 상태가 `EXPIRED`로 바뀌는지 확인.
- 5일 23시간 시점의 `accept`는 성공하는지 확인.
- 만료된 번호로 재초대하면 새 초대가 생기는지 확인.
- 기존 행 백필 후 `expires_at IS NULL` 행이 0건인지 확인.

## ADR-0073. 정산 확정·취소의 마감 잠금 기준을 판매일로 확정

- **상태**: Accepted
- **결정일**: 2026-10-05
- **결정자**: 프로젝트 의사결정권자(확인 회신, 2026-10-05: "정산 확정·취소를 판매일 기준으로 잠금")
- **관련 소스**:
  - `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.12.md`(§0 마감 잠금, §12 정산 행)
  - `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.12`(SCR-SETTLE-01 §2)
  - `database/ddl/001_create_tables.sql`(`settlement_log.sales_log_id` → `sales_log.sold_at`; 변경 없음)
- **관련 ADR**: ADR-0070(판매·입금 잠금 확장), ADR-0069(월마감 농장 단위), ADR-0043(잠금 원칙)
- **대체 ADR**: 없음

### 문맥

ADR-0070은 월마감 잠금에 판매·입금을 넣었지만 정산은 확인 대기로 남겼다. 정산 확정과 취소는 판매 한 건에 딸린 기록이다. 정산 자체의 날짜(정산일)는 기록에 별도 발생일 컬럼으로 없고, 정산은 `sales_log`에 연결된다.

### 결정

1. **정산 확정·취소**(`POST /sales-logs/{id}/settlement`, `POST /settlements/{id}/cancel`)는 연결된 판매의 `sold_at`이 마감된 연월이면 `409 CLOSED_PERIOD`로 거부한다.
2. 기준일은 판매일(`sales_log.sold_at`)이다. 정산을 실제로 한 날짜가 아니다. 판매가 열린 달이면 정산은 마감된 달에도 가능하다. 판매가 마감된 달이면 정산은 열린 달에도 막힌다.
3. **정산 입금**(`payment_log`)은 ADR-0070대로 입금일(`paid_at`) 기준을 유지한다. 판매가 열린 달이라도 입금일이 마감된 달이면 입금은 막힌다.
4. 재오픈은 판매 연월의 `close_period` 재오픈으로 풀린다.
5. DDL은 변경하지 않는다.

### 결정이유

- 정산은 판매의 금액 확정이므로, 판매와 같은 기준을 따르면 판매·정산이 같은 달 단위로 함께 잠긴다. 판매는 잠겼는데 정산만 열려 금액이 바뀌는 상태를 막는다.
- 정산 날짜 컬럼을 새로 만들지 않아도 된다(DDL 변경 없음).

### 고려한 선택지

1. **A (채택)**: 판매일(`sold_at`) 기준. 판매와 정산을 같은 연월 단위로 묶는다.
2. B: 정산일 기준. 정산일 컬럼이 없어 DDL 추가가 필요하다. 판매와 정산이 서로 다른 달에 잠겨 금액 정합성이 깨질 수 있다.
3. C: 잠금에서 제외. 마감된 판매의 금액이 정산으로 계속 바뀔 수 있다. ADR-0070 취지와 맞지 않는다.

### 영향

- **API 명세 Core v1.12**: §0 마감 잠금 규칙에 정산 확정·취소를 추가. §12의 정산 확정·취소 행에 마감 규칙을 명시.
- **화면설계**: SCR-SETTLE-01은 마감된 판매의 정산 행을 읽기 전용으로 표시한다.
- **DDL**: 변경 없음.

### 검증 방법

- 2027-10 판매를 마감한 뒤 같은 판매의 정산 확정이 `409`인지 확인.
- 2027-10 판매의 정산 취소가 `409`인지 확인.
- 2027-11 판매의 정산 확정은 성공하는지 확인.
- 2027-10 판매 정산의 입금이 입금일이 2027-11이면 성공하는지 확인(ADR-0070 규칙).

## ADR-0074. 농가 데이터 이용 동의 기록 모델

- **상태**: Accepted
- **결정일**: 2026-10-05
- **결정자**: 프로젝트 의사결정권자(Phase 0 확인 회신, 2026-10-05: FR-CONSENT를 MVP에 포함)
- **관련 소스**:
  - `database/ddl/001_create_tables.sql`(`farm_data_policy`, `consent_log`; 변경 없음)
  - `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.13.md`(§14 데이터 이용 정책·동의 엔드포인트)
  - `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.13`(SCR-ACCOUNT-02 동의 섹션)
- **관련 ADR**: ADR-0020(감사로그), ADR-0030(농가 단위 계정), BMD-0015(opt-in), BMD-0019(MVP 포함)
- **대체 ADR**: 없음

### 문맥

BMD-0019로 FR-CONSENT-01~04가 MVP에 포함되었다. DDL에는 이미 `farm_data_policy`(농가 단위 이용 범위, 기본 FARM_ONLY)와 `consent_log`(동의 이력)가 있다. 동의 내용을 저장할 새 구조가 필요한지, 기존 구조로 충분한지 정해야 한다.

### 결정

1. **저장 구조**: 기존 두 테이블을 그대로 쓴다. DDL 변경은 없다.
   - `farm_data_policy`: 농가당 1행. `data_use_scope` ∈ {`FARM_ONLY`, `ANONYMOUS_STATISTICS_OPT_IN`}. 기본값 `FARM_ONLY`.
   - `consent_log`: 동의 사건을 행으로 기록한다. `consent_type` ∈ {`ANONYMOUS_STATISTICS`, `AI_TRAINING`}.
2. **동의 부여**: `granted_at`을 채운 새 행을 추가한다. 기존 행은 고치지 않는다.
3. **철회**: `revoked_at`을 가진 **새 행**을 추가한다(`granted_at`은 NULL). 부여 행은 수정하지 않는다. 물리 삭제는 금지한다(ADR-0019 원칙). 개정 2026-10-05: 이전 문구(마지막 행 갱신)는 검증 문장(3행)과 맞지 않아 바꿨다.
4. **항목 분리**: `ANONYMOUS_STATISTICS`와 `AI_TRAINING`은 별도 행으로 관리한다. 한쪽을 철회해도 다른 쪽은 바뀌지 않는다(FR-CONSENT-04).
5. **권한**: 정책 변경과 동의 부여·철회는 FARM_OWNER만 가능하다. 조회는 ACCOUNT_MANAGE 이상이다. 변경마다 `audit_log`에 기록한다.
6. **기본값**: 정책이 없으면 `FARM_ONLY`로 본다. 익명통계 동의가 없으면 집계 대상에서 제외한다(opt-in).
7. **배치**: 화면은 기존 SCR-ACCOUNT-02의 "데이터 이용" 섹션으로 둔다. 새 화면을 만들지 않는다(이번 결정으로 화면 수는 55개 유지). 세부 배치는 화면설계 Phase 4에서 확정한다.

### 결정 이유

- 기존 테이블이 BMD-0015 검증 조건(동의 여부 기록, 철회 시 제외)을 이미 담고 있다. 새 구조를 만들면 중복이 생긴다.
- 철회를 행 추가로 처리하면 "언제 동의했고 언제 철회했는지"가 그대로 남는다. 분쟁 시 증명에 필요하다.

### 고려한 선택지

1. **A(채택)**: 기존 두 테이블, 행 추가 방식.
2. B: 동의 항목별 현재 상태 컬럼을 `farm_data_policy`에 추가. 이력이 사라지므로 기각.
3. C: 동의 문서 버전 테이블을 추가. 필요성은 있으나 아직 약관 문구가 확정되지 않아 보류. 확정 시 별도 ADR로 다룬다.

### 확인 필요(후속)

- 동의 문구의 버전(약관 버전) 관리는 현재 구조에 없다. 개인정보 처리방침 확정 시 `consent_log`에 버전 열을 추가하는 DDL을 별도 제안한다.

### 영향

- **API**: §14에 정책 조회·변경, 동의 부여·철회, 동의 이력 조회 엔드포인트를 추가한다(v1.13).
- **권한 매핑표**: 기존 ACCOUNT_MANAGE, ACCOUNT_VERIFY와 구분되는 동의 권한 코드가 필요한지 Phase 6에서 판단한다.
- **DDL**: 변경 없음.

### 검증 방법

- 동의 부여 → 철회 → 재부여 시 `consent_log`에 3행이 남는지 확인한다.
- 익명통계 동의만 철회했을 때 AI 학습 동의 행이 그대로인지 확인한다.
- FARM_OWNER가 아닌 역할의 변경 요청이 `403`인지 확인한다.

## ADR-0075. 화면 소속 단계와 기능 활성 단계 분리

- **상태**: Accepted
- **결정일**: 2026-10-05 (게이트 방식 확정: 2026-10-05 확인 회신)
- **결정자**: 프로젝트 의사결정권자(Phase 0 확인 회신, 2026-10-05: 확장 기능이 붙는 Core 화면은 Core에 유지, 확장 영역은 비활성 표시)
- **관련 소스**:
  - `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.13`(7개 화면)
  - `docs/BUSINESS_MODEL_DECISIONS.md`(BMD-0018 예외 조항)
- **관련 ADR**: ADR-0055(저장·재해 손익 규칙), ADR-0068(FIFO 추천), BMD-0018
- **대체 ADR**: 없음. BMD-0018의 FR 단계 구분은 유지하고, 화면 소속 기준만 보완한다.

### 문맥

BMD-0018은 FR 단위로 Core/Extended를 나눈다. FR-SALE-03(저장 로트 배분)은 Extended로 이동했다. 그런데 SCR-SALE-01은 Core 화면이면서 로트 배분 모드를 포함한다. 화면을 Core에서 Extended로 옮기면 Core 화면 수와 Core 판매 흐름이 바뀐다. 사용자는 화면을 Core에 유지하기로 했다.

### 결정

1. **화면 소속은 Core 유지**: SCR-SALE-01, SCR-SALE-02, SCR-PROFIT-01, SCR-MASTER-04, SCR-HOME-M-01, SCR-NOTIF-01, SCR-HARV-01은 MVP-Core 화면으로 둔다.
2. **기능 단계는 FR 기준 그대로**: 화면 안의 확장 기능은 BMD-0018의 FR 단계를 따른다. 예를 들어 SCR-SALE-01의 로트 배분 모드(FR-SALE-03)와 FIFO 추천(ADR-0068)은 MVP-Extended 기능이다.
3. **게이트 표시(확정, 2026-10-05 확인 회신)**: 화면 명세에서 확장 기능 영역은 숨기지 않고 **비활성으로 표시**한다. 영역 제목에 "MVP-Extended 기능" 표기를 붙이고, "Extended 단계에서 활성화"라는 안내 문구를 보인다. 비활성 영역의 입력과 실행 버튼은 모두 막는다. 화면 구성 자체는 Core 범위 안에서 완성한다.
4. **Core 단독 동작 보장**: 확장 기능을 끈 상태에서 Core 판매(직접 차감, FR-SALE-06)와 손익이 완결되어야 한다.

### 결정 이유

- 화면 단위로 Core를 정하면 판매·손익 같은 핵심 화면의 완결성을 유지할 수 있다.
- 기능 단위 게이트를 두면 BMD-0018의 구현 순서(Core 먼저 검증)를 깨지 않는다.

### 영향

- **화면설계 Core v1.13**: 7개 화면의 확장 기능 영역을 게이트 표기로 구분한다. 화면 수는 변하지 않는다.
- **Extended 화면설계**: 확장 기능이 Core 화면에 붙는 경우 Extended 명세에서 해당 영역을 참조한다.
- **PRD**: FR 단계는 변경하지 않는다.

### 확인 필요

- 비활성 전환 방식(기능 플래그 등)은 구현 단계에서 정한다. 설계에서는 비활성 표시 규칙만 정한다.

### 검증 방법

- Core 릴리스 설정에서 SCR-SALE-01이 Core 직접 차감 흐름만으로 판매 등록·확정·손익 반영이 되는지 확인한다.
- Core 릴리스에서 확장 영역이 비활성 표시와 안내 문구로 보이고 입력이 막히는지 확인한다.
- Extended 단계에서 같은 영역이 활성화되는지 확인한다.

## ADR-0076. 장비 분류·상세의 단일 원천을 code_detail(EQUIPMENT_TYPE)로 확정

- **상태**: Accepted
- **결정일**: 2026-10-05
- **결정자**: 프로젝트 의사결정권자(Phase 1 결정 회신, 2026-10-05: 방안 A 진행, FR-EQUIP-05 문구 변경 없음)
- **관련 소스**:
  - `database/ddl/001_create_tables.sql`(`equipment_usage.equipment_code_id` → `code_detail`, code_category='EQUIPMENT_TYPE'; 변경 없음)
  - `docs/prd/영농경영플랫폼_요구사항정의서_v1.18.docx`(FR-EQUIP-05, FR-EQUIP-06; FR-EQUIP-05 문구는 유지)
  - `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.13.md`(§8 장비, 작업일지 장비 투입, 예정)
- **관련 ADR**: ADR-0026(장비 대분류 원칙), ADR-0036(7종 확정), ADR-0053(비용 세부항목은 code_detail 계층), ADR-0005(투입 사건 구조)
- **대체 ADR**: 없음

### 문맥

장비 분류는 세 곳에 흩어져 있었다. (1) ADR-0036의 상세 7종과 대분류 2종, (2) `equipment_usage.equipment_code_id`의 code_detail 참조, (3) 작업 입력의 자유입력 장비명(`equipment_name`). 입력 화면에서 이름만 받으면 코드 집계와 어긋난다. FR-EQUIP-05의 "상세코드(개별 장비)" 문구는 종류 단위 상세와 충돌하지만, 사용자 결정으로 문구는 바꾸지 않는다. 대신 이 ADR에서 상세의 의미를 "장비 종류"로 고정한다.

### 결정

1. **단일 원천**: 장비 분류·상세는 `code_detail`(code_category='EQUIPMENT_TYPE')만으로 관리한다. 별도 장비 마스터 테이블은 만들지 않는다(방안 B 기각).
2. **계층**: 대분류(COMMON·RICE_SPECIFIC)는 `code_detail.parent_detail_id`로 상세 7종과 연결한다. COMMON 소속은 TRACTOR·DRONE·CULTIVATOR·TRUCK, RICE_SPECIFIC 소속은 TRANSPLANTER·COMBINE·DRYER다(ADR-0036).
3. **시드**: 대분류 2종과 상세 7종을 MASTER-01의 시드 목록에 넣는다. 카테고리 목록에 EQUIPMENT_TYPE을 추가한다.
4. **작업 입력**: 장비 투입 행은 장비 코드를 필수로 고른다. 장비명은 선택된 코드의 명칭으로 자동 채운다. 장비명 직접 입력은 허용하지 않는다.
5. **개별 장비 식별**: 개별 기계를 구분해야 할 경우 `equipment_usage.extra_data`에 `unit_label`을 둔다. 집계는 코드 기준으로만 한다. 개별 장비 마스터는 POST-MVP 후보로 남긴다.
6. **집계**: 장비 비용과 사용 이력 집계(SCR-EQUIP-01)는 상세코드 기준으로 한다. 대분류 단위 합계는 parent 계층으로 계산한다.
7. **DDL**: 변경 없음. `equipment_name`은 NOT NULL을 유지하고 코드 선택 시 채운다.

### 결정 이유

- 코드가 단일 원천이면 집계와 입력이 같은 값을 쓴다. 이름 자유입력은 같은 장비가 여러 이름으로 쌓여 집계가 어긋난다.
- 기존 DDL과 code_detail 구조를 그대로 쓰므로 DDL 변경과 신규 테이블이 없다.

### 고려한 선택지

1. **방안 A(채택)**: code_detail 단일 원천, 개별 식별은 extra_data.
2. 방안 B: 개별 장비 마스터(`equipment_unit`) 신설. 장비별 배분이 필요해질 때 검토한다. 지금은 DDL 변경과 입력 부담이 커서 기각.

### 영향

- **API 명세 Core v1.13**: 장비 투입 요청에서 `equipment_code_id` 필수, `equipment_name`은 서버가 코드에서 채운다.
- **화면설계 Core v1.13**: SCR-EQUIP-01 집계 기준 명시, SCR-MASTER-01 카테고리 목록에 EQUIPMENT_TYPE 추가, 작업 입력 화면의 장비 선택 필드를 코드 선택으로 바꾼다.
- **PRD**: FR-EQUIP-05 문구 변경 없음. ADR-0076이 "상세 = 장비 종류" 해석을 고정한다.
- **DDL**: 변경 없음.

### 검증 방법

- 장비 투입 시 코드 없이 저장 요청이 `422`인지 확인.
- 같은 장비 종류의 여러 입력이 상세코드 기준으로 한 행에 합산되는지 확인.
- 대분류 COMMON 합계가 소속 상세 4종의 합과 같은지 확인.

## ADR-0077. 자재 대분류 고정 분류 사용과 안전재고 품목 키 정규화

- **상태**: Accepted
- **결정일**: 2026-10-05
- **결정자**: 프로젝트 의사결정권자(Phase 1 결정 회신, 2026-10-05: 방안 A 진행)
- **관련 소스**:
  - `database/ddl/001_create_tables.sql`(`input_usage.material_type` CHECK 4종, `material_detail.material_detail_code_id`)
  - `database/ddl/005_addendum_adr0066_0067.sql`(`material_safety_stock`)
  - `database/ddl/007_draft_adr0076_0078.sql`(초안: 안전재고 키 열 추가, 미적용)
  - `docs/prd/영농경영플랫폼_요구사항정의서_v1.18.docx`(FR-MATERIAL-05 문구 개정 예정, PRD v1.19)
- **관련 ADR**: ADR-0023(상세 자유텍스트), ADR-0027(대분류·상세 정합화), ADR-0035(상세코드 마스터 유예), ADR-0066(안전재고)
- **대체 ADR**: 없음. ADR-0027의 `material_type_master` 표현만 정정한다.

### 문맥

ADR-0027은 대분류를 `material_type_master`로 코드 관리한다고 했으나, DDL에 해당 테이블이 없다. 실제로는 `input_usage.material_type`이 고정 CHECK 4종이다. 같은 분류를 `material_detail.material_detail_code_id`(code_category='MATERIAL_TYPE')로도 연결할 수 있어 원천이 둘이다. FR-MATERIAL-05는 시스템관리자가 대분류를 관리한다고 쓰지만, CHECK 구조에서는 관리 기능이 없다. 안전재고(ADR-0066)는 자유텍스트 품목명과 단위로 비교하므로 표기 차이에 취약하다.

### 결정

1. **대분류는 고정 분류 4종을 사용한다(방안 A)**: SEED·FERTILIZER·PESTICIDE·OTHER. 원천은 `input_usage.material_type` CHECK 하나다. 관리자 편집 기능은 두지 않는다.
2. **중복 원천 정리**: `material_detail.material_detail_code_id`는 이 결정 후 사용하지 않는다. 설계에서 입력 항목으로 쓰지 않는다. DDL 열 제거는 별도 승인 후 판단한다.
3. **FR-MATERIAL-05 문구**: "관리"를 "고정 분류 사용"으로 고치는 것을 PRD v1.19에서 반영한다. 이 ADR이 근거다.
4. **품목 키 정규화(안전재고 비교 키)**: 비교 키는 `material_type` + `material_name_key` + `unit`이다. `material_name_key`는 품목명에 다음을 적용한 값이다.
   - 앞뒤 공백 제거, 연속 공백 1칸으로 축약
   - 영문은 소문자로, 전각 문자는 반각으로 변환
   - 공백을 모두 제거한 값을 키로 저장한다(표시용 `material_name`은 입력 원문을 유지)
5. **입력 보조**: 품목명 입력 시 같은 농장의 기존 품목명을 제안한다. 같은 키의 기존 품목명이 있으면 기존 표기를 쓰도록 안내한다. 강제 차단은 하지 않는다.
6. **안전재고 기준**: 기준은 키 단위로 저장한다. 단위가 다르면 UNIT_CHECK(ADR-0066)를 유지한다.
7. **DDL**: 초안은 `007_draft_adr0076_0078.sql`에 있다. 적용은 승인 후 실행한다.

### 결정 이유

- 대분류가 고정이면 원천은 CHECK 하나로 충분하고, 관리 기능과 정합성 검증을 함께 없앨 수 있다.
- 품목명은 자유텍스트를 유지하되 키를 정규화하면 현장 입력의 자유도와 안전재고 비교의 정확도를 함께 얻는다.

### 고려한 선택지

1. **방안 A(채택)**: 고정 분류 CHECK, 품목명 키 정규화.
2. 방안 B: `MATERIAL_TYPE`을 code_detail 단일 원천으로 두고 관리 화면 추가. CHECK 제거와 관리 화면이 필요해 DDL과 화면 범위가 커진다. 분류 변경 요구가 생기면 그때 재검토한다.

### 영향

- **PRD v1.19**: FR-MATERIAL-05 문구 변경(관리 → 고정 분류 사용). FR-MATERIAL-06은 POST-MVP 유지.
- **API 명세 Core v1.13**: §6 자재 입력의 `material_type`은 4종 고정 값. 안전재고 요청의 키는 `material_type`, `material_name`, `unit`이며, 서버가 `material_name_key`를 만든다.
- **화면설계 Core v1.13**: SCR-MATERIAL-01 기준 등록 화면에 대분류 선택(고정 4종)과 품목명 제안 표시를 넣는다.
- **DDL 7(초안)**: `material_safety_stock`에 `material_type`, `material_name_key` 추가.

### 검증 방법

- "비료A", "비료 A", " 비료A "가 같은 `material_name_key`가 되는지 확인.
- 같은 키 품목의 안전재고 판정이 한 번만 적용되는지 확인.
- 대분류 값으로 CHECK 밖의 값이 들어오면 `422`인지 확인.

## ADR-0078. 벼 생육단계별 필수 조사 항목(제안안 채택)

- **상태**: Accepted
- **결정일**: 2026-10-05
- **결정자**: 프로젝트 의사결정권자(Phase 1 결정 회신, 2026-10-05: 제안안 진행)
- **관련 소스**:
  - `docs/analysis/영농경영플랫폼_첨부문서_통합분석보고서_v1.1.docx`(RICE-GROW-003 출수율 0~100%, RICE-GROW-004 등숙 조사 시 도복여부 필수)
  - `docs/DECISIONS.md` ADR-0028(벼 생육단계 10종)
  - `database/ddl/001_create_tables.sql`(`growth_observation`: 현재 초장·분얼수·엽색·출수일)
  - `database/ddl/007_draft_adr0076_0078.sql`(초안: 열 3개 추가, 미적용)
- **관련 ADR**: ADR-0028(생육단계 10종), ADR-0056(측정값 최소 1개), FR-GROW-03
- **대체 ADR**: 없음

### 문맥

생육조사 필수 항목을 확정할 기준이 필요했다. 공식 표준 조사 기준서(농촌진흥청)는 원문을 확인하지 못했다. 사용자는 제안안으로 진행하도록 결정했다. 출수율·등숙상태·도복여부는 분석보고서의 검증 규칙(RICE-GROW-003·004)을 구현하려면 값을 저장해야 하고, 서버 검증과 집계는 열 기준으로 하므로 `extra_data`가 아니라 열로 둔다.

### 결정

1. **단계별 필수 항목(MVP 제안안)**

| 생육단계(ADR-0028) | 필수 측정 | 비고 |
|---|---|---|
| 활착기 | 필수 측정 없음, 활착 여부 메모 | 저장 시 측정값 최소 1개(ADR-0056)는 그대로 적용 |
| 분얼기 | 분얼수 | 최고분얼기 포함 |
| 유수형성기 | 초장, 엽색 | |
| 출수기 | 출수일, 출수율(%) | 출수율 0~100 |
| 등숙기 | 등숙상태, 도복여부 | 도복여부 필수 |
| 작형계획기·종자육묘기·본답준비기·이앙기·수확기 | 해당 없음 | 생육조사 대상이 아님 |

2. **열 추가(DDL 7 초안)**: `growth_observation`에 `heading_rate_pct NUMERIC`(0~100), `ripening_status TEXT`(허용 값 `MILKY`·`DOUGH`·`RIPE`, 제안), `lodging_yn BOOLEAN`을 NULL 허용으로 추가한다.
3. **검증 규칙**: 단계별 필수 항목이 비면 `422`를 반환한다(필드 오류로 표시). 출수율 범위 밖은 `422`다.
4. **재검토 조건**: 농촌진흥청 표준 조사 기준서 원문을 확인하면 이 표를 검증하고, 차이가 있으면 ADR-0078을 개정한다. 등숙상태 허용 값 3개도 기준서에 맞춰 조정한다.

### 결정 이유

- 제안안은 분석보고서의 검증 규칙과 맞고, 생육단계 10종 구조를 바꾸지 않는다.
- 열로 두면 DB 수준 CHECK로 범위를 막을 수 있다. `extra_data`는 형식 검증이 어렵다.

### 영향

- **DDL 7(초안)**: `growth_observation`에 3열 추가.
- **API 명세 Extended v1.7**: §1 생육조사 행에 단계별 필수 규칙과 신규 필드를 추가했다.
- **화면설계 Extended v1.7**: SCR-GROW-M-01, SCR-GROW-01의 필드 규칙에서 `TODO: FIELD_VALIDATION_REQUIRED`를 이 표로 대체한다.

### 검증 방법

- 출수기 입력에서 출수율이 없으면 `422`인지 확인.
- 출수율 101 입력이 `422`인지 확인.
- 등숙기 입력에서 도복여부가 없으면 `422`인지 확인.

## ADR-0079. 역할×권한 매트릭스 v1.8 기준선 및 FIELD_WORKER 화면 접근 불허

- **상태**: Accepted
- **결정일**: 2026-10-05
- **결정자**: 프로젝트 의사결정권자(Phase 7 결정 회신, 2026-10-05: 역할×권한 전체 매트릭스 작성 승인, SCR-STORE-03의 FIELD_WORKER 접근 불허)
- **관련 소스**:
  - `docs/design/영농경영플랫폼_역할권한매트릭스_v1.8.docx`(기준선 문서, 66 코드 × 7 역할)
  - `docs/design/영농경영플랫폼_Permission매핑표_v1.8.docx`(CLOSE_PERIOD_REOPEN_REQUEST 반영)
  - `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.14.docx`, `..._MVP-Extended_v1.8.docx`
  - `docs/design/tools/role_check.py`(화면 대조 도구, 위반 0건)
- **관련 ADR**: ADR-0031(Role→Permission 모델), ADR-0040(권한 명명), ADR-0041(FIELD_WORKER 범위), ADR-0054(확정 취소 분리), ADR-0056(AI 검토·등급 승인 직무 분리), ADR-0074(동의 권한)
- **대체 ADR**: 없음. 매핑표 v1.7의 역할 배정 공백을 채운다.

### 문맥

매핑표는 일부 코드의 역할만 명시했고, 역할×권한 전체 표는 설계 산출물로 없었다. DDL `role_permission`에도 시드가 없다. 그래서 화면 단위 역할 검증이 완결되지 않았다(Phase 7에서 47개 화면이 미정의로 판정). 또한 SCR-STORE-03은 필요 권한이 STORAGE_APPROVE뿐이라 FIELD_WORKER 접근 여부가 정해지지 않았다.

### 결정

1. **매트릭스 기준선**: 역할×권한 매트릭스 v1.8을 설계 기준선으로 채택한다. 근거는 (1) 매핑표 §25·§26 명시 배정, (2) 화면설계 권한 문구, (3) 와이어프레임 역할 옵션, (4) ADR 순서다. 근거가 없는 셀은 '제안'으로 표시한다.
2. **FIELD_WORKER 접근 불허 화면**: SCR-STORE-03, SCR-SALE-02, SCR-SETTLE-01, SCR-SETTLE-02, SCR-COST-01, SCR-COST-02, SCR-HOME-PC-01, SCR-PROFIT-01, SCR-RISK-01(PC). 이 화면의 와이어프레임 역할 옵션에서 FIELD_WORKER를 제거했다.
3. **FIELD_WORKER 허용 범위**: 담당 필지의 현장 입력(작업일지, 투입, 생육, 병해충, 수확, 재해, 저장 입고)과 모바일 홈·알림. 금액 필드는 응답에서도 마스킹한다(FR-AUTH-04).
4. **코드 값 정리**: FINANCIAL_DATA는 권한 코드가 아니라 데이터 범위다. 화면 필요 권한 표기에서 제거하고 재무 필드 범위(ADR-0041)로 적는다.
5. **FR 단위 예외**: FR-COST-07(FARM_OWNER 전용), FR-WORK-07(FIELD_WORKER 본인분) 등은 코드 단위 매트릭스 밖의 규칙으로 매트릭스 문서 §4에 기록한다.

### 결정 이유

- 역할 배정을 한 표로 고정해야 화면·API·권한 코드가 같은 기준으로 검증된다.
- FIELD_WORKER는 현장 입력에 한정하고, 금액·정산·폐기 승인에서 제외하는 것이 직무 분리와 ADR-0041에 맞다.

### 고려한 선택지

1. **A(채택)**: 매트릭스 기준선 채택, FIELD_WORKER 접근 불허 목록 고정.
2. B: STORE-03에 조회 전용 코드(STORAGE_VIEW)를 FIELD_WORKER에게 주고 승인 버튼만 막기. 폐기 자체를 현장에서 볼 필요가 낮아 기각.

### 영향

- **API**: 권한 코드 표기는 매트릭스와 일치한다(Core API v1.14).
- **화면설계**: 필요 권한 표기 정정(COST-01·QUAL-02·CLOSE-02), STORE-03·RISK-01 접근 불허 명시.
- **와이어프레임**: 위 화면의 역할 옵션 정정 완료. 원본은 `docs/design/wireframes/`에 있다.
- **권한 코드**: 신규 코드는 CLOSE_PERIOD_REOPEN_REQUEST 하나다(ADR-0080).

### 검증 방법

- `tools/role_check.py`: 스펙 필요 권한 ↔ 매트릭스 ↔ 와이어프레임 역할이 일치하는지 55개 화면을 대조한다. 위반 0건.
- FIELD_WORKER가 SCR-STORE-03 등에 접근하는 요청이 `403`인지 API 단계에서 확인한다.

## ADR-0080. 마감 재오픈 요청 권한 코드(CLOSE_PERIOD_REOPEN_REQUEST) 신설

- **상태**: Accepted
- **결정일**: 2026-10-05
- **결정자**: 프로젝트 의사결정권자(Phase 7 결정 회신, 2026-10-05: 신규 코드 추가)
- **관련 소스**:
  - `docs/design/영농경영플랫폼_Permission매핑표_v1.8.docx`(§25, §28, FR-AUTH-22 행)
  - `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.14.md`(§14 재오픈 요청 2건, DDL 8 상태)
  - `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.14.docx`(SCR-CLOSE-02)
  - `database/ddl/008_draft_adr0080.sql`(DDL 8 초안, 승인 대기)
- **관련 ADR**: ADR-0043(마감 재오픈 절차), ADR-0054(재오픈 요청 반려·취소 없음), ADR-0079(역할 매트릭스)
- **대체 ADR**: 없음

### 문맥

FR-AUTH-22는 재오픈을 대표자 승인과 사유 기록 하에서만 허용한다. 화면 SCR-CLOSE-02는 FARM_MANAGER가 재오픈을 요청하도록 스펙에 적었다. 그러나 매핑표에는 승인 권한 CLOSE_PERIOD_REOPEN만 있고 요청용 코드가 없었다. 요청과 승인을 같은 코드로 묶으면 관리자가 승인 권한을 얻게 되어 직무 분리가 깨진다.

### 고려한 선택지

1. **A(채택)**: 신규 코드 CLOSE_PERIOD_REOPEN_REQUEST를 추가한다. 요청은 FARM_MANAGER·FARM_OWNER, 승인은 CLOSE_PERIOD_REOPEN(FARM_OWNER)으로 분리한다.
2. B: 기존 CLOSE_PERIOD_REOPEN을 요청에도 재사용하고 승인은 역할로 구분한다. 한 코드가 요청과 승인을 모두 허용해 직무 분리가 흐려져 기각.
3. C: 요청 기능을 두지 않는다(대표자가 직접 재오픈). 관리자 업무 흐름이 끊겨 기각.

### 결정

1. 권한 코드 `CLOSE_PERIOD_REOPEN_REQUEST`를 신설한다. 도메인코드 CLOSE_PERIOD, 동작 REQUEST. 역할은 FARM_MANAGER·FARM_OWNER.
2. API: `POST /close-periods/{id}/reopen-requests`(사유 필수)와 `GET /close-periods/reopen-requests?status=REQUESTED`를 추가한다. 승인(`POST /close-periods/{id}/reopen`)은 대기 요청이 있을 때만 가능하며, 없으면 `409`다.
3. 요청은 마감된 기간에만 가능하다. 같은 기간에 대기 요청이 이미 있으면 `409`다.
4. 요청 반려·취소 기능은 두지 않는다(2026-09-30 결정 유지).
5. 요청 상태 저장에 DDL 8(`close_period.reopen_requested_at·reopen_requested_by·reopen_request_reason`, NULL 허용)을 쓴다. DDL 8은 2026-10-05 승인·실 DB 적용 완료다.

### 결정 이유

- 요청과 승인을 코드로 분리하면 관리자가 승인 권한을 얻지 않고도 재오픈이 필요한 상황을 전달할 수 있다.
- 기존 승인 절차(사유, 감사로그, 대표자 승인)를 그대로 쓰므로 ADR-0043의 잠금 원칙은 바뀌지 않는다.

### 영향

- **매핑표 v1.8**: CLOSE_PERIOD_REOPEN_REQUEST 행, FR-AUTH-22 요청 행, 요약표 66 코드.
- **API 명세 Core v1.14**: §14 요청 엔드포인트 2건(DDL 8 승인 후 유효), §16 DDL 8 승인 대기 표기.
- **화면설계 Core v1.14**: SCR-CLOSE-02 필요 권한 보완, 요청 버튼은 요청 권한 보유자에게 보인다.
- **DDL 8**: `008_draft_adr0080.sql`, 2026-10-05 적용 완료.

### 검증 방법

- FARM_MANAGER가 마감 기간에 요청하면 `201`, 같은 기간에 두 번째 요청은 `409`인지 확인(DDL 8 적용 후).
- 대기 요청이 없는 상태에서 승인 호출이 `409`인지 확인.
- FARM_MANAGER가 승인 호출하면 `403`인지 확인.

## ADR-0081. 인증·세션 정책 (차단 항목 B1)

- **상태**: Accepted (2026-10-07 승인)
- **결정일**: 2026-10-05 (제안)
- **결정자**: 프로젝트 의사결정권자(2026-10-07 승인: 제안 상태 ADR-0081~0087·0093 승인)
- **관련 소스**:
  - `docs/design/영농경영플랫폼_아키텍처_운영설계서_v1.0.docx`(§3 인증·세션)
  - `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.16.md`(§14 인증 API, §0.5 오류 코드)
  - `database/ddl/009_draft_adr0081_0087.sql`(DDL 9 초안: 로그인 실패 열, 리프레시 토큰, 접속기록)
- **관련 ADR**: ADR-0020(JWT·비밀번호 해시·접속기록), ADR-0019(물리 삭제 금지), ADR-0041(데이터 범위는 요청마다 판단)
- **대체 ADR**: 없음. ADR-0020의 인증 방식을 구체화한다.

### 문맥

ADR-0020은 JWT(Access·Refresh)와 해시 저장을 정했지만 토큰 수명, 리프레시 토큰 저장·폐기, 로그인 실패 처리, 알고리즘이 정해지지 않았다. 설계 문서에도 인증 정책 본문이 없어서(FR-AUTH-13은 분리 원칙만) 백엔드 인증을 구현할 수 없다.

### 결정(제안)

1. **Access Token**: JWT, 서명 HS256, 수명 15분. 클레임은 `sub`(user_id)와 `exp`, `iat`, `jti`만 둔다. 역할·농장 범위는 토큰에 넣지 않고 요청마다 DB에서 조회해 판단한다(ADR-0041, 역할 변경이 즉시 반영).
2. **Refresh Token**: 불투명 랜덤 문자열(256비트), 수명 14일, 사용 시 회전(rotation)한다. DB에는 SHA-256 해시만 `auth_refresh_token`에 저장한다.
3. **재사용 감지**: 이미 회전된 리프레시 토큰이 다시 오면 같은 사용자의 모든 리프레시 토큰을 폐기하고 `401 REFRESH_REUSED`를 반환한다.
4. **비밀번호 해시**: Argon2id(메모리 64MiB, 반복 3, 병렬 1). 평문은 저장·로그 출력하지 않는다. 최소 8자(FR 기준).
5. **로그인 실패 잠금**: 연속 5회 실패 시 15분 잠금(`app_user.failed_login_count`, `locked_until`). 잠금 중 로그인은 `423 ACCOUNT_LOCKED`. 존재하지 않는 휴대폰번호도 같은 일반 문구(`401 AUTH_INVALID`)를 반환해 계정 존재 여부를 드러내지 않는다.
6. **요청 제한**: `/auth/login`은 IP당 분당 20회를 넘으면 `429 RATE_LIMITED`.
7. **로그아웃**: 리프레시 토큰을 폐기한다. Access Token은 수명 종료까지 유효하다(폐기 목록은 두지 않는다).
8. **접속기록**: 로그인 성공·실패, 로그아웃, 토큰 재사용 감지를 `access_log`에 기록한다(사용자, 일시, IP, 수행 업무). 보관 기간은 ADR-0082를 따른다.
9. **시크릿**: 서명 키와 해시 설정은 환경변수로만 주입한다. 저장소에 두지 않는다. DDL 001의 평문 비밀번호 라인은 사용자 지시에 따라 이번 제안에서 바꾸지 않으며, 제거 시점은 사용자 요청 시로 남긴다(ADR-0020 미결 항목).

### 결정 이유

- 역할을 토큰에 넣지 않으면 권한 변경과 말소가 즉시 반영된다. 역할 매트릭스(ADR-0079)를 요청마다 적용할 수 있다.
- 리프레시 회전과 재사용 감지는 토큰 탈취 시 피해를 줄이는 표준 방식이다.
- 잠금 정책은 무차별 대입을 막으면서 계정 존재를 노출하지 않는다.

### 고려한 선택지

1. **A(제안)**: 위 구성.
2. B: 역할을 토큰 클레임에 포함. 역할 변경 반영이 토큰 수명만큼 늦어져 기각.
3. C: 세션을 서버 저장소(Redis)에 보관. 현재 구성에 새 서비스가 추가되어 기각(단일 DB 유지).

### 영향

- **DDL 9(초안)**: `app_user`에 `failed_login_count`, `locked_until` 추가. `auth_refresh_token`, `access_log` 신설.
- **API 명세 Core v1.16**: 인증 API 응답 규칙(401·423·429), 리프레시 회전과 재사용 오류.
- **화면설계 Core v1.16**: 로그인 화면의 잠금·일반 오류 문구.

### 검증 방법

- 리프레시 토큰을 두 번 사용하면 두 번째에 `401 REFRESH_REUSED`이고 나머지 토큰이 모두 폐기되는지 확인.
- 실패 5회 후 `423`이고 15분 뒤 자동 해제되는지 확인.
- DB에 평문 토큰이나 평문 비밀번호가 없는지 확인.

## ADR-0082. 배포·백업·복구·로그 보관 정책 (차단 항목 B2)

- **상태**: Accepted (2026-10-07 승인)
- **결정일**: 2026-10-05 (제안)
- **결정자**: 프로젝트 의사결정권자(2026-10-07 승인: 제안 상태 ADR-0081~0087·0093 승인)
- **관련 소스**:
  - `docs/design/영농경영플랫폼_아키텍처_운영설계서_v1.0.docx`(§2·§4·§5·§12)
  - `docs/prd/영농경영플랫폼_요구사항정의서_v1.19.docx`(NFR-13~18)
- **관련 ADR**: ADR-0009(Docker Compose, PostgreSQL 16 + PostGIS), ADR-0019(물리 삭제 금지), ADR-0020(보관·파기 정책), ADR-0081
- **대체 ADR**: 없음

### 문맥

ADR-0009는 Docker Compose와 PostgreSQL + PostGIS를 정했다(버전 16 표기는 ADR-0088에서 15로 정정). 현재 로컬 DB는 PostgreSQL 15.18이다. NFR-13~18(가용성, RTO·RPO, 백업, 로그 보관)에 대응하는 운영 설계가 없다. ADR-0020은 보관기간 경과 시 파기를 정했지만, ADR-0019는 업무 기록의 물리 삭제를 금지한다. 두 결정이 충돌한다.

### 결정(제안)

1. **구성**: Compose 서비스 4개로 한다. `web`(Vue 빌드 결과를 nginx로 제공), `api`(FastAPI), `worker`(스케줄러, ADR-0083), `db`(PostgreSQL + PostGIS). 볼륨은 `pgdata`와 `uploads`(ADR-0084) 2개다.
2. **DB 버전**: PostgreSQL 15.18 + PostGIS를 표준으로 한다(ADR-0088). 이 항목은 결정 완료다.
3. **가용성**: 단일 호스트에서 `restart: unless-stopped`, 헬스체크(`/health`). 99.0%는 월 약 7.3시간 중단 허용이다. 점검 시간은 계획 중단으로 분리한다.
4. **백업**: `pg_dump`를 매일 02:00에 실행하고 14세대를 보관한다. `uploads` 볼륨은 같은 시각에 아카이브한다. 백업 파일은 다른 디스크 또는 외부 저장소에 복사한다(RPO 24시간 충족).
5. **복구**: 복구 절차서(runbook)를 두고, 월 1회 임시 환경에서 복원 훈련을 한다. 목표 RTO는 8시간이다.
6. **일반 로그**: 애플리케이션 로그는 일 단위 회전, 3개월 보관(NFR-16).
7. **감사로그·접속기록 보관**: ADR-0089가 정한다. 3년 경과 물리 삭제 원칙이며, 삭제 실행은 잠정 보류다. 이 ADR의 1년 아카이브 분리 안은 폐기한다.
8. **업무 기록**: 판매·정산·작업·비용 등 업무 기록은 보관 기간 경과 파기 대상이 아니다(ADR-0019).
9. **시크릿**: DB 비밀번호, 서명 키, VAPID 키는 `.env`(저장소 제외)와 Compose 환경변수로만 주입한다.

### 결정 이유

- 단일 호스트와 일 1회 백업은 파일럿 규모(NFR-01~03, 10)에 맞고 운영 부담이 작다.
- 아카이브 분리는 "파기"와 "물리 삭제 금지"의 충돌을 기록 보존 없이 해결하는 방법이다.

### 고려한 선택지

1. **A(제안)**: 단일 호스트, 일 1회 덤프, 아카이브 분리.
2. B: 다중 노드와 복제. 파일럿 규모에 비해 과해 기각(추후 확장).
3. C: 감사로그를 즉시 삭제. 법적 검토 전이라 기각(ADR-0089).

### 영향

- **운영설계서 v1.0**: §2(구성), §4(백업·복구), §5(로그·보관), §12(NFR 대응표).
- **DDL**: 변경 없음(접속기록 `access_log`는 DDL 9, ADR-0081).
- **API**: 변경 없음.

### 검증 방법

- 백업 파일로 임시 DB를 복원해 행 수와 최신 시각이 일치하는지 확인(월 1회).
- 복구 훈련을 RTO 8시간 안에 끝내는지 측정.
- 삭제 실행 승인 후에는 3년 경과 행만 삭제되는지 확인(ADR-0089).

## ADR-0083. 스케줄러와 알림 발송 큐 (차단 항목 B3)

- **상태**: Accepted (2026-10-07 승인)
- **결정일**: 2026-10-05 (제안)
- **결정자**: 프로젝트 의사결정권자(2026-10-07 승인: 제안 상태 ADR-0081~0087·0093 승인)
- **관련 소스**:
  - `docs/design/영농경영플랫폼_아키텍처_운영설계서_v1.0.docx`(§6)
  - `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.16.md`(§14 알림 행)
  - `database/ddl/001_create_tables.sql`(`notification_log`)
- **관련 ADR**: ADR-0052(연체·시장위험 알림은 기존 도메인에 편입), ADR-0072(초대 만료), ADR-0086(웹 푸시)
- **대체 ADR**: 없음

### 문맥

FR-PLAN-06(연체 계획 알림, MVP-Core)과 시장위험 알림(MVP-Extended)은 정해진 시각에 평가가 필요하다. 그런데 스케줄러와 알림 전달 방식이 설계되지 않았다. 초대 만료는 ADR-0072에서 처리 시점 판정(lazy)으로 정했다.

### 결정(제안)

1. **실행 구성**: `worker` 컨테이너 1개에서 APScheduler를 실행한다. 여러 개 실행되어도 중복되지 않도록 PostgreSQL 권고 잠금(advisory lock)을 작업마다 건다.
2. **작업 목록(MVP-Core)**:
   - `overdue_plan_alert`: 매일 06:00. 예정일이 지나고 완료되지 않은 작업계획마다 담당자에게 알림을 1건 만든다(FR-PLAN-06).
   - `notification_dispatch`: 매 60초. `notification_log`에서 대기 건(QUEUED)을 가져와 웹 푸시로 보낸다(ADR-0086). 실패는 3회까지 지수 백오프(1분, 5분, 15분) 후 FAILED로 표시한다.
   - `invitation_expiry_sweep`: 매일 03:00. 만료된 PENDING 초대를 EXPIRED로 바꾼다. 처리 시점 판정(ADR-0072)과 함께 사용하며, 결과는 같다.
3. **작업 목록(MVP-Extended)**: `market_price_import`(시장가 수집, DOM-22)는 Extended 설계에서 다룬다. 이 ADR은 실행 구조만 정한다.
4. **중복 방지**: 알림은 (수신자, 유형, 참조 ID, 발생일) 조합에 유일 제약을 두고 같은 날 두 번 만들지 않는다.
5. **실행 기록**: 각 작업의 시작·종료·처리 건수를 `access_log`와 별도로 애플리케이션 로그에 남긴다(보관 3개월).

### 결정 이유

- 별도 워커 컨테이너는 API 요청 처리와 배치를 분리해 응답 시간(NFR-04~05)을 보호한다.
- 권고 잠금은 추가 서비스(Redis, 큐 서버) 없이 중복 실행을 막는다.

### 고려한 선택지

1. **A(제안)**: APScheduler + DB 큐.
2. B: Celery + Redis. 서비스가 늘어 운영 부담이 커서 기각.
3. C: 요청 시점에만 계산. 연체 알림이 제때 생성되지 않아 기각.

### 영향

- **Compose**: `worker` 서비스 추가(ADR-0082).
- **API**: 알림 목록 조회는 기존과 같다. 발송 상태는 `notification_log.delivery_status`로 노출한다.
- **화면**: SCR-NOTIF-01은 발송 실패 건을 표시하지 않는다(사용자 노출 없음).

### 검증 방법

- 워커를 두 개 띄워도 `overdue_plan_alert`가 하루 한 번만 실행되는지 확인.
- 같은 계획에 대한 알림이 중복 생성되지 않는지 확인.
- 푸시 실패가 3회 재시도 후 FAILED가 되는지 확인.

## ADR-0084. 파일(사진·증빙) 저장 방식 (차단 항목 B4)

- **상태**: Accepted (2026-10-07 승인)
- **결정일**: 2026-10-05 (제안)
- **결정자**: 프로젝트 의사결정권자(2026-10-07 승인: 제안 상태 ADR-0081~0087·0093 승인)
- **관련 소스**:
  - `docs/design/영농경영플랫폼_아키텍처_운영설계서_v1.0.docx`(§7)
  - `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.16.md`(`POST /work-logs/{id}/photos`, `GET /files/{id}`)
  - `database/ddl/001_create_tables.sql`(`work_log_photo.file_url`, `observation_photo.file_url`, `*_photo_url`)
- **관련 ADR**: ADR-0082(백업 대상), ADR-0087(사진 첨부 FR), NFR-09(파일당 10MB)
- **대체 ADR**: 없음

### 문맥

사진과 증빙이 여러 테이블에 `file_url`·`*_photo_url` 열로 있다. 그러나 파일을 어디에 두는지, 열에 무엇을 저장하는지, 누가 볼 수 있는지가 정해지지 않았다. 열 이름의 "url"은 공개 주소로 오해될 수 있다.

### 결정(제안)

1. **저장 위치**: Compose 볼륨 `uploads`(`/data/uploads`). 파일 경로는 `{yyyy}/{mm}/{uuid}.{ext}`다. 추후 객체 저장소로 옮길 수 있도록 경로 계산은 한 모듈에서만 한다.
2. **DB 저장값**: 기존 열(`file_url`, `*_photo_url`)에는 **상대 키**(예: `2027/05/3f2a….jpg`)를 저장한다. 공개 URL이 아니다. 열 이름은 바꾸지 않는다(DDL 변경 없음).
3. **허용 형식과 크기**: jpeg, png, heic만 허용한다. 파일당 10MB를 넘으면 `413`, 형식이 다르면 `415`를 반환한다(NFR-09).
4. **개인정보 처리**: 저장 전에 EXIF의 GPS 정보를 제거하고 방향을 정규화한다. 위치는 재해 발생 지점(`incident_location`)처럼 명시적으로 입력한 값만 쓴다.
5. **제공 방식**: 파일은 정적 경로로 공개하지 않는다. `GET /files/{file_id}`에서 연결된 레코드의 권한(ADR-0041)을 확인한 뒤 응답한다.
6. **보관과 취소**: 사진은 물리 삭제하지 않는다. 취소는 `cancelled_at`·`cancelled_by`·`cancel_reason`을 기록한다(DDL 9, ADR-0087). 취소된 사진은 목록에서 빠지지만 백업에는 남는다.
7. **백업**: `uploads` 볼륨은 ADR-0082의 일 1회 백업 대상이다.
8. **바이러스 검사**: MVP에서는 하지 않는다(확인 필요, 외부 공개 업로드가 없음을 전제).

### 결정 이유

- 공개 정적 경로를 쓰지 않으면 농가별 권한 검사를 빠뜨릴 위험이 없다.
- EXIF 제거는 사진에 담긴 위치 정보가 외부로 새는 것을 막는다.

### 고려한 선택지

1. **A(제안)**: 로컬 볼륨 + 권한 검사 API.
2. B: 객체 저장소(S3 호환)와 서명 URL. 운영 구성이 늘어 MVP에서는 기각(경로 추상화로 추후 이전).
3. C: 데이터베이스에 바이너리 저장. 백업 크기와 응답 부하가 커서 기각.

### 영향

- **API**: `GET /files/{file_id}` 추가. 응답 `413`·`415` 규칙.
- **DDL**: 변경 없음(열 의미만 명시). 취소 열은 DDL 9.
- **백업**: ADR-0082와 연동.

### 검증 방법

- 권한 없는 사용자가 `/files/{id}`를 호출하면 `403` 또는 `404`인지 확인.
- 업로드한 사진에서 GPS 메타데이터가 사라졌는지 확인.
- 10MB 초과 파일이 `413`인지 확인.

## ADR-0085. 현장 입력 오프라인 클라이언트 구조 (차단 항목 B5)

- **상태**: Accepted (2026-10-07 승인)
- **결정일**: 2026-10-05 (제안)
- **결정자**: 프로젝트 의사결정권자(2026-10-07 승인: 제안 상태 ADR-0081~0087·0093 승인)
- **관련 소스**:
  - `docs/design/영농경영플랫폼_아키텍처_운영설계서_v1.0.docx`(§8)
  - `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.16.md`(`POST /work-logs/sync`)
  - `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.16.docx`(SCR-WORK-M-01, SCR-WORK-M-02)
- **관련 ADR**: ADR-0018(오프라인 임시저장), ADR-0065(오프라인 범위는 작업일지), NFR-WORK-02
- **대체 ADR**: 없음

### 문맥

NFR-WORK-02는 네트워크가 없어도 작업일지를 입력하고 임시 저장할 수 있어야 한다고 정한다. ADR-0065는 범위를 작업일지로 한정했다. 서버의 `POST /work-logs/sync`는 있지만, 클라이언트가 어디에 저장하고 어떻게 재시도하는지, 실패를 어떻게 보여 주는지 설계되지 않았다.

### 결정(제안)

1. **앱 셸**: PWA. Service Worker가 앱 파일을 캐시하므로 오프라인에서도 화면이 열린다. 로그인은 온라인에서만 한다(ADR-0065).
2. **로컬 저장소**: IndexedDB 2개 저장소.
   - `outbox_work_log`: 작업일지 입력값, `client_temp_id`(UUID v4), 상태(`LOCAL_SAVED`·`SYNC_PENDING`·`SYNC_FAILED`).
   - `outbox_photo`: 사진 Blob과 상위 `client_temp_id`.
3. **동기화 트리거**: 네트워크 복구 이벤트, 앱 전면 복귀, 60초 주기 타이머.
4. **전송**: `POST /work-logs/sync`에 배치로 보낸다. 서버는 `client_temp_id` 기준으로 멱등하게 처리한다(API §0.5 규칙). 성공하면 로컬 상태를 `SYNCED`로 바꾸고 사진 Blob을 지운다.
5. **재시도**: 네트워크·5xx 오류는 30초, 2분, 10분, 이후 15분 간격으로 재시도한다. 4xx 검증 오류는 재시도하지 않고 `SYNC_FAILED`로 두며 사유를 보여 준다.
6. **충돌**: 서버가 충돌 항목을 돌려주면 `SYNC_FAILED`(서버 `sync_status`)로 표시하고, 관리자 검토 큐(SCR-WORK-01, G9)로 보낸다.
7. **저장 공간**: 할당량의 80%를 넘으면 경고하고 새 사진 저장을 막는다. 입력값은 계속 저장한다.
8. **토큰**: 동기화 전에 Access Token을 갱신한다. 리프레시 토큰이 만료되었으면 로컬 데이터를 지우지 않고 재로그인을 요구한다.

### 결정 이유

- 임시저장을 서버 응답 전에 IndexedDB에 확정하면 입력이 유실되지 않는다.
- 멱등 키를 쓰면 재전송으로 중복 작업일지가 생기지 않는다.

### 고려한 선택지

1. **A(제안)**: IndexedDB outbox + 배치 동기화.
2. B: localStorage. 용량이 작고 Blob을 담을 수 없어 기각.
3. C: 모든 화면 오프라인 지원. 범위를 넘고 충돌 규칙이 복잡해 기각(ADR-0065).

### 영향

- **화면**: SCR-WORK-M-01(로컬 저장·대기·실패 배지), SCR-WORK-M-02(동기화 대기 목록과 실패 사유).
- **API**: 변경 없음. 사진 업로드는 ADR-0084 규칙을 따른다.

### 검증 방법

- 비행기 모드에서 입력 후 앱을 종료하고 다시 열어도 입력이 남아 있는지 확인.
- 동일 `client_temp_id`를 두 번 보내도 작업일지가 한 건인지 확인.
- 4xx 응답 항목이 `SYNC_FAILED`로 남고 재시도하지 않는지 확인.

## ADR-0086. 웹 푸시 알림 구조 (차단 항목 B6)

- **상태**: Accepted (2026-10-07 승인)
- **결정일**: 2026-10-05 (제안)
- **결정자**: 프로젝트 의사결정권자(2026-10-07 승인: 제안 상태 ADR-0081~0087·0093 승인)
- **관련 소스**:
  - `docs/design/영농경영플랫폼_아키텍처_운영설계서_v1.0.docx`(§9)
  - `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.16.md`(`GET /me/push-config`, `POST/DELETE /me/push-subscriptions`)
  - `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.16.docx`(SCR-NOTIF-M-02)
- **관련 ADR**: ADR-0009(PWA), ADR-0052(알림은 기존 도메인), ADR-0083(발송 큐), FR-AUTH-04(금액 비노출)
- **대체 ADR**: 없음

### 문맥

FR-PLAN-06(연체 알림)은 모바일 PWA로 알려야 한다. `push_subscription` 테이블과 구독 API는 있지만, VAPID 키 관리, 구독 만료 처리, iOS 제약, 알림 본문 정책이 없다.

### 결정(제안)

1. **키**: VAPID 공개·비공개 키를 환경변수로 주입한다. 공개 키는 `GET /me/push-config`로 내려준다. 비공개 키는 서버 밖으로 나가지 않는다.
2. **구독**: 사용자가 기기마다 `POST /me/push-subscriptions`로 구독을 등록한다. 한 사용자가 여러 기기를 가질 수 있다.
3. **만료 처리**: 푸시 서비스가 404 또는 410을 주면 해당 구독을 `is_active=false`로 바꾼다. 재구독하면 새 행을 만든다.
4. **상태 4종(SCR-NOTIF-M-02)**: 허용·구독 중, 거부(브라우저 설정 안내), 미지원(iOS는 홈 화면에 설치해야 함), 미구독.
5. **본문 정책**: 푸시 본문에는 업무 요약만 쓴다(예: "2번 필지 방제가 지연되었습니다"). 금액, 원가, 가격은 넣지 않는다(FR-AUTH-04). 상세는 앱에서 로그인 후 확인한다.
6. **발송**: 발송은 ADR-0083의 `notification_dispatch`가 한다. 실패는 재시도 규칙을 따른다.

### 결정 이유

- 금액을 본문에 넣지 않으면 잠금 화면에 재무 정보가 노출되지 않는다.
- 만료 구독을 정리하지 않으면 발송 실패가 쌓인다.

### 고려한 선택지

1. **A(제안)**: Web Push(VAPID) 직접 발송.
2. B: 문자 메시지(SMS). 비용과 개인정보 처리 범위가 커서 기각(확장 시 재검토).
3. C: 앱 내 알림만. 현장 작업자가 앱을 열지 않으면 연체를 놓쳐 기각.

### 영향

- **API**: `GET /me/push-config` 추가.
- **화면**: SCR-NOTIF-M-02에 상태 4종과 기기 목록을 표시한다.
- **DDL**: 변경 없음(`push_subscription` 사용).

### 검증 방법

- 410 응답을 받은 구독이 `is_active=false`가 되는지 확인.
- 푸시 본문에 금액·원가 문자열이 없는지 확인.
- iOS에서 홈 화면 설치 전 상태가 "미지원"으로 표시되는지 확인.

## ADR-0087. 사진 첨부 기능의 FR 명시 (차단 항목 B7)

- **상태**: Accepted (2026-10-07 승인)
- **결정일**: 2026-10-05 (제안)
- **결정자**: 프로젝트 의사결정권자(2026-10-07 승인: 제안 상태 ADR-0081~0087·0093 승인)
- **관련 소스**:
  - `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.16.md`(`POST /work-logs/{id}/photos`의 FR 표기)
  - `docs/prd/영농경영플랫폼_요구사항정의서_v1.19.docx`(FR-WORK-02, FR-WORK-10 제안)
  - `database/ddl/009_draft_adr0081_0087.sql`(`work_log_photo` 취소 열)
- **관련 ADR**: ADR-0084(파일 저장), ADR-0054(정정·취소 패턴), ADR-0019(물리 삭제 금지)
- **대체 ADR**: 없음

### 문맥

작업일지 사진 API는 `[INFERENCE]` 표기로 "사진 첨부 전용 FR 없음"이라고 되어 있다. 현장 작업자가 사진을 첨부하는 요건이 PRD에 없어서, 구현과 테스트의 근거가 없다.

### 결정(제안)

1. **신규 FR-WORK-10(MVP-Core)**: "현장 작업자는 작업일지에 사진을 최대 5장까지 첨부할 수 있어야 한다. 파일은 10MB 이하여야 하며, 마감 전 본인이 작성한 작업일지의 사진만 취소할 수 있어야 한다(사유 필수)."
2. **API 표기**: `POST /work-logs/{id}/photos`의 FR을 FR-WORK-10으로 바꾼다. `POST /work-logs/{id}/photos/{photo_id}/cancel`(사유 필수)을 추가한다.
3. **DDL 9(초안)**: `work_log_photo`에 `cancelled_at`, `cancelled_by`, `cancel_reason`(사유 있을 때만 취소)을 추가한다.
4. **PRD 반영**: PRD v1.20에서 FR-WORK-10을 추가한다. 이 ADR이 승인되면 그때 PRD를 개정한다. 이번 단계에서는 PRD 파일을 수정하지 않는다.

### 결정 이유

- 사진을 수정·삭제하지 않고 취소로 처리하면 정정 규칙(ADR-0054, ADR-0019)과 일치한다.
- 첨부 개수와 크기를 요건으로 두면 파일 저장 설계(ADR-0084)와 맞물린다.

### 고려한 선택지

1. **A(제안)**: FR-WORK-10 신설.
2. B: FR-WORK-02의 문구를 확장. 기존 FR은 기록 자체의 요건이라 섞이면 추적이 흐려져 기각.

### 영향

- **PRD**: v1.20에서 FR-WORK-10 추가(승인 후).
- **API**: 취소 엔드포인트 추가, FR 표기 정정.
- **DDL 9**: `work_log_photo` 취소 열.

### 검증 방법

- 여섯 번째 사진 업로드가 거부되는지 확인.
- 마감된 작업일지의 사진 취소가 `409`인지 확인.
- 취소된 사진이 목록에서 빠지지만 DB에는 남아 있는지 확인.

## ADR-0088. PostgreSQL 15 + PostGIS를 표준 DB 버전으로 채택 (ADR-0009 버전 부분 개정)

- **상태**: Accepted
- **결정일**: 2026-10-05
- **결정자**: 프로젝트 의사결정권자(Phase 제안 충돌 확인 회신, 2026-10-05: "로컬 DB 15.18로 맞출 것")
- **관련 소스**:
  - `database/ddl/001_create_tables.sql`(DDL 1~9 실 DB 검증은 PostgreSQL 15.18 + PostGIS 기준)
  - `docs/design/영농경영플랫폼_아키텍처_운영설계서_v1.0.docx`(§2 기술 버전)
  - `CLAUDE.md`(기술 스택 표기)
- **관련 ADR**: ADR-0009(Docker Compose, PostgreSQL + PostGIS, 버전 16 표기 부분), ADR-0082(배포·운영)
- **대체 ADR**: 없음. ADR-0009의 "PostgreSQL 16" 표기만 **15로 정정**한다. 나머지(Docker Compose, PostGIS, 단일 DB)는 그대로 둔다.

### 문맥

ADR-0009와 CLAUDE.md는 PostgreSQL 16을 표준으로 적었지만, 실 DB 검증과 DDL 1~9 적용은 PostgreSQL 15.18에서 이루어졌다. 두 버전이 섞이면 운영·테스트 환경이 달라진다.

### 결정

1. 표준 DB 버전은 **PostgreSQL 15.18 + PostGIS**다.
2. 구현·운영 환경은 같은 메이저 버전(15)을 쓴다. 마이너 버전은 15.x 보안 패치로 올린다.
3. 16으로의 전환은 별도 ADR로 결정한다(지금은 계획하지 않는다).

### 결정 이유

- 실 DB 검증이 15.18에서 끝나 있으므로 버전을 맞추면 추가 검증 없이 구현할 수 있다.
- 파일럿 규모(NFR-10~12)에서 15와 16의 차이는 기능상 영향이 없다.

### 영향

- **CLAUDE.md**: 기술 스택 표기를 PostgreSQL 15 + PostGIS로 정정.
- **운영설계서 v1.0**: §1·§2 버전 표기 정정.
- **ADR-0082**: DB 버전 항목을 이 ADR로 대체.

### 검증 방법

- `docker compose` 의 db 이미지 태그가 15 계열인지 확인.
- 기존 DDL 1~9가 15.18에서 적용·롤백 검증되는지 확인.

## ADR-0089. 감사로그·접속기록 보관 원칙: 3년 경과분 물리 삭제, 실행은 잠정 보류

- **상태**: Accepted
- **결정일**: 2026-10-05
- **결정자**: 프로젝트 의사결정권자(Phase 제안 충돌 확인 회신, 2026-10-05: "3년 경과분은 물리적으로 삭제, 해당 요건은 잠정 보류")
- **관련 소스**:
  - `docs/design/영농경영플랫폼_아키텍처_운영설계서_v1.0.docx`(§4·§5)
  - `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.16.md`(접속기록·감사 관련 행)
  - `docs/prd/영농경영플랫폼_요구사항정의서_v1.19.docx`(NFR-17: 감사로그 1년 — 개정 필요, PRD v1.20에서 반영 예정)
- **관련 ADR**: ADR-0020(보관·파기 원칙, 접속기록 기록 항목), ADR-0019(물리 삭제 금지 — 적용 범위 정정), ADR-0082(운영 보관 설계, 충돌 해소안 폐기), ADR-0081(access_log)
- **대체 ADR**: 없음. ADR-0082의 "1년 아카이브 분리" 안은 채택하지 않는다.

### 문맥

ADR-0020은 보관 기간이 지나면 파기한다고 정했다. ADR-0019는 업무 기록의 물리 삭제를 금지한다. 제안(ADR-0082)은 1년 경과분을 아카이브로 분리하는 것이었다. NFR-17은 감사로그 보관을 1년으로 적었다.

### 결정

1. **원칙**: 감사로그와 접속기록은 **보관 기간 3년이 지나면 물리적으로 삭제**한다(ADR-0020 파기 원칙을 따른다).
2. **보관 기간**: 감사로그 3년, 접속기록 3년. 접속기록에도 같은 기간을 적용한다(ADR-0020 접속기록 항목과 일치시키기 위한 판단).
3. **실행 보류**: 물리 삭제를 실행하는 작업(파기 배치)은 **잠정 보류**한다. 법적 보관 기간 검토가 끝날 때까지 삭제 작업을 만들지 않는다. 대신 "3년 경과 시각"을 계산할 수 있도록 기록 시각 열(`occurred_at`, `performed_at`)을 유지한다.
4. **업무 기록은 제외**: 판매·정산·작업·비용 등 업무 기록은 이 원칙의 대상이 아니다(ADR-0019 물리 삭제 금지 유지).
5. **아카이브 분리는 채택하지 않는다**: ADR-0082의 1년 아카이브 분리 안은 폐기한다.
6. **NFR-17 정정 필요**: PRD의 NFR-17(감사로그 1년)은 3년 원칙과 맞지 않는다. PRD v1.20에서 정정한다(승인 후).

### 결정 이유

- 감사로그는 분쟁 시 증거로 쓰이므로 법정 보관 기간이 끝나기 전에는 지우면 안 된다. 기간을 3년으로 두고 삭제 실행만 보류하면 법적 검토가 끝날 때까지 데이터가 보존된다.
- 업무 기록과 감사 기록을 나누면 ADR-0019(업무 기록 삭제 금지)와 충돌하지 않는다.

### 고려한 선택지

1. **A(채택)**: 3년 경과 물리 삭제 원칙, 실행 보류.
2. B: 1년 아카이브 분리(ADR-0082 제안). 원칙이 아니라 보관 방식이라 기각.
3. C: 즉시 삭제 배치 구현. 법적 검토 전이라 보류.

### 영향

- **운영설계서 v1.0**: §4 감사로그 행과 §5 로그 정리 표를 3년 원칙으로 정정.
- **PRD**: NFR-17 정정(v1.20, 승인 후).
- **DDL**: 변경 없음. 접속기록·감사로그의 기록 시각 열을 그대로 쓴다.
- **구현**: 파기 배치는 법적 검토 후 별도 승인 시 구현.

### 검증 방법

- 파기 배치가 없는 상태에서 3년 경과 기록이 남아 있어도 조회가 정상인지 확인.
- 파기 배치를 구현할 때, 보류 해제 승인 후 3년 경과 행만 삭제되는지 확인.

## ADR-0090. 로그인 식별자는 사용자 ID, 휴대폰번호는 대표자 연락처 참조 항목

- **상태**: Accepted
- **결정일**: 2026-10-05
- **결정자**: 프로젝트 의사결정권자(설계 점검 묶음 A 착수 시 회신, 2026-10-05: "로그인 식별자는 사용자 ID로 결정, 휴대폰번호는 대표자 전화번호로 참조항목으로 포함")
- **관련 소스**:
  - `database/ddl/001_create_tables.sql`(`app_user.phone_number TEXT NOT NULL UNIQUE`, 로그인 식별 열로 쓰이고 있음 → 정정 대상)
  - `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.16.md`(§14 `POST /auth/login`의 "휴대폰번호" 입력)
  - `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.16.docx`(SCR-COMMON-01 로그인 문구)
- **관련 ADR**: ADR-0020(로그인 식별자 부분 개정), ADR-0081(로그인 실패 문구·잠금 — 식별자 표기만 바뀜), ADR-0031(계정·농가 모델)
- **대체 ADR**: 없음. ADR-0020의 "휴대폰번호+비밀번호" 로그인 방식의 식별자 부분만 개정한다.
- **개정(2026-10-06, 사용자 열 정정)**: 로그인 식별자 열 이름은 `login_id`가 아니라 `user_id`다(`app_user.user_id`, 유일, 변경 불가). 사용자 이름은 `app_user.username`이다. 기본키 이름 충돌 처리 방식은 ADR-0094 C-E에서 정한다.
- **개정(2026-10-06, ADR-0094)**: 대표자 연락처는 농가 항목이 아니라 대표자의 `app_user.phone_number`를 참조한다. 농가에 연락처 열을 두지 않는다(결정 5의 '농가 참조 항목' 방식 대체).
- **개정(2026-10-05, Q-01·Q-03 응답 반영)**: 사용자 ID는 영문 소문자·숫자 4~20자, 시스템 내 유일, 변경 불가다. 저장 시 소문자로 정규화한다. 미존재 ID로 로그인하면 일반 문구(ADR-0081)를 보이고, 로그인 화면의 '회원가입' 버튼으로 가입한다(ADR-0092).

### 문맥

ADR-0020과 설계 문서는 로그인 식별자로 휴대폰번호를 썼다. 그러나 휴대폰번호는 번호 변경·공유가 잦고, 한 사람이 여러 농가에 속할 때 계정 식별과 개인 연락처가 섞인다. 또한 초대 수락이 휴대폰번호에 묶여 있어 계정 식별 기준이 흔들린다. 의사결정권자는 로그인 식별자를 사용자 ID로 정하고 휴대폰번호는 참조 정보로 남기도록 결정했다.

### 결정

1. **로그인 식별자**: 사용자 ID(`login_id`)다. 시스템 내에서 유일하며 변경하지 않는 것을 원칙으로 한다. `POST /auth/login`은 `login_id`와 비밀번호를 받는다.
2. **휴대폰번호**: 로그인·본인 확인에 쓰지 않는다. **대표자 전화번호**로 농가(영농경영체)의 참조 항목에 둔다.
3. **일반 오류 문구**: 존재하지 않는 사용자 ID도 ADR-0081과 같이 `401 AUTH_INVALID`(같은 문구)를 반환한다. 문구는 "사용자 ID 또는 비밀번호가 맞지 않습니다"로 바뀐다.
4. **참조 항목의 성격**: 대표자 전화번호는 중복을 허용하고 필수가 아니다. 농가 연락, 알림 발송 대상 선정에는 쓸 수 있으나(ADR-0086 푸시는 기기 구독 기반이므로 제외), 인증·권한 판단에는 쓰지 않는다.

### 결정 이유

- 사용자 ID로 로그인하면 전화번호가 바뀌어도 계정이 유지된다.
- 휴대폰번호를 계정 식별에서 빼면 개인 연락처가 로그인 노출면에 들어가지 않는다.
- 대표자 연락처는 농가 운영에 필요한 정보이므로 참조 항목으로 남긴다.

### 고려한 선택지

1. **A(채택)**: 로그인은 사용자 ID, 휴대폰번호는 대표자 연락처 참조 항목.
2. B: 휴대폰번호 로그인 유지. 번호 변경과 중복 가입 문제가 남아 기각.
3. C: 이메일 로그인. 농업 현장 사용자의 이메일 보유율이 낮아 기각(의사결정권자 결정 범위 밖이기도 함).

### 영향

- **DDL**: `app_user`에 `login_id` 추가(유일, 변경 불가). `app_user.phone_number`의 `NOT NULL UNIQUE`는 개인 연락처 용도가 없어지므로 정정 대상이다. 대표자 전화번호의 위치(농가 쪽 참조 항목으로 둘지, 계정 쪽에 둘지)는 묶음 B(기준정보)에서 화면과 함께 확정한다. 실 DB 적용은 설계 승인 후 DDL 9 등 후속 초안으로 처리한다.
- **API 명세 Core**: `/auth/login` 입력을 `login_id`로 정정한다(최종 반영 시점에 적용).
- **화면설계 Core**: SCR-COMMON-01의 로그인 문구·입력 필드를 사용자 ID로 정정한다(최종 반영 시점에 적용).
- **ADR-0081**: 로그인 실패 문구의 식별자 표기만 바뀐다. 잠금 정책은 변경 없음.
- **초대(ADR-0072)**: `invited_phone_number`를 초대 대상 식별에 쓰는 규칙(본인 확인 = 휴대폰번호 일치)은 이 결정과 충돌한다. 초대 대상을 사용자 ID 또는 다른 방식으로 식별할지는 **확인 필요**이며, 묶음 F(SCR-ACCOUNT-01~04) 점검에서 별도 결정한다.

### 검증 방법

- 로그인 입력으로 휴대폰번호를 넣어도 `401 AUTH_INVALID`인지 확인.
- 같은 사용자 ID로 두 번 가입되지 않는지 확인(유일 제약).
- 대표자 전화번호를 바꿔도 로그인과 권한 판단이 변하지 않는지 확인.

## ADR-0091. 비밀번호 재설정과 계정 잠금 해제 정책 (점검 묶음 A, A-02)

- **상태**: Accepted
- **결정일**: 2026-10-05
- **결정자**: 프로젝트 의사결정권자(등록부 v0.1 결정 요청 Q-02 기본안 적용, 2026-10-05)
- **관련 소스**:
  - `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.16.docx`(SCR-COMMON-01 — 재설정 안내 반영 예정)
  - `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.16.md`(§14 — 재설정·잠금 해제 API 반영 예정)
  - `docs/design/영농경영플랫폼_Permission매핑표_v1.9.docx`(권한 코드 확정 예정)
  - `docs/design/영농경영플랫폼_역할권한매트릭스_v1.8.docx`(역할 매트릭스 반영 예정)
- **관련 ADR**: ADR-0081(로그인 실패 잠금 — 해제 수단 추가), ADR-0020(비밀번호 해시), ADR-0090(로그인 식별자), ADR-0019(업무 기록 물리 삭제 금지 — 계정 삭제 아님)
- **대체 ADR**: 없음. ADR-0081의 "15분 자동 해제"는 유지하고 관리자 해제 수단을 더한다.

### 문맥

ADR-0081은 연속 5회 실패 시 15분 잠금을 정했지만, 비밀번호를 잊은 사용자가 스스로 다시 설정하는 경로와 관리자가 잠금을 푸는 경로가 없다. 현장 사용자가 로그인하지 못하면 업무가 멈춘다.

### 결정

1. **자가 재설정 없음**: 로그인 화면에서 본인이 비밀번호를 직접 재설정하지 않는다. 문자 발송 등 외부 수단에 의존하지 않는다.
2. **농가 구성원 재설정**: 농가 대표자(FARM_OWNER)가 같은 농가 구성원의 비밀번호를 **임시 비밀번호**로 재설정한다. 대표자 권한 범위는 자기 농가 구성원으로 한정한다(Data Scope).
3. **대표자 재설정**: 대표자 본인이 잊은 경우 시스템 관리자(SYS_ADMIN)가 같은 방식으로 재설정한다.
4. **임시 비밀번호 규칙**: 화면에 한 번만 표시한다. 최초 로그인 시 변경을 강제한다. 발급 즉시 해당 계정의 리프레시 토큰을 모두 폐기한다(ADR-0081 §3 방식).
5. **잠금 해제**: 시스템 관리자(SYS_ADMIN)가 `locked_until`을 즉시 해제할 수 있다. 농가 대표자는 잠금을 해제할 수 없다. 자동 해제(15분)는 그대로 둔다.
6. **기록**: 재설정과 잠금 해제는 `audit_log`(대상 사용자, 수행자, 일시, 사유)와 `access_log`에 남긴다.
7. **권한 코드**: 재설정 권한은 신규 코드(후보: `ACCOUNT_PASSWORD_RESET`)로 두며, 최종 코드명은 Permission 매핑표 반영 때 확정한다.

### 결정 이유

- 자가 재설정을 외부 문자 수단에 묶지 않아 비용과 연동 부담이 없다.
- 농가 안에서 대표자가 해결하는 방식은 현장 운영과 맞는다.
- 임시 비밀번호 강제 변경과 토큰 폐기로 재설정 후 탈취 위험을 줄인다.

### 고려한 선택지

1. **A(채택)**: 대표자 임시 재설정 + 관리자 잠금 해제.
2. B: 대표자 연락처로 문자 인증 재설정. 외부 발송 수단과 비용이 필요해 이번 단계에서 기각(추후 ADR로 재검토 가능).

### 영향

- **DDL**: 변경 없음(`app_user.failed_login_count`, `locked_until`은 DDL 9 초안에 있음). 재설정 이력은 `audit_log`를 쓴다.
- **API**: 재설정 API(대표자 → 구성원), 잠금 해제 API(시스템 관리자) 추가 필요. 최종 반영 시 API 명세 Core에 반영.
- **화면**: SCR-COMMON-01에 '비밀번호를 잊으셨나요? → 농가 대표자에게 문의' 안내. 구성원 재설정 Action은 구성원 관리 화면에 두며 위치는 묶음 F에서 확정한다.
- **Permission**: 신규 코드 1개. 역할 매트릭스 반영 필요.

### 검증 방법

- 대표자가 다른 농가 구성원을 재설정할 수 있고, 다른 농가 계정에는 `403`인지 확인.
- 임시 비밀번호로 로그인하면 변경 화면으로 강제 이동하는지 확인.
- 재설정 직후 기존 리프레시 토큰이 `401`로 거부되는지 확인.
- 잠금 중 관리자 해제 후 즉시 로그인되고, 대표자 해제 시도는 `403`인지 확인.

## ADR-0092. 회원가입 진입·입력 필드·본인 확인 (점검 묶음 A, A-04·Q-03)

- **상태**: Accepted (OTP 발송 수단은 ADR-0093에서 정한다). 개정 2026-10-06: 입력 항목에 사용자 이름(username) 추가(9개). 개정 2026-10-06(결정 7·8·9 추가, 등록부 점검 A-16·A-17·A-18 반영)
- **결정일**: 2026-10-05
- **결정자**: 프로젝트 의사결정권자(등록부 v0.1 Q-03·Q-09·Q-10·Q-12 응답, 2026-10-05)
- **관련 소스**:
  - `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.16.docx`(SCR-COMMON-01, SCR-ACCOUNT-05 — 신규 화면, 반영 예정)
  - `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.16.md`(§14 — 가입·OTP API 추가 예정)
  - `database/ddl/001_create_tables.sql`(`app_user` — 가입 열과 동의 이력 추가 검토)
- **관련 ADR**: ADR-0090(로그인 식별자, 휴대폰번호 역할 개정 필요), ADR-0072(초대 만료 6일 — 농가 소속), ADR-0030·0031(계정·농가 모델), ADR-0081(로그인 실패 문구), ADR-0086(푸시 — 가입 시 알림 동의 아님), BMD-0019(농가 데이터 이용 동의와 구분)
- **대체 ADR**: 없음.

### 문맥

등록부 Q-03 응답: 로그인 화면에서 사용자 ID가 없으면 '회원가입' 버튼으로 회원가입 화면에 간다. 가입 입력 항목을 아래 9개로 제한한다. 휴대폰번호는 OTP 인증에 쓰이므로 ADR-0090의 "휴대폰번호는 로그인에 쓰지 않는다"와 역할을 나눠 정해야 한다.

### 결정(제안)

1. **진입**: 로그인 화면(SCR-COMMON-01)의 '회원가입' 버튼이 항상 보인다. 입력한 ID가 없는지와 관계없이 노출하므로 계정 존재 여부가 드러나지 않는다.
2. **입력 필드 제한**: 회원가입 화면은 아래 9개 항목만 받는다. 사용자 이름은 2026-10-06 결정으로 추가했다(등록부 A-26). 다른 항목(주민등록번호 등)은 가입 화면에 두지 않는다.

   | 항목 | 필수 | 규칙 |
   |---|---|---|
   | 사용자 ID(user_id) | 필수 | ADR-0090 형식(영문 소문자·숫자 4~20자), 중복 확인, 변경 불가 |
   | 사용자 이름(username) | 필수 | 입력 1~20자(제안), 대표자 이름 표시에 쓰임 |
   | 휴대폰번호 | 필수 | 010-XXXX-XXXX, OTP 인증 완료 후 확정 |
   | 휴대폰 인증번호(OTP) | 필수 | 6자리, 입력 단계에서만 사용 |
   | 비밀번호 | 필수 | 8자 이상, Argon2id 저장(ADR-0081) |
   | 이메일 | 선택 | 부가 안내문 발송용(MVP 개발 단계, Q-10 응답) |
   | 이용약관 동의 | 필수 | 약관 버전과 동의 일시를 저장 |
   | 개인정보 수집·이용 동의 | 필수 | 동의 버전과 동의 일시를 저장 |
   | 마케팅 수신 동의 | 선택 | 별도 기록, 언제든 철회 가능 |

3. **OTP**: 가입 단계에서 휴대폰번호 본인 확인을 필수로 한다. 발송 수단, 사업자, 세부 규칙(자릿수, 유효 시간, 재발송, 실패 제한)은 ADR-0093에서 정한다.
4. **계정과 농가 소속 분리**: 가입은 계정만 만든다. 농가 소속은 초대(ADR-0072) 또는 농가 개설(FARM_STARTUP_PREP)로 따로 맺는다. 이 결정으로 등록부 A-04가 해소된다.
5. **휴대폰번호 역할**(Q-09 응답, 2026-10-06 ADR-0094로 개정: 가입 번호를 농가에 복사하는 절차는 폐지): 가입 시 입력한 휴대폰번호는 **본인 휴대폰 번호**다. `app_user`에 인증 시각과 함께 저장하며, 본인 확인에만 쓴다. 로그인 식별자가 아니다(ADR-0090). 대표자 연락처(농가 참조 항목)는 농가 쪽의 별도 항목이며, 대표자가 농가를 만들 때 가입 번호를 기본값으로 복사할 수 있다(복사 후 수정 가능).
6. **동의 기록**: 약관·개인정보·마케팅 동의는 사용자별 이력으로 남긴다. 동의 이력 테이블은 DDL 신설이 필요하다(DDL 10 초안 예정).
7. **번호당 1계정**(A-17, 2026-10-06 확정): `app_user.phone_number`의 유일 제약(UNIQUE)을 유지한다. 한 휴대폰번호로 계정은 하나만 만들 수 있다. 번호를 바꾼 사용자의 계정 복구는 ADR-0091의 관리자 경로로 처리한다. 농가 대표자 연락처(참조 항목)는 중복을 허용한다(ADR-0090).
8. **가입 후 랜딩**(A-16, 2026-10-06 확정): 가입 완료 사용자는 로그인해도 소속 농가가 없다. 이 경우 '소속 농가 없음' 안내 화면을 보여 주며, 초대 대기 목록(SCR-ACCOUNT-04)과 농가 개설(SCR-ACCOUNT-01) 링크를 둔다. 결정 4의 계정·농가 분리를 화면에서 구현하는 방식이다.
9. **비밀번호 확인 방식**(A-18, 2026-10-06 확정): 비밀번호 확인 입력 칸은 두지 않고, 입력 칸의 표시 토글(눈 아이콘)로 입력값을 확인한다. 필드 9개 제한을 유지한다.

### 응답 기록 (2026-10-05)

- **Q-09(휴대폰번호 역할)**: 가입 번호는 본인 휴대폰 번호다. 결정 5에 반영했다.
- **Q-10(이메일)**: MVP 개발 단계에서는 선택 항목이다. 용도는 부가 안내문 발송이다. 결정 2 표에 반영했다.
- **Q-11(OTP 발송 수단)**: 별도 ADR로 분리했다. ADR-0093에서 정한다.
- **Q-12(모바일 가입)**: 모바일과 PC 화면 모두에서 가입을 허용한다. 화면 설계는 두 환경 모두에 반영한다.

### 결정 이유

- 가입을 로그인 화면에서 시작하면 계정 존재 노출 없이 가입 흐름이 단순해진다.
- 입력 필드를 9개로 제한하면 개인정보 수집 범위가 명확해진다.
- 계정 가입과 농가 소속을 나누면 초대 구조(ADR-0072)를 바꾸지 않는다.

### 영향

- **ADR-0090 개정(2026-10-05)**: 휴대폰번호 역할을 두 가지로 나눴다(결정 5). 본인 확인용(`app_user`)과 대표자 연락처 참조 항목(농가)이다.
- **API**: 가입, OTP 발송, OTP 확인 API 추가. 최종 반영 시 API 명세 Core.
- **DDL**: `app_user`에 `phone_verified_at` 추가, `email` 추가(선택, NULL 허용). 동의 이력 테이블 신설(DDL 10 초안). `app_user.phone_number`의 UNIQUE 제약 유지 여부는 묶음 F에서 확인한다(번호 재사용 시 가입 불가 문제).
- **화면 ID(정정 2026-10-05)**: 사용자 회원가입은 신규 화면 **SCR-ACCOUNT-05**(PC·모바일)다. SCR-ACCOUNT-01은 영농경영계정(농가) 등록 화면으로 기존 역할을 유지하며, 이 ADR의 입력 필드 9개는 SCR-ACCOUNT-05에 적용한다. SCR-COMMON-01의 '회원가입' Action은 PC·모바일 모두 노출하며 SCR-ACCOUNT-05로 연결한다(Q-12). 화면 수는 55 → 56(Core 40 + Extended 16)이다.
- **PRD 근거 FR(PRD v1.21 예정, 2026-10-05 권장안 확정)**: FR-AUTH-26(사용자 회원가입 9개 항목·동의 기록), FR-AUTH-27(휴대폰 본인 확인 OTP). 두 FR은 PRD 개정 승인 후 작성한다.
- **초대(X-01)**: 초대 대상 식별을 인증된 휴대폰번호로 할 수 있는지 묶음 F에서 함께 검토.

### 검증 방법

- 미존재 ID로 로그인 실패 후에도 '회원가입' 버튼이 보이는지 확인.
- OTP 6회 실패 후 해당 번호로 가입이 막히는지 확인.
- 동의를 거부하면 가입 완료 버튼이 비활성인지 확인.
- 마케팅 동의를 해제해도 가입이 되는지 확인.

## ADR-0093. 회원가입 OTP 문자 발송 수단과 비용 부담 (점검 묶음 A, Q-11)

- **상태**: Accepted (2026-10-07 승인)
- **결정일**: 2026-10-05 (제안)
- **결정자**: 프로젝트 의사결정권자(2026-10-07 승인: 제안 상태 ADR-0081~0087·0093 승인)
- **관련 소스**:
  - `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.16.md`(§14 — OTP 발송·확인 API 추가 예정)
  - `docs/design/영농경영플랫폼_아키텍처_운영설계서_v1.0.docx`(§3 인증, §9 외부 연동 — 반영 예정)
  - `docs/BUSINESS_MODEL_DECISIONS.md`(BMD-0015 개인정보 처리방침 — 위탁 고지 대상 확인)
- **관련 ADR**: ADR-0092(회원가입, OTP 필수 단계), ADR-0081(인증 실패 제한), ADR-0082(배포·운영 보관)
- **대체 ADR**: 없음.

### 문맥

ADR-0092는 가입 시 본인 휴대폰번호를 OTP로 확인하도록 정했다. 이를 위해 문자(SMS) 발송이 필요하고, 외부 사업자와 계약·비용·개인정보 위탁이 새로 생긴다. 이 결정은 가입 흐름의 구현 가능성을 좌우하므로 별도 ADR로 다룬다.

### 결정(제안)

1. **발송 방식**: 국내 문자 발송 API 사업자를 연동한다. 후보는 2~3곳이며 계약 조건과 단가를 비교한 뒤 선정한다. 사업자 이름은 이 ADR에 확정하지 않는다.
2. **OTP 규칙**: 6자리 숫자, 유효 3분, 재발송은 1분 간격·하루 5회, 확인 실패 5회 시 해당 번호의 OTP를 무효화한다. 실패 기록은 `access_log`에 남긴다.
3. **비밀 값 관리**: 발송 API 키와 발신 번호는 환경변수로만 주입한다. 저장소, 로그, 화면에 넣지 않는다.
4. **개인정보 보호**: 휴대폰번호는 발송 목적에만 사용한다. 발송 로그의 번호는 가운데 자리를 가린다(예: 010-****-1234). 발송 로그 보관 기간은 ADR-0082 기준을 따른다.
5. **위탁 고지**: 문자 발송 사업자는 개인정보 처리 위탁 대상이므로 BMD-0015 개인정보 처리방침에 위탁 사실을 고지한다.
6. **비용 부담 주체(제안)**: 파일럿 기간에는 플랫폼 운영비에서 부담하고, 이후 과금 정책은 별도 BMD로 정한다. **확인 필요**.

### 고려한 선택지

1. **A(제안)**: 문자 발송 API 사업자 연동 + OTP.
2. B: 통신사·본인 확인 서비스 연동. 사업자 등록 요건과 비용이 커서 MVP 단계에서는 기각.
3. C: OTP 없이 가입. 본인 확인이 없어 중복 계정과 번호 도용을 막지 못해 기각. 본인 확인은 ADR-0092가 필수로 정했다.

### 결정 이유

- 본인 번호 확인을 문자 OTP로 하면 구현이 단순하고 비용이 예측 가능하다.
- 키와 번호를 환경변수와 마스킹으로 다루면 개인정보와 비밀 값 노출 위험을 줄인다.

### 영향

- **API**: OTP 발송, OTP 확인 API 추가(ADR-0092 연계).
- **운영**: 발송 사업자 계약, 발신 번호 등록, 발송 실패 알림 체계 필요.
- **BMD-0015**: 위탁 고지 문구 추가 필요.
- **DDL**: OTP 발급 이력 테이블 필요 여부를 DDL 10 초안에서 검토한다.

### 검증 방법

- 재발송 한도와 3분 만료가 적용되는지 확인.
- 발송 로그에 전체 번호가 남지 않는지 확인.
- 발송 API 키가 저장소와 로그에 없는지 확인.

## ADR-0094. 영농경영계정 대표자 속성 모델 (ADR-0030·0031 개정, 필지 소유주 사용자 참조)

- **상태**: Accepted (확인 항목 4건은 아래 '확인 필요'에 따로 적음)
- **결정일**: 2026-10-06
- **결정자**: 프로젝트 의사결정권자(등록부 결정 요청 답변 1~5, 2026-10-06)
- **관련 소스**:
  - `database/ddl/001_create_tables.sql`(`farm_business.representative_name`, `field.owner_id`, `app_user.username`)
  - `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.16.docx`(SCR-ACCOUNT-01, SCR-ACCOUNT-02, SCR-FIELD-01)
  - `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.16.md`(§14 계정 API)
  - 화면점검 등록부 v0.2(B-27, B-29)
- **관련 ADR**: ADR-0030(영농경영계정 5유형, N:M 소속), ADR-0031(Permission 모델, 권한은 역할로 판단), ADR-0090(휴대폰번호 역할), ADR-0092(회원가입 입력 8개), ADR-0072(초대)
- **대체 ADR**: 없음. ADR-0030·0031의 대표자 처리 부분만 보완한다(ADR-0030 본문은 변경하지 않음).

### 문맥

`farm_business.representative_name`은 자유 입력 문자열이라 실제 사용자와 연결되지 않는다. 대표자 지위는 `FARM_OWNER` 역할에만 있어서 누가 대표자인지 한 명으로 정할 수 없다. 대표자 연락처는 ADR-0090·0092에서 '농가 참조 항목'으로 정했지만, 계정에 연락처 열을 따로 두면 사용자 연락처와 두 곳에 같은 정보가 생긴다.

### 결정

1. **대표자 속성**: `farm_business.representative_user_id`를 둔다. 값은 대표자의 **사용자 ID(`app_user.user_id`)**다. **계정당 1명**이며, 정식 계정과 준비 계정(FARM_STARTUP_PREP) 모두 필수다(준비 계정은 신청자가 대표자다).
2. **역할 무결성**: 대표자로 지정된 사용자는 그 계정의 활성 `FARM_OWNER` 역할을 반드시 가진다. 지정, 이양, 역할 제거, 소속 나가기는 같은 트랜잭션에서 검사한다.
3. **공동 대표**: 공동 대표는 `FARM_OWNER` 역할을 추가로 부여하는 방식으로만 허용한다. 속성 대표자는 여전히 1명이다.
4. **대표자 공백 금지**: 대표자를 이양하기 전에는 현재 대표자가 소속을 나가거나 역할을 잃을 수 없다(`409`).
5. **대표자 이름**: 별도 열을 두지 않고 사용자 이름(`app_user.username`)에서 가져온다. `farm_business.representative_name`은 삭제한다(DDL 9 재작성 때 반영).
6. **대표자 연락처**: `farm_business`에 `representative_phone`을 추가하지 않는다. 대표자의 `app_user.phone_number`를 참조해 표시한다. ADR-0090 결정 5의 "농가 참조 항목"은 이 방식으로 대체되고, ADR-0092 결정 5의 "가입 번호를 농가에 복사" 항목은 폐지된다(복사할 필요가 없음).
7. **대표자 사용자 기준**: 대표자는 반드시 플랫폼 사용자 계정을 가진 사람이다. 법인 계정도 같다. 플랫폼을 쓰지 않는 법인 대표는 대표자로 지정하지 않고, 실제로 플랫폼을 쓰는 임직원을 대표자로 지정한다.
8. **대표자 이양**: 현재 대표자만 호출할 수 있다. 같은 트랜잭션에서 대표자 속성을 바꾸고, 새 대표자에게 `FARM_OWNER`를 부여한다. 이전 대표자는 `FARM_OWNER`를 유지하거나 제거하도록 선택한다(기본: 유지). 이력과 `audit_log`를 남긴다.
9. **필지 소유주**: `field.owner_id`는 소유주의 **사용자 ID(`app_user.user_id`)** 값을 가진다. **NOT NULL**로 하고, 등록 시 기본값은 계정 대표자다. 필지 등록자는 `created_by`로 따로 남긴다. B-27의 "owner_id 제거" 안은 채택하지 않는다.

### 확인 필요

- **C-A. 사용자 이름의 입력 경로 (해소, 2026-10-06)**: 사용자 이름(`username`)은 회원가입 화면의 9번째 항목으로 받는다. 필드 제한 변경은 승인 완료다(ADR-0092 개정, 등록부 A-26).
- **C-B. 계정 유형 분류**: 답변은 계정 유형을 "법인, 개인, 개인사업자" 세 가지로 말했다. 그러나 ADR-0030과 DDL은 5개 유형(개인 농업인, 개인사업자 농업인, 농업법인, 공동영농조직, 귀농·창농 준비자)이다. 세 분류는 대표자 기준의 묶음인지, 유형 자체를 줄이는지 확인이 필요하다. 이 ADR은 5개 유형을 유지한다.
- **C-C. 필지 소유주의 의미**: 임대 필지의 토지 소유자는 플랫폼 사용자가 아니다(임대차 계약의 임대인, `lessor_name`). 따라서 `owner_id`는 "토지 소유자"가 아니라 "필지를 책임지는 사용자"로 정의하는 것이 안전하다. 토지 소유자 정보가 OWNED 필지에서 따로 필요한지도 확인한다.
- **C-D. 소유주 변경 권한**: `owner_id`를 바꿀 수 있는 역할을 정해야 한다(후보: FARM_OWNER, FARM_MANAGER).
- **D-1. 다른 사용자 참조 열의 이름과 값**: 대표자·소유주 열만 사용자 ID(`user_id`)를 가리킨다. `created_by`, `user_farm_role.user_id` 등 나머지 사용자 참조 열은 이름과 달리 기본키 값(UUID, `app_user_id`)을 쓴다. 이름과 값이 다른 열이 생기므로 혼동 위험이 있다. 나머지 열 이름 정비는 이번 DDL에 넣지 않았다(변경 범위가 커서). 이름을 맞출지 결정이 필요하다.
- **DDL 초안(2026-10-06, 미적용)**: `009_draft_adr0081_0087.sql`을 갱신했다(phone_verified_at, user_terms_consent_log, access_log 코드 추가). `010_migration_app_user_pk.sql`을 새로 만들었다(기본키 정정, representative_user_id, field.owner_id, B-25). 두 파일 모두 임시 스키마 드라이런과 승인 전까지 실 DB에 적용하지 않는다.
- **C-E. 기본키 처리 방식 (승인, 2026-10-06)**: 권장안 (가)를 승인으로 기록한다. 기본키는 `app_user_id`(UUID, 내부 키)로 두고, `user_id`(TEXT, 유일, 변경 불가)는 사용자 ID로 쓴다. 대표자와 소유주 참조는 `user_id`를 가리킨다. 기본키 변경은 실 DB에 적용된 DDL 001을 고치지 않고 **DDL 10 마이그레이션**으로 처리한다. 답변에 방식이 명시되지 않아 (가)로 기록했으며, 다르면 정정한다. ADR-0030의 비식별 내부 키 원칙은 기본키(`app_user_id`)에 유지되고, 사용자 ID 참조와의 긴장은 이 결정으로 받아들인다.

### 결정 이유

- 대표자를 속성으로 두면 "대표자 한 명"이라는 규칙을 DB 열과 외래키로 검증할 수 있다. 역할만으로 판단하면 여러 명이 있을 때 기준이 없다.
- 연락처와 이름을 사용자에게서 가져오면 정보가 한 곳에만 있어 바뀌었을 때 불일치가 생기지 않는다.
- 권한은 ADR-0031대로 역할로 판단하므로 대표자 속성은 지위와 표시 용도만 맡는다.

### 고려한 선택지

1. **A(채택)**: 대표자 속성(사용자 참조, 1명) + 권한은 역할. 공동 대표는 역할로만.
2. B: 역할(`FARM_OWNER`)만으로 대표자 판단. 대표자가 여러 명일 때 기준이 없어 기각.
3. C: 계정에 대표자 이름·연락처를 자유 입력으로 둠. 사용자 정보와 중복되어 기각.

### 영향

- **사용자 열 정정(2026-10-06)**: `app_user`의 열은 `user_id`(사용자 ID, TEXT, 유일, NOT NULL, 변경 불가)와 `username`(사용자 이름, NOT NULL)이다. 로그인 식별자는 `user_id`이며 `login_id`라는 이름은 쓰지 않는다(ADR-0090 개정 참조). 현재 DDL 001의 `user_id`는 UUID 기본키라서 이름이 겹친다. 기본키 처리 방식은 C-E에서 정한다.
- **DDL 9 재작성(X-06과 함께)**: `farm_business`에 `representative_user_id`(NOT NULL, `app_user.user_id` 참조)를 추가하고 `representative_name`을 삭제한다. `field.owner_id`는 NOT NULL로 바꾼다. `app_user.username`은 `login_id`로 바꾸고 이름 열(C-A 결과)을 추가한다.
- **API**: `POST /farm-businesses`는 생성자를 대표자로 지정한다. 대표자 이양 API를 추가한다(결정 8). 계정 정보 응답에 대표자 이름과 연락처를 포함한다.
- **화면**: SCR-ACCOUNT-02에 대표자 표시(이름, 연락처 참조), 대표자 이양은 대표자만. SCR-FIELD-01은 소유주 열을 표시한다(B-26과 연결).
- **관련 ADR 개정 기록**: ADR-0090(결정 5의 연락처 참조 방식을 결정 6으로 대체), ADR-0092(결정 5의 연락처 복사 항목 폐지).

### 검증 방법

- 대표자가 없는 계정을 만들 수 없는지 확인(NOT NULL).
- 대표자의 `FARM_OWNER` 역할을 제거하거나 소속을 나가려 하면 `409`인지 확인.
- 이양 후 새 대표자의 역할과 속성이 함께 바뀌는지 확인.
- 대표자 연락처를 바꾸면 계정 화면에 바로 반영되는지 확인.

## ADR-0095. 현장 입력 오프라인 범위 확장: 작업일지의 자재·인력·장비 기록 포함 (ADR-0065 개정)

- **상태**: Accepted
- **결정일**: 2026-10-06
- **결정자**: 프로젝트 의사결정권자(등록부 v0.8 CG-10 응답, 2026-10-06: "권장안으로 적용")
- **관련 소스**:
  - `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.16.md`(§0.5.5, `POST /work-logs/sync` — payload 확장 반영 예정)
  - `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.16.docx`(SCR-WORK-M-01 — 오프라인 자식 기록 흐름 반영 예정)
  - 화면점검 등록부 v0.8 CG-09·CG-10
- **관련 ADR**: ADR-0065(개정 대상), ADR-0085(오프라인 클라이언트 구조, outbox 분리), ADR-0084(파일 저장, 사진 업로드 경로), ADR-0058(멱등 키)
- **대체 ADR**: 없음. ADR-0065 결정 1을 넓히고, 결정 2의 "온라인 전용" 목록은 그대로 둔다.

### 문맥

ADR-0065는 MVP 오프라인 범위를 작업일지(`work_log`)로만 정했다. 현장 작업은 작업일지와 함께 자재, 인력, 장비 사용 기록이 한 번에 생긴다. 등록부 CG-10에서 확인된 대로 저장 후에야 `work_log_id`로 자식 기록을 보낼 수 있어, 오프라인에서는 자재·인력·장비 입력 경로가 없었다.

### 결정

1. **오프라인 범위 확장**: 오프라인 임시 저장과 동기화 대상은 **작업일지와 그 하위 기록(자재 사용, 인력 투입, 장비 사용)**이다.
2. **사진은 ADR-0085의 사진 큐(`outbox_photo`)로 처리**한다. 사진 바이너리를 sync 배치에 넣지 않는다. 사진 업로드는 ADR-0084 경로를 쓴다.
3. **sync payload**: `work_log[]` 각 항목 안에 `materials[]`, `labor[]`, `equipment[]` 배열을 둔다. 하위 기록마다 `client_temp_id`를 붙여 멱등성을 보장한다(ADR-0058).
4. **충돌 처리**: 작업일지 충돌 규칙(중복 검증, `SYNC_FAILED`, 관리자 검토 큐)을 하위 기록에도 같이 적용한다. 하위 기록 하나가 충돌하면 해당 작업일지 전체를 검토 대상으로 둔다.
5. **온라인 전용 유지**: 수확, 생육, 병해충, 재해, 폐기 요청, 비용은 ADR-0065 결정 2 그대로 온라인 전용이다.
6. **검증 필요**: 현장에서 자식 기록의 동기화 실패율을 확인하고, 필요하면 재검토한다(ADR-0065 결정 4와 같은 조건).

### 결정 이유

- 현장 작업 한 건은 작업일지, 자재, 인력이 함께 생기므로 분리하면 현장 흐름이 끊긴다.
- 사진을 큐로 나누면 바이너리 전송과 기록 동기화가 서로 실패해도 기록 자체는 저장된다(ADR-0085 구조와 맞음).
- 하위 기록에 같은 멱등 규칙을 적용하면 기존 충돌 처리 구조를 재사용할 수 있다.

### 고려한 선택지

1. **A(채택)**: 작업일지와 하위 기록(자재·인력·장비)을 sync에 포함, 사진은 별도 큐.
2. B: 자재·인력·장비를 온라인 전용으로 유지. 현장 흐름이 끊겨 기각.
3. C: 모든 현장 입력을 오프라인으로 확장. 충돌 규칙이 검증되지 않아 기각(ADR-0065 결정 3).

### 영향

- **API**: `POST /work-logs/sync` payload에 `materials[]`, `labor[]`, `equipment[]` 추가(API 명세 Core 개정 시 반영). 응답의 충돌 항목에 하위 기록 식별자 포함.
- **화면**: SCR-WORK-M-01에 자식 기록의 로컬 상태 배지(저장됨·동기화 대기·실패) 표시. SCR-WORK-M-02 비교 항목에 하위 기록 포함.
- **DDL**: 변경 없음. `client_temp_id`는 자식 테이블에도 필요한지 DDL 검토 시 확인(확인 필요).

### 검증 방법

- 오프라인 상태에서 작업일지 1건과 자재 2건, 인력 1건을 입력한 뒤 연결 복구 시 한 번에 동기화되는지 확인.
- 같은 `client_temp_id`로 두 번 보내도 중복 저장되지 않는지 확인.
- 하위 기록 하나만 4xx 실패하면 작업일지 전체가 `SYNC_FAILED`로 남고 관리자 검토 큐에 나타나는지 확인.

## ADR-0096. 현장 작업 권한 범위: 담당자 후보와 대리 입력 기록의 본인 기준

- **상태**: Accepted (담당자 배정 데이터 구조는 확인 필요, 아래 '확인 필요' 참고)
- **결정일**: 2026-10-06
- **결정자**: 프로젝트 의사결정권자(등록부 v0.8 CG-07·CG-14 응답, 2026-10-06: "권장안으로 적용")
- **관련 소스**:
  - `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.16.docx`(SCR-PLAN-02 담당자 후보, SCR-WORK-M-02 권한 매트릭스 — 반영 예정)
  - `docs/design/영농경영플랫폼_역할권한매트릭스_v1.8.docx`(FIELD_WORKER, FARM_MANAGER 범위)
  - 화면점검 등록부 v0.8 CG-07·CG-14
- **관련 ADR**: ADR-0041(Data Scope, ASSIGNED_FIELDS), ADR-0051(담당 재할당은 work_plan만), ADR-0031(Permission 모델), ADR-0079(역할 매트릭스 기준선)
- **대체 ADR**: 없음.

### 결정

1. **담당자 후보(CG-07)**: 작업계획의 담당자(`assignee_id`) 후보는 **해당 작형의 필지에 배정된 사용자 중 FIELD_WORKER 또는 FARM_MANAGER 역할을 가진 사용자**로 제한한다. 농장 소속 사용자 전체에서 고르지 않는다.
2. **대리 입력 기록의 본인 기준(CG-14)**: SCR-WORK-M-02의 "본인 항목"은 **기록 입력자(`created_by`)가 본인인 항목**이다. FARM_MANAGER가 대리 입력한 기록은 입력한 FARM_MANAGER 본인에게만 "본인 항목"으로 보인다. FIELD_WORKER는 자신이 입력한 기록만 본다.
3. **권한 판단**은 ADR-0041대로 요청마다 역할×계정×데이터 범위로 한다. 화면 목록의 "본인 항목"은 `created_by` 기준이다.

### 결정 이유

- 담당자를 배정 범위 안에서만 고르면 권한이 없는 사람에게 작업이 배정되는 일을 막는다.
- 입력자 기준은 기록에 이미 있는 `created_by`로 판단할 수 있어 DDL 변경 없이 쓸 수 있다.

### 확인 필요

- **C-M(필지 배정 구조)**: 1번의 "필지에 배정된 사용자"를 저장하는 테이블이 DDL에 없다. ASSIGNED_FIELDS 범위(ADR-0041)만 있고, 사용자와 필지를 잇는 배정 정보가 없다. 배정 테이블(예: `field_assignment`)을 신설할지, 다른 방법을 쓸지 결정이 필요하다. 이 결정 전까지 담당자 후보 규칙은 **구현 불가**다.

### 영향

- **화면**: SCR-PLAN-02 담당자 선택 목록 조건 정정. SCR-WORK-M-02 '본인 항목' 설명 정정.
- **Permission**: 변경 없음.
- **DDL**: 1번은 C-M 결정에 따른다. 2번은 변경 없음.

### 검증 방법

- FARM_MANAGER가 대리 입력한 기록이 FARM_MANAGER 본인에게만 "본인 항목"으로 보이는지 확인.
- 배정되지 않은 필지의 사용자가 담당자 후보에 나오지 않는지 확인(C-M 결정 후).

## ADR-0097. 자재 구매 단가의 비용 인식 시점: 현금 기준은 구매일, 경영원가 기준은 사용일 (ADR-0012 보완)

- **상태**: Accepted
- **결정일**: 2026-10-06
- **결정자**: 프로젝트 의사결정권자(등록부 v0.6 DG-05 응답, 2026-10-06: "구매 단가를 비용에 반영할 것")
- **관련 소스**:
  - `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.16.docx`(SCR-MATERIAL-01, SCR-COST-01 — 반영 예정)
  - `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.16.md`(`POST /materials/stock`, `POST /cost-logs` — 구매 비용 생성 반영 예정)
  - 화면점검 등록부 v0.6 DG-05·DG-14
- **관련 ADR**: ADR-0012(자재·인력·장비 비용 계산과 배분, 실제 거래단가와 표준단가), ADR-0098(기준별 포함 항목, 같은 묶음), ADR-0067(인건비 기준), ADR-0053(장비비 구성), ADR-0054(정정·재계산), ADR-0055(손실 항목 분리)
- **대체 ADR**: 없음. ADR-0012의 자재비 계산 중 "구매 단가 반영 시점"을 보완한다.

### 문맥

ADR-0012는 자재비를 실제 거래단가와 표준단가로 나눠 계산하도록 했다. 자재 구매 기록(`material_stock_txn` PURCHASE)에는 단가가 있지만, 비용(`cost_log`)을 만들지 않았다. 자재비는 사용 기록(작업일지 투입)에서만 생겼다. 등록부 DG-05에서 구매 단가를 비용으로 반영하기로 했으므로, 구매와 사용 중 **언제 비용을 인식할지**를 정해야 한다. 구매 시점과 사용 시점에 모두 비용을 만들면 같은 자재가 두 번 계산되므로, 기준을 나눠야 한다.

### 결정

1. **현금 기준**: 자재 구매 지출은 **구매일(`txn_date`)에 비용으로 인식**한다. 금액은 `구매 단가 × 구매 수량`이다. 사용하지 않고 남은 재고도 구매한 해의 현금 지출에 포함된다.
2. **경영원가 기준**: 자재비는 **사용일에 비용으로 인식**한다. 금액은 `사용량 × 단가`(실제 거래단가 또는 표준단가, ADR-0012)다. 구매 후 아직 쓰지 않은 재고는 비용이 아니라 재고 자산이다.
3. **구매 비용의 귀속**: 현금 기준 구매 비용은 구매 기록에 지정한 작형(또는 공동 배분 대상)에 귀속한다. 작형을 지정하지 않은 구매는 공동비용으로 두고 ADR-0012의 배분 기준으로 나눈다.
4. **중복 방지**: 같은 기준 안에서는 구매와 사용 비용을 동시에 인식하지 않는다. 현금 기준은 구매만, 경영원가 기준은 사용만 본다. 두 기준의 차이는 ADR-0098의 조정 항목으로 설명한다.
5. **정정과 취소**: 구매 기록을 정정하거나 취소하면 연결된 구매 비용도 같은 트랜잭션에서 정정·취소한다(ADR-0054). 마감 기간의 구매 기록은 정정하지 않는다(ADR-0070).
6. **재고 조정·폐기**: ADJUSTMENT와 DISPOSAL은 비용을 만들지 않는다. 손실은 ADR-0055에 따라 `loss_factors`로 따로 보여 준다.

### 결정 이유

- 현금 기준은 실제로 나간 돈을 보여 주고, 경영원가 기준은 실제로 쓴 자재의 원가를 보여 준다. 두 기준을 나란히 보여 주려면 인식 시점이 달라야 한다.
- 구매와 사용에 모두 비용을 만들면 같은 자재가 두 번 계산된다. 기준을 나누면 이 문제가 사라진다.

### 고려한 선택지

1. **A(채택)**: 현금 기준은 구매일, 경영원가 기준은 사용일.
2. B: 구매 시점에만 비용 인식. 경영원가 기준의 사용 원가를 설명할 수 없어 기각.
3. C: 사용 시점에만 비용 인식(현재 구조). 구매 단가가 비용에 반영되지 않아 DG-05 답변과 맞지 않아 기각.

### 영향

- **API**: `POST /materials/stock`에서 PURCHASE 거래는 현금 기준 `cost_log`를 함께 만든다. 작형 지정 필드 추가(DG-15와 연결).
- **DDL**: `cost_log`에 인식 기준(현금/경영원가) 구분 열이 필요하다(DDL 검토 시 확인, 확인 필요 C-O).
- **화면**: SCR-MATERIAL-01의 구매 등록이 비용 현황에 반영됨을 안내. SCR-COST-01에서 기준별로 구매 비용과 사용 비용을 구분해 표시.

### 검증 방법

- 자재 100 구매 후 20만 사용한 경우: 현금 기준은 구매 시점에 100 전체, 경영원가 기준은 사용 시점에 20만큼만 잡히는지 확인.
- 같은 구매에 대해 두 기준의 비용이 중복 인식되지 않는지 확인.
- 구매 기록을 정정하면 현금 기준 비용만 바뀌고 사용 기준 비용은 바뀌지 않는지 확인.

## ADR-0098. 현금 기준과 경영원가 기준의 포함 항목과 조정 규칙

- **상태**: Accepted
- **결정일**: 2026-10-06
- **결정자**: 프로젝트 의사결정권자(등록부 v0.6 DG-14 응답, 2026-10-06: 포함 항목 검토 요청, 권장안 기본 등록 응답)
- **관련 소스**:
  - `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.16.docx`(SCR-COST-01 기준 탭 — 반영 예정)
  - 화면점검 등록부 v0.6 DG-14
- **관련 ADR**: ADR-0097(구매·사용 인식 시점), ADR-0067(인건비 기준), ADR-0053(장비비 구성), ADR-0012(비용 계산·배분), ADR-0055(손실 항목)
- **대체 ADR**: 없음.

### 결정

1. **포함 항목표**

| 비용 항목 | 현금 기준 | 경영원가 기준 | 근거 |
|---|---|---|---|
| 자재비 — 구매 지출 | 포함(구매일) | 제외 | ADR-0097 |
| 자재비 — 사용분 | 제외 | 포함(사용일) | ADR-0097, ADR-0012 |
| 인건비 — 고용(HIRED) 실지급 | 포함 | 포함 | ADR-0067 |
| 인건비 — 도급(CONTRACTED) 계약금액 | 포함 | 포함 | ADR-0067 |
| 인건비 — 자가·가족(SELF·FAMILY) | 제외(0원) | 포함(표준 일당 × 일수) | ADR-0067 |
| 장비비 — 연료·수리·보험 | 포함 | 포함 | ADR-0053 |
| 장비비 — 임차료 | 포함 | 포함 | ADR-0053 |
| 장비비 — 감가상각(보유 장비) | 제외(비현금) | 포함 | ADR-0053 |
| 기타 비용(14개 항목 중 현금 지출분) | 포함 | 포함 | ADR-0029 |
| 공동비용 배분분 | 배분 기준에 따라 포함 | 배분 기준에 따라 포함 | ADR-0012 |
| 보조금 | 정책(ADR-0029)에 따라 차감 또는 수익 | 정책에 따라 차감 또는 수익 | ADR-0029 |
| 재고 조정·폐기 손실 | 제외 | 제외(ADR-0055 손실 항목으로 따로 표시) | ADR-0055 |

2. **조정 규칙(두 기준의 차이 설명)**: 같은 작형에 대해 `경영원가 − 현금 = 자가·가족 노동 + 감가상각 + (사용분 원가 − 구매 지출)`이다. 마지막 항은 기초 재고 사용분과 기말 재고 변화에서 나온다. 화면은 이 조정 항목을 기준 탭 아래에 표로 보여 준다.
3. **보조금**: 현금 기준과 경영원가 기준에서 같은 정책을 쓴다. 정책은 ADR-0029에 따라 확정한다. 정책이 정해지기 전에는 보조금을 차감하지 않고 별도 행으로 표시한다.
4. **공동비용**: 두 기준 모두 ADR-0012의 배분 기준을 쓴다. 배분 결과는 기준별로 따로 저장하지 않고 같은 배분 묶음을 공유한다.
5. **화면 표시**: SCR-COST-01은 기준 선택(현금 / 경영원가)과 항목 구분(직접비 / 배분비) 필터를 둔다. 기준 탭 아래에 포함 항목 표와 조정 항목을 보여 준다.

### 결정 이유

- 자가 노동과 감가상각은 현금이 나가지 않으므로 현금 기준에서 빼야 한다. 반대로 경영원가에서는 생산에 쓴 비용이므로 넣어야 한다.
- 조정 항목을 하나의 식으로 보여 주면 두 기준이 어긋나는 이유가 분명해진다.

### 고려한 선택지

1. **A(채택)**: 위 포함표와 조정 규칙.
2. B: 두 기준을 같은 항목으로 두고 금액만 다르게 계산. 차이를 설명할 수 없어 기각.

### 확인 필요

- **자가 소유 토지의 기회비용**: MVP에서는 포함하지 않는다. 포함 여부는 별도 결정이 필요하다(확인 필요, C-P).
- **이자(자본비용)**: MVP에서는 포함하지 않는다.

### 영향

- **화면**: SCR-COST-01 기준 탭 정정(기준 선택, 포함 항목표, 조정 항목).
- **API**: 비용 현황 응답에 기준별 금액과 조정 항목 포함(`GET /cost-logs`, 집계 3종 — API 변경 검토).
- **DDL**: ADR-0097의 인식 기준 열과 함께 검토(C-O).

### 검증 방법

- 자가 노동 3일(표준 일당 10만 원)이 있는 작형에서 경영원가 − 현금 = 30만 원인지 확인.
- 보유 장비 감가상각이 현금 기준에서 빠지는지 확인.
- 조정 항목의 합이 두 기준 차이와 같은지 확인.

## ADR-0099. 판매 등록자 본인의 판매 확정 허용 (판매 확정 권한 규칙, 묶음 E EG-13)

- **상태**: Accepted
- **결정일**: 2026-10-06
- **결정자**: 프로젝트 의사결정권자(등록부 v0.5 EG-13 응답, 2026-10-06: "판매 등록자 본인 확정 가능")
- **관련 소스**: `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.16.docx`(SCR-SALE-02 — 반영 예정), `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.16.md`(`POST /sales-logs/{id}/confirm`), 화면점검 등록부 EG-13
- **관련 ADR/BMD**: BMD-0017(정산 확정자 ≠ 판매 확정자 분리 — 유지), ADR-0031(Permission 모델), ADR-0054(확정 취소 권한)
- **대체 ADR**: 없음.

### 결정

1. 판매를 등록한 사용자는 같은 판매를 **본인이 확정할 수 있다**. 등록자와 확정자를 다르게 요구하지 않는다.
2. 판매 확정자와 정산 확정자의 분리(BMD-0017)는 **그대로 유지한다.** 판매 등록자가 확정한 판매라도 정산 확정은 다른 사용자가 해야 한다.
3. 확정 권한은 기존 Permission(`SALES_CONFIRM`: FARM_OWNER, SALES_MANAGER)으로 판단한다. 등록 권한(`SALES_CREATE`)만 가진 사용자는 확정할 수 없다.

### 결정 이유

- 소규모 농가에서는 대표자가 등록과 확정을 함께 하는 경우가 많다. 분리를 강제하면 운영이 막힌다.
- 판매 확정과 정산 확정이 분리되어 있어 매출 기록과 입금 처리의 통제는 유지된다.

### 영향

- **화면**: SCR-SALE-02의 확정 Action은 등록자 본인에게도 활성. 등록자 정보는 목록에 표시한다.
- **API**: `POST /sales-logs/{id}/confirm`에 등록자 검사를 넣지 않는다.

### 검증 방법

- 판매 등록자(FARM_OWNER)가 본인 판매를 확정할 수 있는지 확인.
- 같은 사용자가 판매를 확정하고 정산까지 확정하면 `403`인지 확인(BMD-0017).

## ADR-0100. 판매 채널 코드 목록 확정 (묶음 E EG-14)

- **상태**: Accepted
- **결정일**: 2026-10-06
- **결정자**: 프로젝트 의사결정권자(등록부 v0.5 EG-14 응답, 2026-10-06: "확정 함")
- **관련 소스**: `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.16.docx`(SCR-SALE-01, SCR-SALE-03), `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.16.md`(`POST /sales-logs`, `GET /sales-logs/channel-summary`), `database/ddl/001_create_tables.sql`(sales_log.sales_channel), 화면점검 등록부 EG-10·EG-14
- **관련 ADR**: ADR-0013(품질등급·판매단가), ADR-0029(코드 체계), ADR-0012(배분 기준)
- **대체 ADR**: 없음.

### 결정

1. 판매채널은 **자유 문자열이 아니라 코드 목록에서 고른다**. 코드 분류는 `SALES_CHANNEL`이다.
2. 초기 코드(MVP):

| 코드 | 명칭 | 비고 |
|---|---|---|
| DIRECT | 직판 | 농가가 실수요자에게 직접 판매 |
| AUCTION_MARKET | 공판장 | 공영 경매 |
| WHOLESALE_MARKET | 도매시장 | 도매시장 출하 |
| ONLINE | 온라인 | 온라인 판매 |
| OTHER | 기타 | 명칭을 자유 입력(예외 채널만). 기타 비율이 높으면 코드 추가를 검토 |

3. 판매채널은 **필수** 항목이다(EG-10).
4. 코드 추가·비활성은 SCR-MASTER-01(코드 관리)에서 한다. 과거 판매의 채널은 바뀌지 않는다.

### 결정 이유

- 채널 비교(SCR-SALE-03)는 같은 채널을 같은 이름으로 묶을 때만 성립한다.
- 기타를 남겨 두면 예외 채널을 막지 않고, 기타 비율로 코드 추가 필요성을 판단할 수 있다.

### 영향

- **DDL**: `sales_log.sales_channel`은 코드 목록을 따른다(CHECK 또는 `code_detail` 참조, DDL 검토 시 확정). 기존 행의 채널 값은 매핑 검토가 필요하다(확인 필요).
- **API**: `POST /sales-logs`의 `sales_channel`을 코드 값으로 검증한다.
- **화면**: SCR-SALE-01은 선택형, SCR-SALE-03 필터와 값 목록을 통일.

### 검증 방법

- 코드 목록에 없는 채널 값을 보내면 `422`인지 확인.
- 기타 선택 시 명칭 입력이 필수인지 확인.
- 채널 비교 집계에 같은 채널이 한 행으로 묶이는지 확인.

## ADR-0101. 손익분기 지표 정의 (묶음 E EG-24)

- **상태**: Accepted
- **결정일**: 2026-10-06
- **결정자**: 프로젝트 의사결정권자(등록부 v0.5 EG-24 응답, 2026-10-06: 지표 정의 검토 요청, 권장안 처리 응답)
- **관련 소스**: `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.16.docx`(SCR-PROFIT-01 — 반영 예정), `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.16.md`(`GET /crop-cycles/{id}/profit-summary`), 화면점검 등록부 EG-23·EG-24
- **관련 ADR**: ADR-0098(현금·경영원가 기준), ADR-0055(손실 요인 분리, 상품화율 원물 기준), ADR-0097(구매·사용 인식 시점), ADR-0012(실제 거래단가와 표준단가)
- **대체 ADR**: 없음.

### 결정

1. **기준**: 손익분기 지표는 손익 기준(`profit_basis`: 현금 / 경영원가, ADR-0098)마다 따로 계산한다. 같은 화면에서 두 기준을 섞지 않는다.
2. **총비용**: 선택한 기준의 작형 총비용이다(ADR-0098 포함 항목표). 손실 요인(ADR-0055)은 총비용에 넣지 않는다.
3. **실현 단가**: 수수료·운송비 등 정산 공제(`settlement_log`)를 뺀 순 판매단가의 가중평균이다. 확정된 판매만 쓴다. 확정 판매가 없으면 지표를 표시하지 않는다.
4. **손익분기 수량**: `총비용 ÷ 실현 단가`(kg 단위). 이 수량 이상 팔면 비용을 회수한다.
5. **손익분기 단가**: `총비용 ÷ 판매수량`(원/kg). 실제 판매한 수량 기준이다. 수확 전이나 판매 전에는 예상 수량(목표수확량 × 상품화율, ADR-0055)으로 예상 값을 표시하고 '예상'으로 표시한다.
6. **표시 조건**: 판매수량이 0이거나 확정 판매가 없으면 값 대신 '계산 불가'를 표시한다.
7. **목표 대비 편차(EG-23)**: 같은 방식으로 `실적 − 목표`를 계산한다. 목표수확량과 목표수익은 CYCLE-02의 값을 쓴다. 단위는 kg과 원이다.

### 결정 이유

- 손익분기 수량은 "얼마를 팔아야 본전인가"를, 손익분기 단가는 "얼마에 팔아야 본전인가"를 답한다. 농업 경영 판단에 직접 쓰인다.
- 두 기준을 섞으면 자가 노동이나 감가상각이 빠진 값과 포함된 값이 같은 화면에 나와 판단을 흐린다.
- 확정 판매만 쓰면 아직 정산되지 않은 금액이 지표를 왜곡하지 않는다.

### 고려한 선택지

1. **A(채택)**: 기준별 계산, 실현 단가 기준, 확정 판매만 사용.
2. B: 판매 등록(PENDING)까지 포함. 확정 전 금액이 섞여 기각.
3. C: 목표 단가 기준. 실제 판매와 달라 기각.

### 영향

- **API**: `GET /crop-cycles/{id}/profit-summary` 응답에 손익분기 수량, 손익분기 단가, 목표 대비 편차, 계산 불가 사유 추가(API 변경).
- **화면**: SCR-PROFIT-01에 지표 카드(손익분기 수량, 손익분기 단가, 목표 대비 편차)와 계산식 툴팁 표시. 예상 값은 '예상' 배지.

### 검증 방법

- 총비용 100만 원, 실현 단가 1,000원/kg일 때 손익분기 수량이 1,000kg인지 확인.
- 판매수량 0인 작형에서 '계산 불가'가 표시되는지 확인.
- 현금 기준과 경영원가 기준의 손익분기 수량이 ADR-0098 조정 항목만큼 차이 나는지 확인.

## ADR-0102. 마감 실행·재오픈 통제 규칙: 시즌 마감은 농장주만, 재오픈 요청자 본인 승인 금지 (묶음 F AF-19·AF-23)

- **상태**: Accepted
- **결정일**: 2026-10-06
- **결정자**: 프로젝트 의사결정권자(등록부 v0.5 AF-19·AF-23 응답, 2026-10-06: "시즌 마감은 농장주만", "재오픈 요청자 본인 승인 금지")
- **관련 소스**: `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.16.docx`(SCR-CLOSE-01, SCR-CLOSE-02 — 반영 예정), `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.16.md`(`POST /crop-cycles/{id}/close-season`, `POST /close-periods/{id}/reopen`), 화면점검 등록부 AF-19·AF-23
- **관련 ADR**: ADR-0080(재오픈 요청 권한 분리), ADR-0043(마감 기간), ADR-0054(마감 정책), ADR-0069·0070(월 마감 범위), ADR-0031(Permission 모델)
- **대체 ADR**: 없음.

### 결정

1. **시즌 마감 실행은 농장주(FARM_OWNER)만 할 수 있다.** 월 마감(`close-monthly`)의 실행 권한(FARM_OWNER, FARM_MANAGER)은 그대로 둔다. 시즌 마감의 `CLOSE_PERIOD_CLOSE` 권한 보유자는 FARM_OWNER로 한정한다.
2. **재오픈 요청자 본인은 그 요청을 승인할 수 없다.** 요청(`CLOSE_PERIOD_REOPEN_REQUEST`)을 한 사용자는 같은 요청의 승인(`CLOSE_PERIOD_REOPEN`)을 할 수 없다. 서버는 `reopen-requests`의 요청자와 승인자를 비교해 같으면 `403`을 반환한다.
3. 요청과 승인의 주체가 다른 사람이어야 하므로, 농장주가 요청하면 다른 FARM_OWNER가 승인해야 한다. 농장주가 한 명뿐이면 재오픈은 요청 후 같은 사람이 승인할 수 없으므로 **재오픈이 막힌다.** 이 경우 시스템 관리자(SYS_ADMIN)가 개입하는 절차는 별도 결정으로 남긴다(확인 필요, 아래 참고).

### 결정 이유

- 시즌 마감은 작형 전체를 잠그는 중대한 작업이므로 실행 주체를 한 명으로 좁혀 책임을 분명히 한다.
- 재오픈은 마감된 기록을 다시 여는 통제 우회 수단이므로, 요청과 승인을 분리해야 같은 사람이 열고 닫는 일을 막는다.

### 확인 필요

- **농장주 한 명인 계정의 재오픈 경로**: 2번의 결과로 재오픈이 막힌다. 시스템 관리자의 승인을 허용할지, 재오픈을 금지할지 결정이 필요하다(C-Q).

### 영향

- **Permission**: 시즌 마감 실행 권한 보유자를 FARM_OWNER로 한정(역할 매트릭스 v1.8 반영 필요).
- **API**: `POST /close-periods/{id}/reopen`에서 요청자 = 승인자이면 `403`.
- **화면**: SCR-CLOSE-01 시즌 마감 실행은 FARM_OWNER만 활성. SCR-CLOSE-02 승인 목록에서 본인이 요청한 건은 승인 비활성 + 사유 표시.

### 검증 방법

- FARM_MANAGER가 시즌 마감을 실행하려 하면 `403`인지 확인.
- 같은 사용자가 요청한 재오픈을 승인하려 하면 `403`인지 확인.
- 다른 FARM_OWNER가 승인하면 재오픈이 되는지 확인.

## ADR-0103. AI 병해충 조언의 외부 전송 데이터 범위와 검토 통제 (묶음 G GG-07·GG-12)

- **상태**: Accepted
- **결정일**: 2026-10-07
- **결정자**: 프로젝트 의사결정권자(등록부 v0.6 GG-07·GG-12 응답, 2026-10-07: 권장안으로 진행)
- **관련 소스**: `docs/design/영농경영플랫폼_화면설계명세서_MVP-Extended_v1.8.docx`(SCR-PEST-M-01, SCR-PEST-02 — 반영 예정), `docs/design/영농경영플랫폼_API명세_MVP-Extended_v1.7.md`(`POST /pest-logs/{id}/ai-advice`, `PATCH /ai-responses/{id}/review`), 화면점검 등록부 GG-07·GG-12
- **관련 ADR/BMD**: BMD-0014(AI 조언은 참고용), ADR-0048(병해충 분류), ADR-0056(AI 조언 검토 권한, 원문·근거 저장), ADR-0054·AF-23 패턴(요청자 본인 승인 금지), BMD-0015(개인정보 처리 위탁), ADR-0081(민감 정보 로그 마스킹)
- **대체 ADR**: 없음. ADR-0056의 검토 권한 규칙을 보완한다.

### 결정

1. **외부 전송 허용 항목**: 작물 종류, 생육단계, 병해충 종류(PEST_TYPE 상세 코드), 발생정도(LOW/MEDIUM/HIGH), 발생 시기(월 단위), 피해면적 구간(구간 코드).
2. **외부 전송 금지 항목**:
   - 필지 식별자(필지코드, 필지명, 위치 좌표, 주소)와 작형 식별자(`crop_cycle_id`). 대신 요청마다 새로 만드는 임시 요청 번호를 쓴다.
   - 재무 데이터(판매가, 정산, 비용, 손익).
   - 사용자·계정 식별자와 이름, 연락처.
   - 자유 텍스트(조치내용)와 사진.
3. **전송 기록**: 실제로 보낸 요청 내용(전송 항목만)을 `ai_response_log.prompt_text`에 남긴다. 외부 응답을 저장할 때 원문과 근거를 함께 보관한다(ADR-0056).
4. **API 키**: 외부 서비스 키는 환경변수로만 주입한다. 로그와 화면에 나타나지 않게 마스킹한다(ADR-0081).
5. **검토 통제(GG-12)**: 조언을 요청한 사용자(`ai_response_log`의 요청자)는 같은 조언의 검토 상태를 바꿀 수 없다. 서버는 요청자와 검토자가 같으면 `403`을 반환한다.
6. **검토 확정 근거**: REVIEWED 전환에는 `source_ref`(기관명, 자료명, 확인일)가 필수다(API G11). 화면에서 세 필드를 모두 입력받는다.

### 결정 이유

- 농가의 위치와 재무 정보는 외부로 나가면 안 되는 민감 정보다. 병해충 판단에는 필요하지 않다.
- 요청 번호를 쓰면 외부 서비스가 필지를 식별할 수 없고, 내부에서만 다시 연결할 수 있다.
- 요청자와 검토자를 분리해야 AI 조언이 한 사람의 판단으로 확정되지 않는다(AF-23, ADR-0056과 일관).

### 고려한 선택지

1. **A(채택)**: 위 허용·금지 목록과 요청자 검토 금지.
2. B: 필지 식별자를 그대로 전송. 민감 정보 노출이라 기각.
3. C: 재무 데이터를 포함해 조언 정확도를 높임. 목적에 필요하지 않아 기각.

### 영향

- **API**: `POST /pest-logs/{id}/ai-advice`는 허용 항목만 전송. `PATCH /ai-responses/{id}/review`는 요청자 검사 추가(403).
- **화면**: SCR-PEST-M-01에 "AI 조언 요청 시 필지·재무 정보는 보내지 않습니다" 안내. SCR-PEST-02에서 본인이 요청한 조언은 검토 버튼 비활성 + 사유 표시.
- **Permission**: 신규 코드 없음.

### 검증 방법

- 외부 전송 payload에 필지코드, 좌표, 재무 금액이 없는지 확인.
- 요청자와 같은 사용자가 검토를 시도하면 `403`인지 확인.
- 요청 로그에 전송 항목만 남고 API 키가 없는지 확인.

## ADR-0104. 재해 기록의 진행 중 허용과 증빙사진 최대 5장 (묶음 G GG-15·GG-16)

- **상태**: Accepted
- **결정일**: 2026-10-07
- **결정자**: 프로젝트 의사결정권자(등록부 v0.6 GG-15·GG-16 응답, 2026-10-07: 진행 중 재해 허용, 증빙사진 최대 5장)
- **관련 소스**: `docs/design/영농경영플랫폼_화면설계명세서_MVP-Extended_v1.8.docx`(SCR-DISASTER-M-01, SCR-DISASTER-01 — 반영 예정), `docs/design/영농경영플랫폼_API명세_MVP-Extended_v1.7.md`(`POST /disaster-logs`), `database/ddl/001_create_tables.sql`(`disaster_log.evidence_photo_url`), 화면점검 등록부 GG-15·GG-16
- **관련 ADR**: ADR-0038(재해 유형), ADR-0055(손실 요인 분리), ADR-0056(재해 손실 입력 권한), ADR-0084(파일 저장 규칙, jpeg·png·heic, 10MB), ADR-0057(취소 표시)
- **대체 ADR**: 없음.

### 결정

1. **진행 중 재해 허용**: `end_date`를 선택 항목으로 바꾼다. 종료일이 비어 있으면 진행 중으로 본다. 종료일을 입력하면 시작일 이후여야 한다(422).
2. **진행 중 재해의 종료**: 종료일 입력은 정정(PATCH)으로 한다. 정정 사유는 필수다(ADR-0054 패턴).
3. **피해면적 필수**: 진행 중이어도 피해면적은 필수다(0 이상). 현장 추정값이어도 입력한다.
4. **증빙사진 최소 1장, 최대 5장**: 등록 시 1장 이상 필수, 최대 5장. 장당 jpeg·png·heic, 10MB 이하(ADR-0084).
5. **저장 구조**: 증빙사진을 별도 테이블(`disaster_evidence_photo`, 재해 기록 ID, 파일 경로, 등록 시각)에 저장한다. 기존 `disaster_log.evidence_photo_url`은 첫 번째 사진으로 옮긴 뒤 폐지한다(DDL 변경, 승인 후 dry-run 적용).
6. **손실 금액**: 진행 중이어도 손실추정액은 관리자가 PC에서 입력한다(ADR-0056). 종료 전 추정값이면 `is_estimate=true`로 표시한다.

### 결정 이유

- 재해는 진행 중에 기록해야 현장 대응이 가능하다. 종료일을 기다리면 기록이 늦어진다.
- 피해면적과 증빙을 필수로 두면 진행 중 기록도 최소한의 근거가 남는다.
- 현장 증빙은 여러 각도가 필요하므로 최대 5장으로 제한한다. 무제한이면 저장 용량과 검토 부담이 커진다.

### 고려한 선택지

1. **A(채택)**: 진행 중 허용, 피해면적·증빙 필수, 증빙 최대 5장.
2. B: 진행 중 금지(종료일 필수). 현장 기록이 늦어져 기각.
3. C: 증빙 1장 유지. 현장 증빙이 부족해 기각.

### 영향

- **API**: `POST /disaster-logs`의 `end_date` 선택, `damaged_area_m2` 필수, `evidence_photo` 1장 이상 최대 5장(다중 파일). `PATCH /disaster-logs/{id}`로 종료일 입력.
- **DDL**: `disaster_evidence_photo` 신설, `disaster_log.evidence_photo_url` 폐지 시점 확정(DDL 10 또는 별도 DDL, 승인 후). 현재는 DDL 변경 없이 설계만 확정.
- **화면**: SCR-DISASTER-M-01에 종료일 비움(진행 중) 안내, 증빙 5장 제한. SCR-DISASTER-01에 '진행 중' 필터와 종료일 입력 행 작업 추가.
- **손익**: 진행 중 재해의 손실 요인은 추정값으로만 표시(ADR-0055).

### 검증 방법

- 종료일 없이 등록되고 '진행 중'으로 표시되는지 확인.
- 종료일이 시작일보다 앞이면 `422`인지 확인.
- 증빙 6장째 업로드가 거부되는지 확인.
- 기존 1장 기록이 새 증빙 테이블로 옮겨졌는지 확인(DDL 적용 후).

## ADR-0105. 품질등급 변경 승인의 판매 단가 영향 (묶음 H HG-06)

- **상태**: Accepted
- **결정일**: 2026-10-07
- **결정자**: 프로젝트 의사결정권자(등록부 v0.7 HG-06 응답, 2026-10-07: 권장안으로 진행)
- **관련 소스**: `docs/design/영농경영플랫폼_화면설계명세서_MVP-Extended_v1.8.docx`(SCR-QUAL-02 — 반영 예정), `docs/design/영농경영플랫폼_API명세_MVP-Extended_v1.7.md`(`POST /quality-grade-changes/{id}/approve`), 화면점검 등록부 HG-06
- **관련 ADR**: ADR-0013(품질등급별 판매단가), ADR-0054(정정 시 재계산 범위), ADR-0055(판매 연계 규칙)
- **대체 ADR**: 없음.

### 결정

1. 품질등급 변경이 **승인되어도 이미 등록된 판매 건의 단가는 바뀌지 않는다.** 판매 건은 등록 당시 단가를 유지한다.
2. 등급 변경 승인 후의 **신규 판매**는 새 등급의 단가를 적용한다.
3. 등급 변경 이력(요청자, 승인자, 이전·새 등급)을 판매 상세에서 조회할 수 있게 한다.
4. 판매 건의 단가를 바꾸려면 판매 정정(ADR-0054)으로 처리하며, 사유와 정산 영향 확인을 거친다.

### 결정 이유

- 판매 단가는 이미 거래가 성립한 금액이다. 등급 승인이 소급되면 정산과 매출이 바뀌어 신뢰가 깨진다.
- 정정 경로를 따로 두면 단가 변경의 책임과 이력이 남는다.

### 영향

- **API**: 판매 건의 단가는 등급 변경 승인과 연결하지 않는다. 등급 변경 승인 응답에 "기존 판매 영향 없음" 안내 필드 추가(선택).
- **화면**: SCR-QUAL-02 승인 화면에 "기존 판매 단가는 바뀌지 않습니다" 안내.

### 검증 방법

- 판매 등록 후 등급을 바꿔 승인해도 기존 판매의 단가가 그대로인지 확인.
- 승인 후 새로 등록한 판매에 새 등급 단가가 적용되는지 확인.

## ADR-0106. 현장 증빙사진 기준 통일: 최대 5장 (ADR-0014 개정, 폐기 포함)

- **상태**: Accepted
- **결정일**: 2026-10-07
- **결정자**: 프로젝트 의사결정권자(등록부 v0.7 HG-12 응답, 2026-10-07: 최대 5장으로 통일)
- **관련 소스**: `docs/design/영농경영플랫폼_화면설계명세서_MVP-Extended_v1.8.docx`(SCR-STORE-M-01 — 반영 예정), `docs/design/영농경영플랫폼_API명세_MVP-Extended_v1.7.md`(`POST /storage-lots/{id}/disposals`), `database/ddl/001_create_tables.sql`(inventory_txn.evidence_photo_url), 화면점검 등록부 HG-12
- **관련 ADR**: ADR-0014(폐기 증빙, 1장 — 개정 대상), ADR-0104(재해 증빙 최대 5장), ADR-0084(파일 규칙)
- **대체 ADR**: 없음. ADR-0014의 "증빙 1장" 부분만 개정한다.

### 결정

1. 폐기 증빙사진은 **1장 이상 최대 5장**으로 한다. 재해 증빙(ADR-0104)과 같은 기준이다.
2. 현장 증빙 사진은 모두 같은 저장 방식을 쓴다. 별도 테이블(`evidence_photo`, 기록 종류와 기록 ID를 가짐)에 저장한다. 파일 규칙은 ADR-0084를 따른다(jpeg, png, heic, 장당 10MB 이하).
3. 기존 `inventory_txn.evidence_photo_url` 값은 첫 번째 사진으로 옮긴 뒤 폐지한다(DDL 변경, 승인 후 dry-run 적용).

### 결정 이유

- 폐기와 재해는 모두 현장 증빙이 분쟁과 검토의 근거가 된다. 기준이 다르면 현장 작업자가 혼란스럽다.
- 같은 저장 구조를 쓰면 증빙 조회와 감사 로직을 하나로 만들 수 있다.

### 영향

- **API**: `POST /storage-lots/{id}/disposals`의 `evidence_photo`를 다중 파일(1~5장)로 변경.
- **DDL**: `evidence_photo` 테이블 신설 통합 적용(ADR-0104의 `disaster_evidence_photo`와 함께 검토). 기존 URL 열은 이전 후 폐지.
- **화면**: SCR-STORE-M-01 사진 최대 5장 안내.

### 검증 방법

- 폐기 등록 시 증빙 0장이면 저장이 막히는지 확인.
- 6장째 업로드가 거부되는지 확인.
- 기존 1장 폐기 기록이 새 테이블로 옮겨졌는지 확인(DDL 적용 후).

## ADR-0107. 작물 단위 시장위험의 내부원가 계산 (묶음 H HG-15)

- **상태**: Accepted
- **결정일**: 2026-10-07
- **결정자**: 프로젝트 의사결정권자(등록부 v0.7 HG-15 응답, 2026-10-07: 작형 원가 평균으로 진행)
- **관련 소스**: `docs/design/영농경영플랫폼_화면설계명세서_MVP-Extended_v1.8.docx`(SCR-RISK-01 — 반영 예정), `docs/design/영농경영플랫폼_API명세_MVP-Extended_v1.7.md`(`GET /crop-cycles/{id}/unit-cost`), 화면점검 등록부 HG-15
- **관련 ADR**: ADR-0098(현금·경영원가 기준), ADR-0101(손익분기 계산), ADR-0055(상품 수량 기준), ADR-0012(배분)
- **대체 ADR**: 없음.

### 결정

1. **작형 단위 위험**: 내부원가는 해당 작형의 kg당 원가다. 총비용 ÷ 상품 수량(`Σmarketable_qty`)으로 계산한다(현행 API와 같다).
2. **작물 단위 위험**(작형을 비운 경우): 내부원가는 같은 작물의 **작형 원가의 가중평균**이다. 계산식은 `Σ(작형별 총비용) ÷ Σ(작형별 상품 수량)`이다. 단순 평균은 쓰지 않는다. 작형 규모가 다르면 평균이 왜곡되기 때문이다.
3. 계산 대상 작형은 **상품 수량이 있는 작형**으로 한다. 상품 수량이 없는 작형은 제외하고, 제외한 작형 수를 화면에 표시한다.
4. 계산 기준은 조회 시점의 현금 기준 또는 경영원가 기준 중 사용자가 고른 것을 따른다(ADR-0098). 기본은 경영원가 기준이다.

### 결정 이유

- 작물 단위 위험은 여러 작형을 함께 보는 판단이므로 생산량 가중 원가가 시장가와 비교할 때 실제 원가에 가깝다.
- 상품 수량이 없는 작형을 넣으면 분모가 0이 되거나 원가가 왜곡된다.

### 영향

- **API**: `GET /crop-cycles/{id}/unit-cost`에 작형 단위 값을 제공하고, 작물 단위는 `GET /crops/{id}/unit-cost`(또는 작물 단위 쿼리) 추가. 제외 작형 수 포함.
- **화면**: SCR-RISK-01에서 작물 단위 위험을 고르면 "작형 가중평균 원가, 제외 작형 N개" 표시.

### 검증 방법

- 두 작형(상품 수량 100kg, 200kg, 총비용 각각 10만, 30만 원)의 작물 원가가 `(10+30)만 ÷ 300kg = 1,333원/kg`인지 확인(단순 평균 2,000원/kg이 아님).
- 상품 수량이 0인 작형이 제외되고 제외 수가 표시되는지 확인.

## ADR-0108. 필지 배정 구조 (field_assignment 신설) (확인 항목 C-M)

- **상태**: Accepted
- **결정일**: 2026-10-07
- **결정자**: 프로젝트 의사결정권자(2026-10-07: C-M 권장안 승인)
- **관련 소스**: `docs/prd/영농경영플랫폼_요구사항정의서_v1.21.docx`(FR-PLAN-02, FR-AUTH-18), `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.16.docx`(SCR-PLAN-02), 화면점검 등록부 CG-07, C-M
- **관련 ADR**: ADR-0041(Data Scope, ASSIGNED_FIELDS), ADR-0096(담당자 후보 제한), ADR-0031(Permission 모델), ADR-0030(영농경영계정 N:M 소속)
- **대체 ADR**: 없음.

### 결정

1. 사용자와 필지의 배정 정보를 `field_assignment` 테이블로 저장한다. 열은 배정 행 ID, 사용자 ID(`user_id` 참조), 필지 ID, 영농경영계정 ID, 배정 시작일, 배정 종료일(NULL이면 현재 배정), 배정자, 배정 사유다.
2. 배정은 **FARM_OWNER 또는 FARM_MANAGER**만 지정하고 종료할 수 있다. 배정 대상 사용자는 같은 계정의 활성 구성원이어야 한다.
3. 배정 변경은 기존 행을 종료일로 닫고 새 행을 추가한다. 행을 삭제하지 않는다(ADR-0019).
4. 담당자 후보(ADR-0096)와 ASSIGNED_FIELDS 범위는 **현재 배정 행**(종료일 NULL 또는 오늘 이후)을 기준으로 판단한다.
5. 필지가 여러 사용자에게 배정될 수 있고, 한 사용자가 여러 필지에 배정될 수 있다. 같은 사용자와 필지의 현재 배정은 한 행만 허용한다.

### 결정 이유

- 담당자 후보 규칙과 현장 권한 범위가 같은 배정 정보를 써야 판단이 일관된다.
- 종료일 방식은 과거 배정 기록을 남겨 작업일지의 작성자와 당시 배정을 대조할 수 있게 한다.

### 영향

- **DDL 11**: `field_assignment` 신설(사용자, 필지, 계정, 시작·종료일, 배정자, 사유, 현재 배정 중복 방지 제약).
- **API**: `GET/POST /fields/{id}/assignments`, `POST /field-assignments/{id}/end`(추가).
- **화면**: SCR-FIELD-01에 배정 관리 탭 또는 행 작업 추가(담당자 선택 목록은 현재 배정자만).
- **Permission**: 배정 지정·종료는 FARM_OWNER·FARM_MANAGER(기존 코드 FIELD_UPDATE로 판단, 신규 코드는 Permission 매핑표 v1.10에서 확정).

### 검증 방법

- 배정되지 않은 사용자가 담당자 후보에 나오지 않는지 확인.
- 배정을 종료하면 과거 작업일지의 작성자 기록이 그대로 남는지 확인.
- 같은 사용자·필지의 현재 배정 중복 입력이 거부되는지 확인.

## ADR-0109. 농장주 단독 계정의 재오픈 승인 경로 (ADR-0102 보완) (확인 항목 C-Q)

- **상태**: Accepted
- **결정일**: 2026-10-07
- **결정자**: 프로젝트 의사결정권자(2026-10-07: C-Q 권장안 승인)
- **관련 소스**: `docs/prd/영농경영플랫폼_요구사항정의서_v1.21.docx`(FR-AUTH-22), `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.16.docx`(SCR-CLOSE-02), 화면점검 등록부 AF-23, C-Q
- **관련 ADR**: ADR-0102(요청자 본인 승인 금지), ADR-0080(재오픈 요청 권한), ADR-0043(마감 기간)
- **대체 ADR**: 없음. ADR-0102의 결정 3 "재오픈이 막힌다"를 해소한다.

### 결정

1. 농장주(FARM_OWNER)가 재오픈을 **요청**한 경우, 같은 농장주는 승인할 수 없다(ADR-0102 유지).
2. 농장주가 한 명뿐인 계정에서는 **시스템 관리자(SYS_ADMIN)가 재오픈을 승인**할 수 있다.
3. 시스템 관리자의 승인은 사유를 필수로 하고, 요청자와 승인자가 다른 사람이어야 하며, `audit_log`와 `access_log`에 남긴다.
4. 시스템 관리자의 승인 권한은 재오픈 승인 한 가지로 한정한다. 마감 실행, 정산, 판매 확정에는 권한을 주지 않는다.

### 결정 이유

- 농장주 한 명 계정에서 재오픈을 완전히 막으면 마감 후 오류 정정이 불가능하다.
- 시스템 관리자 승인은 요청자와 분리되어 통제를 유지하고, 권한 범위를 재오픈으로 좁혀 위험을 제한한다.

### 영향

- **Permission**: 시스템 관리자(SYS_ADMIN)에게 `CLOSE_PERIOD_REOPEN`을 재오픈 승인 한정으로 부여(역할 매트릭스 v1.9 반영).
- **API**: `POST /close-periods/{id}/reopen`에서 요청자 ≠ 승인자 검사 유지. 승인자가 SYS_ADMIN이면 사유 필수.
- **화면**: SCR-CLOSE-02 승인 목록에 "농장주 단독 계정: 시스템 관리자 승인 필요" 안내.

### 검증 방법

- 농장주가 요청한 재오픈을 같은 농장주가 승인하면 `403`인지 확인.
- 농장주 한 명 계정에서 시스템 관리자가 승인하면 재오픈되고 감사 기록이 남는지 확인.
- 시스템 관리자가 마감 실행을 시도하면 `403`인지 확인.

## ADR-0110. cost_log 인식 기준 열(recognition_basis) (ADR-0097·0098 보완) (확인 항목 C-O)

- **상태**: Accepted
- **결정일**: 2026-10-07
- **결정자**: 프로젝트 의사결정권자(2026-10-07: C-O 권장안 승인)
- **관련 소스**: `docs/prd/영농경영플랫폼_요구사항정의서_v1.21.docx`(FR-COST-01, FR-MATERIAL-03), `database/ddl/001_create_tables.sql`(cost_log), 화면점검 등록부 DG-05, DG-14, C-O
- **관련 ADR**: ADR-0097(구매·사용 인식 시점), ADR-0098(포함 항목표), ADR-0101(손익분기 기준)
- **대체 ADR**: 없음.

### 결정

1. `cost_log`에 `recognition_basis` 열(`CASH` 또는 `MANAGEMENT`, NOT NULL)을 추가한다.
2. 자재 구매 비용(ADR-0097)은 `CASH`로 기록하고 구매일을 인식일로 쓴다. 자재 사용 비용은 `MANAGEMENT`로 기록하고 사용일을 인식일로 쓴다.
3. 현금 기준에서만 나오는 항목(예: 구매 지출)과 경영원가 기준에서만 나오는 항목(예: 자가 노동, 감가상각)은 해당 기준으로만 기록한다. 두 기준 모두 포함되는 항목(예: 고용 인건비, 임차료)은 기준별로 한 행씩 기록하지 않고, 기준 판단은 포함 항목표(ADR-0098)로 한다.
4. 기존 `cost_log` 행은 `MANAGEMENT`로 채운다(구매 비용이 아직 없으므로 기존 의미와 같다).
5. 열 추가는 DDL 11에서 하며, 기존 행을 바꾸지 않는다.

### 결정 이유

- 같은 자재가 구매와 사용에서 다른 시점에 비용이 되므로, 행 단위로 기준을 알아야 집계가 맞는다.
- 기본값을 MANAGEMENT로 두면 기존 집계 결과가 바뀌지 않는다.

### 영향

- **DDL 11**: `cost_log.recognition_basis` 추가, CHECK 제약, 기존 행 백필.
- **API**: 비용 집계(`GET /cost-logs`, 집계 3종)가 기준 필터를 받는다.
- **화면**: SCR-COST-01 기준 탭이 `recognition_basis`로 집계한다.

### 검증 방법

- 자재 100 구매, 20 사용 시 현금 기준은 구매일에 100, 경영원가 기준은 사용일에 20인지 확인.
- 기존 행 전체가 MANAGEMENT로 채워졌는지 확인.

## ADR-0098 확인 항목 C-P 종결 기록

- C-P(자가 소유 토지의 기회비용 포함 여부)는 **MVP에서 제외**하기로 승인되었다(2026-10-07). 포함은 별도 ADR로만 바꾼다. 이 기록은 ADR-0098의 "확인 필요" 항목을 종결한다.

## ADR-0111. UI 컴포넌트·패턴 표준 채택(3층 구조: Pattern→Component→Field Binding)

- **상태**: Accepted (2026-11-02 사용자 일괄 승인)
- **결정일**: 2026-10-10 (초안, 승인 대기)
- **결정자**: 프로젝트 의사결정권자 승인 대기
- **관련 소스**:
  - `docs/baseline/설계단계_영농경영플랫폼_UIUX_API_화면설계_와이어프레임_검토결과.docx`(§1~28, 검토결과 원본)
  - `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.17.docx`(§0.12 화면 설계 표준 항목), `_Extended_v1.9.docx`(§0.12 동일)
  - `docs/design/영농경영플랫폼_화면점검_등록부_v0.9.docx`(Check 6 전수감사: "텍스트 노트만, 실제 필드 미반영" 약 110건 — 이 ADR이 막으려는 문제의 실측 사례)
- **관련 ADR**: ADR-0009(Vue3+TS+Vite, 라이브러리는 미선정), ADR-0057(행 CRUD), ADR-0059(명칭 유지), ADR-0061(Action 표준), ADR-0062(맥락 헤더), ADR-0075(Extended 비활성 표시), ADR-0078(생육단계 조건부 필수)
- **대체 ADR**: 없음(기존 6개 ADR과 대조 결과 충돌 없음 — 하단 대조표)

### 문맥

화면설계명세서는 업무 데이터(필드 의미·필수여부·API 필드·검증규칙)는 §0.12/화면별 표로 상당히 구체적으로 정의하지만, "그 필드를 어떤 UI 컴포넌트로 보여줄 것인가"를 연결하는 레이어가 없다. 같은 "선택형"이라도 화면마다 Select/BottomSheet/Radio 중 무엇을 쓸지 근거가 없어 화면설계자·와이어프레임·Vue 개발자·QA 사이에 해석이 갈린다(검토결과 §1~3). 이번 설계 전수감사(2026-10-10)에서도 등록부 승인 항목의 약 110건이 "실제 필드 추가" 없이 `actionNotes` 문구로만 반영된 사실이 확인됐는데, 이는 "무엇을 적을지"와 "어떻게 보여줄지"가 같은 표에 섞여 있어 후자가 번번이 생략되는 구조적 문제의 증거다.

### 결정

1. **3층 구조 채택**: Pattern(상호작용 패턴) → Component(카탈로그 ID) → Field Binding(화면의 구체적 필드가 그 컴포넌트에 결합)의 3층을 새로 둔다. 기존 Screen Spec(§0.12, 업무 레이어)은 그대로 유지하고, Component Spec을 독립된 새 레이어로 추가한다.
2. **카탈로그는 기본값을 갖고, 화면 명세는 예외만 적는다**: Component Catalog가 필드 유형·업무 의미별 기본 컴포넌트를 미리 정해 둔다. 화면의 Component Spec 표에는 카탈로그 기본값과 다른 경우만 기재한다 — 56개 화면 전체에 15열 표를 전부 채우는 비용을 피한다.
3. **User Decision 기준 세분화**: Boolean/선택형은 Data Type이 아니라 업무상 의미로 컴포넌트를 정한다(2택 상태 표시→SegmentedControl, On/Off 설정→Switch, 동의→Checkbox — 검토결과 §7 예시 그대로). 선택형은 후보 수·증가 가능성으로(고정 소수→Select/Radio, 증가 가능→SearchableSelect, 모바일 핵심 선택→BottomSheetSelector), 숫자는 Variant로(NumberInput/UnitNumberInput/CurrencyInput/PercentInput/AreaInput), 날짜는 용도로(DatePicker/DateRangePicker/MonthPicker/SeasonYearPicker) 나눈다(검토결과 §8~10).
4. **Option Source는 필터와 분리된 별개 속성**: 선택형 필드마다 `option_source`(STATIC/CODE_MASTER/API_RESOURCE/CONTEXT_DERIVED) 하나를 반드시 적는다. 목록 화면의 "필터" 정의(§0.12의 기존 항목)와는 다른 속성이며, 필터의 존재·기본값은 여전히 Screen Spec이 정한다.
5. **Component 상태 표준**: DEFAULT/FOCUSED/FILLED/ERROR/DISABLED/READONLY/HIDDEN/LOADING/EMPTY/LOCKED/**CONDITIONAL**(신규, ADR-0078의 생육단계별 조건부 필수를 1호 사례로 흡수) 11종을 표준 상태 어휘로 채택한다. 화면 단위 상태 매트릭스(§0.12 항목7)와는 레이어가 다르며, 화면 상태 1개가 보통 여러 컴포넌트 상태로 내려간다.
6. **필드 권한은 역할권한매트릭스에서만 도출**: Component Spec에 역할별 visibility/editable 값을 다시 적지 않는다(검토결과 §19의 하드코딩 예시는 기각). `permission_code`만 적고, 실제 노출·수정 가능 여부는 역할권한매트릭스 v1.9를 유일한 근거로 계산한다. 권한을 두 곳에 중복 기록하면 이번 감사에서 확인한 역할매트릭스↔화면설계 불일치(FIELD_WORKER 6화면 미반영)와 같은 문제가 Component Spec에도 그대로 재현된다.
7. **검증 메시지는 API 오류코드로 연동**: Validation Message Dictionary는 `(HTTP상태, 필드명, 오류코드) → 사용자 문구`로 관리하고, API 명세의 기존 오류 표기를 조인 키로 쓴다. 새 오류코드 체계는 만들지 않는다.
8. **원천 파일은 구조화 Markdown(.md), docx 아님**: Component Catalog·화면-컴포넌트 매핑·상태 사전·검증 메시지 사전은 `docs/design/ui/`(검토결과가 제안한 `docs/ui/`가 아니라 2026-09-30 결정에 따라 기존 `docs/design/` 산하) 아래 `.md` 파일로 만든다 — API 명세(.md)와 같은 컨벤션이며, `design_check.py`가 정규식으로 직접 파싱할 수 있어 점검기 유지비용이 .docx보다 낮다. 패턴의 설명·근거는 이 ADR 본문에만 남기고 별도 문서로 중복하지 않는다.

### 결정 이유

- 업무 레이어(무엇을 입력·처리)와 표현 레이어(어떻게 보여줄지)를 분리해야 각자 독립적으로 갱신·검증할 수 있다 — 지금처럼 한 표에 섞여 있으면 후자가 누락돼도 점검기가 잡지 못한다(이번 전수감사가 실측).
- 권한·검증 메시지를 기존 단일 소스(역할매트릭스, API 오류코드)에서 도출하게 하면 새 중복 소스가 생기지 않는다(CLAUDE.md "결정은 ADR/BMD에만" 원칙의 표현 레이어 적용).
- 구조화 파일(.md)을 쓰면 향후 "화면이 참조하는 Component ID가 카탈로그에 있는가" 같은 자동 점검을 design_check.py에 바로 추가할 수 있다.

### 고려한 선택지

1. **A(채택)**: 위 8개 결정 그대로.
2. B: 검토결과 문서 그대로 채택(§19 필드별 visibility/editable 하드코딩, `docs/ui/` 폴더, .docx 사용). 기각 — 권한 이중관리 위험, 폴더 컨벤션(2026-09-30 결정) 불일치, 점검기 유지비용 증가.
3. C: 표준화 없이 Vue 개발 시점에 화면별 즉석 결정. 기각 — 검토결과 §2가 예측한 해석 차이가 이번 전수감사의 Check 6(약 110건 미반영)로 이미 재현됨.

### 영향

- 신규 파일(승인 후 별도 작업, 이 ADR은 구조만 정의): `docs/design/ui/component_catalog.md`, `screen_component_mapping.md`, `component_states.md`, `validation_messages.md`
- 화면설계명세서(Core/Extended) §0.12에 "12. UI Component 정의" 항목 추가(예외만 기재, 결정 2)
- 와이어프레임 `fields[].type`을 자유 텍스트에서 Catalog ID로 점진 전환(별도 배치)
- `design_check.py`에 신규 점검(화면↔카탈로그 참조 무결성) 추가 여지

### 기존 ADR 대조표

| 기존 ADR | 다루는 레이어 | 이 ADR과의 관계 | 충돌 여부 |
|---|---|---|---|
| ADR-0057 | 행 단위 CRUD(취소≠삭제, 사유 필수) | CMP-ACT-004/CMP-FDB-001이 ADR-0057의 규칙을 구현 수단으로 사용 | 충돌 없음(수단) |
| ADR-0059 | 리소스·상태·권한 명칭 유지, 별칭은 표시용 | 컴포넌트 라벨은 항상 ADR-0059/0061의 기존 명칭표를 그대로 사용, 새 라벨 생성 안 함 | 충돌 없음 |
| ADR-0061 | 버튼·행 Action 표준(생성/주/보조/더보기/D) | "어떤 Action이 있는가"는 ADR-0061 그대로, "어떤 UI로 렌더링하는가"만 이 ADR이 정함(레이어 분리) | 충돌 없음 |
| ADR-0062 | 맥락 헤더 A/B/C/D 그룹 | CMP-DISP-003(ContextHeader)이 ADR-0062 규칙을 그대로 렌더링 | 충돌 없음 |
| ADR-0075 | Extended 기능 비활성 표시 | 결정5 DISABLED 상태의 한 사례로 흡수(신규 상태 안 만듦) | 충돌 없음 |
| ADR-0078 | 생육단계별 조건부 필수 필드 | 결정5 신규 CONDITIONAL 상태의 1호 적용 사례로 명시 | 충돌 없음 |

### 관련 소스 갱신

- [ ] 화면설계명세서 Core/Extended §0.12 항목 추가(승인 후, 별도 배치)
- [ ] `docs/design/ui/*.md` 신규 작성(승인 후, 별도 배치)
- [ ] `design_check.py` 신규 점검 추가(승인 후, 별도 배치)
- [x] 이 ADR 자체는 docs/DECISIONS.md에 추가하는 것으로 충분(승인 시)

### 검증 방법

- SCR-GROW-M-01 1개 화면을 파일럿으로 8개 결정이 실제로 작동하는지 확인(별도 작업).
- 카탈로그 작성 후 `design_check.py`에 화면↔카탈로그 참조 무결성 점검을 추가해 0건인지 확인.

## ADR-0112. 코드 대분류(category_group) 생성 UI 지원 — SCR-MASTER-01 '대분류 추가' 액션 신설

- **상태**: Accepted (2026-11-02 사용자 일괄 승인)
- **결정일**: 2026-10-14
- **결정자**: 프로젝트 의사결정권자 승인 대기 (2026-10-14: 제시된 3안 중 "SCR-MASTER-01에 '대분류 추가' 액션 신설" 선택)
- **관련 소스**: `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.18.docx`(SCR-MASTER-01 §0.12/필드표/Action표), Artifact `project/SCR-MASTER-01.dc.html`, `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.17.md`(L231~232, 234~236), 역할권한매트릭스 v1.9(`docs/design/tools/out/matrix_v18.json`)
- **관련 ADR**: ADR-0047(기준정보 CRUD 범위), ADR-0057·ADR-0061(행 CRUD/Action 표준), ADR-0111(UI 컴포넌트·패턴 표준, Proposed — 신설 패널도 그 카탈로그를 따른다)
- **대체 ADR**: 없음.

### 문맥

화면설계명세서 Core v1.18 SCR-MASTER-01(기준정보 코드 관리)을 점검한 결과, "코드 대분류(category_group)"는 모든 화면에서 기존 값을 고르는 SELECT 필드로만 쓰이고, 신규 대분류를 만드는 화면 동작이 없다(필드표 1행 `CMP-SEL-004/Cascade [CODE_MASTER]`, Action표의 유일한 생성 행은 `POST /code-details`, 와이어프레임 `project/SCR-MASTER-01.dc.html`의 `fields`/`buttons`도 전부 상세코드(code_detail) 기준). 반면 API 명세 Core v1.17 L231~232는 `GET/POST /code-categories`를 이미 정의하고 있고(권한 `CODE_MASTER_MANAGE`), §3 API↔화면 대응 점검표는 이 두 엔드포인트를 SCR-MASTER-01에 배정해 두어, API 설계와 화면 설계가 어긋나 있었다. 역할권한매트릭스 v1.9 확인 결과 `CODE_MASTER_MANAGE`는 FARM_OWNER·SYS_ADMIN만 보유하며(FARM_MANAGER는 `CODE_MASTER_VIEW`만 보유), SCR-MASTER-01 §0.12 항목2의 "주 역할: FARM_OWNER, FARM_MANAGER" 표기는 이 매트릭스와도 어긋나 있었다.

### 결정

1. SCR-MASTER-01에 "대분류 추가" 액션을 신설한다. 기존 "추가"(상세코드 생성)와 구분하기 위해 기존 버튼은 "상세코드 추가"로, 신규 버튼은 "대분류 추가"로 각각 라벨을 명시한다(둘 다 목록 상단, ADR-0061의 Primary Action 자리를 공유하는 한 쌍으로 취급한다).
2. "대분류 추가" 전용 입력 패널을 둔다: `category_group`(대분류 코드, 문자열, 생성 후 불변), `category_name`(대분류 명칭, 문자열). 상세코드 패널과는 별개 필드 집합이다.
3. 권한은 신규 코드를 만들지 않고 기존 `CODE_MASTER_MANAGE`를 재사용한다 — 대분류 생성도 상세코드 생성과 같은 민감도(FARM_OWNER·SYS_ADMIN)로 취급한다.
4. API는 기존 Core API v1.17 `GET/POST /code-categories`(L231~232)를 그대로 쓴다. API 명세·§3 매핑표·Permission 매핑표는 변경하지 않는다(이미 올바르게 기재되어 있었다 — 누락은 화면 쪽에만 있었다).
5. SCR-MASTER-01의 "주 역할·보조 역할"(§0.12 항목2) 표기를 `CODE_MASTER_MANAGE` 보유 역할과 맞춰 "FARM_OWNER, SYS_ADMIN"으로 정정한다. 기존 "FARM_MANAGER"는 매트릭스상 근거가 없어 제외한다.

### 결정 이유

- API·권한 체계는 이미 존재하므로 화면에만 노출하면 되고, 새 엔드포인트·새 권한 코드를 만들 필요가 없다 — 변경 범위를 최소화한다.
- 대분류는 상세코드보다 상위 개념이라 같은 패널에 섞으면 "어느 그룹에 속하는 상세코드를 만드는지"와 "새 그룹 자체를 만드는지"가 혼동된다 — 패널을 분리해 둔다.
- §0.12 항목2의 FARM_MANAGER 표기는 매트릭스와 어긋난 기존 오류였고, 같은 화면을 손대는 김에 함께 정정하지 않으면 "대분류 추가는 FO·SA만, 상세코드 추가는 FO·FM"이라는 모순된 문서가 그대로 남는다.

### 고려한 선택지

1. **A(채택)**: 위 결정대로 SCR-MASTER-01에 전용 액션·패널 신설.
2. B: 대분류를 DB 시드 전용으로 확정하고 §1/§3/헤더의 `/code-categories` 기재를 삭제. 기각 — API·권한이 이미 설계돼 있어 되돌리는 비용이 더 크고, 운영 중 신규 작물/비용 대분류가 생길 가능성을 막는다.
3. C: 대분류 관리를 별도 화면(SYS_ADMIN 전용)으로 분리. 기각 — 화면을 하나 더 만드는 비용 대비, 같은 화면 안에서 권한으로 노출을 가르는 ADR-0031 효과적 권한 모델로 충분히 구현 가능.

### 영향

- 화면설계명세서: Core v1.19로 개정 — SCR-MASTER-01 §0.12(Primary/Secondary Action, 역할 표기, API 매핑, UI 컴포넌트 정의), 필드표(대분류 2행 추가), Action표(대분류 생성 행 추가)
- 와이어프레임: `project/SCR-MASTER-01.dc.html`의 `buttons`/`fields`/`actionNotes` 갱신(이 ADR 승인 후 별도 작업으로 진행)
- API 명세·§3 매핑표·Permission 매핑표: 변경 없음
- 역할권한매트릭스 v1.9: 변경 없음(기존 `CODE_MASTER_MANAGE` 배정을 그대로 따른다 — 화면 쪽 오기재만 정정)

### 검증 방법

- Core v1.19에서 SCR-MASTER-01 §0.12 항목2가 "FARM_OWNER, SYS_ADMIN"으로 바뀌고 역할권한매트릭스 `CODE_MASTER_MANAGE` 배정과 일치하는지 `role_check.py`로 확인.
- `design_check.py` 재실행 결과 기존 통과 항목(C6/C9 등)이 유지되는지 확인.

## ADR-0113. SCR-MASTER-01 레이아웃 전환 — 대분류/상세코드 마스터-디테일 2단 구성

- **상태**: Partially Superseded by ADR-0114 (결정1 "좌/우 2단 구성"·결정6 "전용 템플릿 `_TemplateMasterDetail_v1`"만 대체됨. 결정2~5—권한 재사용, API, 대분류 사용 중지 범위 제외, 신뢰등급 범위 미처리—는 그대로 유효)
- **결정일**: 2026-10-14
- **결정자**: 프로젝트 의사결정권자 승인 대기 (2026-10-14: UI/UX 재점검 보고 중 제시된 A/B 2안 중 "A안: 마스터-디테일 2단 레이아웃" 선택)
- **관련 소스**: `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.19.docx`(SCR-MASTER-01), Artifact `project/SCR-MASTER-01.dc.html`(Version 58), `project/_TemplatePC_v2.dc.html`
- **관련 ADR**: ADR-0111(UI 컴포넌트·패턴 표준, 결정2의 "카탈로그 기본값과 다른 경우 화면별 예외 기재" 조항으로 이 변경을 수용), ADR-0112(대분류 추가 액션·권한·API는 그대로 유지, 이 ADR은 그 액션의 배치·필드 구성만 바꾼다), ADR-0061(행 Action 표준은 좌·우 목록 모두에 동일 적용)
- **대체 ADR**: 없음. ADR-0112를 대체하지 않고 보완한다(ADR-0112의 결정 1~2는 이 ADR의 결정 2~3으로 구체화되어 대체되고, 결정 3~4는 그대로 유지).

### 문맥

ADR-0112 반영 직후 UI/UX 관점에서 SCR-MASTER-01을 재점검한 결과 다음 문제가 확인됐다: ① "코드 대분류"(상세코드가 속할 그룹을 고르는 기존 선택 필드)와 "대분류 코드"(신규 대분류 자체를 만드는 ADR-0112 신설 필드)가 어순만 다른 유사 라벨이라 사용자가 구별하기 어렵다. ② 두 생성 목적(대분류 생성/상세코드 생성)이 버튼만 다를 뿐 같은 `fields[]` 패널 하나를 공유해, 어느 버튼을 눌러도 무관한 필드가 함께 노출된다. ③ 이 화면이 실제로 관리하는 대분류가 CROP_CATEGORY·COST_CATEGORY·UNIT_TYPE·WORK_AREA·GROWTH_STAGE·EQUIPMENT_TYPE 등 최소 6종인데 목록에 이 계층이 전혀 드러나지 않는다(`filters: []`로 그룹별 좁혀보기도 없음). ④ 상세코드 추가마다 소속 대분류를 매번 다시 선택해야 한다.

### 결정

1. SCR-MASTER-01을 좌(대분류 목록)·우(선택된 대분류의 상세코드 목록) **2단 구성**으로 바꾼다. LIST_PANEL 패턴의 화면별 예외로 취급하며(ADR-0111 결정2), 다른 55개 화면·공용 템플릿에는 영향을 주지 않는다.
2. 좌측: 대분류 목록(대분류 코드·명칭 2열) + 상단 "대분류 추가"(전용 입력 영역: 대분류 코드·명칭 2필드만) + 행 "수정"(명칭만, 코드는 불변). **대분류 자체의 사용 중지·비활성화는 이번 결정 범위에 넣지 않는다** — 상세코드 레벨 사용 중지만 기존대로 유지하고, 대분류 비활성화 정책이 필요해지면 별도 ADR로 다룬다.
3. 우측: 좌측에서 선택된 대분류에 속한 상세코드 목록(코드·명칭·상태 3열) + 상단 "상세코드 추가"(전용 입력 영역: 상세코드·상세코드명 2필드만). **"코드 대분류" 선택 필드는 사용자 입력에서 제거**하고, 좌측에서 선택된 대분류를 화면 헤더에 읽기전용으로 표시한 뒤 API 호출 시 자동으로 포함한다(`option_source: CONTEXT_DERIVED`, ADR-0111 결정4). 이것으로 문맥의 ①·④가 함께 해소된다.
4. API는 기존 `GET/POST /code-categories`, `GET/POST/PATCH /code-details`(Core API v1.17)를 그대로 쓴다 — payload 구성 방식만 바뀐다(`category_group`을 화면이 자동 채움). **API 명세 변경 없음.**
5. `신뢰등급`·`검토상태` 필드는 이번 결정 범위에서 다루지 않는다(B-03 조건부 표시 과제는 별도로 남긴다).
6. 와이어프레임은 공용 템플릿(`_TemplatePC_v2`)을 고치지 않고, SCR-MASTER-01 전용의 신규 템플릿(`_TemplateMasterDetail_v1.dc.html`)을 만들어 이 화면만 그 템플릿을 사용하게 한다. 새 템플릿은 `_TemplatePC_v2`의 기존 컴포넌트 렌더링 로직(CMP-* 종류별 표시, 비활성 사유 캡션 등)을 그대로 재사용하고, 레이아웃만 좌·우 2열로 복제한다.

### 결정 이유

- 라벨 충돌과 필드 혼재는 "같은 패널에 두 목적을 넣은" 구조 자체의 결과이므로, 패널을 분리하지 않고는 근본적으로 해결되지 않는다.
- 이 화면이 관리하는 대분류가 이미 6종 이상이라 평면 목록으로는 탐색성이 떨어지고, 앞으로 대분류가 늘어날수록 같은 문제가 재발한다.
- 이 레이아웃은 SCR-MASTER-01 고유의 문제(여러 대분류를 한 화면에서 관리)에서 나온 예외이지, 다른 화면에 일반화할 패턴이 아니므로 공용 템플릿을 바꾸는 대신 전용 템플릿 1개를 새로 두는 쪽이 변경 범위를 격리한다.

### 고려한 선택지

1. **A(채택)**: 위 결정대로 좌/우 2단 구성 + 전용 템플릿.
2. B: 레이아웃은 그대로 두고 버튼별로 필드만 분기 표시 + 라벨 재작명("새 대분류 코드" 등). 기각(보고 시점에 검토했으나 채택 안 됨) — 계층 미노출(③)과 매번 재선택(④) 문제가 남는다.
3. C: 공용 템플릿(`_TemplatePC_v2`) 자체에 "2목록" 스키마를 추가해 모든 화면이 쓸 수 있게 일반화. 기각 — 이런 구조가 필요한 화면이 SCR-MASTER-01 1개뿐이라, 공용 템플릿에 쓰이지 않을 분기를 추가하면 다른 55개 화면의 유지비용만 올라간다.

### 영향

- 화면설계명세서: Core v1.20으로 개정 — SCR-MASTER-01 §0.12(반응형 규칙 항목11에 2단 구성 명시), 필드표를 대분류용/상세코드용 2개 표로 분리, Action표 재구성(좌/우 각각의 생성·수정 행), 필드표에서 "코드 대분류" 선택 필드 제거(컨텍스트 자동 전달로 대체)
- 와이어프레임: 신규 템플릿 `project/_TemplateMasterDetail_v1.dc.html` 추가, `project/SCR-MASTER-01.dc.html`을 그 템플릿으로 재작성. 다른 화면·공용 템플릿(`_TemplatePC_v2`/`_TemplateMobile_v2`)은 변경 없음
- API 명세: Core v1.18로 개정 — `PATCH /code-categories/{id}`(category_name만 수정) 신규 추가(아래 2026-10-14 추가 결정 참조). §3 매핑표·Permission 매핑표는 변경 없음(기존 `CODE_MASTER_MANAGE` 권한을 그대로 재사용)
- 모바일: 이 화면은 원래 모바일 화면이 없어(§0.12 항목11) 영향 없음

### 검증 방법

- Core v1.20의 SCR-MASTER-01 필드표에 "코드 대분류" 선택 필드가 더 이상 없고, 대신 헤더에 선택된 대분류를 표시한다는 문구가 있는지 확인.
- 신규 와이어프레임을 `render.js`로 정적 렌더해 오류(undefined·미해결 토큰) 0건인지 확인, 좌측 목록·우측 목록·두 전용 입력 영역이 모두 렌더되는지 확인.
- `design_check.py`/`role_check.py`를 v1.20 기준으로 재실행해 기존 통과 항목이 유지되는지 확인.

### 추가 결정 (2026-10-14, 문서 작성 중 발견): 대분류 명칭 수정 API 보강

Core v1.20 작성 중 결정 2의 "대분류 수정(명칭만)" 행에 쓸 API가 기존 명세(Core v1.17)에 없음을 확인(`/code-categories`는 GET·POST만 존재). 사용자에게 보고 후 다음을 추가로 결정함:

- API 명세 Core v1.18에 `PATCH /code-categories/{id}`(category_name만 수정, category_group은 불변 필드로 차단)를 신규 추가한다. 삭제가 아닌 단순 명칭 수정이라 ADR-0047(기준정보 CRUD 범위)·ADR-0057(행 CRUD 표준)의 기존 틀을 기계적으로 확장하는 것으로 본다. 권한은 기존 `CODE_MASTER_MANAGE`를 재사용하며 새 권한 코드는 만들지 않는다.
- 이 추가로 "영향"란의 "API 명세... 변경 없음" 서술을 위와 같이 정정한다.

## ADR-0114. SCR-MASTER-01 레이아웃 재전환 — 대분류/상세코드 트리형 중첩 아코디언 (ADR-0113 결정1·6 부분 대체)

- **상태**: Superseded by ADR-0116 (사용자가 참고 와이어프레임을 제시하며 탭+좌우분할 표준 셸로 재전환을 지시, 2026-10-17 — 트리형 중첩 아코디언 레이아웃·전용 템플릿 `_TemplateTree_v1` 모두 ADR-0116으로 교체됨)
- **결정일**: 2026-10-14
- **결정자**: 프로젝트 의사결정권자 승인 대기 (2026-10-14: "계층을 시각적으로 드러내고 싶다"는 요청에 트리형 아코디언 제시, 기본 펼침 상태는 "전체 접힘, 클릭한 대분류만 펼침"으로 선택)
- **관련 소스**: `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.20.docx`(SCR-MASTER-01), Artifact `project/SCR-MASTER-01.dc.html`(Version 59), `project/_TemplateMasterDetail_v1.dc.html`
- **관련 ADR**: ADR-0113(이 ADR이 결정1·6만 대체, 결정2~5는 유지), ADR-0111(패턴 예외), ADR-0112(API/권한, 변경 없음)
- **대체 ADR**: ADR-0113의 결정1("좌/우 2단 구성")·결정6("전용 템플릿 `_TemplateMasterDetail_v1`")을 대체한다. ADR-0113의 다른 결정은 그대로 유효하다.

### 문맥

ADR-0113의 좌/우 2단 구성을 실제 와이어프레임으로 본 뒤, 대분류와 상세코드의 1:N 계층 관계가 "좌측 선택 → 우측 갱신"이라는 상호작용으로만 암시될 뿐 화면 자체에 시각적으로 드러나지 않는다는 지적이 있었다. 두 엔티티를 탭으로 분리하는 대안도 검토했으나(보고 완료), 탭은 상세코드 추가 시 대분류 재선택이 다시 필요해지고 계층을 오히려 "서로 무관한 두 메뉴"처럼 보이게 해 기각했다. 대신 대분류를 부모 노드로, 그 소속 상세코드를 들여쓰기된 자식 행으로 중첩 표시하는 트리형 아코디언이 계층을 직접 드러내면서도 재선택 문제를 만들지 않는 절충안으로 채택됐다.

### 결정

1. SCR-MASTER-01을 트리형 중첩 아코디언으로 바꾼다. 대분류 행 아래 그 소속 상세코드 행이 들여쓰기로 중첩되고, 각 대분류 섹션 하단에 그 대분류 전용 "상세코드 추가"가 인라인으로 붙는다. 목록 전체 상단에 "대분류 추가"를 둔다.
2. 기본 펼침 상태는 전체 접힘이며, 대분류 행을 클릭하면 그 섹션만 펼쳐진다(아코디언, 복수 동시 펼침 허용). 목록 상단에 "전체 펼치기/접기" 토글을 둔다.
3. 상세코드가 10건을 넘는 대분류는 트리 안에서 앞 10건만 보여주고 "전체 보기"로 연결한다. 현재 시드 데이터(최대 7건)로는 발동하지 않지만 임계치를 §0.12에 명시해 둔다.
4. 상세코드 행 안에는 코드·명칭·상태만 표시한다. 신뢰등급·검토상태는 기존 규칙대로 행 클릭(상세) 안에서만 보여준다(ADR-0113 결정5 유지).
5. 전용 템플릿을 `_TemplateMasterDetail_v1`에서 `_TemplateTree_v1.dc.html`로 교체한다. 여전히 SCR-MASTER-01 1개 화면만의 예외이며, 다른 55개 화면·공용 템플릿(`_TemplatePC_v2`/`_TemplateMobile_v2`)에는 영향 없다.
6. ADR-0113의 결정2(권한 `CODE_MASTER_MANAGE` 재사용)·3(API `POST/PATCH /code-categories`, `/code-details` 그대로)·4(대분류 사용 중지는 범위 밖)·5(신뢰등급 조건부 표시는 별도 과제)는 변경 없이 유지한다.

### 결정 이유

- 들여쓰기는 계층을 설명 없이 보여주는 가장 직접적인 방법이며, 파일탐색기·CMS 카테고리 관리 등에서 이미 검증된 패턴이라 사용자 학습비용이 낮다.
- 대분류 섹션 안에 상세코드 추가를 인라인으로 두면 ADR-0113이 확보했던 "재선택 없음"이라는 장점이 트리형에서도 그대로 유지된다.
- 권한·API·필드 정의는 레이아웃과 무관하므로 바꿀 이유가 없다 — ADR-0113 결정2~5를 그대로 승계해 변경 범위를 레이아웃에만 격리한다.

### 고려한 선택지

1. **A(채택)**: 트리형 중첩 아코디언, 기본 전체 접힘.
2. B: 대분류 탭 / 상세코드 탭으로 완전 분리. 기각 — 상세코드 탭에서 대분류를 매번 재선택해야 하고, 계층이 "서로 다른 두 메뉴"처럼 보여 오히려 후퇴.
3. C: ADR-0113의 좌/우 2단 구성 유지, 좌측 목록에 들여쓰기·연결선만 장식적으로 추가. 기각 — 좌측은 대분류만 나열하므로 들여쓰기를 넣을 자식 행이 애초에 없어 계층을 실질적으로 드러내지 못한다(눈속임에 가깝다).
4. D: 기본 전체 펼침. 기각(보고 시 함께 제시, 사용자가 "기본 전체 접힘"을 선택) — 대분류가 늘어나면 목록이 길어진다.

### 영향

- 화면설계명세서: Core v1.21로 개정 — SCR-MASTER-01 §0.12(Primary/Secondary Action, 반응형 규칙, UI 컴포넌트 정의를 트리형으로 재기술, 10건 임계치 명시), Action표 "구분" 열의 좌/우 표기를 대분류/상세코드 기준으로 재정리(레이아웃이 아니라 엔티티 기준)
- 와이어프레임: 신규 템플릿 `project/_TemplateTree_v1.dc.html` 추가(`_TemplateMasterDetail_v1`는 더 이상 SCR-MASTER-01에 쓰이지 않으나 다른 화면이 참조할 수 있어 삭제하지 않고 보존), `project/SCR-MASTER-01.dc.html`을 그 템플릿으로 재작성
- API 명세·§3 매핑표·Permission 매핑표·역할권한매트릭스: 변경 없음

### 검증 방법

- 신규 와이어프레임을 `render.js`로 정적 렌더해 오류(undefined·미해결 토큰) 0건, 대분류 섹션과 그 아래 중첩된 상세코드 행이 모두 렌더되는지 확인.
- `design_check.py`/`role_check.py`를 v1.21 기준으로 재실행해 기존 통과 항목이 유지되는지 확인.

## ADR-0115. PC 목록형 화면 표준 셸 — 좌 목록·우 상세패널, 전역 사이드바 중첩메뉴, 브레드크럼, 라벨형 필터(SCR-FIELD-01 파일럿)

- **상태**: Accepted (2026-11-02 사용자 일괄 승인)
- **결정일**: 2026-10-17
- **결정자**: 프로젝트 의사결정권자 승인 대기 (2026-10-17: 참고 와이어프레임 이미지 제시 후 제안 내용 그대로 승인, 독립 스크롤 영역 요건 추가 지시)
- **관련 소스**: 사용자 제공 참고 이미지(SCR-MASTER-01/FIELD-01/PLAN-01/SALE-01, PC 목록형 화면 4종), `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.21.docx`(SCR-FIELD-01), Artifact `project/_TemplatePC_v2.dc.html`, `project/SCR-FIELD-01.dc.html`
- **관련 ADR**: ADR-0061(행 Action 표준 — "클릭=상세" 원칙은 유지, "상세를 보여주는 방식"만 수정), ADR-0111(UI 컴포넌트·패턴 표준 — 신규 컴포넌트 추가), ADR-0062(맥락 헤더 — 그대로 유지), ADR-0019(사유 필수 취소 원칙 — 그대로 유지), ADR-0113/0114(SCR-MASTER-01 — 이번 범위 밖, 이후 재검토 필요)
- **대체 ADR**: 없음. ADR-0061의 일부 표현(행 안 버튼)만 이 ADR이 구체화한다.

### 문맥

사용자가 제시한 참고 와이어프레임 4개(SCR-MASTER-01/FIELD-01/PLAN-01/SALE-01)가 공통으로 ① 브레드크럼 ② 좌측 사이드바 중첩메뉴 전체 노출 ③ 라벨 붙은 필터+조회/초기화 버튼 ④ 목록(좌)·상세패널(우) 수평분할 ⑤ 행 자체엔 버튼 없이 선택만, 수정은 우측 패널의 버튼으로 처리하는 구조를 보여줬다. 현재 공용 템플릿(`_TemplatePC_v2`)은 목록을 전체 폭으로 그리고 입력 패널을 그 아래 적층하며, 행마다 "주 Action+[더보기]" 버튼을 둔다 — 레이아웃·상호작용 모델 모두 다르다. 영향 범위가 LIST_PANEL 계열 16개 화면 전체에 해당할 수 있어, SCR-FIELD-01 1개를 파일럿으로 먼저 전환하고 검증 후 확대 여부를 별도로 결정하기로 했다.

### 결정

1. **레이아웃**: 좌(목록, 약 62%)·우(상세정보 패널, 약 38%) 수평분할. 목록 헤더 줄에 건수 캡션 + 우측에 "필지 등록" 버튼(신규 시 우측 패널을 빈 상태로 연다). 체크박스는 벌크 액션이 정의된 바 없어 이번 파일럿에서 제외하고, 행 클릭만으로 선택한다. 선택된 행은 배경색으로 표시한다.
2. **행 버튼 폐지, 상세 패널로 집중**: 행 자체에는 버튼을 두지 않는다(ADR-0061의 "클릭=상세, 주 Action+더보기" 중 "행 안 버튼" 표현 방식만 수정 — 원칙은 유지). SCR-FIELD-01의 기존 행 Action 4종(수정/사용 종료/작형 만들기/임대차 계약)은 전부 우측 상세 패널 안의 버튼으로 모은다(수정은 항상, 작형 만들기는 현재 연도 작형이 없을 때만, 사용 종료·임대차 계약은 기존 상태조건 그대로 조건부 노출).
3. **사용 종료 시 사유**: 상세 패널에서 "사용여부"를 종료로 바꾸면 그 아래 "사유" 입력란이 조건부로 나타난다(CONDITIONAL 상태, ADR-0078 선례). ADR-0019의 사유 필수 원칙을 레이아웃이 바뀌어도 유지한다.
4. **필터**: 각 드롭다운에 라벨을 붙이고, 우측에 "조회"(Primary)·"초기화"(Secondary) 버튼을 추가한다.
5. **브레드크럼 신설**: 신규 컴포넌트 `CMP-DIS-003 Breadcrumb`를 카탈로그에 추가하고 헤더 1곳에만 둔다(참고 이미지는 2곳에 중복 표시했지만, 1곳으로 통일 — 중복 표시는 유지보수 부담만 늘림).
6. **사이드바**: 전역 메뉴를 "활성 그룹만 펼침"에서 전체 그룹 펼침, 활성 리프만 강조로 바꾼다(참고 이미지 구조).
7. **적용 범위**: 이번 ADR은 SCR-FIELD-01 1개 화면만 전환한다. 공용 템플릿을 직접 고치지 않고 신규 템플릿(`_TemplatePC_v3.dc.html`)을 만들어 SCR-FIELD-01만 그 템플릿을 쓴다 — 나머지 55개 화면·`_TemplatePC_v2`는 무변경. 나머지 LIST_PANEL 15개 화면으로의 확대는 파일럿 검증 후 별도 승인을 받는다.
8. **독립 스크롤 영역**(사용자 지시 추가, 2026-10-17): 좌측 목록·우측 상세 패널은 각각 독립적인 스크롤 영역을 가진다. 어느 한쪽 내용이 그 패널 높이를 넘으면 그 패널 안에만 세로 스크롤바가 생기고, 페이지 전체(헤더·필터·사이드바)는 고정된 채 움직이지 않는다. 좌/우 패널은 서로 독립적으로 스크롤된다(한쪽이 길어져도 다른 쪽 위치는 안 바뀜).

### 결정 이유

- 사용자가 구체적 참고 이미지로 선호하는 셸을 직접 제시했고, 그 구조가 기존 ADR-0019(취소 원칙)·ADR-0062(맥락 헤더)와 충돌하지 않아 레이아웃만 교체하면 된다.
- 영향 범위가 넓어(LIST_PANEL 16개 화면) 공용 템플릿을 바로 고치면 검증 전 55개 화면이 동시에 흔들린다 — 신규 템플릿으로 격리해 SCR-FIELD-01만 먼저 검증한다.
- 독립 스크롤 영역은 긴 목록·긴 상세 폼이 서로의 위치를 밀어내지 않게 해, 참고 이미지가 암시하는 "헤더·필터는 고정, 목록/상세만 스크롤"되는 일반적인 대시보드 UX 관행과 일치한다.

### 고려한 선택지

1. **A(채택)**: 위 결정대로 SCR-FIELD-01 파일럿 전환, 신규 템플릿 격리.
2. B: `_TemplatePC_v2`를 직접 고쳐 모든 LIST_PANEL 화면에 즉시 적용. 기각 — 검증 전 55개 화면이 동시에 영향받는 위험이 크다.
3. C: 체크박스를 포함해 벌크 액션(일괄 사용종료 등)까지 이번에 설계. 기각 — 참고 이미지 주석에 벌크 액션이 명시되지 않았고, 요구사항(FR)에도 근거가 없어 범위를 넘는다. 필요해지면 별도 ADR.

### 영향

- 화면설계명세서: Core v1.22로 개정 — SCR-FIELD-01 §0.12(반응형 규칙·UI 컴포넌트 정의 재기술, 독립 스크롤 명시), Action표 "구분" 열 정리(전부 "상세 패널"로)
- `docs/design/ui/component_catalog.md`: `CMP-DIS-003 Breadcrumb` 추가(ADR-0111 산하)
- 와이어프레임: 신규 템플릿 `project/_TemplatePC_v3.dc.html`, `project/SCR-FIELD-01.dc.html` 재작성. 다른 55개 화면·`_TemplatePC_v2`/`_TemplateMobile_v2`는 변경 없음
- API·권한·필드 정의: 변경 없음

### 검증 방법

- 신규 와이어프레임을 `render.js`로 정적 렌더해 오류(undefined·미해결 토큰) 0건, 좌/우 패널·필터·브레드크럼이 모두 렌더되는지 확인.
- 좌/우 패널에 `overflow-y: auto`(또는 동등 스크롤 스타일)가 각각 독립적으로 걸려 있는지 템플릿 코드로 확인.
- `design_check.py`/`role_check.py`를 v1.22 기준으로 재실행해 기존 통과 항목이 유지되는지 확인.

### 적용 확대 (2026-10-17): SCR-SALE-02로 확대, 역할 마스킹 보강

파일럿 검증 후 사용자가 "SALE-01 같은 화면으로 확대"를 지시했다. 참고 이미지의 "SALE-01" 목업은 실제로는 제 설계의 **SCR-SALE-02(판매 목록/확정)**와 구조가 일치함을 확인하고(SALE-01은 목록 없는 순수 등록 폼) 보고 후 SALE-02로 확대하기로 확정했다.

- `project/_TemplatePC_v3.dc.html`(SCR-FIELD-01·SCR-SALE-02 공용)을 확장: ① 좌측 사이드바 GROUPS를 홈/영농관리/생산관리/판매·정산/경영관리/기준정보관리/설정 전체 구조로 보강(기존엔 영농관리·기준정보관리만 있어 SALE-02의 "판매·정산" 그룹이 없었다). ② 기존 `_TemplatePC_v2`에 있던 **역할 미리보기(`roleOptions`) + FIELD_WORKER 금액 비노출(`sensitive`) 마스킹**을 v3에도 추가(SCR-SALE-02의 단가·판매금액에 필요, §0.3 공통 규칙). SCR-FIELD-01은 `sensitive` 필드가 없어 렌더링에 영향 없음(회귀 테스트로 확인).
- SCR-SALE-02를 ADR-0115 셸로 전환: 필터(작형/상태/기간)+조회/초기화, 좌(목록)·우(상세패널), 행 버튼 폐지(판매 확정·수정·판매 취소·배분 내역을 전부 상세 패널 버튼으로 통합).
- 화면설계명세서: Core v1.24로 개정.

이 적용 확대는 ADR-0115의 결정(셸 자체)을 바꾸지 않고 적용 범위와 템플릿 구현 범위만 넓힌 것이라 별도 ADR 번호를 쓰지 않고 이 addendum으로 기록한다.

### 적용 확대 2차 (2026-10-17): Core LIST_PANEL/APPROVAL 계열 12개 화면으로 확대

사용자가 "나머지 화면으로 더 넓혀 작업을 진행해 줘"를 지시해, LIST_PANEL·APPROVAL 패턴으로 분류된 나머지 Core 화면 전체로 확대했다. 대상: SCR-MASTER-02/03/04, SCR-FIELD-02, SCR-CYCLE-01, SCR-PLAN-01, SCR-WORK-01, SCR-MATERIAL-01, SCR-LABOR-01, SCR-COST-01, SCR-HARV-01, SCR-SETTLE-01 (12개).

- **범위 제한**: LIST_PANEL/APPROVAL 패턴 화면 중 **GROW-01·PEST-01·DISASTER-01·PEST-02·QUAL-02·STORE-03(6개)은 Extended 명세서(별도 문서, `영농경영플랫폼_화면설계명세서_MVP-Extended_v1.10.docx`)에 있어 이번 범위에서 제외**했다 — 다른 문서·다른 API 명세(Extended)를 건드리는 사안이라 별도 확인 없이 같이 진행하지 않았다. 필요하면 별도로 확대 여부를 결정한다.
- `_TemplatePC_v3.dc.html`에 두 가지를 더 보강했다(이번 12개 화면을 설계하며 발견): ① **KPI 카드(선택)** — SCR-PLAN-01의 완료율·지연율·적기준수율 카드가 기존 v3엔 표현할 방법이 없었다. ② **생성 버튼 선택적 숨김** — SCR-WORK-01·SCR-SETTLE-01은 원래부터 목록 상단 생성 버튼이 없는 화면(CG-19 등록부 결정)인데, v3는 버튼을 무조건 그렸다. `addButtonLabel`이 빈 문자열이면 버튼을 그리지 않도록 고쳤다(기존 화면은 전부 비어있지 않은 라벨을 쓰므로 회귀 없음, 재검증 완료).
- SCR-HARV-01 필드표에 **원물수확량·수분율**을 추가했다 — §0.12 항목9 문구("수정은 원물수확량 0 초과, 수분율 0~100")에는 있었지만 필드표 자체엔 없던 기존 문서 공백(EG-06)을 이번에 구조화했다.
- SCR-MATERIAL-01은 Core v1.24 필드표(8개, 중복 없음)를 기준으로 상세 패널을 구성해, 와이어프레임에 있던 기존 중복 필드(대분류·단위가 두 번씩) 문제를 함께 정리했다.
- 각 화면의 행 단위 Action(더보기/주(행)/행 열기)을 전부 "상세 패널"·"목록(클릭)" 기준으로 재정리했다(SCR-FIELD-01·SCR-SALE-02와 동일 원칙).
- 화면설계명세서: Core v1.25로 개정.
- 이 확대도 ADR-0115 결정 자체를 바꾸지 않아 별도 ADR 번호 없이 addendum으로 기록한다.

### 적용 확대 3차 (2026-10-17): Extended 6개 화면(GROW-01·PEST-01·DISASTER-01·PEST-02·QUAL-02·STORE-03)으로 확대

2차 확대에서 범위 밖으로 뺐던 Extended 6개 화면을 사용자 지시("이어서 진행해 줘")에 따라 이어서 전환했다.

- 대상 문서가 Core가 아니라 `docs/design/영농경영플랫폼_화면설계명세서_MVP-Extended_v1.10.docx`(→ v1.11)이다. 이 6개 화면은 기존에 등록부 D14로 **"§0.12 표준 항목은 신설했지만, 구형 CRUD(C/R/U/D) 표와 동작 상세 표를 ADR-0061 Action 표준으로 바꾸는 작업은 범위 밖"**으로 이미 결정돼 있었다(이전 세션). 이번에도 그 결정을 그대로 따라 **§0.12(Primary/Secondary Action·반응형 규칙·UI 컴포넌트 정의)만 ADR-0115 셸 기준으로 개정**하고, CRUD 표·동작 상세 표는 손대지 않았다.
- API 명세(Extended v1.8)는 변경하지 않았다 — 이번 6개 화면 전환 중 API 공백은 발견되지 않았다.
- `_TemplatePC_v3.dc.html`에 **KPI 카드 마스킹**을 추가했다(이번에 발견): SCR-DISASTER-01의 "작형 재해 손실 합계" KPI가 FIELD_WORKER에게 비노출이어야 하는데(FR-AUTH-04, 기존 역할 규칙) v3의 KPI 카드는 마스킹 로직이 없었다(컬럼·필드에만 있었음). KPI에도 `sensitive`+역할 마스킹을 추가하고, SCR-DISASTER-01의 손실 합계 카드에 적용해 FIELD_WORKER 미리보기로 직접 확인되게 했다.
- 사이드바 그룹: SCR-GROW/PEST/DISASTER는 기존 "영농관리" 그룹에, SCR-QUAL/STORE는 기존 "생산관리" 그룹에 이미 포함돼 있어 추가 변경이 필요 없었다.
- 화면설계명세서: Extended v1.11로 개정.
- 이 확대도 ADR-0115 결정 자체를 바꾸지 않아 별도 ADR 번호 없이 addendum으로 기록한다.

**이것으로 전체 56개 화면 중 LIST_PANEL(16)·APPROVAL(5) 패턴에 속한 21개 화면 전부가 전환되었다**(MASTER-01은 ADR-0116의 탭+좌우분할 변형, 나머지 20개는 ADR-0115 셸 그대로). 남은 35개 화면은 MOBILE_INPUT·AUTH·COMPLEX_FORM·ANALYSIS 패턴으로, 이번 셸과는 레이아웃 전제가 달라(모바일 단일 컬럼, 순수 입력 폼, 조회·분석 전용 등) 같은 틀을 적용할 대상이 아니다.

### CSS 토큰 재적용 (2026-10-17): 참고 이미지 기준 블루/쿨그레이 팔레트

사용자가 "artifact의 와이어프레임의 CSS도 예시 와이어프레임의 CSS 준하여 적용해 줘"를 지시했다. ADR-0115/0116은 이미 그 참고 이미지를 근거로 인용하고 있어(레이아웃 결정은 끝남), 이번 작업은 새 결정이 아니라 **그 결정을 뒷받침하는 시각 토큰(색상·폰트)을 같은 근거에 맞춰 마저 적용하는 구현 작업**으로 처리한다. 새 ADR 번호 없이 이 addendum으로 기록한다.

- 대상: `_TemplatePC_v2.dc.html`(38개 화면 공용) · `_TemplatePC_v3.dc.html`(20개 화면 공용) · `_TemplateTabbedSplit_v1.dc.html`(SCR-MASTER-01). **모바일 템플릿(`_TemplateMobile_v2`)과 미사용 템플릿(`_TemplateMasterDetail_v1`·`_TemplateTree_v1`)은 참고 이미지에 해당 근거가 없어 제외**했다.
- 주요 토큰 변경: 주 액센트색 그린(`#4B7B5B`) → 블루(`#2F5FE3`), 페이지 배경 따뜻한 오프화이트(`#F7F6F3`) → 쿨 블루그레이(`#F4F6FB`), 완료/확정류 상태색 그린 → 티얼(`#0F766E`), 좌측 사이드바 리프(최하위) 메뉴의 활성 표시를 "연한 틴트+좌측 보더"에서 참고 이미지와 같은 **솔리드 블루 필 + 흰 글자**로, 선택된 행 배경을 표헤더와 같은 중립 그레이에서 **연한 블루**(`#EFF6FF`)로 분리, 폰트를 IBM Plex Sans/Mono에서 Noto Sans KR로 교체.
- 모든 교체는 토큰(색상 하나하나) 단위이며 마크업 구조·데이터 스키마는 바꾸지 않았다. 20개 화면 전부 정적 렌더 회귀 테스트 통과(오류 0건).
- **부수적으로 발견·수정한 문제**: 이번 재검증 중 **SCR-MASTER-01(ADR-0116 탭+좌우분할)이 어느 시점에 구버전(ADR-0114 트리형)으로 되돌아가 있었음을 발견**했다 — 이후 publish 호출들이 `files` 맵에 그 경로를 포함하지 않았는데도 내용이 바뀌어 있어 원인은 특정하지 못했다(아티팩트의 다른 writer 개입 가능성, 도구 설명의 "다른 writer가 새 버전을 publish할 수 있다" 경고와 일치). 탭+좌우분할 콘텐츠를 다시 publish해 복구하고 라이브 상태를 재확인했다. 다른 19개 화면은 복구 시점에 직접 재확인해 문제없음을 확인했다.

### 적용 확대 4차 (2026-10-17): 누락됐던 SCR-NOTIF-01(알림함) 반영

PC 25개 화면 전수 점검(별도 보고) 결과 **SCR-NOTIF-01이 패턴 분류상 LIST_PANEL인데도 ADR-0115 적용 2차(Core 12개 화면) 작업에서 빠졌음을 확인**했다 — 정당한 제외 사유가 없는 단순 누락이었다. 사용자가 이를 먼저 바로잡으라고 지시해 진행했다.

- SCR-NOTIF-01을 PC 표준 셸(좌 목록·우 상세패널, 라벨형 필터+조회/초기화, 좌/우 독립 스크롤)로 전환. 생성 버튼 없음(알림은 시스템이 생성) — SCR-WORK-01·SCR-SETTLE-01과 같은 `addButtonLabel` 빈 문자열 처리.
- A-10(등록부, "읽음 여부·유형·기간 필터와 최신순 정렬 추가" — 결정만 되고 미반영 상태였음)을 필터로 반영.
- 필드표 신규 작성(기존엔 없었음) 중 DDL(`notification_log`)과 대조해 자체 오류를 발견·수정: 초안에 `is_read`(불리언, 존재하지 않는 컬럼)·`trigger_domain`(값은 `DOM-04`/`DOM-22`/`OTHER`이지 "미진행 작업"/"시장위험"이 아님)으로 잘못 적었다가, 실제 DDL의 `delivery_status`(PENDING/SENT/FAILED/READ)·`notification_type`('WORK_PLAN_OVERDUE' 등)으로 정정했다.
- 이 화면은 "PC+모바일 공통"(CLAUDE.md 문서 지도의 3개 예외 화면 중 하나)이라 모바일 쪽 1열 카드 레이아웃은 손대지 않고 그대로 뒀다.
- 화면설계명세서: Core v1.26으로 개정.
- 이 확대도 ADR-0115 결정 자체를 바꾸지 않아 별도 ADR 번호 없이 addendum으로 기록한다. 나머지 PC 25개 화면 중 이번에 함께 발견한 재검토 후보(SCR-CLOSE-02·SCR-ACCOUNT-03·SCR-AUTHROLE-01·SCR-RISK-01)는 사용자가 직접 재검토한 뒤 변경 요청과 승인 여부를 알려주기로 해, 순서대로 후속 진행한다.

### 적용 확대 5차 (2026-10-17): SCR-CLOSE-02·SCR-ACCOUNT-03·SCR-AUTHROLE-01·SCR-RISK-01 반영

사용자가 PC 25개 화면 재검토 결과, 4차 addendum에서 재검토 후보로 남겨둔 네 화면이 실제 구조상 LIST_PANEL/APPROVAL과 같다고 확인하고 ADR-0115에 포함해 전환하도록 직접 지시했다.

- **SCR-CLOSE-02(월·시즌 마감 재오픈 승인)**: 재오픈 요청 목록(좌)·승인 패널(우)로 PC 표준 셸 전환. 목록 헤더에 "재오픈 요청 작성"(FARM_MANAGER 이상), 상세 패널에 "재오픈 승인"(Primary, FARM_OWNER·농장주 단독 계정은 SYS_ADMIN, ADR-0109) 버튼. 요청자 본인 건은 상세 패널 버튼이 비활성(403, ADR-0102). 재오픈 요청에 반려·취소 기능을 두지 않는다는 기존 결정(2026-09-30)은 유지. **필드표에 "대상 기간"(API: `period_year_month`) 필드가 누락돼 있던 것을 이번에 발견·추가**(요청 생성 시 결정되는 읽기전용 값).
- **SCR-ACCOUNT-03(사용자 초대 관리)**: 보낸 초대 목록(좌)·상세 패널(우)로 전환. 목록 헤더에 "초대 보내기", 상세 패널에 "초대 취소"(Primary, 대기 상태만, 사유 필수) 버튼.
- **SCR-AUTHROLE-01(역할·권한 관리)**: 사용자·역할 목록(좌)·상세 패널+권한/범위 표(우)로 전환. 목록 헤더에 "역할 부여", 상세 패널에 "역할 회수"(Primary, 부여된 역할·대표 역할 아님, 사유 필수) 버튼.
- **SCR-RISK-01(시장위험 기록·판매 의사결정)**: Extended 문서 소속(DOM-22)이라 기존 D14 결정(§0.12만 개정, 구형 CRUD 표·동작상세 표는 유지)을 그대로 따른다. KPI 카드(내부원가·시장가 대비 차이)는 유지하고 좌(목록)·우(상세패널)로 전환, 상세 패널에 "판매 결정 남기기"(Primary, 기록만·실행은 SCR-SALE-01)·"정정"·"기록 취소" 버튼. **HG-18(작물·위험등급 라벨형 필터가 결정만 되고 미반영이었던 것)을 이번에 필터로 반영**. 와이어프레임 `roleOptions`에 §0.12의 주 역할(SALES_MANAGER·FARM_MANAGER·FARM_OWNER) 중 빠져 있던 FARM_MANAGER를 추가.
- 전부 전용 템플릿 `_TemplatePC_v3.dc.html`(공용) 사용, 좌/우 독립 스크롤(ADR-0115 결정 8) 적용.
- 화면설계명세서: Core v1.27(CLOSE-02·ACCOUNT-03·AUTHROLE-01), Extended v1.12(RISK-01)로 개정. 와이어프레임 4건 모두 `render.js` 정적 렌더 회귀 테스트 통과(오류 0건) 후 Artifact에 publish, 재조회로 라이브 상태 확인.
- 이 확대도 ADR-0115 결정 자체를 바꾸지 않아 별도 ADR 번호 없이 addendum으로 기록한다.

**이것으로 총 25개 화면이 전환되었다**(4차까지의 21개 + 이번 4개: SCR-CLOSE-02·SCR-ACCOUNT-03·SCR-AUTHROLE-01·SCR-RISK-01). MASTER-01은 ADR-0116의 탭+좌우분할 변형, 나머지 24개는 ADR-0115 셸 그대로. 남은 나머지 PC 화면(그룹 A/B/C, 약 19개)은 사용자가 직접 재검토한 뒤 변경 요청과 승인 여부를 알려주기로 해, 순서대로 후속 진행한다.

## ADR-0116. SCR-MASTER-01 레이아웃 3차 전환 — 탭(대분류 관리/상세코드 관리) + ADR-0115 PC 표준 셸 적용 (ADR-0114 대체)

- **상태**: Accepted (2026-11-02 사용자 일괄 승인)
- **결정일**: 2026-10-17
- **결정자**: 프로젝트 의사결정권자 승인 대기 (2026-10-17: 참고 와이어프레임 이미지의 SCR-MASTER-01 목업을 기준으로 전환 지시)
- **관련 소스**: 사용자 제공 참고 이미지(SCR-MASTER-01 목업 — 탭 2개 + 좌 목록·우 상세패널), `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.22.docx`(SCR-MASTER-01), Artifact `project/SCR-MASTER-01.dc.html`, `project/_TemplateTree_v1.dc.html`
- **관련 ADR**: ADR-0115(PC 표준 셸을 탭 안에서 그대로 재사용), ADR-0114(대체 대상), ADR-0113(결정2~5 — 권한 재사용·API·대분류 사용중지 범위 제외·신뢰등급 범위 미처리 — 그대로 승계), ADR-0112(API/권한, 변경 없음), ADR-0111(카탈로그, `CMP-CTN-006 Tabs` 2번째 사용 사례로 인용)
- **대체 ADR**: ADR-0114(트리형 중첩 아코디언, 전용 템플릿 `_TemplateTree_v1`)를 전부 대체한다.

### 문맥

사용자가 제시한 참고 와이어프레임의 SCR-MASTER-01 목업은 상단에 "대분류 관리"/"상세코드 관리" 탭 2개를 두고, 각 탭 안에서 ADR-0115가 정의한 PC 표준 셸(좌 목록·우 상세패널)을 그대로 쓰는 구조였다. 이는 ADR-0114의 트리형 중첩 아코디언과 다르며, ADR-0115(SCR-FIELD-01 파일럿)로 이미 검증된 셸을 탭으로 감싸 재사용하는 형태다. 이전에 탭 분리안을 검토했을 때 "상세코드 추가마다 대분류를 재선택해야 한다"는 문제를 지적했었는데, 이번엔 그 재선택을 "다른 필터와 동일한 라벨형 드롭다운 필터" 하나로 일관되게 흡수해 해소한다.

### 결정

1. 화면 상단에 탭 2개를 둔다: "대분류 관리" / "상세코드 관리"(`CMP-CTN-006 Tabs` — 기존 SCR-COST-02에 이어 2번째 적용 사례로 카탈로그에 인용 추가).
2. 각 탭 안에서는 ADR-0115가 정의한 PC 목록형 표준 셸(브레드크럼, 라벨형 필터+조회/초기화, 좌 목록·우 상세패널, 좌/우 독립 스크롤)을 그대로 쓴다.
3. **"대분류 관리" 탭**: 좌측 목록(대분류코드·대분류명·사용여부·정렬순서) + 목록 헤더 "+ 대분류 등록" + 우측 "대분류 상세정보" 패널(대분류코드·대분류명·설명·사용여부·정렬순서 필드 + "수정" 버튼, PATCH /code-categories/{id}).
4. **"상세코드 관리" 탭**: 필터 중 하나로 "대분류" 드롭다운을 두어 좌측 목록을 그 대분류로 좁힌다(다른 화면들과 같은 필터 방식 — 전용 선택 UI를 따로 만들지 않는다). 좌측 목록(상세코드·상세코드명·상태) + 목록 헤더 "+ 상세코드 등록" + 우측 "상세코드 상세정보" 패널(소속 대분류(읽기전용, 필터에서 선택된 값)·상세코드·상세코드명·신뢰등급·검토상태 + "수정"·"사용 중지" 버튼).
5. 대분류 사용 중지는 이번 범위에서 다루지 않는다(ADR-0113 결정4 승계). 신뢰등급·검토상태 조건부 표시는 별도 과제로 남긴다(ADR-0113 결정5 승계).
6. API·권한은 ADR-0112/0113 그대로 재사용한다(`GET/POST/PATCH /code-categories`, `GET/POST/PATCH /code-details`, `CODE_MASTER_MANAGE`). 변경 없음.
7. 전용 템플릿을 `_TemplateTree_v1`에서 `_TemplateTabbedSplit_v1.dc.html`로 교체한다. SCR-MASTER-01 1개 화면만의 예외이며, `_TemplatePC_v3`(SCR-FIELD-01 전용)는 고치지 않고 그 레이아웃 요소(목록+상세+필터+독립스크롤)를 재사용하는 새 템플릿을 별도로 둔다. `_TemplateMasterDetail_v1`·`_TemplateTree_v1`은 삭제하지 않고 보존한다(이 세션 관행 — 과거 결정의 역사 보존).
8. 정적 와이어프레임은 "대분류 관리" 탭이 활성인 상태만 렌더링한다(참고 이미지와 동일한 예시 상태). "상세코드 관리" 탭의 구조는 화면설계명세서(Word, 권위 있는 소스)에 전부 기술하고, 와이어프레임에는 actionNotes로 요약 설명한다 — 탭 전환 자체는 이 정적 목업 체계가 표현할 수 없는 한계다(기존 역할 미리보기 드롭다운과 동일한 한계, ADR-0113/0114에서도 동일하게 적용됐던 제약).

### 결정 이유

- 사용자가 구체적 참고 이미지로 선호하는 구조를 직접 제시했다.
- ADR-0115로 이미 검증된 셸을 탭 안에서 재사용하면, SCR-MASTER-01만을 위한 새로운 상호작용 모델을 또 발명하지 않아도 된다 — 변경의 일관성이 높아진다.
- "상세코드 관리" 탭의 대분류 선택을 전용 셀렉트가 아니라 다른 화면과 동일한 "필터"로 처리하면, 화면마다 다른 선택 UI를 만드는 비용이 없다.

### 고려한 선택지

1. **A(채택)**: 탭 2개 + 각 탭 안에서 ADR-0115 셸.
2. B: ADR-0114의 트리형 유지. 기각 — 사용자가 참고 이미지로 다른 구조를 명시적으로 지시.
3. C: 탭 안에서 셸을 새로 설계(ADR-0115 재사용 안 함). 기각 — 이미 검증된 셸이 있는데 중복 설계할 이유가 없다.

### 영향

- 화면설계명세서: Core v1.23으로 개정 — SCR-MASTER-01 §0.12(Primary/Secondary Action, 반응형 규칙, UI 컴포넌트 정의를 탭+셸 구조로 재기술), 필드표 2개(대분류용/상세코드용) 유지하되 상세코드용 표의 "소속 대분류" 설명을 "필터에서 선택" 방식으로 정정, Action표 "구분" 열을 탭·패널 기준으로 정리
- `docs/design/ui/component_catalog.md`: `CMP-CTN-006 Tabs`의 "사용(근거)" 열에 SCR-MASTER-01 사례 추가
- 와이어프레임: 신규 템플릿 `project/_TemplateTabbedSplit_v1.dc.html`, `project/SCR-MASTER-01.dc.html` 재작성. `_TemplateMasterDetail_v1`·`_TemplateTree_v1`은 보존(무삭제)
- API·권한·Permission 매핑표·역할권한매트릭스: 변경 없음

### 검증 방법

- 신규 와이어프레임을 `render.js`로 정적 렌더해 오류(undefined·미해결 토큰) 0건, 탭 바·좌측 대분류 목록·우측 상세패널이 모두 렌더되는지 확인.
- `design_check.py`/`role_check.py`를 v1.23 기준으로 재실행해 기존 통과 항목이 유지되는지 확인.

### 추가 결정 (2026-10-17, 문서 작성 중 발견): 대분류 상세정보에 설명·사용여부 노출

참고 이미지의 "대분류 상세정보" 패널에는 대분류코드·대분류명 외에 **설명·사용여부(라디오)·정렬순서** 필드가 있었다. DDL(`database/ddl/001_create_tables.sql` L301~311)을 확인한 결과 `code_category` 테이블에는 이미 `description`(설명)·`is_active`(사용여부) 열이 있지만, API 명세·화면설계서 어디에도 노출된 적이 없었다(DB 설계는 있었는데 API/화면이 따라가지 못한 기존 공백). **`sort_order`(정렬순서) 열은 DDL에 없다** — 신규 DB 열 추가는 이 ADR(레이아웃 결정)의 범위를 넘는 별도 결정이므로, 이번 범위에서는 제외한다.

- API 명세 Core v1.19에 `POST /code-categories`·`PATCH /code-categories/{id}`의 요청 바디에 `description`(선택)·`is_active`(PATCH에서만, 기본값 TRUE)를 추가한다. 새 DDL/마이그레이션은 필요 없다(열이 이미 있음).
- 화면설계명세서(Core v1.23) "대분류" 필드표에 설명·사용여부 2행을 추가한다. 사용여부는 ADR-0113 결정4(대분류 사용 중지는 범위 밖)에 따라 **단순 필드 편집**으로만 다루고, 사유 입력 같은 취소 절차는 적용하지 않는다(참고 이미지도 사유란 없이 라디오만 보여줬다).
- 정렬순서는 이번 범위에서 제외하고, 필요해지면 `code_category.sort_order` 열 추가를 포함한 별도 ADR + DDL로 다룬다.

## ADR-0117. 계정·초대 관리 화면군 재구성 — SCR-COMMON-01/ACCOUNT-01~04 개편 및 신규 SCR-ACCOUNT-06

- **상태**: Accepted (전체 결정 1~6, 2026-11-02 사용자 일괄 승인 — 아래 "결정별 승인 현황" 참고)
- **일자**: 2026-10-18
- **관련 ADR/BMD**: ADR-0115(PC 표준 셸 재사용), ADR-0092·ADR-0090(회원가입·로그인 식별자, SCR-COMMON-01/ACCOUNT-05 근거 유지), ADR-0030·ADR-0031·ADR-0032(영농경영계정·권한·준비계정 모델), ADR-0041(Data Scope 5종), ADR-0072(초대 만료), ADR-0054(초대 CANCELLED), ADR-0094(대표자 모델), ADR-0074(데이터 이용 동의)

### 결정별 승인 현황

- **결정 2(SCR-ACCOUNT-01+02 통합)**: **승인 — 2026-10-27**("SCR-ACCOUNT-01 병합은 승인함"). 이미 구현된 화면설계명세서 Core v1.28, API명세 Core v1.20, Artifact 와이어프레임(`project/SCR-ACCOUNT-01.dc.html`, `SCR-ACCOUNT-02.dc.html` 스텁)이 확정 기준이 된다.
- 결정 1(SCR-COMMON-01 버튼 레이아웃), 결정 3(SCR-ACCOUNT-03 2단계 UX), 결정 4(SCR-ACCOUNT-04 PC/모바일 분리), 결정 5(SCR-ACCOUNT-05 변경 없음), 결정 6(신규 SCR-ACCOUNT-06) — **승인 — 2026-11-02 사용자 일괄 승인**(ADR-0111~0152 전체 일괄 승인에 포함). 문서·와이어프레임에 반영된 내용이 그대로 확정 기준이 된다.

### 문맥

사용자가 로그인/계정/초대 관련 6개 화면을 한 번에 점검하고 다음과 같이 변경을 지시했다: (1) SCR-COMMON-01 로그인 버튼 위치 조정과 회원가입 버튼 추가, (2) SCR-ACCOUNT-01(계정 등록·가입)과 SCR-ACCOUNT-02(계정정보·자격검증 관리)를 시스템관리자용 "여러 영농경영계정 관리" 화면으로 통합, (3) SCR-ACCOUNT-03(사용자 초대 관리)에 영농경영체명·초대일자 항목 추가 및 "초대 생성→초대 보내기" 2단계 워크플로, (4) SCR-ACCOUNT-04(초대 수락)를 PC(관리자 감독)·모바일(초대 수락)로 용도 분리, (5) SCR-ACCOUNT-05는 변경 없음, (6) 시스템관리자가 사용자 계정을 검색하는 신규 PC 화면 추가.

지시 중 일부는 기존 Accepted ADR과 직접 충돌하거나 새 결정이 필요했다. 진행 전 사용자에게 4가지를 확인했다(AskUserQuestion):

1. "시스템관리자(SYSTEM_MANAGER)"는 기존 RBAC 7종(`SYS_ADMIN`/`FARM_OWNER`/`FARM_MANAGER`/`FIELD_WORKER`/`SALES_MANAGER`/`ACCOUNT_MANAGER`/`CONSULTANT`, ADR-0007) 중 `SYS_ADMIN`과 동일한가, 새 역할을 신설하는가 → **`SYS_ADMIN`과 동일(기존 역할 재사용)**. RBAC·Permission매핑표·역할권한매트릭스·DDL `role_code` 체크 제약은 변경하지 않는다.
2. SCR-ACCOUNT-01+02 통합 시, 신규 사용자 본인의 자가등록(FR-AUTH-07/23)과 농장주 본인의 자가관리(FR-AUTH-06/08/09/10/14/15/17)는 어떻게 되는가 → **같은 화면, 데이터 범위만 역할별로 다르게**. 화면ID·기능은 하나로 통합하고, 로그인한 역할에 따라 좌측 목록에 보이는 범위만 달라진다(아래 결정 2).
3. SCR-ACCOUNT-03의 "초대 생성 → 선택 → 초대 보내기" 2단계가 DB에 "미발송" 상태로 남아야 하는가, UX만 2단계인가 → **UX만 2단계, DB는 1단계 그대로**. "초대 생성"은 상세패널에 빈 작성 양식을 여는 로컬 동작이고, "초대 보내기"가 실제 저장·발송(`POST /farm-businesses/{id}/invitations`, 기존 API 그대로)이다. DDL·상태값(`PENDING`/`ACCEPTED`/`DECLINED`/`EXPIRED`/`CANCELLED`) 변경 없음.
4. SCR-ACCOUNT-04를 PC(관리자 감독)·모바일(초대 수락)로 쪼갤 때 화면ID를 어떻게 나누는가(새 ID 부여 권장 vs 같은 ID 아래 용도 분리) → **같은 ID 아래 PC/모바일 용도 분리**(사용자가 권장안 대신 선택). 이 프로젝트에서 PC/모바일 변형(`-M` 접미사, 예: SCR-COMMON-01/-M, SCR-NOTIF-01/-01-M)은 지금까지 전부 "같은 기능의 레이아웃 변형"이었다 — SCR-ACCOUNT-04는 **이 관례의 유일한 예외**로, PC와 모바일이 서로 다른 사용자·기능을 갖는다는 점을 아래 결정 4와 C11류 점검기 주석에 명시해 둔다.

### 결정

1. **SCR-COMMON-01**: §0.12의 Secondary Action 인용이 "회원가입(PC, SCR-ACCOUNT-01)"로 잘못 적혀 있던 것을 "회원가입(PC·모바일, SCR-ACCOUNT-05)"로 정정한다 — ADR-0092/결정 4464의 기존 결정(회원가입 버튼은 항상 노출, SCR-ACCOUNT-05로 연결)을 구현만 맞추는 것이라 새 결정이 아니다. 레이아웃: "로그인" 버튼을 입력 필드 레이어 바로 아래, 중앙에 배치하고 그 옆(또는 바로 아래 줄)에 "회원가입" 버튼을 둔다. 회원가입 버튼은 SCR-ACCOUNT-05로 이동한다.
2. **SCR-ACCOUNT-01+02 통합**: 화면ID는 `SCR-ACCOUNT-01`(영농경영계정 관리)로 통일하고 ADR-0115 PC 표준 셸(좌 목록·우 상세패널)을 적용한다. 좌측 목록의 데이터 범위는 로그인한 역할에 따라 갈린다 — `FARM_OWNER`/`ACCOUNT_MANAGER`는 자신이 속한 영농경영계정만 보이고(ADR-0030의 사용자-계정 N:M 모델상 1건 이상일 수 있음, 통상 1건) 목록이 비어 있으면 "신규 영농경영계정 등록" 생성 폼이 즉시 열린다; `SYS_ADMIN`은 전체 영농경영계정이 보인다(신규 범위 — 비밀번호 재설정·잠금해제(ADR-0091)·단독계정 재오픈 승인(ADR-0109)처럼 `SYS_ADMIN`이 특정 농가 소속 경계를 넘어 개입하는 기존 선례와 같은 성격). 상세패널은 기존 SCR-ACCOUNT-01의 가입 폼(영농경영체명·경영체유형)과 SCR-ACCOUNT-02의 전체 내용(기본정보 저장·검증 제출/승인/반려·정식 전환·대표자 이양(ADR-0094)·데이터 이용 동의 섹션(ADR-0074))을 그대로 흡수한다 — 기능·권한코드(`ACCOUNT_MANAGE`/`ACCOUNT_VERIFY`/`ACCOUNT_CONVERT`/`CONSENT_MANAGE`/`CONSENT_VIEW`) 변경 없음, 새 Permission 코드도 만들지 않는다. `SCR-ACCOUNT-02` 화면ID는 폐지(흡수)하고 문서에는 리다이렉트 스텁만 남긴다. 화면 수: ACCOUNT-02 폐지(-1) + 아래 결정 6의 ACCOUNT-06 신설(+1)로 합계 56개 유지.
3. **SCR-ACCOUNT-03**: 좌측 목록에 "영농경영체명" 열, 우측 상세패널에 "영농경영체명"·"초대일자" 필드를 추가한다. 목록 헤더 "초대 생성" 버튼은 상세패널에 빈 작성 양식만 여는 로컬 동작으로 바꾸고, 패널의 "초대 보내기"(Primary) 버튼이 실제 저장·발송 API를 호출한다 — API·DDL 변경 없음(위 확인 3).
4. **SCR-ACCOUNT-04**: 같은 화면ID 아래 PC와 모바일의 용도를 분리한다. **PC**는 `SYS_ADMIN`용 "초대 현황 감독" 화면으로 ADR-0115 셸(좌 목록·우 상세패널)을 적용하고, 필터(영농경영계정명·휴대폰번호)를 둔다 — 수락/거절 액션은 없음(읽기 전용 감독, 발송자 회수는 SCR-ACCOUNT-03에 있음). **모바일**(`SCR-ACCOUNT-04-M`, 이미 존재)은 변경하지 않는다 — 초대받은 사용자 본인의 수락/거절 흐름 그대로. 이 화면은 PC/모바일이 같은 기능의 레이아웃 변형이라는 이 프로젝트의 일반 관례(`SCR-COMMON-01`/`-M`, `SCR-NOTIF-01`/`-01-M` 등)의 **유일한 예외**다 — 향후 점검자가 C11류 "모바일 변형=동일 기능" 가정으로 혼동하지 않도록 이 ADR과 화면설계명세서에 명시한다.
5. **SCR-ACCOUNT-05**: 변경 없음.
6. **신규 SCR-ACCOUNT-06 "사용자 계정 관리"**: `SYS_ADMIN` 전용, ADR-0115 PC 표준 셸. 조회조건(사용자ID·사용자이름·휴대폰번호)과 "조회" 버튼. 신규 API `GET /users`(검색). 이 화면은 기존 FR로 커버되지 않아 PRD에 신규 FR(`FR-AUTH-29`, MVP-Core)을 추가하고 이 ADR을 근거로 인용한다(PRD v1.22).

### 결정 이유

- 결정 2(데이터 범위로 자가관리/전역관리 구분)는 ADR-0031/0040/0041이 이미 정의한 "역할×데이터범위 교집합" 모델을 그대로 재사용한다 — 같은 화면 안에서 보이는 범위만 달라지는 것은 ADR-0019(화면별 권한 상세 모델)·ADR-0031의 효과적 권한 모델이 원래 의도한 동작이며, 새 Permission 코드나 화면을 따로 만드는 비용을 피한다.
- 결정 3(UX 2단계, DB 1단계)은 ADR-0115 셸이 이미 "목록 헤더 생성 버튼→상세패널에 빈 양식→패널의 저장 버튼이 실제 제출"이라는 2클릭 패턴을 모든 전환 화면(SCR-NOTIF-01, SCR-AUTHROLE-01 등)에서 쓰고 있어, 새 DB 상태 없이 사용자가 말한 "생성→보내기" 체감을 그대로 만족시킨다. 새 상태값(DRAFT)을 추가하면 `farm_business_invitation` 테이블과 만료 계산(`expires_at = invited_at + 6일`, ADR-0072)에 손을 대야 해 범위가 커진다.
- 결정 4(PC/모바일 용도 분리)는 사용자가 명시적으로 "같은 ID 아래 분리"를 선택했다. 이 프로젝트의 기존 관례(레이아웃만 다른 PC/모바일 변형)와 다르다는 점을 숨기지 않고 기록해, 향후 두 화면을 같은 기능으로 오인한 리뷰·점검이 나오지 않게 한다.
- 결정 6(신규 FR)은 CLAUDE.md의 "모든 결정은 ADR/BMD에만 있다"·"하위 문서는 ADR/BMD를 인용"을 따른 것이다. PRD(FR)는 ADR의 하위 문서이므로, 이 ADR을 근거로 PRD에 새 FR을 추가하는 순서(ADR 먼저 → PRD → API/화면)를 그대로 지켰다.

### 영향

- 화면설계명세서 Core가 v1.28로 올라가고, API명세 Core에 `GET /farm-businesses`(목록·검색, 데이터 범위로 자동 필터)·`GET /users`(검색) 2개 엔드포인트가 신설된다(v1.20).
- PRD가 v1.22로 올라가고 FR 총계가 162건→163건(MVP-Core 126→127건)으로 바뀐다. 이 과정에서 PRD §5 "합계" 문단이 실제로는 v1.19~v1.21에서 이미 151건→162건으로 늘었는데도 문단 자체는 "151건"에 머물러 있던 기존 오류(설계 문서 전수점검, 2026-10-17 보고 항목과는 별개로 이번 편집 중 발견)를 163건으로 바로잡으며 함께 고친다.
- `SCR-ACCOUNT-02` 화면ID가 사라지므로, 이 ID를 직접 가리키는 과거 참조(와이어프레임 `navLinks`, 문서 각주)는 모두 `SCR-ACCOUNT-01`로 바꾼다.
- 영향받는 화면이 많아(COMMON-01, ACCOUNT-01~04, 신규 ACCOUNT-06) `design_check.py`/`role_check.py`의 버전 상수를 이번에도 올려 재실행한다.

### 관련 소스 갱신

- [x] 요구사항 또는 PRD — `영농경영플랫폼_요구사항정의서_v1.22.docx`(FR-AUTH-29 신설, §5 합계·DOM-19 커버리지 갱신)
- [ ] 데이터 모델·데이터 사전 — 변경 없음(신규 DDL 없음)
- [x] API·화면 문서 — `영농경영플랫폼_API명세_MVP-Core_v1.20.md`, `영농경영플랫폼_화면설계명세서_MVP-Core_v1.28.docx`
- [x] 설정·코드 — Artifact 와이어프레임(SCR-COMMON-01, SCR-ACCOUNT-01~04, SCR-ACCOUNT-06 신규)
- [ ] 테스트 — TBD

### 검증 방법

- `design_check.py`/`role_check.py`를 v1.28/v1.20/v1.22 기준으로 재실행해 C1~C15 통과 유지 및 신규 화면(ACCOUNT-06)·신규 FR(FR-AUTH-29)·신규 API(GET /farm-businesses, GET /users) 추적성 확인.
- Artifact 와이어프레임 6개를 `render.js`로 정적 렌더 검증(오류 0건) 후 publish, 재조회로 라이브 상태 확인.

## ADR-0118. Design Token v1.0 — 브랜드 색상·Spacing·Radius·Shadow·Typography·Component Height·Touch Target·Z-index 체계 확정

- **상태**: Partially Superseded by ADR-0119 (결정5 Typography만 — 수치가 24/17/14/13/12/11px 체계로 개정됨. 나머지 결정 1~4·6·7은 그대로 유효)
- **일자**: 2026-10-27
- **관련 ADR/BMD**: ADR-0111(UI 컴포넌트·패턴 표준, 3층 구조의 토큰 레이어를 이번에 구체화), ADR-0115(PC 표준 셸이 이번 토큰을 적용받는 1순위 대상)

### 문맥

사용자가 지시한 1단계 코드 기준 UI/CSS 분석(2026-10-27, 모든 와이어프레임 HTML을 읽기 전용으로 점검) 결과, 다음이 라이브 코드에서 확인됐다:

- PC 템플릿(`_TemplatePC_v2`, `_TemplatePC_v3`, `_TemplateTabbedSplit_v1`, 47개 화면)은 Primary `#2F5FE3`(블루)·`'Noto Sans KR'` 체계, 모바일 템플릿(`_TemplateMobile_v2`, 13개 화면)은 Primary `#4B7B5B`(그린)·`'IBM Plex Sans'` 체계로, **같은 서비스 안에 서로 다른 두 디자인 시스템이 공존**한다.
- 색상·폰트크기·radius·spacing이 전부 리터럴 인라인 값이고 CSS 변수가 0건이라, 지금까지 이 프로젝트에서 색상을 한 번 바꿀 때마다(예: 2026-10-17 CSS 토큰 재적용) 수십 곳을 일일이 문자열 치환해야 했다.
- "위험 Action"을 구분하는 Danger 색상 토큰이 어느 템플릿에도 없다.

사용자가 이어서 "1단계 분석결과를 기준으로 Design Token v1.0을 설계해줘"를 지시하며 브랜드 방향(전문적·신뢰감·차분함·농업 친화적·데이터 중심·B2B SaaS·장시간 업무 비피로)과 색상 축(Primary=Deep Forest Green, Neutral=Gray/Slate, Blue=링크/정보/보조 강조로 제한)·13개 색상 카테고리·Spacing/Radius/Shadow/Typography/Component Height/Touch Target/Z-index 구조를 직접 지정했다. 이 ADR은 그 지시를 토큰 값으로 확정한 결과이며, **아직 어떤 템플릿·화면에도 적용하지 않은 2단계 전 단계 산출물**이다(사용자 지시: "아직 개별 화면은 수정하지 마").

### 결정

1. **Primary(Brand)**: Deep Forest Green 계열을 `--color-primary`(#1E5631)로 확정. 기존 PC Primary `#2F5FE3`(블루)는 폐기하지 않고 **`--color-info`로 격하 재사용**한다(사용자가 예시로 든 매핑과 동일 방향). 기존 모바일 Primary `#4B7B5B`(그린)는 Deep Forest Green 패밀리에 흡수되되 더 어둡고 채도 낮은 `#1E5631`로 교체한다(브랜드 방향 "차분함"에 더 맞음, `#4B7B5B`는 보류 후보로 남김).
2. **Neutral**: 기존 PC 템플릿이 이미 쓰던 슬레이트 계열(`#F3F4F6`/`#E2E5EA`/`#9CA3AF`/`#6B7280`/`#374151`/`#1B2430` 등)을 그대로 50~900 스케일로 승격한다 — 새 색을 발명하지 않고 기존 값에 이름만 부여해, 적용 시 시각적 충격을 최소화한다.
3. **Success/Info/Warning/Danger**: Success는 기존 PC 상태배지의 teal(`#0F766E`)을 재사용(Primary와 혼동되지 않게 Primary와 다른 색상군 유지). Info는 결정 1의 구 Primary 블루를 재사용. Warning은 기존 amber(`#B45309`)를 그대로 유지(이미 적절). **Danger는 기존에 없었으므로 신규 지정**(`#B91C1C`, 기존 REJECTED/FAILED 상태에 산발적으로 쓰이던 적색 계열 중 하나를 대표값으로 승격).
4. **Background/Surface**: 앱 배경을 기존 `#F4F6FB`(차가운 블루 그레이)에서 **`#F5F7F5`(아주 옅은 그린 그레이)로 미세 조정** — "농업 친화적" 방향을 해치지 않는 범위에서, 톤 자체를 바꾸지 않고 색조만 그린 계열로 기울인다.
5. **Typography**: 9개 역할(Display/Page Title/Section Title/Body/Table/Label/Helper/Caption/KPI) 각각에 size/weight/line-height를 지정하고, 기존에 화면마다 달랐던 값(예: Page Title이 v2는 20px, v3는 19px)을 **하나로 통일**한다. Body/Table 글자 크기를 기존 11~12.5px대에서 13px/12.5px로 소폭 키운다("장시간 업무에도 피로하지 않음" 원칙 반영).
6. **Spacing/Radius/Shadow/Component Height/Touch Target/Z-index**: 사용자가 지정한 스케일(Spacing 4/8/12/16/20/24/32/40, Radius sm/md/lg/pill, Shadow sm/md)을 그대로 토큰화한다. Touch Target은 기존 문서에 반복 등장하는 "모바일 버튼 44px 이상" 관례를 `--touch-target-mobile: 44px`로 그대로 승격하고, PC는 `--touch-target-pc: 32px`로 신규 지정한다. Z-index는 Header<Navigation<Dropdown<Drawer<Modal<Toast<Tooltip 순으로 100 단위 간격을 둔다(Toast가 Modal 위, Tooltip이 전체 최상단).
7. **적용 범위**: 이 ADR은 토큰 정의만 확정한다. 템플릿(`_TemplatePC_v2/v3`, `_TemplateTabbedSplit_v1`, `_TemplateMobile_v2`) 리스타일과 화면 와이어프레임 반영은 별도 승인을 받는 후속 단계(2단계)에서 진행한다 — 1차 분석 보고서의 "다음 단계 수정 순서" E안과 동일한 순서를 따른다.

### 결정 이유

- 기존 값을 최대한 재사용(Neutral 전체, Success의 teal, Warning의 amber, Info로 격하된 구 Primary 블루)한 것은 ADR 밖 UI/UX 원칙("전면 재작성 전 영향도 분석", "기존 업무기능·API·Permission·Workflow 훼손 금지")과 같은 정신으로, 색상 교체의 범위를 "브랜드 Primary와 Danger 신설"로 좁혀 리스크를 줄인다.
- CSS 변수 도입은 1단계 분석에서 찾은 가장 큰 구조적 문제(인라인 스타일 100%, 토큰 0건)에 대한 직접적인 해결책이며, 향후 색상을 다시 바꿀 때 수십 곳 문자열 치환을 반복하지 않게 한다.
- Danger 토큰 신설은 1단계 분석의 "위험 Action이 시각적으로 구분되지 않음" 문제를 해소하기 위한 최소 추가다.

### 영향

- `docs/design/ui/design-tokens.css` 신규 파일. 아직 어떤 템플릿도 이 파일을 참조하지 않는다(2단계에서 템플릿 `<style>` 블록에 이식).
- 화면 와이어프레임(57개 .dc.html)·화면설계명세서·API명세는 이번 ADR로 전혀 바뀌지 않는다.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음
- [ ] 데이터 모델·데이터 사전 — 해당 없음
- [ ] API·화면 문서 — 해당 없음(2단계에서 처리)
- [x] 설정·코드 — `docs/design/ui/design-tokens.css`(신규)
- [ ] 테스트 — 해당 없음

### 검증 방법

- 토큰 정의표·마이그레이션 매핑표를 사용자가 직접 검토해 승인.
- 2단계(템플릿 적용) 진행 시 `render.js` 정적 렌더로 색상·크기 회귀가 없는지 화면별 확인.

## ADR-0119. Typography Foundation v1.0 — 타이포그래피 역할 수치 확정 및 Reset/Visual Foundation 기초 규칙

- **상태**: Accepted (2026-11-02 사용자 일괄 승인)
- **일자**: 2026-10-28
- **관련 ADR/BMD**: ADR-0118(결정5 Typography 수치를 이 ADR이 개정), ADR-0111(UI 컴포넌트·패턴 표준)

### 문맥

사용자가 ADR-0118의 Typography 수치(Page Title 20px, KPI 20px 등)를 다시 검토해, 더 큰 체계(Page Title ~24px, Section Title 16~18px, Body 14px, Table 13~14px, Label 12~13px, Helper 11~12px, KPI 24~28px)와 "9~11px대 텍스트는 특별한 경우가 아니면 제거"를 지시했다. 이어서 "Typography Foundation과 기본 Visual Foundation을 구현해줘"라고 지시하며, 이번 단계에서는 화면 Layout·업무 기능을 바꾸지 않고 다음만 개선하도록 범위를 명시했다: Font Family, Page Title, Section Title, Body, Table, Label, Helper, Error, KPI Number, Link, Caption, 그리고 line-height·font-weight·letter-spacing·contrast·disabled·placeholder·장문 ellipsis·tooltip 적용기준.

사용자는 결과물을 `src/styles/{tokens.css, reset.css, typography.css}`로 분리해 달라고 요청했다. 이 저장소에는 아직 `src/` 트리가 없다(ADR-0009, 구현 단계 전) — 파일명·분리 구조는 그대로 따르되, 실제 경로는 `docs/design/ui/styles/`에 둔다. 구현 단계 진입 시 이름을 바꾸지 않고 `src/styles/`로 옮기면 된다.

### 결정

1. **Typography 역할별 최종 수치**(ADR-0118 결정5를 아래 값으로 개정):

   | 역할 | Size | Weight | Line-height | Letter-spacing | 비고 |
   |---|---|---|---|---|---|
   | Page Title | 24px | 700 | 1.3 | -0.01em | 기존 v2(20px)·v3(19px) 불일치를 통일 |
   | Section Title | 17px | 700 | 1.4 | -0.005em | 목록/상세 패널 헤더(`listCaption`/`detailTitle`)에 적용 — 기존엔 10.5px mono 캡션으로 과소 표현돼 있었음 |
   | Body | 14px | 400 | 1.6 | 0 | 설명문·안내문·일반 입력값 표시 |
   | Table | 13px | 400(헤더는 600) | 1.45 | 0 | 목록 열 헤더·행 셀 |
   | Label | 12px | 600 | 1.3 | 0 | 필드 라벨, 필터 라벨, KPI 라벨 |
   | Helper | 11px | 400 | 1.35 | 0 | 필드 아래 규칙 설명, KPI 보조문구, action notes |
   | Error | 11px | 500 | 1.35 | 0 | Helper와 같은 크기, 색(Danger)과 weight로만 구분 — 크기로 "소리치지" 않음 |
   | KPI Number | 26px | 700 | 1.2 | -0.01em | 24~28px 중간값 |
   | Link | 14px | 500 | 1.5 | 0 | Body와 같은 크기, 색(Info)·밑줄(hover)로 구분 |
   | Caption | 11px | 500 | 1.3 | 0.02em | **9~10.5px대를 대체하는 유일한 "허용된 최소 텍스트"** — CMP ID 배지, 디자인 모드 뱃지 등 개발 메타정보 전용. 11px보다 더 작은 값은 이제 템플릿에 두지 않는다 |

2. **Reset/Visual Foundation 기초 규칙**: `box-sizing: border-box` 전역 적용, 브라우저 기본 마진 제거, `:focus-visible` 키보드 포커스 링(Primary border 색) 전역 적용, placeholder는 항상 muted 색·이탤릭 미사용, disabled 컨트롤은 대비 기준 예외(WCAG 1.4.3 disabled 예외 적용, 의도적으로 낮은 대비 유지).
3. **Ellipsis 적용 기준**: 표 셀·네비게이션 라벨·브레드크럼처럼 "한 줄로 고정된" 요소에만 `.text-ellipsis`를 적용한다. Helper/규칙 설명처럼 줄바꿈이 필요한 텍스트에는 적용하지 않는다.
4. **Tooltip 적용 기준**: (1) ellipsis로 잘린 텍스트의 전체 내용을 보여줄 때, (2) 아이콘만 있고 보이는 라벨이 없는 버튼의 이름을 보여줄 때만 사용한다. 비활성 사유처럼 업무상 항상 보여야 하는 안내는 호버 전용인 tooltip 대신 기존의 항상-보이는 `.text-helper`/`.text-error` 인라인 문구를 그대로 쓴다(툴팁은 키보드·터치 접근성이 없기 때문— 기존 ADR-0019/0057 "비활성 사유 인라인 표시" 원칙과 충돌하지 않게 범위를 좁혔다).
5. **파일 분리**: `tokens.css`(변수) → `reset.css`(브라우저 기본값 정리) → `typography.css`(11개 역할 클래스 + ellipsis + disabled + tooltip 틀) 순서로 로드. 경로는 `docs/design/ui/styles/`(구현 단계에서 `src/styles/`로 이름 그대로 이전).
6. **템플릿 적용 범위**: 4개 라이브 템플릿(`_TemplatePC_v2`, `_TemplatePC_v3`, `_TemplateTabbedSplit_v1`, `_TemplateMobile_v2`)에 아래를 적용한다 — **색상·레이아웃·spacing·radius·업무 기능은 건드리지 않는다**(ADR-0118 결정 7·사용자의 "UI/UX 고도화 15원칙" 범위 유지):
   - 폰트 패밀리 통일: 모바일 템플릿의 `'IBM Plex Sans'` → `'Noto Sans KR'`(PC와 동일)
   - 위 표의 역할별 수치를 각 템플릿의 대응 요소에 적용(페이지 제목, 목록/상세 패널 헤더, KPI 값/라벨, 필드 라벨/규칙설명, 테이블 헤더/셀, 비활성 사유 문구 등)
   - 9px/9.5px/10px/10.5px로 남아있던 요소는 Caption(11px) 또는 Label(12px)로 올림(원칙: "9~11px대는 특별한 경우가 아니면 제거", Caption 11px가 그 "특별한 경우"의 유일한 자리)

### 결정 이유

- Section Title을 목록/상세 패널 헤더에 적용한 것은 기존에 그 역할이 10.5px mono 캡션으로 과소 표현돼 있었기 때문이다. B2B SaaS의 "전문적·신뢰감" 방향에는 패널 제목이 지금보다 또렷해야 한다.
- Error를 Helper와 같은 크기로 둔 것은 "에러라고 글자를 키우면 화면이 들썩인다"는 B2B 데이터 화면의 일반적 관행을 따른 것 — 색과 weight만으로 충분히 구분된다.
- Tooltip을 좁게 정의한 것은 이 프로젝트가 이미 ADR-0019/0057에서 "비활성 사유는 항상 보이는 인라인 문구"로 정했기 때문 — 툴팁으로 대체하면 접근성이 후퇴한다.

### 영향

- `docs/design/ui/styles/tokens.css`, `reset.css`, `typography.css` 신규. `docs/design/ui/design-tokens.css`(ADR-0118)는 색상/spacing/radius 등은 그대로 유효하고 Typography 섹션만 이 파일들의 `tokens.css`가 최신판이다(원본은 이력 보존용으로 남김).
- 4개 라이브 템플릿의 폰트·크기만 바뀐다. 57개 화면 전부가 이 템플릿을 통해 간접 영향을 받지만, 화면별 `.dc.html` 데이터 파일은 한 글자도 바뀌지 않는다.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음
- [ ] 데이터 모델·데이터 사전 — 해당 없음
- [ ] API·화면 문서 — 해당 없음
- [x] 설정·코드 — `docs/design/ui/styles/*.css`(신규), Artifact 라이브 템플릿 4개
- [ ] 테스트 — 해당 없음

### 검증 방법

- `render.js`로 4개 템플릿을 쓰는 대표 화면을 정적 렌더해 `undefined`/`{{`/`NaN` 없음 확인.
- Artifact publish 후 재조회로 라이브 상태가 의도한 내용과 일치하는지 확인(이 세션에서 반복된 "조용한 되돌림" 위험 때문에 매번 재확인).

## ADR-0120. 색상 적용 — PC 블루→Deep Forest Green Primary 전환, 모바일 중립색·Primary 통일

- **상태**: Accepted (2026-11-02 사용자 일괄 승인)
- **일자**: 2026-10-28
- **관련 ADR/BMD**: ADR-0118(Primary·Success·Info·Warning·Danger·Neutral·Background 색상 값을 이 ADR이 실제로 적용), ADR-0119(Typography Foundation, 같은 4개 라이브 템플릿)

### 문맥

ADR-0118은 색상 토큰 값을 정의했지만 결정 7에 따라 템플릿 적용은 별도 승인 후로 미뤄 두었다. 사용자가 Typography Foundation(ADR-0119) 결과를 승인하며 "다음 단계를 진행해줘"라고 지시했다 — ADR-0118이 제시한 적용 우선순위 1·2번(PC 템플릿 3종 블루→그린, 모바일 템플릿 그린(구)→그린(신규)+중립색 통일)에 해당한다.

### 결정

1. **Primary 적용**: 4개 라이브 템플릿에서 브랜드 Primary로 쓰이던 모든 지점을 `#1E5631`(Deep Forest Green)로 교체했다 — 목록 헤더 버튼("+등록"), 필터 "조회" 버튼, 상세패널 Primary 액션 버튼, 선택된 라디오/칩/옵션, 역할 미리보기 활성 버튼, 좌측 사이드바 활성 리프, 탭 활성 밑줄(TabbedSplit), 모바일 앱바 배경·Primary 버튼·스테퍼 +/-·스위치 on. 대상: PC(기존 `#2F5FE3`), 모바일(기존 `#4B7B5B`).
2. **선택 상태 배경**: 목록 선택행·사이드바 활성 배경을 기존 옅은 블루(`#EFF6FF`)에서 `--color-primary-subtle`(`#E8F2EC`, 옅은 그린)로 교체했다.
3. **Success/Danger/Warning 경계색 정리**: PC v2의 STATUS 배지 중 Success류(확정/승인/수확/정산/완료)의 border를 기존 블루(`#2F5FE3`)에서 `--color-success-border`(`#99D8CE`)로, Danger류(반려/실패)의 border를 기존 `#DC2626`에서 `--color-danger-border`(`#FCA5A5`)로, Delayed의 border를 `#D97706`에서 `--color-warning-border`(`#FBD9A5`)로 맞췄다 — 이미 text color는 teal/red/amber로 맞는 상태였는데 border만 구 Primary 블루 계열이 남아 있던 것을 발견해 함께 정리했다. In-progress(Info, 파란 border 유지)·승인대기/오프라인/동기화/빈상태 배너는 이미 ADR-0118의 Info/Warning/Danger/Neutral 토큰과 정확히 일치해 변경하지 않았다.
4. **모바일 중립색·Primary 어휘 통일**: 모바일 템플릿의 구 베이지 계열 중립색(`#D8D5CE`→`#E2E5EA`, `#F0EEE7`→`#F3F4F6`, `#1F2422`→`#1B2430`, `#4B554F`/`#6B7370`→`#6B7280`, `#9AA09C`→`#9CA3AF`)을 PC와 같은 중립 램프로 교체했다. 모바일의 allocation 합계 색(`#EAF2EC`/`#2F6B45`·`#FBEDEA`/`#8A3B2F`)도 PC와 같은 Success/Danger 토큰(`#E6F7F5`/`#0F766E`·`#FEE2E2`/`#B91C1C`)으로 맞췄다. 앱 배경은 `#F7F6F3`→`#F5F7F5`로 PC와 통일.
5. **Link 색 통일**: 모바일의 `a{color:#4B7B5B}`(구 Primary)를 PC와 동일한 `--color-info`(`#2F5FE3`)로 바꿨다 — ADR-0119가 이미 정한 "Link = Info 블루" 규칙을 모바일에도 그대로 적용한 것으로, 새 결정이 아니라 누락 보완이다.
6. **적용 범위**: 색상만 바꿨다. 레이아웃·spacing·radius·폰트·업무 기능·화면 데이터 파일은 전혀 건드리지 않았다.
7. **남은 과제(이번 범위 밖)**: Danger 버튼의 실제 적용(어떤 액션이 "위험 Action"인지 화면별 분류, 57개 화면 데이터 작업), v3 상세패널 상태배지 복원, 인라인→클래스 추출, 반응형 미디어쿼리 — ADR-0118 적용 우선순위 3~5번에 해당하며 다음 단계로 남긴다.

### 결정 이유

- Success/Danger/Warning 텍스트색은 이미 올바른데 border만 구 Primary 블루였던 것은, 과거 restyle 작업이 "브랜드 Primary였던 블루"를 일괄 치환하면서 의미상 Success/Danger 보더까지 같이 블루로 끌려갔던 흔적이다 — 이번에 발견해 의미에 맞는 토큰으로 되돌렸다.
- 모바일의 중립색을 PC와 다른 베이지 계열로 그대로 두면 "하나의 디자인 시스템"이라는 이번 작업 전체의 목적이 무색해지므로, Primary뿐 아니라 중립 램프까지 함께 정리했다.

### 영향

- 4개 라이브 템플릿의 색상만 변경. 57개 화면(60개 와이어프레임 파일)이 간접 영향을 받으며, 화면별 데이터 파일은 그대로다.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음
- [ ] 데이터 모델·데이터 사전 — 해당 없음
- [ ] API·화면 문서 — 해당 없음
- [x] 설정·코드 — Artifact 라이브 템플릿 4개
- [ ] 테스트 — 해당 없음

### 검증 방법

- `render.js`로 4개 템플릿·14개 대표 화면 정적 렌더, 오류 0건 확인.
- Artifact publish 후 재조회로 라이브 상태 확인(`#1E5631` 등 신규 토큰 반영 확인).

## ADR-0121. Danger 버튼 자동 적용 — 라벨 키워드 기반 위험 Action 감지

- **상태**: Accepted (2026-11-02 사용자 일괄 승인)
- **일자**: 2026-10-28
- **관련 ADR/BMD**: ADR-0118(Danger 토큰 값), ADR-0120(색상 적용), ADR-0057·ADR-0061(행 단위 Action·취소 명칭 표준)

### 문맥

"UI/UX 고도화 15원칙"(사용자 지시, 2026-10-27) 원칙 9는 "위험한 Action은 일반 Action과 시각적으로 구분한다"이고, 1단계 분석(같은 날)에서 "Danger 색상 토큰이 어느 템플릿에도 없다"는 문제를 찾았다. ADR-0118이 `--color-danger` 값을 정의했지만 적용은 뒤로 미뤘다("적용 우선순위 3"). 사용자가 "순차적으로 진행해줘"라고 지시해 이번 ADR에서 그 3번째 단계를 진행한다.

### 결정

1. **라벨 키워드로 위험 Action을 자동 판별한다**: `/취소|반려|회수|중단|종료|폐기|거절|철회/` 정규식을 버튼 라벨에 적용한다. 화면 데이터 파일(57개)에 `danger: true` 같은 새 플래그를 추가하지 않고, **4개 라이브 템플릿의 렌더링 로직에만** 이 판별을 넣었다 — 원칙7("버튼은 업무 결과를 표현한다")에 따라 이미 라벨 자체가 "취소/반려/회수/중단/종료/폐기" 같은 업무 결과를 담고 있어, 별도 데이터 변경 없이 라벨만으로 판별이 가능하다.
2. **시각 규칙**: 위험 Action이면서 `primary:false`(보조 버튼)이면 흰 배경 + 빨간 보더(`--color-danger-border` #FCA5A5) + 빨간 글자(`--color-danger` #B91C1C) — 기존 Secondary와 같은 시각적 무게, 색만 다르다. 위험 Action이면서 `primary:true`(그 패널의 주 액션)이면 빨간 배경(#B91C1C) + 흰 글자 — 기존 Primary(그린 채움)와 같은 무게, 색만 다르다. 즉 Danger는 Primary/Secondary와 독립된 축이 아니라 "같은 무게에 색만 바꾸는" 오버레이로 구현했다.
3. **적용 지점**: `_TemplatePC_v3`/`_TemplateTabbedSplit_v1`의 상세패널 `detailActions`, `_TemplatePC_v2`의 페이지 버튼(`buttons`)과 테이블 행 주 Action(`actionsForRow`), `_TemplateMobile_v2`의 하단 Primary 버튼(`primaryActionLabel`) — 라벨이 있는 모든 버튼 렌더 지점에 동일 정규식을 적용했다.
4. **범위 밖으로 둔 것**: "정식 계정 전환"처럼 되돌릴 수 없지만 취소/반려류 단어를 쓰지 않는 "전환형" 액션은 이번 키워드에 포함하지 않았다 — 판단이 더 필요해 별도 검토로 남긴다. v2의 "더보기 N ▾" 축약 버튼 내부(툴팁 텍스트)에 있는 위험 Action은 개별 버튼으로 노출되지 않아 색을 못 바꾼다(기존 ADR-0057 "더보기" 축약 구조의 한계, 이번 범위에서 재구조화하지 않음).

### 결정 이유

- 라벨 키워드 판별은 57개 화면 데이터를 건드리지 않고 템플릿 4개만 바꿔 영향 범위를 최소화한다 — "전면 재작성 전 영향도 분석" 원칙에 따른 선택.
- Danger를 Primary/Secondary의 색 오버레이로 구현해, 레이아웃(버튼 크기·배치)은 전혀 바뀌지 않는다.

### 영향

- 4개 라이브 템플릿만 변경. "초대 취소"(비Primary→빨간 아웃라인), "역할 회수"(Primary→빨간 채움), "사용 종료"(비Primary→빨간 아웃라인) 등 기존에 이미 있던 버튼 라벨들이 자동으로 Danger 색을 받는다. 화면 데이터 파일은 한 글자도 바뀌지 않았다.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음
- [ ] 데이터 모델·데이터 사전 — 해당 없음
- [ ] API·화면 문서 — 해당 없음
- [x] 설정·코드 — Artifact 라이브 템플릿 4개
- [ ] 테스트 — 해당 없음

### 검증 방법

- `render.js`로 SCR-FIELD-01("사용 종료", 비Primary)·SCR-AUTHROLE-01("역할 회수", Primary)·SCR-ACCOUNT-03("초대 취소", 비Primary) 3개 화면을 직접 렌더해 버튼 태그의 `border`/`background`/`color` 값을 확인 — 의도한 대로(아웃라인 적색 2건, 채움 적색 1건) 나옴을 확인.

## ADR-0122. v3/TabbedSplit 상태배지 복원 + 인라인 스타일 → 타이포그래피 클래스 추출(대표 패턴)

- **상태**: Accepted (2026-11-02 사용자 일괄 승인)
- **일자**: 2026-10-28
- **관련 ADR/BMD**: ADR-0118(적용 우선순위 2·4), ADR-0119(Typography Foundation 클래스 체계), ADR-0120(색상 토큰), ADR-0121(Danger 버튼)

### 문맥

사용자가 "순차적으로 진행해줘"라고 지시해, ADR-0118이 정한 적용 우선순위의 남은 두 항목을 이어서 진행한다: (1) 1단계 분석에서 찾은 "ADR-0115 전환 28개 화면에 상태 배지가 없어졌다"는 손실, (2) "인라인 스타일 100%, 재사용 클래스 0개" 문제.

### 결정

1. **상태배지 복원(`_TemplatePC_v3`, `_TemplateTabbedSplit_v1`)**: 상세패널 필드 중 라벨이 "...상태"로 끝나는 필드(예: "상태", "검증 상태")를 감지해, 기존 일반 회색 박스 대신 아이콘+색이 있는 배지(pill)로 렌더링한다. 상태 **값 텍스트**(예: "확정", "반려", "진행", "지연", 그 외는 중립)를 키워드로 매핑해 Success/Danger/Info/Warning/Neutral 색을 고른다. 화면 데이터 파일은 바꾸지 않고 템플릿 로직에만 판별 규칙을 추가했다 — ADR-0121(Danger 버튼)과 같은 "라벨/값 텍스트 키워드 판별" 방식이다.
2. **타이포그래피 클래스 추출(4개 템플릿)**: 각 템플릿의 `<style>` 블록에 `.text-page-title`, `.text-section-title`(v3/TabbedSplit), `.text-body`, `.text-label`, `.text-helper`(모바일은 페이지 제목만 `.text-page-title-m`로 별도, ADR-0119가 이미 정한 모바일 전용 19px 유지)를 추가하고, 페이지 제목·섹션 제목(목록/상세 패널 헤더)·설명문(purpose)·필터/필드 라벨·규칙(rule) 텍스트의 인라인 스타일을 이 클래스로 교체했다. **클래스의 값은 교체 전 인라인 값과 완전히 동일하다** — 시각적으로 한 픽셀도 바뀌지 않는다(렌더 결과로 직접 확인).
3. **범위**: 이번 추출은 "가장 반복이 많은 대표 패턴"(제목·라벨·본문·헬퍼 텍스트)에 한정했다. 버튼/카드/배지처럼 색이 런타임 JS로 계산되는 요소는 추출하지 않았다(클래스 하나로 여러 상태색을 표현하려면 modifier 클래스 체계가 더 필요해, 이번 범위를 넘는다).

### 결정 이유

- 상태배지를 라벨/값 키워드로 판별한 것은 ADR-0121과 같은 패턴을 재사용해 설계 일관성을 유지하고, 57개 화면 데이터를 건드리지 않는 선에서 가장 낮은 리스크로 기능을 복원하는 방법이다.
- 클래스 추출을 "대표 패턴"으로 한정한 것은, 전수 추출 시 버튼류의 동적 색상 로직을 modifier 클래스로 재설계해야 해 이번 "순차 진행"의 범위(시각적 동일성 유지)를 넘어서기 때문이다 — 전수 추출은 별도 과제로 남긴다.

### 영향

- 4개 라이브 템플릿만 변경. 57개 화면(60개 와이어프레임 파일)이 간접 영향을 받으며 화면 데이터 파일은 그대로다. 시각적 변화는 상태배지(28개 v3/TabbedSplit 화면 중 "상태"류 필드가 있는 화면에서 회색 박스→색 배지)뿐이고, 클래스 추출 자체는 눈에 보이는 변화가 없다.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음
- [ ] 데이터 모델·데이터 사전 — 해당 없음
- [ ] API·화면 문서 — 해당 없음
- [x] 설정·코드 — Artifact 라이브 템플릿 4개
- [ ] 테스트 — 해당 없음

### 검증 방법

- `render.js`로 14개 대표 화면 재검증(오류 0건). 상태배지는 SCR-CYCLE-01("계획"→중립)·SCR-ACCOUNT-03("대기"→중립) 렌더 결과로 직접 확인, 키워드 매핑은 node로 10개 샘플 값에 대해 단위 테스트.
- 클래스 추출은 교체 전/후 인라인 값이 동일한지 렌더 결과로 직접 대조(SCR-FIELD-01 페이지 제목 등).
- Artifact publish 후 재조회로 라이브 상태 확인.

## ADR-0123. Button Component System v1.0 — Weight×Intent×Size 체계 확정

- **상태**: Accepted (2026-11-02 사용자 일괄 승인)
- **일자**: 2026-10-28
- **관련 ADR/BMD**: ADR-0111(UI 컴포넌트 카탈로그 3층 구조), ADR-0118(Component Height·Touch Target 토큰), ADR-0120(색상), ADR-0121(Danger 자동 감지, 이 ADR이 그 로직을 일반화), ADR-0122(클래스 추출의 다음 단계)

### 문맥

지금까지 버튼 스타일(Primary/Secondary 구분, ADR-0121의 Danger 감지)은 4개 템플릿에 거의 동일한 JS 분기 로직이 복붙된 상태였고, 컴포넌트 카탈로그(ADR-0111)에 독립된 버튼 항목이 없었다. 사용자가 "공통 Button Component System"을 구현하도록 지시했다. Phase 1(명세 확정)부터 Phase 6(검증)까지 순서대로 진행한다.

### 결정

**1. 축 체계: Weight × Intent × Size (3축)**

버튼을 "Primary/Secondary/Danger 3개의 나열된 Variant"로 보지 않고, **독립된 두 축의 조합**으로 재정의한다 — 이미 ADR-0121이 암묵적으로 구현한 방식을 공식화한 것이다.

- **Weight**(무게, 그 패널/화면에서 이 버튼이 주 Action인지): `filled`(채움, 기존 `primary:true`) / `outline`(윤곽, 기존 `primary:false`)
- **Intent**(의도, 업무 결과가 되돌릴 수 있는지): `neutral`(기본) / `danger`(ADR-0121의 키워드 판별 그대로: 취소/반려/회수/중단/종료/폐기/거절/철회)
- **Size**: `sm`(28px) / `md`(36px) / `lg`(44px) — ADR-0118의 `--height-sm/md/lg` 토큰을 처음으로 실제 적용

2×2 조합: `filled+neutral`=기존 Primary(그린 채움), `outline+neutral`=기존 Secondary(흰 배경+회색 보더, "초기화"도 이것), `filled+danger`=ADR-0121의 "역할 회수"류(빨간 채움), `outline+danger`=ADR-0121의 "사용 종료"류(빨간 아웃라인). **별도의 Tertiary Variant는 두지 않는다** — "초기화" 버튼을 검토한 결과 이미 `outline+neutral`과 시각적으로 동일해 새 분류가 필요 없었다.

**2. Size 매핑**

| Size | Height | Padding | Font | Radius | 적용 위치 |
|---|---|---|---|---|---|
| `sm` | 28px | 0 11px | 11px/600 | 6px | 상세패널 Action 버튼, 목록 헤더 "+등록", 아이콘 전용 버튼(사이드바 접기 등은 `md`) |
| `md` | 36px | 0 16px | 12px/600 | 6px | 필터 "조회"/"초기화", v2 페이지 레벨 버튼(COMPLEX_FORM 저장 등) |
| `lg` | 44px | 0 20px | 16px/700 | 10px | 모바일 하단 Primary CTA(기존 48px/14px padding에서 토큰값 44px로 맞춤 — 시각적으로 거의 동일, 터치타깃 토큰과 정확히 일치시키는 의도적 조정) |

**3. State: Default / Hover / Active / Disabled / Loading**

- Hover/Active는 실제 CSS `:hover`/`:active` 가상 클래스로 구현한다(지금까지 이 프로젝트의 인라인 스타일 방식에서 처음 — 가상 클래스는 인라인 `style=`로 표현할 수 없어 `<style>` 블록에 클래스로 정의할 수밖에 없었다).
- Disabled는 기존 `actionsForRow`의 "off" 분기(배경 `#F3F4F6`, 글자 `#9CA3AF`, `cursor: not-allowed`)를 그대로 `.btn-disabled`/`[disabled]`로 승격한다.
- Loading은 **명세만 정의하고 실제로 연결하지 않는다**(아이콘 `↻` + opacity 0.7) — 이 프로젝트의 와이어프레임은 정적 목업이라 실제 비동기 상태가 없다. ADR-0119가 Tooltip을 "틀만 두고 실제 동작은 구현 단계에서"라고 한 것과 같은 처리다.

**4. Icon-only 버튼**: `.btn-icon` 모디파이어로 padding을 0으로, width를 height와 같게 만들어 정사각형으로 만든다. 사이드바 접기/펼치기 버튼(기존 36×36 bespoke 스타일)을 `btn btn-icon btn-md btn-outline-neutral`로 교체한다. 아이콘 전용 버튼은 반드시 `title`(또는 `aria-label`) 속성을 유지한다(ADR-0119 Tooltip 적용기준 2번 — "아이콘만 있고 라벨이 없는 버튼").

**5. Touch Target 예외**: `sm`(28px)은 ADR-0118의 PC 터치타깃 토큰(32px)보다 작다. 이것은 결함이 아니라 **의도된 예외**로 기록한다 — WCAG 2.5.5(Target Size)는 터치/코스 포인터 입력을 주 대상으로 하고, `sm`은 마우스 정밀도를 전제한 PC 전용 밀집 관리자 화면(상세패널 버튼)에만 쓴다. 모바일에는 `sm`을 쓰지 않고 `lg`(44px, 터치타깃 토큰과 정확히 일치)만 쓴다.

**6. 구현 범위의 한계**: dc.html 템플릿 4개는 서로 독립된 파일이라 JS를 실제로 공유할 수 없다(1단계 분석에서 이미 찾은 "재사용 가능한 모듈이 없다"는 구조적 한계가 그대로 적용). 각 템플릿에 **텍스트상 동일한** 클래스 정의와 헬퍼 함수를 중복 선언하는 방식으로 "하나의 체계"를 유지한다 — 진짜 코드 공유는 구현 단계(Vue 컴포넌트화)에서야 가능하다.

### 결정 이유

- Weight×Intent를 분리한 것은 ADR-0121이 이미 그렇게 동작하고 있었던 걸 공식화한 것뿐이라, 기존 화면에 아무 시각적 변화가 없다.
- Size 토큰을 지금 처음 적용하는 것은, ADR-0118에서 정의만 해두고 2단계(색상)·3단계(상태배지/클래스)에서도 계속 미뤄졌던 항목이라 — 이번이 Button System을 만드는 목적에 가장 맞는 시점이다.
- `sm`의 터치타깃 예외를 숨기지 않고 명시한 것은, 이 프로젝트의 "결정과 그 이유를 전부 기록한다"는 원칙(CLAUDE.md)과 일치한다.

### 영향

- `docs/design/ui/component_catalog.md`에 `CMP-BTN-001 Button` 신규 항목(Phase 2).
- `docs/design/ui/styles/` 3개 CSS 파일에 버튼 클래스 추가(Phase 4와 함께 반영).
- 4개 라이브 템플릿의 버튼 렌더 로직을 클래스 기반으로 통합(Phase 4).
- 화면 데이터 파일(57개) 변경 없음.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음
- [ ] 데이터 모델·데이터 사전 — 해당 없음
- [ ] API·화면 문서 — 해당 없음
- [x] 설정·코드 — `component_catalog.md`, `docs/design/ui/styles/*.css`, Artifact 라이브 템플릿 4개
- [ ] 테스트 — 해당 없음

### 검증 방법

- Phase 4(템플릿 통합) 후 `render.js`로 57개 화면 전체 재검증.
- Phase 6에서 Danger 키워드가 걸리는 모든 버튼을 57개 화면에서 전수 조사해 오탐 여부 확인.

## ADR-0124. Button Component System Phase 4·5 — 템플릿 통합 및 접근성 연결

- **상태**: Accepted (2026-11-02 사용자 일괄 승인)
- **일자**: 2026-10-28
- **관련 ADR/BMD**: ADR-0123(Button Component System v1.0 스펙, 이 ADR이 그 Phase 4·5를 실행), ADR-0121(Danger 자동 감지 로직 재사용), ADR-0122(상태배지/클래스 추출과 같은 "4개 템플릿 병렬 수정" 패턴)

### 문맥

ADR-0123이 Button Component System v1.0의 스펙(Weight×Intent×Size 3축, State 5종, Icon-only, 터치타깃 예외)을 확정했다. 사용자가 "Phase 1부터 6까지 순차적으로 진행"하도록 지시했고, Phase 1(스펙, ADR-0123)·Phase 2(카탈로그 `CMP-BTN-001`/`CMP-BTN-002`)·Phase 3(`docs/design/ui/styles/button.css` 작성)은 이미 완료됐다. 이 ADR은 Phase 4(4개 라이브 템플릿에 실제 `.btn` 클래스 체계 적용)와 Phase 5(접근성 연결)를 함께 기록한다.

### 결정

**Phase 4 — 템플릿 통합**

4개 라이브 템플릿(`_TemplatePC_v2`, `_TemplatePC_v3`, `_TemplateTabbedSplit_v1`, `_TemplateMobile_v2`)의 버튼 렌더 로직을 ADR-0123의 클래스 체계로 교체했다.

- 각 템플릿에 `btnClass(weight, intent, size)` 형태의 헬퍼(또는 그 화면 변수 구성 단계에서 동등한 문자열 조합)를 두어 `btn btn-{weight} {intent==='danger' ? 'btn-danger' : ''} btn-{size}` 클래스 문자열을 만들고, 기존 `primary:true/false` 분기와 ADR-0121의 Danger 키워드 판별(`DANGER_RE`) 결과를 그대로 입력으로 받는다 — 판별 로직 자체는 바꾸지 않고 그 출력을 클래스 문자열로 바꿔 꽂은 것뿐이다.
- `button.css`와 동일한 클래스명·값을 각 템플릿의 `<style>` 블록에 리터럴 색상으로 복제했다(ADR-0123 결정6에서 이미 명시한 한계 — dc.html 4개는 서로 독립 파일이라 실제 import가 안 된다).
- `_TemplatePC_v2`의 `actionsForRow`(목록 행 Action)는 레이아웃 변경 금지 원칙(사용자 지시)에 따라 **공식 `sm`(28px) 토큰을 적용하지 않고** 기존 레거시 치수(`font-size:11px; padding:0 9px; height:22px; border-radius:5px`)를 `.btn btn-{weight}[ btn-danger]` 베이스 클래스 위에 인라인 `style`로 얹어 유지했다 — 공식 `sm` 토큰을 썼다면 테이블 행 높이가 눈에 띄게 늘어났을 것이다. 이 예외는 ADR-0123 결정6의 "구현 범위의 한계"와 같은 종류의, 와이어프레임 단계에서만 유효한 타협으로 기록한다.
- `_TemplatePC_v3`/`_TemplateTabbedSplit_v1`의 상세패널 Action(`displayActions`)과 사이드바 접기/펼치기 아이콘 버튼은 공식 `sm`/`md` 토큰과 `.btn-icon` 모디파이어를 그대로 적용했다(레이아웃에 영향이 없는 위치이므로 예외 없음).
- `_TemplateMobile_v2`의 하단 Primary CTA는 `lg`(44px)로 맞췄다 — 기존 48px/14px-padding 스펙과 시각적으로 거의 동일하면서 터치타깃 토큰과 정확히 일치한다(ADR-0123 Size 매핑표에 이미 기록).

**Phase 5 — 접근성 연결**

- **`aria-disabled`**: `_TemplatePC_v2`의 `actionsForRow`가 반환하는 행 단위 Action 객체(주 버튼 + "더보기" 버튼)에 `ariaDisabled: off ? 'true' : 'false'` 필드를 추가하고, 버튼 마크업에 `aria-disabled="{{a.ariaDisabled}}"`를 추가했다. 기존 "off" 분기는 이미 `.btn-disabled`(Phase 4에서 적용된 CSS)로 시각적 비활성화를 표현하고 있었지만, 스크린 리더에 그 상태를 전달하는 수단이 없었다 — 이번 변경으로 보완한다.
- **`aria-busy`(Loading)**: ADR-0123 결정3이 이미 "명세만 정의하고 실제로 연결하지 않는다"고 못박은 항목이라, 이번 Phase 5에서도 실제 와이어링은 하지 않는다. `component_catalog.md`의 `CMP-BTN-001` 행에 "LOADING(명세만, 미연결)"로 이미 기록돼 있다.
- **아이콘 전용 버튼의 `title`/`aria-label`**: ADR-0123 결정4에서 이미 요구한 규칙을 전수 점검했다 — 4개 템플릿의 사이드바 접기/펼치기 버튼 모두 기존에 `title` 속성을 갖고 있었음을 확인했고(신규 추가 없음), 누락된 경우는 발견되지 않았다.
- 다른 3개 템플릿(`_TemplatePC_v3`, `_TemplateTabbedSplit_v1`, `_TemplateMobile_v2`)에는 "off"로 숨겨지는 행 단위 Disabled 분기가 구조적으로 없어(상세패널 Action·모바일 CTA는 항상 활성 상태로만 쓰인다) `aria-disabled` 추가 대상이 없다 — 누락이 아니라 적용 대상이 없는 것으로 확인했다.

### 결정 이유

- `actionsForRow`의 레거시 치수를 그대로 유지한 것은, 사용자가 이번 단계 전체에 걸쳐 반복해 요구한 "레이아웃·업무기능은 바꾸지 않는다" 원칙과, 공식 `sm` 토큰 적용 시 실제로 테이블 행 높이가 변한다는 것을 `render.js` 비교로 확인한 사실 둘 다에 따른 것이다.
- `aria-disabled`만 연결하고 `aria-busy`는 연결하지 않은 것은 두 상태의 실재성이 다르기 때문이다 — Disabled는 지금도 실제로 쓰이는 분기(권한·상태 조건)지만 Loading은 정적 목업에 대응하는 실제 비동기 상태가 아직 없다.

### 영향

- `_TemplatePC_v2.dc.html`, `_TemplatePC_v3.dc.html`, `_TemplateTabbedSplit_v1.dc.html`, `_TemplateMobile_v2.dc.html` (Artifact 라이브 템플릿, `https://claude.ai/artifact/FhQJsfzvM1rXv8LjRwNHJi`).
- 화면 데이터 파일(57개) 변경 없음 — 템플릿 로직과 CSS만 변경.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음
- [ ] 데이터 모델·데이터 사전 — 해당 없음
- [ ] API·화면 문서 — 해당 없음
- [x] 설정·코드 — Artifact 라이브 템플릿 4개
- [ ] 테스트 — 해당 없음

### 검증 방법

- `render.js`로 4개 템플릿 × 대표 화면(14개) 재검증 — `undefined`/`{{`/`NaN` 없음, "ALL OK" 확인 완료.
- Phase 6에서 57개 화면 전체로 검증 범위를 넓히고, Danger 키워드 오탐 전수 조사를 수행한다(ADR-0123 "검증 방법"에 이미 예고된 항목).

## ADR-0125. Form Component System v1.0 — 상태 체계·조회/수정 모드 분리·CSS·Vue 설계

- **상태**: Accepted (2026-11-02 사용자 일괄 승인)
- **일자**: 2026-10-28
- **관련 ADR/BMD**: ADR-0111(UI 컴포넌트 카탈로그 3층 구조·CMP-INP/DAT/TGL/SEL/FIL 25개 항목이 이 ADR의 기반), ADR-0118(Height·Touch Target 토큰), ADR-0119(Typography, `--font-error-size` 재사용), ADR-0123(Button Component System — 축 체계·State·구현범위 한계의 서술 방식을 그대로 따름), ADR-0050(crop_cycle_id 불변 식별자 — ViewField 적용 근거), ADR-0057/0069(마감·재오픈 — LOCKED 상태 근거)

### 문맥

사용자가 "공통 Form Component System"을 구현하도록 지시했다(대상: TextInput/NumberInput/MoneyInput/QuantityInput/PercentInput/AreaInput/Textarea/Select/SearchableSelect/RadioGroup/SegmentedControl/Checkbox/Switch/DatePicker/DateRangePicker/PhotoUpload/FileUpload 17종, 공통 상태 8종: Default/Focused/Filled/Error/Disabled/Readonly/Locked/Loading). 확인 결과 Vue 결과물은 **설계 문서로 작성**(아직 `src/` 트리가 없는 설계 단계이므로 실제 `.vue` 소스는 만들지 않음)하고, 작업은 Button Component System(ADR-0123/0124)과 같이 Phase 1~6을 순차 자동 진행하기로 했다.

조사 결과 이 17개 컴포넌트의 "무엇을 쓸지" 축(선택 기준표, 상태 적용 범위, PC/모바일 차이, ARIA)은 이미 ADR-0111 기반 `component_catalog.md` §0~§3(CMP-INP-001~012, CMP-DAT-001~004, CMP-TGL-001~002, CMP-SEL-001~007)에 거의 전부 정의돼 있었다 — Button System 때 카탈로그(§8)가 비어 있던 것과 다르다. 실제 템플릿(`_TemplatePC_v2`, `_TemplateMobile_v2`)도 이미 `kindOf(component)` 기반 필드 렌더러를 갖고 있어(모든 PC/모바일 화면이 공유하는 코드), Button System의 Phase 1~2에 해당하는 작업은 거의 끝나 있었다. 이 ADR은 **아직 없던 것** — 8-상태 공통 어휘의 명문화, 조회/수정 모드 분리, LOCKED 상태 신설, CSS 3파일, Vue 설계 문서 — 를 추가하고, Phase 5로 4개 화면 + 공유 템플릿 2개에 적용한다.

### 결정

**1. 17개 요청 컴포넌트 → 기존 카탈로그 매핑(신규 분류 불필요)**

| 요청 컴포넌트 | 기존 카탈로그 ID | 비고 |
|---|---|---|
| TextInput | CMP-INP-001 | 그대로 |
| NumberInput | CMP-INP-003 | 그대로 |
| MoneyInput | CMP-INP-005 CurrencyInput | 명칭만 다름, 동일 컴포넌트 |
| QuantityInput | CMP-INP-004 UnitNumberInput | 단위 kg/포대 등 |
| PercentInput | CMP-INP-006 | 그대로 |
| AreaInput | CMP-INP-007 | 그대로(㎡ 단위의 UnitNumberInput 변형) |
| Textarea | CMP-INP-002 | 그대로 |
| Select | CMP-SEL-001 | 그대로 |
| SearchableSelect | CMP-SEL-003 | 그대로 |
| RadioGroup | CMP-SEL-002 Radio | 그대로 |
| SegmentedControl | CMP-SEL-101 Segmented | 그대로 |
| Checkbox | CMP-TGL-002 | 그대로 |
| Switch | CMP-TGL-001 | 그대로 |
| DatePicker | CMP-DAT-001/002(PastOnly/FutureAllowed) | 그대로 |
| DateRangePicker | CMP-DAT-004 | 그대로 |
| PhotoUpload | CMP-FIL-001/002(Single/Multi) | 그대로 |
| FileUpload | CMP-FIL-003 FileAttach | 그대로 |

신규 분류가 필요 없었다는 것 자체가 결정이다 — ADR-0111의 기존 선택 기준표(§0.1 선택형, §0.2 날짜·숫자)를 다시 검토했고 수정할 필요를 찾지 못했다.

**2. 공통 상태 8종 확정과 매핑**

DEFAULT / FOCUSED / FILLED / ERROR / DISABLED / READONLY / **LOCKED(신규)** / LOADING. 기존 카탈로그가 컴포넌트마다 다른 부분집합(DEFAULT·FOCUSED·FILLED·ERROR·DISABLED·READONLY·LOADING·EMPTY·CONDITIONAL·MASKED)을 쓰던 것을 그대로 유지하되, 이번에 **LOCKED**를 모든 Input 계열에 적용 가능한 공통 상태로 처음 명문화한다.

- **DISABLED**(권한 없음): 기존 유지 — 주황(`--color-warning-bg/border`) + 인라인 사유 캡션(§0.3). "이 역할은 이 Action을 할 수 없다."
- **READONLY**(서버 계산값, CMP-INP-012): 기존 유지 — 중립 회색, 아이콘·캡션 없음. "이 값은 원래 입력 대상이 아니다."
- **LOCKED**(신규 — 마감된 기간/상태로 수정 불가, ADR-0057·0069·0073): 중립 회색(`--color-neutral-100/400`, DISABLED의 주황과 구분) + 항상 보이는 사유 캡션(`🔒 + 문구`, §0.3 모바일 인라인 규칙 그대로 적용). "지금은 이 값을 바꿀 수 없지만, 재오픈하면 다시 바꿀 수 있다" — DISABLED(권한 자체가 없음)·READONLY(원래 입력값이 아님)와 의미가 다르므로 별도 상태로 둔다.
- **ERROR**: danger 색(`--color-danger-bg/border`) + 필드 바로 아래 오류 문구(`--font-error-size`, ADR-0119 기존 토큰 재사용, 신규 토큰 없음).
- **FOCUSED/FILLED**: 실제 CSS `:focus-visible`/`:placeholder-shown`로 정의한다(CSS 파일에 규칙 존재). 다만 **이 와이어프레임은 각 필드를 정적 `<div>` 목업으로 렌더링하는 기존 구조**(ADR-0111 이전부터의 구조적 한계, Button System 결정6과 같은 종류)라 실제 `<input>` 요소가 아니면 가상 클래스가 걸리지 않는다 — 명세(CSS 규칙)는 지금 만들고, 실제로 보이는 것은 구현 단계(Vue 컴포넌트가 실제 `<input>`을 쓸 때)부터다. Button System의 LOADING과 같은 처리다.
- **LOADING**: 명세만(Select/SearchableSelect 등 비동기 옵션 조회), 실제 연결 없음 — 정적 목업이라 비동기 상태가 없다(ADR-0123 결정3과 동일 논리).

우선순위(한 필드에 여러 상태가 겹칠 수 있을 때 시각 우선순위): **ERROR > LOCKED > DISABLED > READONLY > DEFAULT**. 사용자가 당장 고쳐야 하는 오류가 권한 문제보다 항상 먼저 보여야 한다.

**3. 조회/수정 모드 분리(원칙1·2) — 신규 `fieldMode` 속성과 CMP-DIS-004 ViewField**

필드 데이터에 `fieldMode: 'view' | 'edit'`(생략 시 기존과 동일하게 `'edit'`)를 추가한다. `view`인 필드는 Input Box 어떤 kind든 렌더링하지 않고 **Label 아래 일반 텍스트**(`CMP-DIS-004 ViewField`, 신규 카탈로그 항목, §7에 추가)로만 보인다.

- `view`를 쓰는 기준: 그 화면이 이미 존재하는 레코드의 "상세"를 보여주고 있고, 그 필드가 **식별자를 구성하는 값이라 수정하면 안 되는 경우**(ADR-0006·0050 — crop_cycle_id는 불변, 구성요소를 바꾸려면 새 crop_cycle_id를 만들어야 한다). CMP-INP-012 ReadOnlyComputed(서버가 계산한 값)와는 의미가 다르다 — ReadOnlyComputed는 "원래 사용자 입력이 아닌 값"이고, ViewField는 "사용자가 한 번은 입력했지만 그 이후 레코드 수명 동안 못 바꾸는 값"이다.
- `view`를 쓰지 않는 경우: 아직 계획이 확정되지 않아 수정 가능한 값(목표수확량/목표수익 등)은 그대로 `edit`(기존 Input kind) 유지.
- 조회 전용 화면 전체를 다시 설계하지는 않는다(이번 범위는 4개 화면) — 이번 ADR은 "필드 단위로 view/edit을 표시할 수 있는 능력"을 템플릿에 추가하는 것이고, 어떤 필드에 적용할지는 화면마다 다시 검토해야 한다(향후 배치).

**4. CSS 파일 구조**: `docs/design/ui/styles/input.css`, `select.css`, `form.css` (사용자가 쓴 "components/input.css" 등은 기존 `button.css` 배치 관례—`docs/design/ui/styles/`—에 맞춰 경로를 정규화한 것이다. `tokens.css`/`reset.css`/`typography.css` 다음에 로드하고 기존 토큰·`.text-*`/`.btn` 클래스를 재사용한다(신규 색상·타이포 토큰을 만들지 않음 — `--font-error-size`, `--color-warning-*`, `--color-danger-*`, `--color-neutral-*`가 이미 있다).

**5. Vue 컴포넌트 — 17종을 6개 베이스로 합성, 설계 문서만 작성**

`docs/design/ui/vue_component_spec.md`(신규)에 Props/Emits/Slots를 기술한다. 실제 `.vue` 파일은 만들지 않는다(구현 단계 미승인).

| Vue 컴포넌트 | 감싸는 요청 컴포넌트 | 비고 |
|---|---|---|
| `BaseInput` | TextInput, NumberInput | `type` prop으로 분기 |
| `BaseSelect` | Select, SearchableSelect | `searchable` prop |
| `BaseTextarea` | Textarea | — |
| `UnitNumberInput` | QuantityInput, PercentInput, AreaInput | `unit` prop(kg/%/㎡) |
| `MoneyInput` | MoneyInput | 포맷(천단위 콤마) 로직이 복잡해 전용 컴포넌트 유지 |
| `DateField` | DatePicker, DateRangePicker | `range` prop |

RadioGroup/SegmentedControl/Checkbox/Switch/PhotoUpload/FileUpload는 네이티브 엘리먼트 + CSS 클래스만으로 충분히 단순해 이번 범위에서 전용 Vue 래퍼를 두지 않는다(과잉 추상화 방지, CLAUDE.md "세 줄이 비슷해도 성급한 추상화보다 낫다" 원칙과 같은 판단) — 실제 구현 단계에서 필요해지면 그때 추가한다.

**6. 적용 대상과 범위**: SCR-ACCOUNT-05, SCR-CYCLE-02, SCR-COST-02, SCR-GROW-M-01 4개 화면의 필드 데이터와, 이 화면들이 쓰는 공유 템플릿 `_TemplatePC_v2`/`_TemplateMobile_v2`의 필드 렌더링 블록을 함께 수정한다. 템플릿은 전역 공유이므로(Button System Phase 4와 동일한 구조) 새 CSS 상태 클래스(`is-error`/`is-locked`/`is-disabled`)와 필수표시 단순화("*필수"/"(선택)" 텍스트 → `*` 배지)는 이 두 템플릿을 쓰는 나머지 화면에도 전파된다. 다만 `fieldMode:'view'`·`error`·`lockedReason`은 화면 데이터에 명시한 경우에만 작동하므로, 이번에 손대지 않은 화면은 기존 동작(모두 `edit`, 상태 없음)과 시각적으로 동일하다.

**7. 업무 데이터 불변**: `rule`(API 필드명), `component`(CMP ID 자체) 등 필드의 업무 의미 데이터는 바꾸지 않는다. SCR-COST-02의 "작형" 필드처럼 `component`가 비어 있던 경우, 기존에 이미 결정된 §0.1 기준(API_RESOURCE·소수 후보 → Select, SCR-GROW-M-01 "작형" 필드와 동일 패턴)을 그대로 적용해 분류만 채운다 — 새 기준을 만든 것이 아니다.

### 결정 이유

- 17개 요청 컴포넌트가 기존 카탈로그에 이미 다 있었던 것은, ADR-0111이 "구조적 근거"로는 Proposed 상태였어도 개별 행 내용 자체는 Accepted ADR/화면설계서를 인용해 이미 충분히 검토돼 있었기 때문이다. 다시 설계하면 중복이고, 기존 결정과 충돌할 위험만 생긴다.
- LOCKED을 DISABLED와 분리한 것은, "권한이 없어서 못 한다"와 "지금은 마감돼서 못 한다(나중엔 될 수 있다)"가 사용자에게 다른 행동(권한 요청 vs 재오픈 요청)을 유발하기 때문이다 — ADR-0057이 이미 재오픈 요청 흐름을 별도로 둔 것과 같은 구분이다.
- `fieldMode`를 필드 단위로 둔 것은(화면 단위 토글이 아니라) SCR-CYCLE-02처럼 한 화면에 "더 이상 못 바꾸는 값"과 "아직 바꿀 수 있는 값"이 같은 상세 패널에 공존하기 때문이다.
- Vue 래퍼를 6개로 줄인 것은, 17개 전부에 전용 컴포넌트를 두면 Checkbox/Switch/RadioGroup처럼 네이티브로 충분한 것까지 과잉 추상화하게 되기 때문이다 — 실제로 쓰임이 생기면 그때 늘린다.

### 영향

- `docs/design/ui/component_catalog.md` §7에 `CMP-DIS-004 ViewField` 신규, §0에 LOCKED 상태 규칙 추가(Phase 2).
- `docs/design/ui/styles/input.css`, `select.css`, `form.css` 신규(Phase 3).
- `docs/design/ui/vue_component_spec.md` 신규(Phase 4).
- Artifact 라이브 템플릿 `_TemplatePC_v2.dc.html`, `_TemplateMobile_v2.dc.html` 필드 렌더링 로직 수정 — 이 템플릿을 쓰는 모든 화면에 CSS 클래스·필수표시 변경이 전파됨(Phase 5).
- SCR-ACCOUNT-05(OTP 오류 예시), SCR-CYCLE-02(ViewField 예시), SCR-COST-02(LOCKED·오류·천단위 예시, `작형` 필드 분류 보완), SCR-GROW-M-01(오류 예시) 4개 화면 데이터 수정(Phase 5).
- 화면 수 전체(57개)의 업무 데이터·API 필드명 변경 없음.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음
- [ ] 데이터 모델·데이터 사전 — 해당 없음
- [ ] API·화면 문서 — 해당 없음
- [x] 설정·코드 — `component_catalog.md`, `docs/design/ui/styles/*.css`, `docs/design/ui/vue_component_spec.md`, Artifact 라이브 템플릿 2개 + 화면 4개
- [ ] 테스트 — 해당 없음

### 검증 방법

- Phase 5 적용 후 `render.js`로 57개(물리 60개) 화면 전체 재검증 — `undefined`/`{{`/`NaN` 없음.
- 4개 대상 화면을 중점으로 ERROR/LOCKED/ViewField/천단위 표시가 실제로 반영됐는지 확인.
- `design_check.py`/`role_check.py` 재실행.

## ADR-0126. Table/List & Master-Detail Pattern System v1.0

- **상태**: Accepted (2026-11-02 사용자 일괄 승인)
- **일자**: 2026-10-29
- **관련 ADR/BMD**: ADR-0111(컴포넌트 카탈로그, `CMP-CTN-001 ListDetailPanel`이 이 ADR의 출발점), ADR-0115(PC 목록형 표준 셸 템플릿 v3, 파일럿 SCR-FIELD-01), ADR-0061(행 단위 Action 표준 — 주 Action 1개+더보기, 이 ADR이 그대로 재사용), ADR-0123(Button Component System, `btnClass`/더보기 재사용), ADR-0125(Form Component System — 조회/수정 모드 `fieldMode`를 Master-Detail 상세패널에도 그대로 적용)

### 문맥

사용자가 "목록형 화면과 Master-Detail 화면의 공통 Pattern"을 개선하도록 지시했다(Table 8개 원칙, Master-Detail 1개 원칙, 공통 Component 6종: DataTable/MobileCardList/DetailPanel/EmptyState/Pagination/MoreActionMenu, 대표 적용 화면 4개, SCR-FIELD-01을 Master-Detail 표준 Reference Screen으로 지정). 사전 조사 결과:

- SCR-FIELD-01·SCR-MATERIAL-01은 `_TemplatePC_v3`(ADR-0115, 좌 목록/우 상세 2열)를 쓰고, SCR-EQUIP-01·SCR-STORE-01은 `_TemplatePC_v2`(상세 패널 없는 단순 목록형)를 쓴다 — 두 템플릿 계열 모두 "목록형 화면" 범주이고, v3/`_TemplateTabbedSplit_v1`(동일 구조의 4번째 공유 템플릿, Button System 때부터 같이 수정해 온 4개 템플릿 중 하나)만 "Master-Detail 화면"에 해당한다.
- Selected Row soft-green(`#E8F2EC`) 배경은 이미 있었다(결정 전부터). Border도 이미 대부분 horizontal-line 위주였다. 행 반복 CRUD 버튼 금지(ADR-0061)·행 클릭=상세도 이미 지켜지고 있었다. 이번에 **없던 것**: Hover 상태(인라인 style만 써서 가상 클래스가 걸릴 CSS 클래스가 없었다), Selected Row 좌측 Accent bar, 행 높이 44px 보장, Master-Detail 상세패널의 조회/수정 모드 구분(지금은 항상 같은 회색 Input-box 모양), Pagination, 진짜 메뉴 모양의 MoreActionMenu(지금 "더보기"는 호버 툴팁 텍스트일 뿐 — SCR-STORE-01이 이미 "주 Action 없이 전부 더보기"로 쓰고 있어 좋은 적용 대상이었다).

### 결정

**1. DataTable(CMP-CTN-007, 신규) — Table 8개 원칙**

| 원칙 | 적용 |
|---|---|
| Table Font 13~14px | 기존 `--font-table-size`(13px) 그대로 재사용, 신규 토큰 없음 |
| Row 높이 최소 약 44px | `.dt-row`에 `min-height: 44px` |
| Header/Body 구분 명확 | `.dt-head`(중립 배경, 고정 상단)과 `.dt-row`(흰 배경) 대비 유지(기존과 동일, 재확인) |
| 지나친 Grid Border 제거, Horizontal line 위주 | 세로선 전부 제거, `.dt-row`는 `border-bottom`만(기존에도 거의 이랬다 — 이번에 완전히 일관되게 정리) |
| Hover 상태 | `.dt-row:hover`(실제 CSS 가상 클래스) — ADR-0125 결정2가 지적한 "인라인 div 목업은 가상 클래스가 안 걸린다"는 한계를 테이블 행에서는 **해소**한다. 행은 포인터 이벤트가 걸리는 블록 전체라 `:hover`가 실제로 동작한다(Input처럼 `<input>`으로 바꿔야 하는 제약이 없다) |
| Selected Row = Soft Green bg + 좌측 Accent | 기존 `#E8F2EC` 배경은 유지, `.dt-row.is-selected`에 `border-left: 3px solid var(--color-primary)` 신규 추가 |
| 행마다 조회/수정/취소 버튼 반복 금지 | 신규 결정 아님 — ADR-0061이 이미 결정. 이 ADR은 그 규칙이 DataTable의 전제조건임을 재확인만 한다 |
| 저빈도 Action은 MoreMenu | **MoreActionMenu(CMP-CTN-010, 신규)**로 구체화(결정4) |

**2. Pagination(CMP-CTN-008, 신규)**: 목록 하단에 `이전 | 페이지 번호 | 다음` 블록을 둔다. 와이어프레임은 정적 목업이라 실제 페이지 계산은 하지 않고(ADR-0123의 Loading과 같은 "명세만" 처리), 대표 화면(SCR-FIELD-01, "총 125건")에서 구조만 보여준다. 기존에 "총 N건" 캡션은 있었지만 페이지 이동 컨트롤이 없었다.

**3. MobileCardList(CMP-CTN-009, 신규 — 기존 패턴 공식화)**: `_TemplateMobile_v2`의 기존 카드 목록(`cards`, `dotColor`+`label`+`›`)을 그대로 공식 카탈로그 항목으로 등재한다 — 새로 만든 것이 아니라 이미 있던 걸 이름 붙이고 Table 8개 원칙 중 적용 가능한 것(행 높이 44px은 이미 있었음, Hover는 터치 환경이라 적용 안 함)만 재확인했다. 이번 4개 대상 화면 중 모바일 변형이 없어 화면 데이터 변경 없이 CSS/카탈로그 수준에서만 공식화한다.

**4. MoreActionMenu(CMP-CTN-010, 신규)**: 기존 "더보기" 버튼(ADR-0061/0123, `btn-outline` + `title` 속성의 호버 툴팁으로 숨은 Action 이름을 나열)을 **실제 메뉴 모양**(세로로 쌓인 항목 목록, 각 항목에 구분선)으로 바꾼다. 여전히 정적 목업이라 실제 클릭-열림 동작은 없다(호버해야 보이는 기존 방식 대신, 펼쳐진 상태를 그대로 그려서 "이게 메뉴다"라는 것을 보여준다) — 실제 열고 닫는 상호작용은 구현 단계(Vue)에서 붙인다.

**5. Master-Detail 상세패널 Read/Edit 모드 분리**: ADR-0125에서 만든 `fieldMode: 'view'|'edit'`을 **그대로 재사용**한다(새 메커니즘 만들지 않음) — `_TemplatePC_v3`/`_TemplateTabbedSplit_v1`의 `displayFields`에 같은 `isView`/`viewValue` 로직을 추가한다. 사용자가 요구한 "Read Mode: Label/Value, Edit Mode: Label/Input"은 정확히 ADR-0125의 ViewField(`CMP-DIS-004`) vs 일반 Input 컴포넌트 구분과 같다.

- 기본 상태(행을 막 클릭했을 때)는 **Read Mode**다 — 상세 패널을 여는 주된 이유가 "보기"이기 때문이다. `fieldMode`를 지정하지 않은 필드는 지금까지처럼 Input-box 모양(기존 동작 유지, 회귀 없음)이지만, SCR-FIELD-01(레퍼런스 화면)은 이번에 모든 상세 필드를 `view`로 바꿔 Read Mode를 전면 시연한다 — "수정" 버튼을 누르면 Edit Mode(Input Box)로 전환된다는 것은 actionNotes에 문구로 남긴다(정적 목업이라 두 모드를 동시에 그릴 수 없다 — Button System의 Loading 상태와 같은 처리).
- SCR-MATERIAL-01의 상세 패널은 기존 레코드를 "보는" 화면이 아니라 신규 입출고 트랜잭션을 "등록"하는 폼이다(ADR-0057 "재고 사건은 수정하지 않고 상쇄 조정" — 즉 트랜잭션 자체가 애초에 Edit 대상이 아니라 매번 새로 만드는 대상) — 그래서 `fieldMode`를 바꾸지 않는다. 모든 화면이 같은 모드를 써야 하는 게 아니라, 화면의 실제 업무 성격에 맞게 고른다는 걸 보여주는 사례로 기록한다.

**6. CSS 파일 구조**: `docs/design/ui/styles/table.css`, `master-detail.css`(사용자가 쓴 `components/table.css`, `patterns/master-detail.css`는 기존 배치 관례 — `docs/design/ui/styles/`에 전부 둔다 — 에 맞춰 경로를 정규화했다, ADR-0125와 같은 조치).

**7. Vue 컴포넌트**: 이번 요청에는 "Vue Component" 항목이 없었다 — ADR-0125처럼 설계 문서(`vue_component_spec.md`)를 새로 만들지 않고, 카탈로그(`component_catalog.md`)와 CSS만으로 설계를 마친다. 구현 단계에서 `DataTable.vue`/`DetailPanel.vue` 등이 필요해지면 그때 Props/Emits를 설계한다.

**8. 적용 대상**: 공유 템플릿 4개(`_TemplatePC_v2`, `_TemplatePC_v3`, `_TemplateTabbedSplit_v1`, `_TemplateMobile_v2`) 전부에 DataTable CSS를 적용한다(Button/Form System과 같은 전역 공유 패턴). Master-Detail Read/Edit 분리와 MoreActionMenu는 `_TemplatePC_v3`/`_TemplateTabbedSplit_v1`에만 적용한다(해당 구조가 있는 템플릿만). 화면 데이터는 SCR-FIELD-01(전면 Read Mode + Pagination 데모), SCR-STORE-01(MoreActionMenu 데모 — 기존 "정정"·"취소" 더보기 Action을 그대로 메뉴로)만 수정한다. SCR-MATERIAL-01·SCR-EQUIP-01은 템플릿 레벨 스타일만 상속하고 데이터는 바꾸지 않는다.

### 결정 이유

- Hover를 테이블 행에서 실제 CSS로 구현할 수 있었던 것은(Input에서는 못했던 것과 달리) 행 전체가 클릭 가능한 블록이라 `<input>`으로 바꿀 필요 없이 그 블록 자체에 `:hover`를 걸 수 있기 때문이다 — ADR-0125의 한계를 이번엔 피해 간 것이지, 그 결정을 뒤집은 게 아니다.
- `fieldMode`를 새로 만들지 않고 ADR-0125 걸 재사용한 것은, 사용자가 쓴 "Read Mode: Label/Value, Edit Mode: Label/Input"이 ViewField와 정확히 같은 개념이기 때문이다. 같은 문제를 두 번 다르게 풀면 나중에 어느 쪽이 맞는 기준인지 헷갈린다.
- SCR-MATERIAL-01에 `fieldMode:'view'`를 적용하지 않은 것은, 모든 Master-Detail 화면에 같은 패턴을 기계적으로 바르면 안 된다는 판단이다 — 그 화면의 상세 패널은 "조회 중인 기존 값"이 아니라 "새로 등록하는 트랜잭션"이라 Read Mode로 바꾸면 오히려 틀린 화면이 된다.

### 영향

- `docs/design/ui/component_catalog.md` §6에 `CMP-CTN-007 DataTable`, `008 Pagination`, `009 MobileCardList`, `010 MoreActionMenu` 신규, §0.6 공통 규칙 추가.
- `docs/design/ui/styles/table.css`, `master-detail.css` 신규.
- Artifact 라이브 템플릿 4개 수정(DataTable CSS 전역 적용, v3/TabbedSplit에 Read/Edit 분리+MoreActionMenu 추가).
- SCR-FIELD-01, SCR-STORE-01 화면 데이터 수정. SCR-MATERIAL-01, SCR-EQUIP-01은 데이터 변경 없음(템플릿 상속만).
- 화면 수 전체(57개)의 업무 데이터·API 필드명 변경 없음.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음
- [ ] 데이터 모델·데이터 사전 — 해당 없음
- [ ] API·화면 문서 — 해당 없음
- [x] 설정·코드 — `component_catalog.md`, `docs/design/ui/styles/*.css`, Artifact 라이브 템플릿 4개 + 화면 2개
- [ ] 테스트 — 해당 없음

### 검증 방법

- `render.js`로 60개 화면 전체 재검증 — `undefined`/`{{`/`NaN` 없음.
- SCR-FIELD-01(Read Mode 전면 데모), SCR-STORE-01(MoreActionMenu) 중점 확인.
- `design_check.py`/`role_check.py` 재실행.

## ADR-0127. SCR-MASTER-01 현대화 — 기존 탭+셸 구조에 Read/Edit 모드와 Button Weight 보정 적용

- **상태**: Accepted (2026-11-02 사용자 일괄 승인)
- **일자**: 2026-10-29
- **관련 ADR/BMD**: ADR-0116(탭 2개+ADR-0115 셸 구조, 이 ADR이 그 구조를 바꾸지 않고 유지), ADR-0123(Button Component System, Weight 보정의 근거), ADR-0125(Form Component System, `fieldMode` 재사용), ADR-0126(Table/Master-Detail Pattern System, DataTable·Selected Row는 템플릿 공유로 이미 적용돼 있음)

### 문맥

사용자가 SCR-MASTER-01을 "현대적인 관리 UI로 개선"하도록 지시했다. 지시 내용(탭 2개, 검색영역→목록|상세, 목록+Form+목록+Form을 동시에 노출하지 않음, 현재 대분류/상세코드 중 무엇을 관리하는지 항상 구분, 검색 버튼은 Primary보다 낮은 중요도, 등록 버튼 라벨, 상세정보 기본 Read Mode+수정 시 Edit Mode, 삭제 버튼 없음)을 기존 ADR-0116과 대조한 결과:

- 탭 구조, 좌 목록·우 상세 셸, "+ 대분류 등록"/"+ 상세코드 등록" 라벨, 삭제 버튼 없음(원래부터 "수정"만 있음)은 **ADR-0116이 이미 결정**했고 지금 와이어프레임도 그대로다 — 다시 바꿀 필요가 없다.
- DataTable 스타일(행높이·hover·테두리)과 Selected Row 좌측 Accent는 `_TemplateTabbedSplit_v1`이 ADR-0126에서 이미 받았다 — SCR-MASTER-01은 **아무 수정 없이 이미 적용돼 있다**.
- **없던 것 2가지**: (1) 상세정보 패널이 "기본 Read Mode, 수정 시 Edit Mode"가 아니라 항상 Input-box 모양이었다. (2) 필터의 "조회" 버튼이 `btn-filled`(Primary 무게)였다 — 사용자가 이번에 "검색 버튼은 Primary보다 한 단계 낮아야 한다"고 명시했는데, 이는 Button System(ADR-0123)의 Weight 축이 원래 의도한 "그 화면에서 진짜 주된 Action 1개만 filled"라는 원칙에 비춰보면 **기존 적용의 오류**였다(조회는 목록을 좁히는 보조 동작이고, 그 화면의 주된 Action은 등록·수정이어야 한다).

### 결정

**1. ADR-0116의 구조는 바꾸지 않는다**: 탭 2개("대분류 관리"/"상세코드 관리"), 각 탭 안 좌 목록·우 상세 셸, "대분류 관리" 탭만 정적 렌더링(결정8의 한계 유지 — "상세코드 관리" 탭은 화면설계명세서가 권위 소스). 탭이 곧 "지금 무엇을 관리하는지"를 보여주는 장치이고(활성 탭은 굵게+색+밑줄, 비활성은 회색), 각 탭 안에는 목록 1개+상세 패널 1개만 있어 "목록+Form+목록+Form을 동시에 노출"하는 상태 자체가 구조적으로 생기지 않는다 — 이미 만족.

**2. 대분류 상세정보에 Read/Edit 모드 적용(ADR-0125 `fieldMode` 재사용)**: `fields` 4개(대분류코드·대분류명·설명·사용여부) 전부에 `fieldMode: "view"`를 추가한다. 상세 패널은 기본적으로 Label/Value만 보이고, "수정"을 누르면 Edit Mode(Label/Input)로 전환된다는 안내를 `_TemplateTabbedSplit_v1`이 이미 가진 `md-mode-hint` 캡션으로 보여준다(ADR-0126에서 만든 장치, 이번에 처음 실제 화면에 적용).

**3. 필터 "조회" 버튼 Weight 보정(`filled` → `outline`)**: `_TemplatePC_v3.dc.html`·`_TemplateTabbedSplit_v1.dc.html`의 필터 행 "조회" 버튼을 `btn-md btn-filled`에서 `btn-md btn-outline`으로 바꾼다. "초기화"도 이미 `outline`이라 둘 다 같은 무게가 된다 — 그 화면의 유일한 `filled`(Primary)는 목록 헤더의 "+ 등록" 버튼과 상세 패널의 "수정"/"저장"류 버튼뿐이다. 이 템플릿 2개는 전역 공유라(Button/Form/Table System 때와 동일한 패턴) SCR-MASTER-01 외에 SCR-FIELD-01·SCR-MATERIAL-01·SCR-SALE-02 등 같은 필터 행을 쓰는 다른 화면에도 전파된다 — 사용자는 이 화면 하나를 지시했지만, 같은 원칙(검색은 2차 Action)을 한 화면에만 예외로 두면 나머지 화면과 불일치가 생기므로 전역으로 적용한다.

**4. 대상 외 범위**: "상세코드 관리" 탭의 실제 데이터 모델링(좌 목록+우 상세 필드)은 ADR-0116 결정4가 이미 정의했고 이번 ADR은 바꾸지 않는다 — 정적 와이어프레임이 그 탭을 렌더링하지 않는 것도 ADR-0116 결정8 그대로 유지한다(이 한계를 깨려면 탭 전환 자체를 상태로 갖는 새로운 렌더링 방식이 필요한데, 이번 요청의 범위가 아니다).

### 결정 이유

- ADR-0116을 다시 쓰지 않은 것은, 사용자의 이번 지시(탭 2개, 목록|상세, 등록 버튼 라벨, 삭제 없음)가 ADR-0116이 이미 내린 결정과 내용상 동일했기 때문이다 — 같은 결정을 다른 번호로 중복 기록하면 나중에 어느 쪽이 맞는 기준인지 헷갈린다.
- "조회" 버튼 Weight를 전역으로 고친 것은, Button System의 Weight 축이 "화면당 주 Action 1개"를 표현하는 장치인데 필터의 조회를 filled로 두면 그 화면의 진짜 주 Action(등록·수정)과 시각적으로 경쟁하게 되기 때문이다 — 사용자가 이번에 명시적으로 짚은 것을 계기로 기존 적용의 오류를 바로잡았다.

### 영향

- `_TemplatePC_v3.dc.html`, `_TemplateTabbedSplit_v1.dc.html`(Artifact 라이브 템플릿) — "조회" 버튼 Weight 변경. 이 두 템플릿을 쓰는 모든 화면에 전파(SCR-FIELD-01, SCR-MATERIAL-01, SCR-SALE-02, SCR-MASTER-01 등).
- `SCR-MASTER-01.dc.html` — `fields` 4개에 `fieldMode:"view"` 추가.
- 업무 데이터·API·DDL·Permission 변경 없음.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음
- [ ] 데이터 모델·데이터 사전 — 해당 없음
- [ ] API·화면 문서 — 해당 없음
- [x] 설정·코드 — Artifact 라이브 템플릿 2개 + 화면 1개
- [ ] 테스트 — 해당 없음

### 검증 방법

- `render.js`로 60개 화면 전체 재검증(템플릿 2개가 전역 공유이므로 회귀 확인 필요) — `undefined`/`{{`/`NaN` 없음.
- SCR-MASTER-01에서 Read Mode 표시·모드 안내 캡션·조회 버튼 outline 전환 확인.
- `design_check.py`/`role_check.py` 재실행.

## ADR-0128. Pagination(CMP-CTN-008) 전면 적용 — PC·모바일 전체 템플릿

- **상태**: Accepted (2026-11-02 사용자 일괄 승인)
- **일자**: 2026-10-29
- **관련 ADR/BMD**: ADR-0126(Pagination/DataTable/MobileCardList 최초 정의, `_TemplatePC_v3`에만 배선), ADR-0111(카탈로그 구조)

### 문맥

사용자가 SCR-FIELD-01의 Pagination을 예로 들어, "PC나 모바일 화면에서 목록이 있는 Grid"에 전부 페이징이 가능하도록 전체 화면을 검토·반영하도록 지시했다. 확인 결과:

- ADR-0126은 `CMP-CTN-008 Pagination`을 정의했지만 실제 배선은 **`_TemplatePC_v3`에만** 했다(SCR-FIELD-01 시연 목적). `_TemplatePC_v2`(단순 목록형, 12개 화면), `_TemplateTabbedSplit_v1`(SCR-MASTER-01), `_TemplateMobile_v2`(모바일 카드 목록, 다수 화면)에는 Pagination 블록 자체가 없었다.
- 60개 화면을 스크립트로 전수 조사한 결과: `_TemplatePC_v3` 화면 대부분은 화면이 `listCaption`을 명시하지 않으면 템플릿이 "목록 (총 {표본행 수}건)"을 자동으로 채워 넣는 기존 폴백이 있어("총 3건"류), 이것은 실제 업무량이 아니라 표본 행 개수일 뿐이다. `_TemplatePC_v2`·`_TemplateMobile_v2` 화면에는 건수 문구 자체가 전혀 없었다.

### 결정

**1. 신호 체계 통일**: 4개 템플릿 모두 새 **`totalCount`(선택, 숫자) prop**을 받는다. 우선순위는 `totalCount` 명시값 → (v3/TabbedSplit만) `listCaption` 문구의 "총 N건" 파싱 → 없으면 Pagination 미표시(기존 화면 전부 회귀 없음). `totalCount`를 새로 쓰는 게 기본 권장이고, 캡션 파싱은 ADR-0126 때 이미 있던 화면과의 하위호환용으로만 유지한다.

**2. 템플릿별 배선**:
- `_TemplatePC_v2`: 테이블 하단에 Pagination 블록 신규 추가(`totalCount` prop만 받음, 기존에 "총 N건" 캡션이 없었기 때문).
- `_TemplateTabbedSplit_v1`: `_TemplatePC_v3`와 동일한 로직(캡션 파싱+`totalCount`)을 추가(ADR-0126에서 빠졌던 배선).
- `_TemplateMobile_v2`: 카드 목록 하단에 모바일 폭에 맞춘 축소형 Pagination(페이지 번호 최대 3개 + 이전/다음)을 추가. 카탈로그(§0.6)의 "모바일은 무한 스크롤로 대체 가능"은 선택지로 남기되, 이번엔 사용자가 명시적으로 페이징을 요구해 DataTable과 같은 컴포넌트를 그대로 재사용한다(무한 스크롤의 실제 동작은 정적 목업으로 구현할 수 없어 이쪽이 더 바로 보여줄 수 있다).

**3. 60개 화면 전수 검토 결과 — 15개 화면에 현실적 건수 반영**: 각 화면의 업무 성격(로그·트랜잭션처럼 계속 쌓이는지, 코드마스터·설정처럼 수가 고정적인지)을 기준으로 판단했다. 데이터 자체(API 필드명)는 바꾸지 않고, 와이어프레임의 표본 캡션/`totalCount`만 조정했다.

| 화면 | 템플릿 | 적용 건수 | 사유 |
|---|---|---|---|
| SCR-FIELD-01 | v3 | 125(기존) | ADR-0126에서 이미 반영, 변경 없음 |
| SCR-WORK-01 | v3 | 42(기존) | 작업일지, 계속 쌓임 — 기존 캡션으로 이미 정상 동작, 재검증만 |
| SCR-SALE-02 | v3 | 24(기존) | 판매 이력, 계속 쌓임 — 재검증만 |
| SCR-MASTER-03 | v3 | 28(기존) | 상세코드 목록, 대분류당 누적 — 재검증만 |
| SCR-ACCOUNT-01 | v3 | 34(신규) | `SYS_ADMIN` 전역 보기 시 전체 영농경영계정(ADR-0117 결정2) |
| SCR-ACCOUNT-03 | v3 | 27(신규) | 초대 이력, 계속 쌓임 |
| SCR-RISK-01 | v3 | 39(신규) | 시장위험 알림, 시세 변동마다 누적 |
| SCR-EQUIP-01 | v2 | 26(신규) | 장비별 사용이력 집계 |
| SCR-GROW-02 | v2 | 32(신규) | 생육조사 추이, 조사마다 누적 |
| SCR-PROFIT-01 | v2 | 48(신규) | 작형별 손익, 연도 누적 시 많아짐 |
| SCR-QUAL-01 | v2 | 36(신규) | 품질검사, 수확기록마다 누적 |
| SCR-SALE-01 | v2 | 57(신규) | 판매 등록 목록, 계속 쌓임 |
| SCR-SETTLE-02 | v2 | 33(신규) | 입금 내역, 계속 쌓임 |
| SCR-STORE-01 | v2 | 22(신규) | 저장로트 목록, 페이지 경계(20)를 살짝 넘는 수준으로 시연 |
| SCR-STORE-02 | v2 | 64(신규) | 입출고 이벤트 이력, 사건마다 누적 — 가장 빠르게 쌓이는 로그 |
| SCR-NOTIF-01-M | Mobile | 46(신규) | 모바일 알림 목록, 계속 쌓임 |

**제외(검토했으나 적용 안 함)**: SCR-CLOSE-01(마감은 월 단위, 3년 보존이어도 36건 이하), SCR-HOME-PC-01·SCR-SALE-03(목록이 아니라 대시보드/채널 집계 카드), SCR-WORK-02(작업일지 1건의 수정 이력, 건당 적음), SCR-MASTER-01(대분류는 수가 고정적, ADR-0127에서 이미 확인), SCR-CLOSE-02·SCR-DISASTER-01·SCR-FIELD-02·SCR-LABOR-01·SCR-PEST-02·SCR-QUAL-02·SCR-STORE-03(승인대기·재해·계약 등 본래 소량인 목록), SCR-WORK-M-01·SCR-RISK-M-01·SCR-HOME-M-01·그 외 모바일 카드 화면(목록 열람이 아니라 입력 폼이거나 바로가기 카드).

### 결정 이유

- `totalCount`를 명시 prop으로 새로 둔 것은, 캡션 문구 파싱(ADR-0126 때 급하게 쓴 방식)이 "목록 (총 {표본수}건)" 자동 폴백과 뒤섞여 실제 업무량을 반영하지 못하는 경우가 많았기 때문이다 — 명시 prop이 더 명확하고, 앞으로 화면을 늘릴 때마다 캡션 문구를 정확히 맞춰 써야 하는 부담이 없다.
- 15개 화면만 선정한 것은, 모든 화면에 억지로 큰 숫자를 넣으면 "로그성 데이터"와 "원래 수가 적은 기준정보·승인대기 목록"의 차이가 와이어프레임에서 사라지기 때문이다 — Pagination이 아무 데서나 보이면 그 자체가 신호를 잃는다.

### 영향

- `_TemplatePC_v2.dc.html`, `_TemplateTabbedSplit_v1.dc.html`, `_TemplateMobile_v2.dc.html`(Pagination 신규 배선), `_TemplatePC_v3.dc.html`(`totalCount` prop 추가, 기존 캡션 파싱은 유지) — 4개 템플릿 전체가 전역 공유이므로 이 템플릿을 쓰는 모든 화면에 "기능 가능"이 전파된다.
- 화면 데이터 15개 수정(표 참고). 나머지 화면은 변경 없음(회귀 없음).
- 업무 데이터·API·DDL 변경 없음.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음
- [ ] 데이터 모델·데이터 사전 — 해당 없음
- [ ] API·화면 문서 — 해당 없음
- [x] 설정·코드 — Artifact 라이브 템플릿 4개 + 화면 15개
- [ ] 테스트 — 해당 없음

### 검증 방법

- `render.js`로 60개 화면 전체 재검증.
- 15개 대상 화면 전부에서 Pagination 블록이 실제로 나타나는지, 제외 화면에서는 나타나지 않는지 개별 확인.
- `design_check.py`/`role_check.py` 재실행.

## ADR-0129. Dashboard/경영분석 패턴 v1.0 — KPI Delta·Exception 배너·Chart

- **상태**: Accepted (2026-11-02 사용자 일괄 승인)
- **일자**: 2026-10-30
- **관련 ADR/BMD**: ADR-0111(카탈로그, `CMP-CPX-005 KpiCard`·`CMP-CPX-006 Chart`가 이 ADR의 출발점), ADR-0118(Design Token, Chart 색상이 이 토큰을 그대로 씀), ADR-0126(Table/Master-Detail — "단순 Table 나열"에서 벗어나는 것이 이번과 같은 방향)

### 문맥

사용자가 Dashboard·경영분석 성격의 화면 6개(SCR-HOME-PC-01, SCR-COST-01, SCR-SALE-03, SCR-PROFIT-01, SCR-GROW-02, SCR-RISK-01)를 "단순 Table 나열"에서 "의사결정 중심 UI"로 바꾸도록 10개 원칙과 함께 지시했다. 사전 조사 결과:

- SCR-HOME-PC-01은 `kpis`가 비어 있고 대신 "구분/금액/구분2/금액2"라는 **폭만 넓은 2쌍-4열 테이블**로 총매출·순이익을 보여주고 있었다 — 이것이 "단순 Table 나열"의 전형이었다.
- SCR-PROFIT-01도 마찬가지로 총비용·총매출·순이익·확정도라는 이 화면의 핵심 수치가 `kpis`가 아니라 `columns`/`rows` 표(1행)에 들어 있었다. `kpis`에는 오히려 손실 요인(저장 손실·재해 손실)만 있었다.
- SCR-SALE-03(채널 비교)·SCR-COST-01(비용 14항목)은 `kpis`도 비교/구성을 보여주는 장치도 없이 표만 있었다.
- SCR-GROW-02·SCR-RISK-01은 이미 `kpis`를 쓰고 있어 상대적으로 가까웠지만, 전기 대비 증감(Delta)이나 예외 우선순위 표시는 없었다.
- `component_catalog.md`에 `CMP-CPX-005 KpiCard`·`CMP-CPX-006 Chart`가 이미 있었지만, 실제 템플릿(`_TemplatePC_v2`/`v3`)의 `kpis` 렌더러는 라벨/값/비고 3줄뿐이었고 Chart는 아예 배선된 적이 없었다.

### 결정

**1~3. KPI 카드 — 3~5개, 24~28px, Delta 줄**

기존 `kpis` 배열(label/value/note)에 선택 필드 3개를 추가한다: `delta`(증감 텍스트, 예: "+8%"), `deltaLabel`(비교 기준, 예: "전월 대비"), `deltaDirection`(`up`/`down`/`flat`). `delta`가 있으면 값 아래에 **방향 아이콘+색**(up=`--color-success`, down=`--color-danger`, flat=`--color-text-muted`)으로 된 줄을 추가로 그린다 — 기존 `note`(참고 설명)는 그대로 유지하고 그 아래 또 한 줄로 둔다(한쪽이 없어도 깨지지 않음). 값 크기는 기존에 이미 `--font-kpi-size`(26px)를 쓰고 있어 원칙2(24~28px)를 추가 조치 없이 만족한다 — 재확인만 한다. 화면당 3~5개로 선별한다(기존에 kpis가 1~2개뿐이던 화면은 `columns` 표에 있던 핵심 수치를 꺼내 kpis로 승격한다, 결정7).

**4. 원인 설명(단순 수치보다)**: `note`·`delta` 필드를 "숫자만"이 아니라 원인·기준을 설명하는 문구로 채운다(예: SCR-PROFIT-01 손실요인 쪽에 "순이익과 별도, ADR-0055" 같은 설명). 새 메커니즘이 아니라 기존 `note` 필드의 용도를 명확히 한 것이다.

**5. 비용/손익 구성비 Chart, 6. 작형/필지 비교 — `CMP-CPX-006 Chart` 확장**: 화면에 새 선택 prop `charts`(배열)를 추가한다. 각 항목은 `{ title, type: 'composition'|'comparison', items: [{ label, value, pct }] }`다.
- `composition`(구성비): 가로 스택 바 1개 + 범례(SCR-COST-01 "비용 구성 — 직접비/배분비", SCR-PROFIT-01 "손익 구성").
- `comparison`(비교): 항목별 가로 막대를 나란히(SCR-SALE-03 "채널별 순수익 비교", SCR-GROW-02 "이 작형 vs 평균 수확량" — 원칙6의 작형 비교 사례).
- 정적 목업이라 `pct`는 화면 데이터에 미리 계산해 넣는다(실시간 계산 없음, Button System의 Loading과 같은 종류의 한계).

**7. 예외/이상·지연 우선 표시**: 새 선택 prop `exceptions`(배열, `{ text, severity: 'warning'|'danger' }`)를 추가한다. 있으면 KPI 카드보다 **먼저**(화면 상단, notice 배너 바로 아래) 그린다 — 정상 KPI를 보기 전에 "지금 봐야 할 것"이 먼저 눈에 들어오게 한다(SCR-HOME-PC-01 "승인 대기 5건", SCR-PROFIT-01 "저장 손실 120kg", SCR-RISK-01 "위험등급 '높음' 1건, ADR-0052 알림 발송됨").

**8~9. Border 중첩 금지, Card 간격**: `dashboard.css`의 `.dash-kpi-row`/`.dash-section` 컨테이너 자체에는 border를 주지 않는다 — border는 각 `.dash-kpi-card`/`.dash-chart-card`에만 1겹으로 준다(기존에도 중첩은 없었으나 이번에 Chart 카드를 새로 추가하면서 규칙으로 명문화). 카드 사이 간격은 `--space-4`(16px) 이상을 기본으로 한다(기존 KPI 줄의 `gap:12px`보다 넓힘).

**10. Chart Color = Design Token**: `analytics.css`의 막대·스택 색상은 새 토큰을 만들지 않고 기존 Design Token(ADR-0118)을 정해진 순서로 순환해 쓴다 — `--color-primary`, `--color-info`, `--color-warning`, `--color-success`, `--color-danger`, `--color-neutral-600`(최대 6개 카테고리). 7개 이상 비교가 필요한 화면은 범위 밖으로 남긴다(이번 6개 화면 중 가장 많은 게 SCR-COST-01의 2개 구성 항목·SCR-SALE-03의 3개 채널이라 한도 내).

**적용 대상 6개 화면 — 구체적 반영**

| 화면 | KPI(3~5개) | Exception | Chart |
|---|---|---|---|
| SCR-HOME-PC-01 | 총매출(전월대비+8%)·순이익(전월대비-3%)·승인대기 5건 | "승인 대기 5건 — 처리 필요" | — (요약 화면이라 생략) |
| SCR-COST-01 | 총비용·직접비 비중(90%)·배분비 비중(10%) | — (일반 현황, 예외 없음) | composition: 비용 구성(직접비/배분비) |
| SCR-SALE-03 | 비교 채널 수·최고 순수익 채널·평균 순수익 | — | comparison: 채널별 순수익 비교 |
| SCR-PROFIT-01 | 총매출·총비용·순이익(전월대비+12%)·확정도 | "저장 손실 120kg·재해 추정손실 ₩1,500,000 — 순이익과 별도(ADR-0055)" | composition: 손익 구성 |
| SCR-GROW-02 | 최근 초장(전차 대비+6cm)·원물 수확 합계·품질 | — | comparison: 이 작형 vs 평균 수확량 |
| SCR-RISK-01 | 내부원가·시장가 대비 차이(-18%)·위험 '높음' 건수 | "위험등급 '높음' 1건 — 알림 발송됨(ADR-0052)" | — |

기존 `columns`/`rows` 표가 핵심 수치를 담고 있던 SCR-HOME-PC-01·SCR-PROFIT-01은 그 표를 제거하고 KPI 카드로 대체한다(표 자체가 "단순 나열"의 원인이었으므로). 나머지 화면은 기존 목록/상세 표를 유지하되 그 위에 KPI·Exception·Chart를 추가한다.

**ADR-0128과의 관계(결정 변경, 삭제 아님)**: SCR-PROFIT-01은 ADR-0128에서 `totalCount: 48`로 Pagination을 적용한 화면이었다(총비용·총매출·순이익·확정도가 담긴 `columns`/`rows` 표 기준). 이번 ADR이 그 표를 KPI 카드로 대체하면서 표 자체가 없어지므로, SCR-PROFIT-01의 Pagination 적용도 함께 철회한다 — ADR-0128의 결정이 틀렸던 게 아니라, 그 표가 다른 형태(KPI)로 바뀌면서 전제가 사라진 것이다. ADR-0128 문서 자체는 고치지 않는다(이 ADR이 그 변경을 기록한다, CLAUDE.md "결정 변경은 새 ADR로 남긴다").

### 결정 이유

- Delta·Exception·Chart를 전부 **선택(optional) prop**으로 추가한 것은, 기존 kpis만 쓰는 51개 다른 화면에 회귀를 만들지 않기 위해서다(ADR-0125/0126/0128 때와 같은 원칙 — 새 기능은 opt-in).
- SCR-HOME-PC-01·SCR-PROFIT-01의 핵심 수치를 `columns` 표에서 `kpis`로 옮긴 것은, 사용자가 지적한 "단순 Table 나열"의 실제 원인이 그 두 화면에서는 "표에 있어야 할 게 아니라 눈에 띄는 요약 카드에 있어야 할 숫자"였기 때문이다.
- Chart 색상을 새로 만들지 않고 기존 6개 Design Token을 순환한 것은, 색상이 늘어날수록 "Danger=빨강"처럼 이미 익힌 의미가 희석되기 때문이다 — 비교·구성 Chart는 많아야 6개 카테고리로 범위를 제한해 토큰 재사용만으로 충분하게 했다.

### 영향

- `docs/design/ui/component_catalog.md` — `CMP-CPX-005 KpiCard`(Delta 필드 추가), `CMP-CPX-006 Chart`(composition/comparison 변형 추가), 신규 `CMP-FDB-006 ExceptionBanner`.
- `docs/design/ui/styles/dashboard.css`, `analytics.css` 신규.
- Artifact 라이브 템플릿 2개(`_TemplatePC_v2`, `_TemplatePC_v3`) — `kpis` 렌더러에 Delta 추가, `exceptions`·`charts` 신규 배선. 전역 공유라 이 템플릿을 쓰는 다른 화면에도 능력 자체는 전파되지만, 데이터를 채우지 않은 화면은 기존과 동일하게 보인다.
- 화면 데이터 6개 수정. SCR-HOME-PC-01·SCR-PROFIT-01은 기존 `columns`/`rows` 제거.
- 업무 계산식·KPI 정의·API 변경 없음 — 기존 값(총매출 ₩8,240,000 등)을 그대로 재사용하고 표시 위치·방식만 바꿨다. Delta·비교 수치(전월 대비 +8% 등)는 이번에 새로 더한 대표값(샘플)이며 실제 산출 로직은 구현 단계 몫이다.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음
- [ ] 데이터 모델·데이터 사전 — 해당 없음
- [ ] API·화면 문서 — 해당 없음
- [x] 설정·코드 — `component_catalog.md`, `docs/design/ui/styles/*.css`, Artifact 라이브 템플릿 2개 + 화면 6개
- [ ] 테스트 — 해당 없음

### 검증 방법

- `render.js`로 60개 화면 전체 재검증.
- 6개 대상 화면에서 KPI Delta·Exception 배너·Chart가 실제로 나타나는지, 기존 51개 화면은 회귀 없이 그대로인지 확인.
- `design_check.py`/`role_check.py` 재실행.

## ADR-0130. Status/Workflow UI 표준화 v1.0

- **상태**: Accepted (2026-11-02 사용자 일괄 승인)
- **일자**: 2026-10-30
- **관련 ADR/BMD**: ADR-0111(카탈로그, `CMP-DIS-001 StatusBadge`·`CMP-CPX-003 DiffViewer`·`CMP-CPX-004 ApprovalPanel`이 이 ADR의 출발점), ADR-0118(Design Token), ADR-0123(Button Component System, 전이 Action 분리의 Weight/Intent 재사용), ADR-0121(Danger 라벨 자동 감지, 반려/취소 계열과 겹치지 않게 조정), ADR-0126(ADR-0129와 같은 "한 겹 Border" 원칙 재사용)

### 문맥

사용자가 Status Badge 색상 체계와 승인/워크플로 UI 패턴(Stepper·ApprovalPanel·Before/After·Audit Timeline)을 5개 화면(SCR-SALE-02, SCR-SETTLE-01, SCR-QUAL-02, SCR-STORE-03, SCR-CLOSE-02)에 표준화하도록 지시했다. 사전 조사 결과:

- Status 색상은 이미 두 군데 흩어져 있었다 — `_TemplatePC_v2`의 맥락헤더 배지(`STATUS` 상수, 상태 코드별 명시 매핑)와 `_TemplatePC_v3`/`_TemplateTabbedSplit_v1`의 상세필드 배지(`STATUS_BUCKET`, 라벨 텍스트 정규식). 아이콘+텍스트 병기는 이미 되고 있었지만, **"대기"가 색 분류에서 빠져 있어 기본 회색으로 떨어지고 있었고**(사용자 요구: Warning), **"마감"이 "예정"과 같은 회색을 썼다**(사용자 요구: 둘을 구분하는 Slate 신설).
- 5개 화면을 나눠 보면 성격이 둘로 갈린다: **SCR-SALE-02·SCR-SETTLE-01**은 "판매 등록→판매 확정→정산→입금 완료"라는 한 흐름의 각 단계이고(본인이 자기 레코드를 다음 단계로 넘기는 self-service 전이), **SCR-QUAL-02·SCR-STORE-03·SCR-CLOSE-02**는 다른 사람이 요청한 것을 검토하는 승인 게이트다(`CMP-CPX-004`가 이미 "요청자 본인 LOCKED"로 정의해 둔 그 패턴). 둘을 같은 UI로 섞으면 안 된다.
- SCR-QUAL-02는 "변경" 열에 이미 `"2등급 → 1등급"`처럼 Before/After 데이터가 **문자열로만** 들어 있었다 — `CMP-CPX-003 DiffViewer`가 이미 이 화면을 예시로 카탈로그에 올라 있었는데 실제로 그려주는 템플릿 코드는 없었다.
- SCR-CLOSE-02는 "반려·취소 기능을 두지 않는다(2026-09-30 확정)"는 기존 결정이 있어 `[반려][승인]` 2버튼이 아니라 `[승인]` 1버튼 구조다 — ApprovalPanel은 두 가지 버튼 구성을 다 받아야 한다.

### 결정

**1. StatusBadge 6-Bucket(CMP-DIS-001)** — 신규 토큰 없이 기존 Design Token만 재배치한다.

| Bucket | 적용 상태 | 색(텍스트/테두리) | 배경 | 아이콘 |
|---|---|---|---|---|
| Neutral | 예정·계획(PLANNED) | `--color-text-muted`/`--color-border-default` | 흰색(채움 없음) | ○ |
| Info | 진행중(IN_PROGRESS) | `--color-info`/`--color-info-border` | `--color-info-bg` | ◐ |
| Success | 완료·확정·승인·수확·정산·재오픈(CONFIRMED/APPROVED/HARVESTED/SETTLED/COMPLETED) | `--color-success`/`--color-success-border` | `--color-success-bg` | ✓ |
| Warning | 대기·지연(PENDING/DELAYED) | `--color-warning`/`--color-warning-border` | `--color-warning-bg` | ◷ |
| Danger | 반려·거절·실패·취소·회수(REJECTED/FAILED/CANCELLED) | `--color-danger`/`--color-danger-border` | `--color-danger-bg` | ✕ |
| **Slate(신규)** | 마감(CLOSED) | `--color-text-strong`/`--color-border-strong` | `--color-neutral-100`(채움, Neutral과 구분) | ■ |

"취소"는 Danger 그대로 둔다(ADR-0121이 이미 Danger 버튼 감지에 쓰는 같은 어휘라 바꾸면 두 체계가 어긋난다) — 사용자가 새로 요구한 건 "마감"을 "예정"과 분리하는 것이었고, 거기에만 Slate를 신설한다. "대기"를 Warning 버킷에 새로 추가한다(기존엔 매칭 regex가 없어 기본 회색으로 떨어지고 있었다 — 색 분류 누락이었지, 의도된 Neutral이 아니었다).

**2. WorkflowStepper(CMP-CPX-007, 신규)** — self-service 전이 화면(SCR-SALE-02, SCR-SETTLE-01) 전용. "판매 등록→판매 확정→정산→입금 완료"를 가로 단계로 그린다(완료=Success 아이콘, 현재=Primary 링, 이후=Neutral 윤곽). 데이터는 화면마다 `workflowSteps` 배열로 받는다 — 정적 목업이라 "지금 어느 단계인지"는 화면 데이터가 미리 표시한다(실시간 계산 없음).

**3. 전이 Action을 일반 수정 Button과 분리**: `detailActions` 항목에 `transition: true`를 추가할 수 있게 한다. 이 플래그가 있는 Action(예: "판매 확정", "정산 확정")은 상세 패널 상단의 일반 Action 행이 아니라 **Stepper 바로 아래, 전용 CTA 영역**에 "▶ {label}" 형태로 단독 배치한다 — Weight는 여전히 Button System의 `filled`(Primary)지만, 자리와 아이콘이 달라 "수정"류와 섞이지 않는다.

**4. ApprovalPanel(CMP-CPX-004 확장)** — 승인 게이트 화면(SCR-QUAL-02, SCR-STORE-03, SCR-CLOSE-02) 전용. `detailActions`에서 라벨이 "승인"/"반려"로 끝나는 Action(단독 "승인"·"반려"뿐 아니라 "재오픈 승인"처럼 복합 라벨도 포함 — SCR-CLOSE-02가 실제로 이 형태다)을 자동으로 골라 하단의 별도 카드(`.approval-panel`, Border 1겹)에 모은다 — 사용자가 지정한 순서 그대로 **`[반려] [승인]`**(반려=`outline+danger`, 승인=`filled+neutral`, Button System 그대로 재사용)로 배치해 Danger/Destructive를 Primary와 분명히 구분한다. 승인만 있고 반려가 없는 화면(SCR-CLOSE-02, 기존 2026-09-30 결정 그대로)은 패널에 승인 버튼 하나만 둔다 — 두 버튼 강제하지 않는다. LOCKED(본인 요청) 상태는 ADR-0126의 `is-locked` 어휘를 그대로 재사용한다.

**5. DiffViewer(CMP-CPX-003) 실제 배선** — SCR-QUAL-02의 "변경" 문자열(`"2등급 → 1등급"`)을 `diffItems: [{label, before, after}]` 구조로 바꾸고, 상세 패널에 Before(취소선·무채색)/화살표/After(강조·Success색) 형태로 그린다. 카탈로그에 이미 있던 정의를 처음 실제로 그리는 것이다.

**6. AuditTimeline(CMP-CPX-008, 신규)** — 5개 화면 모두에 적용한다. `auditTimeline: [{time, actor, action, reason}]` 배열을 세로 타임라인(점+연결선, 시간순)으로 그린다. 정적 목업이라 실제 서버의 `audit_log` 조회는 하지 않고 대표 이력만 보여준다(ADR-0058이 이미 정의한 상태변경 감사 필드를 화면에 처음 시각화하는 것).

**7. 업무 데이터 불변**: 상태 전이 로직·API·권한 코드는 바꾸지 않는다. `transition`/`workflowSteps`/`diffItems`/`auditTimeline`은 전부 표시 전용 신규 선택 필드다.

### 결정 이유

- StatusBadge를 두 군데(맥락헤더 `STATUS`, 상세필드 `STATUS_BUCKET`)에서 **같은 6-Bucket표**로 맞춘 것은, 같은 "대기"가 화면 위치에 따라 다른 색으로 보이면 그 자체가 "색만으로 구분하면 안 된다"는 원칙을 어기는 것이기 때문이다.
- self-service 전이(Stepper)와 승인 게이트(ApprovalPanel)를 다른 컴포넌트로 나눈 것은, 사용자가 든 두 예시("판매확정/정산확정을 수정 버튼처럼 보이지 않게" vs "[반려][승인]을 Primary와 구분") 자체가 서로 다른 문제였기 때문이다 — 하나는 "내 레코드를 다음 단계로", 하나는 "남의 요청을 심사"다.
- `transition` 플래그를 라벨 정규식이 아니라 명시 값으로 둔 것은(ADR-0121의 `DANGER_RE`와 달리), 전이 Action은 화면마다 1개뿐이고 수가 적어 정규식 추론보다 명시가 더 안전하고 읽기 쉽기 때문이다.

### 영향

- `docs/design/ui/component_catalog.md` — `CMP-DIS-001`(6-Bucket 표), `CMP-CPX-003`(실제 배선 사례 추가), `CMP-CPX-004`(승인 전용/승인+반려 변형), 신규 `CMP-CPX-007 WorkflowStepper`·`CMP-CPX-008 AuditTimeline`.
- `docs/design/ui/styles/status.css`, `workflow.css` 신규.
- Artifact 라이브 템플릿 3개(`_TemplatePC_v2` STATUS 상수, `_TemplatePC_v3`·`_TemplateTabbedSplit_v1` STATUS_BUCKET) — 색상 매핑 수정은 전역 공유라 이 템플릿을 쓰는 모든 화면에 전파(기존 화면 대부분은 이미 올바르게 분류돼 있어 "대기"·"마감"류만 실제로 색이 바뀐다). Stepper·ApprovalPanel·DiffViewer·AuditTimeline은 `_TemplatePC_v3`에만 배선(5개 대상 화면 전부 이 템플릿) — ApprovalPanel의 "~승인"/"~반려" 자동 감지는 `_TemplatePC_v3`를 쓰는 다른 화면(예: SCR-ACCOUNT-01의 "검증 승인"/"검증 반려")에도 같은 패널 UI로 전파된다. 의도된 전역 적용이며, 각 화면의 승인/반려 업무 로직 자체는 바꾸지 않는다.
- 화면 데이터 5개 수정.
- 상태 전이 로직·API·권한 변경 없음.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음
- [ ] 데이터 모델·데이터 사전 — 해당 없음
- [ ] API·화면 문서 — 해당 없음
- [x] 설정·코드 — `component_catalog.md`, `docs/design/ui/styles/*.css`, Artifact 라이브 템플릿 3개 + 화면 5개
- [ ] 테스트 — 해당 없음

### 검증 방법

- `render.js`로 60개 화면 전체 재검증 — STATUS_BUCKET 색상 변경이 다른 화면을 깨지 않는지 특히 확인.
- 5개 대상 화면에서 Stepper/ApprovalPanel/DiffViewer/AuditTimeline이 실제로 나타나는지, "대기"·"마감" 배지 색이 바뀌었는지 확인.
- `design_check.py`/`role_check.py` 재실행.

## ADR-0131. 모바일 현장화면 패턴 v1.0

- **상태**: Accepted (2026-11-02 사용자 일괄 승인)
- **일자**: 2026-10-30
- **관련 ADR/BMD**: ADR-0111(카탈로그), ADR-0118(Design Token, `--height-xl` 추가가 이 ADR의 유일한 신규 토큰), ADR-0123(Button Component System, Size 축 확장), ADR-0065(현장 입력 오프라인 저장·동기화 범위 — Offline/Sync 배너가 이 ADR의 기존 개념을 처음 시각화)

### 문맥

사용자가 모바일 현장화면 7개(SCR-HOME-M-01, SCR-WORK-M-01, SCR-HARV-M-01, SCR-GROW-M-01, SCR-PEST-M-01, SCR-DISASTER-M-01, SCR-STORE-M-01)를 15개 원칙으로 개선하도록 지시했다. `_TemplateMobile_v2`와 7개 화면을 점검한 결과, **상당수는 이미 되어 있었다**:

- Bottom Navigation은 이미 정확히 "오늘·농장·+기록·알림·더보기" 5개 탭이다(`TAB_LABELS` 상수, 변경 불필요).
- Context Line(계정·필지·작형·생육단계)과 하단 Primary Action은 이미 스크롤 영역 밖에 고정된 구조라 원칙5·6·12는 구조적으로 이미 충족돼 있었다.
- 날짜 필드는 대부분 이미 "기본값 오늘"이고, 숫자 입력 컴포넌트(`CMP-INP-003`/`007`)는 `component_catalog.md`에 이미 "모바일 숫자 키패드" 요구가 있다(ADR-0125) — 원칙7·11은 재확인만 필요했다.
- PEST-M-01의 "발생정도"(3종)는 이미 Segmented, "병해충"(9종)은 이미 SearchableSelect다 — §0.1 선택 기준표가 이미 맞게 골라져 있었다.

**실제로 비어 있던 것**은 다음 5가지였다: (1) 하단 Primary Action이 44px로, 사용자가 요구한 48~52px 범위 밖이었다. (2) 사진 촬영이 모든 화면에서 "+ 사진 추가" 같은 **작은 카드 한 줄**이었다(원칙8 위반). (3) Offline/Sync 상태를 보여주는 `stateBanner`/`SB` 메커니즘이 템플릿에 이미 있었는데 **어느 화면도 쓰고 있지 않았고**, `sync`가 대기/완료/실패를 구분하지 못하는 단일 상태였다. (4) DISASTER-M-01의 "재해유형"(5종)이 Radio(PC 전용 변형, §0.1)였다 — 모바일은 Segmented가 맞다. (5) GROW-M-01의 "생육단계"(4종)가 Select였다 — 역시 Segmented 전환 대상.

### 결정

**1. Primary Action `xl`(48px, 신규)** — ADR-0123의 Size 축(`sm`/`md`/`lg`)에 모바일 하단 Primary 전용 `xl`을 추가한다. `tokens.css`에 `--height-xl: 48px`를 새로 둔다(이 ADR의 유일한 신규 토큰 — 사용자가 "48~52px"로 명시했고 기존 3단계 중 어느 것도 이 범위가 아니었다). 기존 `lg`(44px)는 그대로 둔다(아이콘 버튼 등 다른 용도가 이미 쓰고 있어 건드리면 회귀가 생긴다).

**2. PhotoCTA 대형화(원칙8)** — 7개 화면 전부 사진 입력을 `cards` 배열의 평범한 한 줄로 표현하고 있었다. 새 카드 플래그 `photoCta: true`를 추가하면 그 카드만 큰 버튼(최소 72px 높이, 32px 카메라 아이콘, Primary 점선 테두리)으로 그린다 — `cards` 데이터 구조 자체는 바꾸지 않고 플래그 하나만 더한다.

**3. Offline/Sync 4-상태(원칙13·14)** — 기존 `SB`(상태배너) 객체의 `sync` 단일 키를 `syncPending`(대기, Info)·`syncDone`(완료, Success)·`syncFailed`(실패, Danger) 3개로 나눈다. `offline`은 기존 Info(파란색)에서 **Warning(주황)**으로 바꾼다 — 단순 정보가 아니라 "지금 못 하는 게 있다"는 신호라 ADR-0130의 6-Bucket 색 의미와 맞춘다. 이 메커니즘은 ADR-0065가 이미 정의한 오프라인 저장·동기화 개념을 처음으로 화면에 실제로 그리는 것이다(지금까지 어느 화면도 `stateBanner`를 쓰지 않고 있었다).

**4. Segmented 전환(원칙9·10)** — DISASTER-M-01 "재해유형"(5종, Radio→Segmented), GROW-M-01 "생육단계"(4종, Select→Segmented). 둘 다 §0.1 선택 기준표의 "2~5개·모바일 입력" 행에 정확히 해당한다 — 새 기준을 만든 게 아니라 기존 기준을 뒤늦게 적용하는 것이다. 다른 Select 필드(작형·작업코드·로트 등)는 후보 수가 가변적이거나 많아 그대로 둔다.

**5. 이미 충족된 원칙은 재확인만** — 원칙1·2·5·6·7·11·12·15는 구조 변경 없이 "이미 맞다"는 것을 검증하는 것으로 처리한다(문맥 참고). 원칙15(PC 축소 금지)는 이 프로젝트의 기존 UI/UX 메모(2026-10-27 사용자 지시, `_TemplateMobile_v2`가 PC 템플릿과 완전히 분리된 레이아웃을 쓰는 것 자체)로 이미 보장되고 있다.

**6. CSS 파일**: `docs/design/ui/styles/mobile-entry.css`(사용자가 쓴 `patterns/mobile-entry.css`는 기존 배치 관례로 정규화) — PhotoCTA·Offline/Sync 배너·`xl` 버튼의 클래스를 정의한다. Mobile Design Token은 새로 만들지 않고 PC와 **같은** `tokens.css`를 그대로 참조하되(사용자 지시 "PC와 동일한 Token 사용"), Spacing·Touch Size만 모바일 쪽 값(`--touch-target-mobile`, 이번에 추가한 `--height-xl`)을 쓴다 — 색상·타이포 토큰은 전혀 손대지 않는다.

### 결정 이유

- 상당수 원칙이 "이미 되어 있었다"는 걸 그대로 보고한 것은, 없는 문제를 새로 만들지 않기 위해서다 — 이미 맞는 걸 다시 설계하면 기존 ADR-0065/0078/0125와 충돌할 위험만 생긴다.
- `offline`을 Info에서 Warning으로 바꾼 것은, ADR-0130에서 막 정한 6-Bucket 색 의미(Warning=지금 당장 신경 써야 함)와 Offline 상태의 실제 의미가 일치하기 때문이다.
- PhotoCTA를 `cards`의 새 플래그로 처리하고 `fields` 구조로 옮기지 않은 것은, 이미 5개 화면이 같은 패턴(카드 한 줄)을 쓰고 있어서 한 곳만 구조를 바꾸면 템플릿 두 가지 방식을 다 지원해야 하는 부담이 생기기 때문이다.

### 영향

- `docs/design/ui/styles/tokens.css` — `--height-xl: 48px` 추가(유일한 신규 토큰).
- `docs/design/ui/styles/mobile-entry.css` 신규.
- `docs/design/ui/component_catalog.md` — §0.1에 "모바일은 2~5개도 Segmented 우선" 재확인 각주, `CMP-FIL-001/002`에 PhotoCTA 대형화 인용.
- Artifact 라이브 템플릿 1개(`_TemplateMobile_v2`) — `xl` 버튼, PhotoCTA, SB 4-상태 배선. 전역 공유라 7개 대상 화면 외 다른 모바일 화면에도 능력은 전파되지만, 데이터를 채우지 않으면 기존과 동일하다.
- 화면 데이터 7개 수정(Segmented 전환 2건 포함).
- 업무 데이터·API·상태 전이 로직 변경 없음.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음
- [ ] 데이터 모델·데이터 사전 — 해당 없음
- [ ] API·화면 문서 — 해당 없음
- [x] 설정·코드 — `tokens.css`, `mobile-entry.css`, `component_catalog.md`, Artifact 라이브 템플릿 1개 + 화면 7개
- [ ] 테스트 — 해당 없음

### 검증 방법

- `render.js`로 60개 화면 전체 재검증.
- 7개 대상 화면에서 `xl` 버튼·PhotoCTA·Offline/Sync 배너·Segmented 전환이 실제로 나타나는지 확인.
- `design_check.py`/`role_check.py` 재실행.

## ADR-0132. 반응형 레이아웃 시스템 v1.0

- **상태**: **Partially Superseded by ADR-0134**(결정4 파일 배치: 평면 구조 → `components/`·`patterns/` 하위폴더. Breakpoint·App Shell·Master-Detail 비율 결정 자체는 그대로 유효) — 인덱스 표와 동기화(2026-11-02)
- **일자**: 2026-10-30
- **관련 ADR/BMD**: ADR-0115(PC 표준 셸 — Sidebar+Main의 기존 형태, 이번 결정이 그 위에 Breakpoint를 얹는다), ADR-0126(Master-Detail Pattern System — list:detail 비율·"모바일은 별도 화면" 결정을 그대로 유지), ADR-0118(Design Token — Spacing/Radius 토큰 재사용, 신규 색상·타이포 토큰 없음), ADR-0131(모바일 전용 트랙 — Bottom Nav·`mobile-entry.css`가 이미 Mobile 티어를 담당)

### 문맥

사용자가 지시했다: 현재 설계 CSS가 고정 1280×800(PC)/390×844(모바일) Artboard 중심이라, 실제 Responsive Web UI 구조로 개선하라. Breakpoint는 Mobile(0~767px)·Tablet(768~1023px)·Desktop(1024px 이상)·Wide Desktop(1440px 이상, 선택)으로 명시했다. 단, 와이어프레임 검토용 Artboard 크기는 유지하고 — Production CSS만 고정 Width 의존을 없앤다. 대상 파일로 `layout.css`, `responsive.css`, `patterns/master-detail.css`를 지정하고, `@media` 적용 후 SCR-FIELD-01·SCR-CYCLE-02·SCR-COST-01·SCR-SALE-02·SCR-GROW-M-01 5개 화면의 Breakpoint별 변화를 표로 보고하라고 했다.

현재 상태를 점검한 결과:

- `layout.css`/`responsive.css`는 **존재하지 않는다** — 신규 작성 대상이다.
- "Sidebar + Main" App Shell은 이미 있다 — `_TemplatePC_v2`/`_TemplatePC_v3`/`_TemplateTabbedSplit_v1` 3개 템플릿 모두 상단 App Bar + 좌측 접이식 내비게이션(`navWidth`/`toggleNav`/`navToggleJustify`, ADR-0115 "PC 표준 셸")을 인라인 스타일로 갖고 있다. 하지만 이 접힘은 사용자가 버튼을 눌러야만 일어나는 수동 토글이고, **Breakpoint에 따라 자동으로 반응하지는 않는다** — 항상 Desktop 폭(1280px)을 전제로 그려져 있다.
- `master-detail.css`(ADR-0126)는 이미 있지만 `max-width: 480px`에서 상세 패널을 숨기는 임시 방어 규칙 하나뿐이고, 새 4단 Breakpoint 체계와 맞지 않는다. 더구나 실제 템플릿(`_TemplatePC_v3`)은 이 CSS의 `.md-layout`/`.md-list-pane` 클래스를 참조하지 않고 같은 62%/flex-auto 분할을 인라인으로 다시 그린다 — 이 세션의 다른 ADR들(예: ADR-0131의 `stateBanner`)에서도 반복된, "스펙 CSS 파일과 와이어프레임 인라인 스타일이 같은 결과를 서로 다른 방식으로 낸다"는 기존 패턴이다.
- Tablet(768~1023px)에 대응하는 화면은 이 프로젝트의 56개 MVP 화면 어디에도 없다 — PC/모바일 두 트랙만 있다(ADR-0126). 즉 Tablet은 **반드시 CSS만으로** 기존 PC 화면을 적응시켜야 하는, 이번에 처음 생기는 영역이다.
- SCR-GROW-M-01은 이미 모바일 전용 화면(`_TemplateMobile_v2`, 390px 네이티브)이라 Desktop→Mobile 붕괴 대상이 아니다 — 이 화면의 "테스트"는 Mobile 폭 범위(0~767px) 안에서 기존 구조가 깨지지 않는지 재확인하는 것이지, 새로 반응형으로 만드는 것이 아니다.

### 결정

**1. Breakpoint 4단 — 리터럴 px, 각 CSS 파일 상단에 동일한 주석 표로 명시한다**(CSS 커스텀 속성은 `@media` 조건 안에서 읽을 수 없어 토큰화하지 못하고, 세 파일에 같은 값을 반복 기재하는 방식을 쓴다):
   - Mobile: 0~767px (base, mobile-first 작성)
   - Tablet: 768~1023px
   - Desktop: 1024~1439px
   - Wide Desktop: 1440px 이상(사용자가 "선택적 적용"이라 명시 — 새 구조 Tier가 아니라 Desktop 규칙 안에서 `clamp()`/`max-width`로 흡수하는 보정 레이어로만 쓴다)

**2. `layout.css`(신규)** — ADR-0115가 인라인으로 흩어 둔 "App Bar + 좌측 Nav + Main" 구조를 `.app-shell`(flex row)/`.app-sidebar`/`.app-main` 클래스로 공식화하고 Breakpoint를 건다.
   - Desktop(≥1024px): Sidebar 기본 펼침(240px). 기존 토글(`navWidth`/`toggleNav`)로 64px 아이콘 레일로 수동 축소 — 이 동작 자체는 새로 만들지 않고 기존 ADR-0115 토글을 그대로 재사용한다.
   - Tablet(768~1023px): Sidebar가 **기본값으로** 64px 아이콘 레일에서 시작한다(펼침 상태가 기본이 아니다). 같은 토글 버튼을 누르면 Main을 밀어내지 않는 오버레이 Drawer(`position: absolute`, Main 위에 덮임)로 열린다.
   - Mobile(<768px): `.app-sidebar`를 `display: none`. 내비게이션은 이미 있는 Bottom Nav(ADR-0131)가 전담하므로 이 레이어는 숨기기만 한다. `.app-shell`은 column 방향으로 전환.
   - Wide Desktop(≥1440px): `.app-main--wide-cap` 옵트인 클래스로 콘텐츠 영역에 `max-width`를 주고 중앙 정렬한다(1280px 고정 Artboard가 더 넓은 화면에서 무한정 늘어나지 않게).

**3. `responsive.css`(신규)** — Breakpoint 정의의 단일 소스(문서화 주석 표, `layout.css`/`master-detail.css`와 같은 값), 공용 가시성 유틸리티(`.hide-mobile`/`.hide-tablet-down`/`.show-mobile-only` 등), 범용 `.form-grid` 클래스(Desktop/Wide는 2열 그리드, Tablet/Mobile은 1열로 떨어진다) — SCR-CYCLE-02류의 순수 세로 폼 화면이 구현 단계에서 가져다 쓸 수 있도록 지금 정의해 둔다.

**4. `master-detail.css`(확장, 기존 파일 유지)** — 사용자가 쓴 경로 `patterns/master-detail.css`는 기존 배치 관례로 정규화한다: 이 세션에서 만든 다른 패턴 CSS(`dashboard.css`, `workflow.css`, `mobile-entry.css`)도 전부 `docs/design/ui/styles/` 바로 아래 평평하게 있고 `patterns/` 하위 폴더가 없다 — 지금 이 파일만 폴더를 분리하면 기존 8개 CSS 파일과 배치가 어긋난다.
   - Desktop(≥1024px): 기존 62:38 비율을 유지하되 `.md-list-pane { flex-basis: clamp(360px, 62%, 640px); }`로 바꿔 1024px 하한과 1440px+ 상한 양쪽에서 비율이 깨지지 않게 한다.
   - Tablet(768~1023px): "필요 시 Detail 비율 축소" — list 쪽이 더 많이 가져가도록 `.md-list-pane`을 68%로, `.md-detail-pane`을 `flex: 0 0 clamp(260px, 32%, 340px)`로 **좁힌다**(사용자가 쓴 "Detail 비율 축소"를 문자 그대로 반영 — 더 넓히는 게 아니라 더 좁힌다).
   - Mobile(<768px): 기존 `max-width: 480px` 방어 규칙의 경계를 새 Breakpoint에 맞춰 `767px`로 올린다. 동작은 그대로(`.md-detail-pane { display: none; }`) — 이 폭에서 동시 2-pane을 쓰는 화면은 설계에 없다(ADR-0126 결정 유지, 모바일은 별도 화면 트랙).

**5. Artifact 라이브 템플릿/Artboard는 건드리지 않는다** — 사용자가 "와이어프레임 검토용 Artboard 크기는 유지"라고 명시했다. 이번 3개 CSS 파일은 구현 단계(`src/styles/`로 이전 예정, `tokens.css` 헤더의 기존 관례와 동일)에서 쓸 선행 설계 자산이며, 지금 고정 폭으로 그려진 60개 화면 렌더링에는 영향이 없다.

### 결정 이유

- Sidebar의 Tablet 처리를 Drawer로, Master-Detail의 Tablet 처리를 "비율 축소"로 서로 다르게 정한 것은, 사용자가 원칙 목록에서 둘을 서로 다른 동사로 구분해 적었기 때문이다(Sidebar는 "축소/Drawer", Detail은 "비율 축소") — 같은 해결책(Drawer)을 양쪽에 다 쓰면 사용자가 구분해 적은 의도를 지우게 된다.
- 기존 ADR-0115/0126의 구조를 다시 설계하지 않고 그 위에 Breakpoint만 얹은 것은, 이미 여러 ADR(0111~0131)이 쌓인 라이브 템플릿을 건드리면 회귀 위험이 크고, 사용자도 이번 요청을 "CSS 개선"으로 범위를 좁혔기 때문이다.
- Mobile에서 2-pane 동시 노출을 끝까지 금지한 것은 ADR-0126이 이미 "모바일 전환은 별도 화면"이라고 확정했기 때문이다 — 이번 작업에서 그 결정을 다시 여는 것은 범위 밖이다.
- `patterns/` 하위 폴더를 만들지 않은 것은, 이 프로젝트의 기존 CSS 배치 관례(8개 파일 모두 평평한 구조)와 어긋나는 예외를 하나만 만들 이유가 없기 때문이다.

### 영향

- `docs/design/ui/styles/layout.css` 신규.
- `docs/design/ui/styles/responsive.css` 신규.
- `docs/design/ui/styles/master-detail.css` 확장(Breakpoint 3단 재정의, 기존 480px 규칙을 767px로 교체).
- Artifact 라이브 템플릿·화면 데이터·Artboard 크기 변경 없음(사용자 지시).
- 업무 데이터·API·상태 전이 로직 변경 없음.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음
- [ ] 데이터 모델·데이터 사전 — 해당 없음
- [ ] API·화면 문서 — 해당 없음
- [x] 설정·코드 — `layout.css`(신규), `responsive.css`(신규), `master-detail.css`(확장)
- [ ] 테스트 — 해당 없음(Artifact 템플릿 미변경, `render.js` 재검증 대상 없음)

### 검증 방법

- SCR-FIELD-01·SCR-CYCLE-02·SCR-COST-01·SCR-SALE-02·SCR-GROW-M-01 5개 화면에 대해 Desktop/Tablet/Mobile 3단에서 어떤 템플릿 패턴(App Shell/Master-Detail/Form-Grid)이 적용되는지 표로 정리해 사용자에게 보고한다 — 와이어프레임 자체는 고정 Artboard라 실시간 리사이즈 테스트 대상이 아니며, 실제 브라우저 리사이즈 검증은 구현 단계로 넘긴다.

## ADR-0133. 5-Layer UI 아키텍처 공식화 + 전체 60개 화면 Pattern 분류·전파 현황

- **상태**: Accepted (2026-11-02 사용자 일괄 승인)
- **일자**: 2026-10-30
- **관련 ADR/BMD**: ADR-0111(카탈로그 구조), ADR-0115·0116·0126·0127(Shell/Table/Master-Detail/Tree), ADR-0118(Design Token), ADR-0128(Pagination), ADR-0129(Dashboard), ADR-0130(Status/Workflow/Approval), ADR-0131(Mobile), ADR-0132(Responsive), BMD-0018(MVP Core/Extended 단계 구분 — 이 ADR의 P0/P1/P2가 그대로 재사용)

### 문맥

사용자가 지금까지 확정한 10개 시스템(Design Token·Typography·Layout·Button·Form·Table·Master-Detail·Dashboard·Workflow·Mobile Pattern)을 전체 화면에 전파하도록 지시했다. 조건: (1) 화면마다 새 CSS를 만들지 않고 Token→Base Component→Domain Component→UI Pattern→Page 5계층을 반드시 쓴다, (2) 전체 Screen ID를 순회해 어떤 Pattern이 적용되는지 분류한다, (3) 결과표(Screen ID/Screen Name/Pattern/Main Components/Responsive Rule/Migration Status)로 보고한다, (4) P0→P1→P2 순서로 적용한다, (5) 업무내용·API 연계는 바꾸지 않는다.

60개 화면 파일을 전부 읽어 템플릿(`dc-import name`)과 데이터 구조(`kpis`/`charts`/`workflowSteps`/`auditTimeline`/`columns`/`rows`/`cards`의 실제 비어있지 않은 사용 여부)를 스크립트로 조사한 결과, **이미 이번 세션의 9개 ADR(0115~0132)이 정확히 이 "전파"를 체계적으로 해 왔다는 것**을 확인했다 — ADR-0115가 25개 화면에 PC 표준 셸을, ADR-0128이 15개 화면에 Pagination을, ADR-0129가 6개 화면에 Dashboard를, ADR-0130이 5개 화면에 Workflow/Approval을, ADR-0131이 7개 화면에 Mobile Pattern을 이미 적용했다. 이번 ADR의 실제 작업은 "새로 적용"이 아니라 **이미 적용된 것을 Pattern 이름으로 공식 분류하고, 빠진 곳을 찾아내는 것**이었다.

### 결정

**1. 5-Layer 아키텍처 — 기존 파일을 계층에 매핑(신규 파일 없음)**

| Layer | 정의 | 해당 파일 |
|---|---|---|
| Design Token | 색상·Spacing·Radius·Typography·Z-index 원자값 | `tokens.css`(ADR-0118/0119/0131/0132) |
| Base Component | 업무 의미 없는 범용 UI 조각 | `reset.css`, `typography.css`, `button.css`(ADR-0123), `input.css`/`select.css`(ADR-0125) |
| Domain Component | 업무 데이터 의미를 담는 단일 위젯 | `table.css`(DataTable, ADR-0126), `status.css`(StatusBadge 6-Bucket, ADR-0130) |
| UI Pattern | Base+Domain을 화면 단위로 조합한 레이아웃 | `layout.css`(App Shell, ADR-0132), `responsive.css`(Breakpoint, ADR-0132), `master-detail.css`(ADR-0126/0132), `dashboard.css`/`analytics.css`(ADR-0129), `workflow.css`(ADR-0130), `mobile-entry.css`(ADR-0131) |
| Page | 60개 `SCR-*.dc.html` — Pattern(템플릿)을 고르고 콘텐츠만 채운다 | 전부 — **60개 Page 파일 중 자체 `<style>` 블록을 가진 파일은 0개**(전수 확인) — "화면마다 새 CSS를 만들지 않는다"는 이번 지시가 사실 처음부터 깨진 적이 없었다는 뜻이다 |

이 5-Layer는 ADR-0111의 "3층 구조(Pattern→Component→Field Binding)"와 다른 축이다 — ADR-0111은 **Page 레이어 안에서** 화면의 필드 하나가 어느 Component에 묶이는지를 다루고, 이 ADR의 5-Layer는 **그 위 CSS/파일 전체의 적층 구조**를 다룬다. ADR-0111의 Pattern·Component는 이 표의 UI Pattern·Domain/Base Component에 각각 대응한다 — 새 구조로 대체하는 것이 아니라 더 큰 그림에 끼워 넣는 것이다.

**2. Pattern 11종 — 신규 명칭 부여일 뿐, 신규 UI 아님**

MasterDetail · Analytics(KPI+Chart) · Approval(ApprovalPanel+AuditTimeline[+DiffViewer]) · Workflow(Stepper+AuditTimeline) · Calendar · Tree · Form · SimpleList(목록만, 상세 패널 없음) · Auth · MobileQuickEntry(ADR-0131 현장입력 7개) · MobileUtility(그 외 모바일).

**3. P0/P1/P2 — BMD-0018 재사용, 새 기준 만들지 않음**: P0 = BMD-0018 Core 중 매일·매주 쓰는 거래 백본(로그인·홈·필지·작형·계획·작업일지·수확·비용·판매·정산·손익, 24개). P1 = Core 중 주기적 관리(기준정보·자재·인력·장비·계정·권한·마감·알림, 18개). P2 = BMD-0018 Extended 전체(생육·병해충·재해·품질·저장·시장위험, 17개) + 폐지 예정 1개(SCR-ACCOUNT-02, ADR-0117).

**4. 전체 60개 화면 분류 결과표**

| Screen ID | Screen Name | Pattern | Main Components | Responsive Rule | Migration Status |
|---|---|---|---|---|---|
| SCR-COMMON-01 | 로그인 | Auth | Input, Button | AppShell 없음(중앙 카드) | 완료(Shell) |
| SCR-COMMON-01-M | 로그인(모바일) | Auth | Input, Button | 모바일 네이티브 | 완료(Shell) |
| SCR-HOME-PC-01 | 관리자 홈 대시보드 | Analytics | KpiCard+Delta, ExceptionBanner | AppShell 3단(목록 없음) | 완료(ADR-0129) |
| SCR-HOME-M-01 | 모바일 홈/오늘 할 일 | MobileQuickEntry | StateBanner, BottomNav, Card | 모바일 네이티브 | 완료(ADR-0131) |
| SCR-FIELD-01 | 필지 목록/등록/수정 | MasterDetail | AppShell, DataTable, ListDetailPanel | AppShell+MD 3단(ADR-0132 설계만) | 완료(ADR-0115 레퍼런스/0126) |
| SCR-FIELD-02 | 필지 임대차 계약 관리 | MasterDetail | DataTable, ListDetailPanel | AppShell+MD 3단 | 완료(ADR-0115, Pagination 제외 확인) |
| SCR-CYCLE-01 | 작형 목록 | MasterDetail | DataTable, ListDetailPanel, StatusBadge | AppShell+MD 3단 | 완료(ADR-0115, 18건<20건 임계치로 Pagination 비대상 — HARV-01과 동일 판단) |
| SCR-CYCLE-02 | 작형 등록/상세 | Form | Input/Select/Date, ViewField | AppShell+FormGrid 2→1열(ADR-0132 테스트 대상) | 완료(ADR-0115/0132) |
| SCR-PLAN-01 | 작업계획 목록/캘린더 | Calendar | DataTable, ListDetailPanel, KpiCard | AppShell+MD 3단 | **미착수 — 제목만 "캘린더", 실제론 MasterDetail 목록뿐. 캘린더 그리드는 신규 Pattern이라 전용 ADR 필요(이번 범위에서 즉흥 구현 안 함)** |
| SCR-PLAN-02 | 작업계획 등록/수정/재할당 | Form | Input/Select/Date | AppShell+FormGrid | 완료(Shell) |
| SCR-WORK-01 | 작업일지 조회/정정(관리자) | MasterDetail | DataTable, ListDetailPanel | AppShell+MD 3단 | 완료(ADR-0115, Pagination 42) |
| SCR-WORK-02 | 작업일지 정정이력 | SimpleList | DataTable | AppShell(목록만) | 완료(Shell, Pagination 제외 확인) |
| SCR-WORK-M-01 | 작업일지 빠른입력 | MobileQuickEntry | PhotoCTA, Button(xl), StateBanner | 모바일 네이티브 | 완료(ADR-0131) |
| SCR-WORK-M-02 | 오프라인 동기화 충돌 확인 | MobileUtility | Card, BottomNav | 모바일 네이티브 | **검토 필요 — 동기화 충돌 해결 UI는 신규 Pattern, 현재는 단순 Card로만 존재. 전용 ADR 필요** |
| SCR-HARV-01 | 수확 현황 조회 | MasterDetail | DataTable, ListDetailPanel | AppShell+MD 3단 | 완료(ADR-0115, Pagination 미대상 — 2026-10-30 Chrome 검증 완료) |
| SCR-HARV-M-01 | 수확 기록 입력 | MobileQuickEntry | StateBanner(syncDone) | 모바일 네이티브 | 완료(ADR-0131) |
| SCR-COST-01 | 비용 현황 | Analytics+MasterDetail | KpiCard+Delta, Chart, DataTable, ListDetailPanel | AppShell+MD 3단(ADR-0132 테스트 대상) | 완료(ADR-0115/0129/0132) |
| SCR-COST-02 | 비용 등록 | Form | Input/Select | AppShell+FormGrid | 완료(Shell) |
| SCR-SALE-01 | 판매 등록 | Form | Input, DataTable(참조) | AppShell+FormGrid | 완료(Shell, Pagination 57) |
| SCR-SALE-02 | 판매 목록/확정 | Workflow | WorkflowStepper, AuditTimeline, Button(transition) | AppShell+MD 3단(ADR-0132 테스트 대상) | 완료(ADR-0115/0130/0132) |
| SCR-SALE-03 | 채널별 순수익 비교 | Analytics | KpiCard, Chart(comparison) | AppShell(목록 없음) | 완료(ADR-0129, Pagination 미대상 — 2026-10-30 Chrome 검증 완료) |
| SCR-SETTLE-01 | 정산 확정 | Workflow | WorkflowStepper, AuditTimeline | AppShell+MD 3단 | 완료(ADR-0115/0130) |
| SCR-SETTLE-02 | 입금기록/미수금 현황 | SimpleList | DataTable, KpiCard | AppShell(목록만) | 완료(Shell, Pagination 33) |
| SCR-PROFIT-01 | 작형별 손익 상세 | Analytics | KpiCard+Delta, Chart | AppShell(목록 없음) | 완료(ADR-0129 — 기존 `columns`표 제거 후 KPI로 전환, Pagination 철회 특기) |
| SCR-MASTER-01 | 기준정보 코드 관리 | Tree | TreeAccordion, Button(fieldMode) | AppShell(Tree 전용) | 완료(ADR-0113/0114/0116/0127) |
| SCR-MASTER-02 | 작물/품종 관리 | MasterDetail | DataTable, ListDetailPanel | AppShell+MD 3단 | 완료(ADR-0115) |
| SCR-MASTER-03 | 표준작업코드 관리 | MasterDetail | DataTable, ListDetailPanel | AppShell+MD 3단 | 완료(ADR-0115, Pagination 28) |
| SCR-MASTER-04 | 외부데이터 소스 관리 | MasterDetail | DataTable, ListDetailPanel | AppShell+MD 3단 | 완료(ADR-0115) |
| SCR-LABOR-01 | 인력 표준단가 관리 | MasterDetail | DataTable, ListDetailPanel | AppShell+MD 3단 | 완료(ADR-0115, Pagination 제외 확인) |
| SCR-MATERIAL-01 | 자재 재고 관리 | MasterDetail | DataTable, ListDetailPanel | AppShell+MD 3단 | 완료(ADR-0115) |
| SCR-EQUIP-01 | 장비 사용이력·비용 현황 | SimpleList | DataTable | AppShell(목록만) | 완료(Shell, Pagination 26) |
| SCR-ACCOUNT-01 | 영농경영계정 관리 | MasterDetail+Approval(자동전파) | DataTable, ListDetailPanel, ApprovalPanel | AppShell+MD 3단 | 완료(ADR-0115, Pagination 34, ApprovalPanel 전역 전파 ADR-0130) |
| SCR-ACCOUNT-02 | 계정정보·자격검증 관리 | N/A | — | — | 폐지 예정(ADR-0117 — SCR-ACCOUNT-01에 통합) |
| SCR-ACCOUNT-03 | 사용자 초대 관리 | MasterDetail | DataTable, ListDetailPanel | AppShell+MD 3단 | 완료(ADR-0115, Pagination 27) |
| SCR-ACCOUNT-04 | 초대 현황 감독 | MasterDetail | DataTable, ListDetailPanel | AppShell+MD 3단 | 완료(ADR-0115) |
| SCR-ACCOUNT-04-M | 초대 수락(모바일) | MobileUtility | Card | 모바일 네이티브 | 완료(Shell) |
| SCR-ACCOUNT-05 | 사용자 회원가입 | Auth | Input, Button | AppShell+FormGrid | 완료(Shell) |
| SCR-ACCOUNT-06 | 사용자 계정 관리 | MasterDetail | DataTable, ListDetailPanel | AppShell+MD 3단 | 완료(ADR-0115) |
| SCR-AUTHROLE-01 | 역할·권한 관리 | MasterDetail | DataTable, ListDetailPanel | AppShell+MD 3단 | 완료(ADR-0115) |
| SCR-CLOSE-01 | 월·시즌 마감 처리 | SimpleList | DataTable | AppShell(목록만) | 완료(Shell, Pagination 제외 확인) |
| SCR-CLOSE-02 | 마감 재오픈 요청·승인 | Approval | ApprovalPanel, AuditTimeline | AppShell+MD 3단 | 완료(ADR-0115/0130) |
| SCR-NOTIF-01 | 알림함 | MasterDetail | DataTable, ListDetailPanel | AppShell+MD 3단 | 완료(ADR-0115) |
| SCR-NOTIF-01-M | 알림함(모바일) | MobileUtility | MobileCardList | 모바일 네이티브 | 완료(Shell, Pagination 46) |
| SCR-NOTIF-M-02 | 푸시 알림 설정(모바일) | MobileUtility | Card | 모바일 네이티브 | 완료(Shell) |
| SCR-GROW-01 | 생육조사 현황·정정 | MasterDetail | DataTable, ListDetailPanel | AppShell+MD 3단 | 완료(ADR-0115) |
| SCR-GROW-02 | 작형별 생육·수확·품질 요약 | Analytics | KpiCard+Delta, Chart(comparison) | AppShell(목록 없음) | 완료(ADR-0129, Pagination 32) |
| SCR-GROW-M-01 | 생육조사 입력 | MobileQuickEntry | Segmented, PhotoCTA | 모바일 네이티브 | 완료(ADR-0131) |
| SCR-PEST-01 | 병해충 발생 현황·정정 | MasterDetail | DataTable, ListDetailPanel | AppShell+MD 3단 | 완료(ADR-0115) |
| SCR-PEST-02 | AI 조언 검토 | MasterDetail | DataTable, ListDetailPanel | AppShell+MD 3단 | 완료(ADR-0115, Pagination 제외 확인) |
| SCR-PEST-M-01 | 병해충 발생 입력·AI 조언 | MobileQuickEntry | SearchableSelect, PhotoCTA, StateBanner(syncFailed) | 모바일 네이티브 | 완료(ADR-0131) |
| SCR-DISASTER-01 | 재해 현황·정정·손실 | MasterDetail | DataTable, ListDetailPanel, KpiCard(기본) | AppShell+MD 3단 | 완료(ADR-0115, Pagination 제외 확인) — KPI는 Delta/Chart 없는 기본형, Analytics 고도화는 선택(범위 밖) |
| SCR-DISASTER-M-01 | 재해 발생 입력 | MobileQuickEntry | Segmented, PhotoCTA | 모바일 네이티브 | 완료(ADR-0131) |
| SCR-QUAL-01 | 품질검사 등록·현황·정정 | SimpleList | DataTable, KpiCard | AppShell(목록만) | 완료(Shell, Pagination 36) |
| SCR-QUAL-02 | 품질등급 변경 요청·승인 | Approval | ApprovalPanel, DiffViewer, AuditTimeline | AppShell+MD 3단 | 완료(ADR-0115/0130, Pagination 제외 확인) |
| SCR-STORE-01 | 저장로트 목록·입고·손실 현황 | SimpleList | DataTable, KpiCard | AppShell(목록만) | 완료(Shell, Pagination 22) |
| SCR-STORE-02 | 로트 상세·재고사건·이동 | SimpleList | DataTable, KpiCard | AppShell(목록만) | 완료(Shell, Pagination 64) |
| SCR-STORE-03 | 폐기 승인 | Approval | ApprovalPanel, AuditTimeline | AppShell+MD 3단 | 완료(ADR-0115/0130, Pagination 제외 확인) |
| SCR-STORE-M-01 | 폐기 등록(증빙 촬영) | MobileQuickEntry | PhotoCTA(warn) | 모바일 네이티브 | 완료(ADR-0131) |
| SCR-RISK-01 | 시장위험 기록·판매 의사결정 | Analytics+MasterDetail | KpiCard+Delta, ExceptionBanner, DataTable | AppShell+MD 3단 | 완료(ADR-0115/0129, Pagination 39) |
| SCR-RISK-M-01 | 시장위험 알림 상세(모바일) | MobileUtility | Card | 모바일 네이티브 | 완료(Shell, Pagination 제외 확인) |

**5. 공통 공백 1건 — 전체 화면 해당**: ADR-0132의 Responsive CSS(`layout.css`/`responsive.css`/`master-detail.css`)는 사용자 지시대로 Artifact 라이브 템플릿에 배선하지 않았다. 위 표의 "Responsive Rule"은 그 CSS가 정의하는 **설계상 규칙**이고, 60개 화면 전부 아직 "설계 자산만 존재, 템플릿 미배선" 상태다 — 이것은 결함이 아니라 ADR-0132가 명시적으로 뒤로 미룬 구현 단계 작업이다.

### 결정 이유

- 새 Pattern을 만들거나 화면을 다시 디자인하지 않고 **이미 한 일을 분류만** 한 것은, 60개 화면을 전수 조사한 결과 사용자가 나열한 10개 시스템이 이미 9개 ADR을 통해 거의 전부(58/60) 적용돼 있었기 때문이다 — 없는 걸 새로 만들면 이미 검증된 ADR-0115~0131과 충돌할 위험만 생긴다.
- SCR-PLAN-01(캘린더)·SCR-WORK-M-02(동기화 충돌)를 이번에 즉흥적으로 구현하지 않은 것은, 사용자가 명시한 "화면마다 새 CSS를 만들지 않는다"는 원칙 때문이다 — 이 둘은 기존 11종 Pattern 어디에도 맞지 않는 **진짜 신규 Pattern**이 필요한 화면이라, 즉흥 구현이 오히려 그 원칙을 어기는 결과(화면 전용 임시 CSS)를 낳는다. CLAUDE.md의 "ADR 먼저, 그다음 하위 문서"도 같은 이유다.
- P0/P1/P2를 새로 만들지 않고 BMD-0018을 그대로 재사용한 것은, 이미 존재하는 Core/Extended 단계 구분과 다른 우선순위 체계를 하나 더 만들면 두 체계가 어긋날 위험이 있기 때문이다.

### 영향

- `docs/design/ui/component_catalog.md` — 5-Layer 설명 추가(코드 변경 없음, 분류 설명뿐).
- 화면 데이터·Artifact 라이브 템플릿 변경 없음 — 58/60 화면은 이미 ADR-0115~0132로 전파가 끝나 있어 이번에 고칠 게 없었다.
- 업무 데이터·API·상태 전이 로직 변경 없음.
- 후속 작업(이번 ADR 범위 밖, 차기 ADR 필요): (1) SCR-PLAN-01 Calendar Pattern 신규 설계, (2) SCR-WORK-M-02 동기화 충돌 UI Pattern 신규 설계, (3) ADR-0132 Responsive CSS를 Artifact 라이브 템플릿에 실제 배선(구현 단계 또는 별도 지시 시).

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음
- [ ] 데이터 모델·데이터 사전 — 해당 없음
- [ ] API·화면 문서 — 해당 없음
- [x] 설정·코드 — `component_catalog.md`(5-Layer 설명만 추가)
- [ ] 테스트 — 해당 없음(화면/템플릿 변경 없음, `render.js` 재검증 대상 없음)

### 검증 방법

- 60개 화면 전수 스크립트 조사(템플릿명·`kpis`/`charts`/`workflowSteps`/`auditTimeline`/`columns`/`rows`/`cards` 비어있지 않은 사용 여부) 결과와 표의 Pattern 분류가 일치하는지 재확인.
- P0(24)+P1(18)+P2(17)+폐지예정(1) = 60 합계 검증.
- `design_check.py`/`role_check.py` 재실행(ADR 개수 133개 확인, 화면/API 변경 없으므로 회귀 없음 확인).

## ADR-0134. CSS 리팩터링 v1.0 — Token 기반 공통 Component 구조로 재편

- **상태**: Accepted (2026-11-02 사용자 일괄 승인)
- **일자**: 2026-10-31
- **관련 ADR/BMD**: ADR-0123(Button), ADR-0125(Form/Input/Select), ADR-0126(Table/Master-Detail), ADR-0129(Dashboard/Analytics), ADR-0130(Status/Workflow/Approval), ADR-0131(Mobile), ADR-0132(Responsive — 결정4 파일 배치만 이 ADR이 대체), ADR-0133(5-Layer 아키텍처·Pattern 분류 — 이 ADR이 그 분류를 실제 파일 구조로 구현한다)

### 문맥

사용자가 "UI 개선 결과를 기준으로 Inline Style과 중복 CSS를 리팩터링해 달라"며 `src/styles/{tokens,reset,typography,layout,responsive,utilities}` + `components/`(button·input·select·form·table·card·badge·modal·drawer·navigation·toolbar) + `patterns/`(master-detail·dashboard·calendar·approval·mobile-entry·analytics) 구조를 제시했다. 두 가지를 먼저 확인했다(AskUserQuestion):

1. **파일 위치**: 요청 경로가 `src/styles/`였지만 이 프로젝트는 아직 설계 단계이고 `src/` 트리가 없다(CLAUDE.md, ADR-0009) — 사용자가 "docs/design/ui/ 아래(추천)"를 선택해, 구현 단계 승인 전까지는 `docs/design/ui/styles/`에 둔다(기존 `tokens.css` 헤더의 관례와 동일).
2. **리팩터링 대상**: Inline Style은 전부 Artifact 라이브 템플릿(4개 `_Template*.dc.html`, 자체완결 HTML)에만 있고, `docs/design/ui/styles/*.css` 16개 파일 자체에는 원래 Inline Style이 없다. 사용자가 "docs/design/ui/styles/*.css 재구성만(추천)"을 선택해, **라이브 템플릿은 건드리지 않는다** — ADR-0132가 이미 같은 이유로 템플릿을 비변경으로 둔 전례와 같다.

16개 파일(2152줄)을 전수 읽어 대조한 결과, 실제 중복·하드코딩이 구체적으로 확인됐다:

- **표면(Surface Card) 3속성 반복**: `background: var(--color-surface); border: 1px solid var(--color-border-default); border-radius: var(--radius-md);`가 `dash-kpi-card`(dashboard.css)·`chart-card`(analytics.css)·`form-section`(form.css)·`md-list-pane`/`md-detail-pane`(master-detail.css)·`approval-panel`(workflow.css) 6곳에 토큰은 맞게 썼지만 각자 따로 있었다. `dt-more-menu`(table.css)도 배경·테두리는 같지만 radius만 `--radius-sm`으로 달랐다(7번째, 부분 중복).
- **Intent 색 3속성 반복**: `status-badge`(status.css, info/success/warning/danger 4종)와 `dash-exception`(dashboard.css, warning/danger 2종)·`state-banner`(mobile-entry.css, offline/syncPending/syncDone/syncFailed 4종, ADR-0131)이 같은 4가지 Intent 색(배경+테두리+글자색)을 서로 다른 클래스 이름으로 10개 변형에 나눠 반복했다.
- **필드 상태 override 완전 중복**: `input.css`의 `.form-control.is-error/is-locked/is-disabled`와 `select.css`의 `.form-select`/`.form-date` 버전이 **정확히 같은 3줄씩**(색+`!important`) 두 파일에 따로 있었다.
- **`.form-grid` 모순 정의**: `form.css`(ADR-0125, Desktop 2열 기본→480px서 1열)와 `responsive.css`(ADR-0132, Mobile/Tablet 1열 기본→1024px서 2열)가 **같은 클래스 이름을 반대 방향 Breakpoint로** 각각 정의하고 있었다 — 리팩터링 전 실제 버그.
- **`.btn-xl` 분산**: Button Size 축(sm/md/lg)이 `button.css`에 있는데 `xl`만 `mobile-entry.css`에 따로 있었다(ADR-0131이 급히 추가하면서 축이 쪼개짐).
- **Color/Radius Hard Coding**: `button.css`의 `.btn-filled.btn-danger:hover { background: #991616; }`(토큰 없이 리터럴 hex), `mobile-entry.css`의 `.mobile-segmented__option { border-radius: 9px; }`(토큰 값 10px와 다른 리터럴 px) — 각 1건.
- **Stale Breakpoint**: `analytics/dashboard/form/input/select/table/workflow.css` 7개 파일이 ADR-0132 이전에 쓰던 `max-width: 480px`를 그대로 갖고 있어, 새 767px 표준(Mobile 0~767)과 어긋났다.
- **Inline Style**: CSS 파일 자체엔 0건(그래서 이번 범위에서 줄일 "Inline Style"이 원래 없다) — 라이브 템플릿 4개의 참고용 집계는 `style="` 296건(PC_v2 103·PC_v3 76·TabbedSplit 52·Mobile_v2 65)이지만, 이는 이번 범위 밖이라 그대로 둔다.
- **페이지 이름 하드코딩**: 16개 파일 전수 확인 결과 0건 — 모든 클래스가 이미 범용 이름(`.dt-row`, `.form-control` 등)이라 이 원칙은 처음부터 지켜지고 있었다.

### 결정

**1. 파일 구조 — `docs/design/ui/styles/` 아래 24개 파일**(ADR-0132 결정4를 Partially Supersede):

```
styles/
├ tokens.css · reset.css · typography.css · layout.css · responsive.css · utilities.css(신규)
├ components/
│  ├ button.css · input.css · select.css · form.css · table.css (이동+정리)
│  ├ card.css · badge.css (신규 — 중복 제거용)
│  └ modal.css · drawer.css · navigation.css · toolbar.css (예약, 내용 없음)
└ patterns/
   ├ master-detail.css · dashboard.css · analytics.css · mobile-entry.css (이동+정리)
   ├ workflow.css · approval.css (ADR-0130의 workflow.css를 ADR-0133 Pattern 분류대로 분리)
   └ calendar.css (예약, 내용 없음)
```

**2. `components/card.css`(신규) — Surface Card 중복 제거**: `.card`(신규 범용 클래스)와 기존 7개 클래스를 그룹 셀렉터로 묶어 표면 속성을 한 번만 선언한다. `dt-more-menu`는 radius만 달라 배경·테두리만 그룹에 넣고 radius-sm은 table.css에 남긴다. 마크업(class 속성)은 전혀 바꾸지 않았다 — 셀렉터 목록만 묶었다.

**3. `components/badge.css`(신규, status.css를 흡수) — Intent 색 중복 제거**: `status-badge`/`dash-exception`/`state-banner`의 Warning·Danger·Info·Success 4색을 그룹 셀렉터로 통합한다(Neutral·Slate는 StatusBadge 전용이라 그룹에 넣지 않음). `dashboard.css`/`mobile-entry.css`는 이제 자기 파일에 색을 선언하지 않고 이 파일에 의존한다(로드 순서: badge.css가 먼저).

**4. `components/form.css` — 필드 상태 override 통합 + `.form-grid` 모순 해소**: Error/Locked/Disabled 색 override를 `.form-control`/`.form-select`/`.form-date`를 묶은 그룹 셀렉터 하나로 합쳤다(input.css·select.css의 중복 삭제). `.form-grid`는 ADR-0132의 방향(Desktop/Wide 1024px+ 2열, Tablet/Mobile 1열)으로 단일화하고 `responsive.css`의 중복 정의를 삭제했다.

**5. `components/button.css` — Size 축 통합 + Hard Coding 토큰화**: `.btn-xl`을 여기로 옮겨 sm/md/lg/xl 4단계가 한 파일에 모이게 했다. `#991616`을 신규 토큰 `--color-danger-hover`로, 대칭을 맞추려 `--color-danger-active`(`#7A1010`)도 함께 추가했다(tokens.css).

**6. `patterns/workflow.css` + `patterns/approval.css` 분리**: ADR-0130이 한 파일에 담았던 WorkflowStepper(자기 레코드 전이)와 ApprovalPanel/DiffViewer(남의 요청 심사)를 ADR-0133의 Pattern 분류(Workflow vs Approval)에 맞춰 나눴다. AuditTimeline은 5개 화면이 공유하는 Domain Component라 workflow.css가 대표로 갖고, approval.css는 그 파일을 함께 로드해 재사용한다(중복 없음) — 사용자가 제시한 권장 구조엔 `workflow.css`가 없었지만, ADR-0133이 이미 둘을 다른 Pattern으로 분류해 둬서 그 근거로 추가했다(사용자 확인 가능하도록 이 ADR에 명시).

**7. `utilities.css`(신규)**: `.sr-only`(input.css의 `.form-required-sr`과 그룹 선언, 중복 제거)와 `.app-main--wide-cap`(responsive.css에서 성격이 달라 이동)만 담는다 — 쓰임이 확인되지 않은 유틸리티는 지어내지 않는다.

**8. `mobile-entry.css`의 리터럴 radius 토큰화**: `.mobile-segmented__option`의 `border-radius: 9px`를 `var(--radius-md)`(10px)로 바꿨다 — 다른 Segmented 구현(select.css `.form-segmented__option`)과도 값이 맞아진다.

**9. Breakpoint 통일**: 7개 파일의 `max-width: 480px`를 ADR-0132 표준인 `767px`로 교체했다.

**10. 예약 파일 5개(내용 없음)**: `modal.css`/`drawer.css`/`navigation.css`/`toolbar.css`/`calendar.css`는 사용자가 요청한 경로에 파일을 만들되, 이 프로젝트에 아직 그 UI를 다루는 ADR이 없어 **내용을 지어내지 않는다** — 각 파일에 "왜 비어 있는지, 채우려면 무엇이 먼저 필요한지"만 주석으로 남긴다(CLAUDE.md "모든 결정은 ADR에만" 원칙).

**11. Live 템플릿·Inline Style: 비변경**: 사용자가 선택한 범위대로, Artifact 라이브 템플릿 4개와 그 안의 296건 Inline Style은 전혀 건드리지 않았다.

### Before / After 비교

| 항목 | Before(16개 파일, 2152줄) | After(24개 파일, 2287줄) |
|---|---|---|
| Inline Style 개수 (CSS 파일 범위) | 0건(원래 없음) | 0건(변화 없음 — 범위 밖 Live 템플릿 296건은 비변경) |
| CSS 중복 — Surface Card 표면 3속성 | 7개 클래스가 각자 반복 선언 | `components/card.css` 1곳으로 통합 |
| CSS 중복 — Intent 색(Info/Success/Warning/Danger) | 10개 클래스 변형에 분산 | `components/badge.css` 그룹 셀렉터 4개로 통합(8개 변형 흡수, Neutral·Slate 2종은 StatusBadge 전용 유지) |
| CSS 중복 — 필드 상태 override(Error/Locked/Disabled) | input.css·select.css 2파일에 완전 중복 | `components/form.css` 1곳 |
| CSS 모순 — `.form-grid` | form.css·responsive.css 2곳, Breakpoint 방향 반대(버그) | `components/form.css` 1곳 |
| Button Size 축 분산(`.btn-xl`) | button.css(sm/md/lg) + mobile-entry.css(xl) 2파일 | `components/button.css` 1파일(sm/md/lg/xl) |
| Color Hard Coding | 1건(`#991616`) | 0건 (`--color-danger-hover`/`-active` 토큰 신설) |
| Radius Hard Coding | 1건(9px) | 0건 (`var(--radius-md)`) |
| `!important` 총 개수 | 13건(2개 파일에 중복 선언 포함) | 11건(`components/button.css` 3 + `components/form.css` 8, 중복 제거로 소스 2곳→1곳) |
| Stale Breakpoint(480px) | 7개 파일 | 0개 파일(전부 767px) |
| 페이지 이름 하드코딩 클래스 | 0건(처음부터 준수) | 0건(유지) |
| Token(`var(--...)`) 참조 총 횟수 | — (파일별 산발 확인, 재집계 대상) | 421회 |
| 공통 Class로 흡수된 선언 지점 | — | 19곳(표면 7 + Intent 8 + 필드상태 4) |

### 결정 이유

- Surface Card·Intent 색을 "마크업을 바꾸지 않고" 그룹 셀렉터로만 통합한 것은, 사용자가 Live 템플릿은 건드리지 않기로 선택했기 때문이다 — 기존 클래스 이름(`dash-kpi-card` 등)이 템플릿에 이미 박혀 있어, CSS 선언만 한 곳으로 모으는 것이 마크업을 안 바꾸면서 중복을 없애는 유일한 방법이다.
- `workflow.css`/`approval.css`를 사용자 목록에 없던 파일(`workflow.css`)까지 포함해 둘로 나눈 것은, 직전 ADR-0133이 이미 이 둘을 다른 Pattern으로 분류해서다 — 분류와 파일 구조를 다르게 두면 ADR-0133 자체가 무의미해진다.
- `modal/drawer/navigation/toolbar/calendar`를 빈 파일로만 만든 것은, 사용자가 제시한 "권장 구조"를 길(path)로는 존중하면서도 CLAUDE.md의 "결정은 ADR에만, 지어내지 않는다" 원칙을 지키기 위해서다 — 근거 없는 Modal 규칙을 만들면 나중에 실제 Modal이 설계될 때 이 ADR의 내용과 충돌할 위험이 생긴다.
- `!important`를 13→11로만 줄이고 완전히 없애지 않은 것은, 남은 11건이 전부 "다른 상태(hover 등)와 겹쳐도 Error/Disabled가 항상 이겨야 한다"는 의도적 우선순위 보장이라 셀렉터 명시도만으로는 안전하게 대체할 수 없었기 때문이다 — 무리하게 없애면 그 우선순위가 깨질 위험이 있다.

### 영향

- `docs/design/ui/styles/**` — 16개 파일 삭제, 24개 파일로 재구성(위 트리).
- `docs/design/ui/styles/tokens.css` — `--color-danger-hover`, `--color-danger-active` 2개 토큰 추가.
- `docs/design/ui/component_catalog.md` — ADR-0133의 5-Layer 표 경로를 새 `components/`·`patterns/` 하위 경로로 갱신.
- Artifact 라이브 템플릿·화면 데이터·업무 로직·API 변경 없음.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음
- [ ] 데이터 모델·데이터 사전 — 해당 없음
- [ ] API·화면 문서 — 해당 없음
- [x] 설정·코드 — `docs/design/ui/styles/**` 전면 재구성, `component_catalog.md` 경로 갱신
- [ ] 테스트 — 해당 없음(Live 템플릿 비변경, `render.js` 재검증 대상 없음)

### 검증 방법

- 재구성 후 전체 CSS에서 하드코딩 hex(주석 제외)·리터럴 radius·stale 480px Breakpoint가 0건인지 grep으로 재확인.
- `components/card.css`/`badge.css`/`form.css`가 실제로 그룹 셀렉터를 통해 중복 선언 없이 7+10+2개 클래스를 커버하는지 수동 대조.
- `design_check.py`/`role_check.py` 재실행(ADR 개수 134개 확인, 화면/API 변경 없으므로 회귀 없음 확인).

## ADR-0135. Accessibility/Usability QA 자동수정 v1.0

- **상태**: Accepted (2026-11-02 사용자 일괄 승인)
- **일자**: 2026-11-01
- **관련 ADR/BMD**: ADR-0118(Design Token — 이 ADR이 변경하는 3개 토큰의 원 소스), ADR-0123(Button), ADR-0125(Form/Input/Select — `--color-border-default`·`--color-placeholder-text`의 소비처), ADR-0134(CSS 리팩터링 — 이번에 고친 파일이 그 구조를 그대로 씀)

### 문맥

전체 UI 개선(ADR-0123~0134) 완료 후 Accessibility 20개 항목 + 5개 페르소나 사용성을 감사했다(와이어프레임이 정적 `<div>` 목업이라 실제 DOM이 필요한 항목은 "구현 단계만 검증 가능"으로 분리하고, 나머지는 `tokens.css`의 실제 hex 값으로 WCAG 공식을 계산해 실측했다). 그 결과 자동수정 가능(기계적 토큰/CSS 조정, 화면별 판단 불필요)으로 분류된 것은 3건이었다:

1. `--color-border-default`(#E2E5EA)가 흰 배경과 **1.26:1**, `--color-border-strong`(#CBD2DA)이 **1.53:1** — 둘 다 WCAG 1.4.11(비텍스트 대비 3:1) 미달. 두 토큰은 `.form-control`/`.form-select`/`.card`(및 그룹 선언되는 6개 클래스)/`.btn-outline`/`.status-badge.is-slate`/`.app-sidebar` 등 **거의 모든 화면의 입력창·카드 경계**에 쓰여, 이 프로젝트에서 영향 범위가 가장 넓은 단일 토큰 문제였다. 게다가 카드 표면(흰색)과 페이지 배경의 대비도 1.08:1로 거의 없어, 테두리가 경계를 알아보는 사실상 유일한 수단이었다.
2. `--color-placeholder-text`(#9CA3AF)가 입력창 배경(surface-sunken)과 **2.43:1** — Text Contrast 기준(4.5:1) 미달.
3. Button Component System(`components/button.css`)에 Mobile 터치 플로어가 없었다 — `.form-control`/`.form-select`/`.dt-pagination__btn`/Radio/Checkbox/Switch는 이미 Mobile(≤767px)에서 44px로 올라가는데(ADR-0125/0126) `.btn-sm`(28px)/`.btn-md`(36px)만 빠져 있었다.

나머지(Form Label `for`/`id` 연결, Error `aria-describedby`, 아이콘 전용 버튼 `aria-label`, Dropdown 키보드 상호작용, SCR-PLAN-01 Calendar 미구현)는 QA 보고서에서 이미 "사람 판단 필요"로 분류했고, 이번 ADR 범위에 넣지 않았다.

### 결정

**1. Border 토큰 보정(`tokens.css`)**: `--color-border-default`를 `#E2E5EA`→`#8794A8`(3.08:1), `--color-border-strong`을 `#CBD2DA`→`#7C8DA2`(3.39:1)로 바꾼다. 같은 색조(블루그레이)를 유지한 채, 3:1을 겨우 넘는 지점까지만 어둡게 했다(과도하게 어둡히지 않음) — `strong`이 `default`보다 계속 더 어두운 순서도 유지했다. `--color-border-subtle`(MoreActionMenu 항목 구분선 등 순수 장식용)은 WCAG 1.4.11 대상이 아니라 건드리지 않는다.

**2. Placeholder 토큰 보정(`tokens.css`)**: `--color-placeholder-text`를 `#9CA3AF`→`#717B8B`(surface-sunken 대비 4.09:1)로 바꾼다. `--color-text-muted`(4.63:1)보다는 의도적으로 옅게 남겨, Placeholder가 "이미 입력된 값"처럼 보이지 않게 했다 — 그래서 AA 4.5:1 일반 텍스트 기준을 정확히 채우진 않는다(Placeholder는 보조 힌트이고, 실제 Label이 ADR-0125에 따라 항상 별도로 존재해 필수 정보가 아니다).

**3. `--color-disabled-text`는 그대로 둔다**: Disabled 저대비(2.31:1)는 WCAG 1.4.3이 명시적으로 허용하는 예외이고(button.css 자체 주석에 이미 그 근거가 있다), 버그가 아니라 건드릴 대상이 아니다.

**4. Button 모바일 터치 플로어 추가(`components/button.css`)**: `@media (max-width: 767px) { .btn-sm, .btn-md { min-height: var(--touch-target-mobile); } .btn-icon.btn-sm, .btn-icon.btn-md { min-width: var(--touch-target-mobile); } }`를 추가한다. 적용 전 Live 모바일 템플릿(`_TemplateMobile_v2`)을 전수 확인해 **지금은 `.btn-xl`만 쓰고 `.btn-sm`/`.btn-md`를 쓰는 화면이 0개**임을 확인했다 — 그래서 지금 당장 화면이 바뀌지는 않는다. Tablet(768~1023px)은 넣지 않았다(QA 보고서가 이미 "태블릿을 항상 터치 기기로 단정할 수 없다"며 사람 판단으로 분류했다).

**5. 적용하지 않은 것(의도적)**: Form Label 연결·Error 메시지 연결·아이콘 aria-label·Dropdown 키보드·SCR-PLAN-01 Calendar는 전부 토큰/CSS 값 조정이 아니라 마크업·상호작용 설계가 필요해 이번 범위에서 손대지 않는다.

### 결정 이유

- Border를 "최소한으로만" 어둡히고 끝낸 것은, 디자인 톤(연한 회색 전체) 자체를 바꾸는 게 아니라 WCAG가 요구하는 바닥값(3:1)만 채우는 것이 이번 QA의 목적이었기 때문이다 — 더 어둡게 하면 사람 미학적 판단이 섞여 "자동수정"의 범위를 벗어난다.
- Placeholder를 text-muted와 같은 값으로 맞추지 않은 것은, Placeholder와 실제 입력값이 시각적으로 구분되지 않으면 사용자가 "이미 채워진 값"으로 오인할 위험이 생기기 때문이다(별도 Usability 리스크) — 대비 개선과 그 리스크 사이에서 4:1 선을 택했다.
- Tablet을 터치 플로어에서 뺀 것은, Surface류의 마우스/트랙패드 겸용 기기가 실존해 "Tablet=항상 터치"라고 기계적으로 단정하면 틀릴 수 있어서다 — 이 판단은 QA 보고서에서 이미 사람 몫으로 분류해 둔 것을 그대로 따랐다.

### 영향

- `docs/design/ui/styles/tokens.css` — `--color-border-default`, `--color-border-strong`, `--color-placeholder-text` 3개 토큰 값 변경(이 토큰을 참조하는 `components/{card,button,form,input,select,badge,table}.css`, `layout.css`, `patterns/{master-detail,mobile-entry,workflow}.css`에 전역 전파 — 각 파일 자체는 변경 없음, `var()` 참조라 토큰만 바뀌면 자동 반영).
- `docs/design/ui/styles/components/button.css` — 모바일 터치 플로어 미디어쿼리 추가.
- Live 템플릿·화면 데이터·업무 로직·API 변경 없음.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음
- [ ] 데이터 모델·데이터 사전 — 해당 없음
- [ ] API·화면 문서 — 해당 없음
- [x] 설정·코드 — `tokens.css`(토큰 3종), `components/button.css`
- [ ] 테스트 — 해당 없음(Live 템플릿 비변경)

### 검증 방법

- WCAG 공식(상대 휘도 기반 대비 계산)으로 변경된 3개 토큰의 실제 대비를 재계산해 각각 목표(3:1/3:1/4:1 이상) 충족 확인(border-default 3.08:1, border-strong 3.39:1, placeholder 4.09:1).
- `--color-disabled-text`가 의도대로 변경되지 않았는지 확인.
- `_TemplateMobile_v2` 전수 확인으로 `.btn-sm`/`.btn-md` 실사용 0건(현재 화면 영향 없음) 재확인.
- CSS 중괄호 균형 검사, `design_check.py`/`role_check.py` 재실행(ADR 개수 135개 확인, 회귀 없음).

## ADR-0136. 잔여 Accessibility/Responsive 스펙 보완 v1.0

- **상태**: Accepted (2026-11-02 사용자 일괄 승인)
- **일자**: 2026-11-02
- **관련 ADR/BMD**: ADR-0125(Form — Label/Error 연결 규칙의 소비처), ADR-0130(StatusBadge/ApprovalPanel — 아이콘 라벨 어휘), ADR-0135(QA — 이 ADR이 "사람 판단 필요"로 남겨 둔 항목을 처리)

### 문맥

사용자가 잔여 작업(① Calendar, ② 동기화 충돌 UI, ③ Responsive Live 배선, ④ Form Label/aria-label/Dropdown 키보드 스펙, ⑤ Tablet 터치타깃)의 효율적 우선순위를 요청해 "의존성 없고 위험 0인 결정부터" 1순위로 제안했고, 사용자가 승인해 이 ADR부터 시작한다. 1순위 안의 두 항목을 실행 전 확인했다:

- **Tablet 터치타깃**: ADR-0135는 "Tablet이 항상 터치 기기는 아니다"(Surface류 마우스/트랙패드 겸용)라는 이유로 보류했다. 그런데 반대 방향 위험도 있다 — **순수 터치 Tablet(iPad류)에서 44px 미만 버튼은 실제로 탭이 어긋나는 접근성 결함**이다. 두 위험을 비교하면: 비터치 Tablet에 44px 버튼이 있어도 마우스 클릭엔 전혀 문제가 없고(더 크게 보일 뿐), 반대로 터치 Tablet에 36px 버튼이 있으면 실제 조작 실패가 난다 — **비대칭**이다. 이 비대칭을 근거로 확장하기로 결정한다.
- **아이콘 전용 버튼 aria-label**: ADR-0135는 "Sidebar 토글, Pagination ‹›"를 예시로 들며 전부 비어 있다고 썼는데, Live 템플릿(`_TemplatePC_v2/v3/TabbedSplit_v1`)을 다시 확인한 결과 **Sidebar 토글 버튼엔 이미 `aria-label="{{navToggleLabel}}"`가 있었다**(과거 ADR이 이미 넣어 둠, ADR-0135가 재확인 없이 과장 서술한 것). 반면 **Pagination ‹/›는 네 템플릿 전부 아이콘 문자(‹ ›)만 있고 `aria-label`이 전혀 없다** — 이건 실제 공백이다.

### 결정

**1. Tablet 터치타깃 확장**: `--touch-target-mobile`(44px) 플로어를 적용하는 미디어쿼리 중 **터치타깃 전용** 규칙만 `max-width:1023px`로 확장한다(Mobile+Tablet 공통). 레이아웃 전용 규칙(예: `form.css`의 `.form-section` 패딩 축소, `.form-file-attach`의 `width:100%`— 좁은 화면 전용 미학적 선택)은 767px 그대로 둔다. 대상:
   - `components/input.css`: `.form-control`/`.form-control.form-textarea`/`.form-otp-box` — 전체 블록을 1023px로 확장(iOS 자동확대 방지용 16px font-size도 iPadOS Safari에 동일 적용되므로 함께 확장).
   - `components/select.css`: `.form-select`/`.form-date`/`.form-segmented__option`/`.form-radio-option`/`.form-checkbox`/`.form-switch*` — 전체 블록 확장.
   - `components/table.css`: `.dt-pagination__btn` — 확장.
   - `components/button.css`: `.btn-sm`/`.btn-md`(ADR-0135 추가분) — 확장.
   - `components/form.css`: 기존 단일 모바일 블록을 둘로 쪼갠다 — `.form-photo-slot`(터치타깃) 1023px / `.form-section` 패딩·`.form-file-attach`의 `width:100%`+`justify-content`(레이아웃) 767px 유지, `.form-file-attach`의 `height`(터치타깃)만 1023px로 분리.

**2. Form Label 연결(스펙 확정, 적용은 구현 단계)**: 모든 `.form-control`/`.form-select`/`.form-date`는 실제 `<input>`/버튼으로 렌더링될 때 바로 위 `.form-label`과 **네이티브 `<label for>`+`id`**(기본) 또는 **`aria-labelledby`**(커스텀 컴포넌트, 예: SegmentedControl)로 반드시 연결한다.

**3. Error 연결(스펙 확정)**: `.form-control.is-error` 등 ERROR 상태인 필드는 `aria-invalid="true"` + `aria-describedby`로 그 `.form-error-msg` 요소의 `id`를 가리킨다.

**4. 아이콘 전용 버튼 aria-label(스펙 확정)**: Pagination `‹`/`›`에 각각 "이전 페이지"/"다음 페이지" 라벨을 지정한다. Sidebar 토글은 기존 `navToggleLabel` 값을 그대로 유지(변경 없음, 이미 맞게 돼 있었다는 걸 이 ADR이 재확인한다). **이 라벨 문구 결정만 지금 내리고, Live 템플릿 마크업에 실제로 넣는 작업은 이번 ADR 범위 밖**(사용자가 승인한 1순위는 "ADR 작업"으로 한정했고, 마크업 삽입은 "화면 변경"에 해당해 범위를 벗어난다 — 필요하면 별도 작업으로 분리해 요청).

**5. Dropdown/Select 키보드(스펙 확정)**: `ArrowDown`/`ArrowUp`로 옵션 이동, `Enter`로 확정, `Escape`로 패널 닫기(포커스는 트리거로 복귀), `Home`/`End`로 처음/끝 이동(선택), `Tab`은 패널을 닫고 다음 요소로 이동. SearchableSelect는 입력 중 필터링된 목록에도 동일 규칙 적용.

### 결정 이유

- Tablet을 "항상 터치"로 단정하지 않으면서도 확장을 택한 것은, 두 결론(44px 유지냐 확장이냐)의 실패 비용이 대칭이 아니기 때문이다 — 틀렸을 때 손해가 더 큰 쪽(축소 유지)을 피했다.
- 아이콘 라벨 중 Sidebar 토글을 "이미 돼 있다"고 정정한 것은, QA 보고서(ADR-0135)가 실제 재확인 없이 "아이콘 버튼 전부 비어 있다"고 일반화했기 때문이다 — 틀린 전제 위에 새 규칙을 쌓지 않기 위해 다시 확인했다.
- Label/Error/Dropdown 키보드를 "규칙만 정하고 지금 적용 안 함"으로 처리한 것은, 정적 `<div>` 와이어프레임에 `for`/`id`/`keydown` 핸들러를 넣을 실제 DOM이 없어서다 — 지금 억지로 흉내 내면 구현 단계에서 그 흉내를 다시 걷어내야 한다.

### 영향

- `docs/design/ui/styles/components/{input,select,table,button,form}.css` — Tablet 터치타깃 확장(5개 파일, @media 범위만 변경).
- `docs/design/ui/component_catalog.md` — Label/Error/아이콘 라벨/Dropdown 키보드 규칙 4종 신규 기재.
- Live 템플릿·화면 데이터·업무 로직·API 변경 없음.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음
- [ ] 데이터 모델·데이터 사전 — 해당 없음
- [ ] API·화면 문서 — 해당 없음
- [x] 설정·코드 — `components/{input,select,table,button,form}.css`, `component_catalog.md`
- [ ] 테스트 — 해당 없음(Live 템플릿 비변경)

### 검증 방법

- 5개 CSS 파일의 중괄호 균형 검사, @media 경계값(1023px/767px)이 레이아웃 규칙과 터치타깃 규칙에 올바르게 분리됐는지 수동 대조.
- `design_check.py`/`role_check.py` 재실행(ADR 개수 136개 확인, 회귀 없음).

## ADR-0137. 오프라인 동기화 충돌 UI v1.0(잔여작업 2순위)

- **상태**: Accepted (2026-11-02 사용자 일괄 승인)
- **일자**: 2026-11-02
- **관련 ADR/BMD**: ADR-0065(오프라인 저장·동기화 범위 — "해결은 PC 관리자" 제약의 원 소스), ADR-0096(본인 항목=created_by 기준, CG-14 해결 근거), ADR-0130(DiffViewer/CMP-CPX-003 — 재사용 대상), ADR-0131(State Banner 4-상태 — 재사용 대상), ADR-0133(이 화면을 P0로 분류)

### 문맥

사용자가 승인한 잔여작업 2순위. SCR-WORK-M-02를 다시 읽은 결과, 이미 등록부(화면점검)가 찾아낸 CG-12~15 공백 4건이 `actionNotes`에 미해결로 남아 있었다:

- CG-12: "다시 보내기" Action 없음(4xx 수정 후 재전송 경로가 없다).
- CG-13: 비교 보기(항목명·로컬 값·서버 값) 필드 정의 없음.
- CG-14: "본인 항목만"과 FARM_MANAGER "대리 입력 항목"이 모순 — **이미 ADR-0096이 해결해 둔 규칙(본인=created_by)**이 이 화면에 반영되지 않고 있었다.
- CG-15: 알림 탭 진입인데 SCR-NOTIF-01에 "동기화 충돌" 알림 유형이 없음.

화면의 `purpose`는 처음부터 "해결은 관리자가 PC에서 한다"(ADR-0065)로 명확했다 — 그래서 이번 설계는 **모바일에서 로컬/서버 값 중 하나를 고르게 하는 UI를 새로 만들지 않는다.** 그 대신 CG-12·13·14를 기존 컴포넌트로 메우는 것이 범위다. CG-15는 SCR-NOTIF-01 쪽 작업이라 이 화면 범위 밖으로 분리한다(전면 확대 금지).

### 결정

**1. DiffViewer 재사용(CG-13 해결)** — PC의 SCR-QUAL-02가 쓰는 `CMP-CPX-003 DiffViewer`(Before 취소선/화살표/After 강조)를 모바일에 그대로 재사용한다. 새 컴포넌트가 아니라 **읽기 전용 표시**로만 쓴다 — "선택" 버튼을 넣지 않는다(ADR-0065가 못 박은 "PC에서만 해결" 제약을 지키기 위해서다). 카드 데이터에 `diffItems: [{label, before, after}]`를 추가하면 그 카드 아래에 자동으로 그려진다(`_TemplateMobile_v2`에 신규 배선, 기존 `cards` 구조는 바꾸지 않는다 — ADR-0131의 `photoCta` 플래그 추가 방식과 동일한 원칙).

**2. 재전송 Action(CG-12 해결)** — 카드에 `retryLabel`이 있으면 그 카드 아래 `btn btn-md btn-outline` 버튼을 그린다. **충돌(관리자 검토 대기) 카드와 대기(자동 재시도) 카드엔 이 버튼을 넣지 않는다** — 4xx 전송 실패처럼 사용자가 로컬에서 고쳐 다시 보낼 수 있는 경우에만 쓴다(세 상태를 섞으면 "충돌도 내가 고칠 수 있나?"는 오해가 생긴다).

**3. CG-14 반영** — `notice`에 "본인이 입력한(created_by 기준) 항목만 보여줍니다(ADR-0096)"를 명시한다. 새 규칙이 아니라 이미 결정된 걸 화면에 늦게나마 반영하는 것이다.

**4. State Banner 재사용** — 화면 상단에 `stateBanner: {kind: 'syncFailed', ...}`를 추가한다(ADR-0131이 만든 4-상태 배너, 신규 아님). 전송 실패가 가장 급한 상태라 먼저 보이게 한다(원칙7 예외 우선, ADR-0129/0131과 같은 순서 원칙).

**5. CG-15는 범위 밖으로 명시** — SCR-NOTIF-01에 "동기화 충돌" 알림 유형을 추가하는 건 다른 화면의 작업이라 `actionNotes`에 "이 화면 범위 밖, SCR-NOTIF-01 별도 작업"으로만 표시해 두고 이번엔 건드리지 않는다.

**6. 새 Pattern을 만들지 않았다** — ADR-0133이 이 화면을 위해 비워 둔 "SyncConflict 신규 Pattern" 자리는 쓰지 않는다. DiffViewer+State Banner+Button(기존 3개 컴포넌트 재사용)으로 충분해, 새 Pattern 이름을 붙일 만큼 새로운 구조가 아니었다.

### 결정 이유

- 로컬/서버 값을 "고르는" UI를 만들지 않은 것은, 그렇게 하면 ADR-0065의 "해결은 PC에서만" 결정을 모바일에서 사실상 뒤집는 것이기 때문이다 — 이번 작업의 범위는 명시적으로 그 결정을 지키는 것이었다.
- DiffViewer를 새로 만들지 않고 재사용한 것은, 사용자의 "불필요한 신규기능 금지"·"페이지별 중복 CSS 금지" 원칙과 ADR-0130이 이미 검증한 컴포넌트를 또 만드는 게 모순이기 때문이다.
- CG-15를 이번에 같이 처리하지 않은 것은, SCR-NOTIF-01을 건드리면 "화면 1개" 범위가 "화면 2개"로 늘어나 사용자가 승인한 2순위의 범위를 벗어나기 때문이다 — 필요하면 별도 우선순위 항목으로 올린다.

### 영향

- Artifact 라이브 템플릿 1개(`_TemplateMobile_v2`) — DiffViewer·재전송 Action 마크업/CSS/JS 신규 배선. 전역 공유라 다른 모바일 화면도 능력은 생기지만, `diffItems`/`retryLabel`을 채우지 않으면 기존과 동일하다(회귀 없음).
- 화면 데이터 1개(SCR-WORK-M-02) 수정 — CG-12/13/14 반영, CG-15는 명시적으로 범위 밖 처리.
- SCR-NOTIF-01, 업무 로직(동기화 API·ADR-0065/0096 규칙)·Permission 변경 없음.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음
- [ ] 데이터 모델·데이터 사전 — 해당 없음
- [x] API·화면 문서 — 화면설계명세서 Core v1.29(SCR-WORK-M-02, DiffViewer·재전송 Action 반영)
- [x] 설정·코드 — Artifact 라이브 템플릿 1개 + 화면 데이터 1개
- [ ] 테스트 — 해당 없음

### 검증 방법

- `render.js`로 60개 화면 전체 재검증(ALL OK, Danger-키워드 25건 변화 없음).
- SCR-WORK-M-02 렌더 결과에 `diff-viewer`/`diff-before`/`diff-after`/`btn-outline`/`다시 보내기`/`state-banner is-sync-failed`가 실제로 나타나는지 타겟 체크.
- `design_check.py`/`role_check.py` 재실행(ADR 개수 137개 확인).

## ADR-0138. Calendar Pattern v1.0

- **상태**: Accepted (2026-11-02 사용자 일괄 승인)
- **일자**: 2026-11-02
- **관련 ADR/BMD**: ADR-0115(PC 표준 셸 — 목록 행 클릭=상세 갱신 규칙을 날짜 클릭에도 그대로 적용), ADR-0126(Pagination — Calendar 모드에서는 비표시로 범위를 분리), ADR-0130(StatusBadge 6-Bucket `statusBucketOf` — 캘린더 점 색의 유일한 소스), ADR-0133(이 화면의 공백을 처음 지적한 ADR)

### 문맥

사용자가 승인한 잔여작업 3순위. SCR-PLAN-01을 다시 읽은 결과 ADR-0133의 지적이 정확했다 — 제목은 "작업계획 목록/캘린더"인데 실제 데이터는 `columns`/`rows`뿐이고 캘린더 그리드를 그릴 구조가 전혀 없었다. 이 화면은 P0(BMD-0018 Core 거래 백본)로 분류돼 있어, 월 단위로 "이번 달 뭐가 있는지"를 한눈에 보는 캘린더 뷰가 "오늘/이번 달 할 일을 즉시 파악"하는 실제 업무 요구에 맞다.

### 결정

**1. 목록↔캘린더 토글(opt-in)**: `_TemplatePC_v3`에 `calendarItems`/`calendarMonth`/`viewMode` 3개 선택(optional) prop을 추가한다. `calendarItems`가 없는 기존 51개(60-목록9... 정확히는 Calendar 미사용) 화면은 `hasCalendar`가 `false`로 떨어져 **기존 List 전용 동작과 완전히 동일하다** — 회귀가 생길 수 없는 구조다(ADR-0129/0131에서 쓴 것과 같은 "선택 prop" 원칙).

**2. 월 그리드 42칸(6주×7일)**: 고정 6행으로 그려 매달 행 수가 들쭉날쭉해지지 않게 한다. 이번 달 날짜는 진하게, 이전/다음 달로 넘치는 날짜는 `is-other-month`로 옅게, 오늘은 `is-today`로 배경 강조한다.

**3. 점(dot) 색 = StatusBadge 6-Bucket 재사용(신규 색상 없음)**: 하루에 표시할 항목이 있으면 그 `status` 텍스트를 템플릿에 이미 있는 `statusBucketOf()`(ADR-0130, "대기/지연"→Warning, "완료"→Success 등)에 그대로 넣어 점 색을 정한다. 하루 최대 3점, 초과분은 "+N"으로 줄인다(원칙: Progressive Disclosure — 하루에 다 보여주지 않고 필요하면 더 본다).

**4. Pagination은 Calendar 모드에서 끈다**: `hasPagination`에 `isListView` 조건을 추가했다 — 날짜 그리드엔 "페이지"가 없는 개념이라 끈다. Detail 패널·KPI·필터·Action 버튼 등 나머지 구조는 전혀 손대지 않았다(List/Calendar 둘 다 같은 우측 상세 패널을 공유).

**5. 새 Pattern 이름을 이번에 처음 쓴다**: ADR-0133이 분류 체계에 "Calendar"를 이미 넣어 뒀던 그 자리를 이번에 실제로 채운다 — 체계와 구현이 이제 일치한다.

### 결정 이유

- Opt-in(선택 prop) 방식을 쓴 것은, `_TemplatePC_v3`를 쓰는 다른 화면들(ADR-0115가 25개 이상 확대 적용한 그 셸)에 회귀를 만들지 않기 위해서다 — 이 세션의 모든 Pattern 확장(Dashboard/Workflow/Mobile)이 같은 원칙을 썼다.
- 점 색을 새로 정의하지 않고 `statusBucketOf`를 재사용한 것은, "예정/지연/완료"가 이미 List 뷰의 `상태` 컬럼에서 같은 의미로 쓰이고 있어 같은 색 체계를 두 번 정의하면 둘이 어긋날 위험이 생기기 때문이다.
- Pagination을 Calendar에서 끈 것은, "페이지 몇 건"이라는 개념이 날짜 그리드에는 없는 개념이라 억지로 유지하면 오히려 혼란을 주기 때문이다.

### 영향

- Artifact 라이브 템플릿 1개(`_TemplatePC_v3`) — Calendar CSS/마크업/JS 신규 배선(전역 공유, opt-in이라 기존 화면 전부 회귀 없음, 60개 화면 재검증으로 확인).
- 화면 데이터 1개(SCR-PLAN-01) 수정 — `viewMode`/`calendarMonth`/`calendarItems` 추가, 기존 `columns`/`rows`/`kpis`/`detailActions`/`fields`는 그대로 유지(List 뷰로 전환 시 동일하게 동작).
- 업무 로직·API·Permission 변경 없음 — 캘린더 표시용 `calendarItems`는 List 뷰의 기존 `rows`와 같은 사실(작업계획)을 다른 모양으로 보여줄 뿐이다.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음
- [ ] 데이터 모델·데이터 사전 — 해당 없음
- [x] API·화면 문서 — 화면설계명세서 Core v1.29(SCR-PLAN-01, Calendar Pattern 반영)
- [x] 설정·코드 — Artifact 라이브 템플릿 1개 + 화면 데이터 1개
- [ ] 테스트 — 해당 없음

### 검증 방법

- `render.js`로 60개 화면 전체 재검증(ALL OK, Danger-키워드 25건 변화 없음) — `_TemplatePC_v3` 전역 변경이 다른 화면을 깨지 않는지 특히 확인.
- SCR-PLAN-01 렌더 결과에 캘린더 그리드가 정확히 42칸(6×7), 점 5개(calendarItems 5건, 날짜당 최대 2건이라 "+N" 초과 표시 없음), 월 라벨 "2027년 5월"이 나타나는지 타겟 체크.
- SCR-FIELD-01(calendarItems 없음) 렌더 결과에 `cal-grid`가 전혀 나타나지 않고 기존 `dt-row` 목록이 그대로인지 확인(회귀 없음).
- `design_check.py`/`role_check.py` 재실행(ADR 개수 138개 확인).

## ADR-0139. Responsive Breakpoint 실제 배선 v1.0

- **상태**: Accepted (2026-11-02 사용자 일괄 승인)
- **일자**: 2026-11-02
- **관련 ADR/BMD**: ADR-0115(PC 표준 셸 — Sidebar 토글의 원 설계), ADR-0126(Master-Detail — 62:38 비율의 원 설계), ADR-0132(Responsive Breakpoint — 이 ADR이 설계한 규칙을 이번에 실제로 배선한다)

### 문맥

사용자가 승인한 잔여작업 4순위, 가장 범위가 큰 마지막 단계. ADR-0132가 설계한 4단 Breakpoint(Mobile 0~767/Tablet 768~1023/Desktop 1024~1439/Wide 1440+)는 지금까지 `docs/design/ui/styles/**` CSS 파일에만 있었고 **Live 템플릿(Artifact)에는 전혀 배선되지 않았다** — 사용자가 그때 "Artboard 크기는 유지"를 선택했기 때문이다. 이번엔 그 배선 자체가 요청 범위다.

실제로 배선을 시작하면서 구조적 제약 하나를 발견했다: Sidebar 너비(`navWidth`)가 **JS state로 계산된 인라인 스타일 값**(`flex: 0 0 {{navWidth}}`, `'64px'` 또는 `'210px'`)이다 — 순수 CSS `@media` 규칙은 인라인 스타일을 `!important` 없이 이길 수 없다. 또 "Desktop 펼침/Tablet 접힘" 중 어느 쪽을 보여줄지는 **빌드 시점에 결정되는 state**(`navCollapsed`)이지 실행 중인 브라우저의 뷰포트 폭을 아는 게 아니다. 순수 CSS만으로는 "열 때 뷰포트가 Tablet 폭이면 접힌 채로 시작"을 구현할 수 없다.

### 결정

**1. Artboard를 고정에서 유동으로**: `_TemplatePC_v2`/`v3`/`_TemplateTabbedSplit_v1` 3개 템플릿의 최상위 div를 `width: 1280px; height: 800px`(고정)에서 `width: 100%; height: 100%; min-width: 320px`로 바꾼다. `render.js`가 만드는 정적 HTML에서는 `body`가 여전히 요청한 크기(기존처럼 1280×800)로 고정돼 있어 **지금까지의 모든 렌더 결과가 바이트 단위로 동일**하다 — 바뀌는 건 "컨테이너를 꽉 채운다"는 능력뿐이다.

**2. Sidebar — `!important`로 인라인 스타일 덮어쓰기(정당한 사용)**: `app-sidebar` 클래스를 부여하고 `@media (max-width:767px){.app-sidebar{display:none}}`(Mobile 완전 숨김, Bottom Nav가 전담), `@media (min-width:768px) and (max-width:1023px){.app-sidebar{flex-basis:64px !important}}`(Tablet 64px 레일 강제)를 추가한다. `!important`를 쓴 이유는 ADR-0134/0135가 쓴 이유와 같다 — 인라인 스타일(여기서는 JS가 계산해 넣은 값)을 다른 상태보다 항상 이기게 해야 하는데, 셀렉터 명시도만으로는 안전하게 못 이긴다.

**3. 생성자에 점진적 개선(progressive enhancement) 추가**: `typeof window !== 'undefined' && window.innerWidth <= 1023`이면 `navCollapsed`를 `true`로 시작한다. **`render.js`(Node.js)에는 `window`가 없어 이 조건은 항상 거짓이다** — 그래서 60개 화면 전체 재검증이 전부 "ALL OK"로, 기존 정적 렌더와 완전히 동일하게 나온다(직접 확인). 실제 Artifact 편집 화면(브라우저)에서 Tablet 폭으로 열었을 때만 Sidebar가 접힌 채로 시작하는 효과가 생긴다.

**4. Master-Detail — `md-layout`/`md-list-pane`/`md-detail-pane` 클래스 부여**: `_TemplatePC_v3`(62:38)와 `_TemplateTabbedSplit_v1`(56:44, SCR-MASTER-01 전용)에 같은 클래스 체계를 부여하고 Tablet에서 둘 다 "list 68% : detail `clamp(260px,32%,340px)`"로 통일한다(ADR-0132가 PC_v3용으로 정한 값을 TabbedSplit_v1에도 그대로 적용 — 같은 문제를 두 번 다르게 풀지 않는다). Mobile에서는 `md-layout`을 세로로 쌓고 `md-detail-pane`을 숨긴다(방어적 — ADR-0126 결정대로 모바일은 원래 별도 화면).

**5. 알려진 한계 — 이번에 고치지 않는다**: Sidebar의 너비는 Breakpoint에 반응하지만, **그 안의 Nav 항목(전체 라벨 vs 아이콘만)은 빌드 시점에 고정된 콘텐츠**라 Tablet 64px로 좁아져도 전체 텍스트 라벨이 그대로 들어 있다(좁은 칸에 긴 텍스트가 들어가는 모양이 될 수 있다). 이를 제대로 고치려면 두 콘텐츠를 모두 렌더링하고 CSS로 전환하는 마크업 재구성이 필요한데, 이번 ADR 범위(Breakpoint 배선)를 넘어선다 — 별도 과제로 명시한다.

### 결정 이유

- `!important`를 다시 쓴 것은(ADR-0134/0135와 같은 이유), 인라인 스타일을 안전하게 이기는 다른 방법이 없어서다 — JS 계산 값을 CSS 클래스로 완전히 대체하려면 템플릿의 state 로직 자체를 다시 설계해야 하는데, 그건 이번 범위(배선)가 아니라 범위 확대(재작성)에 해당한다.
- `window` 체크를 생성자에 넣어 "진짜 브라우저에서만 동작"하게 한 것은, `render.js`라는 정적 빌드 도구가 `window`를 모른다는 사실을 역이용해 **기존 검증 스크립트를 전혀 깨지 않으면서** 실제 환경에서만 개선이 적용되게 하는, 이 상황에서 가장 안전한 점진적 개선 방법이었기 때문이다.
- Nav 항목 콘텐츠 반응형을 이번에 안 고친 것은, 마크업을 두 벌 렌더링하는 재구성이 필요해 "화면마다 새 CSS 금지"·"전면 재작성 금지" 원칙과 충돌할 위험이 있고, Sidebar *너비*가 반응하는 것만으로도 이번 요청("Breakpoint 배선")의 핵심은 충족되기 때문이다.

### 영향

- Artifact 라이브 템플릿 3개(`_TemplatePC_v2`, `_TemplatePC_v3`, `_TemplateTabbedSplit_v1`) — 전역 공유라 이 템플릿을 쓰는 51개 PC 화면 전체에 능력이 전파된다. `render.js` 정적 렌더 결과는 전부 기존과 바이트 단위로 동일(60개 전체 재검증 확인) — 실제 차이는 브라우저에서 창 폭을 좁혔을 때만 나타난다.
- `_TemplateMobile_v2`는 건드리지 않았다(이미 자체 Breakpoint 불필요 — 항상 모바일 전용).
- 화면 데이터·업무 로직·API·Permission 변경 없음.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음
- [ ] 데이터 모델·데이터 사전 — 해당 없음
- [ ] API·화면 문서 — 해당 없음
- [x] 설정·코드 — Artifact 라이브 템플릿 3개
- [ ] 테스트 — 해당 없음(실제 브라우저 리사이즈 검증은 render.js로 할 수 없음, 아래 검증 방법의 한계 참고)

### 검증 방법

- `render.js`로 60개 화면 전체 재검증(ALL OK, Danger-키워드 25건 변화 없음, 바이트 단위로 기존과 동일 — `window` 미정의로 progressive enhancement가 발동하지 않기 때문).
- 3개 템플릿 모두에서 `app-shell`/`app-sidebar`/(`_TemplatePC_v3`·`TabbedSplit_v1`은) `md-layout`/`md-list-pane`/`md-detail-pane` 클래스와 두 Breakpoint `@media` 규칙이 실제로 출력되는지 타겟 체크(SCR-FIELD-01/SCR-CYCLE-02/SCR-MASTER-01 대표 확인).
- **한계**: `render.js`는 CSS를 실제로 평가하지 않고 텍스트로만 출력한다 — `@media` 규칙이 "존재"하는 것과 실제 브라우저에서 "올바르게 작동"하는 것은 다르다. 이번 세션은 전자만 자동 검증했고, 후자(실제 브라우저 리사이즈 시 Sidebar/Detail이 실제로 저 모양으로 바뀌는지)는 Chrome 도구 연결이 끊겨 이번엔 직접 못 봤다 — 사용자가 Artifact를 열어 창 폭을 줄여 보는 수동 확인을 권장한다.
- `design_check.py`/`role_check.py` 재실행(ADR 개수 139개 확인, 회귀 없음).

## ADR-0140. SCR-SETTLE-02 Master-Detail 전환 v1.0

- **상태**: Accepted (2026-11-02 사용자 일괄 승인)
- **일자**: 2026-11-02
- **관련 ADR/BMD**: ADR-0003(판매/정산 분리 이벤트 모델 — `sales_log`/`settlement_log`/`payment_log` FK 구조의 원 소스), ADR-0014(미수금=정산금액−입금액 공식), ADR-0054(입금 초과 경고), ADR-0115(Master-Detail 셸), ADR-0126(Pagination/DataTable), ADR-0133(이 화면을 SimpleList로 분류했던 그 지점)

### 문맥

사용자가 "SCR-SETTLE-02가 Table/Master-Detail 형태가 아닌 것 같다"고 점검을 요청해, `_TemplatePC_v2` 기반이고 `fields`(상세용)가 `columns`(목록용)와 정확히 같은 3개 필드뿐이라 Detail 패널을 만들어도 추가 정보가 없었다는 걸 확인해 보고했다(구조적으로 의도된 설계, 오류 아님). 그 보고에 대해 사용자가 "연결된 정산 건·판매 건, 미수금 계산 근거가 실제로는 필요하다"며 **요구사항 자체를 바꾸고** Master-Detail 전환을 지시했다.

전환에 필요한 데이터가 실제로 존재하는지 DDL을 확인했다 — 전부 있었다:
- `payment_log.settlement_log_id` → `settlement_log` FK(입금은 이미 정산 건에 연결돼 있다).
- `settlement_log.sales_log_id` → `sales_log` FK(정산은 이미 판매 건에 연결돼 있다).
- `settlement_log`에 `commission_amount`/`transport_cost_amount`/`other_deduction_amount`/`settlement_amount`가 이미 있다 — "미수금 계산 근거"가 이미 계산 가능한 데이터다.
- DDL 주석에 "미수금 = 정산금액 − 입금액"(ADR-0014)이 이미 명시돼 있다.

**즉 이번 요구사항 변경은 백엔드/API 능력 공백이 아니라, 이미 있는 연결·계산을 화면이 보여주지 않던 UI 정보구조 공백이었다** — 새 API·DB 컬럼을 만들 필요가 없다("API 임의변경 금지" 원칙과 자연히 맞는다).

### 결정

**1. 템플릿 전환**: `_TemplatePC_v2` → `_TemplatePC_v3`(Master-Detail 셸). 목록(`columns`/`rows`)은 입금일·입금액·결제수단에 **"연결 판매/정산"** 컬럼을 추가해 목록에서도 어느 건인지 바로 보이게 한다.

**2. 상세 패널에 9개 읽기전용 필드 추가**, 라벨에 구간 표시(`[연결 판매]`/`[연결 정산]`/`[미수금 계산]`)를 붙여 새 섹션 컴포넌트 없이 그룹을 구분한다(기존 `fields` 플랫 리스트 구조를 그대로 쓴다 — 새 컴포넌트를 안 만든다):
   - `[연결 판매]` 작형·판매일·판매금액 — `sales_log` 그대로.
   - `[연결 정산]` 정산건·수수료·운송비·정산금액 — `settlement_log` 그대로, **SCR-SETTLE-01의 S-0012 표본과 정확히 같은 숫자**(수수료 100,000/운송비 50,000/정산금액 2,750,000)를 써서 두 화면이 같은 사례를 가리킬 때 숫자가 어긋나지 않게 했다.
   - `[미수금 계산]` 입금누계·미수금 — `payment_log` 합계와 ADR-0014 공식을 그대로 문장으로 보인다(예: SCR-SALE-02의 "판매금액 = 판매수량×단가(서버 계산)" 필드와 같은 기존 관례 — 계산식을 `rule`에 텍스트로 설명하는 패턴을 재사용).

**3. 권한 정보는 잃지 않고 옮긴다**: `_TemplatePC_v2`의 `rowActions.hiddenFor`(FIELD_WORKER 숨김)·`disabledRows`/`rowTips`(마감 기간 비활성)는 `_TemplatePC_v3`의 `detailActions`가 동적으로 지원하지 않는다(코드로 직접 확인). 이 정보를 삭제하지 않고 **SCR-COST-01이 이미 쓰고 있는 같은 관례**(actionNotes에 "FIELD_WORKER 숨김/ACCOUNT_MANAGER 조회만, 정적 목업은 항상 표시, §0.3 공통 규칙 문서를 따른다")로 옮겼다 — Permission 정보 손실이 아니라 기존 Master-Detail 화면들과 같은 문서화 방식으로 통일한 것이다.

**4. 부수적으로 EG-20·EG-22도 해소**: 전환 작업 범위 안에서 같이 손대는 게 효율적이라고 판단했다 — EG-20(필터 없음)은 작형·정산상태·기간 3개 필터 추가, EG-22(결제수단 자유입력)는 Radio(계좌이체/현금/기타) 전환. EG-21(사유 필드)은 다른 Master-Detail 화면과 같은 방식(Action 시점 입력, `note`에 "사유 필수"로만 명시)이 이미 맞는 처리라 추가 필드 없이 반영 완료로 정리했다.

### 결정 이유

- 새 API·DB 필드를 만들지 않은 것은, DDL을 직접 확인한 결과 필요한 FK와 계산 필드가 전부 이미 있었기 때문이다 — 사용자의 "API 임의변경 금지" 원칙과 "불필요한 신규기능 금지" 원칙 둘 다 자연히 지켜진다.
- `[연결 판매]`/`[연결 정산]`/`[미수금 계산]` 구분을 새 섹션 컴포넌트로 만들지 않고 라벨 텍스트 접두로만 처리한 것은, PC_v3의 `fields` 렌더러가 섹션 구분을 지원하지 않는 걸 확인했고, 새 컴포넌트를 만드는 대신 라벨만으로 충분히 의도를 전달할 수 있었기 때문이다("페이지별 중복 CSS 금지"·"불필요한 신규기능 금지").
- SETTLE-01과 같은 숫자(S-0012, 수수료 100,000 등)를 쓴 것은, 두 화면이 서로 다른 샘플 숫자를 쓰면 "이게 같은 정산 건을 가리키는 게 맞나?"하는 혼란을 주기 때문이다 — 와이어프레임 단계부터 화면 간 정합성을 맞춰 뒀다.
- Permission 정보(FIELD_WORKER 숨김 등)를 코드 동작에서 문서 관례로 옮긴 것은, 이미 다른 모든 Master-Detail 화면(SCR-COST-01 등)이 같은 방식을 쓰고 있어 이 화면만 다른 메커니즘을 유지하면 일관성이 깨지기 때문이다 — 정보 자체는 하나도 빠뜨리지 않았다.

### 영향

- Artifact `project/SCR-SETTLE-02.dc.html` — 템플릿 전환 + 필드/컬럼/필터 확장.
- 업무 로직·API·DB 변경 없음 — 기존 FK·계산 공식을 화면에 노출만 했다.
- Permission 변경 없음(FIELD_WORKER/ACCOUNT_MANAGER 범위 그대로, 표현 방식만 다른 Master-Detail 화면과 통일).

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 이 화면이 구현하는 기존 FR(DOM-17 정산)의 표현 상세를 보강한 것이며 FR 자체(기능 범위)는 바뀌지 않아 PRD 텍스트 수정은 해당 없음
- [ ] 데이터 모델·데이터 사전 — 해당 없음(기존 컬럼만 사용)
- [x] API·화면 문서 — 화면설계명세서 Core v1.29(SCR-SETTLE-02, Master-Detail 전환 반영)
- [x] 설정·코드 — Artifact `project/SCR-SETTLE-02.dc.html`
- [ ] 테스트 — 해당 없음

### 검증 방법

- `render.js`로 60개 화면 전체 재검증(ALL OK, Danger-키워드 25건 변화 없음 — "입금 취소"는 기존에도 감지되던 것과 동일).
- 렌더 결과에 `[연결 판매]`/`[연결 정산]`/`[미수금 계산]` 9개 필드와 `md-list-pane`/`md-detail-pane`가 실제로 나타나는지, `undefined`·미해결 `{{`가 없는지 타겟 체크.
- SCR-SETTLE-01과 숫자 일치(수수료 100,000/운송비 50,000/정산금액 2,750,000/판매금액 2,900,000) 수동 대조.
- `design_check.py`/`role_check.py` 재실행(ADR 개수 140개 확인).

## ADR-0141. 상세 패널 스크롤 가시성 개선 v1.0

- **상태**: Accepted (2026-11-02 사용자 일괄 승인)
- **일자**: 2026-11-02
- **관련 ADR/BMD**: ADR-0115(결정8 — List/Detail 독립 스크롤의 원 설계), ADR-0140(SCR-SETTLE-02 필드 12개로 확장, 이 ADR을 촉발)

### 문맥

ADR-0140에서 SCR-SETTLE-02의 상세 필드를 3개→12개로 늘린 뒤, 사용자가 "상세정보가 많으면 스크롤로 볼 수 있게 개선해 달라"고 요청했다. 코드를 먼저 확인했다 — `_TemplatePC_v3`의 Detail 패널 본문(`{{displayFields}}` 루프를 감싸는 div)은 **이미 `flex: 1 1 auto; overflow-y: auto; min-height: 0;`**였고, 그 조상 요소(`md-layout`→`md-detail-pane`→Main content→상위 flex row)도 전부 `min-height: 0`이 제대로 이어져 있어 flexbox 스크롤의 표준 패턴을 그대로 따르고 있었다 — **스크롤 메커니즘 자체는 ADR-0115 결정8("좌측 목록·우측 상세 패널은 각각 독립적으로 스크롤된다")부터 이미 있었다.**

실제 공백은 다른 데 있었다: 이 템플릿 어디에도 스크롤바를 스타일링하는 CSS가 없어서, OS/브라우저가 "스크롤 중에만 스크롤바 표시"로 설정돼 있으면(맥OS 기본값 등) 패널에 내용이 넘쳐도 아무 표시가 없다 — 사용자가 "다 안 보인다"고 느끼는 건 "스크롤이 안 된다"가 아니라 "스크롤되는지 알 길이 없다"였을 가능성이 크다.

### 결정

**1. 항상 보이는 얇은 스크롤바**: `.md-pane-body`(List/Detail 패널 본문 공용, 신규 클래스 부여)·`.app-sidebar`·`.app-main`(PC_v2 전용)에 `scrollbar-width: thin`(Firefox) + `::-webkit-scrollbar`류(Chrome/Safari/Edge) 스타일을 추가한다. 색은 기존 `--color-border-strong` 계열(`#CBD2DA`, hover `#9CA3AF`)을 그대로 쓴다 — 새 색상 토큰을 만들지 않는다.

**2. `_TemplatePC_v3`/`_TemplateTabbedSplit_v1`의 List/Detail 패널 본문에 `md-pane-body` 클래스 부여**(기존 `docs/design/ui/styles/master-detail.css`가 이미 쓰던 이름 재사용, 새 이름 안 만듦), `_TemplatePC_v2`의 Main 영역에 `app-main` 클래스 부여(`_TemplatePC_v3`/`TabbedSplit_v1`이 이미 쓰는 `app-sidebar`와 짝 맞춤).

**3. 메커니즘 자체는 바꾸지 않는다**: `overflow-y: auto`/`min-height: 0`는 손대지 않았다 — 이미 맞게 돼 있었다.

### 결정 이유

- 스크롤 메커니즘을 다시 설계하지 않고 가시성만 더한 것은, 코드를 직접 읽어 메커니즘이 이미 ADR-0115 때부터 올바르게 동작하고 있었다는 걸 확인했기 때문이다 — 멀쩡한 걸 다시 만들면 회귀 위험만 생긴다.
- 3개 PC 템플릿 전체에 일관 적용한 것은, SCR-SETTLE-02 하나만 고치면 다른 화면이 같은 상황(필드가 늘어나는 미래 변경)에서 똑같은 오해를 다시 만들기 때문이다 — 전역 공유 템플릿이라 한 번 고치면 전체에 전파된다.

### 영향

- Artifact 라이브 템플릿 3개 — 전역 공유라 PC 51개 화면 전체에 전파(시각적 스크롤바 스타일만, 레이아웃·동작 변경 없음).
- 화면 데이터·업무 로직·API 변경 없음.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음
- [ ] 데이터 모델·데이터 사전 — 해당 없음
- [x] API·화면 문서 — 화면설계명세서 Core v1.29(SCR-SETTLE-02 절에 함께 기록 — 스크롤 CSS는 템플릿 공통 적용이라 다른 화면 절에는 개별 기재하지 않음)
- [x] 설정·코드 — Artifact 라이브 템플릿 3개
- [ ] 테스트 — 해당 없음(스크롤바 실제 표시는 `render.js`로 검증 불가, 브라우저 전용)

### 검증 방법

- `render.js`로 60개 화면 전체 재검증(ALL OK, Danger-키워드 25건 변화 없음).
- SCR-SETTLE-02/SCR-MASTER-01/SCR-CYCLE-02 렌더 결과에 `md-pane-body`/`app-main` 클래스와 `::-webkit-scrollbar-thumb` 규칙이 실제로 나타나는지, 기존 `overflow-y: auto`가 그대로인지 확인.
- `design_check.py`/`role_check.py` 재실행(ADR 개수 141개 확인).

## ADR-0142. SCR-PLAN-01↔SCR-PLAN-02 프로세스 정합성 수정 v1.0

- **상태**: Accepted (2026-11-02 사용자 일괄 승인)
- **일자**: 2026-11-02
- **관련 ADR/BMD**: ADR-0050(crop_cycle_id 구성요소 불변), ADR-0051(work_plan 재할당 — 담당자만 변경), ADR-0096(담당자 후보 제한), ADR-0108(field_assignment), ADR-0125(fieldMode 조회/수정), ADR-0134(Modal 컴포넌트 0개 확인)

### 문맥

사용자가 "SCR-PLAN-02가 SCR-PLAN-01에서 어떻게 구동되는지" UI/UX·업무 관점에서 프로세스 점검을 요청했다. 두 화면의 실제 데이터를 대조한 결과 7건을 발견했다:

1. PLAN-01에 `navLinks`가 없어 PLAN-02로의 연결이 설계도구에서 **끝까지 끊겨 있었다**(반대 방향만 있어 단방향).
2. PLAN-02의 `entryPath`가 "행 '일정 변경'"을 언급하는데 PLAN-01의 실제 Action 이름은 "수정"이다 — 라벨이 어긋나 있었다.
3. PLAN-01·PLAN-02 둘 다 "담당 바꾸기"를 갖고 있었고, PLAN-02는 "모달(새 담당자+사유 필수)"이라고 적어 뒀는데 **이 프로젝트엔 Modal 컴포넌트가 없다**(ADR-0134, 60개 화면 전수 확인). 참조하는 UI 자체가 설계된 적이 없었다.
4. PLAN-02 제목은 "등록/수정/재할당" 세 가지를 표방하는데 `fields`는 네 필드(작업코드·예정일·담당자·작형) 전부 항상 수정 가능 — ADR-0051의 "재할당은 work_plan만(담당자만) 변경"을 필드 단위로 전혀 지키지 않고 있었다.
5. "작형" 필드만 유일하게 `component`가 없고 `rule`에 "(CG-05)" 미해결 표식이 방치돼 있었다.
6. PLAN-01의 "수정" Action note가 "예정일·목표량 수정"이라고 적어 뒀는데, PLAN-02의 `fields`엔 "목표량"이 아예 없었다(CG-06, 제안만 있고 미반영).
7. CG-08(마감·중단·실패 작형엔 계획 등록을 막아야 한다)이 PLAN-02 쪽 텍스트로만 존재하고, 정작 등록 버튼이 있는 PLAN-01엔 아무 연동 표시가 없었다.

### 결정

**1. navLinks 추가**: PLAN-01에 `navLinks: [SCR-PLAN-02, SCR-WORK-M-01]`을 추가해 양방향으로 만든다.

**2. 라벨 정정**: PLAN-02의 `entryPath`를 PLAN-01의 실제 Action 이름("+ 계획 등록"/"수정"/"담당 바꾸기")과 정확히 맞춘다.

**3. Modal을 참조하지 않는다 — PLAN-02를 formMode로 재설계**: 새 Modal을 만드는 대신(이 프로젝트에 없다, ADR-0134 유지), **PLAN-02 자신을 `formMode`(register/edit/reassign) 3가지로 재사용**한다. "담당 바꾸기"는 모달이 아니라 PLAN-02를 `formMode=reassign`으로 여는 것이다. 새 컴포넌트·새 화면을 만들지 않았다.

**4. `fieldMode`(ADR-0125 기존 메커니즘)로 모드별 Edit/View를 분리**:
   - `register`(신규 등록): 작업코드·예정일·목표량·담당자·작형 **전부 Edit**, 사유 없음.
   - `edit`(일정 변경, PLAN-01 "수정"): **예정일·목표량·사유만 Edit**, 작업코드·담당자·작형은 `fieldMode:'view'`.
   - `reassign`(담당 바꾸기): **담당자·사유만 Edit**, 나머지는 `fieldMode:'view'`.
   정적 목업은 대표로 `edit` 모드 한 벌만 그리고(현재 `context`가 이미 "진행 중인 계획"을 가리키고 있어 가장 자연스러운 대표 상태다), 나머지 두 모드의 차이는 각 필드의 `rule`과 `actionNotes`에 전부 텍스트로 남긴다(세 번 그리지 않는다 — ADR-0140 등에서 쓴 "정적 목업은 대표 상태 하나" 원칙 재사용).

**5. "작형" 필드 보강**: `component: CMP-INP-012`(읽기전용 표시) + `viewValue`에 "등록 후 변경 불가(ADR-0050)" 명시. CG-05를 반영 완료로 정리한다.

**6. "목표량" 필드 추가**: 숫자+단위(㎡), `edit`에서 Edit 가능 — CG-06을 반영 완료로 정리한다(단위 필드 보강 포함).

**7. "사유" 필드 추가**: `edit`·`reassign`에서 필수(work_plan_history 기록), `register`는 신규라 불필요.

**8. CG-08을 PLAN-01에 연동 명시**: PLAN-01의 "+ 계획 등록" 버튼이 특정 작형으로 필터가 좁혀졌을 때 그 작형의 상태(마감/중단/실패)를 기준으로 비활성돼야 한다고 actionNotes에 명시한다(실제 비활성화 로직은 구현 단계 — 이 화면은 필터로 여러 작형을 동시에 보여줘 지금은 하나의 작형에 묶이지 않는다).

**9. 버튼 정리**: PLAN-02의 `buttons`에서 "담당 바꾸기"를 제거한다(이제 formMode 진입 방식이라 화면 안의 별도 버튼이 아니다) — "저장"(현재 formMode의 Edit 필드만 저장)과 "변경 이력 보기"만 남긴다.

### 결정 이유

- Modal을 새로 만들지 않고 기존 화면(PLAN-02)의 formMode로 재사용한 것은, 이 프로젝트에 Modal 컴포넌트가 없다는 걸 이미 확인했고(ADR-0134), 사용자의 "불필요한 신규기능 금지" 원칙과도 맞기 때문이다 — 있는 화면을 모드만 나눠 다시 쓰는 게 더 적은 변경이다.
- 세 formMode를 각각 따로 그리지 않고 대표 상태(`edit`) 하나 + 텍스트 설명으로 처리한 것은, 이 프로젝트의 정적 와이어프레임 전체가 "대표 상태 하나 + 나머지는 rule/note로 설명"하는 같은 관례를 쓰고 있어서다(ADR-0126의 Read/Edit 모드 캡션과 동일한 원칙).
- CG-08을 지금 완전히 구현하지 않고 "연동 명시"로만 처리한 것은, PLAN-01이 여러 작형을 동시에 보여주는 목록이라 "지금 어떤 작형을 보고 있는지"가 필터 상태에 달려 있고, 그 필터 상태에 따른 조건부 비활성화는 정적 목업의 표현 범위를 넘어서기 때문이다 — 구현 단계로 명확히 넘긴다.

### 영향

- Artifact `project/SCR-PLAN-01.dc.html` — `navLinks` 추가, 2개 detailAction note에 목적지·formMode 명시, CG-08 연동 note 추가.
- Artifact `project/SCR-PLAN-02.dc.html` — `fieldMode`로 모드별 Edit/View 분리, 필드 2개(목표량·사유) 추가, 작형 필드 보강, "담당 바꾸기" 버튼 제거, `entryPath`/`purpose`/`notice` 정정.
- 업무 로직(ADR-0051 재할당 범위, ADR-0050 식별자 불변) 자체는 바뀌지 않았다 — 화면이 그 로직을 지금까지 안 지키고 있던 걸 맞춘 것이다.
- API·DB·Permission 변경 없음.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음(기존 FR의 화면 표현 정합성 수정)
- [ ] 데이터 모델·데이터 사전 — 해당 없음
- [x] API·화면 문서 — 화면설계명세서 Core v1.29(SCR-PLAN-01, SCR-PLAN-02 반영)
- [x] 설정·코드 — Artifact `project/SCR-PLAN-01.dc.html`, `project/SCR-PLAN-02.dc.html`
- [ ] 테스트 — 해당 없음

### 검증 방법

- `render.js`로 60개 화면 전체 재검증(ALL OK, Danger-키워드 25건 변화 없음).
- PLAN-02 렌더 결과에 "목표량"·"사유" 필드와 ADR-0050 인용이 실제로 나타나는지, `undefined`·미해결 `{{`가 없는지 타겟 체크.
- PLAN-01 렌더 결과에 `SCR-PLAN-02` navLink가 나타나는지 확인.
- `design_check.py`/`role_check.py` 재실행(ADR 개수 142개 확인).

## ADR-0143. PC Sidebar 전역 메뉴 통일 v1.0

- **상태**: Accepted (2026-11-02 사용자 일괄 승인)
- **일자**: 2026-11-03
- **관련 ADR/BMD**: ADR-0115(PC 표준 셸 — Sidebar 자체의 원 설계), ADR-0116(TabbedSplit_v1 신설)

### 문맥

사용자가 "SCR-PLAN-01과 SCR-PLAN-02의 왼쪽 메뉴가 다르다"고 점검을 요청했다. 코드를 대조한 결과, Sidebar 메뉴(`GROUPS` 상수)는 화면 데이터로 전달되는 게 아니라 **PC 템플릿 3개 각각에 독립적으로 하드코딩**돼 있었고, 세 벌이 서로 드리프트돼 있었다:

- `_TemplatePC_v3`(28개 화면, PLAN-01 포함): 7개 그룹, `[prefix, label]` 쌍으로 24개 Screen Prefix 전체를 정확히 커버, 하위 항목까지 정밀하게 활성 표시. **가장 정확한 버전.**
- `_TemplatePC_v2`(18개 화면, PLAN-02 포함): 그룹 이름부터 다르고("영농관리"→"영농"), "경영" 그룹은 prefix 2개인데 하위 라벨 3개("분석"이 짝 없음), "관리" 그룹은 prefix 4개인데 하위 라벨 5개("외부데이터"가 짝 없음) — 자체 데이터 오류. 하위 항목 활성 표시 기능 자체가 없었다(그룹 단위로만 뭉뚱그림).
- `_TemplateTabbedSplit_v1`(SCR-MASTER-01 1개 화면): 자재·인력·장비·수확·품질·저장·판매·정산 8개 Prefix가 **메뉴 어디에도 없었다.** "영농관리" 그룹 하위 라벨에 "판매·정산"·"순익 분석"이 들어 있어 다른 그룹 내용을 잘못 복붙한 흔적이 보였다. 하위 활성 표시는 `sid.indexOf('SCR-MASTER') === 0 ? '기준정보 코드 관리' : ''`로 **이 화면 하나만 하드코딩**돼 있어 다른 화면에 재사용하면 작동하지 않는다.

사용자가 승인한 범위: (1) DB는 신규 `nav_menu` 테이블, (2) 메뉴 관리 화면은 완전히 새로운 자리(SCR-MASTER 계열이 아님), (3) 작업은 2단계로 — **1단계(이 ADR)**: 3개 템플릿의 Sidebar를 즉시 통일. **2단계(ADR-0144)**: DB·API·신규 화면 설계.

### 결정

**1. `_TemplatePC_v3`의 GROUPS를 단일 기준(Single Source)으로 삼는다**: 7개 그룹(홈/영농관리/생산관리/판매·정산/경영관리/기준정보관리/설정), `[prefix, label]` 쌍 구조, `sid.indexOf(ch[0]) === 0` 매칭 로직을 그대로 세 템플릿 전부에 동일하게 적용한다.

**2. "설정" 그룹에 `SCR-MENU` prefix를 미리 배정**: 기존엔 `prefixes: [], children: []`로 비어 있던 자리였다 — 2단계에서 만들 SCR-MENU-01이 들어갈 자리를 지금 미리 마련해 둔다(`prefixes: ['SCR-MENU'], children: [['SCR-MENU', '메뉴 관리']]`).

**3. `_TemplatePC_v2`에 하위 항목 정밀 활성 표시 기능을 새로 추가**: 그룹 단위 뭉뚱그림(`showChildren`)을 없애고 `_TemplatePC_v3`와 똑같이 하위 항목 하나하나를 `[prefix,label]` 매칭으로 강조한다. 마크업도 아이콘+라벨 구조로 통일.

**4. `_TemplateTabbedSplit_v1`의 하드코딩 제거**: `SCR-MASTER` 전용 `activeChildLabel` 변수를 없애고 범용 `sid.indexOf(ch[0]) === 0` 매칭으로 교체 — 이제 이 템플릿을 다른 화면이 쓰게 되어도 메뉴가 올바르게 동작한다.

**5. 데이터는 그대로 템플릿에 둔다(아직)**: 이번 1단계는 "3개가 서로 다른 문제"만 해소한다. "하드코딩 자체를 없애고 DB에서 가져온다"는 ADR-0144(2단계)의 범위다 — 코드 주석으로 "실제 구현 단계에서는 GET /nav-menu로 대체된다"는 걸 미리 남겨 둔다.

### 결정 이유

- `_TemplatePC_v3`를 기준으로 고른 것은, 세 벌 중 유일하게 자체 데이터 오류(개수 불일치)가 없고 24개 Prefix를 전부 커버하는 완전한 버전이었기 때문이다 — 셋을 적당히 섞어 새로 만들면 또 다른 불일치를 만들 위험이 있다.
- "설정" 그룹에 `SCR-MENU`를 미리 배정한 것은, 2단계에서 화면을 만들 때 Sidebar 쪽을 또 건드리지 않아도 되게 하기 위해서다 — 1단계 작업에 이미 그 자리를 마련해 두면 2단계가 화면 자체만 추가하면 끝난다.

### 영향

- Artifact 라이브 템플릿 3개 — 전역 공유라 PC 46개 화면 전체(Mobile 제외)에 동일한 메뉴가 전파된다.
- 화면 데이터·업무 로직·API·Permission 변경 없음 — Sidebar는 어느 화면 데이터에도 속하지 않는 템플릿 자체 구조였다.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음
- [ ] 데이터 모델·데이터 사전 — 해당 없음(2단계에서 다룸)
- [x] API·화면 문서 — 화면설계명세서 Core v1.29 개정 이력에 통합 기재(SCR-MENU-01 신설 절의 배경 설명으로 연결, 이 ADR 자체는 화면 내용을 바꾸지 않아 개별 화면 절에는 기재하지 않음)
- [x] 설정·코드 — Artifact 라이브 템플릿 3개
- [ ] 테스트 — 해당 없음

### 검증 방법

- `render.js`로 60개 화면 전체 재검증(ALL OK, Danger-키워드 25건 변화 없음).
- SCR-PLAN-01(PC_v3)·SCR-PLAN-02(PC_v2)·SCR-MASTER-01(TabbedSplit_v1) 세 화면의 렌더 결과에서 7개 그룹 라벨이 전부·동일하게 나타나는지, SCR-MASTER-01에서 이전에 없던 "자재 관리"~"정산 관리" 8개 항목이 이제 나타나는지 확인.
- `design_check.py`/`role_check.py` 재실행(ADR 개수 143개 확인).

## ADR-0144. 메뉴 내비게이션 DB화 + 메뉴 관리 화면 설계 v1.0

- **상태**: Accepted (2026-11-02 사용자 일괄 승인)
- **일자**: 2026-11-03
- **관련 ADR/BMD**: ADR-0019·ADR-0057(물리삭제 금지, 사용중지 패턴), ADR-0116·ADR-0127(TreeAccordion — 재사용 대상), ADR-0143(1단계, 통일된 GROUPS가 이 설계의 입력)

### 문맥

사용자가 메뉴 내비게이션을 구조적으로 개선해 달라고 요청하며 3가지를 확인했다: (1) DB는 신규 `nav_menu` 테이블(기존 `code_master`/`code_detail` 재사용 아님 — 메뉴는 업무 코드가 아니라 UI 구조라 성격이 다르다), (2) 관리 화면은 완전히 새로운 자리(기준정보관리/MASTER 계열이 아님), (3) 1단계(ADR-0143, 완료)와 2단계로 나눠 진행.

설계를 시작하면서 구조적 경계를 하나 발견했다: Permission 매핑표(`영농경영플랫폼_Permission매핑표_v1.10.docx`)는 **FR-ID → 도메인코드 → Permission코드** 순서로 구성돼 있고, 모든 Permission 코드가 PRD의 특정 FR에 묶여 있다. "메뉴 관리"는 PRD 162건 FR 어디에도 없는 **새 업무 범위**다 — 그래서 Permission 코드를 지금 확정하려면 먼저 새 FR이 PRD에 들어가야 하는데, PRD는 `product-planning-manager`가 소유하고 사용자 승인이 필요하다(CLAUDE.md). 이 ADR은 그 경계를 넘지 않는다.

### 결정

**1. `nav_menu` 테이블 신설(DDL 12, draft)**:
```sql
CREATE TABLE nav_menu (
    nav_menu_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    parent_id UUID REFERENCES nav_menu(nav_menu_id) ON DELETE CASCADE, -- NULL=그룹, NOT NULL=하위메뉴
    menu_key TEXT NOT NULL,          -- 그룹 라벨(예: '영농관리') 또는 하위메뉴 라벨
    icon TEXT,                       -- 그룹 전용(이모지/아이콘 키), 하위메뉴는 NULL
    screen_prefix TEXT,              -- 하위메뉴 전용(예: 'SCR-FIELD'), 그룹은 NULL
    sort_order INTEGER NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT true,
    permission_code TEXT,            -- 선택: 이 메뉴를 보려면 필요한 권한(미정이면 전체 공개)
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(app_user_id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by UUID REFERENCES app_user(app_user_id) ON DELETE SET NULL,
    deactivated_at TIMESTAMPTZ,       -- 물리삭제 없음(ADR-0019/0057과 동일 패턴)
    deactivated_by UUID REFERENCES app_user(app_user_id) ON DELETE SET NULL,
    deactivate_reason TEXT,
    CONSTRAINT chk_nav_menu_deactivate_reason CHECK (deactivated_at IS NULL OR deactivate_reason IS NOT NULL)
);
CREATE INDEX idx_nav_menu_parent ON nav_menu(parent_id);
```
`code_master`/`code_detail`을 재사용하지 않은 이유는 사용자가 이미 확인한 그대로다 — 메뉴는 아이콘·정렬순서·연결 Screen 같은 전용 속성이 필요해 업무 코드 테이블과 성격이 다르다.

**2. API(제안, API 명세 v1.21에 반영)**: `GET /nav-menu-items`(활성 메뉴 트리 조회 — 실제 구현 단계에서 Sidebar가 이 엔드포인트를 호출해 `GROUPS`를 대체한다), `POST /nav-menu-items`(등록), `PATCH /nav-menu-items/{id}`(수정), `PATCH /nav-menu-items/{id}/deactivate`(사용중지, 사유 필수).

**3. 신규 화면 `SCR-MENU-01`(완전히 새로운 자리)**: "설정" 그룹(ADR-0143이 미리 비워 둔 자리) 아래 단독 화면. **Pattern은 `_TemplateTabbedSplit_v1`을 그대로 재사용**한다 — SCR-MASTER-01이 지금 쓰는 탭+좌우분할 컴포넌트와 동일(ADR-0116이 ADR-0114의 `_TemplateTree_v1`를 이미 대체했음을 확인, `_TemplateTree_v1`은 현재 어떤 화면에도 쓰이지 않는 보존용 미사용 템플릿이라 새로 끌어쓰지 않는다). 대분류(그룹)→상세(하위메뉴)라는 모양이 SCR-MASTER-01의 코드관리 구조(탭1 그룹 관리, 탭2 하위메뉴 관리)와 정확히 같기 때문이다. CRUD는 등록·수정·사용중지만(물리삭제 없음, ADR-0019/0057). 상세정보 패널은 조회 모드(Label/Value)에서 "수정"으로 입력 모드(Label/Input)로 전환한다(ADR-0127 패턴 재사용). Sidebar 실시간 미리보기 같은 새 UI는 만들지 않는다 — "이 설정대로 반영되면 Sidebar가 이렇게 바뀐다"는 안내는 actionNotes 텍스트로만 남기고, 실제 렌더링 미리보기는 구현 단계로 넘긴다(이 세션의 컴포넌트 재사용 원칙 — 템플릿에 없는 기능을 새로 만들지 않는다).

**4. Permission/PRD는 "제안" 상태로만 남긴다**: Permission 코드는 `NAV_MENU_MANAGE`(제안, SYS_ADMIN·FARM_OWNER만 — 메뉴는 전사 영향이라 고위험)로 API 명세에 "제안, Permission맵 공식화 대기"라고 명시한다. **`영농경영플랫폼_Permission매핑표_v1.10.docx`·역할권한매트릭스·PRD는 이 ADR에서 수정하지 않는다** — 새 FR 신설이 필요하고 그건 product-planning-manager의 소유 범위다.

**5. Live 템플릿 실제 배선은 구현 단계로**: ADR-0143이 이미 "`GET /nav-menu`로 대체된다"는 주석을 남겨 뒀다 — 이 ADR은 그 전환을 위한 DDL·API·화면 설계까지이고, 정적 와이어프레임 3개 템플릿의 `GROUPS` 하드코딩을 지금 실제 API 호출로 바꾸지는 않는다(와이어프레임은 실제 네트워크 호출을 할 수 없다).

### 결정 이유

- Permission/PRD를 확정하지 않고 "제안"으로만 남긴 것은, 이 프로젝트의 가장 중요한 원칙("모든 결정은 ADR/BMD에만, PRD는 전담 에이전트+사용자 승인")을 스스로 어기지 않기 위해서다 — 여기서 임의로 Permission 코드를 매핑표에 써넣으면 그 자체가 "결정이 PRD 체인을 거치지 않고 끼어든" 사례가 돼, 이 프로젝트가 과거에 겪었던 바로 그 문제(CLAUDE.md가 경고하는 사례)를 재현한다.
- Tree Pattern을 재사용한 것은, 사용자의 "불필요한 신규기능 금지" 원칙과 직접 맞고, SCR-MASTER-01이 이미 같은 모양(그룹→하위 코드)을 검증된 컴포넌트로 갖고 있어서다.
- DDL만 draft로 두고 적용하지 않은 것은, 이 프로젝트의 다른 모든 DDL(9/10/11)과 같은 규칙이다 — dry-run+승인 전까지는 실제 DB에 반영하지 않는다.

### 영향

- `database/ddl/012_draft_adr0144_navmenu.sql` 신규(draft, 미적용).
- `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.21.md` — `nav-menu-items` 엔드포인트 3~4개 추가, Permission은 "제안" 표시.
- Artifact `project/SCR-MENU-01.dc.html` 신규(`_TemplateTabbedSplit_v1`을 dc-import, SCR-MASTER-01과 같은 공용 템플릿을 공유 — 템플릿 자체는 수정하지 않는다). 다른 화면 회귀 없음 확인 필요(SCR-MASTER-01도 같은 템플릿을 쓰므로 함께 재검증).
- **Permission매핑표·역할권한매트릭스·PRD는 변경하지 않음** — 후속 과제로 명시. (**2026-11-04 후속 처리로 해소**: 사용자가 직접 "Permission매핑표 v1.10에 NAV_MENU_MANAGE를 정식 등재하고 PRD에도 FR을 추가해 달라"고 지시 — product-planning-manager 범위의 결정을 사용자가 직접 승인한 것으로 보고 진행. PRD v1.23이 신규 DOM-23·FR-MENU-01을 등록, Permission매핑표 v1.11이 NAV_MENU_MANAGE(FARM_OWNER·SYS_ADMIN)를 정식 등재, 역할권한매트릭스 v1.10이 같은 배정을 반영. API 명세 Core v1.25·화면설계명세서 Core v1.32가 "제안" 표시를 전부 제거하고 FR-MENU-01/정식 Permission으로 갱신. 기존 v1.10/v1.9/v1.22/v1.24/v1.31 파일은 삭제하지 않고 그대로 유지했다(사용자 지시).)
- 업무 데이터·기존 API·기존 Permission 변경 없음.

### 관련 소스 갱신

- [x] 요구사항 또는 PRD — PRD v1.23, 신규 DOM-23(메뉴·내비게이션 관리)·FR-MENU-01 (**2026-11-04 정식 등록, 더 이상 의도적 미반영 아님**)
- [x] 데이터 모델·데이터 사전 — DDL 12, **2026-11-04 live `farm_db`에 적용 완료**(그룹 7·하위메뉴 25건 시드 확인)
- [x] API·화면 문서 — API 명세 Core v1.25(FR-MENU-01/NAV_MENU_MANAGE 정식 반영), 화면설계명세서 Core v1.32
- [x] 설정·코드 — Artifact `SCR-MENU-01` 신규(기존 `_TemplateTabbedSplit_v1` 재사용, 템플릿 자체는 무수정)
- [x] 테스트 — DDL 12를 live `farm_db`에 적용(2026-11-04), `nav_menu` 그룹 7건·하위메뉴 25건 확인. Permission매핑표 v1.11·역할권한매트릭스 v1.10·PRD v1.23 상호 일치는 `design_check.py`/`role_check.py` 재실행으로 확인(C5·C9·역할 위반 0건 전부 통과)

### 검증 방법

- `render.js`로 60개 화면(+ 신규 SCR-MENU-01) 전체 재검증 — `_TemplateTabbedSplit_v1`을 공유하는 기존 SCR-MASTER-01이 회귀 없는지 특히 확인.
- DDL 12의 SQL 문법을 수동 검토(실제 DB 적용은 다음 승인 이후).
- `design_check.py`/`role_check.py` 재실행(ADR 개수 144개 확인). C9(Permission 코드가 매핑표에 있는지) 체크에서 `NAV_MENU_MANAGE`가 "제안" 상태라 매핑표에 없는 것은 **의도된 결과**임을 보고에 명시한다.

## ADR-0145. 로그인 화면(PC+모바일) CI 로고 추가 v1.5

- **상태**: Accepted (2026-11-07, v1.5 — v1.4(3안 확정) 직후 사용자 피드백으로 격자 선 밝기·발광 강도 미세조정)
### 문맥

사용자가 로그인 화면(SCR-COMMON-01)에 플랫폼을 상징하는 CI 로고를 추가해 달라고 요청했다. 요구한 느낌은 "미래지향적이고 농업경영에 대한 확실한 믿음을 주는" 것. 지금까지 이 세션에서 다룬 UI 작업은 레이아웃·상태·접근성 등 구조적 수정이었고, 브랜드 마크(로고)를 추가하는 것은 처음이다. `_TemplatePC_v2`는 SCR-COMMON-01을 포함해 54개 화면이 공유하는 템플릿이라, 템플릿을 고치면 그 54개 화면 전부에 영향이 간다 — 한 화면만을 위한 변경을 어떻게 격리할지가 핵심 설계 질문이었다. v1.0은 PC(SCR-COMMON-01)만 반영하고 모바일(SCR-COMMON-01-M)은 범위 밖으로 명시했으나, 사용자가 곧바로 같은 날 모바일도 포함해 달라고 요청해 v1.1로 확장했다 — 결정의 반전이 아니라 처음부터 예상했던 다음 단계를 바로 이어서 반영한 것.

### 결정

1. **템플릿에 opt-in 슬롯만 추가, 화면별로 켠다**: `_TemplatePC_v2`와 `_TemplateMobile_v2` 양쪽에 각각 새 prop `logoMark`(기본 미설정/false)와 계산값 `hasLogo = !!p.logoMark`를 추가하고, 본문 최상단(안내문 `{{purpose}}` 바로 위)에 `sc-if value="{{hasLogo}}"`로 감싼 로고 블록을 둔다. `SCR-COMMON-01.dc.html`·`SCR-COMMON-01-M.dc.html`만 `"logoMark": true`를 설정한다. 다른 화면들(PC 53개, 모바일 전부)은 이 prop을 설정하지 않으므로 `hasLogo`가 항상 false — 렌더링 결과가 기존과 바이트 단위로 동일하다(render.js 전체 스윕으로 확인).
2. **로고 디자인**: 인라인 SVG 라운드 사각 배지(PC 44×44, 모바일 36×36 — 동일 비율·동일 path, 크기만 축소). 안에 새싹을 2개의 기하학적 리프(흰색, 곡선이 아닌 명확한 베지어 2개로 단순화)와 직선 줄기로 표현하고, 잎 끝에 작은 원("데이터 노드")을 둬 "영농 + 디지털 트윈(데이터 기반 확신)"을 동시에 암시한다. 새 색상 토큰은 만들지 않고 `docs/design/ui/styles/tokens.css`에 이미 있는 5개만 쓴다: `--color-primary`(#1E5631, 배지 배경 그라디언트 시작)·`--color-primary-hover`(#163F24, 그라디언트 끝)·`--color-primary-border`(#3F7A54, 배지 테두리)·`--color-primary-subtle`(#E8F2EC, 데이터 노드 원 채움)·`--color-text-strong`(#1B2430, 워드마크)·`--color-text-muted`(#6B7280, 영문 태그라인). 리터럴 hex로 썼지만(이 템플릿들의 기존 관례 — 전체가 CSS 변수가 아니라 인라인 style 리터럴) 값은 토큰과 동일하다. PC/모바일 SVG의 `<linearGradient>` id는 `cdtpLogoGrad`/`cdtpLogoGradM`로 다르게 둬 혼동을 막았다(두 화면이 같은 DOM에 동시에 렌더되는 경우는 없지만 습관적으로 분리).
3. **워드마크는 기존 공식 명칭을 그대로 사용**: "무안지역 영농경영플랫폼"(국문, 굵게)과 "Crop Data Twin Platform"(영문, 소문자 자간 넓힌 태그라인) — 둘 다 `CLAUDE.md` 1절에 이미 쓰여 있는 프로젝트의 공식 이름이다. 새 네이밍이나 축약어를 만들지 않았으므로 BMD 결정이 아니다.
4. **모바일 로그인(SCR-COMMON-01-M)도 포함(v1.1)**: `_TemplateMobile_v2`에 같은 opt-in 슬롯을 추가하고 `SCR-COMMON-01-M.dc.html`에서 켰다. 이 템플릿은 로그인 화면을 `sid === 'SCR-COMMON-01-M'` 문자열 비교로 이미 `authGate` 취급하고 있었지만(기존 코드), 로고 슬롯은 그 관례를 따르지 않고 PC와 동일하게 명시적 `logoMark` prop으로 켰다 — 화면 ID 문자열 매칭에 암묵적으로 의존하지 않고 두 템플릿의 로고 On/Off 방식을 똑같게 유지하기 위해서다.
5. **마크 재디자인(v1.2, 2026-11-04)**: v1.1의 "잎 2개 + 줄기 + 끝단 원" 배지를 사용자가 "식상하다"고 지적하며 "더 미래지향적이고 자연 진화적인 스타일리시한 느낌"을 요청했다. opt-in 슬롯 구조(결정 1)·배지 컨테이너(라운드 사각형, PC 44×44/모바일 36×36)·워드마크(결정 3)는 그대로 두고, 배지 **안쪽 마크만** 교체했다:
   - **형태**: "피들헤드(fiddlehead) 성장 곡선" — 베지어 곡선 하나가 아래(줄기)에서 위로 올라가며 나선형으로 말려 들어가는 형태(어린 고사리 새순이 펴지기 전의 말린 모양 — "펴지지 않은 잠재력/성장 중"을 상징). 길·별도 리프 윤곽선 없이 선 하나로 단순화해 작은 크기(36px)에서도 뭉개지지 않게 했다.
   - **"데이터 노드"**: 곡선 위에 지름이 다른 원 3개(기저 1.4px·중간 1.8px·나선 중심부 1.1px)를 올려 "성장 과정의 추적된 데이터 지점"을 암시하고, 중간 노드 주위에만 얇은 반투명 "궤도 고리"(센서/스캔 링)를 둬 미래지향적·디지털적 느낌을 더했다.
   - **그라디언트 교체**: 배지 배경 그라디언트를 `--color-primary`(#1E5631) 단색조 2단(결정 2의 `#1E5631→#163F24`)에서 `--color-primary`(#1E5631, 토양/유기)→`--color-success`(#0F766E, 데이터/디지털) 2색으로 바꿔, "자연(흙)에서 데이터(디지털 트윈)로 진화한다"는 의미를 색 자체에 담았다. 새 색상이 아니라 `tokens.css`에 이미 있는 `--color-success`를 재사용했다(결정 이유의 "디자인 토큰 일관성" 원칙 유지).
   - PC(`cdtpLogoGrad`)·모바일(`cdtpLogoGradM`) 양쪽에 동일 교체.
6. **마크 재디자인(v1.3, 2026-11-07)**: 사용자가 v1.2의 피들헤드 나선도 "마음에 안 든다"고 재지적하며 "신뢰감, AI시대 미래지향적, 사용자에게 매력적, 화면에서 각인될 수 있을 것"을 요구했다. v1.2까지 두 번 모두 가늘고 섬세한 곡선형 일러스트(잎·나선)였는데, 작은 배지(36~44px)에서는 그런 디테일이 또렷하게 각인되기보다 흐릿한 낙서처럼 보일 위험이 있다고 판단해, 이번엔 **형태를 단순·대담하게, 색은 하나의 또렷한 포인트로 집중**하는 방향으로 바꿨다 — opt-in 구조·컨테이너·워드마크는 그대로:
   - **형태**: "수렴하는 3개 선 + 하나의 빛나는 노드" — 서로 다른 지점(좌·중앙·우)에서 시작한 곡선 3개가 위쪽 한 점으로 모여든다("여러 입력(작업·비용·수확 등 현장 데이터)이 하나의 통찰로 수렴한다"는 이 플랫폼의 데이터 트윈 개념을 직접 형상화). 점으로 장식하던 v1.2와 달리 장식 요소를 없애고 선 3개+노드 1개로 최소화해 작은 크기에서도 한눈에 읽힌다.
   - **"빛나는 노드"**: 수렴점에 `--color-info`(#2F5FE3, 기존 토큰)로 채운 원을 두고, SVG `<feGaussianBlur>` 필터로 그 뒤에 같은 색의 부드러운 발광 테두리(halo)를 추가했다 — "AI/데이터가 바로 지금 통찰을 계산해 내고 있다"는 느낌을 가장 또렷한 단일 지점으로 전달한다(장식을 흩어두지 않고 한 곳에 집중해야 각인된다고 판단).
   - **배경 톤 조정**: 배지 그라디언트를 v1.2의 초록→틸(`#1E5631→#0F766E`, 두 색이 섞여 다소 흐릿한 중간 색조를 만들었다)에서 같은 초록 계열 2단(`--color-primary` #1E5631 → `--color-primary-active` #0F2E19, 둘 다 기존 토큰)으로 되돌려 더 짙고 안정적인 "신뢰감" 바탕을 만들고, 유일한 포인트 컬러(파란 노드)가 더 선명하게 도드라지게 했다.
   - PC(`cdtpLogoGrad`/`cdtpLogoGlow`)·모바일(`cdtpLogoGradM`/`cdtpLogoGlowM`) 양쪽에 동일 교체. (참고: v1.3 작업 시작 시점에 다른 writer가 이 템플릿들의 다른 부분을 먼저 수정해 둔 최신 버전이 있었다 — 로고 블록 자체는 영향받지 않았음을 확인한 뒤 그 최신본을 기준으로 교체했다.)
7. **시안 비교 선행 + 사용자 선택(v1.4, 2026-11-07)**: v1.0~v1.3 세 번 모두 "이 세션에서 SVG 좌표만 추론해 바로 와이어프레임에 발행 → 사용자가 보고서야 안다"는 같은 실패 패턴을 반복했다. 사용자가 "데이터 기반 농업형(잎+데이터+네트워크) / 영농경영·수익형(논밭 곡선+성장 그래프) / 스마트 플랫폼형(농지+디지털 그리드/AI 심볼)" 3가지 테마로 시안을 만들어 먼저 보여 달라고 요청해, 와이어프레임을 직접 고치기 전에 **별도의 비교 전용 Artifact 페이지**(일반 HTML, 3개 시안을 실제 로그인 화면 배치로 미리보기 포함)를 새로 발행해 세 시안을 한 번에 제시했다. 사용자가 "3안(스마트 플랫폼형)"을 선택해, 그 시안의 SVG를 그대로 두 템플릿(`_TemplatePC_v2`·`_TemplateMobile_v2`)의 로고 블록에 옮겼다:
   - **형태**: 가느다란 격자(3×3, 그리드 라인)를 배지 안에 깔고, 격자 한 칸(가운데 위)을 반투명 파란 사각형(`#2F5FE3`, opacity 0.22)으로 채워 "이 칸을 AI가 들여다보고 있다"는 포인트를 만든다. 그 칸 바로 아래에 벼 새싹(줄기+잎 2개, 구상적이지만 작게)을 올려 "디지털 격자 위에 실제 작물이 있다"는 구도를 만든다.
   - **"AI 포인트"**: 강조된 격자 칸 위쪽에 v1.3과 같은 발광 노드(파란 원 + `<feGaussianBlur>` halo)를 둬 "플랫폼이 지금 이 지점을 계산하고 있다"는 느낌을 준다.
   - **배경**: v1.3의 단색조 그라디언트(`#1E5631→#0F2E19`)를 v1.1과 같은 좀 더 밝은 2단(`#1E5631→#163F24`)으로 되돌려, 배지 안의 격자 선(`#6FAE85`, 옅은 초록)이 또렷하게 보이도록 명도 대비를 확보했다.
   - PC·모바일 로고의 `<filter>` `stdDeviation`을 1.3→1.4로 소폭 키워 비교 페이지의 96px 확대본과 느낌이 더 가깝게 맞췄다.
8. **미세조정(v1.5, 2026-11-07)**: v1.4를 반영한 직후 사용자가 "격자 선이 눈에 잘 안 들어온다, 밝게 해 달라"와 "발광 강도가 약하다, 개선해 달라"고 요청했다. 형태(격자·새싹·강조 칸 위치)는 그대로 두고 색·강도만 조정했다:
   - **격자 선**: `#6FAE85`(stroke-opacity 0.55, width 0.7)를 더 밝은 민트 `#B9E8CB`(stroke-opacity 0.85, width 0.85)로 바꿔 짙은 초록 배경 위에서 또렷이 보이게 했다.
   - **발광 노드**: halo 반경 2.6→4.4, `<feGaussianBlur stdDeviation>` 1.4→2.1로 키우고 필터의 여유 영역(`x`/`y`/`width`/`height`)도 -60%/220%에서 -90%/280%로 넓혀 커진 블러가 잘리지 않게 했다. halo·중심 점의 색 자체도 `#2F5FE3`(차분한 블루)에서 더 밝은 `#4C8DFF`로 바꾸고 opacity도 0.6→0.85로 올렸다. 중심 점 테두리에 얇은 흰색 링(stroke-opacity 0.9)을 추가해 윤곽을 한 번 더 또렷하게 했다.
   - PC(`cdtpLogoGrad`/`cdtpLogoGlow`)·모바일(`cdtpLogoGradM`/`cdtpLogoGlowM`) 양쪽 동일 적용.

### 결정 이유

- **컴포넌트 재사용 원칙 유지**: 새 템플릿이나 새 UI 컴포넌트를 만들지 않고 기존 템플릿 2개에 opt-in 슬롯만 추가했다 — 이 세션 전체에서 지켜온 "템플릿에 없는 기능을 새로 만들지 않는다" 원칙과 동일 선상.
- **공유 화면의 회귀 위험 차단**: prop을 기본값 false로 두고 명시적으로 켠 화면에만 반영되게 해, 템플릿 변경이 흔히 동반하는 "의도하지 않은 전역 영향"을 구조적으로 차단했다(ADR-0143에서 겪은 "템플릿 하드코딩 drift" 문제의 반대 방향 교훈 — 이번엔 처음부터 opt-in으로 설계). PC·모바일 두 템플릿 모두 같은 패턴을 반복해 두 화면 그룹에 걸친 일관성도 확보했다.
- **디자인 토큰 일관성**: 새 브랜드 색을 들고 오지 않고 이미 승인된 5개 토큰만 재사용해, "미래지향적"이라는 느낌은 색이 아니라 기하학적 형태(단순화된 리프 2개 + 데이터 노드)로 구현했다. "확실한 믿음"이라는 요구는 톤 다운된 그린 그라디언트(과장된 비비드 컬러 대신 기존 브랜드 그린의 짙은 변주)와 절제된 레이아웃으로 표현했다. PC·모바일 모두 동일한 형태·색상을 비율만 줄여 재사용해 플랫폼 간 CI 일관성을 유지했다.
- **네이밍 결정 회피**: 영문 약칭(예: "AgriTwin")이나 새 슬로건을 만드는 것은 BMD급 브랜드 결정이라 이 ADR의 범위를 넘는다. 이미 승인된 공식 명칭만 그대로 노출했다.
- **v1.2 재디자인 이유**: 사용자가 명시적으로 "식상하다"고 평가했으므로 같은 모티프(잎 모양)를 다듬는 것보다 모티프 자체를 바꾸는 게 요청에 맞다고 판단했다. "자연 진화적"이라는 표현을 "성장이 아직 끝나지 않고 펼쳐지는 중"이라는 의미(피들헤드 나선)로 해석했고, "미래지향적"은 데이터 노드·궤도 고리라는 추상적 UI 모티프로, "스타일리시"는 잎 윤곽선 2개짜리 구상적 형태보다 선 하나로 축약된 추상적 형태로 표현했다. 컨테이너·워드마크·opt-in 구조는 전혀 안 건드려 회귀 위험을 v1.0/v1.1이 이미 검증한 범위로 한정했다.
- **v1.3 재디자인 이유**: v1.2도 사용자 마음에 들지 않았다 — 두 번째 미스였다. 이 세션 환경에는 아티팩트를 실제로 렌더링해 눈으로 보는 수단이 없어(브라우저 도구 연결 끊김, artifact-emulator는 클라우드 세션 전용이라 이 로컬 세션에서 미작동 확인) 매번 SVG 좌표를 수학적으로 추론만 하고 발행했다는 근본 한계를 재검토했다. v1.0·v1.2 모두 "가늘고 섬세한 곡선 일러스트"였다는 공통점에서, 작은 배지 크기(36~44px)에서는 섬세함이 오히려 "또렷한 각인"을 방해할 수 있다고 판단해 이번엔 정반대 방향(선 3개 + 점 1개로 극단적으로 단순화, 장식 요소 전부 제거, 색 포인트를 하나로 집중)을 시도했다. "신뢰감"은 짙은 단색조 배경으로, "AI시대 미래지향적"은 발광 효과를 준 단일 노드로, "각인"은 요소 수를 줄여 표현했다 — 추측에 의존하는 세 번째 변경이라는 점을 사용자에게도 투명하게 알렸다.
- **v1.4 방식 전환 이유**: v1.3도 결국 "이 세션이 혼자 추측해서 바로 발행 → 틀리면 다시 추측"을 반복하는 구조였고, 세 번 중 두 번이 빗나갔다. 근본 원인(세션에 렌더링 확인 수단이 없음)은 해결할 수 없었지만, "추측 전에 여러 시안을 사용자가 직접 보고 고르게 한다"는 과정 자체는 바꿀 수 있었다 — 사용자가 먼저 이 방향(3가지 테마 시안 요청)을 제시했고, 이를 받아 와이어프레임에 바로 쓰지 않고 별도 비교 페이지를 발행해 실제 확인은 사용자의 브라우저에서 이뤄지게 했다. 선택된 시안을 그대로 옮겼으므로 이번엔 이 세션의 미적 추측이 아니라 사용자의 명시적 선택이 반영 근거다.
- **v1.5 미세조정 이유**: v1.4 전체 방향(격자+새싹+발광 포인트)은 사용자가 이미 선택해 확정했으므로 재설계가 아니라 색·강도 수치 조정이다. 이번엔 추측이 아니라 사용자가 실제로 반영된 로고를 보고 준 구체적 피드백("격자 선이 안 보인다", "발광이 약하다")을 그대로 따랐다 — v1.0~v1.3의 "혼자 추측" 문제가 v1.5에는 해당하지 않는다.

### 영향

- `_TemplatePC_v2.dc.html`: prop 선언 1개(`logoMark`), 계산값 1개(`hasLogo`), 반환 객체에 필드 1개, 마크업 블록 1개(opt-in `sc-if`) 추가. 이 템플릿을 쓰는 53개 다른 화면은 `logoMark`를 설정하지 않아 **무변화**.
- `SCR-COMMON-01.dc.html`: `dc-import`에 `logo-mark="{{logoMark}}"` 속성 추가, `renderVals()`에 `"logoMark": true` 추가.
- `_TemplateMobile_v2.dc.html`: 같은 패턴으로 prop·계산값·반환 필드·마크업 블록 추가(아이콘 36px, 워드마크 폰트 축소). 이 템플릿을 쓰는 다른 모바일 화면은 `logoMark`를 설정하지 않아 **무변화**.
- `SCR-COMMON-01-M.dc.html`: `dc-import`에 `logo-mark="{{logoMark}}"` 속성 추가, `renderVals()`에 `"logoMark": true` 추가.
- (v1.2) `_TemplatePC_v2.dc.html`·`_TemplateMobile_v2.dc.html`의 로고 `<svg>` 내부만 교체(그라디언트 stop 2번째 색, path 1개, circle 4개) — opt-in 구조·컨테이너·워드마크·다른 53/모바일 화면에는 영향 없음.
- (v1.3) 같은 두 파일의 로고 `<svg>` 내부를 다시 교체(그라디언트 stop 2번째 색, `<filter>` 1개 신설, path 3개, circle 3개) — opt-in 구조·컨테이너·워드마크는 여전히 무변화.
- (v1.4) 같은 두 파일의 로고 `<svg>` 내부를 세 번째로 교체(그리드 `<line>` 8개, 강조 사각형 1개, 새싹 path 1개, 발광 노드 2개) — opt-in 구조·컨테이너·워드마크는 여전히 무변화. 신규로 별도 비교 Artifact(일반 HTML 페이지, 와이어프레임과 무관한 독립 산출물)를 발행 — 사용자 선택이 끝난 뒤에도 기록용으로 남긴다.
- (v1.5) 같은 두 파일의 로고 `<svg>` 중 격자 `<g>`의 stroke 색·굵기·투명도, 발광 `<filter>`의 blur 크기·영역, 발광 노드 2개의 반경·색·투명도, 중심 점 테두리 링 1개 추가 — 색·수치만 바뀌고 형태(격자 칸 수, 새싹 모양, 강조 칸 위치)는 v1.4와 동일.
- 업무 데이터·API·DB·Permission 변경 없음 — 순수 시각 요소.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음(브랜드 마크는 FR 대상이 아님)
- [ ] 데이터 모델·데이터 사전 — 해당 없음
- [x] API·화면 문서 — 화면설계명세서 Core v1.29(SCR-COMMON-01, CI 로고 반영) — v1.2~v1.5 마크 재디자인·조정은 전부 시각 요소만이라 화면설계명세서 추가 갱신은 불필요로 판단(필드·API·권한 변경 없음)
- [x] 설정·코드 — Artifact `_TemplatePC_v2.dc.html`·`SCR-COMMON-01.dc.html`(v1.0), `_TemplateMobile_v2.dc.html`·`SCR-COMMON-01-M.dc.html`(v1.1 추가), 두 템플릿의 로고 `<svg>` 내부 재교체·조정(v1.2~v1.5), 비교용 신규 Artifact(v1.4)
- [x] 테스트 — render.js 전체 스윕(61개 화면, 로고 블록이 SCR-COMMON-01·SCR-COMMON-01-M 2개에만 나타나는지 확인) — v1.2~v1.5 모두 동일 스윕 재실행

### 검증 방법

- `render.js`로 61개 화면 전체 재검증(v1.0~v1.5 각 변경 후 1회씩 총 6회): 전부 `undefined`/미해결 `{{`/`NaN` 없이 통과, 신규 로고 마크업이 SCR-COMMON-01·SCR-COMMON-01-M 2개 파일의 렌더 결과에만 나타나고 나머지 59개에는 나타나지 않음을 확인(템플릿 공유에 따른 의도치 않은 전역 노출이 없음을 입증). v1.5에서는 밝아진 격자 색(`#B9E8CB`)과 커진 발광 노드(`r="4.4" fill="#4C8DFF"`) 문자열이 두 화면의 렌더 결과에만 있는지로 재확인.
- Artifact 발행 후 두 파일(`_TemplatePC_v2.dc.html`·`_TemplateMobile_v2.dc.html`) sha256 해시 일치는 v1.0~v1.2에서 확인했으나, v1.3~v1.5는 발행 직전 최신 버전을 다시 읽어 그 위에 교체했으므로 발행 후 재조회로 로고 블록 내용만 재확인했다. v1.5는 발행 직전 재조회한 버전이 바로 전 발행(v1.4)과 동일해 — 다른 writer의 개입 없이 안전하게 교체했다.
- `design_check.py`/`role_check.py` 재실행, 기존 기준선과 동일·회귀 없음 확인(v1.2~v1.5 모두 순수 시각 변경이라 ADR/DDL/Permission 카운트에 영향 없음).
- **v1.4의 검증은 "렌더링 추론"이 아니라 "사용자의 실제 선택"이다**: 비교 Artifact는 사용자 자신의 브라우저에서 렌더링되므로, v1.0~v1.3이 안고 있던 "이 세션은 결과를 본 적이 없다"는 한계가 v1.4에서는 선택 단계에서 해소됐다. v1.5는 반영된 실물에 대한 사용자의 구체적 피드백을 그대로 따른 조정이라 같은 원칙이 이어진다. render.js 검증은 여전히 "깨지지 않았는지"만 보증한다.

## ADR-0146. SCR-WORK-01 상세정보 완성 v1.0

- **상태**: Accepted (2026-11-03, 작성 직후 사용자 요청에 따라 즉시 구현·검증 완료 — 인덱스 표와 동기화)
### 문맥

사용자가 "SCR-WORK-M-01(모바일 빠른입력)과 SCR-WORK-01(PC 조회/정정)의 관리 항목이 같아야 할 것 같다, 특히 WORK-01 상세정보에 항목이 부족해 보인다"고 점검을 요청했다. 점검 결과 WORK-01의 상세정보 패널은 작업내용·분류·수정사유 3필드뿐이었고, M-01이 입력받는 작형·작업계획·작업코드·작업일·예외작업여부·실적작업량·장비·자재/인력/장비/사진이 전혀 보이지 않았다. 이어서 사용자가 SCR-WORK-M-02(동기화 충돌 확인)·SCR-WORK-02(정정이력)까지 포함해 재점검을 요청했고, 4개 화면을 하나의 파이프라인(모바일 입력→동기화→충돌 시 PC 검토→정정이력)으로 보니 중간 단계(PC 검토·해결)가 거의 비어 있다는 게 드러났다. 이 ADR은 그중 "WORK-01이 무엇을 보여줘야 하는가"를 다룬다 — 충돌 해결 파이프라인 자체는 ADR-0147·ADR-0148에서 별도로 다룬다.

점검 과정에서 더 심각한 발견이 하나 나왔다: SCR-PLAN-01의 `navLinks`(ADR-0142가 "추가했다"고 기록한 것)가 실제로는 화면에 전혀 보이지 않고 있었다. `_TemplatePC_v3` 템플릿 자체에 `navLinks`를 렌더링하는 마크업이 없었기 때문이다(`_TemplatePC_v2`에는 있다). ADR-0142 당시 render.js 전체 스윕이 "ALL OK"를 통과한 이유는 스윕이 `undefined`/미해결 `{{`/`NaN`만 검사하기 때문 — 쓰이지 않는 prop은 아무 오류도 내지 않아 이 결함을 잡지 못했다. SCR-WORK-01도 WORK-02로 가는 연결이 필요한데 같은 함정에 빠지지 않으려면 템플릿 자체를 고쳐야 했다.

### 결정

1. **상세정보에 읽기전용 9필드 추가**: 작형(crop_cycle_id)·작업코드(work_code_id)·작업일(log_date, 목록 컬럼 재표시)·작업계획(work_plan_id, 예외작업이면 "예외 작업(계획 없음)")·계획 작업량(`work_plan.target_quantity`/`target_unit` 조인)·실적 작업량(`work_log.actual_qty`/`actual_unit`, ADR-0147로 신설)·작성자(user_id, 목록 컬럼 재표시)·동기화 상태(sync_status, 목록 컬럼 재표시)·자재·인력·장비·사진 요약(건수만). 전부 `fieldMode: 'view'`로 실제 ViewField(CMP-DIS-004, ADR-0125)로 렌더되게 했다 — 기존 SCR-PLAN-01의 "작업코드"·"담당자" 필드가 `rule`에만 "읽기전용"이라고 적고 `fieldMode`를 빠뜨려 실제로는 입력란처럼 보이는 것과 같은 함정을 피했다.
2. **자재·인력·장비·사진은 건수 요약만, 상세 수정은 각 도메인 화면 책임(ADR-0046)**: SCR-MATERIAL-01·SCR-LABOR-01·SCR-EQUIP-01이 각자의 사용기록을 관리하고(ADR-0046 "KPI 집계·시계열 조회가 필요하면 전용 테이블"), WORK-01은 조회·정정 화면이라 중복 UI를 만들지 않는다. 사진도 모바일 전용 업로드(FR-WORK-10, ADR-0087)이지 PC에서 새로 추가하는 경로가 없어 WORK-01에 뷰어를 만들지 않는다.
3. **필터에 "동기화 상태" 추가**(CG-16 일부 해소): API가 v1.8부터 `sync_status` 쿼리를 지원했는데도 필터에 없었다. 작업코드·필지·담당자·취소 포함 필터는 이번 범위 밖(CG-16 나머지)으로 명시.
4. **`_TemplatePC_v3`에 navLinks 렌더 블록 신설**: `_TemplatePC_v2`에 있던 것과 완전히 같은 마크업(`hasNav`/`navLinks`, "이동 →" 푸터)을 추가했다. SCR-WORK-01에 `navLinks:[{SCR-WORK-02}]`를 설정해 WORK-02(정정이력)로 가는 연결을 만들었다 — 이 템플릿 수정 덕에 SCR-PLAN-01이 이미 갖고 있던 `navLinks` 설정도 처음으로 실제 화면에 나타나게 된다(부수 효과, 20개 공유 화면 중 navLinks를 설정한 화면 전부가 영향받는다).

### 결정 이유

- **같은 유형의 결함을 반복하지 않기 위해 근본 원인(템플릿)을 고쳤다**: ADR-0142가 겪은 "데이터는 추가했지만 템플릿이 안 그려준다"는 함정을 WORK-01에서 또 밟지 않으려고, 화면 데이터만 바꾸는 대신 템플릿 자체에 기능을 추가했다. 이는 기존 컴포넌트 재사용 원칙과도 맞는다 — `_TemplatePC_v2`에 이미 있던 걸 그대로 가져온 것이라 새 UI를 만든 게 아니다.
- **읽기전용 필드는 정정 대상이 아닌 식별 정보를 감사·조회 목적으로 보여주는 것**: `PATCH /work-logs/{id}`가 `details`/`category`/`extra_data`만 허용하는 건 그대로 두고(식별 필드를 함부로 고치지 못하게 막는 기존 설계가 맞다), "보이지 않는다"는 사용자의 불만만 해소했다. 수정 가능 범위를 넓히지 않았다.
- **도메인 경계를 지켰다**: 자재·인력·장비 사용내역을 WORK-01에 전부 끌어오면 SCR-MATERIAL-01 등과 책임이 겹친다. 건수 요약 + 참조 안내로 "조회는 되지만 수정은 거기서"라는 경계를 명확히 했다.

### 영향

- `_TemplatePC_v3.dc.html`: `navLinks` 관련 prop·계산값(`hasNav`)·반환 필드·마크업 블록 추가(opt-in, `navLinks` 미설정 화면은 무변화). 이 템플릿을 공유하는 SCR-PLAN-01/02, SCR-SETTLE-01/02 등 약 20개 화면 중 `navLinks`를 이미 설정해 둔 화면(SCR-PLAN-01)은 이제부터 "이동 →" 링크가 실제로 보인다 — 다른 화면은 `navLinks`가 비어 있어 무변화.
- `SCR-WORK-01.dc.html`: 필드 9개, 필터 1개, `navLinks` 1개 추가. 업무 데이터·DB 변경 없음(단, 실적 작업량 필드는 ADR-0147의 DDL 13을 전제로 한다).

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음(기존 FR 범위 안의 표시 보강)
- [ ] 데이터 모델·데이터 사전 — 해당 없음(이 ADR 자체는 DDL 변경 없음, ADR-0147이 별도로 다룸)
- [x] API·화면 문서 — 화면설계명세서 Core v1.29(SCR-WORK-01, 상세정보 9필드+동기화충돌 Action+사진조회 반영)
- [x] 설정·코드 — Artifact `SCR-WORK-01.dc.html`, `_TemplatePC_v3.dc.html`(navLinks 슬롯 신설)
- [x] 테스트 — render.js 전체 스윕(61개 화면), SCR-WORK-01·SCR-PLAN-01 모두 "이동 →" 링크가 실제 렌더되는지 타겟 검증

### 검증 방법

- `render.js`로 61개 화면 전체 재검증: `undefined`/미해결 `{{`/`NaN` 없이 통과.
- 타겟 스크립트로 SCR-WORK-01의 "이동 →" 링크·DiffViewer 행·신규 필드가 실제 HTML에 나타나는지, SCR-PLAN-01의 "이동 →" 링크도 함께 나타나는지 확인. **1차 검증에서 `hasNav`/`navLinks`를 템플릿 반환 객체에 추가하는 걸 빠뜨려 두 화면 다 렌더되지 않는 걸 발견 → 수정 후 재검증, 양쪽 다 통과.**
- Artifact 발행 후 두 파일 sha256 해시 일치 확인.

## ADR-0147. 작업일지 실적 작업량(actual_qty/actual_unit) 컬럼 신설 v1.0 (CG-09 사후 결정화)

- **상태**: Accepted (2026-11-03, 작성 직후 사용자 요청에 따라 즉시 구현·검증 완료 — 인덱스 표와 동기화)
### 문맥

ADR-0146 점검 중 발견: `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.17.md`부터 `v1.21.md`까지 5개 버전 전부가 `POST /work-logs` 요청 필드에 `actual_qty`(선택)·`actual_unit`을 적어 두고 근거를 "CG-09"(화면점검 등록부 코드)로만 달았다. `docs/DECISIONS.md` 전체를 검색해도 이 결정을 뒷받침하는 ADR이 없고, `database/ddl/001_create_tables.sql`의 `work_log` 테이블에도 저장할 컬럼이 없었다. CLAUDE.md의 "모든 결정은 ADR/BMD에만 존재한다, 어긴 적이 한 번 있었고 되돌려야 했다"는 원칙이 API 명세 레이어에서 5개 버전째 조용히 어겨지고 있었던 셈이다. 게다가 SCR-WORK-M-01의 actionNotes는 이 필드를 "계획 대비 실적 비교(WORK-01 목적)"를 위해 추가했다고 명시하는데, 저장할 컬럼이 없으니 그 목적 자체가 애초에 실현 불가능한 상태였다.

### 결정

1. `work_log`에 `actual_qty NUMERIC`, `actual_unit TEXT`를 추가한다(DDL 13, 둘 다 NULL 허용 — 모든 작업유형에 수량 개념이 있는 건 아니므로 선택 입력 유지). `actual_qty`가 있으면 `actual_unit`도 있어야 한다는 CHECK만 둔다(단위 코드 체계를 강제하지 않음 — "계획과 같은 단위 권장"은 API 계층 안내로 충분).
2. CG-09를 이 ADR로 사후 정식화한다. API 명세는 v1.22에서 "DDL 13 적용 전까지는 저장할 컬럼이 없었다"는 사실을 명시해 과거 버전들의 공백을 기록으로 남긴다(삭제·은폐하지 않음, CLAUDE.md "절대 삭제하지 않는다" 원칙).
3. 계획 대비 비교는 `work_plan.target_quantity`/`target_unit`(기존 컬럼, 신규 아님)과 `work_log.actual_qty`/`actual_unit`을 조인해 WORK-01 상세정보에서 보여준다(ADR-0146).

### 결정 이유

- **문서화와 구현 가능성 사이의 간극을 메웠다**: API 명세에 적혀 있다고 해서 실제로 동작 가능한 건 아니다. 이번 발견은 "문서에 적혀 있으면 끝"이 아니라 DDL까지 추적해야 진짜 공백이 보인다는 걸 보여준다.
- **새 테이블이 아니라 기존 테이블에 컬럼만 추가**: ADR-0046 원칙(KPI 집계·시계열 조회·서버 검증·크로스도메인 FK가 필요할 때만 전용 테이블) 어디에도 해당하지 않는 단순 스칼라 값이라 `work_log`에 바로 추가하는 게 맞다.
- **단위를 엄격한 코드 체계로 강제하지 않음**: 이미 `work_plan.target_unit`도 자유 TEXT라 같은 수준의 엄격도를 유지했다. 과도한 검증 규칙을 새로 만들지 않는다는 이 프로젝트의 관행과 일치한다.

### 영향

- DDL: `work_log.actual_qty`, `work_log.actual_unit` 신규 컬럼(DDL 13, **2026-11-04 live `farm_db`에 적용 완료**).
- API: `POST /work-logs` 요청 필드가 이제 실제로 저장된다(v1.22). `GET /work-logs/{id}` 응답에 포함.
- 화면: WORK-01 상세정보(ADR-0146)의 "계획 작업량"·"실적 작업량" 필드가 이 컬럼을 쓴다.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음(CG-09는 FR이 아니라 화면 리뷰 등록부 코드)
- [x] 데이터 모델·데이터 사전 — DDL 13, **2026-11-04 live `farm_db`에 적용 완료**
- [x] API·화면 문서 — API 명세 v1.22, 화면설계명세서 Core v1.29(SCR-WORK-01 절에 반영)
- [x] 설정·코드 — Artifact `SCR-WORK-01.dc.html`(ADR-0146에서 이미 반영, 이 ADR이 그 전제를 공식화)
- [x] 테스트 — DDL 13을 live `farm_db`에 적용(2026-11-04), `work_log.actual_qty`/`actual_unit` 컬럼 존재 확인

### 검증 방법

- DDL 13의 SQL 문법을 수동 검토(CHECK 제약 포함).
- API 명세 v1.22의 §5(DOM-05) 본문 표에 `actual_qty`/`actual_unit`·DDL 13 인용이 반영됐는지 확인.
- `design_check.py` 재실행, ADR 개수 148개(ADR-0146~0148 포함) 확인.

## ADR-0148. 동기화 충돌 PC 해결 파이프라인 v1.0

- **상태**: Accepted (2026-11-03, 작성 직후 사용자 요청에 따라 즉시 구현·검증 완료 — 인덱스 표와 동기화)
### 문맥

ADR-0146 점검에서 SCR-WORK-M-01·SCR-WORK-01·SCR-WORK-M-02·SCR-WORK-02 4개 화면을 하나의 파이프라인으로 놓고 보니, `docs/DECISIONS.md`의 ADR-0065 결정 6("서버가 충돌 항목을 돌려주면 `SYNC_FAILED`로 표시하고, 관리자 검토 큐(SCR-WORK-01, G9)로 보낸다")이 실제로는 지켜지지 않고 있었다. SCR-WORK-01에는 동기화 상태로 거를 필터가 없었고(ADR-0146에서 해소), 로컬 값과 서버 값을 비교하는 UI가 전혀 없었고, 비교 대상인 `actual_qty` 자체가 안 보였다(ADR-0147 이전). 더 근본적으로, 서버가 충돌을 감지한 순간 거부된 로컬 값을 그냥 버리기만 해서 — `work_log.sync_status`만 `'SYNC_FAILED'`로 바뀌고 — PC 쪽이 "로컬 값이 뭐였는지" 알 방법 자체가 없었다. SCR-WORK-M-02의 DiffViewer가 보여주는 "로컬 8kg ↔ 서버 7.5kg" 비교는 모바일 클라이언트가 자기 로컬 캐시와 서버 응답을 직접 대조해서 만든 것이지, 서버가 그 비교 데이터를 갖고 있는 게 아니었다.

### 결정

1. **충돌 데이터 임시 보관**: `work_log.sync_conflict_data JSONB`(DDL 13)를 추가한다. `POST /work-logs/sync`가 값 충돌(필드가 로컬 제출값과 서버 현재값이 다름)을 감지하면 그 필드만 `{필드명:{local, server}}` 형태로 채운다. 단순 4xx 검증 실패(필수값 누락 등)는 비교할 "다른 값"이 없으므로 채우지 않는다. 새 테이블을 만들지 않은 이유(ADR-0046): 해결되면 사라지는 임시 데이터라 집계·시계열 조회 대상이 아니다.
2. **해결 API**: `POST /work-logs/{id}/resolve-conflict`(resolution=`KEEP_LOCAL`\|`KEEP_SERVER`, reason 선택) 신설. `KEEP_LOCAL`이면 `sync_conflict_data`의 로컬 값을 `work_log`에 반영, `KEEP_SERVER`면 현재 값을 그대로 둔다. 어느 쪽이든 `sync_status='SYNCED'`, `sync_conflict_data=NULL`로 비우고, 필드별로 `work_log_history`에 기록한다(기존 테이블 재사용, 신규 테이블 없음 — `changed_field`가 자유 TEXT라 "actual_qty" 같은 값도 그대로 기록 가능).
3. **화면은 기존 컴포넌트만 재사용**: `_TemplatePC_v3`에 이미 있던 `hasDiff`/`diffItems`(CMP-CPX-003, ADR-0130 — SCR-QUAL-02가 이미 쓰고 있었다는 걸 이번에 처음 발견)를 그대로 가져다 SCR-WORK-01에 배선했다. "로컬 값 유지"·"서버 값 유지" 2개 Action은 평범한 `detailActions` 항목으로 추가했다 — `isApprovalLabel`(라벨이 "승인"/"반려"로 끝나야 ApprovalPanel로 분리되는 필터)에 걸리지 않아 일반 Action 버튼 행에 자연스럽게 나타난다. 새 Pattern·새 컴포넌트는 만들지 않았다.

### 결정 이유

- **ADR이 이미 확정한 약속("PC에서 해결")을 실제로 지키게 했다**: 결정을 새로 만든 게 아니라, 2026-10-06에 이미 ADR-0065로 확정된 설계를 이제야 구현 가능하게 만든 것이다.
- **서버가 충돌 데이터를 버리지 않게 해야 비교가 가능하다**: 모바일만 로컬/서버 값을 알고 PC는 모르는 비대칭을 없애지 않으면 "PC에서 해결"이라는 결정 자체가 애초에 성립할 수 없었다.
- **컴포넌트 재사용 원칙**: DiffViewer를 다시 만들지 않고 이미 템플릿에 배선돼 있던(그러나 WORK-01엔 연결 안 돼 있던) 기능을 그대로 가져왔다. 이 세션 전체에서 지켜온 원칙과 일치한다.
- **승인(승인/반려) 워크플로와 혼동하지 않도록 분리**: "로컬 값 유지"/"서버 값 유지"는 데이터 충돌 해결이지 업무 승인이 아니다. ApprovalPanel(별도 카드, "승인 처리" 제목)에 잘못 섞이지 않도록 라벨을 "승인"/"반려"로 끝나지 않게 지었다.

### 영향

- DDL: `work_log.sync_conflict_data`(DDL 13, **2026-11-04 live `farm_db`에 적용 완료**).
- API: `POST /work-logs/sync`의 충돌 처리 동작 명시 갱신, 신규 `POST /work-logs/{id}/resolve-conflict`(v1.22).
- 화면: SCR-WORK-01에 DiffViewer·"로컬 값 유지"·"서버 값 유지" Action 추가(ADR-0146과 함께 반영).
- SCR-WORK-M-02·SCR-WORK-02는 변경 없음 — M-02는 이미 올바르게 동작하고 있었고(모바일 로컬 비교), WORK-02는 `work_log_history`를 그대로 보여주는 범용 화면이라 구조 변경이 필요 없다.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음(ADR-0065 범위 안의 구현 공백 해소)
- [x] 데이터 모델·데이터 사전 — DDL 13, **2026-11-04 live `farm_db`에 적용 완료**
- [x] API·화면 문서 — API 명세 v1.22, 화면설계명세서 Core v1.29(SCR-WORK-01 절에 반영)
- [x] 설정·코드 — Artifact `SCR-WORK-01.dc.html`
- [x] 테스트 — DDL 13을 live `farm_db`에 적용(2026-11-04), `work_log.sync_conflict_data` 컬럼 존재 확인

### 검증 방법

- `render.js`로 SCR-WORK-01 렌더 결과에 DiffViewer 행("실적 작업량 로컬 8kg → 서버 7.5kg")과 두 Action 버튼이 실제로 나타나는지 확인(ApprovalPanel이 아니라 일반 Action 행에 나타나는지도 함께 확인).
- API 명세 v1.22의 `POST /work-logs/sync`·`resolve-conflict` 서술이 DDL 13의 컬럼명과 일치하는지 대조.
- `design_check.py`/`role_check.py` 재실행, ADR 개수 148개·위반 0건 확인.

## ADR-0149. 작업일지 첨부사진 PC 조회 공백 해소 v1.0 (ADR-0146 정정)

- **상태**: Accepted (2026-11-03, 작성 직후 사용자 요청에 따라 즉시 구현·검증 완료 — 인덱스 표와 동기화)
### 문맥

사용자가 물었다: "SCR-WORK-M-01에서 추가한 첨부 사진은 PC 화면 어디에서 리뷰하거나 관리할 수 있는가?" 점검해 보니 **ADR-0146의 결정이 틀렸다**. ADR-0146은 "자재·인력·장비·사진"을 하나의 요약 필드로 묶고 "건수만 보여주고 상세 수정은 각 도메인 화면 책임"이라고 결정했는데, 이 논리는 자재·인력·장비에는 맞지만(SCR-MATERIAL-01·SCR-LABOR-01·SCR-EQUIP-01이라는 전용 화면이 실제로 존재한다) 사진에는 맞지 않는다 — **PC 61개 화면 전체를 확인해도 `work_log_photo`를 조회하는 화면이 어디에도 없다.** API 쪽도 확인하니 `POST /work-logs/{id}/photos`(업로드)와 `POST .../cancel`(취소)만 있고 **목록을 조회하는 `GET`이 애초에 없어서**, PC가 사진이 몇 장 있는지조차 알 방법이 없었다. "다른 화면에서 보라"고 적어 놓은 ADR-0146의 전제 자체가 거짓이었던 셈이다.

### 결정

1. **`GET /work-logs/{id}/photos` 신설**(API 명세 v1.23): `work_log_photo.*`(취소분 제외) 목록 — file_id, description, created_at, created_by. 실제 파일은 응답의 file_id로 기존 `GET /files/{file_id}`(ADR-0084)를 재호출해 받는다. 새 파일 저장 방식을 만들지 않고 기존 경로를 그대로 쓴다.
2. **SCR-WORK-01 필드 분리**: 기존 "자재·인력·장비·사진" 1개 필드를 "자재·인력·장비"(요약만, ADR-0046 논리 그대로 유지)와 "첨부 사진"(신규 GET으로 목록 조회, 읽기전용) 2개로 나눈다. "첨부 사진" 필드는 `CMP-FIL-002`(PhotoCapture Multi, 컴포넌트 카탈로그)를 쓴다 — SCR-STORE-03의 "증빙사진" 필드가 이미 PC 화면에서 같은 컴포넌트를 읽기전용 표시로 재사용하고 있어 그 전례를 그대로 따랐다(새 컴포넌트·새 Pattern 없음).
3. **업로드·취소는 여전히 모바일 전용**: SCR-WORK-M-01에서만 사진을 추가·취소할 수 있다(FR-WORK-10, ADR-0087). 이 ADR은 "PC에서 볼 수 있게" 하는 것이고 "PC에서 올릴 수 있게" 하는 게 아니다 — 업로드 경로를 PC로 확장하는 건 범위 밖.

### 결정 이유

- **"다른 화면에서 본다"는 전제를 실제로 검증해야 했다**: ADR-0146을 쓸 때 자재·인력·장비와 사진을 묶어서 같은 논리를 적용했는데, "전용 화면이 있는가"를 사진에 대해서는 실제로 확인하지 않았다. 이번 사용자 질문이 그 허점을 드러냈다 — 유사한 항목이라도 각자 전제를 따로 검증해야 한다는 교훈.
- **새 컴포넌트를 만들지 않고 기존 전례(SCR-STORE-03)를 재사용**: 이 세션 전체의 컴포넌트 재사용 원칙과 일치. `CMP-FIL-002`가 이미 PC 읽기전용 표시로 쓰인 적이 있다는 걸 확인하고서야 새 컴포넌트를 만들지 않아도 된다고 판단했다.
- **업로드 경로를 넓히지 않음**: 사진은 "현장성"이 핵심 요구사항(ADR-0087 맥락)이라 PC 업로드를 추가하면 이 원칙이 흐려진다. 조회만 넓히고 입력 경로는 그대로 뒤다.

### 영향

- API: 신규 `GET /work-logs/{id}/photos`(v1.23). 기존 업로드·취소 엔드포인트는 변경 없음.
- 화면: SCR-WORK-01의 필드 1개가 2개로 분리(자재·인력·장비 / 첨부 사진). 다른 화면 변경 없음.
- DB: 변경 없음(기존 `work_log_photo` 테이블 그대로, 새 조회 엔드포인트만 추가).

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음(FR-WORK-10 범위 안의 조회 보강)
- [ ] 데이터 모델·데이터 사전 — 해당 없음(DDL 변경 없음)
- [x] API·화면 문서 — API 명세 v1.23, 화면설계명세서 Core v1.29(SCR-WORK-01 필드 분리 반영)
- [x] 설정·코드 — Artifact `SCR-WORK-01.dc.html`
- [ ] 테스트 — 해당 없음(DDL 변경이 없어 드라이런 대상 아님)

### 검증 방법

- `render.js` 전체 61개 화면 재검증: `undefined`/미해결 `{{`/`NaN` 없이 통과.
- API 명세 v1.23의 §5(DOM-05) 본문 표에 `GET /work-logs/{id}/photos` 행이 추가됐는지, `POST /work-logs/{id}/photos` 바로 다음 줄에 자연스럽게 이어지는지 확인.
- `design_check.py`/`role_check.py` 재실행, ADR 개수 149개·위반 0건 확인.

## ADR-0150. PC 사진 등록 확장 + PhotoReviewModal v1.0

- **상태**: Accepted (2026-11-03, 작성 직후 사용자 요청에 따라 즉시 구현·검증 완료 — 인덱스 표와 동기화)
### 문맥

ADR-0149로 SCR-WORK-01에 사진 조회를 추가한 직후, 사용자가 범위를 넓혀 요청했다: "첨부 사진 등록과 관련된 화면은 업무 PK당 최대 3개까지 PC화면에서 추가 가능하도록 개선하고, PC화면에서는 첨부 사진을 팝업 모달화면에서 리뷰할 수 있도록 개선해 달라." 두 가지가 바로 확정하기 어려웠다 — ① 적용 범위(WORK-01 하나인지 플랫폼 전역인지), ② "업무 PK당 최대 3장"이 기존 규칙(ADR-0087: `work_log_photo` 전체 최대 5장)을 대체하는지 추가하는지. 사용자에게 직접 확인한 결과: **범위는 플랫폼 전역의 모든 첨부사진 화면**, **"현재 최대 5장을 유지"** — 즉 전체 상한은 그대로 두고 PC 채널에 새 하위 상한(3장)을 얹는 모델로 확정됐다.

플랫폼 전역을 조사한 결과 다중 사진 테이블은 4개였다: `work_log_photo`(작업일지, FR-WORK-10), `observation_photo`(생육·병해충, ADR-0056), `evidence_photo`(재해·폐기, ADR-0104/0106), 그리고 `growth_stage_photo`(레거시) — 마지막은 API 명세 Extended v1.8 자신이 "대응 FR이 없어 엔드포인트를 만들지 않는다"고 명시한 죽은 테이블이라 제외했다. `harvest_log.weighing_slip_photo_url`(계근표)도 다중 목록이 아니라 단일 URL 컬럼이라 범위 밖이다. 조사 중 추가로 발견한 것: `observation_photo`는 애초에 전체 상한 자체가 없었고(work_log_photo·evidence_photo는 있었음), `POST /disaster-logs/{id}/evidence-photos`는 ADR-0104/0106에서 "신규"로 결정됐지만 API 명세 본문 표에는 끝내 반영되지 않은 채 변경 이력에만 남아 있었으며, `inventory_txn`의 폐기 증빙은 **최초 등록 시에만** 첨부 가능하고 나중에 추가하는 경로가 애초에 없었다. `GET /storage-lots/{id}/transactions`·`GET /disaster-logs/{id}`도 DDL 11이 `evidence_photo_url` 컬럼을 별도 테이블로 분리한 뒤 응답 설명이 갱신되지 않은 채로 남아 있었다.

두 번째 요청("팝업 모달")은 더 민감했다 — ADR-0134가 "60개 화면 전수 확인 결과 Modal 컴포넌트가 실제로 쓰인 적이 없다"고 이미 확정해 둔 원칙에 대한 예외를 만드는 요청이기 때문이다. 다만 카탈로그를 다시 보니 ReasonModal·ConfirmModal(CMP-CTN-002/003) **정의 자체는 이미 있었다** — 그저 한 번도 실제 템플릿에 배선된 적이 없었을 뿐이다.

### 결정

1. **범위**: `work_log_photo`·`observation_photo`·`evidence_photo` 3개 테이블, 화면 5개(SCR-WORK-01·SCR-GROW-01·SCR-PEST-01·SCR-DISASTER-01·SCR-STORE-03). `growth_stage_photo`·계근표 단일사진은 제외.
2. **상한 모델**: 업무 PK당 **전체(모바일+PC 합산) 최대 5장은 그대로 유지**(사용자 확정). 그 안에서 **PC 채널로 올린 사진은 업무 PK당 최대 3장**까지로 새 하위 상한을 둔다. `work_log_photo`·`evidence_photo`.
3. **`observation_photo`에 처음으로 전체 5장 상한 도입**: 기존에 상한이 없었다는 걸 이번에 발견했다. 다른 두 테이블과 통일해 5장으로 정한다(새로운 업무 규칙 발명이 아니라 기존 관례를 적용한 것).
4. **DDL 14**: 3개 테이블에 `upload_channel TEXT CHECK (MOBILE/PC) DEFAULT 'MOBILE'` 추가. 상한 자체는 기존 관례(work_log_photo의 5장도 DB CHECK가 아니라 API 계층 검사)를 따라 DB CHECK로 강제하지 않고 API 계층에서 건수를 조회해 검사한다.
5. **API**: 기존 업로드 엔드포인트(`POST /work-logs/{id}/photos`, `POST /growth-observations/{id}/photos`, `POST /pest-logs/{id}/photos`, `POST /disaster-logs/{id}/evidence-photos`)에 `channel` 파라미터를 추가하고, 없던 경로(`POST /inventory-txns/{id}/evidence-photos`, 기존 `/inventory-txns/{id}/approve`·`reject`와 같은 경로 규칙)를 신설한다. 둘 다 PC 채널 3장/전체 5장 검사를 거친다.
6. **PhotoReviewModal(CMP-CPX-009)**: `_TemplatePC_v3`에 opt-in `photoModal` prop으로 신설(미설정 화면은 무변화 — 템플릿을 공유하는 다른 15개 화면에 영향 없음). 상세 패널에 "N장(PC x/3) [사진 보기]" 요약 행을 두고, 클릭하면 `position:fixed` 오버레이로 3열 그리드 모달이 뜬다. 각 썸네일에 MOBILE/PC 배지. "사진 추가(PC)" 버튼은 PC 채널이 3장이거나 전체가 5장이면 `.btn-disabled`로 막고 이유를 `title`에 남긴다. ADR-0134의 "Modal 0개" 원칙에 대한 의도적 예외이며, 카탈로그에 이미 있던 ReasonModal·ConfirmModal이 아니라 **처음으로 실제 쓰이는** Modal이라는 점을 카탈로그·이 ADR에 명시한다.
7. **부수 정정 3건**: `POST /disaster-logs/{id}/evidence-photos`를 API 명세 Extended 본문 표에 실제로 추가(그동안 변경 이력에만 있었음), `POST /disaster-logs`·`POST /storage-lots/{id}/disposals`의 본문 설명을 각각 ADR-0104/ADR-0106의 1~5장 모델로 정정(1장 모델로 남아 있었음), `GET /storage-lots/{id}/transactions`·`GET /disaster-logs/{id}` 응답에 `evidence_photo.*` 임베드를 명시.

### 결정 이유

- **사용자가 직접 확정한 두 가지를 그대로 반영**: 범위(전역)와 상한 모델(전체 5 유지 + PC 3 추가)은 내가 추측하지 않고 명확히 확인받은 뒤 진행했다 — 이 프로젝트가 과거 겪은 "결정을 추측해서 문서에 써넣었다가 되돌린" 사고를 피하기 위함.
- **observation_photo 상한 신설은 새 규칙이 아니라 기존 통일**: work_log_photo·evidence_photo가 이미 5장이었는데 observation_photo만 빠져 있던 걸 맞춘 것 — 독자적 판단이 아니라 기존 패턴을 따른 것이다.
- **컴포넌트 재사용 원칙 유지**: 새 템플릿을 만들지 않고 `_TemplatePC_v3` 하나에만 opt-in 슬롯을 추가해 5개 화면이 공유한다. 모달 자체도 카탈로그에 있던 정의(CMP-CTN-002/003)를 재사용하지 않고 새로 만든 이유는, 그 두 정의가 ReasonModal(사유 입력 전용)·ConfirmModal(확인창 전용)로 용도가 좁고 "사진 그리드 리뷰"라는 이번 용도와 맞지 않기 때문이다 — 그래서 신규 CMP-CPX-009로 분류하고, 기존 두 정의는 손대지 않았다(계속 "정의만 있고 미사용").
- **DB CHECK가 아니라 API 계층 검사**: 기존 5장 상한이 이미 API 계층 검사였던 관례를 그대로 따랐다 — 같은 종류의 제약을 반은 DB에 반은 API에 두면 나중에 헷갈린다.
- **점검 중 발견한 드리프트를 그 자리에서 고쳤다**: "변경 이력에만 있고 본문 표에 없다"·"DDL이 바뀐 뒤 응답 설명이 안 바뀌었다"는 이 세션에서 반복적으로 발견한 같은 유형의 문제(API 명세 전체에 걸쳐)라, 발견한 김에 고치는 것이 다음에 또 같은 혼란을 만들지 않는 길이다.

### 영향

- DDL: `work_log_photo`·`observation_photo`·`evidence_photo`에 `upload_channel` 신설(DDL 14, **2026-11-04 live `farm_db`에 적용 완료**).
- API: Core v1.24(work_log_photo), Extended v1.9(observation_photo·evidence_photo, 신규 엔드포인트 1개, 드리프트 정정 3건).
- 컴포넌트 카탈로그: CMP-CPX-009 PhotoReviewModal 신설.
- 화면: `_TemplatePC_v3`에 opt-in 슬롯 추가(16개 공유 화면 중 5개만 사용, 나머지 11개 무변화). SCR-WORK-01·SCR-GROW-01·SCR-PEST-01·SCR-DISASTER-01·SCR-STORE-03에 PhotoReviewModal 배선.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음(기존 FR-WORK-10/FR-GROW-01/FR-PEST-01/FR-DISASTER-01/FR-STORE-04 범위 안의 등록 경로 확장)
- [x] 데이터 모델·데이터 사전 — DDL 14, **2026-11-04 live `farm_db`에 적용 완료**
- [x] API·화면 문서 — API 명세 Core v1.24, Extended v1.9. 화면설계명세서는 다음 "현행화" 배치에서 함께 반영(사용자 요청)
- [x] 설정·코드 — Artifact `_TemplatePC_v3.dc.html`(PhotoReviewModal 슬롯), 5개 화면
- [x] 테스트 — DDL 14를 live `farm_db`에 적용(2026-11-04), 3개 테이블의 `upload_channel` 컬럼 존재 확인

### 검증 방법

- `render.js` 전체 61개 화면 재검증(닫힘 상태 기본값 + 임시로 `photoModalOpen: true`로 바꾼 템플릿 복사본으로 열림 상태도 별도 검증) — 5개 대상 화면 전부 `undefined`/미해결 `{{`/`NaN` 없이 통과, 나머지 56개는 모달 마크업이 전혀 렌더되지 않음(opt-in 확인).
- Artifact 발행 후 6개 파일(템플릿 1 + 화면 5) sha256 해시 일치 확인.
- `design_check.py` 재실행, ADR 개수 150개 확인.

## ADR-0151. PC Sidebar 메뉴 트리 접기/펴기 v1.0

- **상태**: Accepted (2026-11-03, 작성 직후 사용자 요청에 따라 즉시 구현·검증 완료 — 인덱스 표와 동기화)
### 문맥

사용자가 요청했다: "PC화면의 왼쪽 메뉴 Layer상에 업무 메뉴를 트리 형태로 구현하고, 접기(Collapse)와 펴기(Expand) 기능을 제공할 수 있도록 검토하고 화면 OPEN시 Default는 메뉴 1레벨로 접힌 상태로 OPEN되도록 개선해 줘." ADR-0143이 통일한 Sidebar GROUPS는 지금까지 "그룹(1레벨)을 펴면 하위메뉴(2레벨)가 항상 같이 보인다"는 구조였고, 접고 펴는 기능 자체가 없었다 — 즉 사실상 2단 고정 목록이었지, 트리가 아니었다.

작업을 시작하면서 `_TemplatePC_v3`(아직 손대지 않은 상태)를 먼저 고치려고 했는데, `_TemplatePC_v2`와 `_TemplateTabbedSplit_v1`을 열어 보니 **이미 같은 기능이 진행 중이었다**: `_TemplatePC_v2`는 거의 동일한 설계(상태 키 이름 `expandedGroups`, 심지어 주석에 "ADR-0151"이라는 같은 번호까지)로 완전히 구현이 끝나 있었고, `_TemplateTabbedSplit_v1`은 마크업(onClick·쉐브론 span·`sc-if`)만 바뀌어 있었는데 그 마크업이 참조하는 JS 쪽(`expandedGroups` state, `navItems`의 `hasChildren`/`expanded`/`toggle` 등)이 전혀 없어서 **모든 그룹이 항상 접힌 채로 펼 방법이 없는, 겉보기엔 안 터지지만 실제로는 고장난 상태**로 남아 있었다(render.js의 undefined 검사로는 안 잡힌다 — `{{n.toggle}}`처럼 undefined인 값은 그냥 빈 문자열로 치환되기 때문). CLAUDE.md의 "Artifact는 다른 writer가 먼저 publish할 수 있다"는 경고가 실제로 들어맞은 사례로 보인다 — 다른 세션이나 이전 턴이 이 작업을 하다가 중간에 멈춘 것으로 보인다. `docs/DECISIONS.md`에는 ADR-0151이 없었으므로(이 ADR이 처음 등록), 결정 기록 없이 코드만 앞서 나가 있던 상태였다.

### 결정

1. **그룹별 독립 토글(아코디언 아님)**: `expandedGroups`를 `{그룹명: true/false}` 형태의 state로 두고, 한 그룹을 펴도 다른 그룹은 그대로 접힌 채 유지된다. 여러 그룹을 동시에 펼 수 있다.
2. **기본값은 전부 접힘(1레벨)**: `expandedGroups`의 초기값은 빈 객체 `{}`다. 어떤 그룹이든 `expandedGroups[key]`가 `undefined`(falsy)이므로 화면을 열면 항상 모든 그룹이 접힌 상태로 시작한다 — 현재 활성 화면이 속한 그룹도 예외 없이 접힌 채로 시작한다(사용자 요청을 문자 그대로 따름 — 활성 그룹만 자동으로 펴 두는 대안도 검토했으나, 요청이 "Default는 메뉴 1레벨로 접힌 상태로 OPEN"이라고 명시해 예외를 만들지 않았다. 필요하면 후속 요청으로 조정 가능).
3. **자식이 없는 그룹("홈")은 토글 UI를 숨긴다**: `hasChildren = g.children.length > 0`로 판별, 쉐브론 아이콘(`sc-if value="{{n.hasChildren}}"`)과 커서(`cursorStyle: hasChildren ? 'pointer' : 'default'`)를 조건부로만 보여준다 — 펼 것이 없는 그룹을 클릭 가능한 것처럼 보이게 하지 않는다.
4. **세 템플릿을 완전히 통일**: `_TemplatePC_v2`가 이미 구현해 둔 패턴(쉐브론 `▸`/`▾`, `cursorStyle`, `toggle` 함수 내부에서 `if (!hasChildren) return;`로 가드)을 기준으로 삼아 `_TemplatePC_v3`를 새로 작성하고 `_TemplateTabbedSplit_v1`의 빠진 JS를 채웠다. 세 템플릿 다 똑같은 모양으로 맞췄다(ADR-0143의 통일 원칙을 그대로 연장).
5. **접근성 속성 추가**: `role="button" tabindex="0" aria-expanded="{{n.expanded}}"`를 그룹 행에 추가 — 기존 v2/TabbedSplit의 (다른 writer가 만든) 버전에는 없던 것으로, 이번에 세 템플릿 모두에 동일하게 보강했다(ADR-0136 접근성 연결 규칙과 같은 방향).

### 결정 이유

- **문자 그대로의 기본값을 지켰다**: "Default는 메뉴 1레벨로 접힌 상태로 OPEN"이라는 요청을 예외(활성 그룹 자동 펼침) 없이 그대로 구현했다 — 추측으로 요구사항을 넓히지 않는다는 이 프로젝트의 원칙과 일치한다. 다만 이 선택이 "지금 보고 있는 화면이 어느 그룹에 속하는지 시각적으로 숨겨진다"는 트레이드오프가 있다는 걸 결정이유에 남겨, 사용자가 다음에 조정을 요청할 수 있게 한다.
- **다른 writer의 작업을 함부로 덮지 않고 검증 후 채택**: `_TemplatePC_v2`의 기존 구현은 신뢰할 수 없는 데이터로 취급해 직접 읽고 검증했다(코드 품질·안전성 확인, `self` 클로저 바인딩 타이밍 등) — 문제가 없고 오히려 내가 처음 쓴 v3 버전보다 더 다듬어진 부분(조건부 쉐브론, `cursorStyle`)이 있어, 그 패턴을 기준으로 채택했다. 맹목적으로 복붙하지 않고 직접 확인한 뒤 가져왔다.
- **TabbedSplit의 "조용한 고장"을 그대로 두지 않았다**: render.js의 `undefined` 검사를 통과한다고 해서 실제로 동작하는 건 아니라는 걸 재확인한 사례다 — 마크업만 있고 JS가 없는 상태는 자동 검사로 못 잡고 직접 코드를 읽어야만 보인다. 이번에도 "자동 통과 = 진짜 통과"로 넘기지 않고 직접 읽어 확인했다.
- **컴포넌트 재사용**: 새 Pattern이나 새 컴포넌트를 만들지 않고 기존 Sidebar 마크업에 상태만 추가했다.

### 영향

- `_TemplatePC_v2.dc.html`: 접근성 속성만 추가(핵심 로직은 이미 있었음).
- `_TemplatePC_v3.dc.html`: 그룹 토글 로직 전체 신설(constructor state, `_baseVals()`의 `navItems` 계산, 마크업).
- `_TemplateTabbedSplit_v1.dc.html`: 마크업은 이미 있었고, 빠져 있던 JS(constructor state, `_baseVals()` 상단의 `self` 캡처, `navItems` 계산)를 채움 — 이전엔 모든 화면(SCR-MASTER-01 등 약 20개)에서 Sidebar 하위메뉴가 항상 안 보이고 펼 방법도 없는 상태였다.
- 업무 데이터·API·DB 변경 없음 — 순수 UI 상태.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음(UI 상태 기능, FR 대상 아님)
- [ ] 데이터 모델·데이터 사전 — 해당 없음
- [ ] API·화면 문서 — 해당 없음(화면 내용 자체는 바뀌지 않음, Sidebar는 모든 화면 공통)
- [x] 설정·코드 — Artifact `_TemplatePC_v2.dc.html`, `_TemplatePC_v3.dc.html`, `_TemplateTabbedSplit_v1.dc.html`
- [ ] 테스트 — 해당 없음(DDL 변경 없음)

### 검증 방법

- `render.js` 전체 61개 화면 재검증(기본 닫힘 상태): `undefined`/미해결 `{{`/`NaN` 없이 전부 통과.
- 각 템플릿을 대표하는 화면 1개씩(v2: SCR-COST-02, v3: SCR-WORK-01, TabbedSplit: SCR-MASTER-01)에서 기본 상태에 하위메뉴 텍스트("필지 관리"·"자재 관리" 등)가 전혀 나타나지 않고 접힘 쉐브론(▸)만 보이는지 직접 문자열 검사로 확인.
- 같은 3개 화면을 `expandedGroups: { '영농관리': true }`로 바꾼 템플릿 임시 복사본으로 재검증 — '영농관리' 그룹의 하위메뉴("필지 관리")만 나타나고 다른 그룹("생산관리"의 "자재 관리")은 여전히 숨겨짐을 확인(아코디언이 아니라 독립 토글임을 입증), 펼침 쉐브론(▾)도 확인.
- Artifact 발행 후 3개 파일 모두 sha256 해시 일치 확인.
- `design_check.py` 재실행, ADR 개수 151개 확인.

## ADR-0152. PC Sidebar 메뉴 트리 기본 펼침 대상 변경 v1.0 (ADR-0151 개정)

### 문맥

ADR-0151을 쓸 때 이미 이 트레이드오프를 결정이유에 적어 뒀다: "활성 그룹만 자동으로 펴 두는 대안도 검토했으나, 요청이 'Default는 메뉴 1레벨로 접힌 상태로 OPEN'이라고 명시해 예외를 만들지 않았다 — 필요하면 후속 요청으로 조정 가능." 사용자가 바로 그 후속 요청을 했다: "와이어프레임의 왼쪽 메뉴는 해당 화면의 2레벨 메뉴가 선택된 상태의 세부 메뉴가 펴지게 보이도록 변경해 줘." 즉 지금 보고 있는 화면이 속한 그룹은 처음부터 펴져 있어야 한다는 것 — ADR-0151이 예상했던 바로 그 조정이다.

### 결정

1. **활성 그룹은 기본 펼침, 나머지는 기본 접힘**: `expanded` 계산을 `expandedGroups.hasOwnProperty(g.key) ? expandedGroups[g.key] : active`로 바꾼다. `expandedGroups`에 그 그룹 키가 아직 없으면(사용자가 한 번도 클릭하지 않았으면) "활성 그룹이면 true, 아니면 false"를 기본값으로 쓴다.
2. **사용자 조작은 항상 기본값을 덮어쓴다**: 그룹을 한 번이라도 클릭하면(펴거나 접거나) `toggle()`이 `expandedGroups`에 그 키를 명시적으로 기록한다. 그 뒤로는 `hasOwnProperty`가 참이 되어 활성 그룹 여부와 무관하게 사용자가 마지막으로 선택한 상태를 그대로 쓴다 — 활성 그룹을 사용자가 직접 접어도 유지되고, 비활성 그룹을 펴도 유지된다.
3. **세 템플릿 동일 적용**: `_TemplatePC_v2`·`_TemplatePC_v3`·`_TemplateTabbedSplit_v1`에 같은 한 줄 변경(계산식만 교체, 마크업·상태 구조는 ADR-0151 그대로)을 적용했다.

### 결정 이유

- **ADR-0151이 이미 예견한 조정**: 새로운 요구사항이 아니라, ADR-0151 작성 시점에 "필요하면 후속 요청으로 조정 가능"이라고 명시해 둔 바로 그 지점이다 — 결정 기록이 실제로 다음 대화의 변경을 더 쉽게 만든 사례.
- **`hasOwnProperty`로 "기본값"과 "사용자가 명시적으로 선택한 값"을 구분**: 단순히 `expandedGroups[activeGroup] = true`를 초기 state에 미리 넣어두는 방식도 가능했지만, 그러면 활성 그룹을 계산하려면 GROUPS 배열 전체를 constructor에서 다시 평가해야 해 로직이 중복된다. 대신 "기록이 없으면 활성 여부로 기본값을 매번 계산"하는 방식을 택해 constructor를 그대로 두고 `_baseVals()`의 기존 로직 한 줄만 바꿨다 — 더 적은 변경으로 같은 효과.
- **사용자 조작이 항상 우선한다는 원칙 유지**: "기본값"이라는 개념이 사용자의 명시적 선택을 절대 덮어쓰지 않도록 설계했다 — 활성 그룹이어도 사용자가 접었으면 접힌 채로 둔다.

### 영향

- `_TemplatePC_v2.dc.html`·`_TemplatePC_v3.dc.html`·`_TemplateTabbedSplit_v1.dc.html`: `expanded` 계산식 한 줄만 변경. 마크업·state 구조·다른 로직은 ADR-0151 그대로.
- 업무 데이터·API·DB 변경 없음.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음
- [ ] 데이터 모델·데이터 사전 — 해당 없음
- [ ] API·화면 문서 — 해당 없음
- [x] 설정·코드 — Artifact 3개 템플릿
- [ ] 테스트 — 해당 없음

### 검증 방법

- `render.js` 전체 61개 화면 재검증: `undefined`/미해결 `{{`/`NaN` 없이 전부 통과.
- 세 템플릿 대표 화면(v3: SCR-WORK-01, v2: SCR-COST-02, TabbedSplit: SCR-MASTER-01) 각각에서 활성 그룹의 하위메뉴(예: SCR-WORK-01의 "영농관리" 그룹 → "필지 관리")가 기본 상태에서 보이고, 비활성 그룹의 하위메뉴(예: "생산관리" 그룹 → "자재 관리")는 여전히 숨겨짐을 확인.
- `expandedGroups: { activeGroup: false, otherGroup: true }`로 사용자 조작을 흉내낸 템플릿 임시 복사본으로, 활성 그룹을 명시적으로 접으면 실제로 접히고 비활성 그룹을 명시적으로 펴면 실제로 펴지는지 확인(기본값이 사용자 선택을 덮어쓰지 않음을 입증).
- Artifact 발행 후 3개 파일 모두 sha256 해시 일치 확인.
- `design_check.py` 재실행, ADR 개수 152개 확인.

## ADR-0153. 차별화 로드맵 스키마 훅 — work_log 입력방식·원문·추출신뢰도, field_alias

- **상태**: Accepted
- **결정일**: 2026-11-03
- **결정자**: 프로젝트 의사결정권자("스키마 훅만 지금 반영하고, 구현은 MVP 완성 후 진행하는 것으로 확정함")
- **관련 소스**:
  - `database/ddl/015_draft_adr0153_diff_hooks.sql`(신규, **2026-11-04 live `farm_db`에 적용 완료** — DDL 9~14도 이 세션에서 함께 적용됐다)
  - `docs/BUSINESS_MODEL_DECISIONS.md`(BMD-0020)
- **대체 ADR**: 없음

### 문맥

BMD-0020이 차별화 제안①(말 한마디 원가장부)의 기능 구현은 MVP 완성 후로 미루되, 데이터 구조 자리는 지금(DDL이 아직 draft·미적용 단계일 때) 선점해 두기로 했다. 지금 넣으면 비어 있는 컬럼 몇 개 비용뿐이지만, 실 데이터가 쌓인 뒤 추가하면 마이그레이션·백필 비용이 발생한다.

제안②(필지별 살아있는 손익분기)는 기존 비용·수확·손익분석 스키마만으로 계산 가능해 신규 스키마가 필요 없다. 제안③(로트 원가 기반 판매판단)은 기존 `storage_lot`/`inventory_txn`(ADR-0003/0014)을 그대로 쓴다. 제안④(근거등급 지식베이스)는 BMD-0014가 이미 정한 AI `confidence_level`/`review_status` 체계로 커버되어 신규 스키마가 필요 없다. 따라서 이 ADR의 스키마 범위는 제안①에 한정한다.

보정 이력은 새 테이블이 필요 없다 — 기존 `work_log_history`(`changed_field`/`before_value`/`after_value`/`change_reason`)가 "AI 추출값 → 사용자 확정값" 보정을 이미 표현할 수 있다.

### 고려한 선택지

1. 지금은 아무것도 넣지 않고, 기능 착수 시점에 전체 스키마를 한 번에 설계한다.
2. 컬럼·테이블 자리만 지금 선점한다.
3. 지금 전체 기능(음성 인식 파이프라인 포함)까지 설계한다.

### 결정

1. `work_log`에 3개 컬럼 추가: `input_method`(TEXT, `'FORM'`\|`'TEXT'`\|`'VOICE'`, 기본값 `'FORM'` — 기존 입력과 동일하게 동작), `raw_input_text`(TEXT, nullable — 구조화 전 원문), `extraction_confidence`(NUMERIC, nullable, 0~1 — AI 추출 신뢰도).
2. 신규 테이블 `field_alias`: 필지별 복수 별칭("윗논"·"큰배미" 등) 등록. `field_id` FK, `alias_text`, `UNIQUE(field_id, alias_text)`. ADR-0057 패턴대로 `cancelled_at`/`cancelled_by`/`cancel_reason` 포함(물리삭제 없음).
3. `work_log_history`는 변경하지 않는다 — AI 추출 보정 기록은 기존 구조를 그대로 재사용한다(컨벤션만 결정: `change_reason`에 보정 사유를 적는다).
4. 이 컬럼·테이블은 지금 어떤 화면·API에서도 쓰이지 않는다(opt-in, 기본값으로 기존 동작과 100% 동일). 제안①의 실제 기능(음성 녹음, STT, LLM 추출, 확인카드 화면)은 BMD-0020이 정한 시점(MVP-Core 완성 후)에 별도 ADR로 설계한다.

### 결정 이유

- 지금 DDL이 아직 draft 상태(DDL 9~14 전부 미적용)라 컬럼 추가 비용이 0에 가깝다. MVP가 실제로 적용되고 데이터가 쌓인 뒤에 추가하면 마이그레이션·백필 비용이 발생한다.
- nullable/기본값 설계라 기존 Core·Extended 어떤 화면·API 동작도 바꾸지 않는다 — MVP 설계 마무리에 지연을 주지 않는다.
- `work_log_history` 재사용은 "기존 구조로 표현 가능하면 새 테이블을 만들지 않는다"는 이 프로젝트의 원칙(ADR-0046과 같은 결)과 일치한다.

### 영향

- DDL: `database/ddl/015_draft_adr0153_diff_hooks.sql`, **2026-11-04 live `farm_db`에 적용 완료**(사용자가 DB 접속정보를 직접 제공해 DDL 9~15를 순서대로 전부 적용 — 적용 당시 모든 영향 테이블이 0행이라 각 파일의 가드 검사가 전부 무사히 통과했다).
- 적용 전 점검에서 버그 하나를 발견·수정했다: `field_alias.created_by`/`updated_by`/`cancelled_by`가 `app_user(user_id)`를 참조하고 있었는데, DDL 10 적용 후 `app_user.user_id`는 로그인 식별자(TEXT)로 바뀌어 타입이 안 맞았다. `app_user(app_user_id)`(UUID)로 정정한 뒤 적용했다.
- API·화면: 변경 없음.
- 기존 데이터: 영향 없음(신규 컬럼 전부 nullable 또는 기존 동작과 동일한 기본값).

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음(기능 FR 아님, BMD-0020에 따라 구현 시점에 등록)
- [x] 데이터 모델·데이터 사전 — DDL 15, **2026-11-04 live `farm_db`에 적용 완료**
- [ ] API·화면 문서 — 해당 없음(미사용 컬럼)
- [ ] 설정·코드 — 해당 없음(스키마만)
- [x] 테스트 — DDL 15를 live `farm_db`에 적용(2026-11-04), `work_log`의 3개 신규 컬럼과 `field_alias` 테이블·FK 존재 확인(FK가 `app_user(app_user_id)`를 정확히 가리키는지 `pg_constraint`로 재확인)

### 검증 방법

- DDL 15를 live `farm_db`에 적용(2026-11-04, throwaway 스키마가 아니라 직접 적용 — 모든 영향 테이블이 0행이라 안전하다고 판단).
- `work_log` 기존 행에 새 컬럼이 전부 기본값/NULL로 채워져 기존 조회·집계 쿼리 결과가 바뀌지 않는지 확인했다(적용 당시 `work_log` 0행이라 자명).
- `field_alias`의 FK 3개(`created_by`/`updated_by`/`cancelled_by`)가 모두 `app_user(app_user_id)`를 가리키는지 `pg_get_constraintdef`로 확인했다.

## ADR-0154. 동의 모델 확장 스키마 훅 — consent_log 약관 버전·데이터 범주·적용 범위

- **상태**: Accepted
- **결정일**: 2026-11-12 (초안) · 2026-11-14 승인(Accepted)
- **결정자**: 프로젝트 의사결정권자(2026-11-12 안 B 승인, 2026-11-14 BMD-0021과 함께 Accepted 전환·DDL 16 운영 적용 승인)
- **관련 소스**:
  - `database/ddl/016_draft_adr0154_consent_hooks.sql`(**2026-11-14 live `farm_db`에 적용 완료**(farm_db_admin, 적용 전 public 스키마 백업, 시드 대상 테이블 0행 확인))
  - `docs/BUSINESS_MODEL_DECISIONS.md`(BMD-0021)
  - `docs/DECISIONS.md`(ADR-0074, ADR-0153)
- **대체 ADR**: 없음. ADR-0074의 결정 1~7은 유지한다(화면 배치 포함).

### 문맥

BMD-0021이 피지컬 AI 영농을 대비해 동의 모델을 확장 가능하게 두기로 했다. 현재 `consent_log`는 `consent_type`(TEXT, CHECK 없음), `granted_at`, `revoked_at`, `granted_by`만 갖는다. 약관 버전, 데이터 범주, 적용 범위(농가/필지/장치)를 담을 자리가 없다. ADR-0074도 "약관 버전 열은 확정 시 별도 DDL로 제안한다"고 남겼다.

### 고려한 선택지

1. 지금은 아무것도 넣지 않는다.
2. `consent_log`에 nullable 훅 컬럼만 추가한다. (**채택안**)
3. 새 테이블(`consent_scope` 등)을 만들어 동의와 범위를 분리한다.

### 결정

1. `consent_log`에 4개 컬럼을 추가한다. 전부 기존 동작을 바꾸지 않는다.
   - `terms_version`(TEXT, nullable): 동의한 문구의 버전. MVP에서는 NULL 허용.
   - `data_category`(TEXT, nullable, CHECK): `WORK_COST`, `FIELD_GEO`, `GROWTH_PHOTO`, `SENSOR_RAW`, `VOICE_RAW`, `SALES_PROFIT` 중 하나. NULL은 "범주 구분 없음(전체)"이며 기존 행이 이에 해당한다.
   - `scope_type`(TEXT, NOT NULL, 기본 `'FARM'`, CHECK `FARM`/`FIELD`/`DEVICE`): 동의가 적용되는 단위. 기존 행은 `FARM`.
   - `scope_ref_id`(UUID, nullable): `scope_type`이 `FIELD`/`DEVICE`일 때 대상 ID. FK는 걸지 않는다(필지·장치 테이블 어느 쪽도 지금 고정하지 않기 위해, 참조 무결성은 구현 시점에 결정). `scope_type='FARM'`이면 NULL이어야 한다(CHECK).
2. `consent_type`에는 CHECK를 추가하지 않는다. 새 목적(`EXTERNAL_SHARING` 등)은 ADR 승인 후 값만 추가한다.
3. 철회·부여는 기존대로 행 추가 방식이다(ADR-0074 결정 2·3). 적용 범위가 다른 동의는 별도 행이다.
4. 이 컬럼은 지금 어떤 화면·API에서도 쓰이지 않는다. SCR-ACCOUNT-01 섹션과 API §14.1은 바뀌지 않으며, 기본값으로 저장되는 행은 기존과 동일하게 동작한다.
5. 자율 작업 허가(BMD-0021 결정 2)는 이 ADR의 범위가 아니다. 구현 시점에 별도 ADR로 정한다.

### 결정 이유

- 컬럼 4개는 nullable/기본값이라 비용이 거의 없고, 데이터 적재 후 추가하면 백필·소급 동의 문제가 생긴다.
- 새 테이블(선택지 3)은 현재 필요 없다. 동의 이력은 "시점 + 단위 + 문구 버전"을 가진 행 하나로 표현된다.
- FK 미설정은 의도적이다: 센서·장치 테이블은 아직 미사용 훅이라 지금 참조를 고정하면 이후 설계를 막는다.

### 영향

- DDL: `016_draft_adr0154_consent_hooks.sql` — **2026-11-14 live `farm_db`에 적용 완료**(farm_db_admin, 적용 전 public 스키마 백업, 시드 대상 테이블 0행 확인). 적용 대상 `consent_log`는 0행이었고 4개 컬럼이 추가된 것을 확인했다.
- API·화면: 변경 없음. 기존 데이터: 영향 없음.
- 위험: 훅이 방치될 수 있다 → BMD-0021 재검토 조건에서 점검한다.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 해당 없음
- [x] 데이터 모델·데이터 사전 — DDL 16(2026-11-14 live 적용 완료)
- [ ] API·화면 문서 — 해당 없음
- [ ] 설정·코드 — 해당 없음
- [ ] 테스트 — 적용 시 throwaway 스키마에서 기존 행 기본값·CHECK 확인

### 검증 방법

- 적용 전 throwaway 스키마에서 `001`~`015` 순서 빌드 후 `016`을 적용하고 `consent_log`의 기존 insert 경로가 그대로 되는지, CHECK(`FARM`이면 `scope_ref_id` NULL)가 동작하는지 확인한다.

## ADR-0155. 테스트 우선 원칙과 구현 완료 정의 — 정의된 케이스를 전부 통과해야 구현 완료

- **상태**: Accepted
- **결정일**: 2026-11-14
- **결정자**: 프로젝트 의사결정권자(2026-11-14 지시: "프런트엔드·백엔드, 모든 기능에 대해 테스트 전략과 케이스 정의를 만들고, 이를 통과한 경우만 구현이 완료된 것으로 간주하며, 구현 착수 전에 테스트 전략을 먼저 세우도록 한다")
- **관련 소스**:
  - `docs/design/영농경영플랫폼_테스트전략_v1.0.md`(신규)
  - `docs/traceability/test_cases.csv`(신규, 케이스 정의 원본), `docs/design/영농경영플랫폼_테스트케이스정의서_v1.0.md`(CSV의 열람용 뷰)
  - `docs/traceability/CONVENTION.md`, `scripts/trace_check.py`, `scripts/gen_test_cases.py`
- **관련 ADR**: ADR-0058(API 공통 규칙), ADR-0019/0057(물리 삭제 금지·취소), ADR-0148(오프라인 동기화), ADR-0153/0154(스키마 훅)
- **대체 ADR**: 없음. `CONVENTION.md` §4의 Overall 판정 규칙을 이 ADR이 구체화한다.

### 문맥

매트릭스의 Test_IDs는 FR당 1~2개의 임시 번호(`[PROPOSED]`)뿐이었고, 화면 명세 97개 항목이 "테스트 ID: TBD"였다. 케이스 정의가 없으면 "구현 완료"의 기준이 사람마다 달라지고, 구현 후에 기준을 맞추게 된다. 이 프로젝트는 이미 한 번 "결정 없이 문서에 규칙을 쓴" 문제를 겪었으므로 완료 기준도 구현 전에 못박는다.

### 고려한 선택지

1. 구현하면서 테스트를 작성한다(관행).
2. 커버리지 수치(예: 80%)를 완료 기준으로 한다.
3. FR별로 케이스를 먼저 정의하고, 정의된 케이스의 통과를 완료 기준으로 한다. (**채택안**)

### 결정

1. **테스트 전략과 케이스 정의가 구현 착수의 선행 조건이다.** 테스트전략 v1.0과 테스트케이스정의서 v1.0이 사용자 승인을 받기 전에는 Gate 4(구현)를 시작하지 않는다.
2. **구현 완료 정의(Definition of Done)**: FR 한 건이 "완료"인 것은 다음이 모두 참일 때뿐이다. 예외 없음.
   - `test_cases.csv`에 정의된 그 FR의 케이스(UT·IT·E2E)가 **전부** 최신 JUnit 리포트에서 통과.
   - 해당 케이스의 코드에 `@trace FR-xxx`와 테스트 이름에 TC-ID가 있음(CONVENTION).
   - Evidence(커밋/PR)가 있음.
   - 케이스를 지우거나 건너뛰어(skip) 통과로 만들 수 없다. 케이스를 바꾸거나 빼려면 `test_cases.csv`를 PR 리뷰로 고치고 사유를 남긴다.
3. **케이스 정의의 원본은 `docs/traceability/test_cases.csv`다.** 매트릭스의 Test_IDs는 이 파일에서 파생한다. 정의된 케이스가 없는 MVP FR은 Core 결함이다(`trace_check.py`가 보고).
4. **테스트 수준**: 단위(UT, 계산 규칙), 통합(IT, 실제 PostgreSQL+PostGIS 위의 API), 화면(E2E, 브라우저), 스키마(DB), 비기능(NFR, 릴리스 게이트). DB는 모의 객체로 대체하지 않는다.
5. **NFR 케이스는 릴리스 게이트다.** 개별 FR 완료 조건에는 넣지 않지만, 배포(Gate 6) 전에 전부 통과해야 한다.
6. Out of MVP FR은 구현 범위가 아니므로 케이스를 지금 정의하지 않는다. 범위에 들어오는 시점에 FR과 함께 정의한다.

### 결정 이유

- 완료 기준을 구현 전에 정해 두면 "다 됐다"를 주관으로 판단하지 않는다.
- 커버리지 수치는 무엇을 검증했는지 알려 주지 않는다. 케이스를 FR에 묶으면 FR 단위로 완료를 증명할 수 있다.
- 이 프로젝트의 핵심 위험(마감 잠금, 판매·정산 분리 승인, 멱등성, 취소 규칙, 오프라인 동기화)은 모두 "규칙이 서버에서 실제로 막는가"를 확인해야 하는 것들이다. 개별 케이스로 정의하지 않으면 누락되기 쉽다.

### 영향

- 구현 일정이 앞쪽에 테스트 설계 비용만큼 늘지만, 재작업을 줄인다.
- 시드 케이스는 명세에서 자동 생성한 골격이다. 값 단위의 기대결과는 구현 시작 전 승인 검토와 구현 중 PR 리뷰로 구체화한다.
- 위험: 케이스를 약하게 써서 통과를 쉽게 만들 수 있다 → PR 리뷰에서 케이스 변경 이력을 본다.

### 관련 소스 갱신

- [x] 요구사항 또는 PRD — 해당 없음(FR 변경 없음)
- [ ] 데이터 모델·데이터 사전 — 해당 없음
- [x] API·화면 문서 — 해당 없음(화면 명세의 "테스트 ID: TBD"는 케이스 정의서의 ID로 대체한다. 화면 명세 개정 시 반영)
- [x] 설정·코드 — `trace_check.py`, `CONVENTION.md`
- [x] 테스트 — 테스트전략·케이스정의서

### 검증 방법

- `python scripts/trace_check.py`가 케이스 정의가 없는 MVP FR, 정의되지 않은 TC-ID를 쓰는 테스트, 케이스 일부만 통과한 FR을 결함 또는 미완료로 보고하는지 확인한다.

## ADR-0156. FR 문장 대비 설계 공백 보강 — 필지 속성·재배구획·소유자 변경·OTP 발송 사업자·손익 항목·재해 증상·기준정보 시드

- **상태**: Accepted
- **결정일**: 2026-11-14
- **결정자**: 프로젝트 의사결정권자(2026-11-14 지시: 테스트 케이스 구체화 중 확인된 설계 공백을 "1안(DDL·API 보강)"으로 진행하고 설계 성과물에 모두 반영·현행화한다)
- **관련 소스**:
  - `database/ddl/017_draft_adr0156_gap_fill.sql`(live 적용 완료 2026-11-14, 스키마), `database/ddl/018_seed_adr0156_master_data.sql`(live 적용 완료 2026-11-14, 기준정보·권한 시드)
  - `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.26.md`, `영농경영플랫폼_API명세_MVP-Extended_v1.10.md`
  - `docs/design/영농경영플랫폼_화면설계명세서_MVP-Core_v1.33.docx`, `영농경영플랫폼_화면설계명세서_MVP-Extended_v1.15.docx`
  - `docs/design/영농경영플랫폼_Permission매핑표_v1.12.docx`, `영농경영플랫폼_역할권한매트릭스_v1.11.docx`
  - Artifact `project/SCR-FIELD-01`, `SCR-CYCLE-01`, `SCR-PROFIT-01`, `SCR-ACCOUNT-05`, `SCR-DISASTER-01`, `SCR-DISASTER-M-01`, `SCR-MASTER-05`(신규)
- **관련 ADR**: ADR-0006·0050(작형 식별), ADR-0012·0037(비용·보조금), ADR-0019·0057(취소 패턴), ADR-0029·0033·0036·0038·0039·0048(코드), ADR-0041(Data Scope), ADR-0074, ADR-0081·0093(OTP), ADR-0094(대표자·소유자), ADR-0100(판매채널), ADR-0144(메뉴), ADR-0155(테스트 우선)
- **대체 ADR**: 없음. ADR-0048의 병해충 상세코드 표기 `ETC` 2개는 이 ADR에서 코드 문자열만 구분해 바로잡는다(결정 8).

### 문맥

테스트 케이스를 FR 문장 단위로 구체화하는 과정에서, FR이 요구하는 데이터 항목이 DDL·API에 없는 공백이 확인되었다. 그동안의 교차 검증은 문서 간 정합성(API↔DDL↔화면 연결)만 점검했고, "FR 문장의 데이터 항목이 스키마에 있는가"는 점검하지 않았기 때문이다. 이후 전수 대조에서 아래 공백이 추가로 확인되었다. FR·ADR이 이미 요구하던 것을 설계에 채우는 것이며 새 기능 요구는 아니다.

### 결정

**1. 배수상태(FR-FIELD-01)**: `field.drainage_type`(TEXT, nullable, `GOOD`/`FAIR`/`POOR` = 양호/보통/불량)를 추가한다. `POST·PATCH /fields`에 `drainage_type`을 추가한다. 기존 행은 NULL(미입력). 같은 필지 화면(SCR-FIELD-01) 필드표에만 있고 `field`·API에는 없던 `address`(주소)·`lot_number`(지번)도 `field.address`, `field.lot_number`(TEXT, nullable)로 추가하고 `POST·PATCH /fields`에 반영한다.

**2. 재배구획(FR-FIELD-02, FR-CYCLE-04·05)**: 신규 테이블 `field_plot`(`plot_id`, `field_id`, `plot_code`(필지 안에서 유일), `plot_name`, `area_m2`(> 0), 취소 컬럼 3종 + 생성자·생성일)을 둔다. `crop_cycle.field_plot_id`(nullable FK)를 추가하며 기존 `crop_cycle.plot_code`는 구획 코드를 서버가 채우는 읽기용 사본으로 유지한다. 규칙: 한 필지의 구획 면적 합은 필지 면적 이하(초과 422). 구획이 지정된 작형은 같은 구획 안에서 기간·면적 중복을 검증한다(FR-CYCLE-05). `crop_cycle_id` 구성(ADR-0050: 필지코드 기준)은 바꾸지 않는다. 구획 등록·수정·취소 API(`/fields/{id}/plots`, `/plots/{id}`, `/plots/{id}/cancel`)를 추가하고 권한은 `FIELD_CREATE`·`FIELD_UPDATE`를 재사용한다(새 권한 코드 없음).

**3. 필지 소유자 변경(FR-FIELD-03, 등록부 C-C·C-D)**: `PATCH /fields/{id}`가 `owner_id`와 `reason`을 받는다. 소유자 변경은 `FARM_OWNER`와 `SYS_ADMIN`만 할 수 있고(`FIELD_UPDATE` 보유만으로는 불가), 새 소유자는 같은 영농경영계정의 활성 구성원이어야 한다(아니면 422). 변경은 `audit_log`에 전후 값과 사유를 남기고, 과거 작형·비용 이력은 영향받지 않는다(작형은 `field_id`로만 필지를 참조). 임대 필지의 의미(소유형태 `LEASED`)는 `ownership_type`이 표현하며 소유자 변경과 별개다. **[확정 2026-11-14 사용자 승인]** 변경 권한을 FARM_OWNER·SYS_ADMIN으로 한정한다(등록부 C-C·C-D 미확정 항목을 이 결정으로 해소).

**4. OTP 발송 사업자·위탁 고지 관리(FR-AUTH-27)**: 신규 테이블 `otp_provider_config`(사업자명, 위탁 업무, 위탁 고지 문구, 고지 버전, 적용 시작·종료일, 활성 여부; 활성 행은 1개만)를 둔다. 변경은 새 적용시작일 행 등록 + 직전 행 종료일 자동 설정(ADR-0054 패턴 C, 물리 삭제 없음). API: `GET·POST /admin/otp-providers`, `PATCH /admin/otp-providers/{id}`, 그리고 비로그인용 `GET /auth/otp-provider-notice`(가입 화면에 현재 위탁 고지 표시). 신규 Permission 코드 `OTP_PROVIDER_MANAGE`를 `SYS_ADMIN`에만 부여한다(Permission매핑표 v1.12, 역할권한매트릭스 v1.11). 화면은 신규 `SCR-MASTER-05`(OTP 발송 사업자 관리, PC, SYS_ADMIN)이며 Sidebar '기준정보관리' 그룹에 추가한다(하위메뉴 25→26개). SCR-ACCOUNT-05(가입)는 `GET /auth/otp-provider-notice`로 위탁 고지를 표시한다. 화면 수는 58→59개다.

**5. 손익 수익률(FR-PROFIT-01)**: `profit_rate_pct = 순이익 ÷ 총매출 × 100`(소수 첫째 자리 반올림, 총매출 0이면 null + 사유 `NO_SALES`)으로 정의한다. `profit_summary.profit_rate_pct`(nullable)에 저장하고 API 응답·SCR-PROFIT-01 KPI에 노출한다. **[확정 2026-11-14 사용자 승인]** 분모는 총매출이다(PRD·ADR에 정의가 없던 항목을 이 결정으로 확정).

**6. 보조금 유형별 손익 반영(FR-COST-04, ADR-0037)**: 손익 계산식을 명확히 한다. `total_cost_amount` = 비용 합계 − 운영비 보전형(`OPERATING_OFFSET`) 보조금, `other_income_amount` = 소득 보전형(`INCOME_OFFSET`) 보조금(기타수익), `순이익 = 총매출 + 기타수익 − 총비용`. 자산성 투자 지원(`ASSET_INVESTMENT`)은 손익에서 제외하고 `asset_investment_amount`로 별도 표시한다. `profit_summary`에 `operating_offset_amount`, `other_income_amount`, `asset_investment_amount`(NUMERIC NOT NULL DEFAULT 0)를 추가하고 `GET /crop-cycles/{id}/profit-summary`가 `subsidy_breakdown`(세 값)을 응답한다. 현금/경영원가 기준 모두 같은 규칙을 쓴다.

**7. 재해 원인과 피해증상(ADR-0038)**: `disaster_log.symptom_detail_id`(nullable FK → `code_detail`, 권장 소속 `GROWTH_DAMAGE`)를 추가한다. 기존 `disaster_detail_id`는 원인(기상재해 상세)을 가리킨다. `POST·PATCH /disaster-logs`에 `symptom_detail_id`를 추가한다("태풍으로 도복" = 원인 TYPHOON + 증상 LODGING). 기존 행은 NULL.

**8. 기준정보·권한 시드**: 시드가 DDL에 없어(코드 목록이 ADR 본문에만 있었음) 구현·테스트를 시작할 수 없었다. `018` 시드로 다음을 넣는다. 구조 규칙: 분류 체계(group)마다 `code_category` 1행(`category_group` = `category_code`)을 두고, 값은 `code_detail`에 둔다. 2단계 그룹은 대분류 값 행(`parent_detail_id` NULL) 아래에 상세 행을 `parent_detail_id`로 연결한다(DDL 주석과 같음).
- `CROP_CATEGORY` 3, `COST_CATEGORY` 6 + 상세 14, `UNIT_TYPE` 7, `WORK_AREA` 15, `GROWTH_STAGE` 10, `CULTIVATION_TYPE` 4, `MATERIAL_TYPE` 4, `SALES_CHANNEL` 5, `EQUIPMENT_TYPE` 2 + 7, `PEST_TYPE` 2 + 9, `DISASTER_TYPE` 2 + 5, `QUALITY_GRADE_SYSTEM` 2 + 4.
- `crop_master` 5행(RICE, ONION, GARLIC, SWEETPOTATO, PEPPER), 표준 작업코드 `work_code` 28행(벼 Wiki 상세판 §5.2). 생육단계(`growth_stage_detail_id`)는 같은 문서 §4.2 표대로 24건을 연결하고, '수확후'·'정산기'에 속한 4건(RICE-STORE-001, RICE-QUAL-001, RICE-SALE-001, RICE-PROFIT-001)은 생육단계 10종에 해당 단계가 없어(정산기는 ADR이 제외) NULL로 둔다.
- `permission` 71행(70 + `OTP_PROVIDER_MANAGE`), `role_permission`(역할권한매트릭스 v1.11), `role_data_scope`(ADR-0041: FO·FM=ALL_FARM, FW=ASSIGNED_FIELDS, SM=SALES_DATA, AM=FINANCIAL_DATA, CO=READ_ONLY).
- 코드 상세는 `review_status`: 확정 목록(비용 상세 14종 포함)은 `APPROVED`, 현장 검증 전 잠정값(재배방식 4종, 품질등급 4종)만 `DRAFT`.
- **ADR-0048 정정**: 병해충 상세코드 `ETC`가 병해(DISEASE)·해충(PEST)에 2개라 `UNIQUE(category_id, detail_code)`와 충돌한다. 코드 문자열을 `ETC_DISEASE`, `ETC_PEST`로 구분한다(명칭 "기타 병해"·"기타 해충"은 그대로).
- **비용 상세 14개의 대분류 매핑**: ADR-0033은 대분류 6종과 상세 14종을 "정확히 하나의 대분류에 매핑"하라고만 했고 매핑표가 없었다. 이름 기준으로 `MATERIAL`(SEED, SEEDLING, FERTILIZER, PESTICIDE), `LABOR`(LABOR), `EQUIPMENT`(EQUIPMENT), `POST_HARVEST`(HARVEST, DRYING, STORAGE, QUALITY_TEST, PACKING), `LOGISTICS`(TRANSPORT), `ETC`(WATER, OTHER)로 둔다. **[확정 2026-11-14 사용자 승인]** WATER_COST(관수비)는 `ETC`, HARVEST_COST(수확비)는 `POST_HARVEST` 소속으로 확정하고 `review_status='APPROVED'`로 시드한다.
- `role_data_scope`의 `SYS_ADMIN`은 ADR-0041이 정하지 않았다. 전역 관리 역할이므로 `ALL_FARM`으로 시드한다(이 ADR이 ADR-0041을 보완). **[확정 2026-11-14 사용자 승인]** ALL_FARM으로 확정한다.
- 단위(`UNIT_TYPE`) 하위의 구체 단위 값(kg, 포대, ㎡ 등)과 병해충·장비의 확장 값은 시드하지 않는다(ADR에 목록이 없음). 관리 화면(SCR-MASTER-01)으로 등록한다.

**9. 화면 필드표 ↔ API 필드 명칭 정정**: 화면 필드표의 API 필드명이 API 명세·DDL과 다른 5건을 화면 쪽에서 바로잡는다 — SCR-PLAN-02 `reassign_reason`→`reason`, SCR-HARV-01 `moisture_pct`→`moisture_percent`, SCR-ACCOUNT-01·02 `new_representative_user_id`→`representative_user_id`(`PATCH /farm-businesses/{id}`), SCR-ACCOUNT-05 `otp_code`→`code`. 반대로 API 명세에 필드명이 없던 `POST /auth/signup`의 동의 항목은 `terms_agreed`·`privacy_agreed`·`marketing_agreed?`로, `PATCH /farm-businesses/{id}`의 본문은 `business_name?, business_type?, location?, labor_hours_per_day?, representative_user_id?, reason`으로 명세에 명시한다.

### 결정 이유

- FR 문장이 요구하는 항목을 스키마가 담지 못하면 구현자가 임의로 보강하게 된다. 구현 전에 한 번에 채우는 것이 재작업이 가장 적다.
- 재배구획은 별도 엔티티로 두는 것이 FR-CYCLE-05(구획 단위 중복 검증)와 ADR-0050이 예고한 "필지·재배구획 관계 정의"를 충족하는 가장 작은 방법이다.
- 손익 항목은 ADR-0037 자체가 "유형별로 반영되는지 확인한다"를 검증 방법으로 정했는데 결과를 담을 필드가 없어 검증할 수 없었다.

### 영향

- DDL 17(스키마)·18(시드): 임시 DB의 001~018 순서 빌드 검증 후 **2026-11-14 live `farm_db`에 적용 완료**(farm_db_admin, 적용 전 public 스키마 백업, 시드 대상 테이블 0행 확인). 적용 후 건수(코드 분류 12·상세 106·작물 5·작업코드 28·permission 71·role_permission 189·role_data_scope 7), 하위메뉴 26, 신규 컬럼·테이블 존재를 확인했다.
- API: Core v1.26(필지 구획·소유자·배수상태·OTP 사업자·손익 필드·가입 위탁 고지), Extended v1.10(재해 증상).
- 화면: Core v1.33(SCR-FIELD-01·SCR-CYCLE-01·SCR-PROFIT-01·SCR-ACCOUNT-05 개정, SCR-MASTER-05 신설, 화면 목록 58→59), Extended v1.15(SCR-DISASTER-01·M-01).
- Permission 70→71, 역할권한매트릭스 `OTP_PROVIDER_MANAGE` 행(SYS_ADMIN).
- 매트릭스·테스트 케이스: FR-FIELD-01/02/03, FR-AUTH-27, FR-PROFIT-01, FR-COST-04, FR-DISASTER-01의 API·화면 연결과 케이스를 현행화한다.
- PRD: FR 문장은 바꾸지 않는다(FR이 이미 요구하던 것을 설계에 채우는 변경).

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 변경 없음
- [x] 데이터 모델·데이터 사전 — DDL 17·18
- [x] API·화면 문서 — API Core v1.26·Extended v1.10, 화면 Core v1.33·Extended v1.15, 와이어프레임
- [x] 설정·코드 — Permission매핑표 v1.12, 역할권한매트릭스 v1.11
- [x] 테스트 — 테스트 케이스·매트릭스 현행화

### 검증 방법

- 임시 PostgreSQL에서 DDL 001~018을 순서대로 빌드해 오류가 없는지, 시드 건수(그룹별·work_code 28·permission 71)가 맞는지, 모든 상세 코드가 정확히 하나의 대분류에 연결되는지 확인한다.
- `design_check.py`와 `trace_check.py`로 문서·매트릭스 정합성을 확인한다.

## ADR-0157. 구현 착수 전 확정 사항 — Idempotency-Key 저장, file_id 매핑, 테스트 도구·CI

- **상태**: Accepted
- **결정일**: 2026-11-14
- **결정자**: 프로젝트 의사결정권자(2026-11-14 "구현 전 남은 일 승인": 테스트 전략·케이스정의서 승인, 아키텍처설계서 §12가 "구현 착수 시 ADR로 결정"으로 남긴 항목과 도구·CI를 권장안대로 확정)
- **관련 소스**:
  - `database/ddl/019_draft_adr0157_idempotency.sql`(신규 초안, 미적용)
  - `docs/design/영농경영플랫폼_아키텍처_운영설계서_v1.2.docx` §6·§7·§12, `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.26.md` §0.5.3·`/files/{file_id}`
  - `docs/design/영농경영플랫폼_테스트전략_v1.0.md` §4·§10
- **관련 ADR**: ADR-0058(Idempotency-Key·낙관적 잠금, 저장 위치를 구현 단계로 위임), ADR-0083(스케줄러), ADR-0084(파일 저장·제공), ADR-0149·0150(사진), ADR-0155(테스트 우선)
- **대체 ADR**: 없음. ADR-0058 결정 4의 "키 보관 기간과 저장 위치는 구현 단계에서 정한다"를 이 ADR이 확정한다.

### 문맥

아키텍처·운영 설계서 v1.1이 승인되면서 세 가지가 "구현 착수 시 ADR로 결정"으로 남았다. 구현자가 임의로 정하지 않도록 구현 전에 확정한다.

### 결정

**1. Idempotency-Key 저장**
- 저장소는 PostgreSQL 테이블 `idempotency_key`(DDL 19)다. 별도 캐시 서버를 두지 않는다(단일 호스트·백업 단일화, 구성 요소 최소화).
- 열: `idempotency_key_id`(PK), `key_value`(클라이언트가 만든 키, 128자 이하, UUID v4 권장), `app_user_id`, `http_method`, `request_path`, `request_hash`(요청 본문의 SHA-256), `response_status`(처리 중이면 NULL), `response_body`(JSONB), `created_at`, `expires_at`. 유일 제약은 `(app_user_id, key_value, http_method, request_path)`.
- 처리 규칙: 요청이 오면 먼저 행을 INSERT(처리 중 표시)한다. 같은 키가 이미 **완료**됐고 `request_hash`가 같으면 저장된 최초 응답(상태·본문)을 그대로 돌려준다. `request_hash`가 다르면 `409 IDEMPOTENCY_CONFLICT`, 같은 키가 **처리 중**이면 `409 IDEMPOTENCY_CONFLICT`(재시도 안내). 키 없이 금전·승인 API를 호출하면 `400`.
- 4xx 검증·권한 오류 응답은 저장하지 않는다(같은 키로 수정해서 다시 보낼 수 있어야 하므로). 2xx와 `409 CLOSED_PERIOD`처럼 상태가 확정된 응답만 저장한다.
- 보관 기간은 **48시간**이다(`expires_at`). worker가 매일 03:30 `idempotency_key_sweep` 작업으로 만료 행을 삭제한다(단일 실행 잠금, ADR-0083). 이 테이블은 업무 기록이 아니라 처리 보조 기록이므로 물리 삭제가 허용된다(ADR-0019 예외 명시).

**2. `file_id` 매핑**
- `file_id`는 사진 행의 기본키 UUID 자체다: `work_log_photo.photo_id`, `observation_photo.photo_id`, `evidence_photo.evidence_photo_id`. 별도 파일 테이블을 만들지 않는다.
- `GET /files/{file_id}`는 위 세 테이블을 순서대로 조회해 일치하는 행을 찾고, 그 행의 상위 기록(작업일지·생육조사/병해충·재해/폐기)에 대한 조회 권한과 데이터 범위를 검사한 뒤 파일을 응답한다. 취소된 사진(`cancelled_at` 존재)은 제공하지 않는다(`404`). 상대 키(`file_url`)는 응답에 노출하지 않는다(ADR-0084 그대로).
- 레거시 `growth_stage_photo`(대응 FR 없음)와 `harvest_log.weighing_slip_photo_url`(FR·API 없음, ADR-0060이 컬럼만 예약)은 MVP에서 `file_id`로 제공하지 않는다. 계근표 사진을 쓰려면 FR을 먼저 등록한다.

**3. 테스트 도구·CI**
- 백엔드: Python 3.12, pytest + httpx(FastAPI TestClient), 실제 PostgreSQL 15 + PostGIS(DDL 001·004~019 순서 빌드). 프런트엔드: Vitest + Vue Test Utils(규칙·컴포저블), Playwright(Chromium, PC 1280×800과 모바일 390×844, 오프라인 모드), axe-core(접근성). 부하·성능: k6. 외부 연동(LLM·SMS·공공데이터)은 스텁으로 대체한다.
- 모든 수준이 JUnit XML(`junit*.xml`)을 내고 테스트 이름에 TC-ID를 넣는다(CONVENTION). 의존성은 lock 파일(Python 요구사항 고정, Node `package-lock.json`)로 버전을 고정한다.
- CI는 저장소가 GitHub이므로 **GitHub Actions**로 구성한다(PR: 단위 + 변경 FR의 통합 + 스모크 E2E, 야간: 전체 + 접근성, 릴리스 전: NFR). DB는 PostGIS 서비스 컨테이너로 띄운다. `scripts/trace_check.py`는 Gate 4 시작 시점에 CI에 연결한다(CONVENTION §6). 로컬 개발 환경에 Docker가 아직 없으므로 구현 착수 때 설치 또는 대체 방법(로컬 PostgreSQL 15.18)을 정한다.

**4. 승인 사항**
- 테스트 전략 v1.0과 테스트케이스정의서 v1.0을 승인한다(ADR-0155 결정 1의 선행 조건 충족). 구현 단계(Gate 4) 시작은 별도의 승인 문구가 있어야 한다.

### 결정 이유

- 단일 호스트 구성에서 키 저장소를 PostgreSQL로 두면 트랜잭션·백업·권한이 업무 데이터와 같은 곳에서 관리되고, 새 구성 요소가 필요 없다.
- 사진 PK를 `file_id`로 쓰면 스키마 변경 없이 기존 API 응답(`file_id`)과 맞는다. UUID라 테이블 간 충돌 가능성은 무시할 수 있다.
- 도구는 테스트 전략 §4·§10의 권장안을 그대로 확정해 케이스 정의와 어긋나지 않게 한다.

### 영향

- DDL 19(`idempotency_key`) 초안 — 운영 DB 적용은 별도 승인 후.
- 스케줄러 작업이 4개로 늘어난다(`idempotency_key_sweep` 추가).
- API 명세 Core v1.26, 아키텍처·운영 설계서 v1.2, 테스트 전략·케이스(IDEMP 케이스에 충돌·보관 규칙 추가, DB-11 신설)를 현행화한다.
- 위험: `request_hash` 정규화 규칙(JSON 키 순서·공백)을 구현에서 일관되게 지켜야 한다 → 정규화 JSON(키 정렬)으로 해시한다.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 변경 없음
- [x] 데이터 모델·데이터 사전 — DDL 19 초안
- [x] API·화면 문서 — API Core v1.26
- [x] 설정·코드 — 아키텍처 설계서 v1.2, 테스트 전략
- [x] 테스트 — IDEMP 케이스, DB-11

### 검증 방법

- 임시 PostgreSQL에서 001·004~019 빌드와 `idempotency_key` 제약(유일·만료)을 확인한다.
- IDEMP 케이스: 같은 키·같은 본문은 최초 응답 반환, 같은 키·다른 본문은 409, 처리 중 중복은 409, 4xx 응답은 저장되지 않음, 48시간 후 삭제.

## ADR-0159. crop_cycle_id 형식·불변성의 DB 강제 (DDL 20)

- **상태**: Accepted
- **결정일**: 2026-11-19
- **결정자**: 프로젝트 의사결정권자(2026-11-19 구현 중 TC-DB-04 실패 보고에 대해 "DDL 20 + ADR 등록" 선택)
- **관련 소스**:
  - `database/ddl/020_draft_adr0159_crop_cycle_id.sql`(신규 초안, 임시 스키마 검증 후 운영 적용은 Gate 5 별도 승인)
  - `docs/traceability/test_cases.csv` TC-DB-04, `docs/orchestration/results/RESULT-WO-001.md`
- **관련 ADR**: ADR-0006, ADR-0050(식별자 체계), ADR-0019·ADR-0057(물리 삭제 금지·정정 패턴)
- **대체 ADR**: 없음. ADR-0050의 "애플리케이션에서 생성, 불변"을 DB 수준으로도 강제한다(ADR-0050 내용은 변경 없음).

### 문맥

구현 단계 WO-001의 DB 검증에서 TC-DB-04(crop_cycle_id 형식 위반 거부, 핵심 속성 변경 차단)가 실패했다. DDL 001은 `crop_cycle_id`를 형식 CHECK와 변경 차단 장치가 없는 일반 TEXT 기본키로만 정의해 "앱이 만들고 불변"이라는 규칙이 DB에서 지켜지지 않는다.

### 결정

1. `crop_cycle` 테이블에 `crop_cycle_id` 형식 CHECK를 추가한다(`{재배연도}-{필지코드}-{작물코드}-{품종코드}-{재배방식코드}-{작형순번 4자리}`, 6개 구성요소를 하이픈으로 구분, 연도 4자리·순번 4자리 숫자). **[2026-11-19 사용자 결정 PD-23]** 구성요소 코드에는 하이픈을 금지한다. 형식은 `^[0-9]{4}-[^-]+-[^-]+-[^-]+-[^-]+-[0-9]{4}$`이고, 이를 위해 `field.field_code`, `crop_variety.variety_code`, `crop_master.crop_code`에 하이픈 금지 CHECK를 함께 추가한다(`cultivation_type`은 기존 4종이 밑줄만 쓰므로 같은 CHECK 적용). 필지 코드 서버 채번(FR-FIELD-05)과 품종 입력 검증도 하이픈 금지에 맞춘다.
2. `crop_cycle_id`와 정체성 핵심 속성(`field_id`, `season_year`, `crop_id`, `variety_id`, `cultivation_type`, `cycle_seq`)의 UPDATE를 막는 트리거를 추가한다. 핵심 속성을 바꾸려면 새 `crop_cycle_id`를 발급한다(ADR-0006).
3. 이 변경은 기존 데이터가 없는 임시 스키마에서 먼저 검증하고, 운영 `farm_db` 적용은 Gate 5(배포) 시작 시 별도 승인으로 한다. 적용 전 `crop_cycle`에 기존 행이 있으면 위반 행을 먼저 보고한다.

### 결정 이유

ADR-0006이 정한 "불변 식별자" 원칙을 앱 코드에만 맡기면 직접 SQL·마이그레이션·결함 있는 코드가 규칙을 깨뜨려도 막을 수 없다. 이 식별자는 모든 도메인을 잇는 단일 키이므로 DB가 마지막 방어선이 되어야 한다.

### 영향

- DDL 20 초안 추가, TC-DB-04 통과 가능. 앱은 여전히 ID를 생성하지만 잘못 만들면 DB가 거부한다.
- 위험: 코드값에 하이픈이 있으면 형식 CHECK가 정상 데이터를 거부할 수 있다 → 결정 1의 사전 확인으로 완화.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 변경 없음
- [x] 데이터 모델 — DDL 20 초안
- [ ] API·화면 문서 — 변경 없음
- [x] 테스트 — TC-DB-04(기존 케이스 유지)

### 검증 방법

임시 스키마에서 001·004~020 빌드 후 TC-DB-04: 잘못된 형식 INSERT 거부, 핵심 속성 UPDATE 거부, 정상 INSERT·비핵심 속성 UPDATE 허용.

## ADR-0160. 인증 실패 401 오류 코드 보완 — AUTH_REQUIRED, TOKEN_EXPIRED

- **상태**: Accepted
- **결정일**: 2026-11-19
- **결정자**: 프로젝트 의사결정권자(2026-11-19 구현 중 WO-003 차단 보고에 대해 "AUTH_REQUIRED + TOKEN_EXPIRED" 선택)
- **관련 소스**: `docs/design/영농경영플랫폼_API명세_MVP-Core_v1.26.md` §0.5.2, `docs/orchestration/results/RESULT-WO-002.md`
- **관련 ADR**: ADR-0058(API 공통 규칙), ADR-0081(인증 응답 규칙), ADR-0020(JWT)
- **대체 ADR**: 없음

### 문맥

API 명세 §0.5.2는 표준 오류 코드를 나열하지만 보호 API에서 토큰이 없거나 만료·변조된 경우의 401 코드를 정하지 않았다. 로그인 실패(`AUTH_INVALID`)와 리프레시 재사용(`REFRESH_REUSED`)만 있다. 구현(WO-003)과 프런트의 자동 갱신 흐름에 필요하다.

### 결정

- 보호 API에서 토큰이 없거나 형식·서명이 잘못된 요청은 `401 AUTH_REQUIRED`, Access Token이 만료된 요청은 `401 TOKEN_EXPIRED`로 응답한다. 프런트는 `TOKEN_EXPIRED`일 때만 refresh를 시도한다.
- 로그인 실패 `AUTH_INVALID`, 리프레시 재사용 `REFRESH_REUSED`는 그대로다. 계정 존재 여부를 드러내지 않는 규칙(ADR-0081)은 로그인 API에만 적용한다.
- 위 코드를 API 명세 §0.5.2 주요 오류 코드에 추가한다.

### 결정 이유

만료와 변조를 구분해야 클라이언트가 불필요한 로그아웃 없이 자동 갱신할 수 있고, 변조 시도는 즉시 재로그인으로 보낼 수 있다.

### 영향

- API 명세 Core §0.5.2 수정, WO-003·WO-008이 이 코드를 사용. 테스트 케이스의 401 기대값 문구는 코드 이름만 이 ADR을 따른다.

### 관련 소스 갱신

- [x] API·화면 문서 — API Core §0.5.2
- [x] 설정·코드 — WO-002 오류 코드 등록(구현 시)

### 검증 방법

토큰 없음·변조 요청은 AUTH_REQUIRED, 만료 요청은 TOKEN_EXPIRED로 응답함을 WO-003 테스트로 확인한다.

## ADR-0161. 인증 API 세부 계약 확정 — 응답 본문·로그아웃·토큰 해시·user_id 형식·재사용 폐기 범위

- **상태**: Accepted
- **결정일**: 2026-11-19
- **결정자**: 프로젝트 의사결정권자(2026-11-19 "구현 중 승인 사항은 권장안으로 모두 승인" 지시에 따라 PD-24 권장안 채택, 구현 총괄 실행자 기록)
- **관련 소스**: `docs/orchestration/results/RESULT-WO-003.md`, `docs/orchestration/PENDING_DECISIONS.md` PD-24, API 명세 Core v1.26 §14(`/auth/*`)
- **관련 ADR**: ADR-0020, ADR-0081, ADR-0090, ADR-0160
- **대체 ADR**: 없음

### 결정

1. 로그인·리프레시 성공 응답 본문은 `{access_token, refresh_token, token_type: "Bearer", expires_in: 900}`이다.
2. 로그아웃은 본문의 `refresh_token`으로 해당 계보를 폐기하고 `204`를 돌려준다. 이미 폐기·만료된 토큰이어도 `204`(멱등)다. Bearer는 요구하지 않는다.
3. Refresh Token은 256비트 난수이며 DB에는 SHA-256 소문자 hex만 저장한다.
4. `user_id` 형식은 `^[a-z0-9]{4,20}$`이다(ADR-0090의 로그인 식별자).
5. 이미 사용된 Refresh Token 재사용 시 폐기 범위는 **같은 계보(lineage) 전체**다(API 명세·DDL 주석 기준). ADR-0081 3항의 "같은 사용자의 모든 토큰" 문구는 이 ADR로 계보 기준으로 정정한다.
6. 알 수 없거나 만료·폐기된 Refresh Token은 `401 AUTH_REQUIRED`다(`TOKEN_EXPIRED`는 Access Token 만료 전용, 프런트 갱신 루프 방지).
7. 요청 제한(IP당 분당 20회)의 저장소는 MVP 단일 프로세스 메모리로 한다. 다중 프로세스·프록시 환경 규칙과 `Retry-After` 헤더는 Gate 5에서 재검토한다.

### 결정 이유

명세 공백을 구현자가 임의로 채우지 않도록 ADR 우선 원칙에 따라 구현 계약을 고정한다. 프런트는 이 계약에 맞춘다.

### 영향

- WO-003 구현과 일치. 프런트(WO-009/010)는 위 응답 본문을 사용. API 명세 Core §14에 같은 내용을 반영한다.

### 관련 소스 갱신

- [x] API 문서 — Core §14 `/auth/*` 행에 ADR-0161 주석
- [x] 설정·코드 — WO-003

### 검증 방법

TC-FR-AUTH-13-01~05, 09, 10 및 프런트 연동 E2E.

## ADR-0162. 현재 사용자·권한 조회 API — GET /auth/me

- **상태**: Accepted
- **결정일**: 2026-11-19
- **결정자**: 프로젝트 의사결정권자(2026-11-19 "구현 중 승인 사항은 권장안으로 승인" 지시에 따라 권장안 채택, 구현 총괄 실행자 기록)
- **관련 소스**: `docs/orchestration/results/RESULT-WO-008.md`·`RESULT-WO-010.md`(명세 공백 보고), API 명세 Core v1.26 §14(`/auth/*`)
- **관련 ADR**: ADR-0031, ADR-0040, ADR-0041, ADR-0143, ADR-0144, ADR-0161
- **대체 ADR**: 없음

### 문맥

프런트(역할별 홈·사이드바·화면 진입 판단)가 현재 사용자의 소속 농가·역할·권한 코드를 알 방법이 명세에 없어, 임시로 권한 조회 API를 탐침으로 쓰고 있다. 이는 NAV_MENU_MANAGE에만 정확하다.

### 결정

- `GET /auth/me`(Bearer 필요, 별도 권한 코드 없음 — 본인 정보)를 추가한다. 응답: `{ user: {app_user_id, user_id, display_name, status}, memberships: [{ farm_business_id, farm_name, role_code, data_scope, permissions: [권한코드...] }] }`. `permissions`는 서버가 요청 시점에 DB에서 역할·데이터 범위·상태 교집합(ADR-0031)으로 계산한 값이다. 토큰에는 역할을 넣지 않는다(ADR-0041 유지).
- 비활성 소속·제거된 소속은 응답에 포함하지 않는다. 소속이 없으면 `memberships`는 빈 배열이다.
- 응답에는 판매단가·입금액·순이익 등 민감 업무 값이 없고, 권한 코드 이름만 포함한다.
- 프런트는 이 응답으로 메뉴·화면·버튼 노출을 판단하되, 서버 권한 판정이 최종이다(UI는 편의).

### 결정 이유

탐침 방식은 역할 집합이 다른 화면에서 틀린 노출을 만든다. 서버가 계산한 권한을 한 번에 내려주는 것이 단순하고 안전하다.

### 영향

- 백엔드 `GET /auth/me` 추가, 프런트 탐침 제거. API 명세 Core §14에 행 추가.

### 관련 소스 갱신

- [x] API 문서 — Core §14
- [x] 설정·코드 — 백엔드·프런트

### 검증 방법

역할별(7역할·소속 없음·다중 농가) 응답의 권한 코드가 Permission 매핑표 v1.12와 일치하는지 통합 테스트, 프런트 E2E에서 역할별 메뉴 노출 확인.

## ADR-0163. 구현 중 QA 결과 반영 — SYS_ADMIN 전역 자원 접근, Idempotency 재생 범위, 이미지 방어 규칙

- **상태**: Accepted
- **결정일**: 2026-11-19
- **결정자**: 프로젝트 의사결정권자(2026-11-19 "구현 중 승인 사항은 권장안으로 승인" 지시, 구현 총괄 실행자 기록)
- **관련 소스**: `docs/orchestration/DEFECTS.md` QA-D-007·010·011·012·013·014·015, `results/QA-WO-006-007-010.md`
- **관련 ADR**: ADR-0031, ADR-0041, ADR-0117, ADR-0157, ADR-0084
- **대체 ADR**: 없음

### 결정

1. **SYS_ADMIN 전역 자원**: `app_user.primary_role_code = 'SYS_ADMIN'`인 사용자는 농가에 종속되지 않는 전역 자원(메뉴 관리 NAV_MENU_MANAGE, OTP 사업자 OTP_PROVIDER_MANAGE, 권한·데이터 범위 목록 조회, 영농경영계정 전역 보기)에 농가 소속 없이 접근한다. 권한 코드는 role_permission의 SYS_ADMIN 부여를 따른다. 농가 종속 자원(필지·작형·비용 등)은 계속 해당 농가 소속이 있어야 한다(보수적 유지, QA-D-007).
2. **Idempotency 재생 범위**: 키의 유일 범위에 정규화된 쿼리 문자열을 포함한다(`request_path` + 정렬된 쿼리). 같은 키가 다른 쿼리로 오면 `409 IDEMPOTENCY_CONFLICT`다. 재생은 저장된 응답만 돌려주며 권한을 다시 평가하지 않는다(최초 처리 때 권한이 확인됐고, 권한 회수 후 48시간 내 재생은 수용 위험으로 기록). 완료 기록 실패·중단 후 48시간 409(QA-D-015)는 MVP에서 수용하고, 클라이언트는 새 키로 재시도하며 금전·승인 WO는 "새 키 재시도에도 이중 처리 없음"(업무 유일성 제약) 케이스를 포함한다.
3. **이미지 방어**: 디코드 전에 화소 수 상한(기본 5천만 화소)을 검사해 초과 시 413으로 거부한다. MPO(멀티 픽처) JPEG는 첫 프레임을 JPEG로 처리한다. JPEG COM 주석을 제거한다.
4. **observation_photo 취소 컬럼**: 생육·병해충 사진의 취소 정책은 W4 시작 전에 DDL 21(`cancelled_at/cancelled_by/cancel_reason`)로 처리한다(ADR-0157 §2 이행).

### 결정 이유

QA 독립 검증에서 확인된 보안·명세 충돌을 구현 전에 규칙으로 닫는다.

### 영향

- 권한 판정(core/permissions)·idempotency·files 보완, W4 전 DDL 21. 새 ADR 근거로 테스트 추가.

### 관련 소스 갱신

- [x] 설정·코드, [x] 테스트, [x] 데이터 모델(W4 DDL 21 예정)

### 검증 방법

소속 없는 SYS_ADMIN의 nav-menu·role-permissions 허용·농가 자원 거부, 쿼리 다른 같은 키 409, 폭탄 PNG 413, MPO 허용, COM 제거 테스트.

## ADR-0164. DDL 21 — `phone_otp`(OTP 발급 이력), `audit_log.entity_ref`(문자열 키 감사), `observation_photo` 취소 열

- **상태**: Accepted
- **결정일**: 2026-11-19
- **결정자**: 프로젝트 의사결정권자(2026-11-19 "구현 중 승인 사항은 권장안으로 승인" 지시, 구현 총괄 실행자 기록)
- **관련 소스**:
  - `database/ddl/009_draft_adr0081_0087.sql` 120~125행(주석 처리된 `phone_otp` 초안), `database/ddl/001_create_tables.sql` `audit_log`·`observation_photo`
  - `docs/orchestration/results/RESULT-WO-005.md`(audit_log.entity_id UUID 한계), `docs/DECISIONS.md` ADR-0163 결정 4
- **관련 ADR**: ADR-0093(OTP 규칙), ADR-0092, ADR-0081, ADR-0020(감사), ADR-0057(취소 열), ADR-0157 §2, ADR-0163
- **대체 ADR**: 없음

### 문맥

1. ADR-0093은 OTP 6자리·유효 3분·재발송 1분 간격 하루 5회·확인 실패 5회 시 무효화를 정했으나, 발급 이력 테이블은 "발송 사업자 확정 후 추가"로 DDL 9에서 주석 처리되었다. `FR-AUTH-27` 구현(WO-103)에는 발급·확인·재발송 한도·확인 완료 표시를 저장할 곳이 필요하다.
2. `audit_log.entity_id`가 `UUID NOT NULL`이라 문자열 기본키 `crop_cycle.crop_cycle_id`의 정정·취소를 감사할 수 없다(FR-AUTH-25: 모든 정정·취소는 감사 기록).
3. ADR-0163 결정 4: 생육·병해충 사진(`observation_photo`)은 취소 열이 없어 "취소된 사진 404"를 지킬 수 없다. W4 전에 처리하기로 했다.

### 결정

1. **`phone_otp`**: 열 `otp_id`(UUID PK), `phone_number`(TEXT NOT NULL), `code_hash`(TEXT NOT NULL, 해시 저장·평문 금지), `issued_at`, `expires_at`(발급+3분), `attempt_count`(INT NOT NULL DEFAULT 0), `invalidated_at`(확인 실패 5회·재발급 시), `verified_at`(확인 성공 시각, NULL 허용), `consumed_at`(가입 요청이 이 확인을 사용한 시각, NULL 허용 — 한 번 쓰면 재사용 불가), `created_at`. 인덱스 `(phone_number, issued_at)`(재발송 간격·일 5회 계산용). 휴대폰번호 마스킹은 로그·응답에서 앱이 한다. 가입(`POST /auth/signup`)은 같은 번호의 `verified_at` NOT NULL·`consumed_at` NULL·확인 후 유효시간 이내(예: 30분 — **값은 제안**)인 행이 있어야 하며 가입 성공 시 `consumed_at`을 채우고 `app_user.phone_verified_at`을 기록한다. 물리 삭제 금지 원칙(ADR-0019)의 예외로 두지 않고, 보관·정리는 ADR-0082 일반 로그 기준에 따른다.
2. **`audit_log.entity_ref`**: `entity_ref TEXT` 열을 추가하고 `entity_id`를 NULL 허용으로 바꾼 뒤 CHECK로 둘 중 정확히 하나만 채우게 한다(`num_nonnulls(entity_id, entity_ref) = 1`). 기존 행은 모두 `entity_id`를 가지므로 영향 없음. 문자열 키 엔터티(`crop_cycle`)는 `entity_ref`에 기록한다. `core/audit.py`는 UUID면 `entity_id`, 문자열이면 `entity_ref`로 분기한다.
3. **`observation_photo` 취소 열**: `cancelled_at`, `cancelled_by`(→ `app_user(app_user_id)`), `cancel_reason` 추가 + CHECK(`cancelled_at IS NULL OR cancel_reason IS NOT NULL`) — `work_log_photo`(DDL 9)와 같은 패턴(ADR-0057).
4. 적용: 임시 스키마(`test_<난수>`)에서 001·004~021 빌드와 TC-DB 케이스(건수 기대값 갱신 필요: 업무 테이블 +1)로 검증하고, 운영 `farm_db` public 적용은 Gate 5 시작 시 별도 승인(ADR-0159와 같은 방식).

### 결정 이유

- 규칙(ADR-0093·ADR-0019)은 이미 정해져 있고 저장 위치만 비어 있어, 구현자가 임의로 만들지 않게 구현 전에 확정한다.
- 정정·취소 감사는 FR-AUTH-25와 NFR-21의 핵심이다. 작형만 감사에서 빠지면 안 된다.

### 영향

- DDL 21 초안 추가. 테이블 수 77→78(임시 스키마 기준), `TC-DB-01`·`TC-DB-09` 계열의 테이블 수 기대값과 `audit_log` 제약 관련 케이스를 qa가 정정(원문 보존·사유 기록)한다.
- API 명세 변경 없음. 위험: 위 확인 후 유효시간(30분)은 제안값이므로 변경 시 1곳(상수).

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 변경 없음
- [x] 데이터 모델·데이터 사전 — DDL 21 초안
- [ ] API·화면 문서 — 변경 없음
- [x] 설정·코드 — `core/audit.py`, WO-103, WO-201, W4 사진 WO
- [x] 테스트 — TC-DB 건수 기대값

### 검증 방법

임시 스키마에서 001·004~021 빌드 오류 0. OTP: 3분 만료·재발송 1분 간격·일 5회·실패 5회 무효화·확인 후 1회 소비. 감사: UUID·문자열 키 각각 기록되고 둘 다 채운 행·둘 다 비운 행은 거부. 사진: 취소 사유 없는 취소는 거부.

## ADR-0165. 임시 비밀번호 변경 강제와 W1 계정 API 보완 (DDL 22)

- **상태**: Accepted
- **결정일**: 2026-11-19
- **결정자**: 프로젝트 의사결정권자(2026-11-19 "구현 중 승인 사항은 권장안으로 승인" 지시, 구현 총괄 실행자 기록)
- **관련 소스**: `docs/orchestration/results/RESULT-WO-103.md`, `database/ddl/022_draft_adr0165.sql`(초안·미적용), API 명세 Core §14
- **관련 ADR**: ADR-0081, ADR-0091, ADR-0092, ADR-0093, ADR-0161
- **대체 ADR**: 없음

### 문맥

FR-AUTH-28(임시 비밀번호 발급) 케이스는 "임시 비밀번호로 로그인하면 변경 전까지 다른 API는 403"을 요구하나 변경 강제 플래그와 비밀번호 변경 API가 설계에 없다. 가입·검색 API 구현에서 명세와 케이스 간 불일치도 확인됐다.

### 결정

1. `app_user.must_change_password BOOLEAN NOT NULL DEFAULT FALSE`, `app_user.password_changed_at TIMESTAMPTZ`를 추가한다(DDL 22). 임시 비밀번호 발급 시 TRUE.
2. `POST /auth/password/change`(Bearer 필요, 권한 코드 없음): `{current_password, new_password}` → 204. 새 비밀번호는 최소 8자·현재와 달라야 하며, 성공 시 `must_change_password=FALSE`, `password_changed_at` 갱신, 해당 사용자의 모든 Refresh Token 폐기, `access_log`·감사 기록. Idempotency-Key 불필요.
3. `must_change_password=TRUE`인 사용자는 `GET /auth/me`, `POST /auth/password/change`, `POST /auth/logout`, `POST /auth/refresh` 외의 모든 보호 API에서 `403 PASSWORD_CHANGE_REQUIRED`를 받는다(인증 의존성에서 판정). 로그인 응답과 `/auth/me`의 `user`에 `must_change_password`를 포함한다.
4. `GET /users` 응답의 전화번호는 마스킹한다(API 명세의 "마스킹 없음" 문구를 정정; 개인정보 최소화, FR-AUTH-29). 비밀번호 해시는 어떤 응답에도 없다.
5. 가입 본문의 정의되지 않은 필드는 400으로 거부한다. OTP 확인 후 가입·재설정 유효 시간은 30분, 일 5회는 롤링 24시간으로 해석한다. 약관 동의 버전은 `v1.0` 상수로 시작한다. `user_id`는 소문자만, 전화번호는 숫자만 저장한다.
6. 409/422 오류는 기존 `VALIDATION_FAILED` 코드에 상태만 얹지 않고 `CONFLICT`(409)·`UNPROCESSABLE`(422) 코드를 표준 오류 코드에 추가한다.
7. SYS_ADMIN은 대표자(farm representative)에게만 임시 비밀번호를 발급할 수 있다(ADR-0091 #3, 모듈 내 검사).
8. 비밀번호 변경은 `audit_log`에만 기록한다(`access_log.action_code`에 값을 추가하지 않음 — 변경 필요 시 후속 DDL). 변경 성공 시 현재 세션의 Refresh Token도 폐기되므로 클라이언트는 204 후 다시 로그인한다. 현재 비밀번호 확인 실패는 로그인 실패와 같은 5회 잠금 계수에 합산한다.

### 결정 이유

변경 강제는 임시 비밀번호 유출 위험을 줄이는 최소 장치이며 FR-AUTH-28 완결에 필요하다.

### 영향

- DDL 22 초안(운영 미적용, Gate 5), API 명세 Core §14 보완, 인증 의존성 변경, 케이스 정정(qa).

### 관련 소스 갱신

- [x] 데이터 모델 — DDL 22, [x] API 문서, [x] 설정·코드, [x] 테스트

### 검증 방법

임시 비밀번호 로그인 후 보호 API 403, 변경 후 정상, 기존 refresh 폐기, 마스킹 응답 테스트.

## ADR-0166. 기준정보 조회 권한 — CODE_MASTER_VIEW 사용

- **상태**: Accepted
- **결정일**: 2026-11-19
- **결정자**: 프로젝트 의사결정권자(2026-11-19 "구현 중 승인 사항은 권장안으로 승인" 지시, 구현 총괄 실행자 기록)
- **관련 소스**: `docs/orchestration/results/RESULT-WO-101.md`(A1·A6 및 걸림돌), `database/ddl/018_seed_adr0156_master_data.sql`(role_permission), API 명세 Core(기준정보 절)
- **관련 ADR**: ADR-0031, ADR-0156, ADR-0163, ADR-0041
- **대체 ADR**: 없음

### 결정

- 기준정보 **조회**(GET `/code-categories`·`/code-details`·`/crops`·`/work-codes` 및 단건)는 `CODE_MASTER_VIEW`로 보호한다(DDL 18 시드가 7개 역할 전부에 부여). 작형·작업계획·작업일지 등 업무 화면의 선택 목록에 필요하기 때문이다. **등록·수정·비활성(POST/PATCH/cancel)** 은 `CODE_MASTER_MANAGE`(FARM_OWNER·SYS_ADMIN)를 유지한다.
- 기준정보 라우트는 농가 비종속 전역 자원이다(A1). 농가를 지정하지 않은 호출을 허용하되, 농가 소속이 없는 일반 역할은 거부(`CODE_MASTER_VIEW`는 농가 소속 필요, SYS_ADMIN은 소속 없이 허용 — ADR-0163 전역 코드 집합).
- `?selectable=true` 목록 필터(DEPRECATED·비활성 제외)를 표준 조회 파라미터로 승인한다.
- PATCH는 부분 수정이므로 누락 필드는 오류가 아니다. 케이스 문구는 qa가 정정한다.

### 영향

- API 명세 기준정보 절의 GET 권한 표기를 `CODE_MASTER_VIEW`로 정정, 케이스 TC-FR-MASTER-01-19·07-08 계열 qa 정정, WO-101b 코드 수정.

## ADR-0167. FIELD_WORKER 기준정보 조회 권한 부여 (DDL 23 시드 보완)

- **상태**: Accepted
- **결정일**: 2026-11-19
- **결정자**: 프로젝트 의사결정권자(2026-11-19 "구현 중 승인 사항은 권장안으로 승인" 지시, 구현 총괄 실행자 기록)
- **관련 소스**: `docs/orchestration/results/RESULT-WO-101b.md`·`RESULT-WO-102.md`, `database/ddl/023_draft_adr0167_fieldworker_master_view.sql`(초안·미적용)
- **관련 ADR**: ADR-0156, ADR-0166, ADR-0041
- **대체 ADR**: 없음. ADR-0166의 "7개 역할 전부가 CODE_MASTER_VIEW 보유"가 DDL 18 시드(FIELD_WORKER 제외 6개 역할)와 어긋난 점을 시드를 보완해 맞춘다.

### 결정

- `FIELD_WORKER`에게 `CODE_MASTER_VIEW`를 부여한다(DDL 23, 멱등 INSERT). 작업코드·작물·품종·코드 목록은 현장 입력 화면의 선택 목록이다. 판매단가 등 민감 값이 아니므로 노출 위험이 낮다.
- `DATA_SOURCE_VIEW`는 FIELD_WORKER에게 부여하지 않는다(외부 데이터 소스 관리 정보는 현장 입력에 불필요). TC-FR-MASTER-01-03(03-08)의 "현장작업자 200" 기대는 qa가 정정한다.
- 영향: role_permission 189→190행. Permission 매핑표 v1.12·역할권한매트릭스 v1.11 문서는 이 보완을 아직 반영하지 않았으므로 `tests/qa` 권한 매트릭스 테스트에 FIELD_WORKER×CODE_MASTER_VIEW를 명시적 예외(보완 행)로 고정하고, 설계 문서 후속 개정 항목으로 기록한다. 품종 조회(`GET /crops/{id}/varieties`, `/varieties/{id}`)는 `CODE_MASTER_VIEW`, 데이터 소스 조회는 `DATA_SOURCE_VIEW`로 보호한다(ADR-0166 연장).

## ADR-0168. field_assignment 배정 단위 확정 — 작형 단위(DDL 11 유지)

- **상태**: Accepted
- **결정일**: 2026-11-19
- **결정자**: 프로젝트 의사결정권자(2026-11-19 "구현 중 승인 사항은 권장안으로 승인" 지시, 구현 총괄 실행자 기록)
- **관련 소스**: `database/ddl/011_draft_adr0104_0106_0108_0110.sql`(운영 적용됨), `docs/orchestration/results/RESULT-WO-107.md`
- **관련 ADR**: ADR-0108, ADR-0041, ADR-0156
- **대체 ADR**: 없음. ADR-0108의 "필지 배정" 표현을 "작형 배정을 통한 필지 접근"으로 구체화한다.

### 결정

- 배정(`field_assignment`)은 DDL 11대로 **작형(`crop_cycle_id`) + 사용자** 단위다. 이미 운영 DB에 적용된 구조를 바꾸지 않는다. 사용자의 "배정 필지"(데이터 범위 ASSIGNED_FIELDS)는 배정된 작형이 속한 필지(`crop_cycle.field_id`)의 집합으로 계산한다.
- 같은 사용자·같은 필지에 동시에 유효한 배정이 둘 이상이면 중복(409)으로 본다. 작형이 없는 필지에는 배정할 수 없다(작업계획 담당자 후보는 작형 단위, ADR-0051).
- 배정 해제는 `revoked_at`+사유 필수(취소 패턴), 해제된 행은 담당자 후보에서 제외한다. 배정 대상은 FIELD_WORKER·FARM_MANAGER 역할의 활성 구성원이다.
- TC-FR-FIELD-03-07의 "SYS_ADMIN 200"은 DDL 18 시드에 SYS_ADMIN의 FIELD_UPDATE가 없어 시드를 따른다(403). qa가 케이스를 정정한다.

### 영향

- DDL 변경 없음. API 명세의 배정 엔드포인트 본문은 `{app_user_id|user_id, crop_cycle_id}`로 정정(후속 반영). W2 작형 WO(WO-201)는 배정과 ASSIGNED_FIELDS 계산을 이 정의로 사용한다.

## ADR-0169. W1 qa 보안 결함 대응 규칙 — 임시 비밀번호 대상 제한, 가입 토큰, 초대 역할 상한, OTP 발송 제한

- **상태**: Accepted
- **결정일**: 2026-11-19
- **결정자**: 프로젝트 의사결정권자(2026-11-19 "구현 중 승인 사항은 권장안으로 승인" 지시, 구현 총괄 실행자 기록)
- **관련 소스**: `docs/orchestration/DEFECTS.md` QA-D-022~027, `results/QA-WO-116.md`
- **관련 ADR**: ADR-0081, ADR-0091, ADR-0092, ADR-0093, ADR-0165
- **대체 ADR**: 없음. ADR-0091 #2의 임시 비밀번호 발급 대상 범위를 좁힌다.

### 결정

1. **임시 비밀번호 발급 대상 제한(QA-D-022, High)**: `ACCOUNT_PASSWORD_RESET`로 발급할 수 있는 대상은 **활성 소속이 모두 호출자 농가에 속한** 사용자뿐이다. 다른 농가에 활성 소속(특히 FARM_OWNER·대표자)이 있거나 SYS_ADMIN인 사용자는 `403`이다. 다른 농가 소속이 있는 대상의 재설정은 본인 OTP 흐름(FR-AUTH-27)만 가능하다. SYS_ADMIN의 발급은 대표자에게만 허용한다(ADR-0165 §7 유지).
2. **가입 토큰(QA-D-023)**: `POST /auth/otp/verify` 성공 시 1회용 `signup_token`(256비트 난수, DB에는 해시만, 유효 30분, 해당 번호·용도에 묶임)을 응답하고, `POST /auth/signup`·비밀번호 재설정은 이 토큰을 필수로 요구한다. 번호만으로 다른 클라이언트가 가입할 수 없다. DDL 변경 없이 `phone_otp`의 기존 열(`consumed_at` 등)과 토큰 해시를 저장할 위치가 없으면 DDL 24를 후속 ADR 없이 추가하지 않고 구현자가 RESULT로 보고한다(후보: `phone_otp.token_hash`).
3. **초대 역할 상한(QA-D-024)**: `FARM_OWNER`(및 SYS_ADMIN)만 모든 초대 가능 역할(FARM_MANAGER·FIELD_WORKER·SALES_MANAGER·ACCOUNT_MANAGER·CONSULTANT)을 초대한다. 그 밖에 `ACCOUNT_INVITE`를 가진 역할은 `FIELD_WORKER`와 `CONSULTANT`만 초대할 수 있다. 초대는 직접 역할 부여(AUTH_ROLE_GRANT)의 우회로가 될 수 없다.
4. **OTP 발송 호출자 제한(QA-D-025)**: `POST /auth/otp/send`는 번호 단위 제한(1분 간격·일 5회)에 더해 호출 IP 단위 분당 20회를 넘으면 `429 RATE_LIMITED`다(로그인과 같은 저장소·규칙, ADR-0161 §7).
5. **회원가입 감사(QA-D-027)**: 가입 성공은 `audit_log`(entity_type `app_user`, action `SIGNUP`)에 기록한다.
6. **수용한 위험**: 비밀번호 변경 직후 이미 발급된 Access Token은 15분 만료까지 유효하다(QA-D-026, 수명이 짧아 수용). 사용자 ID 사전 중복 확인 API는 계정 열거 위험이 있어 만들지 않고 가입 시점의 409로 안내한다(TC-FR-AUTH-26-09 정정).

### 영향

- 인증·가입·초대·사용자 관리 코드 변경, API 명세(`/auth/otp/verify` 응답 `signup_token`, `/auth/signup` 요청 `signup_token`) 반영, 프런트 가입 흐름 변경(send → verify → signup with token), 케이스 정정(qa).

## ADR-0170. 계정 화면 지원 API 보완 — 구성원·검증 목록, /auth/me primary_role_code

- **상태**: Accepted
- **결정일**: 2026-11-20
- **결정자**: 프로젝트 의사결정권자(2026-11-19 "구현 중 승인 사항은 권장안으로 승인" 지시, 구현 총괄 실행자 기록)
- **관련 소스**: `docs/orchestration/results/RESULT-WO-112.md`(걸림돌 1·2·4), `RESULT-WO-117.md`, API 명세 Core §14
- **관련 ADR**: ADR-0031, ADR-0094, ADR-0117, ADR-0162, ADR-0163, ADR-0169
- **대체 ADR**: 없음

### 결정

1. `GET /farm-businesses/{id}/members` — 해당 계정의 구성원·역할 목록(`[{app_user_id, user_id, display_name, status, roles:[{role_code, status}]}]`, 전화번호 마스킹, 비활성·제거 구성원은 `status`로 표시). 권한: 해당 계정의 `ACCOUNT_VIEW`(또는 동등한 조회 권한 코드)를 가진 구성원과 SYS_ADMIN(전역).
2. `GET /farm-businesses/{id}/verifications` — 해당 계정의 자격검증 목록(식별번호 원문 없음, 마스킹값·유형·상태·요청자·처리자), 권한 `ACCOUNT_VERIFY` 보유 구성원. `GET /verifications?status=PENDING` — SYS_ADMIN(`primary_role_code`)의 전역 승인 대기 목록(비법인 자기신고 수동 승인 경로, BMD-0016).
3. `GET /auth/me`의 `user`에 `primary_role_code`를 추가한다(표시·화면 진입 편의용, 권한 판정에는 쓰지 않는다 — 권한은 서버가 요청마다 계산).
4. `POST /farm-businesses/{id}/owner-transfer`는 PATCH `representative_user_id`로 대체됨을 확인하고 별도 엔드포인트는 만들지 않는다. 수락 전 초대 단건·수신 목록은 보류(PD-106).

### 영향

- 백엔드 3개 조회 엔드포인트와 `/auth/me` 응답 필드 추가, 프런트 WO-112 후속(구성원·검증 목록 연동), API 명세 반영.

## ADR-0171. SYS_ADMIN 전역 접근 보완 — /auth/me global_permissions, 임시 비밀번호 발급 경로 정정

- **상태**: Accepted
- **결정일**: 2026-11-20
- **결정자**: 프로젝트 의사결정권자(2026-11-19 "구현 중 승인 사항은 권장안으로 승인" 지시, 구현 총괄 실행자 기록)
- **관련 소스**: `docs/orchestration/results/RESULT-WO-111.md`(백엔드 발견), `RESULT-WO-112.md`(걸림돌 4)
- **관련 ADR**: ADR-0091, ADR-0162, ADR-0163, ADR-0169, ADR-0170
- **대체 ADR**: 없음

### 결정

1. `GET /auth/me`에 `global_permissions: [권한코드…]`를 추가한다. `primary_role_code = 'SYS_ADMIN'`인 활성 사용자에 한해 ADR-0163의 SYS_ADMIN 전역 코드 집합 중 DDL 시드가 SYS_ADMIN에게 실제 부여한 코드를 서버가 계산해 내려준다. 그 밖의 사용자는 빈 배열. 농가 소속이 없는 SYS_ADMIN도 이 값으로 전역 화면(메뉴 관리, OTP 사업자, 계정 전역 보기, 기준정보)에 진입한다. 농가 종속 화면은 계속 소속이 필요하다.
2. `POST /users/{id}/password-reset`: 호출자가 `primary_role_code='SYS_ADMIN'`이면 농가 소속 유무와 관계없이 SYS_ADMIN 경로(대표자에게만 발급, ADR-0091 #3)로 처리한다. 소유자 경로(ADR-0169 #1)는 SYS_ADMIN이 아닌 호출자에게만 적용한다.
3. 프런트의 앱 셸은 `memberships`가 비어 있어도 `global_permissions`가 비어 있지 않으면 "소속 없음" 안내 대신 전역 화면을 허용한다.

### 영향

- `/auth/me` 응답 필드 추가, 임시 비밀번호 발급 경로 수정, 프런트 셸 가드 수정(WO-111b). API 명세에 반영.

## ADR-0172. 임시 비밀번호 발급 정책 보완 — 소유자 간 발급 금지, 클립보드 복사 금지, 존재 비노출

- **상태**: Accepted
- **결정일**: 2026-11-20
- **결정자**: 프로젝트 의사결정권자(2026-11-19 "구현 중 승인 사항은 권장안으로 승인" 지시, 구현 총괄 실행자 기록)
- **관련 소스**: `docs/orchestration/DEFECTS.md` QA-D-036·038·039, `results/RESULT-WO-119.md`
- **관련 ADR**: ADR-0091, ADR-0165, ADR-0169, ADR-0171
- **대체 ADR**: 없음

### 결정

1. FARM_OWNER가 다른 FARM_OWNER(대표자 포함)에게 임시 비밀번호를 발급할 수 없다. 대표자·소유자 재설정은 SYS_ADMIN(대표자 대상, ADR-0091 #3) 또는 본인 OTP 흐름만 허용한다. 일반 구성원(FARM_MANAGER·FIELD_WORKER·SALES_MANAGER·ACCOUNT_MANAGER·CONSULTANT)에 대한 발급은 대표자(FARM_OWNER)가 SCR-ACCOUNT-01 구성원·역할 탭에서 한다(QA-D-031).
2. 자격검증 승인·반려 API는 존재하지 않는 id와 다른 농가의 id를 같은 응답(403)으로 처리해 id 존재 여부를 드러내지 않는다(QA-D-036).
3. 임시 비밀번호는 화면에 1회만 표시하며 클립보드 복사 버튼을 제공하지 않는다(QA-D-039).
4. `GET /users`·자격검증 등의 휴대폰·식별번호 마스킹 함수는 `core`로 통합해 한 규칙을 쓴다(QA-D-037).
5. `ACCOUNT_VIEW` 신설과 플랫폼 SYS_ADMIN 사이드바의 계정 관리 항목(QA-D-035)은 W1에서 구현하지 않고, 필요 시 후속 ADR로 결정한다(현행 유지).

## ADR-0173. DDL 25 — `notification_log` 재시도 열·중복 방지, `work_log` 동기화 유일 제약, 조회 인덱스

- **상태**: Accepted
- **결정일**: 2026-11-20
- **결정자**: 프로젝트 의사결정권자(2026-11-19 "구현 중 승인 사항은 권장안으로 승인" 지시, 구현 총괄 실행자 기록)
- **관련 소스**:
  - `database/ddl/001_create_tables.sql` `notification_log`(1192행~), `work_log`(500행~), 인덱스 절(1282~1358행)
  - `docs/design/영농경영플랫폼_아키텍처_운영설계서_v1.2.docx` §6(알림 발송 재시도 1분·5분·15분 후 FAILED, 지연 계획 알림 중복 방지 유일 제약), §8(동기화 `client_temp_id` 멱등)
- **관련 ADR**: ADR-0018(오프라인 멱등 키: 사용자+작형+작업일+작업유형+임시 ID), ADR-0052·0083·0086(알림·스케줄러·웹 푸시), ADR-0148, ADR-0164(DDL 21 `audit_log.entity_ref`)
- **대체 ADR**: 없음

### 문맥

1. 아키텍처 §6은 알림 발송을 "실패는 1분·5분·15분 재시도 후 FAILED"로, 지연 작업계획 알림을 "예정일이 지났는데 미완료인 계획마다 담당자 알림 1건(중복 방지 유일 제약)"으로 정했다. 그러나 DDL 001의 `notification_log`에는 시도 횟수·다음 시도 시각 열이 없고(`delivery_status`는 `PENDING/SENT/FAILED/READ`) 중복을 막는 유일 제약도 없다(인덱스는 수신자·관련 엔터티 조회용뿐). 구현자가 `related_data` JSONB에 재시도 상태를 몰래 넣거나 앱 수준 검사만으로 중복을 막게 된다.
2. ADR-0018은 동기화 멱등 키를 사용자+작형+작업일+작업유형+임시 ID로 정했다. `work_log`에는 `client_temp_id` 열이 있으나 이 조합의 유일 제약이 없어, 같은 배치가 동시에 두 번 도착하면(재시도·다중 기기) 앱 잠금 없이는 중복 행이 생길 수 있다.
3. W2 조회 패턴(작업일지 작형·일자 필터, 담당자 '오늘 할 일', 알림 발송 큐, 문자열 키 감사 이력 조회)에 맞는 인덱스가 없다. `audit_log`는 DDL 21 이후 `entity_ref`로도 조회되는데 인덱스는 `(entity_type, entity_id)`뿐이다.

### 고려한 선택지

1. **DDL 25로 열·유일 제약·인덱스를 추가**(권장).
2. 앱 수준 잠금·JSONB 상태로 해결하고 DDL 변경 없음 — 다중 프로세스·재시작에서 중복·유실 위험, 아키텍처 §6의 "유일 제약" 문구와 불일치.
3. 알림 재시도를 별도 큐 테이블로 분리 — MVP에는 과하다(구성 요소 최소화 원칙, ADR-0157).

### 결정

1. **`notification_log` 재시도**: `attempt_count INTEGER NOT NULL DEFAULT 0`, `next_attempt_at TIMESTAMPTZ`(NULL=즉시 대상), `last_error TEXT`(오류 코드·요약만, 키·구독 값 금지). 발송 대상 판정은 `delivery_status='PENDING' AND (next_attempt_at IS NULL OR next_attempt_at <= now())`이며, 아키텍처의 "QUEUED"는 DDL의 `PENDING`과 같은 뜻으로 쓴다(CHECK 값은 바꾸지 않는다). 실패는 1분·5분·15분 후 재시도하고 3회 실패하면 `FAILED`(앱 규칙).
2. **지연 계획 알림 중복 방지**: 부분 유일 인덱스 `uq_notification_overdue_once ON notification_log(recipient_user_id, related_entity_type, related_entity_id, notification_type) WHERE notification_type = 'WORK_PLAN_OVERDUE'` — 같은 계획에 대해 같은 수신자에게 1건만. 담당자가 재할당되면 새 수신자는 새 1건을 받는다. 기존 행은 모두 이 유형이 없으므로 영향 없음.
3. **동기화 유일 제약**: 부분 유일 인덱스 `uq_work_log_sync_key ON work_log(user_id, crop_cycle_id, log_date, COALESCE(work_code_id, '00000000-0000-0000-0000-000000000000'::uuid), client_temp_id) WHERE client_temp_id IS NOT NULL`. 취소된 행도 같은 키를 점유한다(재전송이 새 행을 만들지 않도록 최초 결과를 돌려주기 위함).
4. **인덱스**: `idx_audit_log_entity_ref ON audit_log(entity_type, entity_ref) WHERE entity_ref IS NOT NULL`, `idx_work_log_cycle_date ON work_log(crop_cycle_id, log_date)`, `idx_work_plan_assignee_date ON work_plan(assignee_id, <예정일 열>)` `[확인 필요: work_plan 예정일 열 이름을 DDL 001과 대조]`, `idx_notification_dispatch ON notification_log(delivery_status, next_attempt_at) WHERE delivery_status = 'PENDING'`.
5. 적용: 임시 스키마(`test_<난수>`)에서 001·004~025 빌드와 TC-DB 케이스(제약 목록 단언)로 검증하고, 운영 `farm_db` public 적용은 Gate 5 별도 승인(ADR-0159·0164와 같은 방식). 적용 전 기존 행이 유일 제약을 위반하면 위반 행을 먼저 보고한다(현재 두 테이블 모두 사용 전이라 0행 예상).

### 결정 이유

- 유일 제약을 DB가 쥐면 다중 프로세스·재시작·재전송에서도 "한 번만"이 지켜지고, 앱 코드는 충돌을 정상 흐름(이미 처리됨)으로 다룰 수 있다.
- 열 3개는 JSONB 우회보다 조회·재시도 판정이 단순하고 마이그레이션 위험이 작다.

### 영향

- DDL 25 초안 추가. WO-211은 이 DDL이 임시 스키마에 있어야 시작한다. WO-204는 DDL 없이도 앱 잠금으로 동작하지만 DDL이 있으면 유일 제약 위반을 멱등 응답으로 변환한다. TC-DB 중 인덱스·제약 목록 단언이 있다면 qa가 기대값을 갱신한다.
- 위험: 부분 유일 인덱스는 `ON CONFLICT` 대상 지정 시 인덱스 조건을 함께 써야 한다(구현 주의).

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 변경 없음
- [x] 데이터 모델 — DDL 25 초안
- [ ] API·화면 문서 — 변경 없음
- [x] 설정·코드 — WO-204·WO-211
- [x] 테스트 — TC-DB 제약 단언

### 검증 방법

임시 스키마에서 001·004~025 빌드 오류 0. 같은 계획 알림 2건 INSERT는 두 번째가 유일 위반, 같은 동기화 키 2건 INSERT는 두 번째가 유일 위반, 취소 행도 키를 점유, 인덱스가 존재하고 `EXPLAIN`에서 작형·일자 조회가 인덱스를 쓴다.

## ADR-0174. crop_cycle_id 순번 채번 범위 — 접두사 전체 기준 전역 순번 수용

- **상태**: Accepted
- **결정일**: 2026-11-20
- **결정자**: 프로젝트 의사결정권자(2026-11-19 "구현 중 승인 사항은 권장안으로 승인" 지시, 구현 총괄 실행자 기록)
- **관련 소스**: `docs/orchestration/results/RESULT-WO-201.md`(설계 공백 1), DDL 001 `crop_cycle`, DDL 20
- **관련 ADR**: ADR-0006, ADR-0050, ADR-0159, ADR-0156
- **대체 ADR**: 없음

### 문맥

`crop_cycle_id`는 전역 기본키인데 `field_code`는 영농경영계정별로 유일(모든 농가의 첫 필지가 A01)해서, 두 농가가 같은 연도·작물·품종·재배방식으로 작형을 만들면 접두사가 같아 PK가 충돌할 수 있다.

### 결정

- 식별자 형식과 DDL은 바꾸지 않는다(ADR-0050 유지). 작형순번(4자리)은 **접두사 전체**(`연도-필지코드-작물-품종-재배방식`)를 기준으로 계정과 무관하게 전역에서 순차 채번하고, 채번은 접두사 단위 advisory lock과 DB 유일 제약으로 직렬화한다. 따라서 순번은 "같은 필지의 n번째"가 아니라 "같은 접두사의 전역 n번째"다.
- 다른 농가의 존재를 순번으로 추측할 수 있는 약한 정보 노출은 MVP에서 수용한다(농가 단위 식별 정보는 응답에 포함되지 않고, 접근 권한은 서버가 판정). 필지코드 전역 유일화나 식별자에 농가 요소 추가는 하지 않는다. 운영 데이터로 충돌·추측 문제가 확인되면 후속 ADR로 재검토한다.

### 영향

- WO-201 구현과 일치. 사용자·화면에는 순번 의미를 "같은 접두사의 번호"로 안내(필요 시 화면 문구).

## ADR-0175. 오프라인 하위 기록(자재·인력·장비) 동기화 멱등 키 — DDL 27

- **상태**: Accepted
- **결정일**: 2026-11-20
- **결정자**: 프로젝트 의사결정권자(2026-11-19 "구현 중 승인 사항은 권장안으로 승인" 지시, 구현 총괄 실행자 기록)
- **관련 소스**: `docs/orchestration/results/RESULT-WO-204.md`(WORK-03-08 부분 PASS)·`RESULT-WO-209.md`, `database/ddl/027_draft_adr0175_usage_sync_key.sql`(초안·미적용)
- **관련 ADR**: ADR-0018, ADR-0148, ADR-0005, ADR-0173
- **대체 ADR**: 없음

### 결정

- `input_usage`, `labor_usage`, `equipment_usage`에 `client_temp_id TEXT`(NULL 허용)를 추가하고, `(work_log_id, client_temp_id)` 부분 유일 인덱스(`client_temp_id IS NOT NULL`)를 둔다. 같은 일지에 같은 임시 ID로 오는 하위 기록 재전송은 최초 결과를 돌려주고(멱등), 취소된 행도 키를 점유한다.
- 동기화 배치(`POST /work-logs/sync`)의 항목은 하위 기록(`materials`·`labor`·`equipment`)을 포함할 수 있다. 일지와 하위 기록은 한 항목의 한 트랜잭션에서 처리하고, 하위 기록 하나가 실패하면 그 항목 전체가 롤백되어 항목 단위 오류가 된다(`SYNC_FAILED`가 아닌 일지는 생성되지 않음). 하위 기록 처리는 각 모듈의 공개 서비스 함수(`create_usage`·`create_labor_usage`·`create_equipment_usage`)와 재고 알림(`notify_after_decrease`)을 호출한다.
- 사진 하위 기록은 별도 업로드 흐름(WO-210, 오프라인 큐)이며 이 ADR의 범위가 아니다.

### 영향

- DDL 27 초안(운영 적용은 Gate 5), WO-204c 구현, DB 테스트 기대값(001·004~027).

## ADR-0176. W2 qa 결함 대응 — 푸시 endpoint 검증, FIELD_WORKER 금액 입력 금지, 일지 취소 시 사진 연쇄, cost_log 조회 인덱스 (DDL 28)

- **상태**: Accepted
- **결정일**: 2026-11-20
- **결정자**: 프로젝트 의사결정권자(2026-11-19 "구현 중 승인 사항은 권장안으로 승인" 지시, 구현 총괄 실행자 기록)
- **관련 소스**: `docs/orchestration/DEFECTS.md` QA-D-041~052, `results/QA-WO-216.md`
- **관련 ADR**: ADR-0054, ADR-0057, ADR-0084, ADR-0086, ADR-0110, ADR-0148, ADR-0173
- **대체 ADR**: 없음

### 결정

1. **푸시 구독 endpoint(QA-D-042)**: `https`만 허용하고 호스트가 루프백·사설·링크 로컬·`localhost`·IP 리터럴이면 400으로 거부한다. 서버는 구독 등록 시 endpoint로 외부 요청을 보내지 않는다(발송 시에만 푸시 서비스로 전송, 발송기는 호스트 검증을 한 번 더 한다). 호스트 허용 목록(FCM·Mozilla·Apple·Windows)은 운영 구성값으로 두되 MVP 기본은 위 차단 규칙이다.
2. **FIELD_WORKER 금액 입력 금지(QA-D-047)**: 현장작업자(FIELD_WORKER만 가진 호출자)가 단가·일당·금액 필드(`unit_price*`, `unit_rate*`, `daily_rate`, `*_amount` 등)를 보내면 `403 PERMISSION_DENIED`(`field_errors`에 필드명)로 거부한다. 금액은 서버가 표준단가·단가표에서 계산한다. 인력 투입의 `worker_id`는 본인(또는 비지정)만 허용하고, 타 담당자 계획을 연결하려는 요청은 거부한다. FARM_OWNER·FARM_MANAGER·ACCOUNT_MANAGER 등 금액 권한자는 기존대로 입력 가능.
3. **`sync_conflict_data`(QA-D-041)**: FIELD_WORKER에게 응답할 때 금액·단가 키를 제거한다(서버 단가·표준일당 노출 금지, ADR-0045 계열 민감 필드 규칙).
4. **충돌 해결 사유(QA-D-044)**: `resolve-conflict`의 `reason`은 선택이다(ADR-0148·API 명세). 사유가 있으면 이력에 남긴다.
5. **일지 취소 시 사진(QA-D-050)**: 작업일지 취소는 연결된 `work_log_photo`를 함께 취소 처리한다(`cancelled_at`, 사유는 일지 취소 사유 승계, 감사). 이후 `GET /files/{file_id}`는 404다.
6. **재고 복구 방식(QA-D-051)**: 일지·투입 취소의 재고 복구는 USAGE_DEDUCTION 행을 0으로 갱신하는 현행 방식을 유지한다(ADR-0054 `수량 갱신`, 사용 1건당 차감 행 1개, 감사에 전후값 기록). API 명세의 "ADJUSTMENT(+)" 표현은 정정 대상이다.
7. **cost_log 조회 인덱스(QA-D-048)**: DDL 28로 `cost_log(source_table, source_id)` 인덱스를 추가한다(투입 정정·취소 연쇄 조회용). 운영 적용은 Gate 5.
8. **푸시 구독 UI 부재(QA-D-052)**: SCR-NOTIF-M-02는 PD-10으로 보류 상태이며 FR-PLAN-06은 프런트에서 Done이 못 될 수 있음을 수용한다.
9. 목록 API 페이지네이션(QA-D-049)은 W5 비기능 단계(WO-504/505)에서 다룬다.

## ADR-0177. W2 게이트(WO-229) 결함 대응 — 사진 업로드 멱등 키, 마감 월 조회, 현장작업자 본인 일지 수정, 하루 환산 시간 권한, 푸시 설정 화면 연결

- **상태**: Accepted
- **결정일**: 2026-11-27
- **결정자**: 프로젝트 의사결정권자(2026-11-19 "구현 중 승인 사항은 권장안으로 승인" 지시, 구현 총괄 실행자 기록)
- **관련 소스**: `docs/orchestration/DEFECTS.md` QA-D-053~063, `results/QA-WO-229.md`
- **관련 ADR**: ADR-0057, ADR-0059, ADR-0148, ADR-0157, ADR-0168, ADR-0173, ADR-0176
- **대체 ADR**: ADR-0176 결정 8(푸시 구독 UI 부재 수용)을 대체한다.

### 결정

1. **사진 업로드 멱등(QA-D-053)**: 사진 업로드 API는 `Idempotency-Key` 헤더를 받는다. 같은 사용자·같은 키의 재전송은 새 파일을 만들지 않고 최초 응답(같은 `file_id`)을 돌려준다(ADR-0157 멱등 키 저장소 재사용). 헤더가 없으면 현행 동작을 유지한다. 오프라인 큐는 사진마다 클라이언트 키를 보낸다.
2. **마감 월 조회(QA-D-056)**: 읽기 전용 `GET /farm-businesses/{id}/close-status?month=YYYY-MM`을 추가한다(마감 여부·시즌 마감 작형). 화면은 409 이전에 비활성·안내를 미리 표시할 수 있다. 판정 규칙은 기존 마감 가드와 같은 코드를 쓴다.
3. **'취소 포함' 조회(QA-D-057)**: 작업일지 목록에 `include_cancelled=true`를 추가한다. 관리자(작업일지 수정 권한자)에게만 허용한다.
4. **현장작업자 본인 일지 수정(QA-D-058)**: FIELD_WORKER는 자기가 작성한 일지를, 배정된 작형에 한해, 월·시즌 마감 전에만 모바일 입력 화면(SCR-WORK-M-01) 정정 모드로 수정할 수 있다. 사유 필수, 감사 기록, 금액 필드 금지(ADR-0176 결정 2). 수정은 낙관적 잠금을 따른다.
5. **하루 환산 시간 설정 권한(QA-D-059)**: 설정 권한은 `LABOR_MANAGE`로 정렬한다(FARM_MANAGER 포함). `ACCOUNT_MANAGE` 요구는 폐기한다.
6. **작업일지 관리자 전용 권한 코드(QA-D-055)**: 신규 코드는 이번에 만들지 않는다. 화면·라우트 가드는 `WORK_LOG_VIEW`+`WORK_PLAN_UPDATE` 대용을 유지하고, 전용 코드는 설계 후속(Permission 매핑표 개정)으로 둔다.
7. **푸시 구독 화면(QA-D-052)**: SCR-NOTIF-M-02를 FR-PLAN-06의 UI로 연결해 구현한다. ADR-0176 결정 8을 대체한다.
8. **공유 파일**: `ApiClient`에 `postForm`·`getBlob`을 추가한다(QA-D-054). Playwright 역할 루프는 느린 케이스에 `test.slow()`를 적용하고 병렬도를 제한한다(QA-D-063).

### 결정 이유

응답 유실 재시도 시 중복 사진, 409 이후에야 마감을 아는 UX, 현장작업자가 오입력을 고칠 수 없는 운영 공백을 줄이고, 이미 만든 멱등 기전(ADR-0157)을 재사용해 새 개념을 늘리지 않는다.

### 영향

백엔드 소규모 변경(사진 업로드·close-status·목록 필터·권한 정렬)과 프런트 공유 클라이언트 변경이 W3 사전 WO(WO-230~232)로 들어간다. DDL 변경은 없다(멱등 키 저장소는 DDL 19). 명세 반영(API v1.26 노트, 화면 명세 본문)은 설계 후속이다.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD(변경 없음)
- [ ] API·화면 문서(후속 노트)
- [x] 설정·코드(WO-230·231)
- [x] 테스트(WO-232·qa)

### 검증 방법

WO-230~232의 케이스와 QA-D-053~059·061·063 해소 확인.

## ADR-0178. W3 구현 중 확정 사항 — 마감 우선 판정, 시즌 마감·재오픈 상태, 입금·판매·비용 보조 열(DDL 29)

- **상태**: Accepted
- **결정일**: 2026-11-29
- **결정자**: 프로젝트 의사결정권자(2026-11-19 "구현 중 승인 사항은 권장안으로 승인" 지시, 구현 총괄 실행자 기록)
- **관련 소스**: `docs/orchestration/results/RESULT-WO-301.md`·`RESULT-WO-304.md`·`RESULT-WO-307.md`·`RESULT-WO-310.md`
- **관련 ADR**: ADR-0010, ADR-0054, ADR-0069, ADR-0070, ADR-0073, ADR-0098, ADR-0102, ADR-0109, ADR-0110, ADR-0176
- **대체 ADR**: 없음

### 결정

1. **마감 우선 판정**: 월 또는 시즌이 마감된 대상에 쓰기가 오면 작형 상태 검사보다 `close_guard`를 먼저 평가해 `409 CLOSED_PERIOD`를 돌려준다(상태 전이 오류 `INVALID_STATE_TRANSITION`보다 우선). 작업일지 등록, 판매 확정, 정산 등록이 대상이며 이후 모든 쓰기 모듈이 같은 순서를 따른다.
2. **시즌 마감 상태**: 시즌 마감은 `SETTLED` 작형만 가능하다(ADR-0010 상태표). 재오픈 승인 시 작형은 `SETTLED`로 복원한다. 요청자≠승인자이고(ADR-0102), SYS_ADMIN은 단독 소유자 경로로 승인할 수 있다(ADR-0109). SYS_ADMIN 승인은 감사 이벤트 `CLOSE_PERIOD_REOPEN_BY_SYS_ADMIN`을 추가로 남긴다.
3. **월 마감 순서 규칙**: "이전 월이 먼저 마감되어야 한다"는 규칙은 해당 농장에 이미 이전 월 마감이 하나라도 있을 때만 적용한다. 최초 마감과 기존 마감 월보다 이른 월의 소급 마감은 허용한다. 이미 마감된 월의 재마감은 `CLOSED_PERIOD`, 중복 재오픈 요청·승인은 `INVALID_STATE_TRANSITION`이다.
4. **월·시즌 마감 권한**: 월 마감·시즌 마감은 모두 FARM_OWNER(권한 시드 기준)다. API 명세의 FARM_MANAGER 월 마감 문구는 정정 대상이다.
5. **DDL 29 초안 항목**(운영 적용은 Gate 5): `payment_log.updated_at`·`updated_by`(낙관적 잠금용 열), `LAND_RENT_COST` 비용 항목 코드 시드, `sales_log.sales_channel_name`(기타 채널 명칭), `cost_log.equipment_code_id`(장비 비용 연결; 현재는 `source_table='equipment_code'`로 대체).
6. **초과 입금**: 입금 합계가 정산금액을 넘는 것을 허용하고 경고(`over_amount`)와 감사 이벤트 `OVERPAYMENT_WARNING`을 남긴다(작업지시서의 '초과 거부' 폐기).
7. **정산 확정 방식**: 정산 등록 API는 `CONFIRMED` 행을 바로 만든다(대기 정산 확정 API 없음). 정산금액은 서버가 `판매금액−수수료−운송비−기타공제`로 계산하며 입력은 읽지 않는다. 판매 취소의 대기 정산 연쇄 취소는 후속 항목으로 둔다.

### 결정 이유

현장에서 마감과 상태 오류가 섞여 사용자에게 잘못된 안내가 나가는 것을 막고, 구현 중 드러난 명세 공백을 보수적 기본값으로 일관되게 고정한다.

### 영향

WO-312(후속 소규모 BE)에서 결정 1을 세 모듈에 반영한다. 결정 5는 DDL 29 초안으로 만들어 임시 스키마에서만 검증한다. API·권한 문서 정정은 설계 후속이다.

### 관련 소스 갱신

- [ ] API·화면 문서(후속 정정)
- [x] 설정·코드(WO-310·312)
- [x] 테스트(qa WO-316)

### 검증 방법

TC-FR-AUTH-21-06·TC-FR-WORK-09-01 통과, WO-316 qa 회귀.

## ADR-0179. W3 프런트 구현 중 확정 사항 — 정산 목록 API, /auth/me 계정 유형

- **상태**: Accepted
- **결정일**: 2026-11-29
- **결정자**: 프로젝트 의사결정권자(2026-11-19 "구현 중 승인 사항은 권장안으로 승인" 지시, 구현 총괄 실행자 자동 승인)
- **관련 소스**: `docs/orchestration/results/RESULT-WO-324.md` §5, `RESULT-WO-323.md` §5, `RESULT-WO-321.md`
- **관련 ADR**: ADR-0059, ADR-0063, ADR-0178

### 문맥
SCR-SETTLE-01·02는 정산 목록·정산별 미수금 표를 요구하나 API에는 `GET /settlements` 가 없어, 화면이 localStorage 임시 대체를 썼다. 또 `/auth/me` 에 계정 유형이 없어 준비 계정을 화면에서 사전 비활성할 수 없다.

### 결정
1. `GET /farm-businesses/{id}/settlements?crop_cycle_id=&status=` 를 추가한다. 권한 SETTLEMENT_VIEW, 응답에 정산금액·입금 합계·미수금(서버 계산) 포함, 현장작업자 금액 비노출 규칙 적용, 취소 정산은 기본 제외(`include_cancelled`). 읽기 전용이라 멱등 키 불필요.
2. `/auth/me` 응답의 농가 소속 항목에 `business_type` 을 추가한다(읽기 전용, 기존 필드 불변).
3. 화면의 localStorage 대체는 두 API 반영 후 제거한다(후속 FE WO).

### 결정 이유
서버 값만 표시한다는 원칙(금액 클라이언트 합산 금지)과 다기기 일관성을 지키기 위함.

### 영향
백엔드 소규모 추가(WO-314), 프런트 registry/로더 교체, API 명세 후속 개정(Core v1.27 대상).

### 관련 소스 갱신
- [ ] API 명세(후속) · [x] 설정·코드(WO-314) · [x] 테스트(WO-314)

### 검증 방법
WO-314 신규 테스트와 qa WO-329에서 SCR-SETTLE-01 실백엔드 E2E 재실행.

## ADR-0158. AI 병해충 조언의 외부 호출 경로 — 제공자(OpenRouter)·모델 설정·폴백·비용/속도 제한·개인정보 마스킹

- **상태**: Accepted (2026-11-19 사용자 지시에 따른 구현 총괄 자동 승인 — 권장안 채택)
- **결정일**: 2026-11-30
- **결정자**: 프로젝트 의사결정권자(2026-11-19 "구현 중 승인 사항은 권장안으로 승인" 지시, 구현 총괄 실행자 자동 승인)
- **관련 소스**:
  - `docs/BUSINESS_MODEL_DECISIONS.md` BMD-0014
  - `docs/DECISIONS.md` ADR-0056, ADR-0103
  - `docs/design/영농경영플랫폼_API명세_MVP-Extended_v1.10.md`(FR-PEST-02/03 엔드포인트)
  - `docs/design/영농경영플랫폼_아키텍처_운영설계서_v1.2.docx` §12
  - `database/ddl/001_create_tables.sql`(`ai_response_log`, `pest_disease_log.ai_response_id`)
- **대체 ADR**: 없음

### 문맥

BMD-0014는 AI 병해충·방제 조언을 "참고용"으로만 허용하고, ADR-0103은 외부로 보내는 항목을 작물·생육단계·병해충 코드·발생정도·발생 월·피해면적 구간으로 제한했다. 그러나 **어떤 제공자를 어떻게 호출하는지**(제공자, 모델 선택 방식, 실패 시 동작, 비용·속도 제한, 전송 직전 검사)는 어느 ADR에도 없다. 아키텍처 설계서 v1.2 §12도 이를 Extended 구현 시 별도 설계로 남겼다. ai-integration-specialist 에이전트 정의는 OpenRouter를 전제로 하지만 그 전제는 ADR이 아니라 에이전트 설정에만 있다. 이 상태로는 외부 호출 코드를 쓸 수 없다(결정은 ADR이 먼저).

### 고려한 선택지

1. **OpenRouter 단일 게이트웨이**: 한 연동으로 여러 모델을 설정만 바꿔 쓸 수 있다. 제공자 장애 시 모델 폴백이 쉽다. 외부 중개자가 하나 더 낀다.
2. **특정 LLM 제공자 직접 연동**: 중개자가 없다. 모델을 바꾸려면 연동을 다시 해야 하고 폴백이 제공자 내부 모델로 한정된다.
3. **자체 호스팅 모델**: 데이터가 밖으로 나가지 않는다. 단일 호스트 운영(아키텍처 §1)과 비용·운영 인력에 맞지 않는다.
4. **MVP에서 외부 호출 제외(스텁만 유지)**: FR-PEST-02는 스텁으로 테스트 가능하나 실제 조언은 제공하지 못한다.

### 결정

1. **제공자**: 선택지 1(OpenRouter). 서버(api)에서만 HTTPS로 호출한다. 키는 `.env`의 `OPENROUTER_API_KEY`로만 주입하고 저장소·브라우저·로그에 노출하지 않는다.
2. **모델**: 코드에 모델명을 하드코딩하지 않고 설정값(`AI_ADVICE_MODEL`, `AI_ADVICE_FALLBACK_MODEL`)으로 외부화한다. **기본 모델과 폴백 모델의 구체 이름은 사용자 결정 필요 `[확인 필요]`**. 선정 기준은 ① 한국어 품질 ② 구조화(JSON) 출력 지원 ③ 요청당 비용 ④ 제공자의 데이터 비보존·비학습 조건이다.
3. **요청 구성(마스킹)**: 서버가 ADR-0103의 허용 항목 6개를 **화이트리스트로 하나씩 직렬화**한다(레코드 객체를 통째로 직렬화하지 않는다). 필지 식별자·좌표·재무·사용자 정보·조치내용·사진·자유 텍스트는 보내지 않는다. 전송 직전에 payload 검사기를 한 번 더 통과시켜(전화번호·주민번호 형태·UUID·좌표 패턴·허용 목록 밖의 키) 하나라도 걸리면 전송을 취소하고 오류로 처리한다. 실제로 보낸 항목만 `ai_response_log.prompt_text`에 남긴다(ADR-0103).
4. **응답 처리**: 응답 형식을 JSON으로 요구한다(요약, 추정 원인 목록, 확인 사항 목록, `confidence_level`). `confidence_level`은 DDL의 `A/B/C` 값으로 변환해 저장한다. 파싱 실패는 1회만 재시도하고 그래도 실패하면 실패 상태로 둔다. 농약·비료의 제품명·성분·용량·희석배율 수치가 응답에 포함되면 `review_status`를 `OFFICIAL_SOURCE_REQUIRED`로 두고 `is_confirmed_value=false`로 표시한다(FR-PEST-03). 면책 문구는 서버 응답에 항상 포함한다(NFR-PEST-01). AI 출력은 확정 진단·처방으로 표시하지 않는다(BMD-0014).
5. **폴백**: 주 모델이 오류·타임아웃이면 폴백 모델로 **1회** 재시도한다. 둘 다 실패하면 병해충 기록은 그대로 저장되고 조언 요청만 실패로 응답한다("지금은 AI 조언을 받을 수 없습니다" 안내, 5xx로 기록 저장까지 막지 않는다). 다른 제공자로의 폴백은 두지 않는다.
6. **비용·속도 제한 `[확인 필요: 값은 제안]`**: 호출 타임아웃 20초, 응답 토큰 상한 설정, 농가당 일 30회·사용자당 분 5회 제한(초과 429), 월 예산 상한 도달 시 호출 차단과 SYS_ADMIN 알림. OpenRouter 키 자체에도 크레딧 한도를 설정한다.
7. **데이터 보존·학습**: 요청에 제공자의 데이터 수집·학습 비허용 옵션을 지정한다 `[확인 필요: 구현 시 OpenRouter 공식 문서로 옵션 이름과 동작 확인]`. 이 호출 기록은 모델 학습에 쓰지 않는다(농가 동의 체계 FR-CONSENT-04 미구현 상태, BMD-0019·ADR-0154).
8. **기록**: `ai_response_log`(feature_code=`PEST_ADVICE`)에 모델 ID·프롬프트 버전을 `referenced_entities`(JSONB)에 함께 저장한다. **DDL 변경은 하지 않는다** `[확인 필요: 컬럼을 따로 두는 쪽을 선호하면 별도 DDL 결정]`.
9. **테스트**: 모든 자동 테스트는 스텁 LLM을 쓰고, 스텁이 받은 요청 본문에 허용 항목 외의 값이 없음을 단언한다(테스트 전략 §4). 실제 OpenRouter 호출은 키 발급 후 수동 점검 1회로 둔다.

### 자동 승인 시 확정한 보수적 기본값 (2026-11-30)
- 모델명: 코드·저장소에 확정하지 않는다. `AI_ADVICE_MODEL`·`AI_ADVICE_FALLBACK_MODEL`이 비어 있거나 `OPENROUTER_API_KEY`가 없으면 외부 호출을 하지 않고 "AI 조언을 받을 수 없습니다"로 응답한다(스텁 모드). 실제 모델 선정은 키 발급 후 운영 점검 때 설정값으로 지정한다(Gate 5).
- 비용·속도 제한은 제안값(20초, 농가당 일 30회·사용자당 분 5회 초과 429, 월 예산 상한 도달 시 차단·SYS_ADMIN 알림)을 그대로 채택한다.
- 학습 비허용 옵션: 구현 시 OpenRouter 공식 문서로 확인해 적용하고 확인 결과를 RESULT에 기록한다. 옵션을 확인하지 못하면 실호출을 활성화하지 않는다.
- `ai_response_log.referenced_entities`(JSONB)에 모델 ID·프롬프트 버전을 저장하고 DDL 변경은 하지 않는다.

### 결정 이유

- 제공자·모델을 설정값으로 두면 모델 교체·폴백이 코드 변경 없이 가능하고, 모델 선정(품질·비용)은 현장 검증 후 바꿀 수 있다.
- 마스킹을 "허용 항목 화이트리스트 + 전송 직전 검사"의 두 겹으로 두면 ADR-0103의 "필지·재무·사용자 정보 미전송"을 코드 수준에서 증명할 수 있다.
- 조언 실패가 병해충 기록 저장을 막지 않게 해야 현장 입력(NFR-WORK-01)이 AI 가용성에 종속되지 않는다.

### 영향

- 외부 서비스 의존과 호출 비용이 생긴다(월 예산 상한으로 제한). 모델 제공자 정책 변경이 응답 품질에 영향을 줄 수 있다.
- 새 환경변수 4개(키, 기본·폴백 모델, 월 예산)와 호출 제한 설정이 필요하다. 가입 위탁 고지(ADR-0156 §4)는 개인정보를 보내지 않으므로 변경하지 않는다(단, 개인정보처리방침 문구 검토는 사용자 몫 `[확인 필요]`).
- 위험: 모델이 확신 있는 어조로 제품명·용량을 말할 수 있다 → 응답 후처리와 FR-PEST-03 표시 규칙으로 완화하고, 면책·신뢰도를 화면에서 상시 표시한다.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD — 변경 없음(FR-PEST-02·03 문장 그대로)
- [ ] 데이터 모델·데이터 사전 — 변경 없음(`referenced_entities` 사용)
- [ ] API·화면 문서 — 변경 없음(응답 필드 `confidence_level`, `review_status`, 면책 문구는 기존 명세)
- [ ] 설정·코드 — 승인 후 구현(WO-403)
- [ ] 테스트 — 스텁 요청 본문 단언 케이스(FR-PEST-02 RULE, NFR-PEST-01) 활용

### 검증 방법

- 스텁 LLM이 받은 요청 본문에 필지·재무·사용자 항목이 없고 허용 항목 6개만 있음을 확인한다(TC-FR-PEST-02 계열).
- 주 모델 실패 시 폴백 1회, 둘 다 실패 시 병해충 기록은 저장되고 조언 요청만 실패 응답임을 확인한다.
- 응답에 `confidence_level`·`review_status`·면책 문구가 항상 있고, 요청자 본인의 검토는 403임을 확인한다.

## ADR-0180. W4(Extended) 발행 시 확정 사항 — Core→Extended 의존 예외, 손실요인 배선, 케이스·명세 차이 처리

- **상태**: Accepted
- **결정일**: 2026-11-30
- **결정자**: 프로젝트 의사결정권자(2026-11-19 "구현 중 승인 사항은 권장안으로 승인" 지시, 구현 총괄 실행자 자동 승인)
- **관련 소스**: `docs/orchestration/results/PPM-W4-issue.md`, `docs/orchestration/wo/W4_ORDER.md`
- **관련 ADR**: ADR-0055, ADR-0078, ADR-0103, ADR-0158, ADR-0176, ADR-0177, ADR-0178

### 문맥
W4 WO 20개 발행 중 PPM이 마스터 플랜에 없던 의존·배선·케이스-명세 차이를 보고했다.

### 결정
1. Core→Extended 의존 예외는 두 건만 허용한다: ① `sales`의 로트 배분 확장점(훅; Extended 모듈이 라우터 로드 시 등록, 훅이 없으면 로트 작형 판매는 422), ② `profit`·`dashboard`의 `loss_factors` 공개 함수 호출(Extended 행이 있을 때만 객체, 없으면 W3 동작 유지). WO-416이 정적으로 검사한다.
2. 손익 `loss_factors` 배선은 WO-407이 맡는다. 순이익에서 다시 차감하지 않는다(ADR-0055).
3. 케이스 대 명세 차이 6건은 WO-416 qa가 정정한다. 기본값: 로트 판매 거부는 422(SALE-03-13)·로트 잔량 초과는 명세 기준 409, 시장위험 HIGH 알림 수신자는 명세 v1.10(FARM_OWNER 포함, RISK-04-10은 qa 정정), 현장작업자의 재해 손실추정액 전송은 403(ADR-0176 §2), 승인 대기 type은 명세 값, 비권한자의 `GET /approvals/pending`은 ADR-0063 항목 4(빈 목록, 403 아님; QA-D-066 해소 — WO-401·406 중 먼저 만지는 WO가 반영).
4. Extended 기록의 마감 기준일은 업무일, Extended 사진 API에 ADR-0177 멱등 헤더 적용, AI 조언 요청의 중복 방지는 업무 중복 보호, ADR-0078 생육 필수 항목은 잠정 상수 한 곳(화면에 '잠정' 표시).
5. WO-403용 환경변수 이름만 `.env.example`에 추가할 수 있다(값·모델명은 Gate 5).
6. (2026-12-03 보완, QA-D-078) `approvals/sources.py`는 W3 때부터 모든 승인 소스 모듈을 import하는 **단일 허용 지점**이다. 따라서 Extended 승인 소스(품질 등급 변경·폐기·AI 조언 검토 등)의 import는 §1의 예외 2건과 별개로 이 파일에 한해 허용된다(WO-416 정적 검사는 이 파일을 제외하고 Core→Extended import 0을 확인한다).
7. (2026-12-03, WO-414) 승인 대기 목록의 폐기 항목 응답 `type` 값은 `STORAGE_DISPOSAL`(Extended API 명세 v1.10 §10)로 한다. ADR-0063 항목 2·Core 명세 v1.26 §18의 `STORAGE_APPROVE`는 내부 소스 키로만 유지하고, 해당 문서 표기는 후속 개정에서 정렬한다(입력 `type` 필터는 두 값 모두 허용). 프런트(WO-425)는 `STORAGE_DISPOSAL`을 쓴다.

### 결정 이유
Core 격리를 유지하면서 W4 병렬도를 확보하고, 명세·ADR이 케이스보다 우선한다는 기존 정정 원칙(WO-316)을 따른다.

### 영향
`sales` 소규모 수정(W3 테스트 1~2건 409→422 사유 기록), 공유 파일 직렬 수정 순서(406→408→403).

### 관련 소스 갱신
- [ ] API 명세(후속) · [x] 설정·코드(W4 WO) · [x] 테스트

### 검증 방법
WO-416(백엔드 독립 검증)·WO-429(W4 게이트).

## ADR-0181. DDL 29 확정 — market_risk_log 농장 열, W3 보강 열·시드 통합

- **상태**: Accepted
- **결정일**: 2026-11-30
- **결정자**: 프로젝트 의사결정권자(2026-11-19 "구현 중 승인 사항은 권장안으로 승인" 지시, 구현 총괄 실행자 자동 승인)
- **관련 소스**: `docs/orchestration/results/RESULT-WO-411.md` §설계 공백, `RESULT-WO-307.md` §5-1, `RESULT-WO-304.md`, `RESULT-WO-301.md`
- **관련 ADR**: ADR-0019, ADR-0054, ADR-0178 §5

### 문맥
`market_risk_log`에는 `farm_business_id`가 없어 작형 없는 기록이 작성자의 모든 농장에 노출될 수 있다(데이터 격리 위험). ADR-0178 §5가 예고한 DDL 29 항목(`payment_log.updated_at/updated_by`, `LAND_RENT_COST` 시드, `sales_log.sales_channel_name`, `cost_log.equipment_code_id`)은 아직 파일이 없다.

### 결정
DDL 29(`database/ddl/029_draft_adr0178_0181.sql`, 초안·임시 스키마 검증, 운영 적용은 Gate 5)에 다음을 담는다.
1. `market_risk_log.farm_business_id UUID REFERENCES farm_business(farm_business_id)` — 작형이 있으면 작형의 농장으로 채우는 백필 후 NOT NULL, 이후 생성 시 필수. 서비스는 이 열 기준으로 조회·알림 수신자를 해석한다.
2. ADR-0178 §5의 네 항목(`payment_log.updated_at TIMESTAMPTZ NOT NULL DEFAULT now()`·`updated_by`, `LAND_RENT_COST` 비용 코드 시드, `sales_log.sales_channel_name`, `cost_log.equipment_code_id`). 기존 파생 방식(감사로그 시각 등)은 DDL 29 적용 후 열 기준으로 교체하되, 그 교체는 별도 WO(회귀 포함)에서 한다. DDL 29 자체는 기존 동작을 바꾸지 않는다.
3. `evidence_photo.description TEXT`(NULL 허용; WO-404 발견 — 재해·재고 증빙 사진 설명을 조회 가능하게 한다). 서비스 반영은 DDL 29 적용 후 별도 후속(현재는 감사 행에만 보존).
4. `inspection_org`·`certificate_no`(품질검사)는 이번에 포함하지 않는다(명세 확정 후 별도 ADR).

### 결정 이유
격리 누락은 권한 모델(ADR-0031)과 충돌하므로 W4 중 즉시 해소해야 한다. 나머지 항목은 이미 합의된 보강이라 한 파일로 묶는다.

### 영향
`market_risk` 서비스의 소유 계정 해석 변경, 테스트 팩토리의 DDL 목록에 029 추가, 운영 적용은 Gate 5.

### 관련 소스 갱신
- [x] 데이터 모델(DDL 29 초안) · [x] 설정·코드(WO-412) · [x] 테스트

### 검증 방법
001·004~029 순서 빌드가 임시 DB에서 성공하고 market_risk 테스트와 전체 회귀가 통과한다.

## ADR-0182. W5 전수 감사 결과 확정 — 정정 PATCH 사유 필수, 현장작업자 본인 기록 규칙, 취소 포함 조회, DDL 29 열 사용

- **상태**: Accepted
- **결정일**: 2026-12-04
- **결정자**: 프로젝트 의사결정권자(2026-11-19 "구현 중 승인 사항은 권장안으로 승인" 지시, 구현 총괄 실행자 자동 승인)
- **관련 소스**: `docs/orchestration/results/QA-WO-501.md`(QA-D-090~096), `RESULT-WO-501.md`
- **관련 ADR**: ADR-0019, ADR-0054, ADR-0057, ADR-0176, ADR-0178 §5, ADR-0181

### 문맥
WO-501(삭제 금지·정정 사유 전수)이 W1~W4 전 라우트를 점검해 물리 삭제 위반은 0건임을 확인했으나, 명세 §0과 엔드포인트 표가 충돌하는 곳과 구현 공백을 찾았다.

### 결정
1. (QA-D-090) `PATCH /lease-contracts/{id}`·`/work-plans/{id}`·`/crop-cycles/{id}`·`/fields/{id}`는 명세 §0(모든 정정은 사유 필수, ADR-0054 패턴 B)을 따라 `reason`을 필수로 한다. 없으면 400 `VALIDATION_FAILED`. 해당 프런트 정정 폼은 사유 입력을 추가한다(별도 FE WO).
2. (QA-D-093) 현장작업자는 자신이 작성한 수확 기록만 정정·취소할 수 있다(ADR-0057·명세 §0). 타인 기록은 403.
3. (QA-D-092) 목록 API의 `include_cancelled=true`는 disaster·growth·harvest·storage-lots·market-risks에서도 W3 패턴(취소 행 포함, 기본 제외)대로 동작한다.
4. (QA-D-091) DDL 29 열(`payment_log.updated_at/updated_by`, `sales_log.sales_channel_name`, `cost_log.equipment_code_id`, `evidence_photo.description`)을 코드가 직접 사용하도록 파생·대체 방식을 교체한다(응답 필드 이름 불변).
5. (QA-D-094) 횡단 FR 태그(`@trace FR-AUTH-25`, `@trace FR-AUTH-05`)를 core/cancel·audit·close_guard와 알림 구독 비활성 라우트에 추가한다(주석만).
6. (QA-D-095·096) 전역 기준정보 취소 권한 범위와 `POST /payments/{id}/cancel`의 멱등 표 등재는 이번 W5에서 변경하지 않고 현행 유지, 설계 후속으로 기록한다.

### 결정 이유
사유·감사·본인 기록 규칙은 권한 모델(ADR-0031)과 회계 정합의 기본이며, 명세 표의 누락이 구현 누락으로 이어지는 것을 막는다.

### 영향
백엔드 소규모 수정(WO-436), 일부 W1·W2 테스트의 PATCH 본문에 `reason` 추가(원문·사유 기록), 프런트 4개 정정 폼 사유 입력(WO-437), API 명세 후속 개정.

### 관련 소스 갱신
- [ ] API 명세(후속) · [x] 설정·코드(WO-436·437) · [x] 테스트

### 검증 방법
WO-501의 strict xfail 15건이 통과로 바뀌고 xfail 표식 제거 후 회귀 감소 0, WO-506 최종 감사.

## ADR-0183. 대시보드 성능(NFR-07·03) 개선 방침 — 읽기 경로 쓰기 제거, 농가 단위 일괄 조회, 인덱스 전용 DDL 30

- **상태**: Accepted
- **결정일**: 2026-12-04
- **결정자**: 프로젝트 의사결정권자(2026-11-19 "구현 중 승인 사항은 권장안으로 승인" 지시, 구현 총괄 실행자 자동 승인)
- **관련 소스**: `docs/orchestration/results/QA-WO-504.md`(QA-D-100·101), `RESULT-WO-504.md`
- **관련 ADR**: ADR-0010, ADR-0055, ADR-0098, ADR-0181

### 문맥
로컬 측정에서 `GET /dashboard/metrics`는 요청 1건이 SQL 3,406문장(그중 `profit_summary` UPSERT 400)을 실행하는 N+1 구조라 p95 60초(타임아웃)로 NFR-07(3초)과 혼합 부하 NFR-03을 만족하지 못했다.

### 결정
1. 대시보드 조회(읽기 경로)는 `profit_summary` 등에 **쓰지 않는다**. 수치는 농가 단위 집계 SQL(작형별 반복 금지, 문장 수는 작형 수와 무관한 상수)로 계산한다. 손익 정의(ADR-0098·0110, 기준 CASH/MANAGEMENT, 보조금 별도, `loss_factors` 참고)와 응답 필드·값은 변경하지 않는다.
2. `profit_summary` 저장은 기존 `GET /crop-cycles/{id}/profit-summary`·`recalculate`(쓰기 시점·명시 재계산)에 한정한다. 대시보드는 저장본에 의존하지 않고 같은 계산식을 집계 SQL로 수행한다(저장본 사용 시 stale 위험).
3. 필요 시 `sales_log`·`cost_log`·`work_plan` 등의 `crop_cycle_id`/기간 조회용 **인덱스만** 추가하는 DDL 30(`030_draft_adr0183_perf_indexes.sql`, `CREATE INDEX IF NOT EXISTS`, 열·제약 변경 금지)을 허용한다. 초안·임시 스키마 검증, 운영 적용은 Gate 5.
4. 재측정은 같은 스크립트(`tests/nfr/perf/run_k6.py --only dashboard,load`)로 하고, 합격 기준(대시보드 p95 3초, 혼합 부하 클래스 p95·오류율<1%)은 약화하지 않는다.
5. QA-D-102(`limit` 무시, 합격 기준 미정의)는 이번 변경 범위가 아니며 프런트가 전체 목록을 전제로 하므로 현행 유지, 설계 후속으로 기록한다.

### 결정 이유
읽기 경로의 쓰기와 N+1은 동시 요청에서 직렬 병목이 되며, 인덱스·집계로 해결 가능한 범위를 먼저 시도한다.

### 영향
`dashboard`·`profit` 모듈 내부 쿼리 변경(응답 동일), 선택적 DDL 30(인덱스), W3 대시보드 테스트 회귀.

### 관련 소스 갱신
- [ ] 데이터 모델(DDL 30 초안, 필요 시) · [x] 설정·코드(WO-438) · [x] 테스트

### 검증 방법
WO-438 후 대시보드·혼합 부하 재측정 통과(WO-504 재호출), 기존 대시보드·손익 단언 불변.

## 신규 ADR 템플릿

아래 블록을 복사하여 다음 ADR을 추가한다.

```markdown
## ADR-NNNN. 제목

- **상태**: Proposed
- **결정일**: YYYY-MM-DD
- **결정자**: 확인 필요
- **관련 소스**:
  - `path/to/source`
- **대체 ADR**: 없음

### 문맥

어떤 문제와 제약 때문에 결정이 필요한지 기록한다.

### 고려한 선택지

1. 선택지 A
2. 선택지 B

### 결정

채택한 방식을 명확하게 기록한다.

### 결정 이유

사업·업무·운영·유지보수 관점의 근거를 기록한다.

### 영향

긍정적 영향, 비용, 위험, 후속 변경을 기록한다.

### 관련 소스 갱신

- [ ] 요구사항 또는 PRD
- [ ] 데이터 모델·데이터 사전
- [ ] API·화면 문서
- [ ] 설정·코드
- [ ] 테스트

### 검증 방법

결정이 관련 소스와 실제 동작에 반영되었는지 확인하는 방법을 기록한다.
```
