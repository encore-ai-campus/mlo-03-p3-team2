import json
import re
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from admin.application import create_app
from admin.config import Settings
from admin.db import Database
from admin.realtime.bootstrap import initialize_projection
from admin.realtime.repository import RealtimeEvent, apply_event
from admin.realtime.worker import process_message

BACKEND = Path(__file__).resolve().parents[2]
SIGNING_KEY = "admin-test-signing-key-" * 2
SIGNUP_KEY = "admin-test-signup-key-" * 2
ACCOUNT = {
    "login_id": "manager",
    "email": "manager@example.com",
    "password": "test-password",
}


class FakeKafkaMessage:
    def __init__(self, topic: str, partition: int, offset: int, value: dict) -> None:
        self._topic = topic
        self._partition = partition
        self._offset = offset
        self._value = json.dumps(value).encode()

    def value(self) -> bytes:
        return self._value

    def timestamp(self) -> tuple[int, int]:
        return 1, int(datetime.now(UTC).timestamp() * 1000)

    def topic(self) -> str:
        return self._topic

    def partition(self) -> int:
        return self._partition

    def offset(self) -> int:
        return self._offset


def seed_database(database: Database, *, include_admin: bool = True) -> None:
    schema = (BACKEND / "user/sql/001_schema.sql").read_text(encoding="utf-8")
    if include_admin:
        schema += (BACKEND / "admin/sql/001_admin_accounts.sql").read_text(
            encoding="utf-8"
        )
        schema += (BACKEND / "admin/sql/002_admin_realtime.sql").read_text(
            encoding="utf-8"
        )
    seed = (BACKEND / "user/sql/002_demo_seed.sql").read_text(encoding="utf-8")
    with database.connect() as conn:
        conn.connection.driver_connection.executescript(
            "PRAGMA foreign_keys=ON;\n"
            + sqlite_schema(schema)
            + seed.split("START TRANSACTION;")[1].replace("COMMIT;", "")
        )


def sqlite_schema(schema: str) -> str:
    schema = schema.replace(
        "BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY", "INTEGER PRIMARY KEY"
    )
    schema = schema.replace(" ON UPDATE CURRENT_TIMESTAMP(6)", "")
    schema = schema.replace("CURRENT_TIMESTAMP(6)", "CURRENT_TIMESTAMP")
    schema = schema.replace("CHAR_LENGTH", "length")
    schema = re.sub(r",\n    KEY ix_[^\n,]+ \([^)]*\)", "", schema)
    schema = re.sub(r"UNIQUE KEY (\w+)", r"CONSTRAINT \1 UNIQUE", schema)
    return re.sub(r" ENGINE=InnoDB[^;]+", "", schema)


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    app = create_app(
        Settings(
            _env_file=None,
            admin_database_url=f"sqlite:///{(tmp_path / 'enshora.db').as_posix()}",
            admin_signup_key=SIGNUP_KEY,
            ADMIN_AUTH_SECRET_KEY=SIGNING_KEY,
        )
    )
    seed_database(app.state.database)
    initialize_projection(app.state.database, app.state.database)
    with TestClient(app) as api:
        yield api


def signup(client: TestClient) -> None:
    response = client.post(
        "/api/admin/signup", json=ACCOUNT, headers={"X-Admin-Signup-Key": SIGNUP_KEY}
    )
    assert response.status_code == 201
    assert response.json()["role"] == "admin"
    assert "password_hash" not in response.json()


def login(client: TestClient) -> dict[str, str]:
    response = client.post(
        "/api/admin", json={"login_id": " MANAGER ", "password": ACCOUNT["password"]}
    )
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    assert response.json()["user"]["login_id"] == "manager"
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def apply_realtime(
    client: TestClient,
    topic: str,
    offset: int,
    value: dict[str, object],
) -> bool:
    with client.app.state.database.connect() as conn:
        inserted = apply_event(
            conn,
            RealtimeEvent(
                topic, 0, offset, value, int(datetime.now(UTC).timestamp() * 1000)
            ),
        )
        conn.commit()
    return inserted


def realtime_metrics(client: TestClient) -> dict[str, int]:
    with client.app.state.database.connect() as conn:
        row = (
            conn.execute(text("SELECT * FROM admin_realtime_metrics WHERE id = 1"))
            .mappings()
            .one()
        )
        return dict(row)


def test_signup_key_and_duplicate(client: TestClient) -> None:
    assert client.post("/api/admin/signup", json=ACCOUNT).status_code == 403
    signup(client)
    duplicate = client.post(
        "/api/admin/signup", json=ACCOUNT, headers={"X-Admin-Signup-Key": SIGNUP_KEY}
    )
    assert duplicate.status_code == 409


