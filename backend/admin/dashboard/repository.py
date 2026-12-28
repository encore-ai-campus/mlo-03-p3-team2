from sqlalchemy import Connection

from admin.realtime.lists import list_entries
from admin.realtime.repository import dashboard as realtime_dashboard


def dashboard(conn: Connection) -> dict:
    return realtime_dashboard(conn)


def products(conn: Connection, after_id: int, limit: int) -> dict:
    return list_entries(conn, "product", after_id, limit)


def broadcasts(conn: Connection, after_id: int, limit: int) -> dict:
    return list_entries(conn, "broadcast", after_id, limit)


def orders(conn: Connection, after_id: int, limit: int) -> dict:
    return list_entries(conn, "order", after_id, limit)
