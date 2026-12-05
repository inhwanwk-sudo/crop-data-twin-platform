-- ============================================================
-- DDL 18 시드 초안 — ADR-0156 결정 8 (기준정보·표준 작업코드·권한·Data Scope)
-- 상태: **2026-11-14 live farm_db 적용 완료**. 적용 순서: DDL 17 이후. 빈 테이블 전제(재실행 방지를 위해 시작 시 검사한다).
-- 생성 규칙: 분류 체계(group)마다 code_category 1행(category_group = category_code), 값은 code_detail.
--           2단계 이상은 parent_detail_id 로 연결한다. 이 파일은 생성기(scratchpad gen_seed018.py)의 출력이다.
-- 확정(2026-11-14 승인): WATER_COST=ETC·HARVEST_COST=POST_HARVEST 소속, SYS_ADMIN Data Scope=ALL_FARM (ADR-0156).
-- ============================================================

BEGIN;

DO $$ BEGIN
    IF EXISTS (SELECT 1 FROM code_category) OR EXISTS (SELECT 1 FROM permission) OR EXISTS (SELECT 1 FROM crop_master)
       OR EXISTS (SELECT 1 FROM work_code) THEN
        RAISE EXCEPTION 'DDL 18 중단: 시드 대상 테이블이 비어 있지 않다(이미 적용됐거나 데이터가 있음).';
    END IF;
END $$;

-- [1] code_category
INSERT INTO code_category (category_group, category_code, category_name) VALUES
    ('CROP_CATEGORY', 'CROP_CATEGORY', '작물 대분류'),
    ('COST_CATEGORY', 'COST_CATEGORY', '비용항목 대분류·상세'),
    ('UNIT_TYPE', 'UNIT_TYPE', '단위 대분류'),
    ('WORK_AREA', 'WORK_AREA', '작업영역'),
    ('GROWTH_STAGE', 'GROWTH_STAGE', '벼 생육단계'),
    ('CULTIVATION_TYPE', 'CULTIVATION_TYPE', '재배방식'),
    ('MATERIAL_TYPE', 'MATERIAL_TYPE', '자재 대분류'),
    ('SALES_CHANNEL', 'SALES_CHANNEL', '판매채널'),
    ('EQUIPMENT_TYPE', 'EQUIPMENT_TYPE', '장비 유형'),
    ('PEST_TYPE', 'PEST_TYPE', '병해충 유형'),
    ('DISASTER_TYPE', 'DISASTER_TYPE', '재해 유형'),
    ('QUALITY_GRADE_SYSTEM', 'QUALITY_GRADE_SYSTEM', '품질등급 체계');

-- [2] code_detail (대분류 값 → 상세 순서로 단계별 삽입)
-- CROP_CATEGORY
INSERT INTO code_detail (category_id, parent_detail_id, detail_code, detail_name, review_status)
SELECT c.category_id, p.detail_id, v.code, v.name, v.rs
FROM (VALUES
        (NULL, 'GRAIN', '식량작물', 'APPROVED'),
        (NULL, 'VEGETABLE', '채소류', 'APPROVED'),
        (NULL, 'TUBER', '서류', 'APPROVED')
    ) AS v(parent_code, code, name, rs)
JOIN code_category c ON c.category_group = 'CROP_CATEGORY' AND c.category_code = 'CROP_CATEGORY'
LEFT JOIN code_detail p ON p.category_id = c.category_id AND p.detail_code = v.parent_code;
-- COST_CATEGORY
INSERT INTO code_detail (category_id, parent_detail_id, detail_code, detail_name, review_status)
SELECT c.category_id, p.detail_id, v.code, v.name, v.rs
FROM (VALUES
        (NULL, 'MATERIAL', '자재비', 'APPROVED'),
        (NULL, 'LABOR', '인건비', 'APPROVED'),
        (NULL, 'EQUIPMENT', '장비비', 'APPROVED'),
        (NULL, 'POST_HARVEST', '수확후관리비', 'APPROVED'),
        (NULL, 'LOGISTICS', '유통비', 'APPROVED'),
        (NULL, 'ETC', '기타비용', 'APPROVED')
    ) AS v(parent_code, code, name, rs)
JOIN code_category c ON c.category_group = 'COST_CATEGORY' AND c.category_code = 'COST_CATEGORY'
LEFT JOIN code_detail p ON p.category_id = c.category_id AND p.detail_code = v.parent_code;
INSERT INTO code_detail (category_id, parent_detail_id, detail_code, detail_name, review_status)
SELECT c.category_id, p.detail_id, v.code, v.name, v.rs
FROM (VALUES
        ('MATERIAL', 'SEED_COST', '종자비', 'APPROVED'),
        ('MATERIAL', 'SEEDLING_COST', '육묘비', 'APPROVED'),
        ('MATERIAL', 'FERTILIZER_COST', '비료비', 'APPROVED'),
        ('MATERIAL', 'PESTICIDE_COST', '농약비', 'APPROVED'),
        ('LABOR', 'LABOR_COST', '인건비', 'APPROVED'),
        ('EQUIPMENT', 'EQUIPMENT_COST', '장비비', 'APPROVED'),
        ('ETC', 'WATER_COST', '관수비', 'APPROVED'),
        ('POST_HARVEST', 'HARVEST_COST', '수확비', 'APPROVED'),
        ('POST_HARVEST', 'DRYING_COST', '건조비', 'APPROVED'),
        ('POST_HARVEST', 'STORAGE_COST', '저장비', 'APPROVED'),
        ('POST_HARVEST', 'QUALITY_TEST_COST', '품질검사비', 'APPROVED'),
        ('POST_HARVEST', 'PACKING_COST', '포장비', 'APPROVED'),
        ('LOGISTICS', 'TRANSPORT_COST', '운송비', 'APPROVED'),
        ('ETC', 'OTHER_COST', '기타비용', 'APPROVED')
    ) AS v(parent_code, code, name, rs)
JOIN code_category c ON c.category_group = 'COST_CATEGORY' AND c.category_code = 'COST_CATEGORY'
LEFT JOIN code_detail p ON p.category_id = c.category_id AND p.detail_code = v.parent_code;
INSERT INTO code_detail (category_id, parent_detail_id, detail_code, detail_name, review_status)
SELECT c.category_id, p.detail_id, v.code, v.name, v.rs
FROM (VALUES
        ('EQUIPMENT_COST', 'DEPRECIATION_COST', '감가상각비', 'APPROVED'),
        ('EQUIPMENT_COST', 'FUEL_COST', '연료비', 'APPROVED'),
        ('EQUIPMENT_COST', 'REPAIR_COST', '수리비', 'APPROVED'),
        ('EQUIPMENT_COST', 'INSURANCE_COST', '보험료', 'APPROVED'),
        ('EQUIPMENT_COST', 'EQUIPMENT_RENTAL_COST', '임차료', 'APPROVED')
    ) AS v(parent_code, code, name, rs)
