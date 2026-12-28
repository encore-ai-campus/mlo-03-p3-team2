-- 전환 전 원본 쓰기를 멈춘 상태에서 테이블별 행 수와 체크섬을 대조한다.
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

CHECKSUM TABLE enshora.broadcasts
             , enshora_live.broadcasts
             , enshora.broadcast_tags
             , enshora_live.broadcast_tags
             , enshora.broadcast_products
             , enshora_live.broadcast_products
             , enshora.broadcast_likes
             , enshora_live.broadcast_likes
             , enshora.chat_messages
             , enshora_live.chat_messages
             , enshora.studio_sessions
             , enshora_live.studio_sessions EXTENDED;
