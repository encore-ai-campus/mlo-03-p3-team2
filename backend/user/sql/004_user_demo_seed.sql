-- 격리된 User 개발·테스트 환경 전용입니다.
START TRANSACTION;
INSERT INTO categories (id, code, name, icon_emoji, display_order)
VALUES      (1, 'food', '식품', '🍎', 0)
          , (2, 'beauty', '뷰티', '💄', 1);
INSERT INTO channels (id, name)
VALUES      (1, '테스트 채널');
INSERT INTO products (id, product_key, channel_id, name, list_price, stock_qty)
VALUES      (1, 'demo-1', 1, '한우 모둠', 18000, 99)
          , (2, 'demo-2', 1, '계란', 8000, 99)
          , (3, 'demo-3', 1, '우유', 3000, 99)
          , (4, 'demo-4', 1, '한우 불고기', 12000, 99);
INSERT INTO popular_keywords (keyword)
VALUES      ('수분크림');
INSERT INTO broadcast_catalog (id, route_key, title, source_partition, source_offset)
VALUES      (101, '101', '테스트 라이브', 0, -1)
          , (115, '115', '테스트 판매 방송', 0, -1)
          , (116, '116', '셰프의 식재료 3화 🥚 계란 with 장희은 셰프님', 0, -1);
INSERT INTO broadcast_product_catalog (id, broadcast_id, product_id, source_partition, source_offset)
VALUES      (1, 115, 1, 0, -1)
          , (2, 116, 2, 0, -1)
          , (3, 116, 3, 0, -1)
          , (4, 115, 4, 0, -1);
COMMIT;
