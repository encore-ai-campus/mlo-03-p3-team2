import json
import re
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from threading import Event
from unittest.mock import Mock

import jwt
import pytest
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import text

from admin.application import create_app
from admin.config import Settings
from admin.db import Database
from admin.realtime import worker
from admin.realtime.bootstrap import initialize_projection
from admin.realtime.lists import TOPICS as LIST_TOPICS
from admin.realtime.prepare_lists import (
    ensure_order_history_available,
    lagging_partitions,
)
from admin.realtime.prepare_realtime_v2 import (
    ensure_order_history_available as ensure_v2_order_history_available,
)
from admin.realtime.prepare_realtime_v2 import (
    lagging_partitions as aggregate_lagging_partitions,
)
from admin.realtime.prepare_realtime_v2 import mark_ready as mark_aggregate_v2_ready
from admin.realtime.repository import RealtimeEvent, apply_event
from admin.realtime.worker import TOPICS as AGGREGATE_TOPICS
from admin.realtime.worker import consumer_group_id, process_message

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

    def error(self) -> None:
        return None


def seed_database(database: Database) -> None:
    schema = "".join(
        (BACKEND / "admin/sql" / name).read_text(encoding="utf-8")
        for name in (
            "001_admin_accounts.sql",
            "002_admin_realtime.sql",
            "003_admin_lists.sql",
            "004_admin_analytics.sql",
            "005_admin_realtime_v2.sql",
            "010_admin_security.sql",
        )
    )
    with database.connect() as conn:
        conn.connection.driver_connection.executescript(sqlite_schema(schema))


def list_message(
    topic: str, offset: int, db: str, table: str, **payload: object
) -> FakeKafkaMessage:
    return FakeKafkaMessage(
        topic, 0, offset, {"source": {"db": db, "table": table}, **payload}
    )


def product_row(row_id: int) -> dict:
    return {
        "id": row_id,
        "product_key": f"p{row_id}",
        "name": "상품",
        "list_price": 1000,
        "discount_rate": 0,
        "stock_qty": 2,
    }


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
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.delenv("ADMIN_AUTH_TOKEN_EXPIRE_MINUTES", raising=False)
    app = create_app(
        Settings(
            _env_file=None,
            admin_database_url=f"sqlite:///{(tmp_path / 'enshora.db').as_posix()}",
            admin_signup_key=SIGNUP_KEY,
            ADMIN_AUTH_SECRET_KEY=SIGNING_KEY,
        )
    )
    seed_database(app.state.database)
    initialize_projection(app.state.database)
    for row_id in (1, 2):
        process_message(
            app.state.database,
            list_message(
                "enshora.catalog.product.v2",
                row_id,
                "enshora_user",
                "products",
                op="r",
                after=product_row(row_id),
            ),
            lists=True,
        )
    with app.state.database.connect() as conn:
        conn.execute(text("INSERT INTO admin_list_ready (id) VALUES (1)"))
        conn.commit()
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


@pytest.mark.parametrize(
    ("path", "payload", "invalid_patch", "valid_patch"),
    [
        (
            "/api/admin/pipeline/monitors",
            {"name": "Spark Gold", "source": "spark", "job_name": "gold"},
            {"source": "hdfs"},
            {"source": "hdfs", "job_name": None},
        ),
        (
            "/api/admin/analytics/reports",
            {"name": "일별 집계", "start_date": "2026-12-01", "end_date": "2026-12-07"},
            {"start_date": "2026-12-08"},
            {"metric": "sentiment", "broadcast_key": "broadcast-1"},
        ),
    ],
)
def test_saved_analytics_crud(
    client: TestClient, path: str, payload: dict, invalid_patch: dict, valid_patch: dict
) -> None:
    assert client.get(path).status_code == 401
    signup(client)
    headers = login(client)
    created = client.post(path, json=payload, headers=headers)
    assert created.status_code == 201
    item_id = created.json()["id"]
    detail = f"{path}/{item_id}"
    assert client.get(detail, headers=headers).json()["name"] == payload["name"]
    assert client.patch(detail, json=invalid_patch, headers=headers).status_code == 422
    assert client.patch(detail, json={"name": None}, headers=headers).status_code == 422
    changed = client.patch(detail, json=valid_patch, headers=headers)
    assert changed.status_code == 200
    assert all(changed.json()[key] == value for key, value in valid_patch.items())
    assert client.get(path, headers=headers).json()["items"] == [changed.json()]
    assert client.delete(detail, headers=headers).status_code == 204
    assert client.get(detail, headers=headers).status_code == 404
    assert client.get(path, headers=headers).json()["items"] == []


