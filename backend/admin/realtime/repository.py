from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Connection, bindparam, text

from admin.errors import AppError


@dataclass(frozen=True)
class RealtimeEvent:
    topic: str
    partition: int
    offset: int
    value: dict[str, Any] | None
    event_time_ms: int | None


TOPIC_HANDLERS = {
    "enshora.catalog.product.v1": "product",
    "enshora.catalog.product.v2": "product_v2",
    "enshora.live.broadcast.v1": "broadcast",
    "enshora.live.chat.v1": "chat",
    "enshora.live.like.v1": "like",
    "enshora.commerce.order.v1": "order",
    "enshora.commerce.order.v2": "order_v2",
    "enshora.commerce.order-item.v1": "order_item",
    "enshora.commerce.order-item.v2": "order_item_v2",
}
USER_V2_SOURCES = {
    "product_v2": "products",
    "order_v2": "orders",
    "order_item_v2": "order_items",
}


def apply_event(conn: Connection, event: RealtimeEvent) -> bool:
    """Apply one event and advance its partition checkpoint atomically."""
    if not claim_offset(conn, event):
        return False

    if event.value is not None:
        payload = event.value
        handler = TOPIC_HANDLERS.get(event.topic)
        expected_table = USER_V2_SOURCES.get(handler)
        if expected_table is not None:
            source = payload.get("source")
            if (
                not isinstance(source, dict)
                or source.get("db") != "enshora_user"
                or source.get("table") != expected_table
            ):
                raise ValueError(
                    f"Unexpected CDC source for {event.topic}: "
                    f"expected enshora_user.{expected_table}"
                )
        if handler == "product":
            _apply_product(conn, payload)
        elif handler == "product_v2":
            _apply_product_v2(conn, payload)
        elif handler == "broadcast":
            _apply_broadcast(conn, payload)
        elif handler == "chat":
            _apply_chat(conn, payload)
        elif handler == "like":
            _apply_like(conn, payload)
        elif handler == "order":
            _apply_order(conn, payload)
        elif handler == "order_v2":
            _apply_order(
                conn, payload, table="admin_realtime_orders_v2", update_metrics=False
            )
        elif handler == "order_item":
            _apply_order_item(conn, payload)
        elif handler == "order_item_v2":
            _apply_order_item(conn, payload, table="admin_realtime_order_items_v2")

    lag = _event_lag(event.event_time_ms)
    timestamp = (
        "CURRENT_TIMESTAMP" if conn.dialect.name == "sqlite" else "CURRENT_TIMESTAMP(6)"
    )
    conn.execute(
        text(
            "UPDATE admin_realtime_metrics "
            f"SET last_event_lag_ms = :lag, last_processed_at = {timestamp} "
            "WHERE id = 1"
        ),
        {"lag": lag},
    )
    return True


def claim_offset(
    conn: Connection, event: RealtimeEvent, *, lists: bool = False
) -> bool:
    table = "admin_list_offsets" if lists else "admin_realtime_offsets"
    statement = "INSERT OR IGNORE" if conn.dialect.name == "sqlite" else "INSERT IGNORE"
    result = conn.execute(
        text(
            f"{statement} INTO {table} "
            + "(topic, partition_id, last_offset, event_time_ms) "
            + "VALUES (:topic, :partition_id, :offset, :event_time_ms)"
        ),
        {
            "topic": event.topic,
            "partition_id": event.partition,
            "offset": event.offset,
            "event_time_ms": event.event_time_ms,
        },
    )
    if result.rowcount == 1:
        return True

    lock = " FOR UPDATE" if conn.dialect.name != "sqlite" else ""
    row = conn.execute(
        text(
            f"SELECT last_offset FROM {table} "
            "WHERE topic = :topic AND partition_id = :partition_id" + lock
        ),
        {"topic": event.topic, "partition_id": event.partition},
    ).first()
    if row is None or event.offset <= int(row[0]):
        return False

    timestamp = (
        "CURRENT_TIMESTAMP" if conn.dialect.name == "sqlite" else "CURRENT_TIMESTAMP(6)"
    )
    conn.execute(
        text(
            f"UPDATE {table} SET last_offset = :offset, "
            f"event_time_ms = :event_time_ms, processed_at = {timestamp} "
            "WHERE topic = :topic AND partition_id = :partition_id"
        ),
        {
            "topic": event.topic,
            "partition_id": event.partition,
            "offset": event.offset,
            "event_time_ms": event.event_time_ms,
        },
    )
    return True