JOIN code_category c ON c.category_group = 'COST_CATEGORY' AND c.category_code = 'COST_CATEGORY'
LEFT JOIN code_detail p ON p.category_id = c.category_id AND p.detail_code = v.parent_code;
-- UNIT_TYPE
INSERT INTO code_detail (category_id, parent_detail_id, detail_code, detail_name, review_status)
SELECT c.category_id, p.detail_id, v.code, v.name, v.rs
FROM (VALUES
        (NULL, 'WEIGHT', '중량', 'APPROVED'),
        (NULL, 'PACKAGING', '포장', 'APPROVED'),
        (NULL, 'AREA', '면적', 'APPROVED'),
        (NULL, 'LENGTH', '길이', 'APPROVED'),
        (NULL, 'RATE', '비율', 'APPROVED'),
        (NULL, 'TIME', '시간', 'APPROVED'),
        (NULL, 'AMOUNT', '금액', 'APPROVED')
    ) AS v(parent_code, code, name, rs)
JOIN code_category c ON c.category_group = 'UNIT_TYPE' AND c.category_code = 'UNIT_TYPE'
LEFT JOIN code_detail p ON p.category_id = c.category_id AND p.detail_code = v.parent_code;
-- WORK_AREA
INSERT INTO code_detail (category_id, parent_detail_id, detail_code, detail_name, review_status)
SELECT c.category_id, p.detail_id, v.code, v.name, v.rs
FROM (VALUES
        (NULL, 'PLAN', '계획', 'APPROVED'),
        (NULL, 'SEED', '종자/육묘', 'APPROVED'),
        (NULL, 'FIELD', '본답준비', 'APPROVED'),
        (NULL, 'PLANT', '이앙', 'APPROVED'),
        (NULL, 'WATER', '물관리', 'APPROVED'),
        (NULL, 'WEED', '제초', 'APPROVED'),
        (NULL, 'FERT', '시비', 'APPROVED'),
        (NULL, 'PEST', '병해충', 'APPROVED'),
        (NULL, 'GROW', '생육조사', 'APPROVED'),
        (NULL, 'HARV', '수확', 'APPROVED'),
        (NULL, 'DRY', '건조', 'APPROVED'),
        (NULL, 'STORE', '저장', 'APPROVED'),
        (NULL, 'QUAL', '품질', 'APPROVED'),
        (NULL, 'SALE', '판매', 'APPROVED'),
        (NULL, 'PROFIT', '손익', 'APPROVED')
    ) AS v(parent_code, code, name, rs)
JOIN code_category c ON c.category_group = 'WORK_AREA' AND c.category_code = 'WORK_AREA'
LEFT JOIN code_detail p ON p.category_id = c.category_id AND p.detail_code = v.parent_code;
-- GROWTH_STAGE
INSERT INTO code_detail (category_id, parent_detail_id, detail_code, detail_name, review_status)
SELECT c.category_id, p.detail_id, v.code, v.name, v.rs
FROM (VALUES
        (NULL, 'RICE-STAGE-PLAN', '작형계획기', 'APPROVED'),
        (NULL, 'RICE-STAGE-SEED', '종자·육묘기', 'APPROVED'),
        (NULL, 'RICE-STAGE-FIELD', '본답준비기', 'APPROVED'),
        (NULL, 'RICE-STAGE-TRANSPLANT', '이앙기', 'APPROVED'),
        (NULL, 'RICE-STAGE-ROOTING', '활착기', 'APPROVED'),
        (NULL, 'RICE-STAGE-TILLERING', '분얼기', 'APPROVED'),
        (NULL, 'RICE-STAGE-PANICLE', '유수형성기', 'APPROVED'),
        (NULL, 'RICE-STAGE-HEADING', '출수기', 'APPROVED'),
        (NULL, 'RICE-STAGE-RIPENING', '등숙기', 'APPROVED'),
        (NULL, 'RICE-STAGE-HARVEST', '수확기', 'APPROVED')
    ) AS v(parent_code, code, name, rs)
JOIN code_category c ON c.category_group = 'GROWTH_STAGE' AND c.category_code = 'GROWTH_STAGE'
LEFT JOIN code_detail p ON p.category_id = c.category_id AND p.detail_code = v.parent_code;
-- CULTIVATION_TYPE
INSERT INTO code_detail (category_id, parent_detail_id, detail_code, detail_name, review_status)
SELECT c.category_id, p.detail_id, v.code, v.name, v.rs
FROM (VALUES
        (NULL, 'TRANSPLANT_GENERAL', '일반이앙', 'DRAFT'),
        (NULL, 'TRANSPLANT_ECO', '친환경이앙', 'DRAFT'),
        (NULL, 'DIRECT_DRY', '건답직파', 'DRAFT'),
        (NULL, 'DIRECT_WET', '무논직파', 'DRAFT')
    ) AS v(parent_code, code, name, rs)
JOIN code_category c ON c.category_group = 'CULTIVATION_TYPE' AND c.category_code = 'CULTIVATION_TYPE'
LEFT JOIN code_detail p ON p.category_id = c.category_id AND p.detail_code = v.parent_code;
-- MATERIAL_TYPE
INSERT INTO code_detail (category_id, parent_detail_id, detail_code, detail_name, review_status)
SELECT c.category_id, p.detail_id, v.code, v.name, v.rs
FROM (VALUES
        (NULL, 'SEED', '종자', 'APPROVED'),
        (NULL, 'FERTILIZER', '비료', 'APPROVED'),
        (NULL, 'PESTICIDE', '농약', 'APPROVED'),
        (NULL, 'OTHER', '기타', 'APPROVED')
    ) AS v(parent_code, code, name, rs)
JOIN code_category c ON c.category_group = 'MATERIAL_TYPE' AND c.category_code = 'MATERIAL_TYPE'
LEFT JOIN code_detail p ON p.category_id = c.category_id AND p.detail_code = v.parent_code;
-- SALES_CHANNEL
INSERT INTO code_detail (category_id, parent_detail_id, detail_code, detail_name, review_status)
SELECT c.category_id, p.detail_id, v.code, v.name, v.rs
FROM (VALUES
        (NULL, 'DIRECT', '직판', 'APPROVED'),
        (NULL, 'AUCTION_MARKET', '공판장', 'APPROVED'),
        (NULL, 'WHOLESALE_MARKET', '도매시장', 'APPROVED'),
        (NULL, 'ONLINE', '온라인', 'APPROVED'),
        (NULL, 'OTHER', '기타', 'APPROVED')
    ) AS v(parent_code, code, name, rs)
JOIN code_category c ON c.category_group = 'SALES_CHANNEL' AND c.category_code = 'SALES_CHANNEL'
LEFT JOIN code_detail p ON p.category_id = c.category_id AND p.detail_code = v.parent_code;
-- EQUIPMENT_TYPE
INSERT INTO code_detail (category_id, parent_detail_id, detail_code, detail_name, review_status)
SELECT c.category_id, p.detail_id, v.code, v.name, v.rs
FROM (VALUES
        (NULL, 'COMMON', '공통장비', 'APPROVED'),
        (NULL, 'RICE_SPECIFIC', '벼특화장비', 'APPROVED')
    ) AS v(parent_code, code, name, rs)
