from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from kafka import TopicPartition
from kafka.structs import OffsetAndMetadata
from sqlalchemy import create_engine, text

from video.sync.broadcast_catalog import apply_broadcast_event, run_consumer


@pytest.mark.parametrize("op", ["c", "r"])
@pytest.mark.parametrize(
    "delete", [{"op": "d", "before": {"id": 1}, "after": None}, None]
)
def test_sync(schema: str, op: str, delete: dict | None) -> None:
    with create_engine("sqlite://").begin() as conn:
        for statement in schema.strip().rstrip(";").split(";"):
            conn.execute(text(statement))
        row = {"id": 1, "route_key": "live", "title": "처음"}
        event = {"op": op, "after": row}
        update = {"op": "u", "before": row, "after": dict(row, title="수정")}
        query = text(
            "SELECT title, is_deleted, source_offset FROM broadcast_catalog WHERE broadcast_id = 1"
        )
        assert apply_broadcast_event(conn, 1, event, 0, 1)
        assert conn.execute(query).one() == ("처음", 0, 1)
        assert apply_broadcast_event(conn, 1, update, 0, 3)
        assert not apply_broadcast_event(conn, 1, event, 0, 3)
        assert not apply_broadcast_event(conn, 1, event, 0, 2)
        assert conn.execute(query).one() == ("수정", 0, 3)
        assert apply_broadcast_event(conn, 1, delete, 0, 5)
        assert not apply_broadcast_event(conn, 1, update, 0, 4)
        assert conn.execute(query).one() == ("수정", 1, 5)
        assert apply_broadcast_event(conn, 2, None, 0, 7)
        assert not apply_broadcast_event(conn, 2, event, 0, 6)
        assert apply_broadcast_event(conn, 1, event, 1, 0)


def test_channel_variants_commit_after_projection(schema: str, tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'video.db'}")
    with engine.begin() as conn:
        for statement in schema.strip().rstrip(";").split(";"):
            conn.execute(text(statement))
        assert all(
            column[1] != "channel_id"
            for column in conn.exec_driver_sql("PRAGMA table_info(broadcast_catalog)")
        )

    topic = "local-broadcast"
    consumer = MagicMock()
    consumer.__iter__.return_value = [
        SimpleNamespace(
            key={"id": 1},
            value={"op": "u", "after": dict(row, route_key="live", title=title)},
            topic=topic,
            partition=0,
            offset=offset,
        )
        for offset, (row, title) in enumerate(
            [({"channel_id": 7}, "기존"), ({"channel_id": None}, "NULL"), ({}, "누락")]
        )
    ]
    committed = []

    def record_commit(offsets: dict[TopicPartition, OffsetAndMetadata]) -> None:
        with engine.connect() as conn:
            row = conn.execute(
                text("SELECT title, source_offset FROM broadcast_catalog")
            ).one()
        committed.append((*row, offsets[TopicPartition(topic, 0)].offset))

    consumer.commit.side_effect = record_commit
    with (
        patch("video.sync.broadcast_catalog.KafkaConsumer", return_value=consumer),
        patch("video.sync.broadcast_catalog.Database") as db,
    ):
        db.return_value.get_engine.return_value = engine
        run_consumer()

    assert committed == [("기존", 0, 1), ("NULL", 1, 2), ("누락", 2, 3)]
    engine.dispose()


def test_failed_commit() -> None:
    consumer = MagicMock()
    consumer.__iter__.return_value = [
        MagicMock(key={"id": 1}, value=None, partition=0, offset=5)
    ]
    with (
        patch("video.sync.broadcast_catalog.KafkaConsumer", return_value=consumer),
        patch("video.sync.broadcast_catalog.Database") as db,
    ):
        transaction = db.return_value.get_engine.return_value.begin.return_value
        transaction.__exit__.side_effect = RuntimeError("커밋 실패")
        with pytest.raises(RuntimeError, match="커밋 실패"):
            run_consumer()
        consumer.commit.assert_not_called()
