-- Admin API 및 Spark 배포 전에 적용합니다.
ALTER TABLE admin_analytics_results
    ADD COLUMN IF NOT EXISTS product_view_count BIGINT UNSIGNED DEFAULT NULL;
