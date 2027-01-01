-- enshora_video 전용 스키마
CREATE TABLE video_assets (
    id               BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY
  , route_key        VARCHAR(120) NOT NULL UNIQUE
  , broadcast_id     BIGINT UNSIGNED NULL
  , asset_type       VARCHAR(20) NOT NULL CHECK (asset_type IN ('clip', 'replay'))
  , status           VARCHAR(20) NOT NULL DEFAULT 'published'
                     CHECK (status IN ('processing', 'published', 'archived', 'deleted'))
  , title            VARCHAR(255) NOT NULL
  , description      TEXT NULL
  , video_title      VARCHAR(255) NULL
  , video_url        VARCHAR(500) NOT NULL
  , thumbnail_url    VARCHAR(500) NULL
  , duration_sec     INT UNSIGNED NOT NULL DEFAULT 0
  , view_count       INT UNSIGNED NOT NULL DEFAULT 0
  , created_at       DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
  , updated_at       DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)
);

CREATE INDEX idx_assets_type_status_id ON video_assets (asset_type, status, id);
CREATE INDEX idx_assets_broadcast ON video_assets (broadcast_id);

CREATE TABLE broadcast_catalog (
    broadcast_id     BIGINT UNSIGNED NOT NULL PRIMARY KEY
  , route_key        VARCHAR(120) NOT NULL
  , broadcast_type   VARCHAR(20) NOT NULL DEFAULT 'live'
  , title            VARCHAR(255) NOT NULL
  , category_id      BIGINT UNSIGNED NULL
  , started_at       DATETIME(6) NULL
  , ended_at         DATETIME(6) NULL
  , final_like_count INT UNSIGNED NOT NULL DEFAULT 0
  , is_deleted       TINYINT(1) NOT NULL DEFAULT 0
  , source_partition INT NOT NULL DEFAULT 0
  , source_offset    BIGINT NOT NULL DEFAULT -1
  , created_at       DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
  , updated_at       DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)
);
