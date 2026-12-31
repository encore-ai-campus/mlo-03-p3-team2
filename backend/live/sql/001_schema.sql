-- enshora_live 전용. 타 서비스의 회원·상품·카테고리는 숫자 ID만 참조한다.

CREATE TABLE broadcasts (
    id                     BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    route_key              VARCHAR(50)     NOT NULL,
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
    is_recording_enabled   BOOLEAN         NOT NULL DEFAULT TRUE,
    created_at             DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at             DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    UNIQUE KEY uq_broadcasts_route_key (route_key),
    CONSTRAINT ck_broadcasts_type CHECK (broadcast_type IN ('live', 'clip', 'replay')),
    CONSTRAINT ck_broadcasts_duration CHECK (duration_sec IS NULL OR duration_sec > 0),
    CONSTRAINT ck_broadcasts_ended CHECK (ended_at IS NULL OR started_at IS NULL OR ended_at >= started_at),
    KEY ix_broadcasts_type_cat (broadcast_type, category_id, view_count DESC),
    KEY ix_broadcasts_featured (broadcast_type, is_featured)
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

CREATE TABLE broadcast_products (
    id             BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    broadcast_id   BIGINT UNSIGNED   NOT NULL,
    product_id     BIGINT UNSIGNED   NOT NULL,
    display_order  SMALLINT UNSIGNED NOT NULL DEFAULT 0,
    created_at     DATETIME(6)       NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at     DATETIME(6)       NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT fk_broadcast_products_broadcast FOREIGN KEY (broadcast_id) REFERENCES broadcasts (id),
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
    CONSTRAINT ck_broadcast_likes_taps CHECK (tap_count >= 1),
    UNIQUE KEY uq_broadcast_likes_pair (broadcast_id, user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 시청 1건. browser_id는 5분 안 재접속을 거를 때만 쓰고 Kafka로 보내지 않는다.
CREATE TABLE broadcast_watches (
    id            BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    broadcast_id  BIGINT UNSIGNED NOT NULL,
    browser_id    CHAR(36)        NOT NULL,
    watched_at    DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    created_at    DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at    DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT fk_broadcast_watches_broadcast FOREIGN KEY (broadcast_id) REFERENCES broadcasts (id),
    KEY ix_broadcast_watches_recent (broadcast_id, browser_id, watched_at)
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
    CONSTRAINT ck_chat_messages_body CHECK (CHAR_LENGTH(TRIM(body)) > 0),
    KEY ix_chat_messages_room_time (broadcast_id, sent_at)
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
    CONSTRAINT ck_studio_sessions_status CHECK (stream_status IN ('idle', 'publishing', 'ended')),
    KEY ix_studio_sessions_broadcast (broadcast_id, started_at DESC)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 상품 삭제가 먼저 도착해도 위치를 기록할 수 있도록 상품 필드는 NULL을 허용한다.
CREATE TABLE product_catalog (
    id                BIGINT UNSIGNED NOT NULL PRIMARY KEY,
    product_key       VARCHAR(50),
    name              VARCHAR(200),
    image_url         VARCHAR(2048),
    list_price        INT UNSIGNED,
    discount_rate     TINYINT UNSIGNED,
    stock_qty         INT UNSIGNED,
    is_free_shipping  BOOLEAN,
    is_deleted        BOOLEAN         NOT NULL DEFAULT TRUE,
    source_partition  INT             NOT NULL,
    source_offset     BIGINT          NOT NULL DEFAULT -1,
    created_at        DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at        DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE category_catalog (
    id          BIGINT UNSIGNED NOT NULL PRIMARY KEY,
    code        VARCHAR(30)     NOT NULL,
    created_at  DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at  DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 채팅에 참여한 작성자의 표시명만 보관한다. 회원 원본과 인증 정보는 복제하지 않는다.
CREATE TABLE chat_authors (
    id          BIGINT UNSIGNED NOT NULL PRIMARY KEY,
    login_id    VARCHAR(50)     NOT NULL,
    created_at  DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at  DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
