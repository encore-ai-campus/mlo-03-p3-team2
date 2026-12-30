-- 기존 enshora_user에 User API를 배포하기 전에 적용합니다.
ALTER TABLE orders
    ADD COLUMN IF NOT EXISTS cancelled_at DATETIME(6) DEFAULT NULL AFTER paid_at
  , ADD COLUMN IF NOT EXISTS refunded_at DATETIME(6) DEFAULT NULL AFTER cancelled_at
  , ADD COLUMN IF NOT EXISTS payment_kind VARCHAR(20) DEFAULT NULL AFTER refunded_at
  , ADD COLUMN IF NOT EXISTS payment_request_id CHAR(36) DEFAULT NULL AFTER payment_kind
  , ADD UNIQUE INDEX IF NOT EXISTS uq_orders_payment_request (user_id, payment_request_id);

CREATE TABLE IF NOT EXISTS product_views (
    id           BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    view_id      CHAR(36)        NOT NULL,
    product_id   BIGINT UNSIGNED NOT NULL,
    broadcast_id BIGINT UNSIGNED NOT NULL,
    created_at   DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at   DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    UNIQUE KEY uq_product_views_view (view_id),
    KEY ix_product_views_broadcast_created (broadcast_id, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
