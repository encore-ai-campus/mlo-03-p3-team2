import json
from unittest.mock import MagicMock, Mock, call

import pytest
from confluent_kafka import Consumer, KafkaError, Message, TopicPartition
from pymongo.collection import Collection
from pymongo.errors import ConnectionFailure

from adapters.mongodb import consumer as worker
from adapters.mongodb.consumer import consume


def make_message(payload: bytes | None) -> Mock:
    message = Mock(spec=Message)
    message.error.return_value = None
    message.value.return_value = payload
    message.topic.return_value = "product-events"
    message.partition.return_value = 0
    message.offset.return_value = 7
    return message


@pytest.mark.parametrize("op", ["c", "u"])
def test_upsert_precedes_sync_commit(op: str) -> None:
    product = {"id": 42, "name": "밀키트", "description": None}
    message = make_message(json.dumps({"op": op, "after": product}).encode())
    consumer = Mock(spec=Consumer)
    products = Mock(spec=Collection)
    consumer.poll.side_effect = [None, message, KeyboardInterrupt]
    consumer.commit.return_value = [TopicPartition("product-events", 0, 8)]
    products.replace_one.return_value.acknowledged = True
    calls = Mock()
    calls.attach_mock(consumer.subscribe, "subscribe")
    calls.attach_mock(products.replace_one, "replace_one")
    calls.attach_mock(consumer.commit, "commit")

    with pytest.raises(KeyboardInterrupt):
        consume(consumer, "product-events", products)

    assert calls.mock_calls == [
        call.subscribe(["product-events"]),
        call.replace_one({"_id": 42}, {**product, "_id": 42}, upsert=True),
        call.commit(message=message, asynchronous=False),
    ]


@pytest.mark.parametrize(
    "payload",
    [
        None,
        b"{",
        b'{"op":"d","after":{"id":42}}',
        b'{"op":"c","after":null}',
        b'{"op":"u","after":{"id":true}}',
    ],
)
def test_invalid_event_exits_without_committing(payload: bytes | None) -> None:
    consumer = Mock(spec=Consumer)
    products = Mock(spec=Collection)
    consumer.poll.return_value = make_message(payload)

    assert consume(consumer, "product-events", products) == 1
    products.replace_one.assert_not_called()
    consumer.commit.assert_not_called()
    consumer.poll.assert_called_once()


@pytest.mark.parametrize("has_write_error", [True, False])
def test_unsuccessful_write_exits_without_committing(has_write_error: bool) -> None:
    consumer = Mock(spec=Consumer)
    products = Mock(spec=Collection)
    consumer.poll.return_value = make_message(b'{"op":"u","after":{"id":42}}')
    products.replace_one.return_value.acknowledged = False
    if has_write_error:
        products.replace_one.side_effect = ConnectionFailure("MongoDB 연결 끊김")

    assert consume(consumer, "product-events", products) == 1
    consumer.commit.assert_not_called()
    consumer.poll.assert_called_once()


def test_commit_partition_error_exits_before_polling_again() -> None:
    consumer = Mock(spec=Consumer)
    products = Mock(spec=Collection)
    message = make_message(b'{"op":"u","after":{"id":42}}')
    consumer.poll.return_value = message
    products.replace_one.return_value.acknowledged = True
    failed_position = Mock(spec=TopicPartition)
    failed_position.error = KafkaError(KafkaError.REBALANCE_IN_PROGRESS)
    consumer.commit.return_value = [failed_position]

    assert consume(consumer, "product-events", products) == 1
    consumer.commit.assert_called_once_with(message=message, asynchronous=False)
    consumer.poll.assert_called_once()


def test_main_starts_consumer_with_manual_offsets(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("MONGODB_URI", "mongodb://localhost:27017")
    monkeypatch.setenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
    monkeypatch.delenv("KAFKA_PRODUCT_TOPIC", raising=False)
    monkeypatch.delenv("KAFKA_CONSUMER_GROUP_ID", raising=False)
    monkeypatch.delenv("MONGODB_DATABASE", raising=False)
    monkeypatch.delenv("MONGODB_COLLECTION", raising=False)
    mongo_client = MagicMock()
    kafka_client = Mock()
    kafka_client.return_value.poll.side_effect = KeyboardInterrupt
    monkeypatch.setattr(worker, "MongoClient", mongo_client)
    monkeypatch.setattr(worker, "Consumer", kafka_client)

    assert worker.main() == 0
    kafka_client.assert_called_once_with(
        {
            "bootstrap.servers": "localhost:9092",
            "group.id": "enshora-products-mongodb",
            "auto.offset.reset": "earliest",
            "enable.auto.commit": False,
            "enable.auto.offset.store": False,
        }
    )
    kafka_client.return_value.subscribe.assert_called_once_with(["product-events"])
    kafka_client.return_value.close.assert_called_once()
