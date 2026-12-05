-- PostgreSQL + PostGIS 기반 농작물 데이터 트윈 데이터베이스 스키마
-- 데이터베이스 이름: farm_db
-- 문자셋: UTF-8
--
-- 2026-09-27 전면 재설계: docs/DECISIONS.md ADR-0001~ADR-0052, docs/BUSINESS_MODEL_DECISIONS.md
-- BMD-0001~BMD-0018 기준. PRD v1.13(FR 139 / NFR 25) 대응.
-- BMD-0018(MVP-Core/MVP-Extended 세분화)은 구현 순서에만 관여하므로, 이 스키마는 Wave 구분 없이
-- Core+Extended 전체를 한 번에 설계한다.
--
-- 설계 단계 Task 1 승인 결정 요약(2026-09-27):
--   1) 기준정보 마스터는 도메인별 개별 테이블이 아니라 code_category/code_detail 제네릭 2테이블로 통합
--   2) growth_stage/growth_stage_photo/sensor_device/sensor_data/weather_data 5개 테이블은 유지(미변경)
--   3) alert -> notification_log 로 개칭·확장(기존 컬럼 유지, ADR-0052 컬럼 추가)
--   4) work_plan_history에 reason 컬럼만 추가(재할당 사유, ADR-0051). 별도 신규 테이블 만들지 않음
--   5) harvest_log.quality_grade 컬럼 삭제(quality_test와 중복 소스이므로 제거)
--   6) 비용 코드는 대분류(COST_CATEGORY, 6종)+상세(COST_DETAIL, 14종) 2단 구조로 code_detail에 반영
--
-- [INFERENCE] seedling_log/water_log/drying_log 3개 테이블은 ADR-0046이 "작업유형별 전용 테이블"로
-- 지정했으나 대응하는 단일 FR이 없어(작업일지 공통 FR-WORK-*만 존재) 컬럼 구성은 벼 재배 실무 기준으로
-- 추론했다. 실제 사용 전 현장 검증 필요.
--
-- 2026-09-28 Task 3-A(API 명세) 검증 중 발견된 스키마 공백 보강(addendum):
--   7) material_stock_txn 신설 — FR-MATERIAL-04(자재 구매·입고·재고 관리)를 구현할 테이블이 없었음.
--      inventory_txn과 동일한 이벤트소싱 패턴(잔여재고는 저장 컬럼이 아니라 집계로 계산)
--   8) labor_rate_standard 신설 — FR-LABOR-04(표준 일당 기준 관리)를 구현할 테이블이 없었음.
--      농장별 오버라이드 + 유효기간을 지원, farm_business_id NULL은 플랫폼 공통 기본값(FARM_STARTUP_PREP
--      시뮬레이션용, ADR-0032)
--
-- 2026-09-28 Task 4-A(화면 설계) 검토 중 확인된 사항 (스키마 변경 없음, 문서 참고용):
--   9) ADR-0053 — FR-EQUIP-03(장비비 세부 구성 집계)은 새 컬럼/테이블 없이 code_detail의
--      parent_detail_id 자기참조로 해결한다. EQUIPMENT_COST(ADR-0029, 14개 비용항목 중 하나) 아래에
--      DEPRECIATION_COST/FUEL_COST/REPAIR_COST/INSURANCE_COST/EQUIPMENT_RENTAL_COST 5개 하위
--      code_detail 행을 추가(3단계 깊이). Seed 데이터 작성 시(구현 단계) 반영 필요.
--
-- 2026-09-28 ADR-0054(기록 정정·취소 정책) 반영 addendum:
--  10) farm_business_invitation.status CHECK에 'CANCELLED' 추가 — 초대 발송자가 PENDING 초대를 회수한
--      상태(DECLINED=초대받은 사람의 거절, EXPIRED=시간 만료와 구분). 이미 생성된 DB에는 아래 문으로 반영:
--        ALTER TABLE farm_business_invitation DROP CONSTRAINT farm_business_invitation_status_check;
--        ALTER TABLE farm_business_invitation ADD CONSTRAINT farm_business_invitation_status_check
--            CHECK (status IN ('PENDING', 'ACCEPTED', 'DECLINED', 'EXPIRED', 'CANCELLED'));
--  11) cost_log.allocation_group_id 추가 — 공동비용 배분 1건에서 생성된 행들을 묶어 배분 단위로 재배분
--      (FR-COST-09)하기 위한 식별자. 별도 배분 테이블은 두지 않는다(총액·기준은 각 행에 이미 있음).
--      이미 생성된 DB에는 아래 문으로 반영:
--        ALTER TABLE cost_log ADD COLUMN allocation_group_id UUID;
--        CREATE INDEX idx_cost_log_allocation_group_id ON cost_log(allocation_group_id);
--
-- 2026-09-29 ADR-0054 확장 / ADR-0055 / ADR-0056 반영 addendum (Task 3-B Extended API 검토 결과):
--  12) observation_photo 신설 — 생육조사·병해충 기록의 사진(FR-GROW-01, FR-PEST-01). 두 대상 중 정확히 하나만 연결
--  13) pest_disease_log.severity_level CHECK(LOW/MEDIUM/HIGH)
--  14) quality_test.whole_grain_rate(완전미율, FR-QUAL-01)
--  15) quality_test_history: 등급구분·변경 전후 등급 FK·사유·승인상태·승인자·승인일시(FR-QUAL-04 변경요청→승인)
--  16) inventory_txn: counterpart_storage_lot_id(TRANSFER 상대 로트), approval_status(DISPOSAL 전용 승인상태),
--      related_sales_log_id(로트 배분판매 출고·취소 복원과 판매 건 연결, sales_log가 뒤에 생성되어 FK는 ALTER로 추가)
--  17) sales_log.quality_grade_detail_id(품질등급별 판매단가, ADR-0013/ADR-0055)
--  18) data_source_registry.review_status, market_risk_log.price_source_id, weather_data.source_id(외부데이터 추적)
--      이미 생성된 DB에는 12)~18)의 추가분(신규 테이블·컬럼·제약·인덱스)을 각각 CREATE TABLE / ALTER TABLE ... ADD
--      COLUMN / ADD CONSTRAINT / CREATE INDEX로 적용한다. 기존 컬럼 변경·삭제는 없다.
--
-- 2026-09-30 ADR-0057(행 단위 CRUD·취소 규칙) 반영 addendum — DDL 3:
--  19) 상태·비활성 컬럼이 없는 13개 테이블에 취소 표시 컬럼 추가: crop_master, field, field_lease_contract,
--      work_log, cost_log, harvest_log, payment_log, growth_observation, pest_disease_log, disaster_log,
--      quality_test, storage_lot, market_risk_log.
--      cancelled_at TIMESTAMPTZ / cancelled_by UUID(app_user FK) / cancel_reason TEXT +
--      CHECK chk_<테이블>_cancel_reason (cancelled_at IS NULL OR cancel_reason IS NOT NULL — 취소 시 사유 필수).
--      이미 생성된 DB에는 테이블마다 ALTER TABLE ... ADD COLUMN(3개) + ADD CONSTRAINT로 적용한다. 기존 컬럼 변경·삭제 없음.


CREATE DATABASE farm_db
    WITH ENCODING = 'UTF8'
    LC_COLLATE = 'ko_KR.UTF-8'
    LC_CTYPE = 'ko_KR.UTF-8'
    TEMPLATE = template0;

\connect farm_db

GRANT CONNECT ON DATABASE farm_db TO farm_app_user;
GRANT CREATE, TEMPORARY ON DATABASE farm_db TO farm_db_admin;

CREATE SCHEMA IF NOT EXISTS public;
GRANT USAGE ON SCHEMA public TO farm_app_user;
GRANT ALL PRIVILEGES ON SCHEMA public TO farm_db_admin;
GRANT USAGE, CREATE ON SCHEMA public TO farm_db_admin;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO farm_db_admin;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO farm_db_admin;

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION postgis;
CREATE EXTENSION postgis_topology;


-- =========================================================================
-- 0. 공통: 사용자 · 영농경영계정 · 권한 · 인증 · 감사 · 외부데이터 정책
--    (ADR-0002, ADR-0007, ADR-0019, ADR-0020, ADR-0030, ADR-0031, ADR-0040,
--     ADR-0041, ADR-0044, BMD-0015, BMD-0016, BMD-0017)
-- =========================================================================

