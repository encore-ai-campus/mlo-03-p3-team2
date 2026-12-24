from pathlib import Path
from typing import cast

from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import text

from app.core.config import Settings
from app.core.security import create_access_token
from app.db.connection import Database
from live.main import PORT, create_app


def make_app(tmp_path: Path, *, auth_key: bool = False):
    settings = Settings(
        _env_file=None,
        database_url=SecretStr(f"sqlite:///{(tmp_path / 'live.db').as_posix()}"),
        live_db_name="enshora_live",
        auth_secret_key=(
            SecretStr("live-chat-test-key-long-enough-for-hs256") if auth_key else None
        ),
    )
    app = create_app(settings)
    database = cast(Database, app.state.database)
    with database.get_engine().begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE live_broadcasts ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "broadcast_key TEXT NOT NULL UNIQUE, title TEXT NOT NULL, "
                "status TEXT NOT NULL, scheduled_at DATETIME, started_at DATETIME, "
                "ended_at DATETIME, created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, "
                "updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP)"
            )
        )
    return app, settings


def test_live_api_persists_broadcast_lifecycle_and_uses_live_database(
    tmp_path: Path,
) -> None:
    app, _ = make_app(tmp_path)
    database = cast(Database, app.state.database)
    assert PORT == 8300

    with TestClient(app) as client:
        assert client.get("/health").json()["service"] == "live"
        created = client.post("/api/live/broadcasts", json={"title": "신규 방송"})
        assert created.status_code == 201
        broadcast = created.json()
        with database.connect() as connection:
            row = (
                connection.execute(
                    text(
                        "SELECT status, broadcast_key FROM live_broadcasts WHERE id = :id"
                    ),
                    {"id": broadcast["id"]},
                )
                .mappings()
                .one()
            )
        assert row["status"] == "pending"
        assert row["broadcast_key"].startswith("live-")

        with client.websocket_connect(
            f"/api/live/broadcasts/{broadcast['id']}/signaling",
            headers={"origin": "https://testserver"},
        ) as publisher:
            publisher.send_json(
                {"role": "publisher", "publisher_key": broadcast["publisher_key"]}
            )
            assert publisher.receive_json() == {"type": "publishing"}
            assert (
                client.get("/api/live/broadcasts").json()["items"][0]["id"]
                == (broadcast["id"])
            )
            with database.connect() as connection:
                status = connection.execute(
                    text("SELECT status FROM live_broadcasts WHERE id = :id"),
                    {"id": broadcast["id"]},
                ).scalar_one()
            assert status == "live"

        with database.connect() as connection:
            status = connection.execute(
                text("SELECT status FROM live_broadcasts WHERE id = :id"),
                {"id": broadcast["id"]},
            ).scalar_one()
        assert status == "ended"
        assert client.get("/api/live/broadcasts").json() == {"items": []}


def test_live_chat_checks_signed_token_without_user_database(tmp_path: Path) -> None:
    app, settings = make_app(tmp_path, auth_key=True)
    token = create_access_token(7, "user", settings)
    with (
        TestClient(app) as client,
        client.websocket_connect("/api/live/broadcasts/market/chat") as chat,
    ):
        chat.send_json({"access_token": token})
        assert chat.receive_json() == {"type": "ready", "can_send": True}
        chat.send_json({"body": "안녕하세요"})
        assert chat.receive_json() == {
            "type": "message",
            "login_id": "7",
            "body": "안녕하세요",
        }
