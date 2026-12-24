-- 기존 enshora 데이터를 새 서비스 DB 네 개로 복사합니다.
-- 001_create_service_databases.sql 실행 후, 동일 MariaDB 서버에서 한 번 실행합니다.
-- 원본 쓰기를 중단하고 비어 있는 대상 DB에서 실행하며, SQL 오류를 무시하지 않습니다.

START TRANSACTION;

INSERT INTO enshora_admin.admin_accounts (
    id, login_id, password_hash, email, role, is_active, created_at, updated_at
)
SELECT id, login_id, password_hash, email, role, is_active, created_at, updated_at
FROM enshora.users
WHERE role = 'admin'
ORDER BY id;

INSERT INTO enshora_user.users (
    id, login_id, password_hash, email, role, is_active, created_at, updated_at
)
SELECT id, login_id, password_hash, email, role, is_active, created_at, updated_at
FROM enshora.users
WHERE role = 'user'
ORDER BY id;

INSERT INTO enshora_live.live_broadcasts (
    id, broadcast_key, title, status, scheduled_at, started_at, ended_at,
    created_at, updated_at
)
SELECT id, broadcast_key, title,
       CASE
           WHEN ended_at IS NOT NULL THEN 'ended'
           WHEN started_at IS NOT NULL THEN 'live'
           ELSE 'pending'
       END,
       scheduled_at, started_at, ended_at, created_at, updated_at
FROM enshora.live_broadcasts
ORDER BY id;

INSERT INTO enshora_video.broadcast_catalog (
    id, broadcast_key, title, created_at, updated_at
)
SELECT id, broadcast_key, title, created_at, updated_at
FROM enshora.live_broadcasts
ORDER BY id;

INSERT INTO enshora_user.broadcast_catalog (
    id, broadcast_key, title, created_at, updated_at
)
SELECT id, broadcast_key, title, created_at, updated_at
FROM enshora.live_broadcasts
ORDER BY id;

INSERT INTO enshora_video.live_videos (
    id, broadcast_id, title, playback_type, status, playback_ref, thumbnail_url,
    published_at, duration_ms, created_at, updated_at
)
SELECT id, broadcast_id, title, playback_type, status, playback_ref, thumbnail_url,
       published_at, duration_ms, created_at, updated_at
FROM enshora.live_videos
WHERE playback_type IN ('recorded', 'replay')
ORDER BY id;

INSERT INTO enshora_video.short_videos (
    id, short_key, title, description, category, channel_name, video_url,
    thumbnail_url, duration_sec, views, likes, tags_json, notice, product_name,
    product_price, product_stock, product_emoji, status, published_at,
    created_at, updated_at
)
SELECT id, short_key, title, description, category, channel_name, video_url,
       thumbnail_url, duration_sec, views, likes, tags_json, notice, product_name,
       product_price, product_stock, product_emoji, status, published_at,
       created_at, updated_at
FROM enshora.short_videos
ORDER BY id;

INSERT INTO enshora_user.live_products (
    id, product_key, broadcast_id, name, price, description, image_url,
    created_at, updated_at
)
SELECT id, product_key, broadcast_id, name, price, description, image_url,
       created_at, updated_at
FROM enshora.live_products
ORDER BY id;

INSERT INTO enshora_user.video_search_items (
    id, source_type, source_id, broadcast_id, title, playback_type,
    created_at, updated_at
)
SELECT id,
       CASE playback_type WHEN 'live' THEN 'legacy_live_video' ELSE 'replay' END,
       id, broadcast_id, title, playback_type, created_at, updated_at
FROM enshora.live_videos
WHERE playback_type IN ('live', 'replay')
ORDER BY id;

COMMIT;
