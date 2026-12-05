-- ============================================================
-- DDL 11 초안 — ADR-0104·ADR-0106(현장 증빙사진 통합, 최대 5장), ADR-0108(필지 배정),
--              ADR-0110(비용 인식 기준 열)
-- 상태: 초안(제안). 설계 승인 전에는 실행하지 않는다. 승인 시 임시 스키마 드라이런 후 BEGIN/COMMIT.
-- 적용 순서: DDL 9 → DDL 10 → DDL 11. 이 파일은 DDL 10 적용 후의 app_user 모양
--           (기본키 app_user_id UUID, 로그인 식별자 user_id TEXT UNIQUE)을 전제로 한다.
-- 원칙: 신규 열은 NULL 허용 또는 기본값 있음. 신규 테이블은 IF NOT EXISTS. 기존 열 삭제는
--       대체 테이블로 값을 옮기고 0건 확인 후에만 한다(DDL 10과 같은 가드 패턴).
-- 범위 밖(이미 다른 DDL에 있음, 중복 생성하지 않음):
--   user_terms_consent_log, app_user.phone_verified_at, access_log 사건 코드 → DDL 9(009)에 있다.
--   phone_otp 테이블(ADR-0093) → OTP 발송 사업자 확정 전이라 DDL 9에서도 보류했다. 이 파일에서도 만들지 않는다.
--   field.farm_business_id NOT NULL, field.owner_id TEXT 전환 → DDL 10(010)에서 이미 했다.
-- ============================================================

BEGIN;