JOIN code_category c ON c.category_group = 'EQUIPMENT_TYPE' AND c.category_code = 'EQUIPMENT_TYPE'
LEFT JOIN code_detail p ON p.category_id = c.category_id AND p.detail_code = v.parent_code;
INSERT INTO code_detail (category_id, parent_detail_id, detail_code, detail_name, review_status)
SELECT c.category_id, p.detail_id, v.code, v.name, v.rs
FROM (VALUES
        ('COMMON', 'TRACTOR', '트랙터', 'APPROVED'),
        ('COMMON', 'DRONE', '드론', 'APPROVED'),
        ('COMMON', 'CULTIVATOR', '관리기', 'APPROVED'),
        ('COMMON', 'TRUCK', '운반차량', 'APPROVED'),
        ('RICE_SPECIFIC', 'TRANSPLANTER', '이앙기', 'APPROVED'),
        ('RICE_SPECIFIC', 'COMBINE', '콤바인', 'APPROVED'),
        ('RICE_SPECIFIC', 'DRYER', '건조기', 'APPROVED')
    ) AS v(parent_code, code, name, rs)
JOIN code_category c ON c.category_group = 'EQUIPMENT_TYPE' AND c.category_code = 'EQUIPMENT_TYPE'
LEFT JOIN code_detail p ON p.category_id = c.category_id AND p.detail_code = v.parent_code;
-- PEST_TYPE
INSERT INTO code_detail (category_id, parent_detail_id, detail_code, detail_name, review_status)
SELECT c.category_id, p.detail_id, v.code, v.name, v.rs
FROM (VALUES
        (NULL, 'DISEASE', '병해', 'APPROVED'),
        (NULL, 'PEST', '해충', 'APPROVED')
    ) AS v(parent_code, code, name, rs)
JOIN code_category c ON c.category_group = 'PEST_TYPE' AND c.category_code = 'PEST_TYPE'
LEFT JOIN code_detail p ON p.category_id = c.category_id AND p.detail_code = v.parent_code;
INSERT INTO code_detail (category_id, parent_detail_id, detail_code, detail_name, review_status)
SELECT c.category_id, p.detail_id, v.code, v.name, v.rs
FROM (VALUES
        ('DISEASE', 'BLAST', '도열병', 'APPROVED'),
        ('DISEASE', 'SHEATH', '잎집무늬마름병', 'APPROVED'),
        ('DISEASE', 'GRAIN', '세균성벼알마름병', 'APPROVED'),
        ('DISEASE', 'BLIGHT', '흰잎마름병', 'APPROVED'),
        ('DISEASE', 'ETC_DISEASE', '기타 병해', 'APPROVED'),
        ('PEST', 'PLANTHOPPER', '멸구류', 'APPROVED'),
        ('PEST', 'LEAFROLLER', '혹명나방', 'APPROVED'),
        ('PEST', 'STEMBORER', '이화명나방류', 'APPROVED'),
        ('PEST', 'ETC_PEST', '기타 해충', 'APPROVED')
    ) AS v(parent_code, code, name, rs)
JOIN code_category c ON c.category_group = 'PEST_TYPE' AND c.category_code = 'PEST_TYPE'
LEFT JOIN code_detail p ON p.category_id = c.category_id AND p.detail_code = v.parent_code;
-- DISASTER_TYPE
INSERT INTO code_detail (category_id, parent_detail_id, detail_code, detail_name, review_status)
SELECT c.category_id, p.detail_id, v.code, v.name, v.rs
FROM (VALUES
        (NULL, 'WEATHER', '기상재해', 'APPROVED'),
        (NULL, 'GROWTH_DAMAGE', '생육장해', 'APPROVED')
    ) AS v(parent_code, code, name, rs)
JOIN code_category c ON c.category_group = 'DISASTER_TYPE' AND c.category_code = 'DISASTER_TYPE'
LEFT JOIN code_detail p ON p.category_id = c.category_id AND p.detail_code = v.parent_code;
INSERT INTO code_detail (category_id, parent_detail_id, detail_code, detail_name, review_status)
SELECT c.category_id, p.detail_id, v.code, v.name, v.rs
FROM (VALUES
        ('WEATHER', 'FLOOD', '침수', 'APPROVED'),
        ('WEATHER', 'DROUGHT', '가뭄', 'APPROVED'),
        ('WEATHER', 'TYPHOON', '태풍', 'APPROVED'),
        ('WEATHER', 'HEAT', '고온', 'APPROVED'),
        ('GROWTH_DAMAGE', 'LODGING', '도복', 'APPROVED')
    ) AS v(parent_code, code, name, rs)
JOIN code_category c ON c.category_group = 'DISASTER_TYPE' AND c.category_code = 'DISASTER_TYPE'
LEFT JOIN code_detail p ON p.category_id = c.category_id AND p.detail_code = v.parent_code;
-- QUALITY_GRADE_SYSTEM
INSERT INTO code_detail (category_id, parent_detail_id, detail_code, detail_name, review_status)
SELECT c.category_id, p.detail_id, v.code, v.name, v.rs
FROM (VALUES
        (NULL, 'OFFICIAL', '공식등급', 'APPROVED'),
        (NULL, 'BUYER', '거래처등급', 'APPROVED')
    ) AS v(parent_code, code, name, rs)
JOIN code_category c ON c.category_group = 'QUALITY_GRADE_SYSTEM' AND c.category_code = 'QUALITY_GRADE_SYSTEM'
LEFT JOIN code_detail p ON p.category_id = c.category_id AND p.detail_code = v.parent_code;
INSERT INTO code_detail (category_id, parent_detail_id, detail_code, detail_name, review_status)
SELECT c.category_id, p.detail_id, v.code, v.name, v.rs
FROM (VALUES
        ('OFFICIAL', 'PREMIUM', '특', 'DRAFT'),
        ('OFFICIAL', 'GRADE1', '상', 'DRAFT'),
        ('OFFICIAL', 'GRADE2', '보통', 'DRAFT'),
        ('OFFICIAL', 'SUBSTANDARD', '등외', 'DRAFT')
    ) AS v(parent_code, code, name, rs)
JOIN code_category c ON c.category_group = 'QUALITY_GRADE_SYSTEM' AND c.category_code = 'QUALITY_GRADE_SYSTEM'
LEFT JOIN code_detail p ON p.category_id = c.category_id AND p.detail_code = v.parent_code;

