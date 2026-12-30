-- 전환 전 원본 쓰기를 멈춘 상태에서 행 수와 데이터를 대조한다.
SELECT   'broadcasts' AS table_name
       , (SELECT COUNT(*) FROM enshora.broadcasts) AS original_count
       , (SELECT COUNT(*) FROM enshora_live.broadcasts) AS live_count
UNION ALL
SELECT   'broadcast_tags' AS table_name
       , (SELECT COUNT(*) FROM enshora.broadcast_tags) AS original_count
       , (SELECT COUNT(*) FROM enshora_live.broadcast_tags) AS live_count
UNION ALL
SELECT   'broadcast_products' AS table_name
       , (SELECT COUNT(*) FROM enshora.broadcast_products) AS original_count
       , (SELECT COUNT(*) FROM enshora_live.broadcast_products) AS live_count
UNION ALL
SELECT   'broadcast_likes' AS table_name
       , (SELECT COUNT(*) FROM enshora.broadcast_likes) AS original_count
       , (SELECT COUNT(*) FROM enshora_live.broadcast_likes) AS live_count
UNION ALL
SELECT   'chat_messages' AS table_name
       , (SELECT COUNT(*) FROM enshora.chat_messages) AS original_count
       , (SELECT COUNT(*) FROM enshora_live.chat_messages) AS live_count
UNION ALL
SELECT   'studio_sessions' AS table_name
       , (SELECT COUNT(*) FROM enshora.studio_sessions) AS original_count
       , (SELECT COUNT(*) FROM enshora_live.studio_sessions) AS live_count;

-- 방송은 공통 컬럼을 비교한다. 건수가 같고 다른 행이 0건이면 일치한다.
SELECT   COUNT(*) AS mismatched_broadcasts
FROM     enshora.broadcasts src
LEFT JOIN enshora_live.broadcasts dst
ON       dst.id = src.id
WHERE    dst.id IS NULL
OR       NOT (
            src.route_key             <=> dst.route_key
       AND src.category_id           <=> dst.category_id
       AND src.broadcast_type        <=> dst.broadcast_type
       AND src.title                 <=> dst.title
       AND src.video_title           <=> dst.video_title
       AND src.is_featured           <=> dst.is_featured
       AND src.theme_color_primary   <=> dst.theme_color_primary
       AND src.theme_color_secondary <=> dst.theme_color_secondary
       AND src.thumbnail_url         <=> dst.thumbnail_url
       AND src.video_url             <=> dst.video_url
       AND src.notice_text           <=> dst.notice_text
       AND src.duration_sec          <=> dst.duration_sec
       AND src.view_count            <=> dst.view_count
       AND src.started_at            <=> dst.started_at
       AND src.ended_at              <=> dst.ended_at
       AND src.created_at            <=> dst.created_at
       AND src.updated_at            <=> dst.updated_at
);

CHECKSUM TABLE enshora.broadcast_tags
             , enshora_live.broadcast_tags
             , enshora.broadcast_products
             , enshora_live.broadcast_products
             , enshora.broadcast_likes
             , enshora_live.broadcast_likes
             , enshora.chat_messages
             , enshora_live.chat_messages
             , enshora.studio_sessions
             , enshora_live.studio_sessions EXTENDED;
