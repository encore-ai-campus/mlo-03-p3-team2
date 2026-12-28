-- 이전 User 코드로 복구할 때만 사용합니다. 운영 적용 전에 쓰기를 멈춥니다.
ALTER TABLE enshora_user.users
    ADD COLUMN role VARCHAR(16) NOT NULL DEFAULT 'user' AFTER password_hash,
    ADD CONSTRAINT ck_users_role CHECK (role IN ('user', 'admin'));
