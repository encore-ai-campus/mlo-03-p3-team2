CREATE TABLE IF NOT EXISTS admin_realtime_bootstrap (
    id             TINYINT UNSIGNED NOT NULL PRIMARY KEY,
    initialized_at DATETIME(6)     DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS admin_realtime_metrics (
    id                 TINYINT UNSIGNED NOT NULL PRIMARY KEY,
    product_count      BIGINT UNSIGNED  NOT NULL DEFAULT 0,
    broadcast_count    BIGINT UNSIGNED  NOT NULL DEFAULT 0,
    chat_count         BIGINT UNSIGNED  NOT NULL DEFAULT 0,
    like_count         BIGINT UNSIGNED  NOT NULL DEFAULT 0,
    order_count        BIGINT UNSIGNED  NOT NULL DEFAULT 0,
    paid_order_count   BIGINT UNSIGNED  NOT NULL DEFAULT 0,
    paid_order_amount  BIGINT UNSIGNED  NOT NULL DEFAULT 0,
    last_event_lag_ms  BIGINT UNSIGNED  DEFAULT NULL,
    last_processed_at  DATETIME(6)      DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS admin_realtime_offsets (
    topic          VARCHAR(255)     NOT NULL,
    partition_id   INT UNSIGNED     NOT NULL,
    last_offset    BIGINT UNSIGNED  NOT NULL,
    event_time_ms  BIGINT UNSIGNED  DEFAULT NULL,
    processed_at   DATETIME(6)      NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    PRIMARY KEY (topic, partition_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS admin_realtime_products (
    product_id   BIGINT UNSIGNED NOT NULL PRIMARY KEY,
    is_deleted   BOOLEAN         NOT NULL DEFAULT FALSE,
    updated_at   DATETIME(6)     DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS admin_realtime_broadcasts (
    broadcast_id    BIGINT UNSIGNED NOT NULL PRIMARY KEY,
    broadcast_type  VARCHAR(16)     NOT NULL,
    is_deleted      BOOLEAN         NOT NULL DEFAULT FALSE,
    updated_at      DATETIME(6)     DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS admin_realtime_chat_messages (
    message_id   BIGINT UNSIGNED NOT NULL PRIMARY KEY,
    broadcast_id BIGINT UNSIGNED NOT NULL,
    is_deleted   BOOLEAN         NOT NULL DEFAULT FALSE,
    updated_at   DATETIME(6)     DEFAULT NULL,
    KEY ix_admin_realtime_chat_active (is_deleted, broadcast_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS admin_realtime_likes (
    broadcast_id BIGINT UNSIGNED NOT NULL,
    user_id      BIGINT UNSIGNED NOT NULL,
    tap_count    BIGINT UNSIGNED NOT NULL,
    is_deleted   BOOLEAN         NOT NULL DEFAULT FALSE,
    updated_at   DATETIME(6)     DEFAULT NULL,
    PRIMARY KEY (broadcast_id, user_id),
    KEY ix_admin_realtime_likes_active (is_deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS admin_realtime_orders (
    order_id      BIGINT UNSIGNED NOT NULL PRIMARY KEY,
    status        VARCHAR(20)     NOT NULL,
    total_amount  BIGINT UNSIGNED NOT NULL,
    is_deleted    BOOLEAN         NOT NULL DEFAULT FALSE,
    updated_at    DATETIME(6)     DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS admin_realtime_order_items (
    item_id                   BIGINT UNSIGNED NOT NULL PRIMARY KEY,
    order_id                  BIGINT UNSIGNED NOT NULL,
    source_broadcast_id       BIGINT UNSIGNED DEFAULT NULL,
    list_price_snapshot       BIGINT UNSIGNED NOT NULL,
    discount_rate_snapshot    TINYINT UNSIGNED NOT NULL,
    quantity                  INT UNSIGNED    NOT NULL,
    is_deleted                BOOLEAN         NOT NULL DEFAULT FALSE,
    updated_at                DATETIME(6)     DEFAULT NULL,
    KEY ix_admin_realtime_items_order (order_id, is_deleted),
    KEY ix_admin_realtime_items_broadcast (source_broadcast_id, is_deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
