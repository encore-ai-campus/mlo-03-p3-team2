-- MariaDB 10.11 기준의 신규 서비스 DB 생성 초안입니다.
-- 기준 스키마는 testdb-01의 enshora입니다. 빈 환경에 적용하는 DDL입니다.

CREATE DATABASE enshora_admin CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE enshora_live CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE enshora_video CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE enshora_user CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE TABLE enshora_admin.admin_accounts (
    id BIGINT NOT NULL AUTO_INCREMENT,
    login_id VARCHAR(50) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    email VARCHAR(254) NOT NULL,
    role VARCHAR(10) COLLATE utf8mb4_bin NOT NULL DEFAULT 'admin',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_admin_accounts_login_id (login_id),
    UNIQUE KEY uq_admin_accounts_email (email),
    CONSTRAINT ck_admin_accounts_role CHECK (role = 'admin'),
    CONSTRAINT ck_admin_accounts_is_active CHECK (is_active IN (0, 1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE enshora_live.live_broadcasts (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    broadcast_key VARCHAR(50) NOT NULL,
    title VARCHAR(200) NOT NULL,
    status VARCHAR(20) COLLATE utf8mb4_bin NOT NULL DEFAULT 'pending',
    scheduled_at DATETIME(6) NULL,
    started_at DATETIME(6) NULL,
    ended_at DATETIME(6) NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (id),
    UNIQUE KEY uq_live_broadcasts_key (broadcast_key),
    KEY ix_live_broadcasts_status_started (status, started_at, id),
    CONSTRAINT ck_live_broadcasts_status CHECK (status IN ('pending', 'live', 'ended'))
) ENGINE=InnoDB AUTO_INCREMENT=500 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 원본 방송 ID를 그대로 저장합니다.
CREATE TABLE enshora_video.broadcast_catalog (
    id BIGINT UNSIGNED NOT NULL,
    broadcast_key VARCHAR(50) NOT NULL,
    title VARCHAR(200) NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (id),
    UNIQUE KEY uq_broadcast_catalog_key (broadcast_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE enshora_video.live_videos (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    broadcast_id BIGINT UNSIGNED NOT NULL,
    title VARCHAR(200) NOT NULL,
    playback_type VARCHAR(20) COLLATE utf8mb4_bin NOT NULL,
    status VARCHAR(20) NOT NULL,
    playback_ref VARCHAR(2048) NULL,
    thumbnail_url VARCHAR(2048) NULL,
    published_at DATETIME(6) NULL,
    duration_ms INT UNSIGNED NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (id),
    KEY ix_live_videos_broadcast (broadcast_id),
    KEY ix_live_videos_1 (status, published_at),
    CONSTRAINT ck_live_videos_type CHECK (playback_type IN ('recorded', 'replay')),
    CONSTRAINT fk_live_videos_broadcast FOREIGN KEY (broadcast_id)
        REFERENCES enshora_video.broadcast_catalog (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE enshora_video.short_videos (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    short_key VARCHAR(100) NOT NULL,
    title VARCHAR(200) NULL,
    description TEXT NULL,
    category VARCHAR(80) NULL,
    channel_name VARCHAR(120) NULL,
    video_url VARCHAR(2048) NOT NULL,
    thumbnail_url VARCHAR(2048) NULL,
    duration_sec INT UNSIGNED NULL,
    views BIGINT UNSIGNED NOT NULL DEFAULT 0,
    likes BIGINT UNSIGNED NOT NULL DEFAULT 0,
    tags_json TEXT NULL,
    notice VARCHAR(500) NULL,
    product_name VARCHAR(200) NULL,
    product_price INT UNSIGNED NULL,
    product_stock INT UNSIGNED NULL,
    product_emoji VARCHAR(16) NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'published',
    published_at DATETIME(6) NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (id),
    UNIQUE KEY uq_short_videos_key (short_key),
    KEY ix_short_videos_1 (status, published_at),
    KEY ix_short_videos_2 (category, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE enshora_user.users (
    id BIGINT NOT NULL AUTO_INCREMENT,
    login_id VARCHAR(50) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    email VARCHAR(254) NOT NULL,
    role VARCHAR(10) COLLATE utf8mb4_bin NOT NULL DEFAULT 'user',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_users_login_id (login_id),
    UNIQUE KEY uq_users_email (email),
    CONSTRAINT ck_users_role CHECK (role = 'user'),
    CONSTRAINT ck_users_is_active CHECK (is_active IN (0, 1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 원본 방송 ID를 그대로 저장합니다.
CREATE TABLE enshora_user.broadcast_catalog (
    id BIGINT UNSIGNED NOT NULL,
    broadcast_key VARCHAR(50) NOT NULL,
    title VARCHAR(200) NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (id),
    UNIQUE KEY uq_broadcast_catalog_key (broadcast_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE enshora_user.live_products (
    id INT NOT NULL AUTO_INCREMENT,
    product_key VARCHAR(50) NOT NULL,
    broadcast_id BIGINT UNSIGNED NOT NULL,
    name VARCHAR(160) NOT NULL,
    price INT NOT NULL,
    description TEXT NULL,
    image_url VARCHAR(2048) NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_live_products_key (product_key),
    KEY ix_live_products_broadcast_id (broadcast_id, id),
    CONSTRAINT fk_live_products_broadcast FOREIGN KEY (broadcast_id)
        REFERENCES enshora_user.broadcast_catalog (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE enshora_user.video_search_items (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    source_type VARCHAR(24) COLLATE utf8mb4_bin NOT NULL,
    source_id BIGINT UNSIGNED NOT NULL,
    broadcast_id BIGINT UNSIGNED NOT NULL,
    title VARCHAR(200) NOT NULL,
    playback_type VARCHAR(20) COLLATE utf8mb4_bin NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (id),
    UNIQUE KEY uq_video_search_items_source (source_type, source_id),
    KEY ix_video_search_items_broadcast (broadcast_id),
    CONSTRAINT ck_video_search_items_type CHECK (
        (source_type IN ('legacy_live_video', 'live_broadcast') AND playback_type = 'live')
        OR (source_type = 'replay' AND playback_type = 'replay')
    ),
    CONSTRAINT fk_video_search_items_broadcast FOREIGN KEY (broadcast_id)
        REFERENCES enshora_user.broadcast_catalog (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
