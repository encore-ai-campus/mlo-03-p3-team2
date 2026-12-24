from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import SecretStr
from sqlalchemy import text

from app.core.config import Settings
from app.db.connection import Database
from app.live.events import BroadcastCreatedEvent, BroadcastEventConsumer


@pytest.mark.parametrize("projection", ["user", "video"])
def test_broadcast_event_updates_local_projection_idempotently(
    projection: str, tmp_path: Path
) -> None:
    settings = Settings(
        _env_file=None,
        database_url=SecretStr(
            f"sqlite:///{(tmp_path / f'{projection}.db').as_posix()}"
        ),
    )
    database = Database(settings)
    with database.get_engine().begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE broadcast_catalog ("
                "id INTEGER PRIMARY KEY, broadcast_key TEXT NOT NULL UNIQUE, "
                "title TEXT NOT NULL, created_at DATETIME NOT NULL, "
                "updated_at DATETIME NOT NULL)"
            )
        )
        if projection == "user":
            connection.execute(
                text(
                    "CREATE TABLE video_search_items ("
                    "id INTEGER PRIMARY KEY AUTOINCREMENT, source_type TEXT NOT NULL, "
                    "source_id INTEGER NOT NULL, broadcast_id INTEGER NOT NULL, "
                    "title TEXT NOT NULL, playback_type TEXT NOT NULL, "
                    "created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL, "
                    "UNIQUE (source_type, source_id))"
                )
            )

    event = BroadcastCreatedEvent(
        broadcast_id=501,
        broadcast_key="live-501",
        title="신규 방송",
        created_at=datetime.now(UTC),
    )
    consumer = BroadcastEventConsumer(settings, database, projection)  # type: ignore[arg-type]
    consumer.apply(event)
    consumer.apply(event)

    with database.connect() as connection:
        assert (
            connection.execute(
                text("SELECT COUNT(*) FROM broadcast_catalog WHERE id = 501")
            ).scalar_one()
            == 1
        )
        assert (
            connection.execute(
                text("SELECT title FROM broadcast_catalog WHERE id = 501")
            ).scalar_one()
            == "신규 방송"
        )
        if projection == "user":
            row = connection.execute(
                text(
                    "SELECT source_type, source_id, playback_type "
                    "FROM video_search_items"
                )
            ).one()
            assert tuple(row) == ("live_broadcast", 501, "live")
