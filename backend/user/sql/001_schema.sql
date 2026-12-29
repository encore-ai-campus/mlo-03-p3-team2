CREATE TABLE users (
    id             BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    login_id       VARCHAR(50)     NOT NULL,
    email          VARCHAR(254)    NOT NULL,
    password_hash  VARCHAR(255)    NOT NULL,
    role           VARCHAR(16)     NOT NULL DEFAULT 'user',
    is_active      BOOLEAN         NOT NULL DEFAULT TRUE,
    created_at     DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at     DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    UNIQUE KEY uq_users_login_id (login_id),
    UNIQUE KEY uq_users_email (email),
    CONSTRAINT ck_users_role CHECK (role IN ('user', 'admin'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE categories (
    id             BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    code           VARCHAR(30)       NOT NULL,
    name           VARCHAR(50)       NOT NULL,
    icon_emoji     VARCHAR(16)       NOT NULL,
    display_order  SMALLINT UNSIGNED NOT NULL DEFAULT 0,
    created_at     DATETIME(6)       NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at     DATETIME(6)       NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    UNIQUE KEY uq_categories_code (code),
    KEY ix_categories_order (display_order)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE channels (
    id            BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    name          VARCHAR(100)    NOT NULL,
    description   VARCHAR(500)    DEFAULT NULL,
    avatar_emoji  VARCHAR(16)     DEFAULT NULL,
    avatar_url    VARCHAR(2048)   DEFAULT NULL,
    banner_url    VARCHAR(2048)   DEFAULT NULL,
    created_at    DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at    DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE channel_follows (
    id          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    user_id     BIGINT UNSIGNED NOT NULL,
    channel_id  BIGINT UNSIGNED NOT NULL,
    created_at  DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at  DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT fk_channel_follows_user FOREIGN KEY (user_id) REFERENCES users (id),
    CONSTRAINT fk_channel_follows_channel FOREIGN KEY (channel_id) REFERENCES channels (id),
    UNIQUE KEY uq_channel_follows_user_channel (user_id, channel_id),
    KEY ix_channel_follows_channel (channel_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE broadcasts (
    id                     BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    route_key              VARCHAR(50)     NOT NULL,
    channel_id             BIGINT UNSIGNED NOT NULL,
    category_id            BIGINT UNSIGNED NOT NULL,
    broadcast_type         VARCHAR(16)     NOT NULL,
    title                  VARCHAR(200)    NOT NULL,
    video_title            VARCHAR(200)    DEFAULT NULL,
    is_featured            BOOLEAN         NOT NULL DEFAULT FALSE,
    theme_color_primary    CHAR(7)         DEFAULT NULL,
    theme_color_secondary  CHAR(7)         DEFAULT NULL,
    thumbnail_url          VARCHAR(2048)   DEFAULT NULL,
    video_url              VARCHAR(2048)   DEFAULT NULL,
    notice_text            TEXT            DEFAULT NULL,
    duration_sec           INT UNSIGNED    DEFAULT NULL,
    view_count             INT UNSIGNED    NOT NULL DEFAULT 0,
    started_at             DATETIME(6)     DEFAULT NULL,
    ended_at               DATETIME(6)     DEFAULT NULL,
    created_at             DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at             DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    UNIQUE KEY uq_broadcasts_route_key (route_key),
    CONSTRAINT fk_broadcasts_channel FOREIGN KEY (channel_id) REFERENCES channels (id),
    CONSTRAINT fk_broadcasts_category FOREIGN KEY (category_id) REFERENCES categories (id),
    CONSTRAINT ck_broadcasts_type CHECK (broadcast_type IN ('live', 'clip', 'replay')),
    CONSTRAINT ck_broadcasts_duration CHECK (duration_sec IS NULL OR duration_sec > 0),
    CONSTRAINT ck_broadcasts_ended CHECK (ended_at IS NULL OR started_at IS NULL OR ended_at >= started_at),
    KEY ix_broadcasts_type_cat (broadcast_type, category_id, view_count DESC),
    KEY ix_broadcasts_featured (broadcast_type, is_featured),
    KEY ix_broadcasts_channel (channel_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE broadcast_tags (
    id             BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    broadcast_id   BIGINT UNSIGNED   NOT NULL,
    tag_name       VARCHAR(40)       NOT NULL,
    display_order  SMALLINT UNSIGNED NOT NULL DEFAULT 0,
    created_at     DATETIME(6)       NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at     DATETIME(6)       NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT fk_broadcast_tags_broadcast FOREIGN KEY (broadcast_id) REFERENCES broadcasts (id),
    UNIQUE KEY uq_broadcast_tags_unique (broadcast_id, tag_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE products (
    id                BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    product_key       VARCHAR(50)      NOT NULL,
    channel_id        BIGINT UNSIGNED  NOT NULL,
    name              VARCHAR(200)     NOT NULL,
    image_url         VARCHAR(2048)    DEFAULT NULL,
    list_price        INT UNSIGNED     NOT NULL,
    discount_rate     TINYINT UNSIGNED NOT NULL DEFAULT 0,
    stock_qty         INT UNSIGNED     NOT NULL DEFAULT 0,
    is_free_shipping  BOOLEAN          NOT NULL DEFAULT TRUE,
    created_at        DATETIME(6)      NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at        DATETIME(6)      NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    UNIQUE KEY uq_products_key (product_key),
    CONSTRAINT fk_products_channel FOREIGN KEY (channel_id) REFERENCES channels (id),
    CONSTRAINT ck_products_discount CHECK (discount_rate BETWEEN 0 AND 100),
    KEY ix_products_channel (channel_id),
    KEY ix_products_name (name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE broadcast_products (
    id             BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    broadcast_id   BIGINT UNSIGNED   NOT NULL,
    product_id     BIGINT UNSIGNED   NOT NULL,
    display_order  SMALLINT UNSIGNED NOT NULL DEFAULT 0,
    created_at     DATETIME(6)       NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at     DATETIME(6)       NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT fk_broadcast_products_broadcast FOREIGN KEY (broadcast_id) REFERENCES broadcasts (id),
    CONSTRAINT fk_broadcast_products_product FOREIGN KEY (product_id) REFERENCES products (id),
    UNIQUE KEY uq_broadcast_products_pair (broadcast_id, product_id),
    UNIQUE KEY uq_broadcast_products_order (broadcast_id, display_order)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE broadcast_likes (
    id            BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    broadcast_id  BIGINT UNSIGNED NOT NULL,
    user_id       BIGINT UNSIGNED NOT NULL,
    tap_count     INT UNSIGNED    NOT NULL DEFAULT 1,
    created_at    DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at    DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT fk_broadcast_likes_broadcast FOREIGN KEY (broadcast_id) REFERENCES broadcasts (id),
    CONSTRAINT fk_broadcast_likes_user FOREIGN KEY (user_id) REFERENCES users (id),
    CONSTRAINT ck_broadcast_likes_taps CHECK (tap_count >= 1),
    UNIQUE KEY uq_broadcast_likes_pair (broadcast_id, user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE chat_messages (
    id            BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    broadcast_id  BIGINT UNSIGNED NOT NULL,
    user_id       BIGINT UNSIGNED NOT NULL,
    body          VARCHAR(60)     NOT NULL,
    sent_at       DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    created_at    DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at    DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT fk_chat_messages_broadcast FOREIGN KEY (broadcast_id) REFERENCES broadcasts (id),
    CONSTRAINT fk_chat_messages_user FOREIGN KEY (user_id) REFERENCES users (id),
    CONSTRAINT ck_chat_messages_body CHECK (CHAR_LENGTH(TRIM(body)) > 0),
    KEY ix_chat_messages_room_time (broadcast_id, sent_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE carts (
    id          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    user_id     BIGINT UNSIGNED NOT NULL,
    created_at  DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at  DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT fk_carts_user FOREIGN KEY (user_id) REFERENCES users (id),
    UNIQUE KEY uq_carts_user (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE cart_items (
    id                   BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    cart_id              BIGINT UNSIGNED NOT NULL,
    product_id           BIGINT UNSIGNED NOT NULL,
    source_broadcast_id  BIGINT UNSIGNED DEFAULT NULL,
    quantity             INT UNSIGNED    NOT NULL DEFAULT 1,
    created_at           DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at           DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT fk_cart_items_cart FOREIGN KEY (cart_id) REFERENCES carts (id),
    CONSTRAINT fk_cart_items_product FOREIGN KEY (product_id) REFERENCES products (id),
    CONSTRAINT fk_cart_items_broadcast FOREIGN KEY (source_broadcast_id) REFERENCES broadcasts (id),
    CONSTRAINT ck_cart_items_qty CHECK (quantity BETWEEN 1 AND 99),
    UNIQUE KEY uq_cart_items_cart_product (cart_id, product_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE orders (
    id            BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    order_number  VARCHAR(64)     NOT NULL,
    user_id       BIGINT UNSIGNED NOT NULL,
    status        VARCHAR(20)     NOT NULL DEFAULT 'pending',
    shipping_fee  INT UNSIGNED    NOT NULL DEFAULT 0,
    total_amount  INT UNSIGNED    NOT NULL,
    paid_at       DATETIME(6)     DEFAULT NULL,
    created_at    DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at    DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    UNIQUE KEY uq_orders_number (order_number),
    CONSTRAINT fk_orders_user FOREIGN KEY (user_id) REFERENCES users (id),
    CONSTRAINT ck_orders_status CHECK (status IN ('pending', 'paid', 'cancelled', 'refunded')),
    KEY ix_orders_user_created (user_id, created_at DESC),
    KEY ix_orders_status_paid (status, paid_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE order_items (
    id                      BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    order_id                BIGINT UNSIGNED  NOT NULL,
    product_id              BIGINT UNSIGNED  NOT NULL,
    source_broadcast_id     BIGINT UNSIGNED  DEFAULT NULL,
    product_name_snapshot   VARCHAR(200)     NOT NULL,
    list_price_snapshot     INT UNSIGNED     NOT NULL,
    discount_rate_snapshot  TINYINT UNSIGNED NOT NULL DEFAULT 0,
    quantity                INT UNSIGNED     NOT NULL,
    created_at              DATETIME(6)      NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at              DATETIME(6)      NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT fk_order_items_order FOREIGN KEY (order_id) REFERENCES orders (id),
    CONSTRAINT fk_order_items_product FOREIGN KEY (product_id) REFERENCES products (id),
    CONSTRAINT fk_order_items_broadcast FOREIGN KEY (source_broadcast_id) REFERENCES broadcasts (id),
    CONSTRAINT ck_order_items_discount CHECK (discount_rate_snapshot BETWEEN 0 AND 100),
    CONSTRAINT ck_order_items_qty CHECK (quantity BETWEEN 1 AND 99),
    KEY ix_order_items_order (order_id),
    KEY ix_order_items_product (product_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE popular_keywords (
    id             BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    keyword        VARCHAR(80)       NOT NULL,
    display_order  SMALLINT UNSIGNED NOT NULL DEFAULT 0,
    is_active      BOOLEAN           NOT NULL DEFAULT TRUE,
    created_at     DATETIME(6)       NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at     DATETIME(6)       NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    UNIQUE KEY uq_popular_keywords_word (keyword),
    KEY ix_popular_keywords_active (is_active, display_order)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE studio_sessions (
    id                       BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    broadcast_id             BIGINT UNSIGNED NOT NULL,
    operator_user_id         BIGINT UNSIGNED DEFAULT NULL,
    stream_status            VARCHAR(20)     NOT NULL DEFAULT 'idle',
    is_muted                 BOOLEAN         NOT NULL DEFAULT FALSE,
    peak_viewer_connections  INT UNSIGNED    NOT NULL DEFAULT 0,
    started_at               DATETIME(6)     DEFAULT NULL,
    ended_at                 DATETIME(6)     DEFAULT NULL,
    created_at               DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at               DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT fk_studio_sessions_broadcast FOREIGN KEY (broadcast_id) REFERENCES broadcasts (id),
    CONSTRAINT fk_studio_sessions_operator FOREIGN KEY (operator_user_id) REFERENCES users (id),
    CONSTRAINT ck_studio_sessions_status CHECK (stream_status IN ('idle', 'publishing', 'ended')),
    KEY ix_studio_sessions_broadcast (broadcast_id, started_at DESC)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
