import logging
from datetime import datetime
from threading import Event, Lock, Thread
from typing import Literal

from confluent_kafka import Consumer, KafkaError, KafkaException, Message, Producer
from pydantic import BaseModel
from sqlalchemy import Connection, text

from app.core.config import Settings
from app.db.connection import Database
from app.live.broadcast_service import LiveBroadcast

logger = logging.getLogger(__name__)


class BroadcastCreatedEvent(BaseModel):
    event_type: Literal["broadcast.created"] = "broadcast.created"
    broadcast_id: int
    broadcast_key: str
    title: str
    created_at: datetime


class BroadcastEventPublisher:
    """방송 DB 커밋 뒤 Kafka에 이벤트를 발행합니다."""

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
                        "client.id": f"enshora-live-{self.settings.deployment_color}",
                        "enable.idempotence": True,
                        "message.timeout.ms": 5_000,
                    }
                )
            return self._producer

    def publish(self, broadcast: LiveBroadcast) -> None:
        bootstrap_servers = self.settings.kafka_bootstrap_servers
        if not bootstrap_servers:
            logger.warning(
                "Kafka 설정이 없어 방송 조회 이벤트를 발행하지 않았습니다. "
                "broadcast_id=%s",
                broadcast.id,
            )
            return

        event = BroadcastCreatedEvent(
            broadcast_id=broadcast.id,
            broadcast_key=broadcast.broadcast_key,
            title=broadcast.title,
            created_at=broadcast.created_at,
        )

        def on_delivery(error: KafkaError | None, message: Message) -> None:
            if error is not None:
                logger.error(
                    "방송 이벤트 발행 실패: broadcast_id=%s error=%s",
                    broadcast.id,
                    error,
                )

        try:
            producer = self._get_producer(bootstrap_servers)
            producer.produce(
                self.settings.kafka_broadcast_topic,
                key=str(broadcast.id).encode(),
                value=event.model_dump_json().encode(),
                on_delivery=on_delivery,
            )
            producer.flush(6)
        except (BufferError, KafkaException):
            logger.exception("방송 이벤트 발행 실패: broadcast_id=%s", broadcast.id)

    def close(self) -> None:
        with self._lock:
            if self._producer is not None:
                self._producer.flush(6)
                self._producer = None


class BroadcastEventConsumer:
    """Kafka 방송 생성 이벤트로 서비스별 방송 조회본을 갱신합니다."""

    def __init__(
        self,
        settings: Settings,
        database: Database,
        projection: Literal["user", "video"],
    ) -> None:
        self.settings = settings
        self.database = database
        self.projection = projection
        self._stop = Event()
        self._thread: Thread | None = None

    def start(self) -> None:
        if (
            not self.settings.kafka_broadcast_consumer_enabled
            or not self.settings.kafka_bootstrap_servers
        ):
            return
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = Thread(
            target=self._consume,
            name=f"broadcast-events-{self.projection}",
            daemon=True,
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=3)
            self._thread = None

    def apply(self, event: BroadcastCreatedEvent) -> None:
        with self.database.connect() as connection:
            existing = connection.execute(
                text("SELECT id FROM broadcast_catalog WHERE id = :broadcast_id"),
                {"broadcast_id": event.broadcast_id},
            ).scalar_one_or_none()
            values = {
                "broadcast_id": event.broadcast_id,
                "broadcast_key": event.broadcast_key,
                "title": event.title,
                "created_at": event.created_at.replace(tzinfo=None),
            }
            if existing is None:
                connection.execute(
                    text(
                        "INSERT INTO broadcast_catalog "
                        "(id, broadcast_key, title, created_at, updated_at) "
                        "VALUES (:broadcast_id, :broadcast_key, :title, "
                        ":created_at, :created_at)"
                    ),
                    values,
                )
            else:
                connection.execute(
                    text(
                        "UPDATE broadcast_catalog SET broadcast_key = :broadcast_key, "
                        "title = :title, updated_at = :created_at "
                        "WHERE id = :broadcast_id"
                    ),
                    values,
                )

            if self.projection == "user":
                self._apply_user_search_item(connection, event)
            connection.commit()

    @staticmethod
    def _apply_user_search_item(
        connection: Connection, event: BroadcastCreatedEvent
    ) -> None:
        row = connection.execute(
            text(
                "SELECT id FROM video_search_items "
                "WHERE source_type = 'live_broadcast' AND source_id = :source_id"
            ),
            {"source_id": event.broadcast_id},
        ).scalar_one_or_none()
        values = {
            "source_id": event.broadcast_id,
            "broadcast_id": event.broadcast_id,
            "title": event.title,
            "created_at": event.created_at.replace(tzinfo=None),
        }
        if row is None:
            connection.execute(
                text(
                    "INSERT INTO video_search_items "
                    "(source_type, source_id, broadcast_id, title, playback_type, "
                    "created_at, updated_at) VALUES "
                    "('live_broadcast', :source_id, :broadcast_id, :title, 'live', "
                    ":created_at, :created_at)"
                ),
                values,
            )
        else:
            connection.execute(
                text(
                    "UPDATE video_search_items SET broadcast_id = :broadcast_id, "
                    "title = :title, updated_at = :created_at WHERE id = :id"
                ),
                {**values, "id": row},
            )

    def _consume(self) -> None:
        bootstrap_servers = self.settings.kafka_bootstrap_servers
        if not bootstrap_servers:
            return
        consumer: Consumer | None = None
        try:
            consumer = Consumer(
                {
                    "bootstrap.servers": bootstrap_servers,
                    "group.id": f"enshora-{self.projection}-broadcast-catalog",
                    "auto.offset.reset": "earliest",
                    "enable.auto.commit": False,
                }
            )
            consumer.subscribe([self.settings.kafka_broadcast_topic])
            while not self._stop.is_set():
                message = consumer.poll(1.0)
                if message is None:
                    continue
                message_error = message.error()
                if message_error is not None:
                    if message_error.code() != KafkaError._PARTITION_EOF:
                        logger.error(
                            "방송 이벤트 소비 오류: projection=%s error=%s",
                            self.projection,
                            message.error(),
                        )
                    continue
                message_value = message.value()
                if message_value is None:
                    logger.error(
                        "빈 방송 이벤트를 건너뜁니다: projection=%s",
                        self.projection,
                    )
                    consumer.commit(message=message, asynchronous=False)
                    continue
                try:
                    event = BroadcastCreatedEvent.model_validate_json(message_value)
                except Exception:
                    logger.exception(
                        "잘못된 방송 이벤트를 건너뜁니다: projection=%s",
                        self.projection,
                    )
                    consumer.commit(message=message, asynchronous=False)
                    continue
                try:
                    self.apply(event)
                    consumer.commit(message=message, asynchronous=False)
                except Exception:
                    logger.exception(
                        "방송 조회본 반영 실패: projection=%s broadcast_id=%s",
                        self.projection,
                        event.broadcast_id,
                    )
        except KafkaException:
            logger.exception(
                "방송 이벤트 소비기를 시작하지 못했습니다: %s", self.projection
            )
        finally:
            if consumer is not None:
                consumer.close()