-- [3] crop_master (ADR-0034: 5개 작물)
INSERT INTO crop_master (crop_code, name, category_detail_id)
SELECT v.code, v.name, d.detail_id
FROM (VALUES
    ('RICE', '벼', 'GRAIN'),
    ('ONION', '양파', 'VEGETABLE'),
    ('GARLIC', '마늘', 'VEGETABLE'),
    ('SWEETPOTATO', '고구마', 'TUBER'),
    ('PEPPER', '고추', 'VEGETABLE')
) AS v(code, name, cat)
JOIN code_category cc ON cc.category_group = 'CROP_CATEGORY'
JOIN code_detail d ON d.category_id = cc.category_id AND d.detail_code = v.cat;

-- [4] work_code 28종 (벼 Wiki 상세판 §5.2). growth_stage 는 §4.2 표 기준 24건 연결, 수확후·정산기 4건(저장·품질·판매·손익)은 NULL
INSERT INTO work_code (work_code, work_area_detail_id, growth_stage_detail_id, crop_id, work_name, description)
SELECT v.code, a.detail_id, gs.detail_id, (SELECT crop_id FROM crop_master WHERE crop_code = 'RICE'), v.name, v.descr
FROM (VALUES
    ('RICE-PLAN-001', 'PLAN', 'RICE-STAGE-PLAN', '작형 계획 수립', '재배연도, 필지, 품종, 목표 수확량 설정'),
    ('RICE-SEED-001', 'SEED', 'RICE-STAGE-SEED', '종자 확보', '품종별 종자량 확보'),
    ('RICE-SEED-002', 'SEED', 'RICE-STAGE-SEED', '종자 소독', '종자전염성 병해 예방'),
    ('RICE-SEED-003', 'SEED', 'RICE-STAGE-SEED', '침종/최아', '발아 균일성 확보'),
    ('RICE-SEED-004', 'SEED', 'RICE-STAGE-SEED', '파종', '육묘 시작'),
    ('RICE-SEED-005', 'SEED', 'RICE-STAGE-SEED', '육묘 관리', '건전묘 생산'),
    ('RICE-FIELD-001', 'FIELD', 'RICE-STAGE-FIELD', '논갈이', '본답 준비'),
    ('RICE-FIELD-002', 'FIELD', 'RICE-STAGE-FIELD', '기비 시용', '초기 양분 공급'),
    ('RICE-FIELD-003', 'FIELD', 'RICE-STAGE-FIELD', '써레질/정지', '균일 이앙 준비'),
    ('RICE-PLANT-001', 'PLANT', 'RICE-STAGE-TRANSPLANT', '이앙', '모를 본답에 심음'),
    ('RICE-PLANT-002', 'PLANT', 'RICE-STAGE-TRANSPLANT', '결주 보식', '입모 균일성 보완'),
    ('RICE-WATER-001', 'WATER', 'RICE-STAGE-ROOTING', '초기 물관리', '활착 지원'),
    ('RICE-WATER-002', 'WATER', 'RICE-STAGE-TILLERING', '중간낙수', '뿌리 활력 및 과번무 억제'),
    ('RICE-WATER-003', 'WATER', 'RICE-STAGE-RIPENING', '후기 물관리/물떼기', '등숙 및 수확 준비'),
    ('RICE-WEED-001', 'WEED', 'RICE-STAGE-TILLERING', '초기 제초', '잡초 억제'),
    ('RICE-FERT-001', 'FERT', 'RICE-STAGE-PANICLE', '이삭거름 검토/시용', '수량 구성요소 확보'),
    ('RICE-PEST-001', 'PEST', 'RICE-STAGE-PANICLE', '병해충 예찰', '조기 발견'),
    ('RICE-PEST-002', 'PEST', 'RICE-STAGE-HEADING', '출수기 방제', '이삭 피해 예방'),
    ('RICE-GROW-001', 'GROW', 'RICE-STAGE-ROOTING', '활착 상태 조사', '초기 생육 확인'),
    ('RICE-GROW-002', 'GROW', 'RICE-STAGE-TILLERING', '분얼수 조사', '생육량 판단'),
    ('RICE-GROW-003', 'GROW', 'RICE-STAGE-HEADING', '출수일 기록', '출수기 판단'),
    ('RICE-GROW-004', 'GROW', 'RICE-STAGE-RIPENING', '등숙·도복 조사', '수확 적기 판단'),
    ('RICE-HARV-001', 'HARV', 'RICE-STAGE-HARVEST', '수확', '조곡 수확'),
    ('RICE-DRY-001', 'DRY', 'RICE-STAGE-HARVEST', '건조', '저장 가능 수분 확보'),
    ('RICE-STORE-001', 'STORE', NULL::text, '저장', '품질 유지'),
    ('RICE-QUAL-001', 'QUAL', NULL::text, '품질 검사', '등급·품질 확인'),
    ('RICE-SALE-001', 'SALE', NULL::text, '판매 등록', '매출 기록'),
    ('RICE-PROFIT-001', 'PROFIT', NULL::text, '손익분석', '수익성 분석')
) AS v(code, area, stage, name, descr)
JOIN code_category cc ON cc.category_group = 'WORK_AREA'
JOIN code_detail a ON a.category_id = cc.category_id AND a.detail_code = v.area
LEFT JOIN code_category gc ON gc.category_group = 'GROWTH_STAGE'
LEFT JOIN code_detail gs ON gs.category_id = gc.category_id AND gs.detail_code = v.stage;