def test_login_and_revocation(client: TestClient) -> None:
    signup(client)
    assert (
        client.post(
            "/api/admin", json={"login_id": "manager", "password": "wrong-password"}
        ).status_code
        == 401
    )
    headers = login(client)
    assert client.get("/api/admin/me", headers=headers).json()["role"] == "admin"
    with client.app.state.database.connect() as conn:
        conn.execute(text("UPDATE admin_accounts SET is_active = 0"))
        conn.commit()
    assert client.get("/api/admin/me", headers=headers).status_code == 401


@pytest.mark.parametrize("profile", ["user", "expired"])
def test_rejects_other_or_expired_tokens(client: TestClient, profile: str) -> None:
    signup(client)
    now = datetime.now(UTC)
    claims = {
        "sub": "1",
        "role": "user" if profile == "user" else "admin",
        "iss": "enshora-api" if profile == "user" else "enshora-admin-api",
        "aud": "enshora-web" if profile == "user" else "enshora-admin-web",
        "iat": now - timedelta(minutes=2),
        "exp": now + timedelta(minutes=1 if profile == "user" else -1),
    }
    token = jwt.encode(claims, SIGNING_KEY, algorithm="HS256")
    response = client.get("/api/admin/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


def test_reads_require_admin_and_preserve_pagination(client: TestClient) -> None:
    paths = ("/dashboard", "/products", "/broadcasts", "/orders")
    for path in paths:
        assert client.get(f"/api/admin{path}").status_code == 401

    signup(client)
    headers = login(client)
    for path in paths:
        result = client.get(f"/api/admin{path}", headers=headers)
        assert result.status_code == 200
        assert result.headers["Cache-Control"] == "no-store"

    result = client.get("/api/admin/products?limit=1", headers=headers).json()
    first_id = result["items"][0]["id"]
    assert result["next_after_id"] == first_id
    result = client.get(
        f"/api/admin/products?after_id={first_id}", headers=headers
    ).json()
    assert all(item["id"] > first_id for item in result["items"])
    assert client.get("/api/admin/products?limit=0", headers=headers).status_code == 422
    with client.app.state.database.connect() as conn:
        expected_orders = conn.execute(
            text(
                "SELECT COUNT(*), COALESCE(SUM(total_amount), 0) FROM orders WHERE status = 'paid'"
            )
        ).one()
    dashboard = client.get("/api/admin/dashboard", headers=headers).json()
    assert dashboard["paid_order_count"] == expected_orders[0]
    assert dashboard["paid_order_amount"] == expected_orders[1]


def test_realtime_chat_and_like_duplicates_do_not_inflate_counts(
    client: TestClient,
) -> None:
    initial = realtime_metrics(client)
    created_at = "2026-12-28T10:00:00"
    chat = {
        "op": "c",
        "before": None,
        "after": {
            "id": 900001,
            "broadcast_id": 1,
            "user_id": 1,
            "body": "test",
            "sent_at": created_at,
            "created_at": created_at,
            "updated_at": created_at,
        },
    }
    assert apply_realtime(client, "enshora.live.chat.v1", 10, chat)
    assert not apply_realtime(client, "enshora.live.chat.v1", 10, chat)
    assert apply_realtime(client, "enshora.live.chat.v1", 11, chat)
    assert realtime_metrics(client)["chat_count"] == initial["chat_count"] + 1

    deleted_chat = {
        "op": "d",
        "before": chat["after"],
        "after": None,
    }
    apply_realtime(client, "enshora.live.chat.v1", 12, deleted_chat)
    assert realtime_metrics(client)["chat_count"] == initial["chat_count"]

    first_like = {
        "op": "c",
        "before": None,
        "after": {
            "id": 900001,
            "broadcast_id": 1,
            "user_id": 900001,
            "tap_count": 1,
            "created_at": created_at,
            "updated_at": created_at,
        },
    }
    apply_realtime(client, "enshora.live.like.v1", 20, first_like)
    updated_like = {
        "op": "u",
        "before": first_like["after"],
        "after": first_like["after"] | {"tap_count": 4},
    }
    apply_realtime(client, "enshora.live.like.v1", 21, updated_like)
    assert not apply_realtime(client, "enshora.live.like.v1", 21, updated_like)
    apply_realtime(client, "enshora.live.like.v1", 22, updated_like)
    assert realtime_metrics(client)["like_count"] == initial["like_count"] + 4
    apply_realtime(
        client,
        "enshora.live.like.v1",
        23,
        {"op": "r", "before": None, "after": updated_like["after"]},
    )
    assert realtime_metrics(client)["like_count"] == initial["like_count"] + 4

    deleted_like = {"op": "d", "before": updated_like["after"], "after": None}
    apply_realtime(client, "enshora.live.like.v1", 24, deleted_like)
    assert realtime_metrics(client)["like_count"] == initial["like_count"]


def test_realtime_paid_order_status_is_applied_once(client: TestClient) -> None:
    initial = realtime_metrics(client)
    created_at = "2026-12-28T10:00:00"
    pending = {
        "op": "c",
        "before": None,
        "after": {
            "id": 900001,
            "status": "pending",
            "total_amount": 12500,
            "updated_at": created_at,
        },
    }
    apply_realtime(client, "enshora.commerce.order.v1", 30, pending)
    paid = {
        "op": "u",
        "before": pending["after"],
        "after": pending["after"] | {"status": "paid", "paid_at": created_at},
    }
    apply_realtime(client, "enshora.commerce.order.v1", 31, paid)
    apply_realtime(client, "enshora.commerce.order.v1", 32, paid)
    after_paid = realtime_metrics(client)
    assert after_paid["order_count"] == initial["order_count"] + 1
    assert after_paid["paid_order_count"] == initial["paid_order_count"] + 1
    assert after_paid["paid_order_amount"] == initial["paid_order_amount"] + 12500

    cancelled = {
        "op": "u",
        "before": paid["after"],
        "after": paid["after"]
        | {"status": "cancelled", "updated_at": "2026-12-28T10:00:02"},
    }
    apply_realtime(client, "enshora.commerce.order.v1", 33, cancelled)
    after_cancel = realtime_metrics(client)
    assert after_cancel["order_count"] == initial["order_count"] + 1
    assert after_cancel["paid_order_count"] == initial["paid_order_count"]
    assert after_cancel["paid_order_amount"] == initial["paid_order_amount"]


def test_realtime_order_item_duplicate_updates_one_projection_row(
    client: TestClient,
) -> None:
    created_at = "2026-12-28T10:00:00"
    item = {
        "op": "c",
        "before": None,
        "after": {
            "id": 900001,
            "order_id": 900001,
            "source_broadcast_id": 1,
            "list_price_snapshot": 10000,
            "discount_rate_snapshot": 0,
            "quantity": 2,
            "updated_at": created_at,
        },
    }
    assert apply_realtime(client, "enshora.commerce.order-item.v1", 40, item)
    assert not apply_realtime(client, "enshora.commerce.order-item.v1", 40, item)
    assert apply_realtime(client, "enshora.commerce.order-item.v1", 41, item)
    with client.app.state.database.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT item_id, quantity FROM admin_realtime_order_items "
                "WHERE item_id = 900001"
            )
        ).all()
    assert rows == [(900001, 2)]


