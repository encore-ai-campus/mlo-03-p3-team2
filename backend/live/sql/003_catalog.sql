-- 채널·카테고리 토픽이 없는 동안 최초 이관과 목록 변경 시 갱신한다.
INSERT INTO category_catalog (id, code)
SELECT   c.id
       , c.code
FROM     enshora_user.categories c
WHERE    TRUE
ON DUPLICATE KEY UPDATE code = VALUES(code);

INSERT INTO channel_catalog (id, name, avatar_emoji, avatar_url, follower_count)
SELECT   c.id
       , c.name
       , c.avatar_emoji
       , c.avatar_url
       , (SELECT COUNT(*) FROM enshora_user.channel_follows f WHERE f.channel_id = c.id)
FROM     enshora_user.channels c
WHERE    TRUE
ON DUPLICATE KEY UPDATE name           = VALUES(name)
                      , avatar_emoji   = VALUES(avatar_emoji)
                      , avatar_url     = VALUES(avatar_url)
                      , follower_count = VALUES(follower_count);
