"""방송, 시청 분석, 구매 및 냉장고 추천 스키마를 추가합니다."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql
from sqlalchemy.schema import SchemaItem

revision = "20261219_enshora_schema"
down_revision = ("20261218_live_products", "20261219_users_baseline")
branch_labels = None
depends_on = None


def create_table(name: str, *elements: SchemaItem) -> None:
    op.create_table(
        name,
        sa.Column("id", mysql.BIGINT(unsigned=True), primary_key=True),
        *elements,
        sa.Column(
            "created_at",
            mysql.DATETIME(fsp=6),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP(6)"),
        ),
        sa.Column(
            "updated_at",
            mysql.DATETIME(fsp=6),
            nullable=False,
            server_default=sa.text(
                "CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)"
            ),
        ),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
        mariadb_engine="InnoDB",
        mariadb_charset="utf8mb4",
        mariadb_collate="utf8mb4_unicode_ci",
    )


def upgrade() -> None:
    create_table(
        "live_broadcasts",
        sa.Column("broadcast_key", sa.String(50), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("scheduled_at", mysql.DATETIME(fsp=6)),
        sa.Column("started_at", mysql.DATETIME(fsp=6)),
        sa.Column("ended_at", mysql.DATETIME(fsp=6)),
        sa.UniqueConstraint("broadcast_key", name="uq_live_broadcasts_key"),
    )
    op.add_column(
        "live_products", sa.Column("broadcast_id", mysql.BIGINT(unsigned=True))
    )
    op.add_column("live_products", sa.Column("description", sa.Text()))
    op.add_column("live_products", sa.Column("image_url", sa.String(2048)))

    # 기존 상품의 방송 키를 보존하고, 방송 정보가 없는 경우 키를 임시 제목으로 사용합니다.
    op.execute(
        "INSERT INTO live_broadcasts (broadcast_key, title) "
        "SELECT MIN(broadcast_key), MIN(broadcast_key) FROM live_products "
        "GROUP BY broadcast_key COLLATE utf8mb4_unicode_ci"
    )
    op.execute(
        "UPDATE live_products AS p JOIN live_broadcasts AS b "
        "ON p.broadcast_key COLLATE utf8mb4_unicode_ci = b.broadcast_key "
        "SET p.broadcast_id = b.id"
    )
    op.alter_column(
        "live_products",
        "broadcast_id",
        existing_type=mysql.BIGINT(unsigned=True),
        nullable=False,
    )
    # 기존 키의 정렬 규칙을 유지하며, 신규 FK는 방송 ID에 적용합니다.
    op.create_foreign_key(
        "fk_live_products_broadcast",
        "live_products",
        "live_broadcasts",
        ["broadcast_id"],
        ["id"],
    )
    op.create_unique_constraint(
        "uq_live_products_broadcast_product",
        "live_products",
        ["broadcast_id", "product_key"],
    )

    create_table(
        "live_videos",
        sa.Column("broadcast_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["broadcast_id"], ["live_broadcasts.id"], name="fk_live_videos_broadcast_id"
        ),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("playback_type", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("playback_ref", sa.String(2048), nullable=True),
        sa.Column("thumbnail_url", sa.String(2048), nullable=True),
        sa.Column("published_at", mysql.DATETIME(fsp=6), nullable=True),
        sa.Column("duration_ms", mysql.INTEGER(unsigned=True), nullable=True),
        sa.CheckConstraint(
            "playback_type IN ('live', 'recorded', 'replay')",
            name="ck_live_videos_type",
        ),
    )
    op.create_index("ix_live_videos_1", "live_videos", ["status", "published_at"])

    create_table(
        "live_highlights",
        sa.Column("video_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["video_id"], ["live_videos.id"], name="fk_live_highlights_video_id"
        ),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("start_offset_ms", mysql.INTEGER(unsigned=True), nullable=False),
        sa.Column("end_offset_ms", mysql.INTEGER(unsigned=True), nullable=False),
        sa.Column("reason", sa.String(24), nullable=False),
        sa.CheckConstraint(
            "end_offset_ms > start_offset_ms", name="ck_live_highlights_range"
        ),
        sa.CheckConstraint(
            "reason IN ('viewer_peak', 'product_detail')",
            name="ck_live_highlights_reason",
        ),
    )

    create_table(
        "live_broadcast_likes",
        sa.Column("broadcast_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["broadcast_id"],
            ["live_broadcasts.id"],
            name="fk_live_broadcast_likes_broadcast_id",
        ),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_live_broadcast_likes_user_id"
        ),
        sa.UniqueConstraint(
            "broadcast_id", "user_id", name="uq_live_broadcast_likes_1"
        ),
    )

    create_table(
        "chat_messages",
        sa.Column("video_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["video_id"], ["live_videos.id"], name="fk_chat_messages_video_id"
        ),
        sa.Column("author_alias", sa.String(80), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("sent_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("playback_offset_ms", mysql.INTEGER(unsigned=True), nullable=True),
        sa.Column("sentiment_label", sa.String(16), nullable=True),
        sa.Column("analyzed_at", mysql.DATETIME(fsp=6), nullable=True),
        sa.CheckConstraint(
            "sentiment_label IN ('positive', 'neutral', 'negative')",
            name="ck_chat_messages_sentiment",
        ),
    )
    op.create_index("ix_chat_messages_1", "chat_messages", ["video_id", "sent_at"])

    create_table(
        "live_view_sessions",
        sa.Column("video_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["video_id"], ["live_videos.id"], name="fk_live_view_sessions_video_id"
        ),
        sa.Column("viewer_key", sa.String(64), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=True),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_live_view_sessions_user_id"
        ),
        sa.Column("entry_source", sa.String(100), nullable=True),
        sa.Column("joined_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("last_seen_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("left_at", mysql.DATETIME(fsp=6), nullable=True),
    )
    op.create_index(
        "ix_live_view_sessions_1", "live_view_sessions", ["video_id", "joined_at"]
    )
    op.create_index(
        "ix_live_view_sessions_2",
        "live_view_sessions",
        ["video_id", "left_at", "last_seen_at"],
    )

    create_table(
        "live_view_events",
        sa.Column("view_session_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["view_session_id"],
            ["live_view_sessions.id"],
            name="fk_live_view_events_view_session_id",
        ),
        sa.Column("live_product_id", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(
            ["live_product_id"],
            ["live_products.id"],
            name="fk_live_view_events_live_product_id",
        ),
        sa.Column("event_type", sa.String(32), nullable=False),
        sa.Column("occurred_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("playback_offset_ms", mysql.INTEGER(unsigned=True), nullable=True),
        sa.Column("watch_delta_ms", mysql.INTEGER(unsigned=True), nullable=True),
        sa.Column("client_event_key", sa.String(64), nullable=False),
        sa.UniqueConstraint(
            "view_session_id", "client_event_key", name="uq_live_view_events_1"
        ),
        sa.CheckConstraint(
            "event_type IN ('product_detail_open', 'checkout_click', 'playback_progress')",
            name="ck_live_view_events_type",
        ),
        sa.CheckConstraint(
            "event_type = 'playback_progress' OR live_product_id IS NOT NULL",
            name="ck_live_view_events_product",
        ),
        sa.CheckConstraint(
            "event_type <> 'playback_progress' OR (playback_offset_ms IS NOT NULL AND watch_delta_ms IS NOT NULL)",
            name="ck_live_view_events_progress",
        ),
    )
    op.create_index(
        "ix_live_view_events_1",
        "live_view_events",
        ["view_session_id", "event_type", "playback_offset_ms"],
    )
    op.create_index(
        "ix_live_view_events_2",
        "live_view_events",
        ["event_type", "occurred_at", "view_session_id"],
    )

    create_table(
        "orders",
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_orders_user_id"),
        sa.Column("checkout_event_id", mysql.BIGINT(unsigned=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["checkout_event_id"],
            ["live_view_events.id"],
            name="fk_orders_checkout_event_id",
        ),
        sa.Column("order_number", sa.String(64), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("currency", sa.CHAR(3), nullable=False),
        sa.Column("paid_at", mysql.DATETIME(fsp=6), nullable=True),
        sa.Column("payment_provider", sa.String(32), nullable=True),
        sa.Column("provider_payment_ref", sa.String(128), nullable=True),
        sa.UniqueConstraint("order_number", name="uq_orders_1"),
        sa.UniqueConstraint(
            "payment_provider", "provider_payment_ref", name="uq_orders_2"
        ),
    )
    op.create_index("ix_orders_1", "orders", ["status", "paid_at"])

    create_table(
        "order_items",
        sa.Column("order_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["order_id"], ["orders.id"], name="fk_order_items_order_id"
        ),
        sa.Column("live_product_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["live_product_id"],
            ["live_products.id"],
            name="fk_order_items_live_product_id",
        ),
        sa.Column("product_name", sa.String(200), nullable=False),
        sa.Column("quantity", mysql.INTEGER(unsigned=True), nullable=False),
        sa.Column("unit_price", sa.Numeric(12, 2), nullable=False),
        sa.CheckConstraint("quantity > 0", name="ck_order_items_quantity"),
        sa.CheckConstraint("unit_price >= 0", name="ck_order_items_price"),
    )
    op.create_index("ix_order_items_1", "order_items", ["live_product_id", "order_id"])

    create_table(
        "refrigerator_photos",
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_refrigerator_photos_user_id"
        ),
        sa.Column("storage_key", sa.String(512), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("recognized_at", mysql.DATETIME(fsp=6), nullable=True),
        sa.UniqueConstraint("storage_key", name="uq_refrigerator_photos_1"),
    )

    create_table(
        "ingredients",
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("normalized_name", sa.String(120), nullable=False),
        sa.UniqueConstraint("normalized_name", name="uq_ingredients_1"),
    )

    create_table(
        "refrigerator_items",
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_refrigerator_items_user_id"
        ),
        sa.Column("ingredient_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["ingredient_id"],
            ["ingredients.id"],
            name="fk_refrigerator_items_ingredient_id",
        ),
        sa.Column("source_photo_id", mysql.BIGINT(unsigned=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["source_photo_id"],
            ["refrigerator_photos.id"],
            name="fk_refrigerator_items_source_photo_id",
        ),
        sa.Column("quantity", sa.Numeric(10, 3), nullable=True),
        sa.Column("unit", sa.String(20), nullable=True),
        sa.Column("expires_on", sa.Date(), nullable=True),
    )
    op.create_index(
        "ix_refrigerator_items_1", "refrigerator_items", ["user_id", "ingredient_id"]
    )

    create_table(
        "recipes",
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("instructions", sa.Text(), nullable=False),
        sa.Column("source_type", sa.String(20), nullable=False),
        sa.Column("owner_user_id", sa.BigInteger(), nullable=True),
        sa.ForeignKeyConstraint(
            ["owner_user_id"], ["users.id"], name="fk_recipes_owner_user_id"
        ),
    )

    create_table(
        "recipe_ingredients",
        sa.Column("recipe_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["recipe_id"], ["recipes.id"], name="fk_recipe_ingredients_recipe_id"
        ),
        sa.Column("ingredient_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["ingredient_id"],
            ["ingredients.id"],
            name="fk_recipe_ingredients_ingredient_id",
        ),
        sa.Column("quantity", sa.Numeric(10, 3), nullable=True),
        sa.Column("unit", sa.String(20), nullable=True),
        sa.Column("is_required", sa.Boolean(), nullable=False),
        sa.UniqueConstraint(
            "recipe_id", "ingredient_id", name="uq_recipe_ingredients_1"
        ),
    )

    create_table(
        "recipe_live_products",
        sa.Column("recipe_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["recipe_id"], ["recipes.id"], name="fk_recipe_live_products_recipe_id"
        ),
        sa.Column("live_product_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["live_product_id"],
            ["live_products.id"],
            name="fk_recipe_live_products_live_product_id",
        ),
        sa.UniqueConstraint(
            "recipe_id", "live_product_id", name="uq_recipe_live_products_1"
        ),
    )


def downgrade() -> None:
    op.drop_table("recipe_live_products")
    op.drop_table("recipe_ingredients")
    op.drop_table("recipes")
    op.drop_table("refrigerator_items")
    op.drop_table("ingredients")
    op.drop_table("refrigerator_photos")
    op.drop_table("order_items")
    op.drop_table("orders")
    op.drop_table("live_view_events")
    op.drop_table("live_view_sessions")
    op.drop_table("chat_messages")
    op.drop_table("live_broadcast_likes")
    op.drop_table("live_highlights")
    op.drop_table("live_videos")
    op.drop_constraint(
        "uq_live_products_broadcast_product", "live_products", type_="unique"
    )
    op.drop_constraint(
        "fk_live_products_broadcast", "live_products", type_="foreignkey"
    )
    op.drop_column("live_products", "image_url")
    op.drop_column("live_products", "description")
    op.drop_column("live_products", "broadcast_id")
    op.drop_table("live_broadcasts")
