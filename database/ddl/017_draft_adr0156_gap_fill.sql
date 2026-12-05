-- ============================================================
-- DDL 17 초안 — ADR-0156 (FR 문장 대비 설계 공백 보강, 스키마 부분)
-- 상태: **2026-11-14 live farm_db 적용 완료**(임시 DB 빌드 검증 후, 적용 전 public 스키마 백업).
-- 적용 순서: DDL 9 → … → 16 → 17 → 18(시드). app_user 는 DDL 10 적용 후 모양(기본키 app_user_id UUID,
--           로그인 식별자 user_id TEXT)을 전제로 app_user(app_user_id)를 참조한다.
-- 범위: ① field.drainage_type·address·lot_number ② field_plot + crop_cycle.field_plot_id ③ otp_provider_config
--       ④ profit_summary 손익 항목 4개 ⑤ disaster_log.symptom_detail_id ⑥ nav_menu 1행(SCR-MASTER-05)
-- 기존 컬럼 변경·삭제 없음. 신규 컬럼은 nullable 또는 기본값이라 기존 동작에 영향이 없다.
-- ============================================================

BEGIN;

-- [1] FR-FIELD-01 배수상태
ALTER TABLE field
    ADD COLUMN drainage_type TEXT
        CHECK (drainage_type IS NULL OR drainage_type IN ('GOOD', 'FAIR', 'POOR'));
COMMENT ON COLUMN field.drainage_type IS
    'ADR-0156: 배수상태 GOOD(양호)/FAIR(보통)/POOR(불량). NULL=미입력(기존 행).';

-- [1-2] SCR-FIELD-01 필드표에만 있던 주소·지번
ALTER TABLE field ADD COLUMN address TEXT, ADD COLUMN lot_number TEXT;
COMMENT ON COLUMN field.address IS 'ADR-0156: 필지 주소(선택, 텍스트). 위치 좌표는 location(geometry).';
COMMENT ON COLUMN field.lot_number IS 'ADR-0156: 지번(선택, 텍스트).';

-- [2] FR-FIELD-02 재배구획
CREATE TABLE field_plot (
    plot_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    field_id UUID NOT NULL REFERENCES field(field_id) ON DELETE RESTRICT,
    plot_code TEXT NOT NULL,
    plot_name TEXT,
    area_m2 NUMERIC NOT NULL CHECK (area_m2 > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(app_user_id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    cancelled_at TIMESTAMPTZ,
    cancelled_by UUID REFERENCES app_user(app_user_id) ON DELETE SET NULL,
    cancel_reason TEXT,
    CONSTRAINT chk_field_plot_cancel_reason CHECK (cancelled_at IS NULL OR cancel_reason IS NOT NULL)
);
-- 필지 안에서 구획 코드는 유일(취소된 구획 코드는 재사용 가능하도록 활성 행에만 적용)
CREATE UNIQUE INDEX uq_field_plot_code_active ON field_plot(field_id, plot_code) WHERE cancelled_at IS NULL;
CREATE INDEX idx_field_plot_field_id ON field_plot(field_id);
COMMENT ON TABLE field_plot IS 'ADR-0156: 필지 내 재배구획. 구획 면적 합 ≤ 필지 면적은 애플리케이션 규칙(422).';

ALTER TABLE crop_cycle
    ADD COLUMN field_plot_id UUID REFERENCES field_plot(plot_id) ON DELETE RESTRICT;
CREATE INDEX idx_crop_cycle_field_plot_id ON crop_cycle(field_plot_id);
COMMENT ON COLUMN crop_cycle.field_plot_id IS
    'ADR-0156: 재배구획(선택). 지정 시 plot_code 는 서버가 구획 코드로 채우는 읽기용 사본이다. crop_cycle_id 구성(ADR-0050)은 불변.';

-- [3] FR-AUTH-27 OTP 발송 사업자·위탁 고지
CREATE TABLE otp_provider_config (
    provider_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    provider_name TEXT NOT NULL,
    entrusted_task TEXT NOT NULL DEFAULT 'OTP 문자 발송',
    entrustment_notice TEXT NOT NULL,
    notice_version TEXT NOT NULL,
    effective_start_date DATE NOT NULL,
    effective_end_date DATE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(app_user_id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by UUID REFERENCES app_user(app_user_id) ON DELETE SET NULL,
    CONSTRAINT chk_otp_provider_dates CHECK (effective_end_date IS NULL OR effective_end_date >= effective_start_date)
);
-- 활성 사업자는 동시에 1개만(변경은 새 행 등록 + 직전 행 종료·비활성, ADR-0054 패턴 C)
CREATE UNIQUE INDEX uq_otp_provider_single_active ON otp_provider_config((is_active)) WHERE is_active;
COMMENT ON TABLE otp_provider_config IS 'ADR-0156: OTP 발송 사업자와 개인정보 처리 위탁 고지. 물리 삭제 없음.';

-- [4] FR-PROFIT-01 수익률, FR-COST-04/ADR-0037 보조금 유형별 손익 항목
ALTER TABLE profit_summary
    ADD COLUMN operating_offset_amount NUMERIC NOT NULL DEFAULT 0,
    ADD COLUMN other_income_amount NUMERIC NOT NULL DEFAULT 0,
    ADD COLUMN asset_investment_amount NUMERIC NOT NULL DEFAULT 0,
    ADD COLUMN profit_rate_pct NUMERIC;
COMMENT ON COLUMN profit_summary.operating_offset_amount IS
    'ADR-0156: 운영비 보전형 보조금 합계. total_cost_amount = 비용 합계 − 이 값.';
COMMENT ON COLUMN profit_summary.other_income_amount IS
    'ADR-0156: 소득 보전형 보조금(기타수익) 합계. 순이익 = 총매출 + 기타수익 − 총비용.';
COMMENT ON COLUMN profit_summary.asset_investment_amount IS
    'ADR-0156: 자산성 투자 지원 합계. 손익 계산에서 제외하고 별도 표시한다.';
COMMENT ON COLUMN profit_summary.profit_rate_pct IS
    'ADR-0156: 수익률(%) = 순이익 ÷ 총매출 × 100(소수 1자리). 총매출 0이면 NULL.';

-- [5] ADR-0038 재해 원인 + 피해증상
ALTER TABLE disaster_log
    ADD COLUMN symptom_detail_id UUID REFERENCES code_detail(detail_id) ON DELETE RESTRICT;
CREATE INDEX idx_disaster_log_symptom_detail_id ON disaster_log(symptom_detail_id);
COMMENT ON COLUMN disaster_log.symptom_detail_id IS
    'ADR-0156: 피해증상(권장 소속 DISASTER_TYPE 의 GROWTH_DAMAGE). disaster_detail_id 는 원인.';

-- [6] ADR-0144 메뉴: SCR-MASTER-05 (기준정보관리 그룹 5번째 하위메뉴)
INSERT INTO nav_menu (parent_id, menu_key, screen_prefix, sort_order)
SELECT g.nav_menu_id, 'OTP 발송 사업자', 'SCR-MASTER-05', 5
FROM nav_menu g
WHERE g.parent_id IS NULL AND g.menu_key = '기준정보관리';

DO $$
DECLARE n_children BIGINT;
BEGIN
    SELECT count(*) INTO n_children FROM nav_menu WHERE parent_id IS NOT NULL;
    IF n_children <> 26 THEN
        RAISE EXCEPTION 'DDL 17 중단: 하위메뉴 수가 26이 아니다(실제 %).', n_children;
    END IF;
END $$;

COMMIT;
