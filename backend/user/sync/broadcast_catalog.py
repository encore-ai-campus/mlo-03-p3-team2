import json
import logging

from sqlalchemy import Connection, text

from user.config import Settings
from user.db import Database

BROADCAST_TOPIC = "enshora.live.broadcast.v1"
LINK_TOPIC = "enshora.live.broadcast-product.v1"
TABLE_FIELDS = {
    BROADCAST_TOPIC: ("broadcast_catalog", ("route_key", "title")),
    LINK_TOPIC: ("broadcast_product_catalog", ("broadcast_id", "product_id")),
}
LOGGER = logging.getLogger(__name__)


def apply_event(
    conn: Connection, topic: str, payload: dict | None, partition: int, offset: int
) -> bool:
    # 연결 토픽의 tombstone 키는 행 ID가 아닌 방송 ID다. 삭제는 before.id로 처리한다.
    if payload is None:
        return False
    op = payload["op"]
    if op not in ("r", "c", "u", "d"):
        raise ValueError("지원하지 않는 방송 조회본 이벤트입니다.")
    table, fields = TABLE_FIELDS[topic]
    row = payload["before"] if op == "d" else payload["after"]
    values = {
        "id": row["id"],
        "partition": partition,
        "offset": offset,
        "deleted": op == "d",
    }
    # 테이블명과 컬럼명은 고정된 TABLE_FIELDS에서만 선택한다.
    if conn.dialect.name == "sqlite":
        insert = f"""
            INSERT INTO {table} (id, source_partition, source_offset, is_deleted)
            VALUES      (:id, :partition, -1, :deleted)
            ON CONFLICT(id) DO NOTHING
        """
    else:
        insert = f"""
            INSERT INTO {table} (id, source_partition, source_offset, is_deleted)
            VALUES      (:id, :partition, -1, :deleted)
            ON DUPLICATE KEY UPDATE id = :id
        """
    conn.execute(text(insert), values)
    assignments = ""
    if op != "d":
        values.update({field: row[field] for field in fields})
        assignments = "".join(
            f"\n               , {field} = :{field}" for field in fields
        )
    sql = f"""
        UPDATE   {table}
        SET      source_partition = :partition
               , source_offset    = :offset
               , is_deleted       = :deleted{assignments}
        WHERE    id               = :id
        AND      (source_partition = :partition OR source_partition IS NULL)
        AND      source_offset    < :offset
    """
    if conn.execute(text(sql), values).rowcount:
        return True
    saved_partition = conn.execute(
        text(f"SELECT source_partition FROM {table} WHERE id = :id"), values
    ).scalar_one()
    if saved_partition != partition:
        raise ValueError("방송 조회본 파티션이 변경되어 재동기화가 필요합니다.")
    return False


def decode(data: bytes | None) -> dict | None:
    if data is None:
        return None
    record = json.loads(data)
    return record.get("payload", record) if record is not None else None


def run_consumer() -> None:
    from kafka import KafkaConsumer, TopicPartition
    from kafka.structs import OffsetAndMetadata

    settings = Settings()
    if settings.get_database_url().database != "enshora_user":
        raise ValueError("방송 조회본의 대상은 enshora_user입니다.")
    database = Database(settings)
    consumer = KafkaConsumer(
        *TABLE_FIELDS,
        bootstrap_servers=settings.kafka_bootstrap_servers.split(","),
        group_id=settings.kafka_broadcast_group_id,
        enable_auto_commit=False,
        auto_offset_reset="earliest",
        value_deserializer=decode,
    )
    try:
        for message in consumer:
            with database.get_engine().begin() as conn:
                apply_event(
                    conn,
                    message.topic,
                    message.value,
                    message.partition,
                    message.offset,
                )
            partition = TopicPartition(message.topic, message.partition)
            consumer.commit({partition: OffsetAndMetadata(message.offset + 1, "")})
    except Exception:
        LOGGER.exception("방송 조회본 동기화 실패")
        raise
    finally:
        consumer.close()
        database.dispose()


if __name__ == "__main__":
    run_consumer()
