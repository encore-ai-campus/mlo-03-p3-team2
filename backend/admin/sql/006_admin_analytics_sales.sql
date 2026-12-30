-- Admin API와 Spark 배포 전에 적용합니다.
ALTER TABLE admin_analytics_results
    ADD COLUMN IF NOT EXISTS gross_sales_amount BIGINT UNSIGNED DEFAULT NULL AFTER sales_amount,
    ADD COLUMN IF NOT EXISTS paid_order_count BIGINT UNSIGNED DEFAULT NULL AFTER gross_sales_amount,
    ADD COLUMN IF NOT EXISTS refund_amount BIGINT UNSIGNED DEFAULT NULL AFTER paid_order_count,
    ADD COLUMN IF NOT EXISTS refunded_order_count BIGINT UNSIGNED DEFAULT NULL AFTER refund_amount,
    ADD COLUMN IF NOT EXISTS cancelled_order_count BIGINT UNSIGNED DEFAULT NULL AFTER refunded_order_count;