def is_initialized(conn: Connection) -> bool:
    row = conn.execute(
        text("SELECT initialized_at FROM admin_realtime_bootstrap WHERE id = 1")
    ).first()
    return row is not None and row[0] is not None


def is_v2_ready(conn: Connection) -> bool:
    row = conn.execute(
        text("SELECT ready_at FROM admin_realtime_v2_ready WHERE id = 1")
    ).first()
    return row is not None and row[0] is not None


def dashboard(conn: Connection) -> dict[str, int | None]:
    if is_v2_ready(conn):
        row = (
            conn.execute(
                text(
                    "SELECT (SELECT COUNT(*) FROM admin_realtime_products_v2 "
                    "WHERE is_deleted = 0) AS product_count, "
                    "(SELECT COUNT(*) FROM admin_realtime_broadcasts "
                    "WHERE broadcast_type = 'live' AND is_deleted = 0) AS broadcast_count, "
                    "(SELECT COUNT(*) FROM admin_realtime_chat_messages "
                    "WHERE is_deleted = 0) AS chat_count, "
                    "(SELECT COALESCE(SUM(tap_count), 0) FROM admin_realtime_likes "
                    "WHERE is_deleted = 0) AS like_count, "
                    "(SELECT COUNT(*) FROM admin_realtime_orders_v2 "
                    "WHERE is_deleted = 0) AS order_count, "
                    "(SELECT COUNT(*) FROM admin_realtime_orders_v2 "
                    "WHERE is_deleted = 0 AND status IN ('paid', 'refunded')) "
                    "AS paid_order_count, "
                    "(SELECT COALESCE(SUM(total_amount), 0) "
                    "FROM admin_realtime_orders_v2 "
                    "WHERE is_deleted = 0 AND status = 'paid') AS paid_order_amount, "
                    "m.last_event_lag_ms FROM admin_realtime_metrics m WHERE m.id = 1"
                )
            )
            .mappings()
            .first()
        )
        if row is None:
            raise AppError(
                503,
                "REALTIME_PROJECTION_NOT_READY",
                "관리자 대시보드 집계 준비 중입니다.",
            )
        return dict(row)

    row = (
        conn.execute(
            text(
                "SELECT product_count, broadcast_count, chat_count, like_count, "
                "order_count, paid_order_count, paid_order_amount, last_event_lag_ms "
                "FROM admin_realtime_metrics WHERE id = 1"
            )
        )
        .mappings()
        .first()
    )
    if row is None:
        raise AppError(
            503,
            "REALTIME_PROJECTION_NOT_READY",
            "관리자 대시보드 집계 준비 중입니다.",
        )
    return dict(row)


