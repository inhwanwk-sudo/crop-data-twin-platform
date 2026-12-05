-- ============================================================
-- DDL 24 초안 — ADR-0169 결정 2: OTP 확인에 묶인 1회용 signup_token (QA-D-023)
-- 상태: 초안(미적용). 임시 스키마에서 001·004~024 빌드로 검증, 운영 적용은 Gate 5 별도 승인.
-- 토큰 평문은 저장하지 않는다(응답에 한 번만). 번호는 phone_number 행에, 용도는 token_purpose 에 묶인다.
-- 유효시간(확인 후 30분)과 1회 소비는 기존 verified_at·consumed_at 으로 판정한다.
-- ============================================================
BEGIN;
ALTER TABLE phone_otp ADD COLUMN token_hash TEXT;
ALTER TABLE phone_otp ADD COLUMN token_purpose TEXT
    CHECK (token_purpose IS NULL OR token_purpose IN ('SIGNUP', 'PASSWORD_RESET'));
ALTER TABLE phone_otp ADD CONSTRAINT chk_phone_otp_token_pair
    CHECK ((token_hash IS NULL) = (token_purpose IS NULL));
CREATE UNIQUE INDEX uq_phone_otp_token_hash ON phone_otp(token_hash) WHERE token_hash IS NOT NULL;
COMMENT ON COLUMN phone_otp.token_hash IS 'ADR-0169: signup_token 의 SHA-256 해시(평문 저장 금지). OTP 확인 성공 시 발급.';
COMMENT ON COLUMN phone_otp.token_purpose IS 'ADR-0169: 토큰 용도 SIGNUP / PASSWORD_RESET';
COMMIT;
