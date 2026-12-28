CREATE TABLE IF NOT EXISTS admin_list_ready (
    id TINYINT UNSIGNED NOT NULL PRIMARY KEY,
    initialized_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS admin_list_offsets (
    topic VARCHAR(255) NOT NULL,
    partition_id INT UNSIGNED NOT NULL,
    last_offset BIGINT UNSIGNED NOT NULL,
    event_time_ms BIGINT UNSIGNED DEFAULT NULL,
    processed_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    PRIMARY KEY (topic, partition_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS admin_list_entries (
    entity_type VARCHAR(16) NOT NULL,
    entity_id BIGINT UNSIGNED NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (entity_type, entity_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
