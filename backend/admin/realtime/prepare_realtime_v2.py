"""Prepare the User v2 dashboard aggregate projection from Kafka history."""

import argparse
import time
from pathlib import Path

from confluent_kafka import Consumer, TopicPartition
from sqlalchemy import text

from admin.config import Settings
from admin.db import Database
from admin.realtime.repository import is_v2_ready
from admin.realtime.worker import TOPICS

ORDER_HISTORY_TOPICS = {
    "enshora.commerce.order.v2",
    "enshora.commerce.order-item.v2",
}


def ensure_schema(database: Database) -> None:
    schema_path = (
        Path(__file__).resolve().parents[1] / "sql" / "005_admin_realtime_v2.sql"
    )
    statements = schema_path.read_text(encoding="utf-8").split(";")
    with database.connect() as conn:
        for statement in statements:
            if statement.strip():
                conn.exec_driver_sql(statement)
        conn.commit()


def watermarks(consumer: Consumer) -> dict[tuple[str, int], tuple[int, int]]:
    metadata = consumer.list_topics(timeout=10)
    result = {}
    for topic in TOPICS:
        topic_metadata = metadata.topics.get(topic)
        if topic_metadata is None or topic_metadata.error is not None:
            raise RuntimeError(f"Kafka 토픽을 찾을 수 없습니다: {topic}")
        for partition_id in topic_metadata.partitions:
            low, high = consumer.get_watermark_offsets(
                TopicPartition(topic, partition_id), timeout=5, cached=False
            )
            result[(topic, partition_id)] = (low, high)
    return result


def lagging_partitions(
    limits: dict[tuple[str, int], tuple[int, int]],
    checkpoints: dict[tuple[str, int], int],
) -> list[tuple[str, int]]:
    return [
        key
        for key, (low, high) in limits.items()
        if high > low and checkpoints.get(key, -1) < high - 1
    ]


def ensure_order_history_available(
    limits: dict[tuple[str, int], tuple[int, int]], already_ready: bool
) -> None:
    if already_ready:
        return
    expired = [
        topic_partition
        for topic_partition, (low, _) in limits.items()
        if topic_partition[0] in ORDER_HISTORY_TOPICS and low > 0
    ]
    if expired:
        raise RuntimeError(
            "주문 v2 토픽의 최초 이력이 만료되어 전체 집계를 만들 수 없습니다."
        )


def checkpoints(database: Database) -> dict[tuple[str, int], int]:
    with database.connect() as conn:
        rows = conn.execute(
            text("SELECT topic, partition_id, last_offset FROM admin_realtime_offsets")
        )
        return {(row.topic, row.partition_id): row.last_offset for row in rows}


def mark_ready(database: Database) -> None:
    with database.connect() as conn:
        if not is_v2_ready(conn):
            statement = (
                "INSERT OR IGNORE" if conn.dialect.name == "sqlite" else "INSERT IGNORE"
            )
            conn.execute(
                text(f"{statement} INTO admin_realtime_v2_ready (id) VALUES (1)")
            )
            conn.commit()


def wait_and_mark_ready(database: Database, settings: Settings, timeout: int) -> None:
    consumer = Consumer(
        {
            "bootstrap.servers": settings.kafka_bootstrap_servers,
            "group.id": f"{settings.kafka_group_id}-metrics-v2-readiness",
            "enable.auto.commit": False,
        }
    )
    try:
        with database.connect() as conn:
            already_ready = is_v2_ready(conn)
        deadline = time.monotonic() + timeout
        while True:
            limits = watermarks(consumer)
            ensure_order_history_available(limits, already_ready)
            pending = lagging_partitions(limits, checkpoints(database))
            if not pending:
                mark_ready(database)
                return
            if time.monotonic() >= deadline:
                raise TimeoutError(
                    f"Admin v2 집계 Kafka 재생이 지연 중입니다: {pending}"
                )
            time.sleep(2)
    finally:
        consumer.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--ensure-schema", action="store_true")
    actions.add_argument("--wait-and-mark-ready", action="store_true")
    parser.add_argument("--timeout-seconds", type=int, default=600)
    args = parser.parse_args()
    settings = Settings()
    database = Database(settings)
    try:
        if args.ensure_schema:
            ensure_schema(database)
        else:
            wait_and_mark_ready(database, settings, args.timeout_seconds)
    finally:
        database.dispose()


if __name__ == "__main__":
    main()
