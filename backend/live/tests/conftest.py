import re
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from sqlite3 import Connection
from unittest.mock import MagicMock

import jwt
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import event, text

from live.application import create_app
from live.config import Settings
from live.sync.product_catalog import apply_product_event

SQL = Path(__file__).parents[2] / "user" / "sql"
LIVE_SQL = Path(__file__).parents[1] / "sql"
SEED = (SQL / "002_demo_seed.sql").read_text(encoding="utf8")


def sqlite_schema(directory: Path) -> str:
    # 실제 스키마의 외래 키, 유일성, CHECK 제약을 유지합니다.
    schema = (
        (directory / "001_schema.sql")
        .read_text(encoding="utf8")
        .replace(
            "BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY", "INTEGER PRIMARY KEY"
        )
    )
    schema = schema.replace(" ON UPDATE CURRENT_TIMESTAMP(6)", "").replace(
        "CURRENT_TIMESTAMP(6)", "CURRENT_TIMESTAMP"
    )
    schema = schema.replace("CHAR_LENGTH", "length")
    schema = re.sub(r",\n    KEY ix_[^\n,]+ \([^)]*\)", "", schema)
    schema = re.sub(r"UNIQUE KEY (\w+)", r"CONSTRAINT \1 UNIQUE", schema)
    schema = re.sub(r" ENGINE=InnoDB[^;]+", "", schema)
    return schema


def load_sqlite(db: Connection) -> None:
    # 별도 원본에서 실제 이관 SQL을 실행하고 원본 연결을 끊는다.
    source = sqlite_schema(SQL).replace("CREATE TABLE ", "CREATE TABLE enshora.")
    seed = SEED.split("START TRANSACTION;")[1].replace("COMMIT;", "")
    copy = (LIVE_SQL / "002_import.sql").read_text(encoding="utf8")
    catalogs = (LIVE_SQL / "003_catalog.sql").read_text(encoding="utf8")
    # 테스트는 원본 DB 하나로 두 User DB를 대신한다.
    catalogs = catalogs.replace("enshora_user.", "enshora.")
    catalogs = catalogs.replace("ON DUPLICATE KEY UPDATE", "ON CONFLICT DO UPDATE SET")
    catalogs = re.sub(r"VALUES\((\w+)\)", r"excluded.\1", catalogs)
    db.executescript(
        "PRAGMA foreign_keys=ON; ATTACH ':memory:' AS enshora;"
        + source
        + seed.replace("INSERT INTO ", "INSERT INTO enshora.")
        + sqlite_schema(LIVE_SQL)
        + copy
        + catalogs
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
def user_api() -> MagicMock:
    get = MagicMock()
    get.return_value.json.return_value = {
        "id": 1,
        "role": "user",
        "login_id": "reader",
        "is_active": True,
    }
    return get


@pytest.fixture
def admin_api() -> MagicMock:
    return MagicMock()


@pytest.fixture
def client(user_api: MagicMock, admin_api: MagicMock) -> Iterator[TestClient]:
    settings = Settings(
        _env_file=None,
        database_url=SecretStr("sqlite://"),
        db_read_only=False,
        crawler_api_enabled=True,
        auth_secret_key=SecretStr(KEY),
    )
    with TestClient(create_app(settings)) as api:
        api.app.state.user_api.get = user_api
        api.app.state.admin_api.get = admin_api
        engine = api.app.state.database.get_engine()
        event.listen(engine, "before_cursor_execute", sqlite_sql, retval=True)
        with engine.begin() as conn:
            load_sqlite(conn.connection.driver_connection)
            rows = conn.execute(text("SELECT * FROM enshora.products")).mappings().all()
            for row in rows:
                apply_product_event(conn, row["id"], {"op": "r", "after": row}, 0, 0)
        with engine.connect() as conn:
            conn.exec_driver_sql("DETACH enshora")
        yield api


@pytest.fixture
def admin(client: TestClient) -> None:
    client.headers["Authorization"] = "Bearer admin-token"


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