def test_analytics_results_preserve_zero_and_missing(client: TestClient) -> None:
    signup(client)
    headers = login(client)
    with client.app.state.database.connect() as conn:
        conn.execute(
            text(
                "INSERT INTO admin_analytics_results"
                " (metric_date, broadcast_key, sold_quantity, chat_count,"
                " positive_count, analyzed_chat_count, total_chat_count)"
                " VALUES ('2026-12-01', 'show1', 0, 4, 1, 2, 4),"
                " ('2026-12-01', 'show2', 10, 3, NULL, NULL, NULL)"
            )
        )
        conn.execute(
            text(
                "UPDATE admin_analytics_results"
                " SET gross_sales_amount = 12000, paid_order_count = 3, refund_amount = 4000,"
                " refunded_order_count = 1, cancelled_order_count = 0, like_count = 0,"
                " watch_count = 0, product_view_count = 0"
                " WHERE broadcast_key = 'show1'"
            )
        )
        conn.commit()
    response = client.get(
        "/api/admin/analytics/results",
        params={
            "start_date": "2026-12-01",
            "end_date": "2026-12-01",
        },
        headers=headers,
    )
    assert response.status_code == 200
    row, missing = response.json()["items"]
    assert row["sold_quantity"] == 0
    assert row["like_count"] == 0
    assert missing["like_count"] is None
    assert row["watch_count"] == 0
    assert missing["watch_count"] is None
    assert row["product_view_count"] == 0
    assert missing["product_view_count"] is None
    assert row["sales_amount"] is None
    assert row["analyzed_chat_count"] == 2
    sales = {
        "gross_sales_amount": 12000,
        "paid_order_count": 3,
        "refund_amount": 4000,
        "refunded_order_count": 1,
        "cancelled_order_count": 0,
    }
    for key, value in sales.items():
        assert row[key] == value
        assert missing[key] is None


