"""쇼츠 정적 영상 메타데이터 테이블(short_videos)을 추가합니다."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision = "20261224_short_videos"
down_revision = "20261219_enshora_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "short_videos",
        sa.Column("id", mysql.BIGINT(unsigned=True), primary_key=True),
        sa.Column("short_key", sa.String(100), nullable=False),
        sa.Column("title", sa.String(200), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("category", sa.String(80), nullable=True),
        sa.Column("channel_name", sa.String(120), nullable=True),
        sa.Column("video_url", sa.String(2048), nullable=False),
        sa.Column("thumbnail_url", sa.String(2048), nullable=True),
        sa.Column("duration_sec", mysql.INTEGER(unsigned=True), nullable=True),
        sa.Column(
            "views",
            mysql.BIGINT(unsigned=True),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "likes",
            mysql.BIGINT(unsigned=True),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("tags_json", sa.Text(), nullable=True),
        sa.Column("notice", sa.String(500), nullable=True),
        sa.Column("product_name", sa.String(200), nullable=True),
        sa.Column("product_price", mysql.INTEGER(unsigned=True), nullable=True),
        sa.Column("product_stock", mysql.INTEGER(unsigned=True), nullable=True),
        sa.Column("product_emoji", sa.String(16), nullable=True),
        sa.Column(
            "status",
            sa.String(20),
            nullable=False,
            server_default=sa.text("'published'"),
        ),
        sa.Column("published_at", mysql.DATETIME(fsp=6), nullable=True),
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
        sa.UniqueConstraint("short_key", name="uq_short_videos_key"),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
        mariadb_engine="InnoDB",
        mariadb_charset="utf8mb4",
        mariadb_collate="utf8mb4_unicode_ci",
    )
    op.create_index("ix_short_videos_1", "short_videos", ["status", "published_at"])
    op.create_index("ix_short_videos_2", "short_videos", ["category", "status"])


def downgrade() -> None:
    op.drop_index("ix_short_videos_2", table_name="short_videos")
    op.drop_index("ix_short_videos_1", table_name="short_videos")
    op.drop_table("short_videos")
