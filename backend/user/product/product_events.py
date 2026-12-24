import logging
from threading import Lock

from confluent_kafka import KafkaError, KafkaException, Message, Producer

from app.core.config import Settings
from user.product.schemas import ProductEvent

logger = logging.getLogger(__name__)

DELIVERY_TIMEOUT_MS = 5_000
FLUSH_TIMEOUT_SECONDS = 6


class ProductEventPublisher:
    """DB 커밋 후 상품 이벤트를 발행합니다. 실패해도 저장 결과는 되돌리지 않습니다."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._producer: Producer | None = None
        self._lock = Lock()

    def _get_producer(self, bootstrap_servers: str) -> Producer:
        with self._lock:
            if self._producer is None:
                self._producer = Producer(
                    {
                        "bootstrap.servers": bootstrap_servers,
                        "client.id": f"enshora-api-{self.settings.deployment_color}",
                        "enable.idempotence": True,
                        "message.timeout.ms": DELIVERY_TIMEOUT_MS,
                    }
                )
            return self._producer

    def publish(self, event: ProductEvent) -> None:
        product_id = event.after.id
        bootstrap_servers = self.settings.kafka_bootstrap_servers
        if not bootstrap_servers:
            logger.warning(
                "Kafka 설정이 없어 상품 이벤트를 발행하지 않았습니다. product_id=%s op=%s",
                product_id,
                event.op,
            )
            return

        def on_delivery(error: KafkaError | None, message: Message) -> None:
            if error is not None:
                logger.error(
                    "상품 이벤트 발행 실패: product_id=%s op=%s error=%s",
                    product_id,
                    event.op,
                    error,
                )

        try:
            producer = self._get_producer(bootstrap_servers)
            # 같은 상품의 이벤트는 같은 키로 보내 한 파티션에 모읍니다.
            producer.produce(
                self.settings.kafka_product_topic,
                key=str(product_id).encode(),
                value=event.model_dump_json().encode(),
                on_delivery=on_delivery,
            )
            # 전송 결과를 받을 때까지 기다리며, Kafka 장애 시 약 5초 뒤 실패로 기록합니다.
            producer.flush(FLUSH_TIMEOUT_SECONDS)
        except (BufferError, KafkaException):
            logger.exception(
                "상품 이벤트 발행 실패: product_id=%s op=%s", product_id, event.op
            )

    def close(self) -> None:
        with self._lock:
            if self._producer is not None:
                self._producer.flush(FLUSH_TIMEOUT_SECONDS)
                self._producer = None
