-- ============================================================
-- DDL 19 초안 — ADR-0157 Idempotency-Key 저장소
-- 상태: 초안(미적용). 적용 전 임시 DB에서 001·004~018 이후 순서 빌드로 검증하고, 운영 DB 적용은 사용자 승인 후 진행한다.
-- 범위: 금전·승인 API(API 명세 §0.5.3)의 중복 요청 방지 기록 1개 테이블. 기존 테이블 변경 없음.
-- 이 테이블은 업무 기록이 아니라 처리 보조 기록이다. 48시간 보관 후 worker(idempotency_key_sweep)가 물리 삭제한다
-- (ADR-0019 물리 삭제 금지의 예외로 ADR-0157이 명시).
-- ============================================================

BEGIN;

CREATE TABLE idempotency_key (
    idempotency_key_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    key_value TEXT NOT NULL CHECK (char_length(key_value) BETWEEN 1 AND 128),
    app_user_id UUID NOT NULL REFERENCES app_user(app_user_id) ON DELETE CASCADE,
    http_method TEXT NOT NULL CHECK (http_method IN ('POST', 'PATCH', 'PUT')),
    request_path TEXT NOT NULL,
    request_hash TEXT NOT NULL,            -- 정규화 JSON(키 정렬) 요청 본문의 SHA-256
    response_status INTEGER,               -- NULL = 처리 중
    response_body JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL DEFAULT (now() + interval '48 hours'),
    CONSTRAINT uq_idempotency_key UNIQUE (app_user_id, key_value, http_method, request_path),
    CONSTRAINT chk_idempotency_done CHECK (response_status IS NULL OR response_status BETWEEN 200 AND 599)
);
CREATE INDEX idx_idempotency_key_expires_at ON idempotency_key(expires_at);

COMMENT ON TABLE idempotency_key IS
    'ADR-0157: 금전·승인 API 중복 요청 방지. 같은 키+같은 본문은 최초 응답 반환, 다른 본문·처리 중 중복은 409 IDEMPOTENCY_CONFLICT. 4xx 검증·권한 오류는 저장하지 않는다.';

COMMIT;
