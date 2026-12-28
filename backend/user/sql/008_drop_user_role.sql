-- 모든 User 슬롯이 컬럼 없이 동작하고 승인된 운영 전환에서만 실행합니다.
ALTER TABLE enshora_user.users
    DROP CONSTRAINT ck_users_role,
    DROP COLUMN role;