def broadcast_stats(
    conn: Connection, broadcast_ids: list[int]
) -> dict[int, dict[str, int]]:
    if not is_v2_ready(conn):
        raise AppError(
            503, "REALTIME_PROJECTION_NOT_READY", "관리자 대시보드 집계 준비 중입니다."
        )
    stats = {
        broadcast_id: {
            "chat_count": 0,
            "like_count": 0,
            "paid_order_count": 0,
            "sold_quantity": 0,
            "sales_amount": 0,
        }
        for broadcast_id in broadcast_ids
    }
    if not stats:
        return stats

    # 할인율은 원본 제약으로 0~100이다. DECIMAL로 단가 곱셈의 범위를 넓힌다.
    queries = (
        """
        SELECT   broadcast_id
               , COUNT(*) AS chat_count
        FROM     admin_realtime_chat_messages
        WHERE    is_deleted   = 0
        AND      broadcast_id IN :broadcast_ids
        GROUP BY broadcast_id
        """,
        """
        SELECT   broadcast_id
               , COUNT(*) AS like_count
        FROM     admin_realtime_likes
        WHERE    is_deleted   = 0
        AND      broadcast_id IN :broadcast_ids
        GROUP BY broadcast_id
        """,
        """
        SELECT   broadcast_id
               , COUNT(DISTINCT order_id) AS paid_order_count
               , SUM(CASE WHEN status = 'paid' THEN quantity ELSE 0 END) AS sold_quantity
               , SUM(CASE WHEN status = 'paid' THEN (x - x % 1000) / 100 * quantity
                          ELSE 0 END) AS sales_amount
        FROM     (
            SELECT   i.source_broadcast_id AS broadcast_id
                   , i.order_id
                   , i.quantity
                   , o.status
                   , CAST(i.list_price_snapshot AS DECIMAL(30, 0))
                     * (100 - i.discount_rate_snapshot) + 500 AS x
            FROM     admin_realtime_order_items_v2 i
            JOIN     admin_realtime_orders_v2 o
            ON       o.order_id      = i.order_id
            WHERE    o.is_deleted    = 0
            AND      i.is_deleted    = 0
            AND      o.status        IN ('paid', 'refunded')
            AND      i.source_broadcast_id IN :broadcast_ids
        ) paid_items
        GROUP BY broadcast_id
        """,
    )
    ids_param = bindparam("broadcast_ids", expanding=True)
    for sql in queries:
        rows = conn.execute(
            text(sql).bindparams(ids_param), {"broadcast_ids": broadcast_ids}
        ).mappings()
        for row in rows:
            stats[row["broadcast_id"]].update(
                (key, int(value)) for key, value in row.items() if key != "broadcast_id"
            )
    return stats


def _apply_product(conn: Connection, payload: dict[str, Any]) -> None:
    _apply_counted_entity(
        conn,
        payload,
        table="admin_realtime_products",
        id_column="product_id",
        metric="product_count",
        entity_id_column="id",
    )


def _apply_product_v2(conn: Connection, payload: dict[str, Any]) -> None:
    _apply_counted_entity(
        conn,
        payload,
        table="admin_realtime_products_v2",
        id_column="product_id",
        metric=None,
        entity_id_column="id",
    )


def _apply_broadcast(conn: Connection, payload: dict[str, Any]) -> None:
    before = payload.get("before") or {}
    after = payload.get("after") or {}
    op = payload.get("op")
    row = before if op == "d" else after
    if not row:
        return
    broadcast_id = row.get("id")
    if broadcast_id is None:
        return
    existing = _select(
        conn,
        "admin_realtime_broadcasts",
        "broadcast_id = :entity_id",
        {"entity_id": broadcast_id},
    )
    if op == "d":
        if (
            existing
            and not existing["is_deleted"]
            and not _is_older(before.get("updated_at"), existing["updated_at"])
        ):
            _write_state(
                conn,
                "UPDATE admin_realtime_broadcasts SET is_deleted = 1 "
                "WHERE broadcast_id = :entity_id",
                {"entity_id": broadcast_id},
            )
            if existing["broadcast_type"] == "live":
                _adjust_metrics(conn, broadcast_count=-1)
        return

    broadcast_type = after.get("broadcast_type")
    updated_at = after.get("updated_at")
    if existing and _is_older(updated_at, existing["updated_at"]):
        return
    old_count = int(
        bool(existing)
        and not existing["is_deleted"]
        and existing["broadcast_type"] == "live"
    )
    new_count = int(broadcast_type == "live")
    if existing:
        _write_state(
            conn,
            "UPDATE admin_realtime_broadcasts SET broadcast_type = :broadcast_type, "
            "is_deleted = 0, updated_at = :updated_at WHERE broadcast_id = :entity_id",
            {
                "broadcast_type": broadcast_type,
                "updated_at": updated_at,
                "entity_id": broadcast_id,
            },
        )
    else:
        conn.execute(
            text(
                "INSERT INTO admin_realtime_broadcasts "
                "(broadcast_id, broadcast_type, is_deleted, updated_at) "
                "VALUES (:entity_id, :broadcast_type, 0, :updated_at)"
            ),
            {
                "entity_id": broadcast_id,
                "broadcast_type": broadcast_type,
                "updated_at": updated_at,
            },
        )
    _adjust_metrics(conn, broadcast_count=new_count - old_count)


