from pathlib import Path
from typing import cast

from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import text

from app.core.config import Settings
from app.core.security import create_access_token
from app.db.connection import Database
from app.main import create_app


def test_live_chat_uses_registered_login_id_without_chat_tables(tmp_path: Path) -> None:
    settings = Settings(
        database_url=SecretStr(f"sqlite:///{(tmp_path / 'users.db').as_posix()}"),
        auth_secret_key=SecretStr("chat-integration-test-key-for-local-use-only"),
        _env_file=None,
    )
    app = create_app(settings)
    database = cast(Database, app.state.database)
    with database.get_engine().begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE users (id INTEGER PRIMARY KEY, login_id TEXT, email TEXT, "
                "password_hash TEXT, role TEXT, is_active BOOLEAN, "
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP, "
                "updated_at DATETIME DEFAULT CURRENT_TIMESTAMP)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO users (id, login_id, email, password_hash, role, is_active) "
                "VALUES (7, 'viewer', 'viewer@example.com', 'unused', 'user', 1)"
            )
        )
    token = create_access_token(7, "user", settings)
    url = "/api/live/broadcasts/103/chat"
    with TestClient(app) as client:
        with (
            client.websocket_connect(url) as guest,
            client.websocket_connect(url) as viewer,
        ):
            guest.send_json({})
            assert guest.receive_json() == {
                "type": "ready",
                "can_send": False,
            }
            viewer.send_json({"access_token": token})
            assert viewer.receive_json()["can_send"] is True
            viewer.send_json({"body": " 안녕하세요 "})
            message = {
                "type": "message",
                "login_id": "viewer",
                "body": "안녕하세요",
            }
            assert viewer.receive_json() == message
            assert guest.receive_json() == message
            guest.send_json({"body": "비로그인 전송"})
            assert guest.receive()["code"] == 4401
            viewer.send_json({"login_id": "impersonator", "body": "작성자 위조"})
            assert viewer.receive()["code"] == 1008

        with client.websocket_connect(url) as reconnect:
            reconnect.send_json({"access_token": token})
            assert reconnect.receive_json() == {"type": "ready", "can_send": True}

        with client.websocket_connect("/api/live/broadcasts/104/chat") as other_room:
            other_room.send_json({})
            assert other_room.receive_json() == {"type": "ready", "can_send": False}

        with client.websocket_connect(url) as denied:
            denied.send_json({"access_token": "invalid"})
            assert denied.receive()["code"] == 4401
