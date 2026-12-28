-- 기존 데이터 이관이 승인된 경우에만 비어 있는 enshora_user 연결에서 실행합니다.
-- 실행기는 첫 SQL 오류에서 중단하고 연결을 종료해야 합니다.
START TRANSACTION;

-- 기존 관리자 계정의 User 전환을 막습니다. 발견 시 이관을 중단합니다.
CREATE TEMPORARY TABLE user_import_role_guard (
    allowed INT NOT NULL CHECK (allowed = 1)
);
INSERT INTO user_import_role_guard (allowed)
SELECT   CASE WHEN EXISTS (SELECT 1 FROM enshora.users WHERE BINARY role <> 'user') THEN 0 ELSE 1 END;
DROP TEMPORARY TABLE user_import_role_guard;

INSERT INTO users (id
       , login_id
       , email
       , password_hash
       , is_active
       , created_at
       , updated_at)
SELECT   id
       , login_id
       , email
       , password_hash
       , is_active
       , created_at
       , updated_at
FROM     enshora.users;

INSERT INTO categories (id
       , code
       , name
       , icon_emoji
       , display_order
       , created_at
       , updated_at)
SELECT   id
       , code
       , name
       , icon_emoji
       , display_order
       , created_at
       , updated_at
FROM     enshora.categories;

INSERT INTO channels (id
       , name
       , avatar_emoji
       , avatar_url
       , created_at
       , updated_at)
SELECT   id
       , name
       , avatar_emoji
       , avatar_url
       , created_at
       , updated_at
FROM     enshora.channels;

INSERT INTO channel_follows (id
       , user_id
       , channel_id
       , created_at
       , updated_at)
SELECT   id
       , user_id
       , channel_id
       , created_at
       , updated_at
FROM     enshora.channel_follows;

INSERT INTO products (id
       , product_key
       , channel_id
       , name
       , image_url
       , list_price
       , discount_rate
       , stock_qty
       , is_free_shipping
       , created_at
       , updated_at)
SELECT   id
       , product_key
       , channel_id
       , name
       , image_url
       , list_price
       , discount_rate
       , stock_qty
       , is_free_shipping
       , created_at
       , updated_at
FROM     enshora.products;

INSERT INTO carts (id
       , user_id
       , created_at
       , updated_at)
SELECT   id
       , user_id
       , created_at
       , updated_at
FROM     enshora.carts;

INSERT INTO cart_items (id
       , cart_id
       , product_id
       , source_broadcast_id
       , quantity
       , created_at
       , updated_at)
SELECT   id
       , cart_id
       , product_id
       , source_broadcast_id
       , quantity
       , created_at
       , updated_at
FROM     enshora.cart_items;

INSERT INTO orders (id
       , order_number
       , user_id
       , status
       , shipping_fee
       , total_amount
       , paid_at
       , created_at
       , updated_at)
SELECT   id
       , order_number
       , user_id
       , status
       , shipping_fee
       , total_amount
       , paid_at
       , created_at
       , updated_at
FROM     enshora.orders;

INSERT INTO order_items (id
       , order_id
       , product_id
       , source_broadcast_id
       , product_name_snapshot
       , list_price_snapshot
       , discount_rate_snapshot
       , quantity
       , created_at
       , updated_at)
SELECT   id
       , order_id
       , product_id
       , source_broadcast_id
       , product_name_snapshot
       , list_price_snapshot
       , discount_rate_snapshot
       , quantity
       , created_at
       , updated_at
FROM     enshora.order_items;

INSERT INTO popular_keywords (id
       , keyword
       , display_order
       , is_active
       , created_at
       , updated_at)
SELECT   id
       , keyword
       , display_order
       , is_active
       , created_at
       , updated_at
FROM     enshora.popular_keywords;

COMMIT;
