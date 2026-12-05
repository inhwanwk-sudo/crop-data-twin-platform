-- ============================================================
-- DDL 21 초안 — ADR-0164
--   ① phone_otp (OTP 발급 이력, FR-AUTH-27 / ADR-0093)
--   ② audit_log.entity_ref (문자열 키 엔터티 감사: crop_cycle 등, FR-AUTH-25)
--   ③ observation_photo 취소 열 (ADR-0057 패턴, ADR-0163 결정 4 / ADR-0157 §2)
-- 상태: 초안(미적용). 임시 스키마에서 001·004~021 순서 빌드로 검증하고,
--       운영 farm_db 적용은 Gate 5(배포) 시작 시 별도 승인 후 진행한다.
-- 전제: DDL 10 이후 app_user 기본키는 app_user_id 이다.
-- ============================================================

BEGIN;

-- ① OTP 발급 이력 (평문 코드 저장 금지: code_hash 만 저장)
CREATE TABLE phone_otp (
    otp_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    phone_number TEXT NOT NULL,
    code_hash TEXT NOT NULL,
    issued_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL DEFAULT (now() + interval '3 minutes'),
    attempt_count INTEGER NOT NULL DEFAULT 0 CHECK (attempt_count >= 0),
    invalidated_at TIMESTAMPTZ,          -- 확인 실패 5회·재발급 시
    verified_at TIMESTAMPTZ,             -- 확인 성공 시각
    consumed_at TIMESTAMPTZ,             -- 가입·재설정 요청이 이 확인을 사용한 시각(1회 소비)
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT chk_phone_otp_expiry CHECK (expires_at > issued_at),
    CONSTRAINT chk_phone_otp_consumed_after_verified CHECK (consumed_at IS NULL OR verified_at IS NOT NULL)
);
CREATE INDEX idx_phone_otp_phone_issued ON phone_otp(phone_number, issued_at);
COMMENT ON TABLE phone_otp IS
    'ADR-0093/0164: OTP 발급 이력. 6자리·유효 3분·재발송 1분 간격 일 5회·확인 실패 5회 무효화·확인 후 1회 소비. 코드 평문 저장 금지.';

-- ② 감사로그 문자열 키 참조: entity_id(UUID) 또는 entity_ref(TEXT) 정확히 하나
ALTER TABLE audit_log ADD COLUMN entity_ref TEXT;
ALTER TABLE audit_log ALTER COLUMN entity_id DROP NOT NULL;
ALTER TABLE audit_log ADD CONSTRAINT chk_audit_log_entity_key
    CHECK (num_nonnulls(entity_id, entity_ref) = 1);
COMMENT ON COLUMN audit_log.entity_ref IS
    'ADR-0164: 문자열 기본키 엔터티(crop_cycle.crop_cycle_id 등)의 감사 대상 키. entity_id 와 둘 중 정확히 하나만 채운다.';

-- ③ observation_photo 취소 열 (work_log_photo 와 같은 패턴)
ALTER TABLE observation_photo ADD COLUMN cancelled_at TIMESTAMPTZ;
ALTER TABLE observation_photo ADD COLUMN cancelled_by UUID REFERENCES app_user(app_user_id) ON DELETE SET NULL;
ALTER TABLE observation_photo ADD COLUMN cancel_reason TEXT;
ALTER TABLE observation_photo ADD CONSTRAINT chk_observation_photo_cancel_reason
    CHECK (cancelled_at IS NULL OR cancel_reason IS NOT NULL);

COMMIT;
