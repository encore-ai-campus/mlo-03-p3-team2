-- 첫 조회본 구성 전용입니다. Live 쓰기를 멈추고 CDC가 Kafka 끝 위치까지 도달한 상태에서 실행합니다.
-- 새 User 소비 그룹은 이 시점의 토픽·파티션 끝 위치에서 시작합니다.
START TRANSACTION;

INSERT INTO broadcast_catalog (id, route_key, title, source_offset)
SELECT   id
       , route_key
       , title
       , -1
FROM     enshora_live.broadcasts;

INSERT INTO broadcast_product_catalog (id, broadcast_id, product_id, source_offset)
SELECT   id
       , broadcast_id
       , product_id
       , -1
FROM     enshora_live.broadcast_products;

COMMIT;
