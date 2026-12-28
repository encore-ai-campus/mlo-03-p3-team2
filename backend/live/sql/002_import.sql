-- 승인 후 비어 있는 enshora_live에서 한 트랜잭션으로 실행한다.
-- 원본과 대상의 6개 테이블은 컬럼 순서·자료형이 같다. 상품은 Kafka에서 채운다.

INSERT INTO broadcasts
SELECT      *
FROM        enshora.broadcasts;

INSERT INTO broadcast_tags
SELECT      *
FROM        enshora.broadcast_tags;

INSERT INTO broadcast_products
SELECT      *
FROM        enshora.broadcast_products;

INSERT INTO broadcast_likes
SELECT      *
FROM        enshora.broadcast_likes;

INSERT INTO chat_messages
SELECT      *
FROM        enshora.chat_messages;

INSERT INTO studio_sessions
SELECT      *
FROM        enshora.studio_sessions;

INSERT INTO chat_authors (id, login_id)
SELECT   DISTINCT u.id
       , u.login_id
FROM     enshora.users u
JOIN     chat_messages m
ON       m.user_id = u.id;
