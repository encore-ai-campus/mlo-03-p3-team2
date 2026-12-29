import json
import re
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from kafka import TopicPartition
from sqlalchemy import text

from live.sync.product_catalog import _decode, apply_product_event, run_consumer


def test_live_connector_routes() -> None:
    path = Path(__file__).parents[1] / "sync/connector.example.json"
    connector = json.loads(path.read_text(encoding="utf8"))
    assert connector["name"] == "enshora-live-mariadb-source"
    config = connector["config"]
    routes = {
        "broadcasts": "broadcast",
        "broadcast_products": "broadcast-product",
        "broadcast_likes": "like",
        "chat_messages": "chat",
        "studio_sessions": "studio-session",
    }
    assert config["database.include.list"] == "enshora_live"
    assert set(config["table.include.list"].split(",")) == {
        f"enshora_live[.]{table}" for table in routes
    }
    for table, topic in routes.items():
        prefix = f"transforms.{table}."
        source = f"{config['topic.prefix']}.enshora_live.{table}"
        assert re.fullmatch(config[prefix + "topic.regex"], source)
        assert config[prefix + "topic.replacement"] == f"enshora.live.{topic}.v1"
        assert config[prefix + "key.enforce.uniqueness"] == "false"


def test_separate_database(client: TestClient) -> None:
    with client.app.state.database.connect() as conn:
        tables = set(
            conn.execute(
                text("SELECT name FROM sqlite_master WHERE type='table'")
            ).scalars()
        )
        assert len(tables) == 10
        assert not tables.intersection({"users", "products", "channels", "categories"})
        assert not conn.exec_driver_sql("PRAGMA foreign_key_check").all()
        assert (
            conn.execute(text("SELECT COUNT(*) FROM broadcast_products")).scalar() == 82
        )


@pytest.mark.parametrize("deletion", [{"op": "d"}, None])
def test_sync(client: TestClient, deletion: dict | None) -> None:
    url = "/api/live/broadcasts/102"
    product = client.get(url).json()["representative_product"]
    key = product["id"]
    event = {"op": "u", "after": dict(product, name="새 이름")}
    db = client.app.state.database
    with db.connect() as conn:
        assert apply_product_event(conn, key, event, 0, 3)
        assert not apply_product_event(conn, key, event, 0, 3)
        assert not apply_product_event(conn, key, {"op": "c", "after": product}, 0, 2)
    assert client.get(url).json()["representative_product"]["name"] == "새 이름"
    with db.connect() as conn:
        assert apply_product_event(conn, key, deletion, 0, 5)
        assert not apply_product_event(conn, key, event, 0, 4)
        assert conn.execute(
            text(
                "SELECT is_deleted, source_offset FROM product_catalog WHERE id = :id"
            ),
            {"id": key},
        ).one() == (1, 5)
    data = client.get(url).json()
    assert data["representative_product"] is None
    assert all(row["id"] != key for row in data["products"])
    with db.connect() as conn:
        assert apply_product_event(conn, key, {"op": "c", "after": product}, 0, 6)
    assert client.get(url).json()["representative_product"] == product


@pytest.mark.parametrize("missing", [True, False])
def test_sync_without_channel(client: TestClient, missing: bool) -> None:
    url = "/api/live/broadcasts/102"
    before = client.get(url).json()
    product = before["representative_product"]
    after = product | {"channel_id": None}
    if missing:
        del after["channel_id"]
    with client.app.state.database.connect() as conn:
        event = {"op": "u", "after": after}
        assert apply_product_event(conn, product["id"], event, 0, 3)
    data = client.get(url).json()
    assert data["representative_product"] == product | {"channel_id": None}
    assert [p["id"] for p in data["products"]] == [p["id"] for p in before["products"]]
    assert data["channel"] == before["channel"]


def test_tombstone_first(client: TestClient) -> None:
    with client.app.state.database.connect() as conn:
        assert apply_product_event(conn, 99999, None, 1, 7)
        assert not apply_product_event(conn, 99999, {"op": "d"}, 1, 6)
        with pytest.raises(ValueError, match="파티션"):
            apply_product_event(conn, 99999, None, 0, 1)


def test_decode() -> None:
    assert _decode(b'{"payload":{"id":1}}') == {"id": 1}
    assert _decode(b'{"id":2}') == {"id": 2}
    assert _decode(None) is None


@pytest.mark.parametrize("fail", [True, False])
def test_commit_order(fail: bool) -> None:
    actions = []
    with (
        patch("live.sync.product_catalog.Settings") as settings,
        patch("live.sync.product_catalog.KafkaConsumer") as kafka,
        patch("live.sync.product_catalog.Database") as db,
        patch("live.sync.product_catalog.apply_product_event") as apply,
    ):
        settings.return_value.get_database_url.return_value.database = "enshora_live"
        consumer = kafka.return_value
        consumer.__iter__.return_value = [
            MagicMock(
                topic="products", key={"id": 1}, value=None, partition=1, offset=5
            )
        ]
        transaction = db.return_value.get_engine.return_value.begin.return_value

        def finish(*args: object) -> None:
            actions.append("db")
            if fail:
                raise RuntimeError("커밋 실패")

        transaction.__exit__.side_effect = finish
        consumer.commit.side_effect = lambda offsets: actions.append("offset")
        if fail:
            with pytest.raises(RuntimeError, match="커밋 실패"):
                run_consumer()
            consumer.commit.assert_not_called()
        else:
            run_consumer()
            assert actions == ["db", "offset"]
            offsets = consumer.commit.call_args.args[0]
            assert offsets[TopicPartition("products", 1)].offset == 6
        apply.assert_called_once_with(transaction.__enter__.return_value, 1, None, 1, 5)
        assert kafka.call_args.kwargs["enable_auto_commit"] is False
        consumer.close.assert_called_once()
