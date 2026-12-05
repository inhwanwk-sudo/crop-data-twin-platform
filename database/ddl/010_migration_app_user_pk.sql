-- ============================================================
-- DDL 10 초안 — 사용자 기본키 정정과 대표자·소유주 열 정비 (ADR-0094 C-E 승인, X-08)
-- 상태: 초안. 설계 승인 후 임시 스키마 드라이런을 거쳐 실 DB에 적용한다. 지금은 실행하지 않는다.
-- 선행 조건: DDL 9(009_draft_adr0081_0087.sql) 적용 후 실행 (phone_verified_at 등은 DDL 9에서 추가).
-- 목적:
--   1) app_user 기본키 user_id(UUID)를 app_user_id(UUID)로 바꾸고, 사용자 ID 열 user_id(TEXT, 유일, 변경 불가)를 새로 둔다.
--   2) farm_business.representative_user_id(사용자 ID 참조, NOT NULL)를 추가하고 representative_name을 제거한다.
--   3) field.owner_id를 사용자 ID 참조(TEXT, NOT NULL)로 바꾼다.
-- 원칙: 기존 FK는 PostgreSQL이 열 이름 변경을 따라가므로 다시 만들지 않는다(app_user_id를 가리킨다).
--       대표자·소유주 열만 사용자 ID(user_id)를 가리킨다(사용자 지시 2026-10-06, ADR-0094 결정 1·9).
--       그 밖의 사용자 참조 열(created_by, user_id 등)은 이름과 달리 UUID(app_user_id)를 그대로 쓴다(D-1 확인).
-- ============================================================

BEGIN;

-- ------------------------------------------------------------
-- [1] 기본키 이름 변경. FK는 열 OID를 따라가므로 참조 관계는 유지된다.
-- ------------------------------------------------------------
ALTER TABLE app_user RENAME COLUMN user_id TO app_user_id;

-- [1-2] 사용자 ID 열 추가(텍스트, 유일, 변경 불가)
ALTER TABLE app_user ADD COLUMN IF NOT EXISTS user_id TEXT;

-- [1-3] 기존 사용자에게 사용자 ID 부여 — 수동 매핑 단계.
--       기존 행이 있으면 사용자별로 사용자 ID를 지정한 뒤 아래 검사를 통과해야 한다.
--       예) UPDATE app_user SET user_id = 'farmer01' WHERE app_user_id = '...';
--       (이 파일에는 임의 값을 넣지 않는다. 실 데이터 확인 후 승인된 값만 쓴다.)

-- [1-4] 검사: 사용자 ID가 비어 있는 행이 있으면 중단
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM app_user WHERE user_id IS NULL) THEN
        RAISE EXCEPTION 'DDL 10 중단: user_id가 비어 있는 app_user 행이 있다. 수동 매핑 후 다시 실행하라.';
    END IF;
END $$;

ALTER TABLE app_user ALTER COLUMN user_id SET NOT NULL;
ALTER TABLE app_user ADD CONSTRAINT app_user_user_id_key UNIQUE (user_id);
-- 형식 규칙: 영문 소문자·숫자 4~20자(ADR-0090, 등록부 Q-01 기본안)
ALTER TABLE app_user ADD CONSTRAINT chk_app_user_user_id_format CHECK (user_id ~ '^[a-z0-9]{4,20}$');

-- ------------------------------------------------------------
-- [2] 영농경영계정 대표자 (ADR-0094 결정 1·2·4·5·6)
-- ------------------------------------------------------------
ALTER TABLE farm_business ADD COLUMN IF NOT EXISTS representative_user_id TEXT REFERENCES app_user(user_id);

-- [2-1] 기존 계정의 대표자 채우기: 활성 FARM_OWNER 중 가장 먼저 부여된 사용자
UPDATE farm_business fb
SET representative_user_id = u.user_id
FROM (
    SELECT DISTINCT ON (ufr.farm_business_id) ufr.farm_business_id, ufr.user_id AS app_user_id
    FROM user_farm_role ufr
    WHERE ufr.role_code = 'FARM_OWNER' AND ufr.revoked_at IS NULL
    ORDER BY ufr.farm_business_id, ufr.granted_at
) r
JOIN app_user u ON u.app_user_id = r.app_user_id
WHERE fb.farm_business_id = r.farm_business_id;

