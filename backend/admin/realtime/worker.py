import argparse
import json
import logging
import signal
from datetime import datetime, timedelta
from threading import Event
from typing import Any

from confluent_kafka import Consumer, KafkaError, KafkaException

from admin.config import Settings
from admin.db import Database
from admin.realtime.lists import TOPICS as LIST_TOPICS
from admin.realtime.lists import apply_list_event
from admin.realtime.repository import RealtimeEvent, apply_event, is_initialized

logger = logging.getLogger(__name__)
stopping = Event()
TOPICS = (
    "enshora.catalog.product.v2",
    "enshora.live.broadcast.v1",
    "enshora.live.chat.v1",
    "enshora.live.like.v1",
    "enshora.commerce.order.v2",
    "enshora.commerce.order-item.v2",
)


def event_value(value: bytes | None) -> dict[str, Any] | None:
    if value is None:
        return None
    parsed = json.loads(value)
    if not isinstance(parsed, dict):
        raise TypeError("CDC value must be a JSON object")
    return parsed


def _normalize_updated_at(value: Any) -> Any:
    """Convert Debezium DATETIME(6) MicroTimestamp values to ISO timestamps."""
    if isinstance(value, int) and not isinstance(value, bool):
        return (datetime(1970, 1, 1) + timedelta(microseconds=value)).isoformat()
    return value


def process_message(database: Database, message: Any, *, lists: bool = False) -> None:
    value = event_value(message.value())
    if value is not None and not lists:
        for image in ("before", "after"):
            row = value.get(image)
            if isinstance(row, dict) and "updated_at" in row:
                row["updated_at"] = _normalize_updated_at(row["updated_at"])
    raw_event_timestamp = value.get("ts_ms") if value is not None else None
    try:
        event_timestamp = (
            int(raw_event_timestamp) if raw_event_timestamp is not None else None
        )
    except (TypeError, ValueError):
        event_timestamp = None
    if event_timestamp is None or event_timestamp < 0:
        broker_timestamp = message.timestamp()[1]
        broker_timestamp = (
            int(broker_timestamp) if broker_timestamp is not None else None
        )
        event_timestamp = (
            broker_timestamp
            if broker_timestamp is not None and broker_timestamp >= 0
            else None
        )
    event = RealtimeEvent(
        topic=message.topic(),
        partition=message.partition(),
        offset=message.offset(),
        value=value,
        event_time_ms=int(event_timestamp) if event_timestamp is not None else None,
    )
    with database.connect() as conn:
        if lists:
            apply_list_event(conn, event)
        else:
            apply_event(conn, event)
        conn.commit()


def consumer_group_id(settings: Settings, *, lists: bool) -> str:
    suffix = "lists-v2" if lists else "metrics-v2"
    return f"{settings.kafka_group_id}-{suffix}"


def run(*, lists: bool = False) -> None:
    settings = Settings()
    database = Database(settings)
    with database.connect() as conn:
        if not lists and not is_initialized(conn):
            raise RuntimeError("관리자 Kafka 투영 기준선이 준비되지 않았습니다.")

    group_id = consumer_group_id(settings, lists=lists)
    consumer = Consumer(
        {
            "bootstrap.servers": settings.kafka_bootstrap_servers,
            "group.id": group_id,
            "client.id": f"{group_id}-{settings.deployment_color}",
            "enable.auto.commit": False,
            "enable.auto.offset.store": False,
            "auto.offset.reset": "earliest",
            "session.timeout.ms": 10000,
        }
    )
    try:
        consumer.subscribe(list(LIST_TOPICS if lists else TOPICS))
        while not stopping.is_set():
            message = consumer.poll(1.0)
            if message is None:
                continue
            if message.error():
                if message.error().code() == KafkaError._PARTITION_EOF:
                    continue
                raise KafkaException(message.error())
            try:
                process_message(database, message, lists=lists)
            except Exception:
                logger.exception(
                    "Kafka 이벤트 DB 반영 실패 topic=%s partition=%s offset=%s",
                    message.topic(),
                    message.partition(),
                    message.offset(),
                )
                raise
            consumer.commit(message=message, asynchronous=False)
    finally:
        consumer.close()
        database.dispose()


def _request_stop(signum: int, frame: Any) -> None:
    stopping.set()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--lists", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    signal.signal(signal.SIGTERM, _request_stop)
    signal.signal(signal.SIGINT, _request_stop)
    run(lists=args.lists)


if __name__ == "__main__":
    main()
