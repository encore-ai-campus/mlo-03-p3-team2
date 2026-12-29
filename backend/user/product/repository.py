from sqlalchemy import Connection, text

from user.db import page
from user.errors import AppError

from .schemas import ProductInput


def products(conn: Connection, after_id: int, limit: int, q: str = "") -> dict:
    pattern = f"%{q.strip()}%"
    sql = """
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
                 )   AS broadcast_key
        FROM     products p
        WHERE    p.name LIKE :pattern
        AND      p.id   > :cursor
        ORDER BY p.id
        LIMIT    :size
        """
    items = [
        dict(row)
        for row in conn.execute(
            text(sql), {"pattern": pattern, "cursor": after_id, "size": limit + 1}
        ).mappings()
    ]
    result = page(items, limit)
    if q:
        result["total_count"] = conn.execute(
            text("SELECT COUNT(*) FROM products WHERE name LIKE :pattern"),
            {"pattern": pattern},
        ).scalar()
    return result


def detail(conn: Connection, product_id: int) -> dict:
    sql = """
        SELECT   p.*
               , b.id        AS broadcast_id
               , b.route_key AS broadcast_key
               , b.title     AS broadcast_title
        FROM     products p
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
    if product["broadcast_id"] is not None:
        sql = """
            SELECT   p.*
                   , :broadcast_key AS broadcast_key
            FROM     broadcast_product_catalog bp
            JOIN     products p
            ON       p.id            = bp.product_id
            WHERE    bp.broadcast_id = :broadcast_id
            AND      bp.product_id  <> :product_id
            AND      bp.is_deleted   = 0
            ORDER BY bp.id
            LIMIT    8
            """
        params = {
            "broadcast_key": product["broadcast_key"],
            "broadcast_id": product["broadcast_id"],
            "product_id": product_id,
        }
        product["related_products"] = [
            dict(row) for row in conn.execute(text(sql), params).mappings()
        ]
    return product


def save(
    conn: Connection, product: ProductInput, product_id: int | None = None
) -> dict:
    values = product.model_dump()
    if product_id is None:
        product_id = conn.execute(
            text("""
                INSERT INTO products (product_key
                                    , channel_id
                                    , name
                                    , image_url
                                    , list_price
                                    , discount_rate
                                    , stock_qty
                                    , is_free_shipping
                                     )
                VALUES      (:product_key
                           , :channel_id
                           , :name
                           , :image_url
                           , :list_price
                           , :discount_rate
                           , :stock_qty
                           , :is_free_shipping
                            )
            """),
            values,
        ).lastrowid
    else:
        conn.execute(
            text("""
                UPDATE   products
                SET      product_key      = :product_key
                       , channel_id       = COALESCE(:channel_id, channel_id)
                       , name             = :name
                       , image_url        = :image_url
                       , list_price       = :list_price
                       , discount_rate    = :discount_rate
                       , stock_qty        = :stock_qty
                       , is_free_shipping = :is_free_shipping
                WHERE    id               = :id
            """),
            values | {"id": product_id},
        )
    row = (
        conn.execute(text("SELECT * FROM products WHERE id = :id"), {"id": product_id})
        .mappings()
        .first()
    )
    if row is None:
        raise AppError(404, "NOT_FOUND", "요청한 데이터를 찾을 수 없습니다.")
    return dict(row)