-- ------------------------------------------------------------
-- [1] ADR-0108: 필지 배정 (C-M 종결) — 등록부 CG-07
--     작업계획 담당자 후보를 "해당 작형에 배정된 FIELD_WORKER·FARM_MANAGER"로 제한하기 위한
--     배정 테이블. 배정은 작형(crop_cycle_id) 단위다(작형은 이미 필지 1개에 묶여 있다, ADR-0050).
--     배정 해제는 행 취소(ADR-0057 패턴)로 하고, 물리 삭제하지 않는다.
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS field_assignment (
    field_assignment_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    crop_cycle_id TEXT NOT NULL REFERENCES crop_cycle(crop_cycle_id) ON DELETE CASCADE,
    -- D-1(확인 필요)과 같은 기존 관례대로 UUID(app_user_id)를 쓴다. 이름은 user_id이지만 로그인 ID(TEXT)가 아니다.
    user_id UUID NOT NULL REFERENCES app_user(app_user_id) ON DELETE CASCADE,  -- FIELD_WORKER 또는 FARM_MANAGER(서비스 계층에서 역할 확인)
    assigned_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    assigned_by UUID REFERENCES app_user(app_user_id) ON DELETE SET NULL,
    -- ADR-0057 취소 표시(행 단위 취소 D): 배정 해제. 취소된 행은 담당자 후보 조회에서 제외
    revoked_at TIMESTAMPTZ,
    revoked_by UUID REFERENCES app_user(app_user_id) ON DELETE SET NULL,
    revoke_reason TEXT,
    CONSTRAINT chk_field_assignment_revoke_reason CHECK (revoked_at IS NULL OR revoke_reason IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS idx_field_assignment_cycle ON field_assignment(crop_cycle_id);
CREATE INDEX IF NOT EXISTS idx_field_assignment_user ON field_assignment(user_id);
-- 같은 작형에 같은 사용자를 중복으로 활성 배정하지 않는다(해제 후 재배정은 새 행으로 허용)
CREATE UNIQUE INDEX IF NOT EXISTS uq_field_assignment_active
    ON field_assignment(crop_cycle_id, user_id) WHERE revoked_at IS NULL;

-- ------------------------------------------------------------
-- [2] ADR-0110: 비용 인식 기준 (C-O 종결) — 등록부 DG-05, DG-14, ADR-0097·ADR-0098
--     같은 지출(예: 자재 구매)이 현금 기준(구매일 인식)과 경영원가 기준(사용일 인식)에서
--     서로 다른 cost_log 행이 될 수 있어, 각 행이 어느 기준에 속하는지 표시한다.
--     자가·가족 노동, 감가상각처럼 경영원가에만 있는 행은 'MANAGEMENT'만 갖는다.
--     자가 토지 기회비용은 MVP 범위에서 제외한다(C-P 종결, ADR-0098 기록).
-- ------------------------------------------------------------
ALTER TABLE cost_log ADD COLUMN IF NOT EXISTS recognition_basis TEXT;
UPDATE cost_log SET recognition_basis = 'CASH' WHERE recognition_basis IS NULL;
ALTER TABLE cost_log ALTER COLUMN recognition_basis SET NOT NULL;
ALTER TABLE cost_log ALTER COLUMN recognition_basis SET DEFAULT 'CASH';
ALTER TABLE cost_log DROP CONSTRAINT IF EXISTS chk_cost_log_recognition_basis;
ALTER TABLE cost_log ADD CONSTRAINT chk_cost_log_recognition_basis
    CHECK (recognition_basis IN ('CASH', 'MANAGEMENT'));
CREATE INDEX IF NOT EXISTS idx_cost_log_cycle_basis ON cost_log(crop_cycle_id, recognition_basis);

-- ------------------------------------------------------------
-- [3] ADR-0104·ADR-0106: 현장 증빙사진 통합(최대 5장) — 등록부 GG-15·GG-16·HG-12
--     재해(disaster_log) 증빙과 재고 사건(inventory_txn, DISPOSAL) 증빙을 하나의 테이블로
--     통합한다. 대상 중 정확히 하나에만 연결한다(observation_photo와 같은 패턴).
--     장당 상한(5장)은 DB 제약이 아니라 API 계층에서 검사한다(여러 장 사진 업로드는
--     work_log_photo도 같은 방식이다).
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS evidence_photo (
    evidence_photo_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    disaster_log_id UUID REFERENCES disaster_log(disaster_log_id) ON DELETE CASCADE,
    inventory_txn_id UUID REFERENCES inventory_txn(inventory_txn_id) ON DELETE CASCADE,
    file_url TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(app_user_id) ON DELETE SET NULL,
    -- ADR-0057 취소 표시(행 단위 취소 D): 잘못 올린 사진. 최소 1장 규칙은 API 계층에서 검사
    cancelled_at TIMESTAMPTZ,
    cancelled_by UUID REFERENCES app_user(app_user_id) ON DELETE SET NULL,
    cancel_reason TEXT,
    CONSTRAINT chk_evidence_photo_one_target CHECK (num_nonnulls(disaster_log_id, inventory_txn_id) = 1),
    CONSTRAINT chk_evidence_photo_cancel_reason CHECK (cancelled_at IS NULL OR cancel_reason IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS idx_evidence_photo_disaster ON evidence_photo(disaster_log_id);
CREATE INDEX IF NOT EXISTS idx_evidence_photo_inventory_txn ON evidence_photo(inventory_txn_id);

-- [3-1] 기존 단일 사진 열의 값을 새 테이블로 옮긴다(값이 있을 때만 1행 생성)
INSERT INTO evidence_photo (disaster_log_id, file_url)
SELECT disaster_log_id, evidence_photo_url FROM disaster_log
WHERE evidence_photo_url IS NOT NULL;

INSERT INTO evidence_photo (inventory_txn_id, file_url)
SELECT inventory_txn_id, evidence_photo_url FROM inventory_txn
WHERE evidence_photo_url IS NOT NULL AND txn_type = 'DISPOSAL';

-- [3-2] 검사: 옮기지 못한 값이 없는지 확인(건수가 일치해야 한다)
DO $$
DECLARE
    n_disaster_src BIGINT; n_disaster_dst BIGINT;
    n_txn_src BIGINT; n_txn_dst BIGINT;
BEGIN
    SELECT count(*) INTO n_disaster_src FROM disaster_log WHERE evidence_photo_url IS NOT NULL;
    SELECT count(*) INTO n_disaster_dst FROM evidence_photo WHERE disaster_log_id IS NOT NULL;
    IF n_disaster_src <> n_disaster_dst THEN
        RAISE EXCEPTION 'DDL 11 중단: disaster_log 증빙사진 이전 건수가 맞지 않다(원본 %, 이전 %).', n_disaster_src, n_disaster_dst;
    END IF;

    SELECT count(*) INTO n_txn_src FROM inventory_txn WHERE evidence_photo_url IS NOT NULL AND txn_type = 'DISPOSAL';
    SELECT count(*) INTO n_txn_dst FROM evidence_photo WHERE inventory_txn_id IS NOT NULL;
    IF n_txn_src <> n_txn_dst THEN
        RAISE EXCEPTION 'DDL 11 중단: inventory_txn(DISPOSAL) 증빙사진 이전 건수가 맞지 않다(원본 %, 이전 %).', n_txn_src, n_txn_dst;
    END IF;
END $$;

-- [3-3] 옮긴 뒤에만 이전 단일 사진 열을 없앤다
ALTER TABLE disaster_log DROP COLUMN IF EXISTS evidence_photo_url;
ALTER TABLE inventory_txn DROP COLUMN IF EXISTS evidence_photo_url;

-- [3-4] ADR-0104: 재해 피해면적 필수(진행 중 재해는 종료일만 비운다). 등록부 GG-15
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM disaster_log WHERE damaged_area_m2 IS NULL) THEN
        RAISE EXCEPTION 'DDL 11 중단: 피해면적이 비어 있는 재해 기록이 있다. 값을 채운 뒤 다시 실행하라.';
    END IF;
END $$;
ALTER TABLE disaster_log ALTER COLUMN damaged_area_m2 SET NOT NULL;

COMMIT;

-- ------------------------------------------------------------
-- 검증 쿼리 (적용 후)
-- SELECT table_name FROM information_schema.tables WHERE table_name IN ('field_assignment', 'evidence_photo');
-- SELECT column_name FROM information_schema.columns WHERE table_name = 'cost_log' AND column_name = 'recognition_basis';
-- SELECT column_name FROM information_schema.columns WHERE table_name IN ('disaster_log','inventory_txn') AND column_name = 'evidence_photo_url'; -- 0행이어야 함
-- SELECT count(*) FROM disaster_log WHERE damaged_area_m2 IS NULL; -- 0
-- ------------------------------------------------------------
