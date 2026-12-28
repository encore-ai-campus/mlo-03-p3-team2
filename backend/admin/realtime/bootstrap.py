import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

from sqlalchemy import Connection, inspect, text

from admin.config import Settings
from admin.db import Database
from admin.realtime.repository import is_initialized

SQL_PATH = Path(__file__).resolve().parents[1] / "sql" / "002_admin_realtime.sql"
BATCH_SIZE = 1000


def prepare_schema(database: Database) -> None:
    schema = SQL_PATH.read_text(encoding="utf-8")
    if database.get_engine().dialect.name == "sqlite":
        schema = _sqlite_schema(schema)
    statements = schema.split(";")
    with database.connect() as conn:
        inspector = inspect(conn)
        for statement in statements:
            if not statement.strip():
                continue
            table = statement.partition("CREATE TABLE IF NOT EXISTS ")[2].split()[0]
            if table and not inspector.has_table(table):
                conn.exec_driver_sql(statement)
        conn.commit()


def _sqlite_schema(schema: str) -> str:
    schema = schema.replace(
        "BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY", "INTEGER PRIMARY KEY"
    )
    schema = schema.replace(
        "BIGINT UNSIGNED NOT NULL PRIMARY KEY", "INTEGER PRIMARY KEY"
    )
    schema = schema.replace("CURRENT_TIMESTAMP(6)", "CURRENT_TIMESTAMP")
    schema = re.sub(r",\n\s+KEY [^\n,]+ \([^)]*\)", "", schema)
    return re.sub(r" ENGINE=InnoDB[^;]+", "", schema)


def initialize_projection(admin_database: Database, source_database: Database) -> bool:
    """Copy a source snapshot once so retained CDC records can replay safely."""
    prepare_schema(admin_database)
    with admin_database.connect() as target:
        if is_initialized(target):
            return False
        bootstrap = target.execute(
            text("SELECT id FROM admin_realtime_bootstrap WHERE id = 1")
        ).first()
        if bootstrap is None:
            target.execute(
                text(
                    "INSERT INTO admin_realtime_bootstrap (id, initialized_at) "
                    "VALUES (1, NULL)"
                )
            )
        with source_database.connect() as source:
            _copy_rows(
                source,
                target,
                "SELECT id, updated_at FROM products ORDER BY id",
                "INSERT INTO admin_realtime_products "
                "(product_id, is_deleted, updated_at) VALUES (:id, 0, :updated_at)",
                lambda row: {"id": row["id"], "updated_at": row["updated_at"]},
            )
            _copy_rows(
                source,
                target,
                "SELECT id, broadcast_type, updated_at FROM broadcasts ORDER BY id",
                "INSERT INTO admin_realtime_broadcasts "
                "(broadcast_id, broadcast_type, is_deleted, updated_at) "
                "VALUES (:id, :broadcast_type, 0, :updated_at)",
                lambda row: {
                    "id": row["id"],
                    "broadcast_type": row["broadcast_type"],
                    "updated_at": row["updated_at"],
                },
            )
            _copy_rows(
                source,
                target,
                "SELECT id, broadcast_id, updated_at FROM chat_messages ORDER BY id",
                "INSERT INTO admin_realtime_chat_messages "
                "(message_id, broadcast_id, is_deleted, updated_at) "
                "VALUES (:id, :broadcast_id, 0, :updated_at)",
                lambda row: {
                    "id": row["id"],
                    "broadcast_id": row["broadcast_id"],
                    "updated_at": row["updated_at"],
                },
            )
            _copy_rows(
                source,
                target,
                "SELECT broadcast_id, user_id, tap_count, updated_at "
                "FROM broadcast_likes ORDER BY broadcast_id, user_id",
                "INSERT INTO admin_realtime_likes "
                "(broadcast_id, user_id, tap_count, is_deleted, updated_at) "
                "VALUES (:broadcast_id, :user_id, :tap_count, 0, :updated_at)",
                lambda row: dict(row),
            )
            _copy_rows(
                source,
                target,
                "SELECT id, status, total_amount, updated_at FROM orders ORDER BY id",
                "INSERT INTO admin_realtime_orders "
                "(order_id, status, total_amount, is_deleted, updated_at) "
                "VALUES (:id, :status, :total_amount, 0, :updated_at)",
                lambda row: dict(row),
            )
            _copy_rows(
                source,
                target,
                "SELECT id, order_id, source_broadcast_id, list_price_snapshot, "
                "discount_rate_snapshot, quantity, updated_at FROM order_items ORDER BY id",
                "INSERT INTO admin_realtime_order_items "
                "(item_id, order_id, source_broadcast_id, list_price_snapshot, "
                "discount_rate_snapshot, quantity, is_deleted, updated_at) "
                "VALUES (:id, :order_id, :source_broadcast_id, :list_price_snapshot, "
                ":discount_rate_snapshot, :quantity, 0, :updated_at)",
                lambda row: dict(row),
            )

            metrics = dict(
                source.execute(
                    text(
                        "SELECT (SELECT COUNT(*) FROM products) AS product_count, "
                        "(SELECT COUNT(*) FROM broadcasts "
                        "WHERE broadcast_type = 'live') AS broadcast_count, "
                        "(SELECT COUNT(*) FROM chat_messages) AS chat_count, "
                        "(SELECT COALESCE(SUM(tap_count), 0) FROM broadcast_likes) "
                        "AS like_count, "
                        "(SELECT COUNT(*) FROM orders) AS order_count, "
                        "(SELECT COUNT(*) FROM orders WHERE status = 'paid') "
                        "AS paid_order_count, "
                        "(SELECT COALESCE(SUM(total_amount), 0) FROM orders "
                        "WHERE status = 'paid') AS paid_order_amount"
                    )
                )
                .mappings()
                .one()
            )
        target.execute(
            text(
                "INSERT INTO admin_realtime_metrics "
                "(id, product_count, broadcast_count, chat_count, like_count, "
                "order_count, paid_order_count, paid_order_amount) "
                "VALUES (1, :product_count, :broadcast_count, :chat_count, :like_count, "
                ":order_count, :paid_order_count, :paid_order_amount)"
            ),
            metrics,
        )
        timestamp = (
            "CURRENT_TIMESTAMP"
            if target.dialect.name == "sqlite"
            else "CURRENT_TIMESTAMP(6)"
        )
        target.execute(
            text(
                f"UPDATE admin_realtime_bootstrap SET initialized_at = {timestamp} "
                "WHERE id = 1"
            )
        )
        target.commit()
    return True


def _copy_rows(
    source: Connection,
    target: Connection,
    select_sql: str,
    insert_sql: str,
    transform: Callable[[dict[str, Any]], dict[str, Any]],
) -> int:
    copied = 0
    batch: list[dict[str, Any]] = []
    result = source.execution_options(stream_results=True).execute(text(select_sql))
    for source_row in result.mappings():
        source_values = dict(source_row)
        target_values = transform(source_values)
        batch.append(target_values)
        copied += 1
        if len(batch) == BATCH_SIZE:
            target.execute(text(insert_sql), batch)
            batch.clear()
    if batch:
        target.execute(text(insert_sql), batch)
    return copied


def main() -> None:
    settings = Settings()
    admin_database = Database(settings)
    source_database = (
        Database(settings, is_source=True)
        if settings.admin_source_database_url is not None
        else admin_database
    )
    try:
        initialize_projection(admin_database, source_database)
    finally:
        admin_database.dispose()
        if source_database is not admin_database:
            source_database.dispose()


if __name__ == "__main__":
    main()
