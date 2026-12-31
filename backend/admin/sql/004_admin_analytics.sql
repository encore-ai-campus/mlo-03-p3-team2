CREATE TABLE IF NOT EXISTS admin_pipeline_monitors (
    id         BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    name       VARCHAR(100)    NOT NULL,
    source     VARCHAR(8)      NOT NULL,
    job_name   VARCHAR(100)    DEFAULT NULL,
    is_enabled BOOLEAN        NOT NULL DEFAULT TRUE,
    created_at DATETIME(6)    NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6)    NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    CHECK (source IN ('hdfs', 'yarn', 'spark')),
    CHECK (job_name IS NULL OR source = 'spark')
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS admin_analytics_reports (
    id            BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    name          VARCHAR(100)    NOT NULL,
    start_date    DATE            NOT NULL,
    end_date      DATE            NOT NULL,
    broadcast_key VARCHAR(64)     DEFAULT NULL,
    metric        VARCHAR(12)     NOT NULL DEFAULT 'all',
    created_at    DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at    DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    CHECK (start_date <= end_date),
    CHECK (metric IN ('all', 'sales', 'chat', 'sentiment'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 날짜는 KST 집계일, 작업 시각은 UTC입니다. Gold와 ML은 각자 소유한 컬럼을 적재합니다.
CREATE TABLE IF NOT EXISTS admin_analytics_results (
    id                  BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    metric_date         DATE            NOT NULL,
    broadcast_key       VARCHAR(64)     NOT NULL,
    sold_quantity       BIGINT UNSIGNED DEFAULT NULL,
    sales_amount        BIGINT UNSIGNED DEFAULT NULL,
    gross_sales_amount     BIGINT UNSIGNED DEFAULT NULL,
    paid_order_count       BIGINT UNSIGNED DEFAULT NULL,
    refund_amount          BIGINT UNSIGNED DEFAULT NULL,
    refunded_order_count   BIGINT UNSIGNED DEFAULT NULL,
    cancelled_order_count  BIGINT UNSIGNED DEFAULT NULL,
    chat_count          BIGINT UNSIGNED DEFAULT NULL,
    like_count             BIGINT UNSIGNED DEFAULT NULL,
    watch_count            BIGINT UNSIGNED DEFAULT NULL,
    product_view_count     BIGINT UNSIGNED DEFAULT NULL,
    gold_updated_at     DATETIME(6)     DEFAULT NULL,
    positive_count      BIGINT UNSIGNED DEFAULT NULL,
    neutral_count       BIGINT UNSIGNED DEFAULT NULL,
    negative_count      BIGINT UNSIGNED DEFAULT NULL,
    analyzed_chat_count BIGINT UNSIGNED DEFAULT NULL,
    total_chat_count    BIGINT UNSIGNED DEFAULT NULL,
    model_name          VARCHAR(100)    DEFAULT NULL,
    model_version       VARCHAR(100)    DEFAULT NULL,
    model_run_at        DATETIME(6)     DEFAULT NULL,
    created_at          DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at          DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    UNIQUE KEY uq_admin_results_date_broadcast (metric_date, broadcast_key),
    KEY ix_admin_results_broadcast_date (broadcast_key, metric_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
