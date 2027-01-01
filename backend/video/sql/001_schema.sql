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
  , end_position     VARCHAR(100) NULL
  , final_like_count INT UNSIGNED NOT NULL DEFAULT 0
  , is_deleted       TINYINT(1) NOT NULL DEFAULT 0
  , source_partition INT NOT NULL DEFAULT 0
  , source_offset    BIGINT NOT NULL DEFAULT -1
  , created_at       DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
  , updated_at       DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)
);

-- Live에서 좋아요를 등록하면 새 id가 생기고 취소하면 해당 행이 삭제된다.
CREATE TABLE IF NOT EXISTS live_likes (
    id               BIGINT UNSIGNED NOT NULL PRIMARY KEY
  , broadcast_id     BIGINT UNSIGNED NOT NULL
  , user_id          BIGINT UNSIGNED NOT NULL
  , liked_position   VARCHAR(100) NOT NULL
  , removed_position VARCHAR(100) NULL
);

CREATE INDEX IF NOT EXISTS idx_live_likes_user ON live_likes (broadcast_id, user_id);

-- 영상에서 직접 선택한 상태가 라이브에서 이어받은 상태보다 우선한다.
CREATE TABLE IF NOT EXISTS video_likes (
    asset_id         BIGINT UNSIGNED NOT NULL
  , user_id          BIGINT UNSIGNED NOT NULL
  , is_liked         TINYINT(1) NOT NULL
  , PRIMARY KEY (asset_id, user_id)
  , FOREIGN KEY (asset_id) REFERENCES video_assets (id) ON DELETE CASCADE
);

CREATE VIEW IF NOT EXISTS video_like_users AS
    SELECT   asset_id, user_id
    FROM     video_likes
    WHERE    is_liked = 1
    UNION ALL
    SELECT   va.id, ll.user_id
    FROM     video_assets va
    JOIN     broadcast_catalog bc ON bc.broadcast_id = va.broadcast_id
    JOIN     live_likes ll ON ll.broadcast_id = bc.broadcast_id
    LEFT JOIN video_likes vl ON vl.asset_id = va.id AND vl.user_id = ll.user_id
    WHERE    va.asset_type = 'replay'
    AND      bc.is_deleted = 0
    AND      bc.ended_at IS NOT NULL
    AND      ll.liked_position <= bc.end_position
    AND      (ll.removed_position IS NULL OR ll.removed_position > bc.end_position)
    AND      vl.asset_id IS NULL;
