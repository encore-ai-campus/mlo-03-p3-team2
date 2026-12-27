"""Enshora 상품 상세 팬아웃 부하테스트.

서버 DB에 첨부 SELECT가 사용하는 스키마와 데이터가 있어야 합니다.
101, 102는 테스트 DB의 products.id로 바꿉니다.

python -m locust -f tests/load/product_detail_fanout.py --headless -H https://enshora.kro.kr `
    -u 10 -r 2 -t 30s --product-ids 101 102 --csv product-detail-fanout
"""

from argparse import ArgumentTypeError
from itertools import cycle
from typing import TYPE_CHECKING, Annotated

if TYPE_CHECKING:
    from app.db.connection import Database
    from fastapi import FastAPI

FANOUT_PATH = "/api/load-tests/product-details/{product_id}/fanout"
MAX_PRODUCT_ID = 2**64 - 1
FETCH_BATCH_SIZE = 1000

FANOUT_SQL = """
-- 상품의 전체 편성과 상세 배열을 펼친 행을 비교용으로 반환합니다.
WITH target_product AS (
    SELECT id, channel_id, category_id, product_key, name, list_price, description, image_url
    FROM products
    WHERE id = :product_id
),
product_broadcasts AS (
    SELECT bp.id AS placement_id, bp.product_id, bp.display_order,
           b.id AS broadcast_id, b.broadcast_key, b.title, b.channel_id
    FROM target_product AS p
    JOIN broadcast_products AS bp ON bp.product_id = p.id
    JOIN live_broadcasts AS b ON b.id = bp.broadcast_id
),
target_channels AS (
    SELECT channel_id FROM target_product
    UNION
    SELECT channel_id FROM product_broadcasts WHERE channel_id IS NOT NULL
),
channel_follow_counts AS (
    SELECT f.channel_id, COUNT(*) AS follower_count
    FROM target_channels AS c
    JOIN channel_follows AS f ON f.channel_id = c.channel_id
    JOIN users AS u ON u.id = f.user_id AND u.is_active = 1
    GROUP BY f.channel_id
),
broadcast_like_counts AS (
    SELECT l.broadcast_id, COUNT(*) AS like_count
    FROM product_broadcasts AS b
    JOIN live_broadcast_likes AS l ON l.broadcast_id = b.broadcast_id
    JOIN users AS u ON u.id = l.user_id AND u.is_active = 1
    GROUP BY l.broadcast_id
),
product_like_counts AS (
    SELECT l.product_id, COUNT(*) AS like_count
    FROM target_product AS p
    JOIN product_likes AS l ON l.product_id = p.id
    JOIN users AS u ON u.id = l.user_id AND u.is_active = 1
    GROUP BY l.product_id
),
matched_recipes AS (
    SELECT pi.product_id, ri.recipe_id, COUNT(*) AS matched_ingredient_count
    FROM target_product AS p
    JOIN product_ingredients AS pi ON pi.product_id = p.id
    JOIN recipe_ingredients AS ri ON ri.ingredient_id = pi.ingredient_id
    GROUP BY pi.product_id, ri.recipe_id
)
SELECT
    p.id AS product_id,
    p.product_key,
    p.name AS product_name,
    p.list_price,
    p.description,
    p.image_url,
    category.id AS category_id,
    category.category_key,
    category.name AS category_name,
    seller.id AS seller_channel_id,
    seller.channel_key AS seller_channel_key,
    seller.name AS seller_channel_name,
    seller.avatar_url AS seller_channel_avatar_url,
    COALESCE(seller_follows.follower_count, 0) AS seller_follower_count,
    COALESCE(product_likes.like_count, 0) AS product_like_count,
    b.placement_id,
    b.display_order AS broadcast_display_order,
    b.broadcast_id,
    b.broadcast_key,
    b.title AS broadcast_title,
    broadcaster.id AS broadcast_channel_id,
    broadcaster.channel_key AS broadcast_channel_key,
    broadcaster.name AS broadcast_channel_name,
    broadcaster.avatar_url AS broadcast_channel_avatar_url,
    COALESCE(broadcaster_follows.follower_count, 0) AS broadcast_follower_count,
    COALESCE(broadcast_likes.like_count, 0) AS broadcast_like_count,
    lp.id AS legacy_live_product_id,
    v.id AS video_id,
    v.title AS video_title,
    v.playback_type AS video_playback_type,
    v.status AS video_status,
    v.thumbnail_url AS video_thumbnail_url,
    v.published_at AS video_published_at,
    v.duration_ms AS video_duration_ms,
    tag.id AS tag_id,
    tag.name AS tag_name,
    opt.id AS option_id,
    opt.option_code,
    opt.name AS option_name,
    opt.additional_price,
    opt.stock_quantity,
    opt.display_order AS option_display_order,
    img.id AS detail_image_id,
    img.image_url AS detail_image_url,
    img.alt_text AS detail_image_alt_text,
    img.display_order AS detail_image_display_order,
    notice.id AS notice_id,
    notice.notice_type,
    notice.title AS notice_title,
    notice.body AS notice_body,
    notice.display_order AS notice_display_order,
    offered.id AS product_ingredient_id,
    offered.name AS product_ingredient_name,
    recipe.id AS recipe_id,
    recipe.title AS recipe_title,
    recipe.description AS recipe_description,
    recipe.cooking_time_min AS recipe_cooking_time_min,
    recipe.difficulty AS recipe_difficulty,
    recipe.thumbnail_url AS recipe_thumbnail_url,
    matched.matched_ingredient_count,
    needed.id AS recipe_ingredient_id,
    needed.name AS recipe_ingredient_name,
    ri_all.quantity_text AS recipe_ingredient_quantity_text,
    ri_all.is_essential AS recipe_ingredient_is_essential
FROM target_product AS p
JOIN channels AS seller ON seller.id = p.channel_id
LEFT JOIN categories AS category ON category.id = p.category_id
LEFT JOIN channel_follow_counts AS seller_follows ON seller_follows.channel_id = seller.id
LEFT JOIN product_like_counts AS product_likes ON product_likes.product_id = p.id
LEFT JOIN product_broadcasts AS b ON b.product_id = p.id
LEFT JOIN channels AS broadcaster ON broadcaster.id = b.channel_id
LEFT JOIN channel_follow_counts AS broadcaster_follows
    ON broadcaster_follows.channel_id = broadcaster.id
LEFT JOIN broadcast_like_counts AS broadcast_likes ON broadcast_likes.broadcast_id = b.broadcast_id
LEFT JOIN live_products AS lp ON lp.broadcast_id = b.broadcast_id AND lp.product_id = p.id
LEFT JOIN live_videos AS v ON v.broadcast_id = b.broadcast_id
LEFT JOIN broadcast_tags AS bt ON bt.broadcast_id = b.broadcast_id
LEFT JOIN tags AS tag ON tag.id = bt.tag_id
LEFT JOIN product_options AS opt ON opt.product_id = p.id
LEFT JOIN product_images AS img ON img.product_id = p.id
LEFT JOIN product_notices AS notice ON notice.product_id = p.id
LEFT JOIN product_ingredients AS pi ON pi.product_id = p.id
LEFT JOIN ingredients AS offered ON offered.id = pi.ingredient_id
LEFT JOIN matched_recipes AS matched ON matched.product_id = p.id
LEFT JOIN recipes AS recipe ON recipe.id = matched.recipe_id
LEFT JOIN recipe_ingredients AS ri_all ON ri_all.recipe_id = recipe.id
LEFT JOIN ingredients AS needed ON needed.id = ri_all.ingredient_id
ORDER BY b.broadcast_id, v.id, tag.id, opt.display_order, opt.id,
         img.display_order, notice.display_order, offered.id,
         matched.matched_ingredient_count DESC, recipe.id, needed.id;
"""