-- [5] permission 71종 (역할권한매트릭스 v1.11)
INSERT INTO permission (permission_code, domain_code, action_code, description) VALUES
    ('ACCOUNT_CONVERT', 'ACCOUNT', 'CONVERT', 'SCR-ACCOUNT-02: FARM_OWNER·ACCOUNT_MANAGER만 접근'),
    ('ACCOUNT_CREATE', 'ACCOUNT', 'CREATE', '가입 흐름(비로그인 포함), 역할 제한 없음(SCR-ACCOUNT-01)'),
    ('ACCOUNT_INVITE', 'ACCOUNT', 'INVITE', 'SCR-ACCOUNT-03: 초대 권한자만 접근'),
    ('ACCOUNT_MANAGE', 'ACCOUNT', 'MANAGE', 'SCR-ACCOUNT-02 정보 저장'),
    ('ACCOUNT_VERIFY', 'ACCOUNT', 'VERIFY', '자격 검증 제출·승인, 승인 권한자 한정'),
    ('AUTH_ROLE_GRANT', 'AUTH_ROLE_GRANT', 'MANAGE', 'SCR-AUTHROLE-01: FARM_OWNER 또는 SYS_ADMIN만 접근'),
    ('CLOSE_PERIOD_CLOSE', 'CLOSE_PERIOD', 'CLOSE', '월 마감은 FARM_MANAGER 가능. 시즌 마감은 FARM_OWNER만(ADR-0102, v1.9)'),
    ('CLOSE_PERIOD_REOPEN', 'CLOSE_PERIOD', 'REOPEN', '재오픈 승인: 농장주는 요청자 본인 승인 불가. 농장주 단독 계정은 시스템 관리자(SYS_ADMIN) 승인만 가능'),
    ('CODE_MASTER_MANAGE', 'CODE_MASTER', 'MANAGE', '매핑표 §23(FR-MASTER-07): FARM_OWNER·SYS_ADMIN'),
    ('CODE_MASTER_VIEW', 'CODE_MASTER', 'VIEW', '기준정보 조회. 관리 권한자만 편집(SCR-MASTER-01)'),
    ('CONSENT_MANAGE', 'CONSENT', 'MANAGE', '매핑표 §25 (ADR-0074): 동의 변경은 대표자만'),
    ('CONSENT_VIEW', 'CONSENT', 'VIEW', '매핑표 §25 (ADR-0074): 조회는 ACCOUNT_MANAGE 이상'),
    ('COST_CREATE', 'COST', 'CREATE', '매핑표 §23은 FR-COST-07(FO 전용) 한정. 코드 전체는 SCR-COST-02 역할(FO·FM)'),
    ('COST_VIEW', 'COST', 'VIEW', '비용 조회. FIELD_WORKER는 금액 마스킹 대상(FR-AUTH-04)이라 코드 미부여'),
    ('CROP_CYCLE_CREATE', 'CROP_CYCLE', 'CREATE', '작형 생성은 관리 권한자'),
    ('CROP_CYCLE_UPDATE', 'CROP_CYCLE', 'UPDATE', '작형 정보 수정·상태 전이'),
    ('CROP_CYCLE_VIEW', 'CROP_CYCLE', 'VIEW', '작형 조회. FIELD_WORKER는 담당 필지 작형만'),
    ('DATA_SOURCE_MANAGE', 'DATA_SOURCE', 'MANAGE', '외부데이터 소스 등록·검토(SCR-MASTER-04 관리 권한)'),
    ('DATA_SOURCE_VIEW', 'DATA_SOURCE', 'VIEW', '출처 조회'),
    ('DISASTER_CREATE', 'DISASTER', 'CREATE', 'SCR-DISASTER-M-01(금액 입력은 관리자만, ADR 확장 v1.2)'),
    ('DISASTER_VIEW', 'DISASTER', 'VIEW', '재해 조회'),
    ('EQUIPMENT_CREATE', 'EQUIPMENT', 'CREATE', '장비 투입 입력(ADR-0076 코드 필수)'),
    ('EQUIPMENT_MANAGE', 'EQUIPMENT', 'MANAGE', '예약 코드. FR-EQUIP-04(정비이력)는 ADR-0025로 제외'),
    ('EQUIPMENT_VIEW', 'EQUIPMENT', 'VIEW', 'SCR-EQUIP-01 조회(AM 조회 보조)'),
    ('FIELD_CREATE', 'FIELD', 'CREATE', '필지 등록은 관리 권한자'),
    ('FIELD_LEASE_MANAGE', 'FIELD_LEASE', 'MANAGE', '임대차 관리'),
    ('FIELD_UPDATE', 'FIELD', 'UPDATE', '필지 수정은 관리 권한자'),
    ('FIELD_VIEW', 'FIELD', 'VIEW', '필지 조회. FIELD_WORKER는 담당 필지만(ADR-0041)'),
    ('GROWTH_CREATE', 'GROWTH', 'CREATE', 'SCR-GROW-M-01 생육조사 입력'),
    ('GROWTH_VIEW', 'GROWTH', 'VIEW', '생육 조회. CONSULTANT 조회만(SCR-GROW-02)'),
    ('HARVEST_CREATE', 'HARVEST', 'CREATE', 'SCR-HARV-M-01 수확 입력(현장)'),
    ('HARVEST_VIEW', 'HARVEST', 'VIEW', 'SCR-HARV-01 조회'),
    ('LABOR_CREATE', 'LABOR', 'CREATE', '인력 투입 입력(작업일지 내)'),
    ('LABOR_MANAGE', 'LABOR', 'MANAGE', 'SCR-LABOR-01 표준단가 관리(FR-LABOR-04·06)'),
    ('LABOR_VIEW', 'LABOR', 'VIEW', '인건비 집계 조회(금액 포함)'),
    ('MARKET_RISK_CREATE', 'MARKET_RISK', 'CREATE', 'SCR-RISK-01: FIELD_WORKER 접근하지 않음'),
    ('MARKET_RISK_VIEW', 'MARKET_RISK', 'VIEW', 'SCR-RISK-M-01 모바일 알림 상세(원가 요소 제외). FIELD_WORKER는 SCR-RISK-01 접근 불가(ADR-0079)'),
    ('MATERIAL_CREATE', 'MATERIAL', 'CREATE', '자재 투입 입력. 정정(FR-MATERIAL-07)도 등록 권한자'),
    ('MATERIAL_MANAGE', 'MATERIAL', 'MANAGE', 'SCR-MATERIAL-01 기준·재고·안전재고 관리'),
    ('MATERIAL_VIEW', 'MATERIAL', 'VIEW', '자재 비용 집계 조회'),
    ('PEST_DISEASE_APPROVE', 'PEST_DISEASE', 'APPROVE', '매핑표 §26 (ADR-0056): FARM_OWNER·FARM_MANAGER, CONSULTANT 제외'),
    ('PEST_DISEASE_CREATE', 'PEST_DISEASE', 'CREATE', 'SCR-PEST-M-01 병해충 입력'),
    ('PEST_DISEASE_VIEW', 'PEST_DISEASE', 'VIEW', '병해충 조회. CONSULTANT 조회만'),
    ('PROFIT_VIEW', 'PROFIT', 'VIEW', '손익 조회. FIELD_WORKER는 금액 비노출이라 코드 미부여'),
    ('QUALITY_APPROVE', 'QUALITY', 'APPROVE', '등급 변경 승인, 요청자 본인 금지(ADR-0056)'),
    ('QUALITY_CREATE', 'QUALITY', 'CREATE', 'SCR-QUAL-01 검사 등록은 관리 권한자'),
    ('QUALITY_VIEW', 'QUALITY', 'VIEW', '품질 조회(판매 참고 SM 포함)'),
    ('SALES_CANCEL', 'SALES', 'CANCEL', '매핑표 §25 (ADR-0054): 확정 판매 취소는 대표자'),
    ('SALES_CONFIRM', 'SALES', 'CONFIRM', '매핑표 §25 (ADR-0054): FARM_OWNER·SALES_MANAGER'),
    ('SALES_CREATE', 'SALES', 'CREATE', 'SCR-SALE-01 판매 등록'),
    ('SALES_VIEW', 'SALES', 'VIEW', 'SCR-SALE-02/03 조회. FIELD_WORKER 접근 불가'),
    ('SETTLEMENT_CANCEL', 'SETTLEMENT', 'CANCEL', '매핑표 §25 (ADR-0054): 확정 정산 취소는 대표자'),
    ('SETTLEMENT_CONFIRM', 'SETTLEMENT', 'CONFIRM', '매핑표 §25 (ADR-0054 2차, FR-SETTLE-01): FO·SM·AM'),
    ('SETTLEMENT_CREATE', 'SETTLEMENT', 'CREATE', 'SCR-SETTLE-02 입금 기록(ADR-0014 분리)'),
    ('SETTLEMENT_VIEW', 'SETTLEMENT', 'VIEW', 'SCR-SETTLE-01/02 조회. FIELD_WORKER 접근 불가'),
    ('STORAGE_APPROVE', 'STORAGE', 'APPROVE', '매핑표 §26 (ADR-0056): FARM_OWNER·FARM_MANAGER. FIELD_WORKER 접근 불허(ADR-0079)'),
    ('STORAGE_CREATE', 'STORAGE', 'CREATE', '저장 로트 입고·손실 입력(SCR-STORE-01)'),
    ('STORAGE_VIEW', 'STORAGE', 'VIEW', '저장 조회'),
    ('WORK_LOG_CREATE', 'WORK_LOG', 'CREATE', '작업일지 입력(모바일 포함)'),
    ('WORK_LOG_UPDATE', 'WORK_LOG', 'UPDATE', '매핑표 §24: FR-WORK-06 FO·FM, FR-WORK-07 FW(본인 작성분, 마감 전만)'),
    ('WORK_LOG_VIEW', 'WORK_LOG', 'VIEW', '작업일지 조회. FIELD_WORKER는 담당 필지'),
    ('WORK_PLAN_CREATE', 'WORK_PLAN', 'CREATE', '계획 등록은 관리 권한자'),
    ('WORK_PLAN_REASSIGN', 'WORK_PLAN', 'REASSIGN', '담당 재할당(ADR-0051, work_plan 전용)'),
    ('WORK_PLAN_UPDATE', 'WORK_PLAN', 'UPDATE', 'SCR-PLAN-02 저장·재할당 권한자'),
    ('WORK_PLAN_VIEW', 'WORK_PLAN', 'VIEW', '계획 조회. FIELD_WORKER는 본인 담당분'),
    ('CLOSE_PERIOD_REOPEN_REQUEST', 'CLOSE_PERIOD_REOPEN', 'REQUEST', '신규 코드 v1.8(2026-10-05 결정): 재오픈 요청 작성. SCR-CLOSE-02 스펙'),
    ('ACCOUNT_PASSWORD_RESET', 'ACCOUNT_PASSWORD', 'RESET', '구성원 임시 비밀번호 발급(같은 농가)'),
    ('ACCOUNT_UNLOCK', 'ACCOUNT', 'UNLOCK', '잠금 해제 전용'),
    ('FIELD_ASSIGN', 'FIELD', 'ASSIGN', '필지 배정 지정·종료'),
    ('NAV_MENU_MANAGE', 'NAV_MENU', 'MANAGE', 'ADR-0144: 메뉴는 전사 영향(전체 사용자 Sidebar 구성)이라 FARM_OWNER·SYS_ADMIN만 관리. FR-MENU-01, Permission매핑표 v1.11.'),
    ('OTP_PROVIDER_MANAGE', 'OTP_PROVIDER', 'MANAGE', 'FR-AUTH-27: OTP 발송 사업자·개인정보 처리 위탁 고지 관리(SCR-MASTER-05). 전사 가입 흐름에 영향이라 SYS_ADMIN만 부여');

