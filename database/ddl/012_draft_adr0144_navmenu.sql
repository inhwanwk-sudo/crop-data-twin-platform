-- ============================================================
-- DDL 12 초안 — ADR-0144(메뉴 내비게이션 DB화 + 메뉴 관리 화면 설계 v1.0, 2단계)
-- 상태: 초안(제안). 설계 승인 전에는 실행하지 않는다. 승인 시 임시 스키마 드라이런 후 BEGIN/COMMIT.
-- 적용 순서: DDL 9 → DDL 10 → DDL 11 → DDL 12. 이 파일은 DDL 10 적용 후의 app_user 모양
--           (기본키 app_user_id UUID, 로그인 식별자 user_id TEXT UNIQUE)을 전제로 한다.
-- 범위: ADR-0143(1단계, Sidebar GROUPS를 3개 템플릿에 통일)이 하드코딩한 메뉴 구조를
--       DB 테이블로 옮기기 위한 신규 테이블 1개만 추가한다. 기존 테이블/열 변경 없음.
-- 신규 Permission 코드(NAV_MENU_MANAGE)는 "제안" 상태이며 Permission 매핑표 v1.10에는
-- 아직 반영하지 않았다(ADR-0144 참조) — 이 DDL은 그 코드를 FK/ENUM으로 강제하지 않는다
-- (permission_code는 자유 TEXT이며, 공식화 전까지는 애플리케이션 계층에서만 의미를 갖는다).
-- ============================================================

BEGIN;