-- 사용자 테이블 [유지] (ADR-0007: primary_role_code는 대표 역할 표시용, 실제 권한은 user_farm_role에서 판단)
CREATE TABLE app_user (
    user_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    username TEXT NOT NULL,
    phone_number TEXT NOT NULL UNIQUE,
    email TEXT,
    password_hash TEXT NOT NULL,
    primary_role_code TEXT NOT NULL DEFAULT 'FARM_OWNER'
        CHECK (primary_role_code IN ('SYS_ADMIN', 'FARM_OWNER', 'FARM_MANAGER', 'FIELD_WORKER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'CONSULTANT')),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL
);

-- [신설] 영농경영계정 (ADR-0030: farm을 대체. 5개 유형, 외부식별정보는 verification 테이블에서만 취급)
CREATE TABLE farm_business (
    farm_business_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    business_name TEXT NOT NULL,
    business_type TEXT NOT NULL
        CHECK (business_type IN ('INDIVIDUAL_FARMER', 'INDIVIDUAL_BUSINESS_FARMER', 'CORPORATE_FARM', 'JOINT_FARMING_ORG', 'FARM_STARTUP_PREP')),
    representative_name TEXT,
    location geography(Point, 4326),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL
);

-- [신설] 영농경영계정 자격 검증 이력 (ADR-0030/ADR-0031: 외부식별정보는 검증 전용으로만 저장, BMD-0016: 비법인조직 수동승인)
CREATE TABLE farm_business_verification (
    verification_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    farm_business_id UUID NOT NULL REFERENCES farm_business(farm_business_id) ON DELETE CASCADE,
    verification_type TEXT NOT NULL
        CHECK (verification_type IN ('FARM_BUSINESS_REG_NO', 'BUSINESS_REG_NO', 'CORP_REG_NO', 'RESIDENT_ID', 'SELF_DECLARATION')),
    external_id_value_masked TEXT,
    verification_status TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (verification_status IN ('PENDING', 'APPROVED', 'REJECTED')),
    verified_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    verified_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- [신설] 사용자-영농경영계정 N:M 소속 (ADR-0030: 한 사용자가 여러 계정에 소속 가능)
CREATE TABLE user_farm_business (
    user_farm_business_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES app_user(user_id) ON DELETE CASCADE,
    farm_business_id UUID NOT NULL REFERENCES farm_business(farm_business_id) ON DELETE CASCADE,
    joined_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('INVITED', 'ACTIVE', 'REMOVED')),
    UNIQUE (user_id, farm_business_id)
);

-- [신설] 소속 초대 절차 (ADR-0030, FR-AUTH-11: 초대-수락)
CREATE TABLE farm_business_invitation (
    invitation_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    farm_business_id UUID NOT NULL REFERENCES farm_business(farm_business_id) ON DELETE CASCADE,
    invited_phone_number TEXT,
    invited_role_code TEXT NOT NULL,
    invited_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    status TEXT NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'ACCEPTED', 'DECLINED', 'EXPIRED', 'CANCELLED')), -- CANCELLED: 발송자 회수(ADR-0054, 2026-09-28)
    invited_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL DEFAULT (now() + interval '6 days'), -- 만료 시각, 발송 후 6일(ADR-0072, DDL 6). 서버가 invited_at + 6일로 설정
    responded_at TIMESTAMPTZ
);