-- [6] role_permission
INSERT INTO role_permission (role_code, permission_id)
SELECT v.role_code, p.permission_id FROM (VALUES
    ('FARM_OWNER', 'ACCOUNT_CONVERT'),
    ('ACCOUNT_MANAGER', 'ACCOUNT_CONVERT'),
    ('FARM_OWNER', 'ACCOUNT_CREATE'),
    ('FARM_MANAGER', 'ACCOUNT_CREATE'),
    ('FIELD_WORKER', 'ACCOUNT_CREATE'),
    ('SALES_MANAGER', 'ACCOUNT_CREATE'),
    ('ACCOUNT_MANAGER', 'ACCOUNT_CREATE'),
    ('CONSULTANT', 'ACCOUNT_CREATE'),
    ('SYS_ADMIN', 'ACCOUNT_CREATE'),
    ('FARM_OWNER', 'ACCOUNT_INVITE'),
    ('ACCOUNT_MANAGER', 'ACCOUNT_INVITE'),
    ('FARM_OWNER', 'ACCOUNT_MANAGE'),
    ('ACCOUNT_MANAGER', 'ACCOUNT_MANAGE'),
    ('FARM_OWNER', 'ACCOUNT_VERIFY'),
    ('ACCOUNT_MANAGER', 'ACCOUNT_VERIFY'),
    ('FARM_OWNER', 'AUTH_ROLE_GRANT'),
    ('SYS_ADMIN', 'AUTH_ROLE_GRANT'),
    ('FARM_OWNER', 'CLOSE_PERIOD_CLOSE'),
    ('FARM_OWNER', 'CLOSE_PERIOD_REOPEN'),
    ('SYS_ADMIN', 'CLOSE_PERIOD_REOPEN'),
    ('FARM_OWNER', 'CODE_MASTER_MANAGE'),
    ('SYS_ADMIN', 'CODE_MASTER_MANAGE'),
    ('FARM_OWNER', 'CODE_MASTER_VIEW'),
    ('FARM_MANAGER', 'CODE_MASTER_VIEW'),
    ('SALES_MANAGER', 'CODE_MASTER_VIEW'),
    ('ACCOUNT_MANAGER', 'CODE_MASTER_VIEW'),
    ('CONSULTANT', 'CODE_MASTER_VIEW'),
    ('SYS_ADMIN', 'CODE_MASTER_VIEW'),
    ('FARM_OWNER', 'CONSENT_MANAGE'),
    ('FARM_OWNER', 'CONSENT_VIEW'),
    ('ACCOUNT_MANAGER', 'CONSENT_VIEW'),
    ('FARM_OWNER', 'COST_CREATE'),
    ('FARM_MANAGER', 'COST_CREATE'),
    ('FARM_OWNER', 'COST_VIEW'),
    ('FARM_MANAGER', 'COST_VIEW'),
    ('ACCOUNT_MANAGER', 'COST_VIEW'),
    ('FARM_OWNER', 'CROP_CYCLE_CREATE'),
    ('FARM_MANAGER', 'CROP_CYCLE_CREATE'),
    ('FARM_OWNER', 'CROP_CYCLE_UPDATE'),
    ('FARM_MANAGER', 'CROP_CYCLE_UPDATE'),
    ('FARM_OWNER', 'CROP_CYCLE_VIEW'),
    ('FARM_MANAGER', 'CROP_CYCLE_VIEW'),
    ('FIELD_WORKER', 'CROP_CYCLE_VIEW'),
    ('SALES_MANAGER', 'CROP_CYCLE_VIEW'),
    ('ACCOUNT_MANAGER', 'CROP_CYCLE_VIEW'),
    ('CONSULTANT', 'CROP_CYCLE_VIEW'),
    ('FARM_OWNER', 'DATA_SOURCE_MANAGE'),
    ('SYS_ADMIN', 'DATA_SOURCE_MANAGE'),
    ('FARM_OWNER', 'DATA_SOURCE_VIEW'),
    ('FARM_MANAGER', 'DATA_SOURCE_VIEW'),
    ('SALES_MANAGER', 'DATA_SOURCE_VIEW'),
    ('ACCOUNT_MANAGER', 'DATA_SOURCE_VIEW'),
    ('CONSULTANT', 'DATA_SOURCE_VIEW'),
    ('SYS_ADMIN', 'DATA_SOURCE_VIEW'),
    ('FARM_OWNER', 'DISASTER_CREATE'),
    ('FARM_MANAGER', 'DISASTER_CREATE'),
    ('FIELD_WORKER', 'DISASTER_CREATE'),
    ('FARM_OWNER', 'DISASTER_VIEW'),
    ('FARM_MANAGER', 'DISASTER_VIEW'),
    ('FIELD_WORKER', 'DISASTER_VIEW'),
    ('FARM_OWNER', 'EQUIPMENT_CREATE'),
    ('FARM_MANAGER', 'EQUIPMENT_CREATE'),
    ('FIELD_WORKER', 'EQUIPMENT_CREATE'),
    ('FARM_OWNER', 'EQUIPMENT_MANAGE'),
    ('FARM_MANAGER', 'EQUIPMENT_MANAGE'),
    ('FARM_OWNER', 'EQUIPMENT_VIEW'),
    ('FARM_MANAGER', 'EQUIPMENT_VIEW'),
    ('ACCOUNT_MANAGER', 'EQUIPMENT_VIEW'),
    ('FARM_OWNER', 'FIELD_CREATE'),
    ('FARM_MANAGER', 'FIELD_CREATE'),
    ('FARM_OWNER', 'FIELD_LEASE_MANAGE'),
    ('FARM_MANAGER', 'FIELD_LEASE_MANAGE'),
    ('FARM_OWNER', 'FIELD_UPDATE'),
    ('FARM_MANAGER', 'FIELD_UPDATE'),
    ('FARM_OWNER', 'FIELD_VIEW'),
    ('FARM_MANAGER', 'FIELD_VIEW'),
    ('FIELD_WORKER', 'FIELD_VIEW'),
    ('CONSULTANT', 'FIELD_VIEW'),
    ('FARM_OWNER', 'GROWTH_CREATE'),
    ('FARM_MANAGER', 'GROWTH_CREATE'),
    ('FIELD_WORKER', 'GROWTH_CREATE'),
    ('FARM_OWNER', 'GROWTH_VIEW'),
    ('FARM_MANAGER', 'GROWTH_VIEW'),
    ('FIELD_WORKER', 'GROWTH_VIEW'),
    ('CONSULTANT', 'GROWTH_VIEW'),
    ('FARM_OWNER', 'HARVEST_CREATE'),
    ('FARM_MANAGER', 'HARVEST_CREATE'),
    ('FIELD_WORKER', 'HARVEST_CREATE'),
    ('FARM_OWNER', 'HARVEST_VIEW'),
    ('FARM_MANAGER', 'HARVEST_VIEW'),
    ('FIELD_WORKER', 'HARVEST_VIEW'),
    ('FARM_OWNER', 'LABOR_CREATE'),
    ('FARM_MANAGER', 'LABOR_CREATE'),
    ('FIELD_WORKER', 'LABOR_CREATE'),
    ('FARM_OWNER', 'LABOR_MANAGE'),
    ('FARM_MANAGER', 'LABOR_MANAGE'),
    ('FARM_OWNER', 'LABOR_VIEW'),
    ('FARM_MANAGER', 'LABOR_VIEW'),
    ('ACCOUNT_MANAGER', 'LABOR_VIEW'),
    ('FARM_OWNER', 'MARKET_RISK_CREATE'),
    ('SALES_MANAGER', 'MARKET_RISK_CREATE'),
    ('FARM_OWNER', 'MARKET_RISK_VIEW'),
    ('FARM_MANAGER', 'MARKET_RISK_VIEW'),
    ('SALES_MANAGER', 'MARKET_RISK_VIEW'),
    ('FARM_OWNER', 'MATERIAL_CREATE'),
    ('FARM_MANAGER', 'MATERIAL_CREATE'),
    ('FIELD_WORKER', 'MATERIAL_CREATE'),
    ('FARM_OWNER', 'MATERIAL_MANAGE'),
    ('FARM_MANAGER', 'MATERIAL_MANAGE'),
    ('FARM_OWNER', 'MATERIAL_VIEW'),
    ('FARM_MANAGER', 'MATERIAL_VIEW'),
    ('ACCOUNT_MANAGER', 'MATERIAL_VIEW'),
    ('FARM_OWNER', 'PEST_DISEASE_APPROVE'),
    ('FARM_MANAGER', 'PEST_DISEASE_APPROVE'),
    ('FARM_OWNER', 'PEST_DISEASE_CREATE'),
    ('FARM_MANAGER', 'PEST_DISEASE_CREATE'),
    ('FIELD_WORKER', 'PEST_DISEASE_CREATE'),
    ('FARM_OWNER', 'PEST_DISEASE_VIEW'),
    ('FARM_MANAGER', 'PEST_DISEASE_VIEW'),
    ('FIELD_WORKER', 'PEST_DISEASE_VIEW'),
    ('CONSULTANT', 'PEST_DISEASE_VIEW'),
    ('FARM_OWNER', 'PROFIT_VIEW'),
    ('FARM_MANAGER', 'PROFIT_VIEW'),
    ('SALES_MANAGER', 'PROFIT_VIEW'),
    ('ACCOUNT_MANAGER', 'PROFIT_VIEW'),
    ('FARM_OWNER', 'QUALITY_APPROVE'),
    ('FARM_MANAGER', 'QUALITY_APPROVE'),
    ('FARM_OWNER', 'QUALITY_CREATE'),
    ('FARM_MANAGER', 'QUALITY_CREATE'),
    ('FARM_OWNER', 'QUALITY_VIEW'),
    ('FARM_MANAGER', 'QUALITY_VIEW'),
    ('SALES_MANAGER', 'QUALITY_VIEW'),
    ('CONSULTANT', 'QUALITY_VIEW'),
    ('FARM_OWNER', 'SALES_CANCEL'),
    ('FARM_OWNER', 'SALES_CONFIRM'),
    ('SALES_MANAGER', 'SALES_CONFIRM'),
    ('FARM_OWNER', 'SALES_CREATE'),
    ('FARM_MANAGER', 'SALES_CREATE'),
    ('SALES_MANAGER', 'SALES_CREATE'),
    ('FARM_OWNER', 'SALES_VIEW'),
    ('FARM_MANAGER', 'SALES_VIEW'),
    ('SALES_MANAGER', 'SALES_VIEW'),
    ('ACCOUNT_MANAGER', 'SALES_VIEW'),
    ('FARM_OWNER', 'SETTLEMENT_CANCEL'),
    ('FARM_OWNER', 'SETTLEMENT_CONFIRM'),
    ('SALES_MANAGER', 'SETTLEMENT_CONFIRM'),
    ('ACCOUNT_MANAGER', 'SETTLEMENT_CONFIRM'),
    ('FARM_OWNER', 'SETTLEMENT_CREATE'),
    ('ACCOUNT_MANAGER', 'SETTLEMENT_CREATE'),
    ('FARM_OWNER', 'SETTLEMENT_VIEW'),
    ('ACCOUNT_MANAGER', 'SETTLEMENT_VIEW'),
    ('FARM_OWNER', 'STORAGE_APPROVE'),
    ('FARM_MANAGER', 'STORAGE_APPROVE'),
    ('FARM_OWNER', 'STORAGE_CREATE'),
    ('FARM_MANAGER', 'STORAGE_CREATE'),
    ('FIELD_WORKER', 'STORAGE_CREATE'),
    ('FARM_OWNER', 'STORAGE_VIEW'),
    ('FARM_MANAGER', 'STORAGE_VIEW'),
    ('FIELD_WORKER', 'STORAGE_VIEW'),
    ('CONSULTANT', 'STORAGE_VIEW'),
    ('FARM_OWNER', 'WORK_LOG_CREATE'),
    ('FARM_MANAGER', 'WORK_LOG_CREATE'),
    ('FIELD_WORKER', 'WORK_LOG_CREATE'),
    ('FARM_OWNER', 'WORK_LOG_UPDATE'),
    ('FARM_MANAGER', 'WORK_LOG_UPDATE'),
    ('FIELD_WORKER', 'WORK_LOG_UPDATE'),
    ('FARM_OWNER', 'WORK_LOG_VIEW'),
    ('FARM_MANAGER', 'WORK_LOG_VIEW'),
    ('FIELD_WORKER', 'WORK_LOG_VIEW'),
    ('CONSULTANT', 'WORK_LOG_VIEW'),
    ('FARM_OWNER', 'WORK_PLAN_CREATE'),
    ('FARM_MANAGER', 'WORK_PLAN_CREATE'),
    ('FARM_OWNER', 'WORK_PLAN_REASSIGN'),
    ('FARM_MANAGER', 'WORK_PLAN_REASSIGN'),
    ('FARM_OWNER', 'WORK_PLAN_UPDATE'),
    ('FARM_MANAGER', 'WORK_PLAN_UPDATE'),
    ('FARM_OWNER', 'WORK_PLAN_VIEW'),
    ('FARM_MANAGER', 'WORK_PLAN_VIEW'),
    ('FIELD_WORKER', 'WORK_PLAN_VIEW'),
    ('FARM_OWNER', 'CLOSE_PERIOD_REOPEN_REQUEST'),
    ('FARM_MANAGER', 'CLOSE_PERIOD_REOPEN_REQUEST'),
    ('FARM_OWNER', 'ACCOUNT_PASSWORD_RESET'),
    ('SYS_ADMIN', 'ACCOUNT_PASSWORD_RESET'),
    ('SYS_ADMIN', 'ACCOUNT_UNLOCK'),
    ('FARM_OWNER', 'FIELD_ASSIGN'),
    ('FARM_MANAGER', 'FIELD_ASSIGN'),
    ('FARM_OWNER', 'NAV_MENU_MANAGE'),
    ('SYS_ADMIN', 'NAV_MENU_MANAGE'),
    ('SYS_ADMIN', 'OTP_PROVIDER_MANAGE')
) AS v(role_code, permission_code)
JOIN permission p ON p.permission_code = v.permission_code;