-- ------------------------------------------------------------
-- [1] ADR-0144: 메뉴 내비게이션 테이블
--     parent_id가 NULL이면 그룹(1단계, 예: '영농관리'), NOT NULL이면 그 그룹의 하위메뉴(2단계).
--     3단계 이상 깊이는 현재 설계 범위 밖(ADR-0143의 GROUPS가 2단계였던 것과 동일하게 맞춘다).
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS nav_menu (
    nav_menu_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    parent_id UUID REFERENCES nav_menu(nav_menu_id) ON DELETE CASCADE,
    menu_key TEXT NOT NULL,          -- 그룹 라벨(예: '영농관리') 또는 하위메뉴 라벨(예: '필지 관리')
    icon TEXT,                       -- 그룹 전용(이모지/아이콘 키). 하위메뉴는 NULL
    screen_prefix TEXT,              -- 하위메뉴 전용(예: 'SCR-FIELD'). 그룹은 NULL
    sort_order INTEGER NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT true,
    permission_code TEXT,            -- 선택: 이 메뉴를 보려면 필요한 권한(미정이면 전체 공개). 제안 코드는 ADR-0144 참조
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by UUID REFERENCES app_user(app_user_id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by UUID REFERENCES app_user(app_user_id) ON DELETE SET NULL,
    -- ADR-0057 취소 표시(행 단위 취소 D, 13개 테이블과 같은 패턴): 사용중지. 물리 삭제하지 않는다
    deactivated_at TIMESTAMPTZ,
    deactivated_by UUID REFERENCES app_user(app_user_id) ON DELETE SET NULL,
    deactivate_reason TEXT,
    CONSTRAINT chk_nav_menu_deactivate_reason CHECK (deactivated_at IS NULL OR deactivate_reason IS NOT NULL),
    -- 그룹은 icon을 갖고 screen_prefix는 없어야 하며, 하위메뉴는 그 반대다(모양 혼동 방지)
    CONSTRAINT chk_nav_menu_group_or_child CHECK (
        (parent_id IS NULL AND screen_prefix IS NULL) OR
        (parent_id IS NOT NULL AND icon IS NULL)
    )
);
CREATE INDEX IF NOT EXISTS idx_nav_menu_parent ON nav_menu(parent_id);
CREATE INDEX IF NOT EXISTS idx_nav_menu_screen_prefix ON nav_menu(screen_prefix);
-- 같은 부모 아래 활성 메뉴의 라벨 중복 방지(사용중지된 행은 재사용 가능하도록 부분 인덱스로)
CREATE UNIQUE INDEX IF NOT EXISTS uq_nav_menu_active_label
    ON nav_menu(COALESCE(parent_id::text, ''), menu_key) WHERE deactivated_at IS NULL;

-- ------------------------------------------------------------
-- [2] 초기 데이터: ADR-0143이 통일한 GROUPS(7개 그룹, 22개 하위메뉴)를 그대로 옮긴다.
--     순서(sort_order)는 GROUPS 배열의 선언 순서를 그대로 따른다.
-- ------------------------------------------------------------
WITH g AS (
    INSERT INTO nav_menu (menu_key, icon, sort_order) VALUES
        ('홈', '🏠', 1),
        ('영농관리', '🌱', 2),
        ('생산관리', '📦', 3),
        ('판매·정산', '💰', 4),
        ('경영관리', '📈', 5),
        ('기준정보관리', '📋', 6),
        ('설정', '⚙', 7)
    RETURNING nav_menu_id, menu_key
)
INSERT INTO nav_menu (parent_id, menu_key, screen_prefix, sort_order)
SELECT g.nav_menu_id, v.label, v.screen_prefix, v.sort_order
FROM (VALUES
    ('홈', 'SCR-HOME', '홈', 1), ('홈', 'SCR-NOTIF', '알림', 2),
    ('영농관리', 'SCR-FIELD', '필지 관리', 1), ('영농관리', 'SCR-CYCLE', '작형 관리', 2),
    ('영농관리', 'SCR-PLAN', '영농계획', 3), ('영농관리', 'SCR-WORK', '작업 관리', 4),
    ('영농관리', 'SCR-GROW', '생육 관리', 5), ('영농관리', 'SCR-PEST', '병해충 관리', 6),
    ('영농관리', 'SCR-DISASTER', '재해 관리', 7),
    ('생산관리', 'SCR-MATERIAL', '자재 관리', 1), ('생산관리', 'SCR-LABOR', '인력 관리', 2),
    ('생산관리', 'SCR-EQUIP', '장비 관리', 3), ('생산관리', 'SCR-HARV', '수확 관리', 4),
    ('생산관리', 'SCR-QUAL', '품질 관리', 5), ('생산관리', 'SCR-STORE', '저장 관리', 6),
    ('판매·정산', 'SCR-SALE', '판매 관리', 1), ('판매·정산', 'SCR-SETTLE', '정산 관리', 2),
    ('판매·정산', 'SCR-RISK', '시장위험', 3),
    ('경영관리', 'SCR-COST', '비용 관리', 1), ('경영관리', 'SCR-PROFIT', '손익 분석', 2),
    ('기준정보관리', 'SCR-MASTER', '기준정보 코드 관리', 1), ('기준정보관리', 'SCR-ACCOUNT', '계정/권한 관리', 2),
    ('기준정보관리', 'SCR-AUTHROLE', '사용자·권한', 3), ('기준정보관리', 'SCR-CLOSE', '마감 관리', 4),
    ('설정', 'SCR-MENU', '메뉴 관리', 1)
) AS v(group_key, screen_prefix, label, sort_order)
JOIN g ON g.menu_key = v.group_key;

-- [2-1] 검사: 그룹 7개 + 하위메뉴 25개(홈 2, 영농 7, 생산 6, 판매정산 3, 경영 2, 기준정보 4, 설정 1)
DO $$
DECLARE
    n_groups BIGINT; n_children BIGINT;
BEGIN
    SELECT count(*) INTO n_groups FROM nav_menu WHERE parent_id IS NULL;
    SELECT count(*) INTO n_children FROM nav_menu WHERE parent_id IS NOT NULL;
    IF n_groups <> 7 THEN
        RAISE EXCEPTION 'DDL 12 중단: 그룹 수가 7이 아니다(실제 %).', n_groups;
    END IF;
    IF n_children <> 25 THEN
        RAISE EXCEPTION 'DDL 12 중단: 하위메뉴 수가 25가 아니다(실제 %).', n_children;
    END IF;
END $$;

COMMIT;

-- ------------------------------------------------------------
-- 검증 쿼리 (적용 후)
-- SELECT table_name FROM information_schema.tables WHERE table_name = 'nav_menu';
-- SELECT g.menu_key AS group_label, c.menu_key AS child_label, c.screen_prefix, c.sort_order
--   FROM nav_menu g JOIN nav_menu c ON c.parent_id = g.nav_menu_id
--   ORDER BY g.sort_order, c.sort_order;
-- SELECT count(*) FROM nav_menu WHERE parent_id IS NULL;      -- 7
-- SELECT count(*) FROM nav_menu WHERE parent_id IS NOT NULL;  -- 25
-- ------------------------------------------------------------
