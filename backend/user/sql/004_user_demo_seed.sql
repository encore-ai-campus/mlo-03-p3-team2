-- 격리된 User 개발·테스트 환경 전용입니다.
START TRANSACTION;
INSERT INTO categories (id, code, name, icon_emoji, display_order)
VALUES      (11, 'produce', '농산물', '🥬', 0)
          , (12, 'meat', '축산물', '🥩', 1)
          , (13, 'seafood', '수산물', '🐟', 2)
          , (14, 'ready-meal', '냉동·간편식', '🍱', 3)
          , (15, 'side-dish', '국·반찬·김치', '🍲', 4)
          , (16, 'noodle-sauce', '면·양념·소스', '🍜', 5)
          , (17, 'snack-bakery', '간식·베이커리', '🥐', 6)
          , (18, 'dairy', '유제품', '🥛', 7)
          , (19, 'drink', '커피·음료', '☕', 8)
          , (20, 'health', '건강식품', '💊', 9);
INSERT INTO products (id, category_id, product_key, name, list_price, stock_qty)
VALUES      (1, 12, 'demo-1', '한우 모둠', 18000, 99)
          , (2, 12, 'demo-2', '계란', 8000, 99)
          , (3, 18, 'demo-3', '우유', 3000, 99)
          , (4, 12, 'demo-4', '한우 불고기', 12000, 99);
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
