from sqlalchemy import Connection, text

from user.db import page
from user.errors import AppError

from .schemas import ProductInput, ProductViewInput

_PRODUCT_WITH_BROADCAST = """
    SELECT   p.*
           , (SELECT   b.route_key
              FROM     broadcast_product_catalog bp
              JOIN     broadcast_catalog b
              ON       b.id          = bp.broadcast_id
              WHERE    bp.product_id = p.id
              AND      bp.is_deleted = 0
              AND      b.is_deleted  = 0
              ORDER BY bp.id
              LIMIT    1
             ) AS broadcast_key
    FROM     products p
"""

_PRODUCT_FILTER = """
    WHERE    p.name LIKE :pattern
    AND      (:category IS NULL OR p.category_id = (
                 SELECT   c.id
                 FROM     categories c
                 WHERE    c.code = :category
             ))
"""


def products(
    conn: Connection,
    after_id: int,
    limit: int,
    q: str = "",
    *,
    category: str | None = None,
    offset: int = 0,
) -> dict:
    filters = {"pattern": f"%{q.strip()}%", "category": category}
    total_count = None
    if q:
        total_count = conn.execute(
            text("SELECT COUNT(*) FROM products p" + _PRODUCT_FILTER), filters
        ).scalar_one()
        if offset >= total_count:
            return {**page([], limit), "total_count": total_count}

    sql = (
        _PRODUCT_WITH_BROADCAST
        + _PRODUCT_FILTER
        + """
        AND      p.id > :cursor
        ORDER BY p.id
        LIMIT    :size
        OFFSET   :offset
        """
    )
    items = [
        dict(row)
        for row in conn.execute(
            text(sql),
            filters | {"cursor": after_id, "size": limit + 1, "offset": offset},
        ).mappings()
    ]
    result = page(items, limit)
    if total_count is not None:
        result["total_count"] = total_count
    return result


def detail(conn: Connection, product_id: int) -> dict:
    sql = """
        SELECT   p.*
               , b.route_key AS broadcast_key
               , b.title     AS broadcast_title
               , c.code      AS category_code
               , c.name      AS category_name
        FROM     products p
        LEFT JOIN categories c
        ON       c.id          = p.category_id
        LEFT JOIN broadcast_catalog b
        ON       b.id          = (SELECT   bp.broadcast_id
                                  FROM     broadcast_product_catalog bp
                                  JOIN     broadcast_catalog active
                                  ON       active.id      = bp.broadcast_id
                                  WHERE    bp.product_id  = p.id
                                  AND      bp.is_deleted  = 0
                                  AND      active.is_deleted = 0
                                  ORDER BY bp.id
                                  LIMIT    1)
        WHERE    p.id          = :product_id
        """
    row = conn.execute(text(sql), {"product_id": product_id}).mappings().first()
    if row is None:
        raise AppError(404, "NOT_FOUND", "요청한 데이터를 찾을 수 없습니다.")
    product = dict(row)
    if product["category_id"] is not None:
        sql = (
            _PRODUCT_WITH_BROADCAST
            + """
            WHERE    p.category_id = :category_id
            AND      p.id         <> :product_id
            ORDER BY p.id
            LIMIT    8
            """
        )
        params = {
            "category_id": product["category_id"],
            "product_id": product_id,
        }
        product["related_products"] = [
            dict(row) for row in conn.execute(text(sql), params).mappings()
        ]
    return product


def record_view(conn: Connection, view: ProductViewInput) -> None:
    params = view.model_dump(mode="json")
    conn.execute(
        text("""
            INSERT INTO product_views (view_id
                                     , product_id
                                     , broadcast_id
                                      )
            SELECT   :view_id
                   , p.id
                   , b.id
            FROM     products p
            JOIN     broadcast_product_catalog bp
            ON       bp.product_id = p.id
            JOIN     broadcast_catalog b
            ON       b.id          = bp.broadcast_id
            WHERE    p.id          = :product_id
            AND      b.id          = :broadcast_id
            AND      bp.is_deleted = 0
            AND      b.is_deleted  = 0
            LIMIT    1
            ON DUPLICATE KEY UPDATE view_id = product_views.view_id
        """),
        params,
    )
    recorded = conn.execute(
        text("""
            SELECT   product_id
                   , broadcast_id
            FROM     product_views
            WHERE    view_id = :view_id
        """),
        params,
    ).first()
    if recorded is None:
        raise AppError(404, "NOT_FOUND", "방송에 연결된 상품을 찾을 수 없습니다.")
    if (recorded.product_id, recorded.broadcast_id) != (
        view.product_id,
        view.broadcast_id,
    ):
        raise AppError(409, "PRODUCT_VIEW_CONFLICT", "이미 사용한 조회 ID입니다.")


def save(
    conn: Connection, product: ProductInput, product_id: int | None = None
) -> dict:
    values = product.model_dump()
    if product.category_id is not None:
        category_id = conn.execute(
            text("SELECT id FROM categories WHERE id = :category_id FOR UPDATE"),
            {"category_id": product.category_id},
        ).scalar_one_or_none()
        if category_id is None:
            raise AppError(422, "INVALID_CATEGORY", "상품 카테고리를 확인해 주세요.")
    if product_id is None:
        product_id = conn.execute(
            text("""
                INSERT INTO products (product_key
                                    , name
                                    , image_url
                                    , list_price
                                    , discount_rate
                                    , stock_qty
                                    , is_free_shipping
                                    , category_id
                                     )
                VALUES      (:product_key
                           , :name
                           , :image_url
                           , :list_price
                           , :discount_rate
                           , :stock_qty
                           , :is_free_shipping
                           , :category_id
                            )
            """),
            values,
        ).lastrowid
    else:
        conn.execute(
            text("""
                UPDATE   products
                SET      product_key      = :product_key
                       , name             = :name
                       , image_url        = :image_url
                       , list_price       = :list_price
                       , discount_rate    = :discount_rate
                       , stock_qty        = :stock_qty
                       , is_free_shipping = :is_free_shipping
                       , category_id      = CASE WHEN :has_category_id THEN :category_id
                                                 ELSE category_id END
                WHERE    id               = :id
            """),
            values
            | {
                "id": product_id,
                "has_category_id": "category_id" in product.model_fields_set,
            },
        )
    row = (
        conn.execute(text("SELECT * FROM products WHERE id = :id"), {"id": product_id})
        .mappings()
        .first()
    )
    if row is None:
        raise AppError(404, "NOT_FOUND", "요청한 데이터를 찾을 수 없습니다.")
    return dict(row)
