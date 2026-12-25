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


def detail(conn: Connection, product_id: int) -> dict:
    product = one(
        conn,
        """
        SELECT   p.*
               , b.id        AS broadcast_id
               , b.route_key AS broadcast_key
               , b.title     AS broadcast_title
        FROM     products p
        LEFT JOIN broadcast_products bp
        ON       bp.product_id = p.id
        LEFT JOIN broadcasts b
        ON       b.id          = bp.broadcast_id
        WHERE    p.id          = :product_id
        ORDER BY bp.id
        LIMIT    1
        """,
        product_id=product_id,
    )
    if product["broadcast_id"] is not None:
        product["related_products"] = rows(
            conn,
            """
            SELECT   p.*
                   , :broadcast_key AS broadcast_key
            FROM     broadcast_products bp
            JOIN     products p
            ON       p.id            = bp.product_id
            WHERE    bp.broadcast_id = :broadcast_id
            AND      bp.product_id  <> :product_id
            ORDER BY bp.id
            LIMIT    8
            """,
            broadcast_key=product["broadcast_key"],
            broadcast_id=product["broadcast_id"],
            product_id=product_id,
        )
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
