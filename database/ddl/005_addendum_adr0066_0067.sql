-- ============================================================
-- 2026-10-04 DDL 5 addendum — ADR-0066(안전재고 기준), ADR-0067(인건비 단가 유형·시간 환산)
-- 승인: 2026-10-04. 모든 변경은 NULL 허용 또는 신규 테이블이며 기존 컬럼은 바꾸지 않는다.
-- 적용 전 검증: 임시 스키마에서 전체 빌드 후 적용(실DB 적용은 별도 실행 기록 참고).
-- ============================================================

-- ADR-0066: 농장별 자재 최소 재고(기준 수량). 기준 변경은 새 행, 이전 행은 effective_end_date로 종료
CREATE TABLE IF NOT EXISTS material_safety_stock (
    material_safety_stock_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    farm_business_id UUID NOT NULL REFERENCES farm_business(farm_business_id) ON DELETE CASCADE,
    material_detail_code_id UUID REFERENCES code_detail(detail_id) ON DELETE SET NULL, -- 상세코드 승격 후 사용, 현재는 NULL 가능
    material_name TEXT NOT NULL,
    unit TEXT NOT NULL,
    min_qty NUMERIC NOT NULL CHECK (min_qty >= 0),
    effective_start_date DATE NOT NULL,
    effective_end_date DATE,
    reason TEXT,
    material_type TEXT CHECK (material_type IS NULL OR material_type IN ('FERTILIZER', 'PESTICIDE', 'SEED', 'OTHER')), -- ADR-0077 DDL 7
    material_name_key TEXT, -- ADR-0077 DDL 7: 정규화 품목명 키
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(user_id) ON DELETE SET NULL,
    UNIQUE (farm_business_id, material_name, unit, effective_start_date)
);
CREATE INDEX IF NOT EXISTS idx_material_safety_stock_lookup
    ON material_safety_stock (farm_business_id, material_name, unit);

-- ADR-0067: 인력 투입 단가 기준. NULL은 DAY로 해석(기존 행 보존). JOB = 도급 금액(현금·경영원가 동일)
ALTER TABLE labor_usage ADD COLUMN IF NOT EXISTS pay_basis TEXT
    CHECK (pay_basis IN ('DAY', 'JOB'));

-- ADR-0067: 하루 환산 시간(시간 입력을 일 수로 제안할 때만 사용). 기본 8시간
ALTER TABLE farm_business ADD COLUMN IF NOT EXISTS labor_hours_per_day NUMERIC DEFAULT 8
    CHECK (labor_hours_per_day IS NULL OR (labor_hours_per_day >= 1 AND labor_hours_per_day <= 24));
