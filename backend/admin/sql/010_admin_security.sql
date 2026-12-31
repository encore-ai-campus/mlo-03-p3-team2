CREATE TABLE IF NOT EXISTS admin_security_hourly (
    id                 BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    event_date         DATE            NOT NULL,
    hour_kst           TINYINT UNSIGNED NOT NULL,
    target_service     VARCHAR(32)     NOT NULL,
    alert_count        BIGINT UNSIGNED NOT NULL DEFAULT 0,
    conn_count         BIGINT UNSIGNED NOT NULL DEFAULT 0,
    total_orig_bytes   BIGINT UNSIGNED NOT NULL DEFAULT 0,
    total_resp_bytes   BIGINT UNSIGNED NOT NULL DEFAULT 0,
    gold_updated_at    DATETIME(6)     NOT NULL,
    created_at         DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at         DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    UNIQUE KEY uq_admin_security_hourly (event_date, hour_kst, target_service)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS admin_security_sid_daily (
    id                 BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    event_date         DATE            NOT NULL,
    sid                BIGINT UNSIGNED NOT NULL,
    target_service     VARCHAR(32)     NOT NULL,
    msg                VARCHAR(255)    NOT NULL,
    alert_count        BIGINT UNSIGNED NOT NULL DEFAULT 0,
    first_seen_at      DATETIME(6)     NOT NULL,
    last_seen_at       DATETIME(6)     NOT NULL,
    gold_updated_at    DATETIME(6)     NOT NULL,
    created_at         DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at         DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    UNIQUE KEY uq_admin_security_sid_daily (event_date, sid, target_service)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS admin_security_inbound_clients (
    id                 BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    event_date         DATE            NOT NULL,
    orig_h             VARCHAR(45)     NOT NULL,
    conn_count         BIGINT UNSIGNED NOT NULL DEFAULT 0,
    distinct_ports     INT UNSIGNED    NOT NULL DEFAULT 0,
    total_orig_bytes   BIGINT UNSIGNED NOT NULL DEFAULT 0,
    total_resp_bytes   BIGINT UNSIGNED NOT NULL DEFAULT 0,
    first_seen_at      DATETIME(6)     NOT NULL,
    last_seen_at       DATETIME(6)     NOT NULL,
    gold_updated_at    DATETIME(6)     NOT NULL,
    created_at         DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at         DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    UNIQUE KEY uq_admin_security_inbound_clients (event_date, orig_h)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
