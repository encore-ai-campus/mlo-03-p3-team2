-- Enshora MariaDB 스키마 초안
-- 출처: 첨부 enshora-final-data-model.md의 목표 모델.
-- 테이블이 없는 로컬 개발 DB를 선택한 뒤 실행합니다.
-- 기존 서비스 DB의 적용은 데이터 이관을 포함한 별도 Alembic 리비전으로 진행합니다.
-- MongoDB 컬렉션, Elasticsearch 색인, Kafka 설정은 별도 범위입니다.

SET NAMES utf8mb4;

CREATE TABLE users (
    id BIGINT NOT NULL AUTO_INCREMENT,
    login_id VARCHAR(50) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    email VARCHAR(254) NOT NULL,
    role VARCHAR(10) COLLATE utf8mb4_bin NOT NULL DEFAULT 'user',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT pk_users PRIMARY KEY (id),
    CONSTRAINT uq_users_login_id UNIQUE (login_id),
    CONSTRAINT uq_users_email UNIQUE (email),
    CONSTRAINT ck_users_role CHECK (role IN ('user', 'admin')),
    CONSTRAINT ck_users_is_active CHECK (is_active IN (0, 1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE live_broadcasts (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    broadcast_key VARCHAR(50) NOT NULL,
    title VARCHAR(200) NOT NULL,
    scheduled_at DATETIME(6) NULL,
    started_at DATETIME(6) NULL,
    ended_at DATETIME(6) NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (id),
    CONSTRAINT uq_live_broadcasts_key UNIQUE (broadcast_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE live_videos (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    broadcast_id BIGINT UNSIGNED NOT NULL,
    title VARCHAR(200) NOT NULL,
    playback_type VARCHAR(20) NOT NULL,
    status VARCHAR(20) NOT NULL,
    playback_ref VARCHAR(2048) NULL,
    thumbnail_url VARCHAR(2048) NULL,
    published_at DATETIME(6) NULL,
    duration_ms INT UNSIGNED NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (id),
    CONSTRAINT fk_live_videos_broadcast_id FOREIGN KEY(broadcast_id)
        REFERENCES live_broadcasts (id),
    CONSTRAINT ck_live_videos_type CHECK (playback_type IN ('live', 'recorded', 'replay'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX ix_live_videos_1 ON live_videos (status, published_at);

CREATE TABLE live_highlights (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    video_id BIGINT UNSIGNED NOT NULL,
    title VARCHAR(200) NOT NULL,
    start_offset_ms INT UNSIGNED NOT NULL,
    end_offset_ms INT UNSIGNED NOT NULL,
    reason VARCHAR(24) NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (id),
    CONSTRAINT fk_live_highlights_video_id FOREIGN KEY(video_id) REFERENCES live_videos (id),
    CONSTRAINT ck_live_highlights_range CHECK (end_offset_ms > start_offset_ms),
    CONSTRAINT ck_live_highlights_reason CHECK (reason IN ('viewer_peak', 'product_detail'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE live_broadcast_likes (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    broadcast_id BIGINT UNSIGNED NOT NULL,
    user_id BIGINT NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (id),
    CONSTRAINT fk_live_broadcast_likes_broadcast_id FOREIGN KEY(broadcast_id)
        REFERENCES live_broadcasts (id),
    CONSTRAINT fk_live_broadcast_likes_user_id FOREIGN KEY(user_id) REFERENCES users (id),
    CONSTRAINT uq_live_broadcast_likes_1 UNIQUE (broadcast_id, user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- broadcast_id가 NULL이면 카탈로그 상품입니다. 방송에 편성할 때 별도 행을 생성합니다.
CREATE TABLE live_products (
    id INT NOT NULL AUTO_INCREMENT,
    broadcast_id BIGINT UNSIGNED NULL,
    product_key VARCHAR(50) NOT NULL,
    name VARCHAR(160) NOT NULL,
    description TEXT NULL,
    image_url VARCHAR(2048) NULL,
    price INT NOT NULL,
    created_at DATETIME NOT NULL DEFAULT now(),
    updated_at DATETIME NOT NULL DEFAULT now(),
    is_featured BOOLEAN NOT NULL DEFAULT FALSE,
    display_order INT UNSIGNED NOT NULL DEFAULT 0,
    is_listed BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (id),
    CONSTRAINT fk_live_products_broadcast FOREIGN KEY (broadcast_id)
        REFERENCES live_broadcasts (id),
    CONSTRAINT uq_live_products_broadcast_product UNIQUE (broadcast_id, product_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE live_view_sessions (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    video_id BIGINT UNSIGNED NOT NULL,
    viewer_key VARCHAR(64) NOT NULL,
    user_id BIGINT NULL,
    entry_source VARCHAR(100) NULL,
    joined_at DATETIME(6) NOT NULL,
    last_seen_at DATETIME(6) NOT NULL,
    left_at DATETIME(6) NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (id),
    CONSTRAINT fk_live_view_sessions_video_id FOREIGN KEY(video_id) REFERENCES live_videos (id),
    CONSTRAINT fk_live_view_sessions_user_id FOREIGN KEY(user_id) REFERENCES users (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX ix_live_view_sessions_1 ON live_view_sessions (video_id, joined_at);

CREATE INDEX ix_live_view_sessions_2 ON live_view_sessions (video_id, left_at, last_seen_at);

CREATE TABLE live_view_events (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    view_session_id BIGINT UNSIGNED NOT NULL,
    live_product_id INT NULL,
    event_type VARCHAR(32) NOT NULL,
    occurred_at DATETIME(6) NOT NULL,
    playback_offset_ms INT UNSIGNED NULL,
    watch_delta_ms INT UNSIGNED NULL,
    client_event_key VARCHAR(64) NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (id),
    CONSTRAINT fk_live_view_events_view_session_id FOREIGN KEY(view_session_id)
        REFERENCES live_view_sessions (id),
    CONSTRAINT fk_live_view_events_live_product_id FOREIGN KEY(live_product_id)
        REFERENCES live_products (id),
    CONSTRAINT uq_live_view_events_1 UNIQUE (view_session_id, client_event_key),
    CONSTRAINT ck_live_view_events_type
        CHECK (event_type IN ('product_detail_open', 'checkout_click', 'playback_progress')),
    CONSTRAINT ck_live_view_events_product
        CHECK (event_type = 'playback_progress' OR live_product_id IS NOT NULL),
    CONSTRAINT ck_live_view_events_progress CHECK (
        event_type <> 'playback_progress'
        OR (playback_offset_ms IS NOT NULL AND watch_delta_ms IS NOT NULL)
    )
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX ix_live_view_events_1
        ON live_view_events (view_session_id, event_type, playback_offset_ms);

CREATE INDEX ix_live_view_events_2 ON live_view_events (event_type, occurred_at, view_session_id);

CREATE TABLE chat_messages (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    video_id BIGINT UNSIGNED NOT NULL,
    author_alias VARCHAR(80) NOT NULL,
    `body` TEXT NOT NULL,
    sent_at DATETIME(6) NOT NULL,
    playback_offset_ms INT UNSIGNED NULL,
    sentiment_label VARCHAR(16) NULL,
    analyzed_at DATETIME(6) NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (id),
    CONSTRAINT fk_chat_messages_video_id FOREIGN KEY(video_id) REFERENCES live_videos (id),
    CONSTRAINT ck_chat_messages_sentiment
        CHECK (sentiment_label IN ('positive', 'neutral', 'negative'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX ix_chat_messages_1 ON chat_messages (video_id, sent_at);

CREATE TABLE orders (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id BIGINT NOT NULL,
    checkout_event_id BIGINT UNSIGNED NULL,
    order_number VARCHAR(64) NOT NULL,
    status VARCHAR(20) NOT NULL,
    currency CHAR(3) NOT NULL,
    paid_at DATETIME(6) NULL,
    payment_provider VARCHAR(32) NULL,
    provider_payment_ref VARCHAR(128) NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (id),
    CONSTRAINT fk_orders_user_id FOREIGN KEY(user_id) REFERENCES users (id),
    CONSTRAINT fk_orders_checkout_event_id FOREIGN KEY(checkout_event_id)
        REFERENCES live_view_events (id),
    CONSTRAINT uq_orders_1 UNIQUE (order_number),
    CONSTRAINT uq_orders_2 UNIQUE (payment_provider, provider_payment_ref)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX ix_orders_1 ON orders (status, paid_at);

CREATE TABLE order_items (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    order_id BIGINT UNSIGNED NOT NULL,
    live_product_id INT NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    quantity INT UNSIGNED NOT NULL,
    unit_price DECIMAL(12,2) NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (id),
    CONSTRAINT fk_order_items_order_id FOREIGN KEY(order_id) REFERENCES orders (id),
    CONSTRAINT fk_order_items_live_product_id FOREIGN KEY(live_product_id)
        REFERENCES live_products (id),
    CONSTRAINT ck_order_items_quantity CHECK (quantity > 0),
    CONSTRAINT ck_order_items_price CHECK (unit_price >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX ix_order_items_1 ON order_items (live_product_id, order_id);

CREATE TABLE ingredients (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    name VARCHAR(120) NOT NULL,
    normalized_name VARCHAR(120) NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (id),
    CONSTRAINT uq_ingredients_1 UNIQUE (normalized_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE refrigerator_photos (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id BIGINT NOT NULL,
    storage_key VARCHAR(512) NOT NULL,
    status VARCHAR(20) NOT NULL,
    recognized_at DATETIME(6) NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (id),
    CONSTRAINT fk_refrigerator_photos_user_id FOREIGN KEY(user_id) REFERENCES users (id),
    CONSTRAINT uq_refrigerator_photos_1 UNIQUE (storage_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 사용자와 표준 재료의 조합은 한 행만 저장합니다.
CREATE TABLE fridge_items (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id BIGINT NOT NULL,
    ingredient_id BIGINT UNSIGNED NOT NULL,
    source_photo_id BIGINT UNSIGNED NULL,
    quantity DECIMAL(10,3) NULL,
    unit VARCHAR(20) NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (id),
    CONSTRAINT fk_fridge_items_user_id FOREIGN KEY(user_id) REFERENCES users (id),
    CONSTRAINT fk_fridge_items_ingredient_id FOREIGN KEY(ingredient_id) REFERENCES ingredients (id),
    CONSTRAINT fk_fridge_items_source_photo_id FOREIGN KEY(source_photo_id)
        REFERENCES refrigerator_photos (id),
    CONSTRAINT uq_fridge_items_user_ingredient UNIQUE (user_id, ingredient_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE recipes (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    title VARCHAR(200) NOT NULL,
    instructions TEXT NOT NULL,
    source_type VARCHAR(20) NOT NULL,
    owner_user_id BIGINT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    source_recipe_id VARCHAR(100) NULL,
    is_public BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (id),
    CONSTRAINT fk_recipes_owner_user_id FOREIGN KEY(owner_user_id) REFERENCES users (id),
    CONSTRAINT uq_recipes_source_recipe UNIQUE (source_type, source_recipe_id),
    CONSTRAINT ck_recipes_mfds_source_recipe CHECK (
        source_type <> 'mfds'
        OR (source_recipe_id IS NOT NULL AND source_recipe_id REGEXP '[^[:space:]]')
    )
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE recipe_ingredients (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    recipe_id BIGINT UNSIGNED NOT NULL,
    ingredient_id BIGINT UNSIGNED NOT NULL,
    quantity DECIMAL(10,3) NULL,
    unit VARCHAR(20) NULL,
    is_required BOOLEAN NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (id),
    CONSTRAINT fk_recipe_ingredients_recipe_id FOREIGN KEY(recipe_id) REFERENCES recipes (id),
    CONSTRAINT fk_recipe_ingredients_ingredient_id FOREIGN KEY(ingredient_id)
        REFERENCES ingredients (id),
    CONSTRAINT uq_recipe_ingredients_1 UNIQUE (recipe_id, ingredient_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE ingredient_products (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    ingredient_id BIGINT UNSIGNED NOT NULL,
    live_product_id INT NOT NULL,
    PRIMARY KEY (id),
    CONSTRAINT fk_ingredient_products_ingredient FOREIGN KEY (ingredient_id)
        REFERENCES ingredients (id),
    CONSTRAINT fk_ingredient_products_live_product FOREIGN KEY (live_product_id)
        REFERENCES live_products (id),
    CONSTRAINT uq_ingredient_products_pair UNIQUE (ingredient_id, live_product_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 기존 직접 매핑 테이블은 유지합니다. 부족 재료 조회에는 ingredient_products를 사용합니다.
CREATE TABLE recipe_live_products (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    recipe_id BIGINT UNSIGNED NOT NULL,
    live_product_id INT NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (id),
    CONSTRAINT fk_recipe_live_products_recipe_id FOREIGN KEY(recipe_id) REFERENCES recipes (id),
    CONSTRAINT fk_recipe_live_products_live_product_id FOREIGN KEY(live_product_id)
        REFERENCES live_products (id),
    CONSTRAINT uq_recipe_live_products_1 UNIQUE (recipe_id, live_product_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 아래 블록은 기능 확정 후 필요한 항목만 별도로 실행합니다.

/* 화면 구현 후보 컬럼
ALTER TABLE live_videos
    ADD COLUMN original_filename VARCHAR(255) NULL,
    ADD COLUMN storage_key VARCHAR(512) NULL,
    ADD COLUMN file_size_bytes BIGINT UNSIGNED NULL,
    ADD COLUMN description TEXT NULL,
    ADD COLUMN is_public BOOLEAN NOT NULL DEFAULT FALSE;

ALTER TABLE fridge_items
    ADD COLUMN storage_location VARCHAR(30) NULL;

ALTER TABLE recipes
    ADD COLUMN description TEXT NULL,
    ADD COLUMN category VARCHAR(50) NULL,
    ADD COLUMN cook_time_minutes INT UNSIGNED NULL,
    ADD COLUMN servings SMALLINT UNSIGNED NULL,
    ADD COLUMN image_url VARCHAR(2048) NULL;

ALTER TABLE recipe_ingredients
    ADD COLUMN source_ingredient_name VARCHAR(255) NULL;

*/

/* 조건부 기능 테이블
CREATE TABLE user_preferences (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    user_id BIGINT NOT NULL,
    dietary_habit VARCHAR(30) NULL,
    PRIMARY KEY (id),
    CONSTRAINT fk_user_preferences_user FOREIGN KEY (user_id) REFERENCES users (id),
    CONSTRAINT uq_user_preferences_user UNIQUE (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE carts (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    user_id BIGINT NOT NULL,
    PRIMARY KEY (id),
    CONSTRAINT fk_carts_user FOREIGN KEY (user_id) REFERENCES users (id),
    CONSTRAINT uq_carts_user UNIQUE (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE cart_items (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    cart_id BIGINT UNSIGNED NOT NULL,
    live_product_id INT NOT NULL,
    quantity INT UNSIGNED NOT NULL,
    PRIMARY KEY (id),
    CONSTRAINT fk_cart_items_cart FOREIGN KEY (cart_id) REFERENCES carts (id),
    CONSTRAINT fk_cart_items_live_product FOREIGN KEY (live_product_id)
        REFERENCES live_products (id),
    CONSTRAINT uq_cart_items_product UNIQUE (cart_id, live_product_id),
    CONSTRAINT ck_cart_items_quantity CHECK (quantity > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 장바구니 퍼널을 수집하는 경우 기존 이벤트 타입 제약을 교체합니다.
ALTER TABLE live_view_events
    DROP CONSTRAINT ck_live_view_events_type,
    ADD CONSTRAINT ck_live_view_events_type CHECK (
        event_type IN ('product_detail_open', 'checkout_click', 'playback_progress', 'cart_add')
    );
*/

/* 방송별 상품 정렬 인덱스 후보
-- 실제 노출 필터를 포함한 조회의 EXPLAIN을 비교한 뒤 적용합니다.
CREATE INDEX ix_live_products_broadcast_order
    ON live_products (broadcast_id, is_featured DESC, display_order, id);
*/

/* 초기 시연 데이터
-- 기존 로컬 시연 상품을 적재한 뒤 한 번 실행합니다.
-- 방송 키까지 함께 사용해 카탈로그 상품과 다른 방송의 동명 키를 제외합니다.
START TRANSACTION;

INSERT INTO ingredients (name, normalized_name)
VALUES ('방울토마토', '방울토마토'), ('양송이버섯', '양송이버섯'),
       ('올리브유', '올리브유'), ('소금', '소금')
ON DUPLICATE KEY UPDATE id = ingredients.id;

INSERT INTO ingredient_products (ingredient_id, live_product_id)
SELECT i.id, p.id
FROM live_products AS p
JOIN live_broadcasts AS b ON b.id = p.broadcast_id
JOIN ingredients AS i
  ON (b.broadcast_key = 'market' AND p.product_key = 'tomatoes'
      AND i.normalized_name = '방울토마토')
  OR (b.broadcast_key = 'pasta' AND p.product_key = 'mushrooms'
      AND i.normalized_name = '양송이버섯');

INSERT INTO recipes (title, instructions, source_type, source_recipe_id)
SELECT '방울토마토 올리브유 샐러드',
       CONCAT('1. 방울토마토를 씻어 반으로 자른다.', CHAR(10 USING utf8mb4),
              '2. 올리브유와 소금을 넣고 버무린다.'),
       'enshora_demo', 'cherry-tomato-salad'
FROM live_products AS p
JOIN live_broadcasts AS b ON b.id = p.broadcast_id
WHERE b.broadcast_key = 'market' AND p.product_key = 'tomatoes'
UNION ALL
SELECT '양송이버섯 구이',
       CONCAT('1. 양송이버섯을 손질해 반으로 자른다.', CHAR(10 USING utf8mb4),
              '2. 팬에 올리브유를 두르고 양면을 노릇하게 굽는다.',
              CHAR(10 USING utf8mb4), '3. 소금으로 간한다.'),
       'enshora_demo', 'roasted-button-mushrooms'
FROM live_products AS p
JOIN live_broadcasts AS b ON b.id = p.broadcast_id
WHERE b.broadcast_key = 'pasta' AND p.product_key = 'mushrooms';

INSERT INTO recipe_ingredients (recipe_id, ingredient_id, is_required)
SELECT r.id, i.id, TRUE
FROM recipes AS r
JOIN ingredients AS i
  ON i.normalized_name IN ('올리브유', '소금')
  OR (r.source_recipe_id = 'cherry-tomato-salad' AND i.normalized_name = '방울토마토')
  OR (r.source_recipe_id = 'roasted-button-mushrooms' AND i.normalized_name = '양송이버섯')
WHERE r.source_type = 'enshora_demo'
  AND r.source_recipe_id IN ('cherry-tomato-salad', 'roasted-button-mushrooms');

COMMIT;
*/