-- [2-2] 검사: 대표자가 없는 계정이 있으면 중단(NOT NULL 전 확인)
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM farm_business WHERE representative_user_id IS NULL) THEN
        RAISE EXCEPTION 'DDL 10 중단: 대표자가 없는 영농경영계정이 있다. 활성 FARM_OWNER를 먼저 지정하라.';
    END IF;
END $$;

ALTER TABLE farm_business ALTER COLUMN representative_user_id SET NOT NULL;

-- [2-3] 대표자 1명 원칙의 역할 무결성은 DB 제약이 아니라 서비스 계층 트랜잭션에서 검사한다
--       (지정·이양·역할 제거·소속 나가기). 여기서는 구현하지 않는다.

-- [2-4] 자유 입력 대표자 이름 제거. 값은 사용자 이름(app_user.username)에서 가져온다.
--       적용 전 백업 필수. 값이 남아 있으면 백업 확인 후 삭제.
ALTER TABLE farm_business DROP COLUMN IF EXISTS representative_name;

CREATE INDEX IF NOT EXISTS idx_farm_business_representative ON farm_business(representative_user_id);

-- ------------------------------------------------------------
-- [3] 필지 소유주 (ADR-0094 결정 9, 등록부 B-27)
--     owner_id(UUID, app_user_id 참조)를 owner_id(TEXT, 사용자 ID 참조)로 바꾼다.
-- ------------------------------------------------------------
ALTER TABLE field ADD COLUMN IF NOT EXISTS owner_user_id TEXT REFERENCES app_user(user_id);

-- [3-1] 기존 소유주를 사용자 ID로 옮긴다. 소유주가 없으면 계정 대표자를 쓴다.
UPDATE field f
SET owner_user_id = u.user_id
FROM app_user u
WHERE u.app_user_id = f.owner_id;

UPDATE field f
SET owner_user_id = fb.representative_user_id
FROM farm_business fb
WHERE fb.farm_business_id = f.farm_business_id
  AND f.owner_user_id IS NULL;

-- [3-2] 검사: 소유주를 정할 수 없는 필지가 있으면 중단
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM field WHERE owner_user_id IS NULL) THEN
        RAISE EXCEPTION 'DDL 10 중단: 소유주를 정할 수 없는 필지가 있다. 소속 계정이 없는 필지(farm_business_id NULL)를 먼저 정리하라.';
    END IF;
END $$;

-- [3-3] 이전 열 제거 후 새 열 이름으로 바꾼다. 인덱스는 다시 만든다.
DROP INDEX IF EXISTS idx_field_owner_id;
ALTER TABLE field DROP COLUMN owner_id;
ALTER TABLE field RENAME COLUMN owner_user_id TO owner_id;
ALTER TABLE field ALTER COLUMN owner_id SET NOT NULL;
CREATE INDEX idx_field_owner_id ON field(owner_id);

-- [3-4] B-25: farm_business_id NOT NULL (등록부 B-25, 소속 계정 식별)
--       적용 전 소속 계정이 NULL인 필지가 없어야 한다(검사는 [3-2]에서 함께 본다).
ALTER TABLE field ALTER COLUMN farm_business_id SET NOT NULL;

COMMIT;

-- ------------------------------------------------------------
-- 검증 쿼리 (적용 후)
-- SELECT count(*) FROM app_user WHERE user_id IS NULL;                 -- 0
-- SELECT count(*) FROM farm_business WHERE representative_user_id IS NULL; -- 0
-- SELECT count(*) FROM field WHERE owner_id IS NULL OR farm_business_id IS NULL; -- 0
-- SELECT conname, pg_get_constraintdef(oid) FROM pg_constraint WHERE conrelid = 'app_user'::regclass; -- app_user_pkey = app_user_id
-- ------------------------------------------------------------
