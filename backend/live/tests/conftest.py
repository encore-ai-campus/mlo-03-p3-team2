import re
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from sqlite3 import Connection

import jwt
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import event

from live.application import create_app
from live.config import Settings

SQL = Path(__file__).parents[2] / "user" / "sql"
DDL = (SQL / "001_schema.sql").read_text(encoding="utf8")
SEED = (SQL / "002_demo_seed.sql").read_text(encoding="utf8")


def load_sqlite(db: Connection) -> None:
    # 실제 스키마의 외래 키, 유일성, CHECK 제약을 유지합니다.
    schema = DDL.replace(
        "BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY", "INTEGER PRIMARY KEY"
    )
    schema = schema.replace(" ON UPDATE CURRENT_TIMESTAMP(6)", "").replace(
        "CURRENT_TIMESTAMP(6)", "CURRENT_TIMESTAMP"
    )
    schema = schema.replace("CHAR_LENGTH", "length")
    schema = re.sub(r",\n    KEY ix_[^\n,]+ \([^)]*\)", "", schema)
    schema = re.sub(r"UNIQUE KEY (\w+)", r"CONSTRAINT \1 UNIQUE", schema)
    schema = re.sub(r" ENGINE=InnoDB[^;]+", "", schema)
    db.executescript(
        "PRAGMA foreign_keys=ON;\n"
        + schema
        + SEED.split("START TRANSACTION;")[1].replace("COMMIT;", "")
    )


def sqlite_sql(
    conn: object,
    cursor: object,
    statement: str,
    params: object,
    context: object,
    many: bool,
) -> tuple[str, object]:
    sql = statement.replace("ON DUPLICATE KEY UPDATE", "ON CONFLICT DO UPDATE SET")
    sql = sql.replace("GREATEST(", "max(")
    return sql.replace("CURRENT_TIMESTAMP(6)", "CURRENT_TIMESTAMP"), params


KEY = "test-only-" * 5


@pytest.fixture
def client() -> Iterator[TestClient]:
    settings = Settings(
        _env_file=None,
        database_url=SecretStr("sqlite://"),
        db_read_only=False,
        auth_secret_key=SecretStr(KEY),
    )
    with TestClient(create_app(settings)) as api:
        engine = api.app.state.database.get_engine()
        event.listen(engine, "before_cursor_execute", sqlite_sql, retval=True)
        with engine.begin() as conn:
            load_sqlite(conn.connection.driver_connection)
            conn.exec_driver_sql(
                "INSERT INTO users (id, login_id, email, password_hash) VALUES (1, 'reader', 'reader@example.org', 'unused')"
            )
        yield api


@pytest.fixture
def token(client: TestClient) -> str:
    settings = client.app.state.settings
    now = datetime.now(UTC)
    return jwt.encode(
        {
            "sub": "1",
            "role": "user",
            "iat": now,
            "exp": now + timedelta(minutes=30),
            "aud": settings.auth_token_audience,
            "iss": settings.auth_token_issuer,
        },
        KEY,
        algorithm="HS256",
    )