-- [7] role_data_scope (ADR-0041)
INSERT INTO role_data_scope (role_code, data_scope_code) VALUES
    ('FARM_OWNER', 'ALL_FARM'),
    ('FARM_MANAGER', 'ALL_FARM'),
    ('FIELD_WORKER', 'ASSIGNED_FIELDS'),
    ('SALES_MANAGER', 'SALES_DATA'),
    ('ACCOUNT_MANAGER', 'FINANCIAL_DATA'),
    ('CONSULTANT', 'READ_ONLY'),
    ('SYS_ADMIN', 'ALL_FARM');

-- [8] 건수 검사
DO $$
DECLARE n BIGINT;
BEGIN
    SELECT count(*) FROM code_category INTO n;
    IF n <> 12 THEN RAISE EXCEPTION 'DDL 18 중단: code_category 건수 기대 12, 실제 %', n; END IF;
    SELECT count(*) FROM code_detail INTO n;
    IF n <> 106 THEN RAISE EXCEPTION 'DDL 18 중단: code_detail 건수 기대 106, 실제 %', n; END IF;
    SELECT count(*) FROM crop_master INTO n;
    IF n <> 5 THEN RAISE EXCEPTION 'DDL 18 중단: crop_master 건수 기대 5, 실제 %', n; END IF;
    SELECT count(*) FROM work_code INTO n;
    IF n <> 28 THEN RAISE EXCEPTION 'DDL 18 중단: work_code 건수 기대 28, 실제 %', n; END IF;
    SELECT count(*) FROM permission INTO n;
    IF n <> 71 THEN RAISE EXCEPTION 'DDL 18 중단: permission 건수 기대 71, 실제 %', n; END IF;
    SELECT count(*) FROM role_permission INTO n;
    IF n <> 189 THEN RAISE EXCEPTION 'DDL 18 중단: role_permission 건수 기대 189, 실제 %', n; END IF;
    SELECT count(*) FROM role_data_scope INTO n;
    IF n <> 7 THEN RAISE EXCEPTION 'DDL 18 중단: role_data_scope 건수 기대 7, 실제 %', n; END IF;
    -- 모든 work_code 가 작업영역·작물에 연결됐는지
    SELECT count(*) INTO n FROM work_code WHERE work_area_detail_id IS NULL OR crop_id IS NULL;
    IF n <> 0 THEN RAISE EXCEPTION 'DDL 18 중단: 작업영역/작물 미연결 work_code % 건', n; END IF;
    SELECT count(*) INTO n FROM work_code WHERE growth_stage_detail_id IS NOT NULL;
    IF n <> 24 THEN RAISE EXCEPTION 'DDL 18 중단: 생육단계 연결 work_code 기대 24, 실제 %', n; END IF;
    -- 상세 코드의 부모가 모두 같은 category 안에 있는지
    SELECT count(*) INTO n FROM code_detail d JOIN code_detail p ON p.detail_id = d.parent_detail_id WHERE p.category_id <> d.category_id;
    IF n <> 0 THEN RAISE EXCEPTION 'DDL 18 중단: 다른 category 의 부모를 가진 상세코드 % 건', n; END IF;
END $$;

COMMIT;
