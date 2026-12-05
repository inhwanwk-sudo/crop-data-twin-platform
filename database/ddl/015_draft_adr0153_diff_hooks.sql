-- DDL 15 (draft) — ADR-0153 차별화 로드맵 스키마 훅
-- BMD-0020: 차별화 제안①(말 한마디 원가장부)의 데이터 구조 자리만 지금 선점한다.
-- 기능(음성 인식·LLM 추출·확인카드 화면)은 구현하지 않는다 — 전부 nullable/기존 기본값이라
-- 기존 Core/Extended 화면·API·집계 동작에 아무 영향이 없다.
--
-- 적용 순서: DDL 9 → 10 → 11 → 12 → 13 → 14 → 15. field_alias.created_by/updated_by/cancelled_by는
-- DDL 10 적용 후의 app_user 모양(기본키 app_user_id UUID, 로그인 식별자 user_id TEXT)을 전제로
-- app_user(app_user_id)를 참조한다(2026-11-04 적용 전 점검에서 app_user(user_id) 참조 오류를 발견·수정).

BEGIN;

-- ---- work_log: 입력방식·원문·추출신뢰도 ----
ALTER TABLE work_log
    ADD COLUMN input_method TEXT NOT NULL DEFAULT 'FORM'
        CHECK (input_method IN ('FORM', 'TEXT', 'VOICE')),
    ADD COLUMN raw_input_text TEXT,
    ADD COLUMN extraction_confidence NUMERIC
        CHECK (extraction_confidence IS NULL OR (extraction_confidence >= 0 AND extraction_confidence <= 1));

COMMENT ON COLUMN work_log.input_method IS
    'ADR-0153: FORM=기존 화면 직접 입력(기본값, 기존 동작과 동일). TEXT/VOICE는 BMD-0020 제안①(말 한마디 원가장부) 구현 시점에 사용 — 현재는 어떤 화면·API도 이 값을 TEXT/VOICE로 쓰지 않는다.';
COMMENT ON COLUMN work_log.raw_input_text IS
    'ADR-0153: 구조화 이전 원문(자유 문장 타이핑 또는 음성받아쓰기). FORM 입력에는 항상 NULL.';
COMMENT ON COLUMN work_log.extraction_confidence IS
    'ADR-0153: AI 추출 신뢰도(0~1). FORM 입력에는 항상 NULL. work_log_history에 이미 있는 보정 기록 구조를 그대로 재사용하므로 별도 보정 이력 테이블은 만들지 않는다(change_reason에 보정 사유를 적는 컨벤션).';

-- ---- field_alias: 필지 별칭(사용자별 구어체 명칭, "윗논"·"큰배미" 등) ----
CREATE TABLE field_alias (
    field_alias_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    field_id UUID NOT NULL REFERENCES field(field_id) ON DELETE CASCADE,
    alias_text TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(app_user_id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by UUID REFERENCES app_user(app_user_id) ON DELETE SET NULL,
    -- ADR-0057 취소 표시(행 단위 취소 D): 취소된 행은 모든 집계·매칭에서 제외
    cancelled_at TIMESTAMPTZ,
    cancelled_by UUID REFERENCES app_user(app_user_id) ON DELETE SET NULL,
    cancel_reason TEXT,
    CONSTRAINT chk_field_alias_cancel_reason CHECK (cancelled_at IS NULL OR cancel_reason IS NOT NULL),
    UNIQUE (field_id, alias_text)
);

COMMENT ON TABLE field_alias IS
    'ADR-0153/BMD-0020: 필지별 복수 별칭. 제안①의 자유 문장·음성 구조화 단계에서 "윗논"→field_id 매칭에 쓸 예정(구현은 MVP 완성 후). 현재는 등록·조회 화면이 없다.';

CREATE INDEX idx_field_alias_field_id ON field_alias(field_id);

COMMIT;