def test_bootstrap_creates_projection_and_only_runs_once(tmp_path: Path) -> None:
    source_database = Database(
        Settings(
            _env_file=None,
            admin_database_url=f"sqlite:///{(tmp_path / 'source.db').as_posix()}",
        )
    )
    admin_database = Database(
        Settings(
            _env_file=None,
            admin_database_url=f"sqlite:///{(tmp_path / 'admin.db').as_posix()}",
        )
    )
    seed_database(source_database, include_admin=False)

    ddl = (BACKEND / "admin/sql/002_admin_realtime.sql").read_text(encoding="utf-8")
    with admin_database.connect() as conn:
        conn.connection.driver_connection.executescript(sqlite_schema(ddl))
    assert initialize_projection(admin_database, source_database)
    assert not initialize_projection(admin_database, source_database)
    with admin_database.connect() as conn:
        row = conn.execute(
            text(
                "SELECT product_count, broadcast_count, chat_count, like_count, "
                "order_count FROM admin_realtime_metrics WHERE id = 1"
            )
        ).one()
        initialized_at = conn.execute(
            text("SELECT initialized_at FROM admin_realtime_bootstrap WHERE id = 1")
        ).scalar_one()
    with source_database.connect() as conn:
        source_metrics = conn.execute(
            text(
                "SELECT (SELECT COUNT(*) FROM products), "
                "(SELECT COUNT(*) FROM broadcasts WHERE broadcast_type = 'live'), "
                "(SELECT COUNT(*) FROM chat_messages), "
                "(SELECT COALESCE(SUM(tap_count), 0) FROM broadcast_likes), "
                "(SELECT COUNT(*) FROM orders)"
            )
        ).one()
    assert tuple(row) == tuple(source_metrics)
    assert initialized_at is not None
    source_database.dispose()
    admin_database.dispose()


