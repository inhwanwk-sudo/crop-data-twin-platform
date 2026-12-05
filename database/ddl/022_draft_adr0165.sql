-- ============================================================
-- DDL 22 초안 — ADR-0165: 임시 비밀번호 변경 강제
-- 상태: 초안(미적용). 임시 스키마에서 001·004~022 빌드로 검증, 운영 적용은 Gate 5 별도 승인.
-- ============================================================
BEGIN;
ALTER TABLE app_user ADD COLUMN must_change_password BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE app_user ADD COLUMN password_changed_at TIMESTAMPTZ;
COMMENT ON COLUMN app_user.must_change_password IS 'ADR-0165: 임시 비밀번호 발급 시 TRUE, 변경 전 보호 API 403 PASSWORD_CHANGE_REQUIRED';
COMMIT;
