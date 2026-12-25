from sqlalchemy import Connection, text

from user.db import one, page, rows

from .schemas import ProductInput


def products(conn: Connection, after_id: int, limit: int, q: str = "") -> dict:
    pattern = f"%{q.strip()}%"
    items = rows(
        conn,
        """
        SELECT   p.*
               , (SELECT   b.route_key
                  FROM     broadcast_products bp
                  JOIN     broadcasts b
                  ON       b.id          = bp.broadcast_id
                  WHERE    bp.product_id = p.id
                  ORDER BY bp.id
                  LIMIT    1
                 )   AS broadcast_key
        FROM     products p
        WHERE    p.name LIKE :pattern
        AND      p.id   > :cursor
        ORDER BY p.id
        LIMIT    :size
        """,
        pattern=pattern,
        cursor=after_id,
        size=limit + 1,
    )
    result = page(items, limit)
    if q:
        result["total_count"] = conn.scalar(
            text("SELECT COUNT(*) FROM products WHERE name LIKE :pattern"),
            {"pattern": pattern},
        )
    return result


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
                       , channel_id       = :channel_id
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
    return one(conn, "SELECT * FROM products WHERE id = :id", id=product_id)