def parse_product_id(value: str) -> int:
    try:
        product_id = int(value)
    except ValueError as exc:
        raise ArgumentTypeError("상품 ID는 정수여야 합니다.") from exc
    if not 1 <= product_id <= MAX_PRODUCT_ID:
        raise ArgumentTypeError("상품 ID는 양의 BIGINT UNSIGNED 범위여야 합니다.")
    return product_id


def register_fanout_api(app: "FastAPI", database: "Database") -> None:
    from app.core.errors import AppError
    from fastapi import Path, Response
    from pydantic import BaseModel
    from sqlalchemy import text

    query = text(FANOUT_SQL)

    class FanoutResponse(BaseModel):
        product_id: int
        row_count: int

    @app.get(FANOUT_PATH, response_model=FanoutResponse, include_in_schema=False)
    def read_fanout(
        response: Response,
        product_id: Annotated[int, Path(ge=1, le=MAX_PRODUCT_ID)],
    ) -> FanoutResponse:
        with (
            database.connect() as connection,
            connection.execution_options(yield_per=FETCH_BATCH_SIZE).execute(
                query, {"product_id": product_id}
            ) as result,
        ):
            row_count = sum(len(batch) for batch in result.partitions(FETCH_BATCH_SIZE))
        if row_count == 0:
            raise AppError(404, "PRODUCT_NOT_FOUND", "상품 상세 조회 결과가 없습니다.")
        response.headers["Cache-Control"] = "no-store"
        return FanoutResponse(product_id=product_id, row_count=row_count)


if __name__ == "product_detail_fanout":
    from configargparse import ArgumentParser as LocustArgumentParser
    from locust import HttpUser, constant, events, task

    @events.init_command_line_parser.add_listener
    def add_product_ids_option(parser: LocustArgumentParser) -> None:
        parser.add_argument(
            "--product-ids",
            type=parse_product_id,
            nargs="+",
            default=[1],
            help="조회할 products.id 목록 (공백 구분)",
        )

    class ProductDetailFanoutUser(HttpUser):
        wait_time = constant(0)

        def on_start(self) -> None:
            product_ids = getattr(self.environment.parsed_options, "product_ids", [1])
            self.product_ids = cycle(product_ids)

        @task
        def read_product_detail(self) -> None:
            product_id = next(self.product_ids)
            with self.client.get(
                FANOUT_PATH.format(product_id=product_id),
                name=FANOUT_PATH,
                timeout=15,
                allow_redirects=False,
                catch_response=True,
            ) as response:
                if response.status_code != 200:
                    if response.status_code:
                        response.failure(f"상품 상세 응답 상태 코드: {response.status_code}")
                    return

                try:
                    payload = response.json()
                except ValueError:
                    response.failure("상품 상세 응답을 JSON으로 읽을 수 없습니다.")
                    return

                if (
                    not isinstance(payload, dict)
                    or type(payload.get("product_id")) is not int
                    or payload["product_id"] != product_id
                    or type(payload.get("row_count")) is not int
                    or payload["row_count"] < 1
                ):
                    response.failure("요청한 상품 ID 또는 조회 행 수가 올바르지 않습니다.")
