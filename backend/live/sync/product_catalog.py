import json
import logging

from kafka import KafkaConsumer, TopicPartition
from kafka.structs import OffsetAndMetadata
from sqlalchemy import Connection, text

from live.config import Settings
from live.db import Database

logger = logging.getLogger(__name__)


def apply_product_event(
    conn: Connection,
    product_id: int,
    payload: dict | None,
    partition: int,
    offset: int,
) -> bool:
    op = "d" if payload is None else payload["op"]
    if op not in ("r", "c", "u", "d"):
        raise ValueError("지원하지 않는 상품 이벤트입니다.")

    params = {"id": product_id, "partition": partition, "offset": offset}
    # 삭제가 처음 도착한 경우에도 위치를 남겨 이전 값의 복원을 막는다.
    conn.execute(
        text("""
            INSERT INTO product_catalog (id, source_partition)
            SELECT      :id, :partition
            WHERE       NOT EXISTS (SELECT 1 FROM product_catalog WHERE id = :id)
        """),
        params,
    )
    params["deleted"] = op == "d"
    fields = ""
    if op != "d":
        row = payload["after"]
        if row["id"] != product_id:
            raise ValueError("상품 키와 본문 ID가 다릅니다.")
        params.update(
            product_key=row["product_key"],
            channel_id=row.get("channel_id"),
            name=row["name"],
            image_url=row["image_url"],
            list_price=row["list_price"],
            discount_rate=row["discount_rate"],
            stock_qty=row["stock_qty"],
            is_free_shipping=row["is_free_shipping"],
        )
        fields = """
               , product_key      = :product_key
               , channel_id       = :channel_id
               , name             = :name
               , image_url        = :image_url
               , list_price       = :list_price
               , discount_rate    = :discount_rate
               , stock_qty        = :stock_qty
               , is_free_shipping = :is_free_shipping"""
    sql = f"""
        UPDATE   product_catalog
        SET      source_offset    = :offset
               , is_deleted       = :deleted{fields}
        WHERE    id               = :id
        AND      source_partition = :partition
        AND      source_offset    < :offset
    """
    if conn.execute(text(sql), params).rowcount:
        return True
    # 파티션 간 오프셋은 비교할 수 없으므로 재배치 시 재동기화한다.
    saved = conn.execute(
        text("SELECT source_partition FROM product_catalog WHERE id = :id"), params
    ).scalar_one()
    if saved != partition:
        raise ValueError("상품 파티션이 변경되어 조회본 재구축이 필요합니다.")
    return False


def _decode(data: bytes | None) -> dict | int | None:
    if data is None:
        return None
    value = json.loads(data)
    return value.get("payload", value) if isinstance(value, dict) else value


def run_consumer() -> None:
    settings = Settings()
    if settings.get_database_url().database != "enshora_live":
        raise ValueError("상품 동기화 대상은 enshora_live입니다.")
    database = Database(settings)
    consumer = KafkaConsumer(
        settings.kafka_product_topic,
        bootstrap_servers=settings.kafka_bootstrap_servers.split(","),
        group_id=settings.kafka_product_group_id,
        enable_auto_commit=False,
        auto_offset_reset="earliest",
        key_deserializer=_decode,
        value_deserializer=_decode,
    )
    try:
        for message in consumer:
            key = message.key
            if isinstance(key, dict):
                key = key.get("id", key.get("product_id"))
            with database.get_engine().begin() as conn:
                apply_product_event(
                    conn, int(key), message.value, message.partition, message.offset
                )
            # DB 커밋 후 처리한 파티션의 다음 위치만 기록합니다.
            tp = TopicPartition(message.topic, message.partition)
            consumer.commit({tp: OffsetAndMetadata(message.offset + 1, "")})
    except Exception:
        logger.exception("상품 조회본 동기화 실패")
        raise
    finally:
        consumer.close()
        database.dispose()


if __name__ == "__main__":
    run_consumer()
