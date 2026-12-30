-- Spark와 Admin API 배포 전에 적용합니다.
ALTER TABLE admin_analytics_results
    ADD COLUMN IF NOT EXISTS like_count BIGINT UNSIGNED DEFAULT NULL;
