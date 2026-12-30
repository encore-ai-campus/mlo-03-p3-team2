import json
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import Connection, text

from admin.db import page
from admin.errors import AppError
from admin.realtime.repository import RealtimeEvent, claim_offset

PRODUCT = ("product", "enshora_user", "products")
BROADCAST = ("broadcast", "enshora_live", "broadcasts")
ORDER = ("order", "enshora_user", "orders")
TOPICS = {
    "enshora.catalog.product.v2": PRODUCT,
    "enshora.live.broadcast.v1": BROADCAST,
    "enshora.commerce.order.v2": ORDER,
}
FIELDS = {
    PRODUCT: (
        "id",
        "product_key",
        "name",
        "list_price",
        "discount_rate",
        "stock_qty",
    ),
    BROADCAST: ("id", "route_key", "title", "started_at", "ended_at"),
    ORDER: ("id", "order_number", "status", "total_amount", "created_at", "paid_at"),
}
DATE_FIELDS = {"started_at", "ended_at", "created_at", "paid_at"}


def date_value(value: Any) -> str | None:
    if value is None:
        return None
    # 원본의 DATETIME(6)은 Debezium MicroTimestamp로 전달된다.
    if isinstance(value, int):
        return (datetime(1970, 1, 1) + timedelta(microseconds=value)).isoformat()
    return datetime.fromisoformat(value).isoformat()


def apply_list_event(conn: Connection, event: RealtimeEvent) -> None:
    if not claim_offset(conn, event, lists=True) or event.value is None:
        return
    target = TOPICS[event.topic]
    entity, database, table = target
    value = event.value
    source = value["source"]
    if (source["db"], source["table"]) != (database, table):
        return
    operation = value["op"]
    if operation not in ("c", "r", "u", "d"):
        raise ValueError("지원하지 않는 관리자 목록 CDC 이벤트입니다.")
    row = value["before"] if operation == "d" else value["after"]
    params = {"entity": entity, "id": row["id"]}
    if operation == "u" and value.get("before"):
        old_id = value["before"]["id"]
        if old_id != row["id"]:
            delete_entry(conn, entity, old_id)
    delete_entry(conn, entity, row["id"])
    if operation == "d" or (target == BROADCAST and row["broadcast_type"] != "live"):
        return
    record = {
        key: date_value(row[key]) if key in DATE_FIELDS else row[key]
        for key in FIELDS[target]
    }
    conn.execute(
        text(
            "INSERT INTO admin_list_entries (entity_type, entity_id, payload) "
            "VALUES (:entity, :id, :payload)"
        ),
        params | {"payload": json.dumps(record, ensure_ascii=False)},
    )


def delete_entry(conn: Connection, entity: str, entity_id: int) -> None:
    conn.execute(
        text(
            "DELETE FROM admin_list_entries WHERE entity_type = :entity AND entity_id = :id"
        ),
        {"entity": entity, "id": entity_id},
    )


def is_ready(conn: Connection) -> bool:
    return (
        conn.execute(text("SELECT id FROM admin_list_ready WHERE id = 1")).first()
        is not None
    )


def list_entries(conn: Connection, entity: str, after_id: int, limit: int) -> dict:
    if not is_ready(conn):
        raise AppError(503, "ADMIN_LIST_NOT_READY", "관리자 목록을 준비 중입니다.")
    rows = conn.execute(
        text(
            """
            SELECT   payload
            FROM     admin_list_entries
            WHERE    entity_type = :entity
            AND      entity_id   > :cursor
            ORDER BY entity_id
            LIMIT    :size
            """
        ),
        {"entity": entity, "cursor": after_id, "size": limit + 1},
    ).scalars()
    return page([json.loads(row) for row in rows], limit)


def active_broadcasts(conn: Connection) -> list[dict[str, Any]]:
    if not is_ready(conn):
        raise AppError(503, "ADMIN_LIST_NOT_READY", "관리자 목록을 준비 중입니다.")
    rows = conn.execute(
        text(
            """
            SELECT   payload
            FROM     admin_list_entries
            WHERE    entity_type = 'broadcast'
            """
        )
    ).scalars()
    broadcasts = [
        row
        for row in map(json.loads, rows)
        if row["started_at"] and row["ended_at"] is None
    ]
    return sorted(
        broadcasts, key=lambda row: (row["started_at"], row["id"]), reverse=True
    )
