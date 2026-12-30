from sqlalchemy import Connection

from admin.realtime.lists import active_broadcasts, list_entries
from admin.realtime.repository import broadcast_stats
from admin.realtime.repository import dashboard as realtime_dashboard


def dashboard(conn: Connection) -> dict:
    return realtime_dashboard(conn)


def products(conn: Connection, after_id: int, limit: int) -> dict:
    return list_entries(conn, "product", after_id, limit)


def broadcasts(conn: Connection, after_id: int, limit: int) -> dict:
    return list_entries(conn, "broadcast", after_id, limit)


def realtime_broadcasts(conn: Connection, route_key: str | None = None) -> dict:
    items = active_broadcasts(conn, route_key)
    stats = broadcast_stats(conn, [item["id"] for item in items])
    return {"items": [item | stats[item["id"]] for item in items]}


def orders(conn: Connection, after_id: int, limit: int) -> dict:
    return list_entries(conn, "order", after_id, limit)
