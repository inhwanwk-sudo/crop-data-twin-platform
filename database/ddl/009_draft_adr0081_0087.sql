-- ============================================================
-- DDL 9 초안 — ADR-0081(인증·세션), ADR-0084·0087(사진 취소), ADR-0082·0089(접속기록 보관),
--              ADR-0091(재설정·잠금 해제 기록 코드), ADR-0092(회원가입 동의 이력·본인 확인 시각)
-- 상태: 초안(제안). 설계 승인 전에는 실행하지 않는다. 승인 시 임시 스키마 드라이런 후 BEGIN/COMMIT.
-- 적용 순서: DDL 9 → DDL 10 (010_migration_app_user_pk.sql). DDL 10은 기본키 변경을 포함한다.
-- 원칙: 신규 열은 NULL 허용 또는 기본값 있음. 신규 테이블은 IF NOT EXISTS. 기존 열 삭제 없음.
--       access_log·auth_refresh_token은 DDL 001에 이미 있다(0행). 001은 이 초안의 열 이름으로 고쳤다(2026-10-06).
--       실 DB에는 001의 이전 형태(accessed_at, ip_address, action, detail JSONB / 회전 열 없음)로 만들어져 있어
--       아래 [1] 전환 블록으로 맞춘다. 전환 블록은 이전 형태가 있을 때만 동작하므로 여러 번 실행해도 안전하다.
-- 주의: 이 파일의 FK는 DDL 10 이전 기준(app_user의 기본키 user_id, UUID)으로 적는다.
-- ============================================================

BEGIN;

-- ADR-0081: 로그인 실패 잠금
ALTER TABLE app_user ADD COLUMN IF NOT EXISTS failed_login_count INTEGER NOT NULL DEFAULT 0 CHECK (failed_login_count >= 0);
ALTER TABLE app_user ADD COLUMN IF NOT EXISTS locked_until TIMESTAMPTZ;

-- ADR-0092: 본인 휴대폰 인증 완료 시각(가입 시 OTP 확인 후 기록). phone_number 자체는 기존 열 사용
ALTER TABLE app_user ADD COLUMN IF NOT EXISTS phone_verified_at TIMESTAMPTZ;

-- ------------------------------------------------------------
-- [1] 전환: 001 이전 형태의 access_log / auth_refresh_token을 이 초안의 형태로 맞춘다.
--     대상 행이 없어야 한다(확인된 실 DB 상태: 0행). 행이 있으면 중단한다.
-- ------------------------------------------------------------
DO $$
DECLARE
    n BIGINT;
BEGIN
    -- access_log: 이전 열 이름이 남아 있을 때만 전환
    IF EXISTS (SELECT 1 FROM information_schema.columns
               WHERE table_schema = current_schema() AND table_name = 'access_log' AND column_name = 'accessed_at') THEN
        SELECT count(*) INTO n FROM access_log;
        IF n > 0 THEN
            RAISE EXCEPTION 'DDL 9 중단: access_log에 %건이 있어 열 전환을 할 수 없다. 별도 설계 필요.', n;
        END IF;
        ALTER TABLE access_log RENAME COLUMN accessed_at TO occurred_at;
        ALTER TABLE access_log RENAME COLUMN ip_address TO client_ip;
        ALTER TABLE access_log ALTER COLUMN client_ip TYPE INET USING NULLIF(client_ip, '')::INET;
        ALTER TABLE access_log RENAME COLUMN action TO action_code;
        ALTER TABLE access_log ALTER COLUMN action_code SET NOT NULL;
        ALTER TABLE access_log ALTER COLUMN detail TYPE TEXT USING detail::TEXT;
        ALTER TABLE access_log ADD COLUMN IF NOT EXISTS login_identifier TEXT;
        ALTER TABLE access_log ADD CONSTRAINT access_log_action_code_check CHECK (action_code IN (
            'LOGIN_SUCCESS', 'LOGIN_FAILED', 'LOGOUT', 'REFRESH_REUSED', 'ACCOUNT_LOCKED',
            'ACCOUNT_UNLOCKED', 'PASSWORD_TEMP_ISSUED',
            'SIGNUP_COMPLETED', 'OTP_SENT', 'OTP_FAILED'));
    END IF;

    -- auth_refresh_token: 회전·재사용 감지 열 추가
    IF EXISTS (SELECT 1 FROM information_schema.columns
               WHERE table_schema = current_schema() AND table_name = 'auth_refresh_token' AND column_name = 'refresh_token_id')
       AND NOT EXISTS (SELECT 1 FROM information_schema.columns
               WHERE table_schema = current_schema() AND table_name = 'auth_refresh_token' AND column_name = 'family_id') THEN
        SELECT count(*) INTO n FROM auth_refresh_token;
        IF n > 0 THEN
            RAISE EXCEPTION 'DDL 9 중단: auth_refresh_token에 %건이 있어 열 추가 전에 확인이 필요하다.', n;
        END IF;
        ALTER TABLE auth_refresh_token ADD COLUMN family_id UUID NOT NULL;
        ALTER TABLE auth_refresh_token ADD COLUMN used_at TIMESTAMPTZ;
        ALTER TABLE auth_refresh_token ADD COLUMN revoke_reason TEXT;
        ALTER TABLE auth_refresh_token ADD CONSTRAINT auth_refresh_token_token_hash_key UNIQUE (token_hash);
    END IF;
