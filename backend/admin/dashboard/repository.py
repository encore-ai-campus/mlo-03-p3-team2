from sqlalchemy import Connection, text

from admin.db import page
from admin.realtime.repository import dashboard as realtime_dashboard


def dashboard(conn: Connection) -> dict:
    return realtime_dashboard(conn)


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
