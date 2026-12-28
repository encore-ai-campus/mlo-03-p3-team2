CREATE TABLE IF NOT EXISTS admin_accounts (
    id             BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    login_id       VARCHAR(50)     NOT NULL,
    email          VARCHAR(254)    NOT NULL,
    password_hash  VARCHAR(255)    NOT NULL,
    role           VARCHAR(16)     NOT NULL DEFAULT 'admin',
    is_active      BOOLEAN         NOT NULL DEFAULT TRUE,
    created_at     DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at     DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    UNIQUE KEY uq_admin_accounts_login_id (login_id),
    UNIQUE KEY uq_admin_accounts_email (email),
    CONSTRAINT ck_admin_accounts_role CHECK (role = 'admin')
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
