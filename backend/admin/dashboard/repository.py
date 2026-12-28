from sqlalchemy import Connection, text

from admin.db import page


def dashboard(conn: Connection) -> dict:
    row = (
        conn.execute(
            text(
                """
            SELECT   (SELECT COUNT(*) FROM products)                                  AS product_count
                   , (SELECT COUNT(*) FROM broadcasts WHERE broadcast_type = 'live') AS broadcast_count
                   , (SELECT COUNT(*) FROM orders)                                    AS order_count
                   , (SELECT COUNT(*) FROM orders WHERE status = 'paid')              AS paid_order_count
                   , (SELECT COALESCE(SUM(total_amount), 0)
                      FROM orders WHERE status = 'paid')                              AS paid_order_amount
            """
            )
        )
        .mappings()
        .one()
    )
    return dict(row)


def products(conn: Connection, after_id: int, limit: int) -> dict:
    rows = conn.execute(
        text(
            """
            SELECT   id
                   , product_key
                   , channel_id
                   , name
                   , list_price
                   , discount_rate
                   , stock_qty
            FROM     products
            WHERE    id > :after_id
            ORDER BY id
            LIMIT    :size
            """
        ),
        {"after_id": after_id, "size": limit + 1},
    ).mappings()
    return page([dict(row) for row in rows], limit)


def broadcasts(conn: Connection, after_id: int, limit: int) -> dict:
    rows = conn.execute(
        text(
            """
            SELECT   id
                   , route_key
                   , channel_id
                   , title
                   , started_at
                   , ended_at
            FROM     broadcasts
            WHERE    id             > :after_id
            AND      broadcast_type = 'live'
            ORDER BY id
            LIMIT    :size
            """
        ),
        {"after_id": after_id, "size": limit + 1},
    ).mappings()
    return page([dict(row) for row in rows], limit)


def orders(conn: Connection, after_id: int, limit: int) -> dict:
    rows = conn.execute(
        text(
            """
            SELECT   id
                   , order_number
                   , status
                   , total_amount
                   , created_at
                   , paid_at
            FROM     orders
            WHERE    id > :after_id
            ORDER BY id
            LIMIT    :size
            """
        ),
        {"after_id": after_id, "size": limit + 1},
    ).mappings()
    return page([dict(row) for row in rows], limit)
