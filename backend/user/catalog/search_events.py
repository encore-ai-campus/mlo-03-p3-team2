import json
import logging
from datetime import UTC, datetime
from threading import Lock

from kafka import KafkaProducer
from kafka.errors import KafkaError

from user.config import Settings
from user.errors import AppError

from .schemas import SearchEventInput

SEARCH_EVENT_TOPIC = "enshora.catalog.search-event.v1"
logger = logging.getLogger(__name__)


class SearchEventPublisher:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.producer: KafkaProducer | None = None
        self.lock = Lock()

    def get_producer(self) -> KafkaProducer:
        with self.lock:
            if self.producer is None:
                self.producer = KafkaProducer(
                    bootstrap_servers=self.settings.kafka_bootstrap_servers,
                    acks="all",
                    retries=2,
                    api_version_auto_timeout_ms=500,
                    max_block_ms=1000,
                    request_timeout_ms=2000,
                )
            return self.producer

    def publish(self, event: SearchEventInput) -> None:
        if not self.settings.search_events_enabled:
            return

        event_id = str(event.event_id)
        payload = {
            "event_id": event_id,
            "keyword": event.keyword,
            "received_at": datetime.now(UTC).isoformat(),
        }
        try:
            self.get_producer().send(
                SEARCH_EVENT_TOPIC,
                key=event_id.encode(),
                value=json.dumps(payload, ensure_ascii=False).encode(),
            ).get(timeout=3)
        except KafkaError as error:
            logger.warning("검색 이벤트 발행 실패 (%s)", type(error).__name__)
            raise AppError(
                503, "SEARCH_EVENT_UNAVAILABLE", "검색 이벤트를 기록하지 못했어요."
            ) from error

    def close(self) -> None:
        if self.producer is not None:
            self.producer.close(timeout=1)