def _apply_counted_entity(
    conn: Connection,
    payload: dict[str, Any],
    *,
    table: str,
    id_column: str,
    metric: str | None,
    entity_id_column: str,
) -> None:
    op = payload.get("op")
    row = payload.get("before") if op == "d" else payload.get("after")
    if not isinstance(row, dict) or row.get(entity_id_column) is None:
        return
    entity_id = row[entity_id_column]
    existing = _select(
        conn, table, f"{id_column} = :entity_id", {"entity_id": entity_id}
    )
    if op == "d":
        if (
            existing
            and not existing["is_deleted"]
            and not _is_older(row.get("updated_at"), existing["updated_at"])
        ):
            _write_state(
                conn,
                f"UPDATE {table} SET is_deleted = 1 WHERE {id_column} = :entity_id",
                {"entity_id": entity_id},
            )
            if metric is not None:
                _adjust_metrics(conn, **{metric: -1})
        return

    updated_at = row.get("updated_at")
    if existing and _is_older(updated_at, existing["updated_at"]):
        return
    if existing:
        delta = int(bool(existing["is_deleted"]))
        _write_state(
            conn,
            f"UPDATE {table} SET is_deleted = 0, updated_at = :updated_at "
            f"WHERE {id_column} = :entity_id",
            {"entity_id": entity_id, "updated_at": updated_at},
        )
    else:
        delta = 1
        conn.execute(
            text(
                f"INSERT INTO {table} ({id_column}, is_deleted, updated_at) "
                "VALUES (:entity_id, 0, :updated_at)"
            ),
            {"entity_id": entity_id, "updated_at": updated_at},
        )
    if metric is not None:
        _adjust_metrics(conn, **{metric: delta})


def _apply_chat(conn: Connection, payload: dict[str, Any]) -> None:
    op = payload.get("op")
    row = payload.get("before") if op == "d" else payload.get("after")
    if not isinstance(row, dict) or row.get("id") is None:
        return
    message_id = row["id"]
    existing = _select(
        conn,
        "admin_realtime_chat_messages",
        "message_id = :message_id",
        {"message_id": message_id},
    )
    if op == "d":
        if (
            existing
            and not existing["is_deleted"]
            and not _is_older(row.get("updated_at"), existing["updated_at"])
        ):
            _write_state(
                conn,
                "UPDATE admin_realtime_chat_messages SET is_deleted = 1 "
                "WHERE message_id = :message_id",
                {"message_id": message_id},
            )
            _adjust_metrics(conn, chat_count=-1)
        return
    if existing and _is_older(row.get("updated_at"), existing["updated_at"]):
        return
    if existing:
        delta = int(bool(existing["is_deleted"]))
        _write_state(
            conn,
            "UPDATE admin_realtime_chat_messages SET broadcast_id = :broadcast_id, "
            "is_deleted = 0, updated_at = :updated_at WHERE message_id = :message_id",
            {
                "message_id": message_id,
                "broadcast_id": row["broadcast_id"],
                "updated_at": row.get("updated_at"),
            },
        )
    else:
        delta = 1
        conn.execute(
            text(
                "INSERT INTO admin_realtime_chat_messages "
                "(message_id, broadcast_id, is_deleted, updated_at) "
                "VALUES (:message_id, :broadcast_id, 0, :updated_at)"
            ),
            {
                "message_id": message_id,
                "broadcast_id": row["broadcast_id"],
                "updated_at": row.get("updated_at"),
            },
        )
    _adjust_metrics(conn, chat_count=delta)


