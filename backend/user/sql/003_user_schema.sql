-- enshora_user를 선택한 연결에서 실행합니다.

CREATE TABLE users (
    id             BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    login_id       VARCHAR(50)     NOT NULL,
    email          VARCHAR(254)    NOT NULL,
    password_hash  VARCHAR(255)    NOT NULL,
    is_active      BOOLEAN         NOT NULL DEFAULT TRUE,
    created_at     DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at     DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    UNIQUE KEY uq_users_login_id (login_id),
    UNIQUE KEY uq_users_email (email)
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

CREATE TABLE products (
    id                BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    category_id       BIGINT UNSIGNED  DEFAULT NULL,
    product_key       VARCHAR(50)      NOT NULL,
    name              VARCHAR(200)     NOT NULL,
    image_url         VARCHAR(2048)    DEFAULT NULL,
    list_price        INT UNSIGNED     NOT NULL,
    discount_rate     TINYINT UNSIGNED NOT NULL DEFAULT 0,
    stock_qty         INT UNSIGNED     NOT NULL DEFAULT 0,
    is_free_shipping  BOOLEAN          NOT NULL DEFAULT TRUE,
    created_at        DATETIME(6)      NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at        DATETIME(6)      NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    UNIQUE KEY uq_products_key (product_key),
    CONSTRAINT fk_products_category FOREIGN KEY (category_id) REFERENCES categories (id),
    CONSTRAINT ck_products_discount CHECK (discount_rate BETWEEN 0 AND 100),
    KEY ix_products_name (name),
    KEY ix_products_category_id (category_id, id)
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
    cancelled_at  DATETIME(6)     DEFAULT NULL,
    refunded_at   DATETIME(6)     DEFAULT NULL,
    payment_kind  VARCHAR(20)     DEFAULT NULL,
    payment_request_id CHAR(36)   DEFAULT NULL,
    is_stock_deducted BOOLEAN      NOT NULL DEFAULT 0,
    created_at    DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at    DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    UNIQUE KEY uq_orders_number (order_number),
    UNIQUE KEY uq_orders_payment_request (user_id, payment_request_id),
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
    CONSTRAINT ck_order_items_discount CHECK (discount_rate_snapshot BETWEEN 0 AND 100),
    CONSTRAINT ck_order_items_qty CHECK (quantity BETWEEN 1 AND 99),
    KEY ix_order_items_order (order_id),
    KEY ix_order_items_product (product_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE product_views (
    id           BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    view_id      CHAR(36)        NOT NULL,
    product_id   BIGINT UNSIGNED NOT NULL,
    broadcast_id BIGINT UNSIGNED NOT NULL,
    created_at   DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at   DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    UNIQUE KEY uq_product_views_view (view_id),
    KEY ix_product_views_broadcast_created (broadcast_id, created_at)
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

CREATE TABLE broadcast_catalog (
    id                BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    route_key         VARCHAR(50) DEFAULT NULL,
    title             VARCHAR(200) DEFAULT NULL,
    is_deleted        BOOLEAN NOT NULL DEFAULT FALSE,
    source_partition  INT DEFAULT NULL,
    source_offset     BIGINT NOT NULL,
    created_at        DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at        DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE broadcast_product_catalog (
    id                BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    broadcast_id      BIGINT UNSIGNED DEFAULT NULL,
    product_id        BIGINT UNSIGNED DEFAULT NULL,
    is_deleted        BOOLEAN NOT NULL DEFAULT FALSE,
    source_partition  INT DEFAULT NULL,
    source_offset     BIGINT NOT NULL,
    created_at        DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at        DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    KEY ix_broadcast_product_catalog_product (product_id, id),
    KEY ix_broadcast_product_catalog_broadcast (broadcast_id, id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