def test_worker_commits_projection_before_replayed_kafka_offset(
    client: TestClient,
) -> None:
    initial = realtime_metrics(client)
    now = datetime.now(UTC).replace(tzinfo=None).isoformat()
    value = {
        "op": "c",
        "before": None,
        "after": {
            "id": 900002,
            "broadcast_id": 1,
            "user_id": 1,
            "body": "worker test",
            "sent_at": now,
            "created_at": now,
            "updated_at": now,
        },
    }
    message = FakeKafkaMessage("enshora.live.chat.v1", 2, 99, value)
    process_message(client.app.state.database, message)
    process_message(client.app.state.database, message)

    assert realtime_metrics(client)["chat_count"] == initial["chat_count"] + 1
    with client.app.state.database.connect() as conn:
        offset = conn.execute(
            text(
                "SELECT last_offset FROM admin_realtime_offsets "
                "WHERE topic = 'enshora.live.chat.v1' AND partition_id = 2"
            )
        ).scalar_one()
    assert offset == 99


def test_worker_converts_numeric_updated_at_for_like_cud(client: TestClient) -> None:
    initial = realtime_metrics(client)
    topic = "enshora.live.like.v1"
    first = {
        "op": "c",
        "before": None,
        "after": {
            "id": 900003,
            "broadcast_id": 1,
            "user_id": 900003,
            "tap_count": 1,
            "updated_at": 1_000_000,
        },
    }
    process_message(client.app.state.database, FakeKafkaMessage(topic, 0, 20, first))

    with client.app.state.database.connect() as conn:
        row = conn.execute(
            text(
                "SELECT tap_count, updated_at, is_deleted FROM admin_realtime_likes "
                "WHERE broadcast_id = 1 AND user_id = 900003"
            )
        ).one()
    assert tuple(row) == (1, "1970-01-01T00:00:01", 0)

    updated = {
        "op": "u",
        "before": first["after"],
        "after": first["after"] | {"tap_count": 3, "updated_at": 2_000_000},
    }
    process_message(client.app.state.database, FakeKafkaMessage(topic, 0, 21, updated))

    deleted = {
        "op": "d",
        "before": updated["after"] | {"updated_at": 3_000_000},
        "after": None,
    }
    process_message(client.app.state.database, FakeKafkaMessage(topic, 0, 22, deleted))

    with client.app.state.database.connect() as conn:
        row = conn.execute(
            text(
                "SELECT tap_count, updated_at, is_deleted FROM admin_realtime_likes "
                "WHERE broadcast_id = 1 AND user_id = 900003"
            )
        ).one()
    assert tuple(row) == (3, "1970-01-01T00:00:02", 1)
    assert realtime_metrics(client)["like_count"] == initial["like_count"]


def test_health_and_missing_database(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ADMIN_DATABASE_URL", raising=False)
    with TestClient(
        create_app(Settings(_env_file=None, ADMIN_AUTH_SECRET_KEY=SIGNING_KEY))
    ) as api:
        assert api.get("/health").json() == {"status": "ok", "service": "admin"}
        response = api.post(
            "/api/admin", json={"login_id": "manager", "password": "test"}
        )
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "DATABASE_NOT_CONFIGURED"


@pytest.mark.parametrize("color", ["blue", "green"])
def test_deployment_health_color(color: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEPLOYMENT_COLOR", color)
    with TestClient(create_app(Settings(_env_file=None))) as api:
        response = api.get("/api/admin/health")
        assert response.status_code == 200
        assert response.headers["Cache-Control"] == "no-store"
        assert response.json() == {
            "status": "ok",
            "service": "admin",
            "deployment_color": color,
        }


def test_separate_admin_and_source_databases(tmp_path: Path) -> None:
    admin_url = f"sqlite:///{(tmp_path / 'admin.db').as_posix()}"
    source_url = f"sqlite:///{(tmp_path / 'source.db').as_posix()}"
    app = create_app(
        Settings(
            _env_file=None,
            admin_database_url=admin_url,
            admin_source_database_url=source_url,
            admin_signup_key=SIGNUP_KEY,
            ADMIN_AUTH_SECRET_KEY=SIGNING_KEY,
        )
    )
    ddl = (BACKEND / "admin/sql/001_admin_accounts.sql").read_text(encoding="utf-8")
    ddl += (BACKEND / "admin/sql/002_admin_realtime.sql").read_text(encoding="utf-8")
    with app.state.database.connect() as conn:
        conn.connection.driver_connection.executescript(sqlite_schema(ddl))
    seed_database(app.state.source_database, include_admin=False)
    initialize_projection(app.state.database, app.state.source_database)
    with TestClient(app) as api:
        signup(api)
        headers = login(api)
        assert api.get("/api/admin/me", headers=headers).status_code == 200
        for path in ("dashboard", "products", "broadcasts", "orders"):
            assert api.get(f"/api/admin/{path}", headers=headers).status_code == 200