-- [신설] 역할×계정 배정 (구 user_role 대체, ADR-0030/ADR-0031: 역할×영농경영계정 범위로 권한 판단)
CREATE TABLE user_farm_role (
    user_farm_role_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES app_user(user_id) ON DELETE CASCADE,
    farm_business_id UUID NOT NULL REFERENCES farm_business(farm_business_id) ON DELETE CASCADE,
    role_code TEXT NOT NULL
        CHECK (role_code IN ('SYS_ADMIN', 'FARM_OWNER', 'FARM_MANAGER', 'FIELD_WORKER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'CONSULTANT')),
    granted_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    granted_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    revoked_at TIMESTAMPTZ,
    revoked_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    UNIQUE (user_id, farm_business_id, role_code)
);

-- [신설] Permission 코드 마스터 (ADR-0040: {도메인코드}_{동작} 명명규칙, 목록은 설계 Step 2에서 채움)
CREATE TABLE permission (
    permission_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    permission_code TEXT NOT NULL UNIQUE,
    domain_code TEXT NOT NULL,
    action_code TEXT NOT NULL,
    description TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- [신설] 역할-권한 매핑 (ADR-0031)
CREATE TABLE role_permission (
    role_permission_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    role_code TEXT NOT NULL,
    permission_id UUID NOT NULL REFERENCES permission(permission_id) ON DELETE CASCADE,
    UNIQUE (role_code, permission_id)
);

-- [신설] 역할-Data Scope 매핑 (ADR-0041: 5종)
CREATE TABLE role_data_scope (
    role_data_scope_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    role_code TEXT NOT NULL,
    data_scope_code TEXT NOT NULL
        CHECK (data_scope_code IN ('ALL_FARM', 'ASSIGNED_FIELDS', 'SALES_DATA', 'FINANCIAL_DATA', 'READ_ONLY')),
    UNIQUE (role_code, data_scope_code)
);

-- JWT Refresh Token 저장소 [유지] (ADR-0020, ADR-0081: 해시만 저장, 회전·재사용 감지)
CREATE TABLE auth_refresh_token (
    refresh_token_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES app_user(user_id) ON DELETE CASCADE,
    token_hash TEXT NOT NULL UNIQUE,          -- SHA-256 해시. 평문 저장 금지
    family_id UUID NOT NULL,                  -- 회전 계보. 재사용 감지 시 같은 family 전체 폐기
    issued_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL,          -- 발급 후 14일
    used_at TIMESTAMPTZ,                      -- 회전(사용) 시각. 두 번째 사용이면 재사용 감지
    revoked_at TIMESTAMPTZ,
    revoke_reason TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_auth_refresh_token_user ON auth_refresh_token(user_id);
CREATE INDEX idx_auth_refresh_token_family ON auth_refresh_token(family_id);

-- 접속기록 [유지] (ADR-0020, ADR-0081·0082·0089·0091·0092). 3년 경과 물리 삭제 원칙(ADR-0089), 삭제 실행은 잠정 보류
CREATE TABLE access_log (
    access_log_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    login_identifier TEXT,                    -- 실패 시 입력한 사용자 ID(존재하지 않는 ID 포함, 길이 제한 후 저장). 휴대폰번호 저장 안 함(ADR-0090)
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    client_ip INET,
    action_code TEXT NOT NULL CHECK (action_code IN (
        'LOGIN_SUCCESS', 'LOGIN_FAILED', 'LOGOUT', 'REFRESH_REUSED', 'ACCOUNT_LOCKED',   -- ADR-0081
        'ACCOUNT_UNLOCKED', 'PASSWORD_TEMP_ISSUED',                                      -- ADR-0091
        'SIGNUP_COMPLETED', 'OTP_SENT', 'OTP_FAILED'                                     -- ADR-0092·0093
    )),
    detail TEXT
);
CREATE INDEX idx_access_log_user_time ON access_log(user_id, occurred_at);

-- 감사로그 [유지] (ADR-0018, ADR-0020: 승인행위 + 주요 수정 전/후 값. FR-AUTH-14 외부식별정보 조회이력도 이 테이블에 entity_type='EXTERNAL_ID_VIEW'로 기록)
CREATE TABLE audit_log (
    audit_log_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    entity_type TEXT NOT NULL,
    entity_id UUID NOT NULL,
    action_type TEXT NOT NULL,
    before_value JSONB,
    after_value JSONB,
    reason TEXT,
    performed_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    performed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    actor_role TEXT -- ADR-0060 DDL 4: 감사 필드 행위자 역할(NULL 허용, ADR-0058)
);

-- 외부 공공데이터 소스 레지스트리 [유지] (ADR-0002)
CREATE TABLE data_source_registry (
    source_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    source_org TEXT NOT NULL,
    source_name TEXT NOT NULL,
    source_url TEXT,
    license_type TEXT,
    usage_scope TEXT,
    checked_at DATE,
    restriction_note TEXT,
    review_status TEXT NOT NULL DEFAULT 'PENDING_REVIEW'
        CHECK (review_status IN ('PENDING_REVIEW', 'RESTRICTED_USE', 'APPROVED', 'PROHIBITED')), -- ADR-0056/ADR-0002: RESTRICTED_USE=개발·제한 활용만 가능
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 농가 데이터 이용 정책 [구조변경: farm_id -> farm_business_id] (BMD-0015)
CREATE TABLE farm_data_policy (
    policy_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    farm_business_id UUID NOT NULL REFERENCES farm_business(farm_business_id) ON DELETE CASCADE,
    data_use_scope TEXT NOT NULL DEFAULT 'FARM_ONLY'
        CHECK (data_use_scope IN ('FARM_ONLY', 'ANONYMOUS_STATISTICS_OPT_IN')),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL
);

-- 익명통계·농가간 비교 활용 동의 이력 [구조변경: farm_id -> farm_business_id, consent_type에 AI_TRAINING 추가 여지] (BMD-0015, FR-CONSENT-04(POST-MVP))
CREATE TABLE consent_log (
    consent_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    farm_business_id UUID NOT NULL REFERENCES farm_business(farm_business_id) ON DELETE CASCADE,
    consent_type TEXT NOT NULL, -- 'ANONYMOUS_STATISTICS' | 'AI_TRAINING'(POST-MVP)
    granted_at TIMESTAMPTZ,
    revoked_at TIMESTAMPTZ,
    granted_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL
);


-- =========================================================================
-- 1. 기준정보 · 공간 관리 (DOM-01 기준정보, DOM-02 농장·필지)
--    (ADR-0006, ADR-0013, ADR-0017, ADR-0027, ADR-0028, ADR-0029, ADR-0033,
--     ADR-0034, ADR-0035, ADR-0036, ADR-0038, ADR-0039, ADR-0047, ADR-0048,
--     ADR-0050)
-- =========================================================================

-- [신설] 기준정보 대분류 마스터 (ADR-0027/0033: "모든 기준정보"를 대분류+상세로 분리 — 제네릭 2테이블로 통합, 2026-09-27 승인)
-- category_group 값(초기 Seed 대상): CROP_CATEGORY, COST_CATEGORY, UNIT_TYPE, WORK_AREA, GROWTH_STAGE,
--   MATERIAL_TYPE, EQUIPMENT_TYPE, PEST_TYPE, DISASTER_TYPE, QUALITY_GRADE_SYSTEM
CREATE TABLE code_category (
    category_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    category_group TEXT NOT NULL,
    category_code TEXT NOT NULL,
    category_name TEXT NOT NULL,
    description TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (category_group, category_code)
);

-- [신설] 기준정보 상세코드 마스터 (FR-MASTER-05: 불변식별자+표시명 이력, FR-MASTER-06: 대분류 1:N 참조)
-- parent_detail_id: 대분류/상세 2단계 그룹(자재·장비·병해충·재해·품질등급·비용)에서 상세가 대분류를 가리킬 때 사용.
-- 1단계 그룹(작물대분류·단위·작업영역·생육단계)은 parent_detail_id를 NULL로 두고 category_id만 참조.
CREATE TABLE code_detail (
    detail_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    category_id UUID NOT NULL REFERENCES code_category(category_id) ON DELETE RESTRICT,
    parent_detail_id UUID REFERENCES code_detail(detail_id) ON DELETE RESTRICT,
    detail_code TEXT NOT NULL,
    detail_name TEXT NOT NULL,
    confidence_level TEXT CHECK (confidence_level IN ('A', 'B', 'C')),
    review_status TEXT NOT NULL DEFAULT 'DRAFT'
        CHECK (review_status IN ('DRAFT', 'REVIEWED', 'APPROVED', 'DEPRECATED')),
    extra_data JSONB,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (category_id, detail_code)
);

-- 필지 정보 [구조변경: field_code/ownership_type 추가, farm_id -> farm_business_id] (ADR-0050, FR-FIELD-04, ADR-0030)
CREATE TABLE field (
    field_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    farm_business_id UUID REFERENCES farm_business(farm_business_id) ON DELETE SET NULL,
    owner_id UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    field_code TEXT NOT NULL, -- ADR-0050: 농장 내 유일한 짧은 필지코드, crop_cycle_id 구성에 사용
    name TEXT NOT NULL,
    location geometry(Polygon, 4326),
    area_m2 NUMERIC,
    soil_type TEXT,
    irrigation_type TEXT,
    ownership_type TEXT CHECK (ownership_type IN ('OWNED', 'LEASED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    UNIQUE (farm_business_id, field_code),
    -- ADR-0057 취소 표시(행 단위 취소 D): 취소된 행은 모든 집계에서 제외
    cancelled_at TIMESTAMPTZ,
    cancelled_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    cancel_reason TEXT,
    CONSTRAINT chk_field_cancel_reason CHECK (cancelled_at IS NULL OR cancel_reason IS NOT NULL)
);

-- [신설] 필지 임대차 계약 이력 (FR-FIELD-04: 필지당 여러 건, 소유형태/계약정보 변경이 과거 작형에 영향 없음)
CREATE TABLE field_lease_contract (
    lease_contract_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    field_id UUID NOT NULL REFERENCES field(field_id) ON DELETE CASCADE,
    lessor_name TEXT,
    contract_start_date DATE,
    contract_end_date DATE,
    rent_amount NUMERIC,
    is_renewed BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    -- ADR-0057 취소 표시(행 단위 취소 D): 취소된 행은 모든 집계에서 제외
    cancelled_at TIMESTAMPTZ,
    cancelled_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    cancel_reason TEXT,
    CONSTRAINT chk_field_lease_contract_cancel_reason CHECK (cancelled_at IS NULL OR cancel_reason IS NOT NULL)
);

-- 작물 마스터 [구조변경: category_detail_id FK 추가] (ADR-0017/0027/0033/0034: 5개 작물 코드)
CREATE TABLE crop_master (
    crop_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    crop_code TEXT NOT NULL UNIQUE,
    category_detail_id UUID REFERENCES code_detail(detail_id) ON DELETE SET NULL, -- code_category='CROP_CATEGORY'
    name TEXT NOT NULL,
    description TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    -- ADR-0057 취소 표시(행 단위 취소 D): 취소된 행은 모든 집계에서 제외
    cancelled_at TIMESTAMPTZ,
    cancelled_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    cancel_reason TEXT,
    CONSTRAINT chk_crop_master_cancel_reason CHECK (cancelled_at IS NULL OR cancel_reason IS NOT NULL)
);

-- 품종 마스터 [유지] (ADR-0006: confidence_level/review_status로 미확정 값 표시)
CREATE TABLE crop_variety (
    variety_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    crop_id UUID NOT NULL REFERENCES crop_master(crop_id) ON DELETE CASCADE,
    variety_code TEXT NOT NULL,
    variety_name TEXT NOT NULL,
    confidence_level TEXT CHECK (confidence_level IN ('A', 'B', 'C')),
    review_status TEXT NOT NULL DEFAULT 'DRAFT'
        CHECK (review_status IN ('DRAFT', 'REVIEWED', 'APPROVED', 'DEPRECATED')),
    attributes JSONB,
    source_note TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (crop_id, variety_code)
);

-- 표준 작업코드 [구조변경: work_area_detail_id 추가, growth_stage_code -> growth_stage_detail_id FK 전환] (ADR-0004, ADR-0028, ADR-0047)
CREATE TABLE work_code (
    work_code_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    work_code TEXT NOT NULL UNIQUE,
    work_area_detail_id UUID REFERENCES code_detail(detail_id) ON DELETE SET NULL, -- code_category='WORK_AREA', 15종
    crop_id UUID REFERENCES crop_master(crop_id) ON DELETE SET NULL,
    work_name TEXT NOT NULL,
    description TEXT,
    growth_stage_detail_id UUID REFERENCES code_detail(detail_id) ON DELETE SET NULL, -- code_category='GROWTH_STAGE', 10종
    default_validation JSONB,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);


-- =========================================================================
-- 2. 계획·현장 실행 (DOM-03 작형, DOM-04 작업계획, DOM-05 작업일지, DOM-06~08 자재/인력/장비)
--    (ADR-0004, ADR-0005, ADR-0006, ADR-0010, ADR-0012, ADR-0018, ADR-0027,
--     ADR-0035, ADR-0036, ADR-0042, ADR-0046, ADR-0050, ADR-0051)
-- =========================================================================

-- 작형(crop_cycle) [구조변경: PK를 문자열 식별자로 전환(ADR-0050), 목표수확량/목표수익 추가(ADR-0042/FR-CYCLE-07)]
CREATE TABLE crop_cycle (
    crop_cycle_id TEXT PRIMARY KEY, -- ADR-0050: {재배연도}-{필지코드}-{작물코드}-{품종코드}-{재배방식코드}-{작형순번 4자리}, 애플리케이션에서 생성, 불변
    farm_business_id UUID REFERENCES farm_business(farm_business_id) ON DELETE SET NULL,
    field_id UUID NOT NULL REFERENCES field(field_id) ON DELETE CASCADE,
    plot_code TEXT,
    season_year INTEGER NOT NULL,
    crop_id UUID NOT NULL REFERENCES crop_master(crop_id) ON DELETE RESTRICT,
    variety_id UUID REFERENCES crop_variety(variety_id) ON DELETE SET NULL,
    cultivation_type TEXT NOT NULL, -- TRANSPLANT_GENERAL/TRANSPLANT_ECO/DIRECT_DRY/DIRECT_WET (ADR-0049/0050)
    cycle_seq INTEGER NOT NULL DEFAULT 1,
    cultivation_area_m2 NUMERIC,
    status TEXT NOT NULL DEFAULT 'PLANNED'
        CHECK (status IN ('PLANNED', 'IN_PROGRESS', 'HARVESTED', 'SETTLED', 'CLOSED', 'CANCELLED', 'FAILED')),
    planned_start_date DATE,
    actual_start_date DATE,
    end_date DATE,
    target_harvest_qty NUMERIC,     -- ADR-0042/FR-CYCLE-07: 계획 확정 전까지 수정 가능
    target_revenue_amount NUMERIC,  -- ADR-0042/FR-CYCLE-07
    extra_data JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    UNIQUE (season_year, field_id, crop_id, variety_id, cultivation_type, cycle_seq)
);

-- 작형 상태 전이 이력 [구조변경: crop_cycle_id FK 타입] (ADR-0010, ADR-0050)
CREATE TABLE crop_cycle_history (
    history_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    crop_cycle_id TEXT NOT NULL REFERENCES crop_cycle(crop_cycle_id) ON DELETE CASCADE,
    previous_status TEXT,
    new_status TEXT NOT NULL,
    reason TEXT,
    changed_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 작형별 작업계획 [구조변경: crop_cycle_id FK 타입] (ADR-0004, ADR-0050)
CREATE TABLE work_plan (
    work_plan_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    crop_cycle_id TEXT NOT NULL REFERENCES crop_cycle(crop_cycle_id) ON DELETE CASCADE,
    work_code_id UUID NOT NULL REFERENCES work_code(work_code_id) ON DELETE RESTRICT,
    planned_date DATE NOT NULL,
    target_quantity NUMERIC,
    target_unit TEXT,
    expected_cost_amount NUMERIC,
    assignee_id UUID REFERENCES app_user(user_id) ON DELETE SET NULL, -- ADR-0051: 재할당 시 이 컬럼만 갱신, work_plan_history에 이력 기록
    status TEXT NOT NULL DEFAULT 'PLANNED'
        CHECK (status IN ('PLANNED', 'IN_PROGRESS', 'COMPLETED', 'DELAYED', 'CANCELLED')),
    last_notified_at TIMESTAMPTZ, -- [RECOMMENDATION] ADR-0052 미진행 알림 중복 발송 방지용, 선택적 사용
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL
);

-- 작업계획 변경 이력 [구조변경: reason 컬럼 추가] (ADR-0004, ADR-0051: 재할당 사유 기록에 재사용, 신규 테이블 만들지 않음)
CREATE TABLE work_plan_history (
    history_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    work_plan_id UUID NOT NULL REFERENCES work_plan(work_plan_id) ON DELETE CASCADE,
    changed_field TEXT NOT NULL, -- 'assignee_id' 값이면 재할당 이력(ADR-0051)
    before_value TEXT,
    after_value TEXT,
    reason TEXT,
    changed_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 실제 작업일지 [구조변경: crop_cycle_id FK 타입] (ADR-0004/0006, ADR-0018, ADR-0050)
CREATE TABLE work_log (
    work_log_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    crop_cycle_id TEXT NOT NULL REFERENCES crop_cycle(crop_cycle_id) ON DELETE CASCADE,
    work_plan_id UUID REFERENCES work_plan(work_plan_id) ON DELETE SET NULL,
    work_code_id UUID REFERENCES work_code(work_code_id) ON DELETE SET NULL,
    user_id UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    log_date DATE NOT NULL,
    is_exception_work BOOLEAN NOT NULL DEFAULT FALSE,
    category TEXT,
    details TEXT,
    client_temp_id TEXT,
    sync_status TEXT NOT NULL DEFAULT 'SYNCED'
        CHECK (sync_status IN ('LOCAL_SAVED', 'SYNC_PENDING', 'SYNCED', 'SYNC_FAILED')),
    extra_data JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    -- ADR-0057 취소 표시(행 단위 취소 D): 취소된 행은 모든 집계에서 제외
    cancelled_at TIMESTAMPTZ,
    cancelled_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    cancel_reason TEXT,
    CONSTRAINT chk_work_log_cancel_reason CHECK (cancelled_at IS NULL OR cancel_reason IS NOT NULL)
);

-- [신설] 작업일지 정정이력 (ADR-0045: PC 수정 시 변경 전/후 값·수정자·수정일시·수정사유 기록, 마감 전에만 발생)
CREATE TABLE work_log_history (
    history_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    work_log_id UUID NOT NULL REFERENCES work_log(work_log_id) ON DELETE CASCADE,
    changed_field TEXT NOT NULL,
    before_value TEXT,
    after_value TEXT,
    change_reason TEXT NOT NULL,
    changed_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 영농작업 사진 첨부 [유지]
CREATE TABLE work_log_photo (
    photo_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    work_log_id UUID REFERENCES work_log(work_log_id) ON DELETE CASCADE,
    user_id UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    file_url TEXT NOT NULL,
    description TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL
);

-- 자재 투입 사건 (공통 원본) [유지] (ADR-0005)
CREATE TABLE input_usage (
    input_usage_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    work_log_id UUID NOT NULL REFERENCES work_log(work_log_id) ON DELETE CASCADE,
    material_type TEXT NOT NULL CHECK (material_type IN ('FERTILIZER', 'PESTICIDE', 'SEED', 'OTHER')),
    quantity NUMERIC,
    unit TEXT,
    unit_price_type TEXT NOT NULL DEFAULT 'ACTUAL' CHECK (unit_price_type IN ('ACTUAL', 'STANDARD')),
    unit_price_amount NUMERIC,
    total_cost_amount NUMERIC,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 자재 상세 [구조변경: material_detail_code_id FK 추가] (ADR-0005, ADR-0027/0035: 상세코드 승격 전까지는 NULL 허용)
CREATE TABLE material_detail (
    material_detail_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    input_usage_id UUID NOT NULL REFERENCES input_usage(input_usage_id) ON DELETE CASCADE,
    material_name TEXT NOT NULL,
    material_code TEXT,
    material_detail_code_id UUID REFERENCES code_detail(detail_id) ON DELETE SET NULL, -- code_category='MATERIAL_TYPE'
    extra_data JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 비료 상세 [유지]
CREATE TABLE fertilizer_detail (
    material_detail_id UUID PRIMARY KEY REFERENCES material_detail(material_detail_id) ON DELETE CASCADE,
    npk_ratio TEXT,
    application_method TEXT,
    application_amount_per_area NUMERIC
);

-- 농약 상세 [유지]
CREATE TABLE pesticide_detail (
    material_detail_id UUID PRIMARY KEY REFERENCES material_detail(material_detail_id) ON DELETE CASCADE,
    target_pest TEXT,
    active_ingredient TEXT,
    phi_days INTEGER,
    dilution_ratio TEXT
);

-- [신설] 자재 구매·입고·재고 이벤트 (FR-MATERIAL-04, Task 3-A addendum, 2026-09-28)
-- inventory_txn과 동일한 이벤트소싱 패턴: 잔여재고는 저장 컬럼이 아니라 SUM(txn_qty)로 매번 계산한다.
CREATE TABLE material_stock_txn (
    stock_txn_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    farm_business_id UUID NOT NULL REFERENCES farm_business(farm_business_id) ON DELETE CASCADE,
    material_detail_code_id UUID REFERENCES code_detail(detail_id) ON DELETE SET NULL, -- code_category='MATERIAL_TYPE', 상세코드 승격 전에는 NULL 허용
    material_name TEXT NOT NULL, -- material_detail과 동일하게 상세코드 미승격 자재의 자유텍스트명 허용
    txn_type TEXT NOT NULL CHECK (txn_type IN ('PURCHASE', 'INBOUND', 'USAGE_DEDUCTION', 'ADJUSTMENT', 'DISPOSAL')),
    txn_qty NUMERIC NOT NULL, -- 입고/구매는 양수, 사용차감/폐기는 음수
    unit TEXT,
    unit_price_amount NUMERIC,
    txn_date DATE NOT NULL,
    related_input_usage_id UUID REFERENCES input_usage(input_usage_id) ON DELETE SET NULL, -- USAGE_DEDUCTION 시 연결(work_log 자재 사용 기록과 매칭)
    note TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL
);

-- 인력 투입 사건 [유지] (ADR-0005, ADR-0012/BMD-0013: 현금기준/경영원가기준 이중 산출)
CREATE TABLE labor_usage (
    labor_usage_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    work_log_id UUID NOT NULL REFERENCES work_log(work_log_id) ON DELETE CASCADE,
    worker_id UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    labor_type TEXT NOT NULL CHECK (labor_type IN ('SELF', 'FAMILY', 'HIRED', 'CONTRACTED')),
    paid_yn BOOLEAN NOT NULL DEFAULT TRUE,
    work_hours NUMERIC,
    work_days NUMERIC,
    unit_rate_amount NUMERIC,
    cash_cost_amount NUMERIC NOT NULL DEFAULT 0,
    management_cost_amount NUMERIC,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- [신설] 인력 표준단가 마스터 (FR-LABOR-04, Task 3-A addendum, 2026-09-28)
-- farm_business_id가 NULL이면 플랫폼 공통 기본값(FARM_STARTUP_PREP 시뮬레이션용, ADR-0032). 농장별 오버라이드는
-- farm_business_id를 채워 별도 행으로 등록하고, 유효기간(effective_start_date~end_date)으로 단가 변경 이력을 관리한다.
CREATE TABLE labor_rate_standard (
    labor_rate_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    farm_business_id UUID REFERENCES farm_business(farm_business_id) ON DELETE CASCADE,
    labor_type TEXT NOT NULL CHECK (labor_type IN ('SELF', 'FAMILY', 'HIRED', 'CONTRACTED')),
    standard_daily_rate NUMERIC NOT NULL,
    effective_start_date DATE NOT NULL,
    effective_end_date DATE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    UNIQUE (farm_business_id, labor_type, effective_start_date)
);

-- 장비 사용 사건 [구조변경: equipment_code_id FK 추가] (ADR-0005, ADR-0012, ADR-0036: 7종 상세)
CREATE TABLE equipment_usage (
    equipment_usage_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    work_log_id UUID NOT NULL REFERENCES work_log(work_log_id) ON DELETE CASCADE,
    equipment_name TEXT NOT NULL,
    equipment_code_id UUID REFERENCES code_detail(detail_id) ON DELETE SET NULL, -- code_category='EQUIPMENT_TYPE'
    ownership_type TEXT NOT NULL CHECK (ownership_type IN ('OWNED', 'RENTED')),
    usage_hours NUMERIC,
    usage_area_m2 NUMERIC,
    rate_basis TEXT CHECK (rate_basis IN ('HOUR', 'AREA', 'FLAT')),
    unit_rate_amount NUMERIC,
    total_cost_amount NUMERIC,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- [신설][INFERENCE] 육묘 관리 (ADR-0046 전용테이블 지정, 대응 FR 없어 벼 재배 실무 기준 추론 — 현장 검증 필요)
CREATE TABLE seedling_log (
    seedling_log_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    crop_cycle_id TEXT NOT NULL REFERENCES crop_cycle(crop_cycle_id) ON DELETE CASCADE,
    work_log_id UUID REFERENCES work_log(work_log_id) ON DELETE SET NULL,
    seeding_date DATE,
    tray_count INTEGER,
    seedling_count NUMERIC,
    germination_rate_percent NUMERIC,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- [신설][INFERENCE] 물 관리 (ADR-0046 전용테이블 지정, 대응 FR 없어 벼 재배 실무 기준 추론 — 현장 검증 필요)
CREATE TABLE water_log (
    water_log_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    crop_cycle_id TEXT NOT NULL REFERENCES crop_cycle(crop_cycle_id) ON DELETE CASCADE,
    work_log_id UUID REFERENCES work_log(work_log_id) ON DELETE SET NULL,
    work_date DATE NOT NULL,
    water_source TEXT,
    irrigation_method TEXT,
    duration_minutes NUMERIC,
    water_amount_m3 NUMERIC,
    field_water_level_cm NUMERIC,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);


-- =========================================================================
-- 3. 리스크·품질 관리
--    (DOM-09 비용, DOM-10 생육조사, DOM-11 병해충, DOM-12 재해, DOM-13 수확,
--     DOM-14 품질, DOM-15 저장재고)
--    (ADR-0008, ADR-0011, ADR-0012, ADR-0013, ADR-0014, ADR-0033, ADR-0037,
--     ADR-0038, ADR-0039, ADR-0046, ADR-0048, ADR-0050)
-- =========================================================================

-- 생육 단계 표준정보 [유지, 별도 검토 필요] — 52개 ADR 어디에도 다루지 않고 대응 FR 없음. 폐기하지 않고 현행 유지(2026-09-27 확정)
CREATE TABLE growth_stage (
    stage_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    field_id UUID REFERENCES field(field_id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    description TEXT,
    start_date DATE,
    end_date DATE,
    recommended_temp_min NUMERIC,
    recommended_temp_max NUMERIC,
    recommended_soil_moisture_min NUMERIC,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL
);

-- 생육/병해충 사진 첨부 [유지, 별도 검토 필요]
CREATE TABLE growth_stage_photo (
    photo_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    stage_id UUID REFERENCES growth_stage(stage_id) ON DELETE CASCADE,
    user_id UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    photo_type TEXT NOT NULL CHECK (photo_type IN ('growth', 'pest')),
    file_url TEXT NOT NULL,
    description TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL
);

-- 센서 장비 정보 [유지, 별도 검토 필요]
CREATE TABLE sensor_device (
    device_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    field_id UUID REFERENCES field(field_id) ON DELETE SET NULL,
    user_id UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    name TEXT NOT NULL,
    type TEXT,
    installed_at DATE,
    metadata JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL
);

-- 센서 데이터 기록 [유지, 별도 검토 필요]
CREATE TABLE sensor_data (
    sensor_data_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    field_id UUID REFERENCES field(field_id) ON DELETE CASCADE,
    device_id UUID REFERENCES sensor_device(device_id) ON DELETE SET NULL,
    user_id UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    recorded_at TIMESTAMPTZ NOT NULL,
    temperature_c NUMERIC,
    humidity_percent NUMERIC,
    soil_moisture_percent NUMERIC,
    ec NUMERIC,
    ph NUMERIC,
    note TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL
);

-- 기상 데이터 기록 [유지, 별도 검토 필요]
CREATE TABLE weather_data (
    weather_data_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    field_id UUID REFERENCES field(field_id) ON DELETE CASCADE,
    user_id UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    recorded_at TIMESTAMPTZ NOT NULL,
    rainfall_mm NUMERIC,
    solar_radiation_wm2 NUMERIC,
    wind_speed_ms NUMERIC,
    air_temperature_c NUMERIC,
    humidity_percent NUMERIC,
    source TEXT,
    source_id UUID REFERENCES data_source_registry(source_id) ON DELETE SET NULL, -- ADR-0056 외부데이터 추적
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL
);

-- [신설] 생육조사 (ADR-0046 전용테이블, FR-GROW-01~03: 초장·분얼수·엽색·출수일 등, 수확·품질 예측 참고자료로 연결)
CREATE TABLE growth_observation (
    observation_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    crop_cycle_id TEXT NOT NULL REFERENCES crop_cycle(crop_cycle_id) ON DELETE CASCADE,
    work_log_id UUID REFERENCES work_log(work_log_id) ON DELETE SET NULL,
    growth_stage_detail_id UUID REFERENCES code_detail(detail_id) ON DELETE SET NULL,
    observed_date DATE NOT NULL,
    plant_height_cm NUMERIC,
    tiller_count NUMERIC,
    leaf_color TEXT,
    heading_date DATE,
    heading_rate_pct NUMERIC CHECK (heading_rate_pct IS NULL OR (heading_rate_pct >= 0 AND heading_rate_pct <= 100)), -- ADR-0078 DDL 7: 출수율 0~100
    ripening_status TEXT CHECK (ripening_status IS NULL OR ripening_status IN ('MILKY', 'DOUGH', 'RIPE')), -- ADR-0078 DDL 7(제안 값)
    lodging_yn BOOLEAN, -- ADR-0078 DDL 7: 도복여부
    extra_data JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- ADR-0057 취소 표시(행 단위 취소 D): 취소된 행은 모든 집계에서 제외
    cancelled_at TIMESTAMPTZ,
    cancelled_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    cancel_reason TEXT,
    CONSTRAINT chk_growth_observation_cancel_reason CHECK (cancelled_at IS NULL OR cancel_reason IS NOT NULL)
);

-- [신설] 병해충 관리 (ADR-0046 전용테이블, ADR-0048: 대분류2/상세9, BMD-0014: AI 조언 참고용, FR-PEST-01~04)
CREATE TABLE pest_disease_log (
    pest_log_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    crop_cycle_id TEXT NOT NULL REFERENCES crop_cycle(crop_cycle_id) ON DELETE CASCADE,
    field_id UUID REFERENCES field(field_id) ON DELETE SET NULL,
    work_log_id UUID REFERENCES work_log(work_log_id) ON DELETE SET NULL,
    pest_detail_id UUID REFERENCES code_detail(detail_id) ON DELETE SET NULL, -- code_category='PEST_TYPE'
    occurred_date DATE NOT NULL,
    severity_level TEXT CHECK (severity_level IN ('LOW', 'MEDIUM', 'HIGH')), -- ADR-0056
    damaged_area_m2 NUMERIC,
    action_taken TEXT,
    ai_response_id UUID, -- FK는 ai_response_log 생성 후 ALTER TABLE로 추가(테이블 순서상 전방참조 회피, 하단 참고)
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- ADR-0057 취소 표시(행 단위 취소 D): 취소된 행은 모든 집계에서 제외
    cancelled_at TIMESTAMPTZ,
    cancelled_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    cancel_reason TEXT,
    CONSTRAINT chk_pest_disease_log_cancel_reason CHECK (cancelled_at IS NULL OR cancel_reason IS NOT NULL)
);

-- [신설] 재해 관리 (ADR-0046 전용테이블, ADR-0038: 대분류2/상세5, FR-DISASTER-01~05: 보험 증빙 활용)
CREATE TABLE disaster_log (
    disaster_log_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    crop_cycle_id TEXT NOT NULL REFERENCES crop_cycle(crop_cycle_id) ON DELETE CASCADE,
    field_id UUID REFERENCES field(field_id) ON DELETE SET NULL,
    disaster_detail_id UUID REFERENCES code_detail(detail_id) ON DELETE SET NULL, -- code_category='DISASTER_TYPE'
    start_date DATE,
    end_date DATE,
    damaged_area_m2 NUMERIC,
    estimated_loss_amount NUMERIC,
    evidence_photo_url TEXT,
    incident_location geometry(Point, 4326), -- ADR-0060 DDL 4: 재해 발생 지점(NULL 허용)
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- ADR-0057 취소 표시(행 단위 취소 D): 취소된 행은 모든 집계에서 제외
    cancelled_at TIMESTAMPTZ,
    cancelled_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    cancel_reason TEXT,
    CONSTRAINT chk_disaster_log_cancel_reason CHECK (cancelled_at IS NULL OR cancel_reason IS NOT NULL)
);

-- [신설] 생육조사·병해충 사진 (ADR-0056, FR-GROW-01/FR-PEST-01): 두 대상 중 정확히 하나에만 연결(FK 유지)
CREATE TABLE observation_photo (
    photo_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    growth_observation_id UUID REFERENCES growth_observation(observation_id) ON DELETE CASCADE,
    pest_log_id UUID REFERENCES pest_disease_log(pest_log_id) ON DELETE CASCADE,
    file_url TEXT NOT NULL,
    description TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    CONSTRAINT chk_observation_photo_one_target CHECK (num_nonnulls(growth_observation_id, pest_log_id) = 1)
);

-- 비용 집계·배분 [구조변경: crop_cycle_id FK 타입, cost_detail_code_id FK 추가, 보조금 컬럼 추가] (ADR-0012, ADR-0033, ADR-0037, ADR-0050)
CREATE TABLE cost_log (
    cost_log_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    crop_cycle_id TEXT NOT NULL REFERENCES crop_cycle(crop_cycle_id) ON DELETE CASCADE,
    cost_category TEXT NOT NULL,
    cost_detail_code_id UUID REFERENCES code_detail(detail_id) ON DELETE SET NULL, -- code_category='COST_CATEGORY'(대분류6)/상세는 parent_detail_id로 COST_DETAIL(14) 연결
    cost_origin TEXT NOT NULL CHECK (cost_origin IN ('DIRECT', 'ALLOCATED')),
    allocation_basis TEXT,
    allocation_group_id UUID, -- 같은 공동비용 배분(POST /cost-logs/allocations 1회)에서 생성된 N개 행의 묶음 식별자, 배분이 아닌 행은 NULL (ADR-0054, FR-COST-09)
    amount NUMERIC NOT NULL,
    subsidy_type_code TEXT CHECK (subsidy_type_code IN ('OPERATING_OFFSET', 'INCOME_OFFSET', 'ASSET_INVESTMENT')), -- ADR-0037/FR-COST-07
    subsidy_name TEXT,
    source_table TEXT,
    source_id UUID,
    incurred_date DATE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- ADR-0057 취소 표시(행 단위 취소 D): 취소된 행은 모든 집계에서 제외
    cancelled_at TIMESTAMPTZ,
    cancelled_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    cancel_reason TEXT,
    CONSTRAINT chk_cost_log_cancel_reason CHECK (cancelled_at IS NULL OR cancel_reason IS NOT NULL)
);

-- 수확 기록 [구조변경: crop_cycle_id FK 타입, quality_grade 컬럼 삭제(quality_test와 중복이라 제거, 2026-09-27 확정)] (ADR-0008, ADR-0011, ADR-0018, ADR-0050)
CREATE TABLE harvest_log (
    harvest_log_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    crop_cycle_id TEXT NOT NULL REFERENCES crop_cycle(crop_cycle_id) ON DELETE CASCADE,
    user_id UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    harvest_date DATE NOT NULL,
    raw_harvest_qty NUMERIC NOT NULL,
    dried_qty NUMERIC,
    processed_qty NUMERIC,
    marketable_qty NUMERIC,
    non_marketable_qty NUMERIC,
    moisture_percent NUMERIC,
    weighing_slip_photo_url TEXT, -- ADR-0060 DDL 4: 계근표 사진 1장(NULL 허용)
    notes TEXT,
    client_temp_id TEXT,
    sync_status TEXT NOT NULL DEFAULT 'SYNCED'
        CHECK (sync_status IN ('LOCAL_SAVED', 'SYNC_PENDING', 'SYNCED', 'SYNC_FAILED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    -- ADR-0057 취소 표시(행 단위 취소 D): 취소된 행은 모든 집계에서 제외
    cancelled_at TIMESTAMPTZ,
    cancelled_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    cancel_reason TEXT,
    CONSTRAINT chk_harvest_log_cancel_reason CHECK (cancelled_at IS NULL OR cancel_reason IS NOT NULL)
);

-- [신설][INFERENCE] 건조 관리 (ADR-0046 전용테이블, 대응 FR 없어 harvest_log.dried_qty 산출 근거로 추론 설계 — 현장 검증 필요)
CREATE TABLE drying_log (
    drying_log_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    crop_cycle_id TEXT NOT NULL REFERENCES crop_cycle(crop_cycle_id) ON DELETE CASCADE,
    harvest_log_id UUID REFERENCES harvest_log(harvest_log_id) ON DELETE SET NULL,
    work_log_id UUID REFERENCES work_log(work_log_id) ON DELETE SET NULL,
    dried_date DATE,
    before_moisture_percent NUMERIC,
    after_moisture_percent NUMERIC,
    drying_method TEXT,
    duration_hours NUMERIC,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 품질검사 [구조변경: crop_cycle_id FK 타입, grade 컬럼 -> code_detail FK 전환] (ADR-0013, ADR-0039, ADR-0050)
CREATE TABLE quality_test (
    quality_test_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    harvest_log_id UUID REFERENCES harvest_log(harvest_log_id) ON DELETE CASCADE,
    crop_cycle_id TEXT NOT NULL REFERENCES crop_cycle(crop_cycle_id) ON DELETE CASCADE,
    test_date DATE NOT NULL,
    official_grade_detail_id UUID REFERENCES code_detail(detail_id) ON DELETE SET NULL, -- code_category='QUALITY_GRADE_SYSTEM', 공식(PREMIUM/GRADE1/GRADE2/SUBSTANDARD)
    buyer_grade_detail_id UUID REFERENCES code_detail(detail_id) ON DELETE SET NULL,    -- code_category='QUALITY_GRADE_SYSTEM', 거래처 자체 등급
    moisture_percent NUMERIC,
    defect_rate NUMERIC,
    marketable_rate NUMERIC,  -- 검사 표본 기준값. KPI 상품화율은 harvest_log 기준(ADR-0055)
    whole_grain_rate NUMERIC, -- 완전미율(FR-QUAL-01, ADR-0056)
    graded_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    approved_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- ADR-0057 취소 표시(행 단위 취소 D): 취소된 행은 모든 집계에서 제외
    cancelled_at TIMESTAMPTZ,
    cancelled_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    cancel_reason TEXT,
    CONSTRAINT chk_quality_test_cancel_reason CHECK (cancelled_at IS NULL OR cancel_reason IS NOT NULL)
);

-- 품질등급 변경 이력 [유지] (ADR-0013)
CREATE TABLE quality_test_history (
    history_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    quality_test_id UUID NOT NULL REFERENCES quality_test(quality_test_id) ON DELETE CASCADE,
    previous_grade_code TEXT,
    new_grade_code TEXT NOT NULL,
    changed_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- ADR-0056: 변경요청→승인 흐름(FR-QUAL-04). 승인(APPROVED)되어야 quality_test의 등급이 바뀐다
    grade_type TEXT CHECK (grade_type IN ('OFFICIAL', 'BUYER')),
    previous_grade_detail_id UUID REFERENCES code_detail(detail_id) ON DELETE SET NULL,
    new_grade_detail_id UUID REFERENCES code_detail(detail_id) ON DELETE SET NULL,
    reason TEXT,
    approval_status TEXT NOT NULL DEFAULT 'PENDING' CHECK (approval_status IN ('PENDING', 'APPROVED', 'REJECTED')),
    approved_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    approved_at TIMESTAMPTZ
);

-- 저장 로트 [구조변경: crop_cycle_id FK 타입] (ADR-0003/0014, ADR-0050) — MVP-Extended 활성 기능(BMD-0018), 스키마는 Core와 함께 생성
CREATE TABLE storage_lot (
    storage_lot_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    crop_cycle_id TEXT NOT NULL REFERENCES crop_cycle(crop_cycle_id) ON DELETE CASCADE,
    lot_code TEXT,
    location TEXT,
    initial_qty NUMERIC NOT NULL,
    unit TEXT,
    stored_at DATE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    -- ADR-0057 취소 표시(행 단위 취소 D): 취소된 행은 모든 집계에서 제외
    cancelled_at TIMESTAMPTZ,
    cancelled_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    cancel_reason TEXT,
    CONSTRAINT chk_storage_lot_cancel_reason CHECK (cancelled_at IS NULL OR cancel_reason IS NOT NULL)
);

-- 재고 사건 [유지] (ADR-0003/0014)
CREATE TABLE inventory_txn (
    inventory_txn_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    storage_lot_id UUID NOT NULL REFERENCES storage_lot(storage_lot_id) ON DELETE CASCADE,
    txn_type TEXT NOT NULL CHECK (txn_type IN ('INBOUND', 'OUTBOUND', 'LOSS', 'DISPOSAL', 'TRANSFER', 'ADJUSTMENT')),
    txn_qty NUMERIC NOT NULL,
    txn_date DATE NOT NULL,
    reason TEXT,
    evidence_photo_url TEXT,
    approved_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    -- ADR-0056: TRANSFER는 출발(−)·도착(+) 두 행, 각 행이 상대 로트를 가리킨다
    counterpart_storage_lot_id UUID REFERENCES storage_lot(storage_lot_id) ON DELETE SET NULL,
    -- ADR-0056: DISPOSAL 전용 승인상태. 승인(APPROVED) 전 폐기량은 잔량에서 빼지 않는다
    approval_status TEXT CHECK (approval_status IN ('PENDING', 'APPROVED', 'REJECTED')),
    -- ADR-0054 확장: 로트 배분판매의 출고(OUTBOUND)·정정/취소 복원(ADJUSTMENT)과 판매 건 연결. FK는 sales_log 생성 후 ALTER로 추가
    related_sales_log_id UUID,
    CONSTRAINT chk_inventory_txn_disposal_approval CHECK ((txn_type = 'DISPOSAL') = (approval_status IS NOT NULL)),
    CONSTRAINT chk_inventory_txn_transfer_counterpart CHECK (txn_type <> 'TRANSFER' OR counterpart_storage_lot_id IS NOT NULL)
);


-- =========================================================================
-- 4. 경영·의사결정 (DOM-16 판매, DOM-17 정산, DOM-18 손익분석·대시보드, DOM-22 시장위험)
--    (ADR-0003, ADR-0007, ADR-0014, ADR-0015, ADR-0016, ADR-0042, ADR-0050,
--     BMD-0017, BMD-0018)
-- =========================================================================

-- 주문 [구조변경: crop_cycle_id FK 타입] (ADR-0003, ADR-0050)
CREATE TABLE sales_order (
    sales_order_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    crop_cycle_id TEXT NOT NULL REFERENCES crop_cycle(crop_cycle_id) ON DELETE CASCADE,
    buyer_name TEXT,
    ordered_qty NUMERIC,
    order_price_amount NUMERIC,
    order_date DATE,
    status TEXT NOT NULL DEFAULT 'OPEN' CHECK (status IN ('OPEN', 'PARTIALLY_FULFILLED', 'FULFILLED', 'CANCELLED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL
);

-- 판매 실적 [구조변경: crop_cycle_id FK 타입] (ADR-0003/0014, ADR-0050)
-- MVP-Core: sales_lot_allocation 없이 등록되면 harvest_log.marketable_qty 합계에서 직접 차감(FR-SALE-06).
-- MVP-Extended: sales_lot_allocation으로 저장 로트 배분 판매 지원(FR-SALE-03). 스키마는 동일, 활성화 시점만 다름(BMD-0018).
CREATE TABLE sales_log (
    sales_log_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    crop_cycle_id TEXT NOT NULL REFERENCES crop_cycle(crop_cycle_id) ON DELETE CASCADE,
    sales_order_id UUID REFERENCES sales_order(sales_order_id) ON DELETE SET NULL,
    sold_qty NUMERIC NOT NULL,
    unit_price_amount NUMERIC NOT NULL,
    sales_amount NUMERIC NOT NULL,
    buyer_name TEXT,
    sales_channel TEXT,
    quality_grade_detail_id UUID REFERENCES code_detail(detail_id) ON DELETE SET NULL, -- 품질등급별 판매단가(ADR-0013/ADR-0055), Core 판매는 NULL
    sold_at DATE NOT NULL,
    approval_status TEXT NOT NULL DEFAULT 'PENDING' CHECK (approval_status IN ('PENDING', 'CONFIRMED', 'CANCELLED')),
    approved_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL, -- BMD-0017 분리승인: settlement_log.approved_by와 동일인 여부는 애플리케이션에서 검증
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL
);

-- 판매-저장로트 물량 배분 [유지] (ADR-0003) — MVP-Extended 활성 기능
CREATE TABLE sales_lot_allocation (
    allocation_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    sales_log_id UUID NOT NULL REFERENCES sales_log(sales_log_id) ON DELETE CASCADE,
    storage_lot_id UUID NOT NULL REFERENCES storage_lot(storage_lot_id) ON DELETE RESTRICT,
    allocated_qty NUMERIC NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 정산 확정 [유지] (ADR-0014, BMD-0017: approved_by가 sales_log.approved_by와 달라야 함 — 애플리케이션 레벨 검증)
CREATE TABLE settlement_log (
    settlement_log_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    sales_log_id UUID NOT NULL REFERENCES sales_log(sales_log_id) ON DELETE CASCADE,
    commission_amount NUMERIC NOT NULL DEFAULT 0,
    transport_cost_amount NUMERIC NOT NULL DEFAULT 0,
    other_deduction_amount NUMERIC NOT NULL DEFAULT 0,
    settlement_amount NUMERIC NOT NULL,
    evidence_url TEXT,
    approval_status TEXT NOT NULL DEFAULT 'PENDING' CHECK (approval_status IN ('PENDING', 'CONFIRMED', 'CANCELLED')),
    approved_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL
);

-- 실제 입금 [유지] (ADR-0014: 미수금 = 정산금액 - 입금액)
CREATE TABLE payment_log (
    payment_log_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    settlement_log_id UUID NOT NULL REFERENCES settlement_log(settlement_log_id) ON DELETE CASCADE,
    paid_amount NUMERIC NOT NULL,
    paid_at DATE NOT NULL,
    payment_method TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    -- ADR-0057 취소 표시(행 단위 취소 D): 취소된 행은 모든 집계에서 제외
    cancelled_at TIMESTAMPTZ,
    cancelled_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    cancel_reason TEXT,
    CONSTRAINT chk_payment_log_cancel_reason CHECK (cancelled_at IS NULL OR cancel_reason IS NOT NULL)
);

-- 작형 단위 손익 집계 원천 [구조변경: crop_cycle_id FK 타입, confirmation_status 추가] (ADR-0015, ADR-0050, FR-PROFIT-07)
CREATE TABLE profit_summary (
    profit_summary_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    crop_cycle_id TEXT NOT NULL REFERENCES crop_cycle(crop_cycle_id) ON DELETE CASCADE,
    total_cost_amount NUMERIC NOT NULL DEFAULT 0,
    total_sales_amount NUMERIC NOT NULL DEFAULT 0,
    net_profit_amount NUMERIC NOT NULL DEFAULT 0,
    profit_basis TEXT NOT NULL DEFAULT 'CASH' CHECK (profit_basis IN ('CASH', 'MANAGEMENT')),
    confirmation_status TEXT NOT NULL DEFAULT 'PROVISIONAL'
        CHECK (confirmation_status IN ('PROVISIONAL', 'PARTIALLY_CONFIRMED', 'CONFIRMED')), -- FR-PROFIT-07: "예상손익(부분확정)" 표시 근거
    calculated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (crop_cycle_id, profit_basis)
);

-- 대시보드 상향 집계 [구조변경: farm_id -> farm_business_id] (ADR-0015, ADR-0030)
CREATE TABLE dashboard_metric (
    dashboard_metric_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    farm_business_id UUID REFERENCES farm_business(farm_business_id) ON DELETE CASCADE,
    field_id UUID REFERENCES field(field_id) ON DELETE CASCADE,
    crop_id UUID REFERENCES crop_master(crop_id) ON DELETE SET NULL,
    period_type TEXT NOT NULL CHECK (period_type IN ('DAILY', 'MONTHLY', 'SEASON', 'YEARLY')),
    period_key TEXT NOT NULL,
    metric_code TEXT NOT NULL,
    metric_value NUMERIC,
    calculated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 시장위험 로그 [구조변경: crop_cycle_id FK 타입] (ADR-0016, ADR-0050) — MVP-Extended
CREATE TABLE market_risk_log (
    risk_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    crop_cycle_id TEXT REFERENCES crop_cycle(crop_cycle_id) ON DELETE CASCADE,
    crop_id UUID REFERENCES crop_master(crop_id) ON DELETE SET NULL,
    observed_date DATE NOT NULL,
    market_price NUMERIC,
    price_source TEXT,
    price_source_id UUID REFERENCES data_source_registry(source_id) ON DELETE SET NULL, -- ADR-0056 외부데이터 추적
    internal_cost_per_kg NUMERIC,
    target_price NUMERIC,
    risk_type TEXT CHECK (risk_type IN ('PRICE_DROP', 'PRICE_SURGE', 'STORAGE_LOSS', 'MARKET_SHORTAGE')),
    risk_level TEXT CHECK (risk_level IN ('LOW', 'MEDIUM', 'HIGH')), -- ADR-0052: HIGH 등 기준 이상이면 notification_log 트리거
    decision_action TEXT CHECK (decision_action IN ('SELL_NOW', 'HOLD_STORAGE', 'PARTIAL_SALE', 'REVIEW_CONTRACT')),
    note TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    -- ADR-0057 취소 표시(행 단위 취소 D): 취소된 행은 모든 집계에서 제외
    cancelled_at TIMESTAMPTZ,
    cancelled_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    cancel_reason TEXT,
    CONSTRAINT chk_market_risk_log_cancel_reason CHECK (cancelled_at IS NULL OR cancel_reason IS NOT NULL)
);


-- =========================================================================
-- 5. 마감 · 알림 · AI
--    (ADR-0006, ADR-0009, ADR-0043, ADR-0045, ADR-0052, BMD-0014)
-- =========================================================================

-- [신설] 마감 잠금 중앙 관리 (ADR-0043: 월마감/시즌마감을 close_period 테이블 하나로 중앙 관리, 2026-09 확정)
CREATE TABLE close_period (
    close_period_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    farm_business_id UUID NOT NULL REFERENCES farm_business(farm_business_id) ON DELETE CASCADE,
    crop_cycle_id TEXT REFERENCES crop_cycle(crop_cycle_id) ON DELETE CASCADE, -- SEASON_CLOSE는 필수, MONTHLY_CLOSE는 NULL 허용
    close_type TEXT NOT NULL CHECK (close_type IN ('MONTHLY_CLOSE', 'SEASON_CLOSE')),
    period_year_month TEXT, -- 'YYYY-MM', MONTHLY_CLOSE 전용
    is_active BOOLEAN NOT NULL DEFAULT TRUE, -- FALSE = 재오픈된 상태
    closed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    closed_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    reopened_at TIMESTAMPTZ,
    reopened_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    reopen_reason TEXT,
    reopen_requested_at TIMESTAMPTZ, -- ADR-0080 DDL 8: 재오픈 요청 시각(NULL 허용)
    reopen_requested_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL, -- ADR-0080 DDL 8
    reopen_request_reason TEXT, -- ADR-0080 DDL 8
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- [신설] Web Push 구독 정보 (ADR-0052/ADR-0009: 모바일 PWA 푸시 채널)
CREATE TABLE push_subscription (
    subscription_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES app_user(user_id) ON DELETE CASCADE,
    endpoint TEXT NOT NULL,
    p256dh_key TEXT NOT NULL,
    auth_key TEXT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (endpoint)
);

-- 알림/notification_log [구조변경: alert에서 개칭·확장, 기존 컬럼 유지 + ADR-0052 컬럼 추가, 2026-09-27 확정]
-- 트리거 도메인: DOM-04(미진행 작업, FR-PLAN-06) / DOM-22(시장위험, FR-RISK-04)
CREATE TABLE notification_log (
    notification_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    recipient_user_id UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    trigger_domain TEXT CHECK (trigger_domain IN ('DOM-04', 'DOM-22', 'OTHER')),
    notification_type TEXT, -- 'WORK_PLAN_OVERDUE' | 'MARKET_RISK_ALERT' | 기존 자유값
    related_entity_type TEXT, -- 'work_plan' | 'market_risk_log' 등
    related_entity_id UUID,
    field_id UUID REFERENCES field(field_id) ON DELETE CASCADE, -- 기존 컬럼 유지(하위호환)
    user_id UUID REFERENCES app_user(user_id) ON DELETE SET NULL, -- 기존 컬럼 유지(하위호환, 구 alert.user_id)
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    type TEXT, -- 기존 컬럼 유지
    level TEXT, -- 기존 컬럼 유지
    message TEXT,
    related_data JSONB, -- 기존 컬럼 유지
    channel TEXT NOT NULL DEFAULT 'PUSH' CHECK (channel IN ('PUSH')),
    delivery_status TEXT NOT NULL DEFAULT 'PENDING' CHECK (delivery_status IN ('PENDING', 'SENT', 'FAILED', 'READ')),
    sent_at TIMESTAMPTZ,
    read_at TIMESTAMPTZ,
    resolved BOOLEAN NOT NULL DEFAULT FALSE, -- 기존 컬럼 유지
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL
);

-- AI 응답 로그 [구조변경: crop_cycle_id FK 타입(다시 TEXT로)] (ADR-0050, BMD-0014: 신뢰도·검토상태 표시)
CREATE TABLE ai_response_log (
    response_log_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    response_id UUID NOT NULL UNIQUE,
    user_id UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    crop_cycle_id TEXT REFERENCES crop_cycle(crop_cycle_id) ON DELETE SET NULL,
    feature_code TEXT NOT NULL,
    prompt_text TEXT,
    response_text TEXT,
    confidence_level TEXT CHECK (confidence_level IN ('A', 'B', 'C')),
    review_status TEXT NOT NULL DEFAULT 'DRAFT'
        CHECK (review_status IN ('DRAFT', 'OFFICIAL_SOURCE_REQUIRED', 'LOCAL_CENTER_REVIEW_REQUIRED', 'REVIEWED')),
    status_tags JSONB,
    referenced_entities JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL
);

-- AI 응답 피드백 [유지]
CREATE TABLE ai_feedback (
    feedback_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    response_id UUID NOT NULL,
    user_id UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    rating TEXT NOT NULL,
    comment TEXT,
    submitted_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL
);


-- =========================================================================
-- 전방참조 FK 보강 (테이블 생성 순서상 뒤에 나오는 테이블을 참조하는 경우)
-- =========================================================================

-- pest_disease_log(3번 섹션)는 ai_response_log(5번 섹션)보다 먼저 생성되므로 ALTER TABLE로 FK 추가
ALTER TABLE pest_disease_log
    ADD CONSTRAINT fk_pest_disease_log_ai_response
    FOREIGN KEY (ai_response_id) REFERENCES ai_response_log(response_id) ON DELETE SET NULL;

-- inventory_txn(3번 섹션)은 sales_log(4번 섹션)보다 먼저 생성되므로 ALTER TABLE로 FK 추가(ADR-0054 확장)
ALTER TABLE inventory_txn
    ADD CONSTRAINT fk_inventory_txn_related_sales_log
    FOREIGN KEY (related_sales_log_id) REFERENCES sales_log(sales_log_id) ON DELETE SET NULL;


-- =========================================================================
-- 인덱스
-- =========================================================================

CREATE INDEX idx_farm_business_verification_farm_business_id ON farm_business_verification(farm_business_id);
CREATE INDEX idx_user_farm_business_user_id ON user_farm_business(user_id);
CREATE INDEX idx_user_farm_business_farm_business_id ON user_farm_business(farm_business_id);
CREATE INDEX idx_farm_business_invitation_farm_business_id ON farm_business_invitation(farm_business_id);
CREATE INDEX idx_user_farm_role_user_id ON user_farm_role(user_id);
CREATE INDEX idx_user_farm_role_farm_business_id ON user_farm_role(farm_business_id);
CREATE INDEX idx_role_permission_role_code ON role_permission(role_code);
CREATE INDEX idx_role_permission_permission_id ON role_permission(permission_id);
CREATE INDEX idx_role_data_scope_role_code ON role_data_scope(role_code);
CREATE INDEX idx_auth_refresh_token_user_id ON auth_refresh_token(user_id);
CREATE INDEX idx_access_log_user_id ON access_log(user_id);
CREATE INDEX idx_audit_log_entity ON audit_log(entity_type, entity_id);
CREATE INDEX idx_farm_data_policy_farm_business_id ON farm_data_policy(farm_business_id);
CREATE INDEX idx_consent_log_farm_business_id ON consent_log(farm_business_id);

CREATE INDEX idx_code_detail_category_id ON code_detail(category_id);
CREATE INDEX idx_code_detail_parent_detail_id ON code_detail(parent_detail_id);
CREATE INDEX idx_field_owner_id ON field(owner_id);
CREATE INDEX idx_field_farm_business_id ON field(farm_business_id);
CREATE INDEX idx_field_lease_contract_field_id ON field_lease_contract(field_id);
CREATE INDEX idx_crop_master_category_detail_id ON crop_master(category_detail_id);
CREATE INDEX idx_crop_variety_crop_id ON crop_variety(crop_id);
CREATE INDEX idx_work_code_crop_id ON work_code(crop_id);
CREATE INDEX idx_work_code_work_area_detail_id ON work_code(work_area_detail_id);

CREATE INDEX idx_crop_cycle_field_id ON crop_cycle(field_id);
CREATE INDEX idx_crop_cycle_farm_business_id ON crop_cycle(farm_business_id);
CREATE INDEX idx_crop_cycle_status ON crop_cycle(status);
CREATE INDEX idx_crop_cycle_history_crop_cycle_id ON crop_cycle_history(crop_cycle_id);
CREATE INDEX idx_work_plan_crop_cycle_id ON work_plan(crop_cycle_id);
CREATE INDEX idx_work_plan_assignee_id ON work_plan(assignee_id);
CREATE INDEX idx_work_plan_history_work_plan_id ON work_plan_history(work_plan_id);
CREATE INDEX idx_work_log_crop_cycle_id ON work_log(crop_cycle_id);
CREATE INDEX idx_work_log_work_plan_id ON work_log(work_plan_id);
CREATE INDEX idx_work_log_history_work_log_id ON work_log_history(work_log_id);
CREATE INDEX idx_input_usage_work_log_id ON input_usage(work_log_id);
CREATE INDEX idx_material_detail_input_usage_id ON material_detail(input_usage_id);
CREATE INDEX idx_material_detail_code_id ON material_detail(material_detail_code_id);
CREATE INDEX idx_material_stock_txn_farm_business_id ON material_stock_txn(farm_business_id);
CREATE INDEX idx_material_stock_txn_material_detail_code_id ON material_stock_txn(material_detail_code_id);
CREATE INDEX idx_labor_usage_work_log_id ON labor_usage(work_log_id);
CREATE INDEX idx_labor_rate_standard_farm_business_id ON labor_rate_standard(farm_business_id);
CREATE INDEX idx_equipment_usage_work_log_id ON equipment_usage(work_log_id);
CREATE INDEX idx_equipment_usage_equipment_code_id ON equipment_usage(equipment_code_id);
CREATE INDEX idx_seedling_log_crop_cycle_id ON seedling_log(crop_cycle_id);
CREATE INDEX idx_water_log_crop_cycle_id ON water_log(crop_cycle_id);

CREATE INDEX idx_sensor_data_field_id ON sensor_data(field_id);
CREATE INDEX idx_weather_data_field_id ON weather_data(field_id);
CREATE INDEX idx_growth_stage_field_id ON growth_stage(field_id);
CREATE INDEX idx_growth_observation_crop_cycle_id ON growth_observation(crop_cycle_id);
CREATE INDEX idx_pest_disease_log_crop_cycle_id ON pest_disease_log(crop_cycle_id);
CREATE INDEX idx_pest_disease_log_pest_detail_id ON pest_disease_log(pest_detail_id);
CREATE INDEX idx_disaster_log_crop_cycle_id ON disaster_log(crop_cycle_id);
CREATE INDEX idx_observation_photo_growth_observation_id ON observation_photo(growth_observation_id);
CREATE INDEX idx_observation_photo_pest_log_id ON observation_photo(pest_log_id);
CREATE INDEX idx_inventory_txn_related_sales_log_id ON inventory_txn(related_sales_log_id);
CREATE INDEX idx_inventory_txn_counterpart_storage_lot_id ON inventory_txn(counterpart_storage_lot_id);
CREATE INDEX idx_cost_log_crop_cycle_id ON cost_log(crop_cycle_id);
CREATE INDEX idx_cost_log_cost_detail_code_id ON cost_log(cost_detail_code_id);
CREATE INDEX idx_cost_log_allocation_group_id ON cost_log(allocation_group_id);
CREATE INDEX idx_harvest_log_crop_cycle_id ON harvest_log(crop_cycle_id);
CREATE INDEX idx_drying_log_crop_cycle_id ON drying_log(crop_cycle_id);
CREATE INDEX idx_quality_test_crop_cycle_id ON quality_test(crop_cycle_id);
CREATE INDEX idx_quality_test_harvest_log_id ON quality_test(harvest_log_id);
CREATE INDEX idx_storage_lot_crop_cycle_id ON storage_lot(crop_cycle_id);
CREATE INDEX idx_inventory_txn_storage_lot_id ON inventory_txn(storage_lot_id);

CREATE INDEX idx_sales_order_crop_cycle_id ON sales_order(crop_cycle_id);
CREATE INDEX idx_sales_log_crop_cycle_id ON sales_log(crop_cycle_id);
CREATE INDEX idx_sales_lot_allocation_sales_log_id ON sales_lot_allocation(sales_log_id);
CREATE INDEX idx_sales_lot_allocation_storage_lot_id ON sales_lot_allocation(storage_lot_id);
CREATE INDEX idx_settlement_log_sales_log_id ON settlement_log(sales_log_id);
CREATE INDEX idx_payment_log_settlement_log_id ON payment_log(settlement_log_id);
CREATE INDEX idx_profit_summary_crop_cycle_id ON profit_summary(crop_cycle_id);
CREATE INDEX idx_dashboard_metric_farm_business_id ON dashboard_metric(farm_business_id);
CREATE INDEX idx_dashboard_metric_field_id ON dashboard_metric(field_id);
CREATE INDEX idx_market_risk_log_crop_cycle_id ON market_risk_log(crop_cycle_id);

CREATE INDEX idx_close_period_farm_business_id ON close_period(farm_business_id);
CREATE INDEX idx_close_period_crop_cycle_id ON close_period(crop_cycle_id);
CREATE INDEX idx_close_period_lookup ON close_period(farm_business_id, close_type, period_year_month, is_active);
CREATE INDEX idx_push_subscription_user_id ON push_subscription(user_id);
CREATE INDEX idx_notification_log_recipient_user_id ON notification_log(recipient_user_id);
CREATE INDEX idx_notification_log_related_entity ON notification_log(related_entity_type, related_entity_id);
CREATE INDEX idx_notification_log_field_id ON notification_log(field_id);
CREATE INDEX idx_ai_response_log_user_id ON ai_response_log(user_id);
CREATE INDEX idx_ai_response_log_crop_cycle_id ON ai_response_log(crop_cycle_id);
CREATE INDEX idx_ai_feedback_response_id ON ai_feedback(response_id);


-- =========================================================================
-- 권한 부여
-- =========================================================================

GRANT USAGE ON SCHEMA public TO farm_app_user;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO farm_app_user;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO farm_app_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO farm_app_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE ON SEQUENCES TO farm_app_user;

GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO farm_db_admin;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO farm_db_admin;
GRANT ALL PRIVILEGES ON DATABASE farm_db TO farm_db_admin;

-- 2026-10-04 DDL 5(ADR-0066·0067) 추가분은 database/ddl/005_addendum_adr0066_0067.sql 참고(별도 적용)