def _apply_like(conn: Connection, payload: dict[str, Any]) -> None:
    op = payload.get("op")
    row = payload.get("before") if op == "d" else payload.get("after")
    if not isinstance(row, dict):
        return
    broadcast_id = row.get("broadcast_id")
    user_id = row.get("user_id")
    if broadcast_id is None or user_id is None:
        return
    where = "broadcast_id = :broadcast_id AND user_id = :user_id"
    params = {"broadcast_id": broadcast_id, "user_id": user_id}
    existing = _select(conn, "admin_realtime_likes", where, params)
    if op == "d":
        if (
            existing
            and not existing["is_deleted"]
            and not _is_older(row.get("updated_at"), existing["updated_at"])
        ):
            _write_state(
                conn,
                "UPDATE admin_realtime_likes SET is_deleted = 1 WHERE " + where,
                params,
            )
            _adjust_metrics(conn, like_count=-int(existing["tap_count"]))
        return

    tap_count = int(row.get("tap_count", 0))
    updated_at = row.get("updated_at")
    if existing and _is_older(updated_at, existing["updated_at"]):
        return
    old_count = (
        int(existing["tap_count"]) if existing and not existing["is_deleted"] else 0
    )
    if existing:
        _write_state(
            conn,
            "UPDATE admin_realtime_likes SET tap_count = :tap_count, is_deleted = 0, "
            "updated_at = :updated_at WHERE " + where,
            params | {"tap_count": tap_count, "updated_at": updated_at},
        )
    else:
        conn.execute(
            text(
                "INSERT INTO admin_realtime_likes "
                "(broadcast_id, user_id, tap_count, is_deleted, updated_at) "
                "VALUES (:broadcast_id, :user_id, :tap_count, 0, :updated_at)"
            ),
            params | {"tap_count": tap_count, "updated_at": updated_at},
        )
    _adjust_metrics(conn, like_count=tap_count - old_count)


def _apply_order(
    conn: Connection,
    payload: dict[str, Any],
    *,
    table: str = "admin_realtime_orders",
    update_metrics: bool = True,
) -> None:
    op = payload.get("op")
    row = payload.get("before") if op == "d" else payload.get("after")
    if not isinstance(row, dict) or row.get("id") is None:
        return
    order_id = row["id"]
    existing = _select(
        conn,
        table,
        "order_id = :order_id",
        {"order_id": order_id},
    )
    if op == "d":
        if (
            existing
            and not existing["is_deleted"]
            and not _is_older(row.get("updated_at"), existing["updated_at"])
        ):
            _write_state(
                conn,
                f"UPDATE {table} SET is_deleted = 1 WHERE order_id = :order_id",
                {"order_id": order_id},
            )
            if update_metrics:
                _adjust_order_metrics(conn, existing, None)
        return

    updated_at = row.get("updated_at")
    if existing and _is_older(updated_at, existing["updated_at"]):
        return
    new_state = {
        "order_id": order_id,
        "status": row["status"],
        "total_amount": int(row["total_amount"]),
        "is_deleted": False,
        "updated_at": updated_at,
    }
    if existing:
        _write_state(
            conn,
            f"UPDATE {table} SET status = :status, "
            "total_amount = :total_amount, is_deleted = 0, updated_at = :updated_at "
            "WHERE order_id = :order_id",
            new_state,
        )
    else:
        conn.execute(
            text(
                f"INSERT INTO {table} "
                "(order_id, status, total_amount, is_deleted, updated_at) "
                "VALUES (:order_id, :status, :total_amount, 0, :updated_at)"
            ),
            new_state,
        )
    if update_metrics:
        _adjust_order_metrics(conn, existing, new_state)