def test_pipeline_status_isolates_source_errors(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from pydantic import HttpUrl

    from admin.analytics import pipeline

    def fake_json(base: HttpUrl, path: str) -> dict:
        if "cluster/metrics" in path:
            return {
                "clusterMetrics": {
                    key: 0
                    for key in (
                        "activeNodes",
                        "totalNodes",
                        "appsRunning",
                        "appsPending",
                        "appsFailed",
                    )
                }
            }
        raise TimeoutError

    settings = client.app.state.settings
    monkeypatch.setattr(settings, "admin_hdfs_url", HttpUrl("http://localhost:9870"))
    monkeypatch.setattr(settings, "admin_yarn_url", HttpUrl("http://localhost:8088"))
    monkeypatch.setattr(settings, "admin_spark_history_url", None)
    monkeypatch.setattr(pipeline, "read_json", fake_json)
    signup(client)
    response = client.get("/api/admin/pipeline/status", headers=login(client))
    assert response.status_code == 200
    hdfs, yarn, spark = response.json()
    assert hdfs["status"] == "unavailable"
    assert yarn["status"] == "ok" and yarn["metrics"]["running_apps"] == 0
    assert spark["status"] == "not_configured" and spark["checked_at"] is None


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


def test_login_expires_in_eight_hours_by_default(client: TestClient) -> None:
    signup(client)
    response = client.post(
        "/api/admin",
        json={"login_id": ACCOUNT["login_id"], "password": ACCOUNT["password"]},
    )
    assert response.status_code == 200
    assert response.json()["expires_in"] == 28800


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
    dashboard = client.get("/api/admin/dashboard", headers=headers).json()
    assert dashboard["paid_order_count"] == dashboard["paid_order_amount"] == 0


def test_dashboard_v2_counts_active_records_when_metrics_drift(
    client: TestClient,
) -> None:
    signup(client)
    headers = login(client)
    database = client.app.state.database
    with database.connect() as conn:
        conn.execute(
            text(
                "INSERT INTO admin_realtime_broadcasts "
                "(broadcast_id, broadcast_type, is_deleted) "
                "VALUES (1, 'live', 0), (2, 'replay', 0), (3, 'live', 1)"
            )
        )
        conn.execute(
            text(
                "INSERT INTO admin_realtime_chat_messages "
                "(message_id, broadcast_id, is_deleted) VALUES (1, 1, 0), (2, 1, 1)"
            )
        )
        conn.execute(
            text(
                "INSERT INTO admin_realtime_likes "
                "(broadcast_id, user_id, tap_count, is_deleted) "
                "VALUES (1, 1, 4, 0), (1, 2, 3, 0), (1, 3, 9, 1)"
            )
        )
        conn.execute(
            text(
                "UPDATE admin_realtime_metrics "
                "SET broadcast_count = 91, chat_count = 92, like_count = 93 WHERE id = 1"
            )
        )
        conn.commit()

    fields = ("broadcast_count", "chat_count", "like_count")
    before_ready = client.get("/api/admin/dashboard", headers=headers)
    assert before_ready.status_code == 200
    assert tuple(before_ready.json()[field] for field in fields) == (91, 92, 93)

    mark_aggregate_v2_ready(database)
    after_ready = client.get("/api/admin/dashboard", headers=headers)
    assert after_ready.status_code == 200
    assert tuple(after_ready.json()[field] for field in fields) == (1, 1, 7)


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

    refunded = {
        "op": "u",
        "before": paid["after"],
        "after": paid["after"]
        | {"status": "refunded", "updated_at": "2026-12-28T10:00:02"},
    }
    apply_realtime(client, "enshora.commerce.order.v1", 33, refunded)
    after_refund = realtime_metrics(client)
    assert after_refund["paid_order_count"] == after_paid["paid_order_count"]
    assert after_refund["paid_order_amount"] == initial["paid_order_amount"]

    second_order = pending["after"] | {"id": 900002}
    apply_realtime(
        client, "enshora.commerce.order.v1", 34, {"op": "c", "after": second_order}
    )
    apply_realtime(
        client,
        "enshora.commerce.order.v1",
        35,
        {
            "op": "u",
            "before": second_order,
            "after": second_order
            | {"status": "cancelled", "updated_at": "2026-12-28T10:00:03"},
        },
    )
    after_cancel = realtime_metrics(client)
    assert after_cancel["order_count"] == initial["order_count"] + 2
    assert after_cancel["paid_order_count"] == after_paid["paid_order_count"]
    assert after_cancel["paid_order_amount"] == initial["paid_order_amount"]


def test_dashboard_switches_to_user_v2_without_mixing_legacy_ids(
    client: TestClient,
) -> None:
    legacy_product = {
        "op": "c",
        "before": None,
        "after": {"id": 1, "updated_at": "2026-12-28T10:00:00"},
    }
    legacy_order = {
        "op": "c",
        "before": None,
        "after": {
            "id": 1,
            "status": "paid",
            "total_amount": 900,
            "updated_at": "2026-12-28T10:00:00",
        },
    }
    assert apply_realtime(client, "enshora.catalog.product.v1", 1, legacy_product)
    assert apply_realtime(client, "enshora.commerce.order.v1", 1, legacy_order)

    product = {
        "source": {"db": "enshora_user", "table": "products"},
        "op": "c",
        "before": None,
        "after": {"id": 1, "updated_at": 1_000_000},
    }
    pending = {
        "source": {"db": "enshora_user", "table": "orders"},
        "op": "c",
        "before": None,
        "after": {
            "id": 1,
            "status": "pending",
            "total_amount": 1200,
            "updated_at": 1_000_000,
        },
    }
    database = client.app.state.database
    process_message(
        database, FakeKafkaMessage("enshora.catalog.product.v2", 0, 1, product)
    )
    process_message(
        database, FakeKafkaMessage("enshora.commerce.order.v2", 0, 1, pending)
    )

    signup(client)
    headers = login(client)
    before_ready = client.get("/api/admin/dashboard", headers=headers).json()
    assert before_ready["product_count"] == 1
    assert before_ready["order_count"] == 1
    assert before_ready["paid_order_amount"] == 900

    mark_aggregate_v2_ready(database)
    mark_aggregate_v2_ready(database)
    after_ready = client.get("/api/admin/dashboard", headers=headers).json()
    assert after_ready["product_count"] == 1
    assert after_ready["order_count"] == 1
    assert after_ready["paid_order_count"] == 0
    assert after_ready["paid_order_amount"] == 0

    updated_product = {
        "source": {"db": "enshora_user", "table": "products"},
        "op": "u",
        "before": product["after"],
        "after": product["after"] | {"updated_at": 2_000_000},
    }
    process_message(
        database, FakeKafkaMessage("enshora.catalog.product.v2", 0, 2, updated_product)
    )
    assert (
        client.get("/api/admin/dashboard", headers=headers).json()["product_count"] == 1
    )

    paid = {
        "source": {"db": "enshora_user", "table": "orders"},
        "op": "u",
        "before": pending["after"],
        "after": pending["after"]
        | {"status": "paid", "total_amount": 1300, "updated_at": 2_000_000},
    }
    process_message(database, FakeKafkaMessage("enshora.commerce.order.v2", 0, 2, paid))
    assert not apply_realtime(client, "enshora.commerce.order.v2", 2, paid)
    after_paid = client.get("/api/admin/dashboard", headers=headers).json()
    assert after_paid["order_count"] == 1
    assert after_paid["paid_order_count"] == 1
    assert after_paid["paid_order_amount"] == 1300

    deleted_product = {
        "source": {"db": "enshora_user", "table": "products"},
        "op": "d",
        "before": updated_product["after"] | {"updated_at": 3_000_000},
        "after": None,
    }
    deleted_order = {
        "source": {"db": "enshora_user", "table": "orders"},
        "op": "d",
        "before": paid["after"] | {"updated_at": 3_000_000},
        "after": None,
    }
    process_message(
        database, FakeKafkaMessage("enshora.catalog.product.v2", 0, 3, deleted_product)
    )
    process_message(
        database, FakeKafkaMessage("enshora.commerce.order.v2", 0, 3, deleted_order)
    )
    after_delete = client.get("/api/admin/dashboard", headers=headers).json()
    assert after_delete["product_count"] == 0
    assert after_delete["order_count"] == 0
    assert after_delete["paid_order_count"] == 0
    assert after_delete["paid_order_amount"] == 0


REALTIME_BROADCASTS_URL = "/api/admin/broadcasts/realtime"
ZERO_BROADCAST_STATS = {
    "chat_count": 0,
    "like_count": 0,
    "paid_order_count": 0,
    "sold_quantity": 0,
    "sales_amount": 0,
}


def add_broadcast_entry(
    client: TestClient,
    broadcast_id: int,
    started_at: int | str | None,
    ended_at: int | str | None = None,
    broadcast_type: str = "live",
) -> None:
    process_message(
        client.app.state.database,
        list_message(
            "enshora.live.broadcast.v1",
            broadcast_id,
            "enshora_live",
            "broadcasts",
            op="r",
            after={
                "id": broadcast_id,
                "route_key": f"live-{broadcast_id}",
                "title": f"방송 {broadcast_id}",
                "started_at": started_at,
                "ended_at": ended_at,
                "broadcast_type": broadcast_type,
            },
        ),
        lists=True,
    )


def test_realtime_broadcasts_require_admin_and_ready_projections(
    client: TestClient,
) -> None:
    assert client.get(REALTIME_BROADCASTS_URL).status_code == 401
    signup(client)
    headers = login(client)
    response = client.get(REALTIME_BROADCASTS_URL, headers=headers)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "REALTIME_PROJECTION_NOT_READY"

    database = client.app.state.database
    mark_aggregate_v2_ready(database)
    add_broadcast_entry(client, 1, None)
    add_broadcast_entry(client, 2, 1_000_000, 2_000_000)
    add_broadcast_entry(client, 3, 1_000_000, broadcast_type="replay")
    response = client.get(REALTIME_BROADCASTS_URL, headers=headers)
    assert response.status_code == 200
    assert response.json() == {"items": []}

    add_broadcast_entry(client, 4, 4_000_000)
    add_broadcast_entry(client, 5, 3_000_000)
    response = client.get(REALTIME_BROADCASTS_URL, headers=headers)
    assert [item["id"] for item in response.json()["items"]] == [4, 5]
    with database.connect() as conn:
        conn.execute(text("DELETE FROM admin_list_ready"))
        conn.commit()
    response = client.get(REALTIME_BROADCASTS_URL, headers=headers)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "ADMIN_LIST_NOT_READY"


def test_realtime_broadcasts_by_route_key(client: TestClient) -> None:
    def query(key: str, headers: dict[str, str] | None = None) -> Response:
        return client.get(
            REALTIME_BROADCASTS_URL, params={"route_key": key}, headers=headers
        )

    assert query("live-1").status_code == 401
    signup(client)
    headers = login(client)
    assert query("live-1", headers).status_code == 503
    mark_aggregate_v2_ready(client.app.state.database)

    now = datetime.now(UTC).replace(microsecond=0)
    started = now - timedelta(hours=25)
    ended = now - timedelta(hours=1)
    add_broadcast_entry(
        client, 1, started.isoformat(), int(ended.timestamp()) * 1_000_000
    )
    add_broadcast_entry(
        client, 2, started.isoformat(), (now - timedelta(hours=24)).isoformat()
    )
    add_broadcast_entry(client, 3, None)
    add_broadcast_entry(client, 4, (now + timedelta(hours=1)).isoformat())
    add_broadcast_entry(
        client,
        5,
        started.isoformat(),
        ended.astimezone(timezone(timedelta(hours=9))).isoformat(),
    )
    add_broadcast_entry(client, 6, started.isoformat())
    apply_realtime(
        client,
        "enshora.live.chat.v1",
        1,
        {"op": "c", "after": {"id": 1, "broadcast_id": 1}},
    )
    for key in ("live-1", "live-5", "live-6"):
        response = query(key, headers)
        assert response.status_code == 200
        assert response.json()["items"] == [
            {
                "id": int(key[-1]),
                "route_key": key,
                "title": f"방송 {key[-1]}",
                "started_at": started.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "ended_at": None
                if key == "live-6"
                else ended.strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
            | ZERO_BROADCAST_STATS
            | {"chat_count": int(key == "live-1")}
        ]
    for key in ("live-2", "live-3", "live-4", "missing"):
        response = query(key, headers)
        assert response.status_code == 200
        assert response.json() == {"items": []}


def test_realtime_broadcast_stats_follow_cdc_without_multiplying_rows(
    client: TestClient,
) -> None:
    signup(client)
    headers = login(client)
    mark_aggregate_v2_ready(client.app.state.database)
    for broadcast_id in (1, 2, 3):
        add_broadcast_entry(client, broadcast_id, broadcast_id * 1_000_000)

    def expect_stats(overrides: dict[int, dict[str, int]]) -> None:
        response = client.get(REALTIME_BROADCASTS_URL, headers=headers)
        assert response.status_code == 200
        assert response.json()["items"] == [
            {
                "id": broadcast_id,
                "route_key": f"live-{broadcast_id}",
                "title": f"방송 {broadcast_id}",
                "started_at": f"1970-01-01T00:00:0{broadcast_id}",
                "ended_at": None,
            }
            | ZERO_BROADCAST_STATS
            | overrides.get(broadcast_id, {})
            for broadcast_id in (3, 2, 1)
        ]

    chat_topic = "enshora.live.chat.v1"
    like_topic = "enshora.live.like.v1"
    order_topic = "enshora.commerce.order.v2"
    item_topic = "enshora.commerce.order-item.v2"
    order_source = {"db": "enshora_user", "table": "orders"}
    item_source = {"db": "enshora_user", "table": "order_items"}
    expect_stats({})

    chat = {"id": 1, "broadcast_id": 1}
    like = {"broadcast_id": 1, "user_id": 1, "tap_count": 7}
    for offset in (1, 2):
        apply_realtime(
            client, chat_topic, offset, {"op": "c", "after": chat | {"id": offset}}
        )
        apply_realtime(
            client, like_topic, offset, {"op": "c", "after": like | {"user_id": offset}}
        )

    paid = {"id": 1, "status": "paid", "total_amount": 9999}
    for order_id, status in ((1, "paid"), (2, "pending"), (3, "paid")):
        apply_realtime(
            client,
            order_topic,
            order_id,
            {
                "op": "c",
                "after": paid | {"id": order_id, "status": status},
                "source": order_source,
            },
        )
    apply_realtime(
        client,
        order_topic,
        4,
        {"op": "d", "before": paid | {"id": 3}, "source": order_source},
    )

    item = {
        "order_id": 1,
        "source_broadcast_id": 1,
        "list_price_snapshot": 105,
        "discount_rate_snapshot": 10,
        "quantity": 2,
    }
    for item_id, fields in (
        (1, {}),
        (2, {"list_price_snapshot": 125, "discount_rate_snapshot": 8, "quantity": 1}),
        (3, {"source_broadcast_id": 2, "discount_rate_snapshot": 100}),
        (4, {"order_id": 2}),
        (5, {"order_id": 3}),
        (6, {}),
    ):
        apply_realtime(
            client,
            item_topic,
            item_id,
            {
                "op": "c",
                "after": item | fields | {"id": item_id},
                "source": item_source,
            },
        )
    apply_realtime(
        client,
        item_topic,
        7,
        {"op": "d", "before": item | {"id": 6}, "source": item_source},
    )
    apply_realtime(client, "enshora.commerce.order.v1", 1, {"op": "c", "after": paid})
    apply_realtime(
        client,
        "enshora.commerce.order-item.v1",
        1,
        {"op": "c", "after": item | {"id": 1}},
    )

    # 단가 94.5원은 90원, 115원은 120원, 할인율 100%는 0원이다.
    expect_stats(
        {
            1: {
                "chat_count": 2,
                "like_count": 2,
                "paid_order_count": 1,
                "sold_quantity": 3,
                "sales_amount": 300,
            },
            2: {"paid_order_count": 1, "sold_quantity": 2},
        }
    )
    after_paid = client.get("/api/admin/dashboard", headers=headers).json()
    assert after_paid["paid_order_count"] == 1
    assert after_paid["paid_order_amount"] == 9999

    for topic, offset, event in (
        (chat_topic, 3, {"op": "d", "before": chat}),
        (like_topic, 3, {"op": "d", "before": like}),
        (
            order_topic,
            5,
            {
                "op": "u",
                "before": paid,
                "after": paid | {"status": "refunded"},
                "source": order_source,
            },
        ),
        (
            order_topic,
            6,
            {
                "op": "u",
                "before": paid | {"id": 2, "status": "pending"},
                "after": paid | {"id": 2, "status": "cancelled"},
                "source": order_source,
            },
        ),
    ):
        assert apply_realtime(client, topic, offset, event)
        assert not apply_realtime(client, topic, offset, event)
    expect_stats(
        {
            1: {"chat_count": 1, "like_count": 1, "paid_order_count": 1},
            2: {"paid_order_count": 1},
        }
    )
    after_refund = client.get("/api/admin/dashboard", headers=headers).json()
    assert after_refund["order_count"] == 2
    assert after_refund["paid_order_count"] == after_paid["paid_order_count"]
    assert after_refund["paid_order_amount"] == 0


def test_aggregate_worker_uses_user_v2_and_keeps_live_v1_topics() -> None:
    assert set(AGGREGATE_TOPICS) == {
        "enshora.catalog.product.v2",
        "enshora.live.broadcast.v1",
        "enshora.live.chat.v1",
        "enshora.live.like.v1",
        "enshora.commerce.order.v2",
        "enshora.commerce.order-item.v2",
    }
    settings = Settings(_env_file=None)
    assert consumer_group_id(settings, lists=False) == (
        "enshora-admin-realtime-v1-metrics-v2"
    )
    assert consumer_group_id(settings, lists=True) == (
        "enshora-admin-realtime-v1-lists-v2"
    )


def test_v2_order_items_use_a_separate_projection_table(client: TestClient) -> None:
    item = {
        "op": "c",
        "before": None,
        "after": {
            "id": 5,
            "order_id": 1,
            "source_broadcast_id": None,
            "list_price_snapshot": 1200,
            "discount_rate_snapshot": 0,
            "quantity": 1,
            "updated_at": 1_000_000,
        },
    }
    apply_realtime(client, "enshora.commerce.order-item.v1", 1, item)
    v2_item = {
        "source": {"db": "enshora_user", "table": "order_items"},
        **item,
    }
    process_message(
        client.app.state.database,
        FakeKafkaMessage("enshora.commerce.order-item.v2", 0, 1, v2_item),
    )
    with client.app.state.database.connect() as conn:
        legacy = conn.execute(
            text("SELECT quantity FROM admin_realtime_order_items WHERE item_id = 5")
        ).scalar_one()
        user_v2 = conn.execute(
            text("SELECT quantity FROM admin_realtime_order_items_v2 WHERE item_id = 5")
        ).scalar_one()
    assert legacy == user_v2 == 1


def test_v2_worker_rejects_events_from_another_database(client: TestClient) -> None:
    wrong_source = {
        "source": {"db": "enshora", "table": "products"},
        "op": "c",
        "before": None,
        "after": {"id": 7, "updated_at": 1_000_000},
    }
    with pytest.raises(ValueError, match="expected enshora_user.products"):
        process_message(
            client.app.state.database,
            FakeKafkaMessage("enshora.catalog.product.v2", 0, 77, wrong_source),
        )
    with client.app.state.database.connect() as conn:
        assert (
            conn.execute(
                text(
                    "SELECT 1 FROM admin_realtime_offsets "
                    "WHERE topic = 'enshora.catalog.product.v2' AND partition_id = 0"
                )
            ).first()
            is None
        )
        assert (
            conn.execute(
                text("SELECT 1 FROM admin_realtime_products_v2 WHERE product_id = 7")
            ).first()
            is None
        )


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
    database = Database(
        Settings(
            _env_file=None,
            admin_database_url=f"sqlite:///{(tmp_path / 'admin.db').as_posix()}",
        )
    )
    seed_database(database)
    assert initialize_projection(database)
    with database.connect() as conn:
        conn.execute(
            text("UPDATE admin_realtime_metrics SET order_count = 7 WHERE id = 1")
        )
        conn.commit()
    assert not initialize_projection(database)
    with database.connect() as conn:
        assert (
            conn.execute(
                text("SELECT order_count FROM admin_realtime_metrics")
            ).scalar_one()
            == 7
        )
    database.dispose()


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
            "updated_at": 1_000_000,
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


def test_admin_rejects_other_mariadb_schema() -> None:
    with pytest.raises(ValueError, match="enshora_admin"):
        Settings(
            _env_file=None, admin_database_url="mysql+pymysql://admin@db/enshora"
        ).get_database_url()


def test_list_snapshot_and_changes_without_source_database(client: TestClient) -> None:
    signup(client)
    headers = login(client)
    database = client.app.state.database
    product_topic = "enshora.catalog.product.v2"
    broadcast_topic = "enshora.live.broadcast.v1"
    order_topic = "enshora.commerce.order.v2"
    with database.connect() as conn:
        conn.execute(text("DELETE FROM admin_list_ready"))
        conn.commit()
    assert client.get("/api/admin/orders", headers=headers).status_code == 503
    assert client.get("/api/admin/dashboard", headers=headers).status_code == 200

    messages = [
        list_message(
            product_topic, 3, "enshora", "products", op="r", after=product_row(99)
        ),
        list_message(
            product_topic,
            5,
            "enshora_user",
            "products",
            op="u",
            after=product_row(1) | {"stock_qty": 5},
        ),
        list_message(
            product_topic, 4, "enshora_user", "products", op="d", before={"id": 1}
        ),
        list_message(
            product_topic, 6, "enshora_user", "products", op="d", before={"id": 2}
        ),
        list_message(
            broadcast_topic,
            1,
            "enshora_live",
            "broadcasts",
            op="r",
            after={
                "id": 10,
                "route_key": "a",
                "channel_id": 1,
                "title": "라이브",
                "started_at": 1_000_000,
                "ended_at": None,
                "broadcast_type": "live",
            },
        ),
        list_message(
            broadcast_topic,
            2,
            "enshora_live",
            "broadcasts",
            op="r",
            after={"id": 11, "broadcast_type": "replay"},
        ),
        list_message(
            order_topic,
            1,
            "enshora_user",
            "orders",
            op="r",
            after={
                "id": 20,
                "order_number": "TEST",
                "status": "pending",
                "total_amount": 1000,
                "created_at": 0,
                "paid_at": None,
            },
        ),
    ]
    for message in messages:
        process_message(database, message, lists=True)
        process_message(database, message, lists=True)

    bad = list_message(
        order_topic, 2, "enshora_user", "orders", op="u", after={"id": 20}
    )
    with pytest.raises(KeyError):
        process_message(database, bad, lists=True)
    with database.connect() as conn:
        assert (
            conn.execute(
                text("SELECT last_offset FROM admin_list_offsets WHERE topic = :topic"),
                {"topic": order_topic},
            ).scalar_one()
            == 1
        )
        conn.execute(text("INSERT INTO admin_list_ready (id) VALUES (1)"))
        conn.commit()

    def items(entity: str) -> list[dict]:
        response = client.get(f"/api/admin/{entity}", headers=headers)
        assert response.status_code == 200
        return response.json()["items"]

    assert items("products") == [product_row(1) | {"stock_qty": 5}]
    assert items("broadcasts")[0]["started_at"] == "1970-01-01T00:00:01"
    assert len(items("broadcasts")) == 1
    assert items("orders")[0]["order_number"] == "TEST"


@pytest.mark.parametrize(
    "topic, row",
    [
        ("enshora.catalog.product.v2", product_row(3)),
        (
            "enshora.live.broadcast.v1",
            {
                "id": 3,
                "route_key": "live-3",
                "title": "테스트 라이브",
                "started_at": None,
                "ended_at": None,
                "broadcast_type": "live",
            },
        ),
    ],
    ids=["products", "broadcasts"],
)
def test_list_worker_omits_channel_and_commits(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    topic: str,
    row: dict,
) -> None:
    signup(client)
    headers = login(client)
    database = client.app.state.database
    entity, source_db, table = LIST_TOPICS[topic]
    rows = [
        row | {"channel_id": 7},
        row | {"id": 4, "channel_id": None},
        row | {"id": 5},
    ]
    messages = [
        list_message(topic, item["id"], source_db, table, op="c", after=item)
        for item in rows
    ]
    stopping = Event()

    def commit(message: FakeKafkaMessage, asynchronous: bool) -> None:
        assert asynchronous is False
        with database.connect() as conn:
            checkpoint = conn.execute(
                text("SELECT last_offset FROM admin_list_offsets WHERE topic = :topic"),
                {"topic": topic},
            ).scalar_one()
            payload = conn.execute(
                text(
                    "SELECT payload FROM admin_list_entries "
                    "WHERE entity_type = :entity AND entity_id = :id"
                ),
                {"entity": entity, "id": message.offset()},
            ).scalar_one()
        assert checkpoint == message.offset()
        record = json.loads(payload)
        assert record["id"] == message.offset()
        assert "channel_id" not in record
        if checkpoint == 5:
            stopping.set()

    consumer = Mock()
    consumer.poll.side_effect = messages
    consumer.commit.side_effect = commit
    monkeypatch.setattr(worker, "Consumer", Mock(return_value=consumer))
    monkeypatch.setattr(worker, "Settings", lambda: client.app.state.settings)
    monkeypatch.setattr(worker, "Database", lambda settings: database)
    monkeypatch.setattr(worker, "stopping", stopping)
    worker.run(lists=True)

    assert [
        call.kwargs["message"].offset() for call in consumer.commit.call_args_list
    ] == [
        3,
        4,
        5,
    ]
    response = client.get(f"/api/admin/{table}?after_id=2", headers=headers)
    assert response.status_code == 200
    items = response.json()["items"]
    assert [item["id"] for item in items] == [3, 4, 5]
    assert all("channel_id" not in item for item in items)

    legacy = items[-1] | {"id": 6}
    with database.connect() as conn:
        conn.execute(
            text(
                "INSERT INTO admin_list_entries (entity_type, entity_id, payload) "
                "VALUES (:entity, :id, :payload)"
            ),
            {
                "entity": entity,
                "id": 6,
                "payload": json.dumps(legacy | {"channel_id": 7}),
            },
        )
        conn.commit()
    response = client.get(f"/api/admin/{table}?after_id=5", headers=headers)
    assert response.status_code == 200
    assert response.json()["items"] == [legacy]


def test_realtime_v2_readiness_waits_for_topics_and_requires_initial_order_history() -> (
    None
):
    limits = {
        ("enshora.catalog.product.v2", 0): (0, 4),
        ("enshora.commerce.order.v2", 1): (0, 3),
        ("enshora.commerce.order-item.v2", 0): (0, 2),
        ("enshora.live.broadcast.v1", 0): (0, 0),
    }
    assert aggregate_lagging_partitions(limits, {}) == [
        ("enshora.catalog.product.v2", 0),
        ("enshora.commerce.order.v2", 1),
        ("enshora.commerce.order-item.v2", 0),
    ]
    assert (
        aggregate_lagging_partitions(
            limits,
            {
                ("enshora.catalog.product.v2", 0): 3,
                ("enshora.commerce.order.v2", 1): 2,
                ("enshora.commerce.order-item.v2", 0): 1,
            },
        )
        == []
    )
    ensure_v2_order_history_available(limits, already_ready=False)
    with pytest.raises(RuntimeError, match="주문 v2 토픽의 최초 이력이 만료"):
        ensure_v2_order_history_available(
            {("enshora.commerce.order.v2", 0): (5, 9)}, already_ready=False
        )
    with pytest.raises(RuntimeError, match="주문 v2 토픽의 최초 이력이 만료"):
        ensure_v2_order_history_available(
            {("enshora.commerce.order-item.v2", 0): (2, 9)},
            already_ready=False,
        )
    ensure_v2_order_history_available(
        {("enshora.commerce.order.v2", 0): (5, 9)}, already_ready=True
    )


def test_list_projection_uses_user_v2_and_live_v1_topics() -> None:
    assert LIST_TOPICS == {
        "enshora.catalog.product.v2": ("product", "enshora_user", "products"),
        "enshora.live.broadcast.v1": ("broadcast", "enshora_live", "broadcasts"),
        "enshora.commerce.order.v2": ("order", "enshora_user", "orders"),
    }


def test_list_readiness_waits_for_latest_offset_and_rejects_expired_order_history() -> (
    None
):
    limits = {
        ("enshora.catalog.product.v2", 0): (0, 4),
        ("enshora.commerce.order.v2", 1): (0, 3),
        ("enshora.live.broadcast.v1", 0): (0, 0),
    }
    assert lagging_partitions(limits, {}) == [
        ("enshora.catalog.product.v2", 0),
        ("enshora.commerce.order.v2", 1),
    ]
    assert (
        lagging_partitions(
            limits,
            {
                ("enshora.catalog.product.v2", 0): 3,
                ("enshora.commerce.order.v2", 1): 2,
            },
        )
        == []
    )
    ensure_order_history_available(limits, already_ready=False)
    with pytest.raises(RuntimeError, match="초기 이력이 만료"):
        ensure_order_history_available(
            {("enshora.commerce.order.v2", 0): (5, 9)}, already_ready=False
        )
    ensure_order_history_available(
        {("enshora.commerce.order.v2", 0): (5, 9)}, already_ready=True
    )
