-- DDL 16 — ADR-0154 동의 모델 확장 스키마 훅 [2026-11-14 live farm_db 적용 완료]
-- BMD-0021: 피지컬 AI 영농 대비. consent_log에 약관 버전·데이터 범주·적용 범위 자리만 선점한다.
-- 전부 nullable 또는 기본값이라 기존 화면·API·집계 동작에 영향이 없다. 어떤 화면·API에서도 아직 쓰지 않는다.
-- 적용 순서: DDL 9~15 이후. 적용 전 throwaway 스키마에서 검증하고, 적용은 사용자 승인 후 진행한다.

BEGIN;

ALTER TABLE consent_log
    ADD COLUMN terms_version TEXT,
    ADD COLUMN data_category TEXT
        CHECK (data_category IS NULL OR data_category IN
               ('WORK_COST', 'FIELD_GEO', 'GROWTH_PHOTO', 'SENSOR_RAW', 'VOICE_RAW', 'SALES_PROFIT')),
    ADD COLUMN scope_type TEXT NOT NULL DEFAULT 'FARM'
        CHECK (scope_type IN ('FARM', 'FIELD', 'DEVICE')),
    ADD COLUMN scope_ref_id UUID,
    ADD CONSTRAINT chk_consent_log_scope_ref
        CHECK (scope_type <> 'FARM' OR scope_ref_id IS NULL);

COMMENT ON COLUMN consent_log.terms_version IS
    'ADR-0154: 동의한 문구의 버전. NULL=버전 관리 도입 전(MVP). ADR-0074 "확인 필요(후속)" 이행.';
COMMENT ON COLUMN consent_log.data_category IS
    'ADR-0154: 동의 대상 데이터 범주. NULL=범주 구분 없음(전체, 기존 행).';
COMMENT ON COLUMN consent_log.scope_type IS
    'ADR-0154: 적용 단위 FARM(기본, 기존 동작)/FIELD/DEVICE. FIELD·DEVICE는 피지컬 AI 구현 시점에 사용.';
COMMENT ON COLUMN consent_log.scope_ref_id IS
    'ADR-0154: scope_type이 FIELD/DEVICE일 때 대상 ID. FK 미설정(대상 테이블을 지금 고정하지 않음).';

COMMIT;
