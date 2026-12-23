import json
import logging
import os
from typing import Any

from confluent_kafka import Consumer, KafkaException, Message
from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.errors import PyMongoError
from pymongo.write_concern import WriteConcern

logger = logging.getLogger(__name__)


def save_product(message: Message, products: Collection[dict[str, Any]]) -> None:
    payload = message.value()
    if payload is None:
        raise ValueError("메시지 본문이 비어 있습니다.")

    event = json.loads(payload)
    if not isinstance(event, dict) or event.get("op") not in ("c", "u"):
        raise ValueError("상품 등록·수정 이벤트가 필요합니다.")

    product = event.get("after")
    if not isinstance(product, dict) or type(product.get("id")) is not int:
        raise ValueError("after.id는 정수여야 합니다.")

    product_id = product["id"]
    result = products.replace_one(
        {"_id": product_id}, {**product, "_id": product_id}, upsert=True
    )
    if not result.acknowledged:
        raise RuntimeError("MongoDB 쓰기 응답을 확인할 수 없습니다.")


def consume(
    consumer: Consumer, topic: str, products: Collection[dict[str, Any]]
) -> int:
    consumer.subscribe([topic])
    logger.info("상품 이벤트 구독 시작. topic=%s", topic)

    while True:
        message = consumer.poll(timeout=1.0)
        if message is None:
            continue
        if error := message.error():
            raise KafkaException(error)

        try:
            save_product(message, products)
            committed = consumer.commit(message=message, asynchronous=False)
            if not committed or any(
                position.error is not None for position in committed
            ):
                raise RuntimeError("Kafka 오프셋 커밋을 확인할 수 없습니다.")
        except (ValueError, PyMongoError, KafkaException, RuntimeError) as exc:
            # 다음 메시지를 처리하면 실패한 오프셋을 건너뛸 수 있으므로 여기서 종료합니다.
            logger.error(
                "상품 이벤트 처리 실패. topic=%s partition=%s offset=%s error_type=%s",
                message.topic(),
                message.partition(),
                message.offset(),
                type(exc).__name__,
            )
            return 1


def main() -> int:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    mongodb_uri = os.environ.get("MONGODB_URI")
    bootstrap_servers = os.environ.get("KAFKA_BOOTSTRAP_SERVERS")
    if not mongodb_uri or not bootstrap_servers:
        logger.error("MONGODB_URI와 KAFKA_BOOTSTRAP_SERVERS를 설정하세요.")
        return 1

    topic = os.environ.get("KAFKA_PRODUCT_TOPIC", "product-events")
    group_id = os.environ.get("KAFKA_CONSUMER_GROUP_ID", "enshora-products-mongodb")
    database = os.environ.get("MONGODB_DATABASE", "enshora")
    collection = os.environ.get("MONGODB_COLLECTION", "products")

    client: MongoClient[dict[str, Any]]
    try:
        with MongoClient(mongodb_uri, timeoutMS=10_000) as client:
            products: Collection[dict[str, Any]] = client[database].get_collection(
                collection, write_concern=WriteConcern(w="majority")
            )
            consumer = Consumer(
                {
                    "bootstrap.servers": bootstrap_servers,
                    "group.id": group_id,
                    "auto.offset.reset": "earliest",
                    "enable.auto.commit": False,
                    "enable.auto.offset.store": False,
                }
            )
            try:
                return consume(consumer, topic, products)
            finally:
                consumer.close()
    except KeyboardInterrupt:
        return 0
    except (KafkaException, PyMongoError, ValueError) as exc:
        logger.error("컨슈머 실행 실패. error_type=%s", type(exc).__name__)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