def _apply_order_item(
    conn: Connection,
    payload: dict[str, Any],
    *,
    table: str = "admin_realtime_order_items",
) -> None:
    op = payload.get("op")
    row = payload.get("before") if op == "d" else payload.get("after")
    if not isinstance(row, dict) or row.get("id") is None:
        return
    item_id = row["id"]
    existing = _select(
        conn,
        table,
        "item_id = :item_id",
        {"item_id": item_id},
    )
    if op == "d":
        if (
            existing
            and not existing["is_deleted"]
            and not _is_older(row.get("updated_at"), existing["updated_at"])
        ):
            _write_state(
                conn,
                f"UPDATE {table} SET is_deleted = 1 WHERE item_id = :item_id",
                {"item_id": item_id},
            )
        return
    updated_at = row.get("updated_at")
    if existing and _is_older(updated_at, existing["updated_at"]):
        return
    values = {
        "item_id": item_id,
        "order_id": row["order_id"],
        "source_broadcast_id": row.get("source_broadcast_id"),
        "list_price_snapshot": int(row["list_price_snapshot"]),
        "discount_rate_snapshot": int(row["discount_rate_snapshot"]),
        "quantity": int(row["quantity"]),
        "updated_at": updated_at,
    }
    if existing:
        _write_state(
            conn,
            f"UPDATE {table} SET order_id = :order_id, "
            "source_broadcast_id = :source_broadcast_id, "
            "list_price_snapshot = :list_price_snapshot, "
            "discount_rate_snapshot = :discount_rate_snapshot, quantity = :quantity, "
            "is_deleted = 0, updated_at = :updated_at WHERE item_id = :item_id",
            values,
        )
    else:
        conn.execute(
            text(
                f"INSERT INTO {table} "
                "(item_id, order_id, source_broadcast_id, list_price_snapshot, "
                "discount_rate_snapshot, quantity, is_deleted, updated_at) "
                "VALUES (:item_id, :order_id, :source_broadcast_id, :list_price_snapshot, "
                ":discount_rate_snapshot, :quantity, 0, :updated_at)"
            ),
            values,
        )


def _adjust_order_metrics(
    conn: Connection, old: dict[str, Any] | None, new: dict[str, Any] | None
) -> None:
    old_active = bool(old) and not old["is_deleted"]
    new_active = bool(new) and not new["is_deleted"]
    order_delta = int(new_active) - int(old_active)
    old_counted = old_active and old["status"] in ("paid", "refunded")
    new_counted = new_active and new["status"] in ("paid", "refunded")
    paid_delta = int(new_counted) - int(old_counted)
    old_paid = old_active and old["status"] == "paid"
    new_paid = new_active and new["status"] == "paid"
    amount_delta = (int(new["total_amount"]) if new_paid else 0) - (
        int(old["total_amount"]) if old_paid else 0
    )
    _adjust_metrics(
        conn,
        order_count=order_delta,
        paid_order_count=paid_delta,
        paid_order_amount=amount_delta,
    )


def _select(
    conn: Connection, table: str, where: str, params: dict[str, Any]
) -> dict[str, Any] | None:
    row = (
        conn.execute(text(f"SELECT * FROM {table} WHERE {where}"), params)
        .mappings()
        .first()
    )
    return dict(row) if row is not None else None


def _write_state(conn: Connection, sql: str, params: dict[str, Any]) -> None:
    conn.execute(text(sql), params)


def _adjust_metrics(conn: Connection, **deltas: int) -> None:
    columns = {name: amount for name, amount in deltas.items() if amount}
    if not columns:
        return
    assignments = ", ".join(f"{name} = {name} + :{name}" for name in columns)
    conn.execute(
        text(f"UPDATE admin_realtime_metrics SET {assignments} WHERE id = 1"),
        columns,
    )


def _is_older(value: Any, current: Any) -> bool:
    if value is None or current is None:
        return False
    return _to_datetime(value) < _to_datetime(current)


def _to_datetime(value: Any) -> datetime:
    if isinstance(value, datetime):
        parsed = value
    else:
        parsed = datetime.fromisoformat(str(value))
    if parsed.tzinfo is not None:
        return parsed.astimezone(UTC).replace(tzinfo=None)
    return parsed


def _event_lag(event_time_ms: int | None) -> int | None:
    if event_time_ms is None:
        return None
    now_ms = datetime.now(UTC).timestamp() * 1000
    return max(0, int(now_ms - event_time_ms))
