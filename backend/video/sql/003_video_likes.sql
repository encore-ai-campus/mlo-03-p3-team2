ALTER TABLE broadcast_catalog
    ADD COLUMN IF NOT EXISTS end_position VARCHAR(100) NULL AFTER ended_at;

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
