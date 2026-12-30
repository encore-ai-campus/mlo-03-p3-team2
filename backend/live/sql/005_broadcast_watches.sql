-- 기존 enshora_live에 시청 기록 API를 배포하기 전에 적용한다.
CREATE TABLE IF NOT EXISTS broadcast_watches (
    id            BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    broadcast_id  BIGINT UNSIGNED NOT NULL,
    browser_id    CHAR(36)        NOT NULL,
    watched_at    DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    created_at    DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at    DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT fk_broadcast_watches_broadcast FOREIGN KEY (broadcast_id) REFERENCES broadcasts (id),
    KEY ix_broadcast_watches_recent (broadcast_id, browser_id, watched_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