END $$;

-- ------------------------------------------------------------
-- [2] 테이블이 없는 DB(새로 만드는 경우)를 위한 생성. 이미 있으면 건너뛴다.
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS auth_refresh_token (
    refresh_token_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES app_user(user_id) ON DELETE CASCADE,
    token_hash TEXT NOT NULL UNIQUE,          -- SHA-256 해시. 평문 저장 금지
    family_id UUID NOT NULL,
    issued_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL,
    used_at TIMESTAMPTZ,
    revoked_at TIMESTAMPTZ,
    revoke_reason TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_auth_refresh_token_user ON auth_refresh_token(user_id);
CREATE INDEX IF NOT EXISTS idx_auth_refresh_token_family ON auth_refresh_token(family_id);

CREATE TABLE IF NOT EXISTS access_log (
    access_log_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    login_identifier TEXT,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    client_ip INET,
    action_code TEXT NOT NULL CHECK (action_code IN (
        'LOGIN_SUCCESS', 'LOGIN_FAILED', 'LOGOUT', 'REFRESH_REUSED', 'ACCOUNT_LOCKED',
        'ACCOUNT_UNLOCKED', 'PASSWORD_TEMP_ISSUED',
        'SIGNUP_COMPLETED', 'OTP_SENT', 'OTP_FAILED'
    )),
    detail TEXT
);
CREATE INDEX IF NOT EXISTS idx_access_log_user_time ON access_log(user_id, occurred_at);

-- ADR-0092: 회원가입 동의 이력(사용자별, 추가만 허용). 약관 버전과 동의 시각을 남긴다.
-- 농가 단위 데이터 이용 동의(consent_log, BMD-0019)와 구분된다.
CREATE TABLE IF NOT EXISTS user_terms_consent_log (
    user_terms_consent_log_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES app_user(user_id) ON DELETE CASCADE,
    term_code TEXT NOT NULL CHECK (term_code IN ('TERMS_OF_SERVICE', 'PRIVACY_COLLECTION', 'MARKETING_RECEIPT')),
    term_version TEXT NOT NULL,               -- 동의 당시 약관 버전
    agreed BOOLEAN NOT NULL,                  -- 동의 여부. 철회도 새 행으로 남긴다(수정·삭제 없음)
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    client_ip INET
);
CREATE INDEX IF NOT EXISTS idx_user_terms_consent_log_user ON user_terms_consent_log(user_id, term_code, occurred_at);

-- ADR-0087·ADR-0084: 작업일지 사진 취소(물리 삭제 금지, ADR-0019)
ALTER TABLE work_log_photo ADD COLUMN IF NOT EXISTS cancelled_at TIMESTAMPTZ;
ALTER TABLE work_log_photo ADD COLUMN IF NOT EXISTS cancelled_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL;
ALTER TABLE work_log_photo ADD COLUMN IF NOT EXISTS cancel_reason TEXT;
ALTER TABLE work_log_photo DROP CONSTRAINT IF EXISTS chk_work_log_photo_cancel_reason;
ALTER TABLE work_log_photo ADD CONSTRAINT chk_work_log_photo_cancel_reason
    CHECK (cancelled_at IS NULL OR cancel_reason IS NOT NULL);

-- ------------------------------------------------------------
-- ADR-0093 (OTP 발송·확인 테이블) — 발송 사업자 확정 후 추가. 지금은 실행하지 않는다.
-- CREATE TABLE phone_otp (otp_id UUID PK, phone_number TEXT NOT NULL, code_hash TEXT NOT NULL,
--     issued_at TIMESTAMPTZ NOT NULL, expires_at TIMESTAMPTZ NOT NULL,  -- 3분(제안)
--     attempt_count INTEGER NOT NULL DEFAULT 0, invalidated_at TIMESTAMPTZ);
-- ------------------------------------------------------------

COMMIT;

-- 검증 쿼리(적용 후)
-- SELECT table_name FROM information_schema.tables WHERE table_name IN ('auth_refresh_token','access_log','user_terms_consent_log');
