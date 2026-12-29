CREATE TABLE IF NOT EXISTS admin_realtime_v2_ready (
    id        TINYINT UNSIGNED NOT NULL PRIMARY KEY,
    ready_at  DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS admin_realtime_products_v2 (
    product_id  BIGINT UNSIGNED NOT NULL PRIMARY KEY,
    is_deleted  BOOLEAN         NOT NULL DEFAULT FALSE,
    updated_at  DATETIME(6)     DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS admin_realtime_orders_v2 (
    order_id      BIGINT UNSIGNED NOT NULL PRIMARY KEY,
    status        VARCHAR(20)     NOT NULL,
    total_amount  BIGINT UNSIGNED NOT NULL,
    is_deleted    BOOLEAN         NOT NULL DEFAULT FALSE,
    updated_at    DATETIME(6)     DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS admin_realtime_order_items_v2 (
    item_id                   BIGINT UNSIGNED NOT NULL PRIMARY KEY,
    order_id                  BIGINT UNSIGNED NOT NULL,
    source_broadcast_id       BIGINT UNSIGNED DEFAULT NULL,
    list_price_snapshot       BIGINT UNSIGNED NOT NULL,
    discount_rate_snapshot    TINYINT UNSIGNED NOT NULL,
    quantity                  INT UNSIGNED    NOT NULL,
    is_deleted                BOOLEAN         NOT NULL DEFAULT FALSE,
    updated_at                DATETIME(6)     DEFAULT NULL,
    KEY ix_admin_realtime_items_v2_order (order_id, is_deleted),
    KEY ix_admin_realtime_items_v2_broadcast (source_broadcast_id, is_deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
