import argparse

from sqlalchemy import text

from admin.config import Settings
from admin.db import Database
from admin.realtime.repository import is_initialized


def initialize_projection(database: Database) -> bool:
    """기존 집계를 보존하고 새 환경에서 Kafka 재생의 출발점을 만든다."""
    with database.connect() as conn:
        if is_initialized(conn):
            return False
        # 부분 초기화 데이터가 있으면 운영자가 확인한 후 복구한다.
        for table in (
            "admin_realtime_metrics",
            "admin_realtime_offsets",
            "admin_realtime_products",
            "admin_realtime_broadcasts",
            "admin_realtime_chat_messages",
            "admin_realtime_likes",
            "admin_realtime_orders",
            "admin_realtime_order_items",
        ):
            if conn.execute(text(f"SELECT 1 FROM {table} LIMIT 1")).first():
                raise RuntimeError("기존 집계 데이터가 있어 빈 초기화를 중단합니다.")
        conn.execute(text("INSERT INTO admin_realtime_metrics (id) VALUES (1)"))
        updated = conn.execute(
            text(
                "UPDATE admin_realtime_bootstrap SET initialized_at = CURRENT_TIMESTAMP WHERE id = 1"
            )
        )
        if updated.rowcount == 0:
            conn.execute(
                text(
                    "INSERT INTO admin_realtime_bootstrap (id, initialized_at) "
                    "VALUES (1, CURRENT_TIMESTAMP)"
                )
            )
        conn.commit()
        return True


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Admin 집계의 빈 기준선을 초기화합니다."
    )
    parser.add_argument("--verified-kafka-snapshot", action="store_true", required=True)
    parser.parse_args()
    database = Database(Settings())
    try:
        initialize_projection(database)
    finally:
        database.dispose()


if __name__ == "__main__":
    main()
