"""라이브 상품 검색 테이블과 시연 상품을 추가합니다."""

import sqlalchemy as sa
from alembic import op

revision = "20261218_live_products"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    products = op.create_table(
        "live_products",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("product_key", sa.String(50), nullable=False, unique=True),
        sa.Column("broadcast_key", sa.String(50), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("price", sa.Integer(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        mysql_charset="utf8mb4",
        mariadb_charset="utf8mb4",
    )
    op.bulk_insert(
        products,
        [
            {
                "product_key": "tomatoes",
                "broadcast_key": "market",
                "name": "제철 방울토마토",
                "price": 7900,
            },
            {
                "product_key": "herbs",
                "broadcast_key": "market",
                "name": "향신 채소 모둠",
                "price": 4800,
            },
            {
                "product_key": "pastaKit",
                "broadcast_key": "pasta",
                "name": "버섯 크림 파스타 밀키트",
                "price": 12900,
            },
            {
                "product_key": "mushrooms",
                "broadcast_key": "pasta",
                "name": "갈색 양송이버섯",
                "price": 5400,
            },
            {
                "product_key": "skillet",
                "broadcast_key": "kitchen",
                "name": "손잡이 무쇠 팬",
                "price": 32900,
            },
        ],
    )


def downgrade() -> None:
    op.drop_table("live_products")
