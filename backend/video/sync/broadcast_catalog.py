import json
import logging
from datetime import datetime, timedelta

from kafka import KafkaConsumer, TopicPartition
from kafka.structs import OffsetAndMetadata
from sqlalchemy import Connection, text

from video.config import Settings
from video.db import Database

logger = logging.getLogger(__name__)


def _timestamp(value: int | str | None) -> datetime | str | None:
    # Debezium DATETIME은 정밀도에 따라 밀리초 또는 마이크로초입니다.
    if isinstance(value, int):
        micros = value if abs(value) >= 10**14 else value * 1000
        return datetime(1970, 1, 1) + timedelta(microseconds=micros)
    return value


def apply_broadcast_event(
    conn: Connection,
    key_broadcast_id: int,
    payload: dict | None,
    partition: int,
    offset: int,
) -> bool:
    op = "d" if payload is None else payload["op"]
    if op not in ("r", "c", "u", "d"):
        raise ValueError("지원하지 않는 방송 이벤트입니다.")

    params = {"id": key_broadcast_id, "partition": partition, "offset": offset}
    # 삭제가 먼저 도착해도 오프셋을 보관할 행이 필요합니다.
    conn.execute(
        text("""
        INSERT INTO broadcast_catalog (broadcast_id, route_key, title, is_deleted)
        SELECT   :id, '', '', 1
        FROM     (SELECT 1) AS seed
        WHERE    NOT EXISTS (
            SELECT   1
            FROM     broadcast_catalog
            WHERE    broadcast_id = :id
        )
    """),
        params,
    )

    fields = ""
    if op != "d":
        row = payload["after"]
        params.update(
            route_key=row["route_key"],
            title=row["title"],
            broadcast_type=row.get("broadcast_type", "live"),
            category_id=row.get("category_id"),
            started_at=_timestamp(row.get("started_at")),
            ended_at=_timestamp(row.get("ended_at")),
            final_like_count=row.get("final_like_count") or 0,
        )
        fields = """
               , route_key        = :route_key
               , title            = :title
               , broadcast_type   = :broadcast_type
               , category_id      = :category_id
               , started_at       = :started_at
               , ended_at         = :ended_at
               , final_like_count = :final_like_count"""
    params["deleted"] = int(op == "d")
    sql = f"""
        UPDATE   broadcast_catalog
        SET      source_partition = :partition
               , source_offset    = :offset
               , is_deleted       = :deleted{fields}
        WHERE    broadcast_id     = :id
        AND      (source_partition <> :partition OR source_offset < :offset)
    """
    return conn.execute(text(sql), params).rowcount == 1


def _decode(data: bytes | None) -> dict | int | None:
    if data is None:
        return None
    value = json.loads(data)
    return value.get("payload", value) if isinstance(value, dict) else value


def run_consumer() -> None:
    settings = Settings()
    database = Database(settings)
    consumer = KafkaConsumer(
        settings.kafka_broadcast_topic,
        bootstrap_servers=settings.kafka_bootstrap_servers.split(","),
        group_id=settings.kafka_broadcast_group_id,
        enable_auto_commit=False,
        auto_offset_reset="earliest",
        key_deserializer=_decode,
        value_deserializer=_decode,
    )
    try:
        for message in consumer:
            key = message.key
            if isinstance(key, dict):
                key = key.get("id", key.get("broadcast_id"))
            with database.get_engine().begin() as conn:
                apply_broadcast_event(
                    conn, int(key), message.value, message.partition, message.offset
                )
            # DB 커밋 후 처리한 파티션의 다음 위치만 기록합니다.
            tp = TopicPartition(message.topic, message.partition)
            consumer.commit({tp: OffsetAndMetadata(message.offset + 1, "")})
    except Exception:
        logger.exception("방송 조회본 동기화 실패")
        raise
    finally:
        consumer.close()
        database.dispose()


if __name__ == "__main__":
    run_consumer()
