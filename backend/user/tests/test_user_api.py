import re
from collections.abc import Iterator
from pathlib import Path
from sqlite3 import Connection

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine, event
from sqlalchemy.pool import StaticPool

from user.application import create_app
from user.config import Settings

SQL = Path(__file__).parents[1] / "sql"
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
    sql = sql.replace("LEAST(", "min(").replace("GREATEST(", "max(")
    return sql.replace(" FOR UPDATE", "").replace(
        "CURRENT_TIMESTAMP(6)", "CURRENT_TIMESTAMP"
    ), params


@pytest.fixture
def client() -> Iterator[TestClient]:
    app = create_app(Settings(_env_file=None, auth_secret_key=SecretStr("x" * 48)))
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    event.listen(engine, "before_cursor_execute", sqlite_sql, retval=True)
    app.state.database._engine = engine
    with engine.connect() as conn:
        load_sqlite(conn.connection.driver_connection)
    with TestClient(app) as api:
        yield api


def test_schema_and_seed(client: TestClient) -> None:
    assert DDL.count("CREATE TABLE ") == DDL.count("AUTO_INCREMENT PRIMARY KEY") == 16
    assert DDL.count("FOREIGN KEY") == 22
    assert (
        DDL.count("ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci")
        == 16
    )
    assert DDL.count("ON UPDATE CURRENT_TIMESTAMP(6)") == 16
    assert "unit_price_snapshot" not in DDL
    assert "INSERT INTO" not in DDL
    with client.app.state.database.connect() as conn:
        assert conn.exec_driver_sql("PRAGMA foreign_key_check").all() == []
        assert (
            conn.exec_driver_sql("SELECT COUNT(*) FROM broadcast_products").scalar()
            == 82
        )


@pytest.fixture
def member(client: TestClient) -> TestClient:
    login = {"login_id": "reader", "password": "test-password"}
    signup = {**login, "email": "reader@example.org"}
    result = client.post("/api/signup", json=signup)
    assert result.status_code == 201
    assert "password_hash" not in result.json()
    token = client.post("/api/login", json=login).json()["access_token"]
    client.headers["Authorization"] = f"Bearer {token}"
    return client


def test_auth_and_catalog(member: TestClient) -> None:
    assert member.get("/health").json() == member.get("/api/health").json()
    assert member.get("/me").json() == member.get("/api/me").json()
    assert member.get("/me").json()["login_id"] == "reader"
    assert (
        member.post(
            "/login", json={"login_id": "reader", "password": "wrong"}
        ).status_code
        == 401
    )
    assert member.get("/api/categories").json()[1]["code"] == "beauty"
    assert member.get("/api/popular-keywords").json()[0]["keyword"] == "수분크림"
    channel = "/api/channels/1"
    assert member.get(channel).json()["follower_count"] == 0
    for _ in range(2):
        assert member.post(channel + "/follow").json()["follower_count"] == 1
    assert member.delete(channel + "/follow").json()["follower_count"] == 0


def test_guest(client: TestClient) -> None:
    assert client.get("/api/cart").status_code == 401
    assert client.post("/api/broadcasts/101/likes").status_code == 401
    assert client.get("/api/broadcasts/missing").status_code == 404
    assert client.get("/api/broadcasts?type=upcoming").status_code == 422


def test_broadcast_and_chat(member: TestClient) -> None:
    path = "/api/broadcasts/102"
    feed = "/api/broadcasts?type=live&category=food&featured=true&limit=1"
    assert member.get(feed).json()[0]["route_key"] == "106"
    cards = member.get(feed + "&offset=1").json()
    assert cards[0]["route_key"] == "102"
    assert cards[0]["tags"] == ["산지직송", "한정수량"]
    for count in (1, 2):
        assert member.post(path + "/likes").json()["like_count"] == count
    detail = member.get(path).json()
    assert detail["like_count"] == 2
    assert detail["products"][0] == cards[0]["representative_product"]
    assert detail["channel"]["follower_count"] == 0
    chat = path + "/chat"
    for body in [" ", "a" * 61]:
        assert member.post(chat, json={"body": body}).status_code == 422
    message = member.post(chat, json={"body": " 안녕 "}).json()
    assert message["login_id"] == "reader" and message["body"] == "안녕"
    assert member.get(chat).json() == [message]


def test_search(client: TestClient) -> None:
    assert client.get("/api/products?limit=1").json()["next_after_id"] == 1
    for path in ["/api/products/search", "/api/live/broadcasts/search"]:
        params = {"q": "한우", "limit": 1}
        first = client.get(path, params=params).json()
        assert first["next_after_id"] == first["items"][0]["id"]
        second = client.get(
            path, params={**params, "after_id": first["next_after_id"]}
        ).json()
        assert second["items"][0]["id"] > first["next_after_id"]
        if path.startswith("/api/products"):
            assert first["total_count"] == second["total_count"] >= 2
            assert first["items"][0]["broadcast_key"]
        else:
            assert first["items"][0]["playback_type"] in ("live", "replay")
            assert second["items"][0]["video_title"]


def test_product_detail(client: TestClient) -> None:
    response = client.get("/api/products/2")
    assert response.status_code == 200
    product = response.json()
    assert product["id"] == 2
    assert product["price"] == product["sale_price"]
    assert product["broadcast_key"] == "116"
    assert product["broadcast_title"] == "셰프의 식재료 3화 🥚 계란 with 장희은 셰프님"
    assert [item["id"] for item in product["related_products"]] == [3]


def test_product_not_found(client: TestClient) -> None:
    response = client.get("/api/products/999999")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def product_payload() -> dict:
    return {
        "product_key": "test",
        "name": "테스트",
        "channel_id": 1,
        "list_price": 2010,
        "discount_rate": 50,
    }


def admin_lookup(request: httpx.Request) -> httpx.Response:
    assert request.url.path == "/api/admin/me"
    authorization = request.headers["Authorization"]
    if authorization == "Bearer test-admin":
        return httpx.Response(200, json={"role": "admin", "is_active": True})
    if authorization == "Bearer inactive":
        return httpx.Response(200, json={"role": "admin", "is_active": False})
    if authorization == "Bearer unavailable":
        return httpx.Response(503)
    return httpx.Response(401)


@pytest.fixture
def admin_headers(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> Iterator[dict[str, str]]:
    with httpx.Client(
        base_url="https://admin.test/api/admin",
        transport=httpx.MockTransport(admin_lookup),
    ) as admin_api:
        monkeypatch.setattr(client.app.state, "admin_api", admin_api)
        yield {"Authorization": "Bearer test-admin"}


def test_product_write_requires_admin(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    assert client.get("/api/channels").json()[0]["id"] > 0
    for method, path in (("POST", "/api/products"), ("PUT", "/api/products/1")):
        assert client.request(method, path, json=product_payload()).status_code == 401
        result = client.request(
            method,
            path,
            json=product_payload(),
            headers={"Authorization": "Bearer member"},
        )
        assert result.status_code == 401
    for token, expected in (("inactive", 403), ("unavailable", 503)):
        denied = client.post(
            "/api/products",
            json=product_payload(),
            headers={"Authorization": f"Bearer {token}"},
        )
        assert denied.status_code == expected
    created = client.post(
        "/api/products", json=product_payload(), headers=admin_headers
    )
    assert created.status_code == 201


def test_cart_and_orders(member: TestClient, admin_headers: dict[str, str]) -> None:
    data = product_payload()
    created = member.post("/api/products", json=data, headers=admin_headers)
    assert created.status_code == 201
    product = created.json()
    assert product["sale_price"] == 1010
    item = {"product_id": product["id"], "quantity": 50, "source_broadcast_id": 101}
    path = f"/api/cart/items/{product['id']}"
    for _ in range(2):
        cart = member.post("/api/cart/items", json=item).json()
    assert cart["items"][0]["quantity"] == 99
    assert member.patch(path, json={"quantity": 100}).status_code == 422
    assert member.delete(path).json()["items"] == []
    member.post("/api/cart/items", json=item)
    cart = member.patch(path, json={"quantity": 2}).json()
    assert (
        cart["items"][0]["line_total"]
        == cart["subtotal"]
        == cart["total_amount"]
        == 2020
    )
    assert cart["shipping_fee"] == 0
    response = member.post("/api/orders")
    assert response.status_code == 201
    assert member.get("/api/cart").json()["items"] == []
    assert member.post("/api/orders").status_code == 400
    updated = member.put(
        f"/api/products/{product['id']}",
        json={**data, "list_price": 9000},
        headers=admin_headers,
    )
    assert updated.json()["sale_price"] == 4500
    orders = member.get("/api/orders").json()
    assert orders == [response.json()]
    assert orders[0]["items"][0]["list_price_snapshot"] == 2010
    assert orders[0]["items"][0]["source_broadcast_id"] == 101


def test_checkout_rollback(member: TestClient) -> None:
    member.post("/api/cart/items", json={"product_id": 1, "quantity": 1})
    with member.app.state.database.connect() as conn:
        conn.exec_driver_sql("""CREATE TRIGGER fail_snapshot BEFORE INSERT ON order_items
                                BEGIN SELECT RAISE(ABORT,'snapshot'); END""")
    assert member.post("/api/orders").status_code == 409
    assert member.get("/api/orders").json() == []
    assert member.get("/api/cart").json()["items"][0]["quantity"] == 1


def test_studio(client: TestClient) -> None:
    live = client.get("/api/studio/broadcasts").json()
    assert len(live) == 17 and all(b["broadcast_type"] == "live" for b in live)
    assert client.post("/api/studio/301/sessions/start").status_code == 404
    started = client.post("/api/studio/101/sessions/start")
    assert (
        started.status_code == 201 and started.json()["stream_status"] == "publishing"
    )
    path = f"/api/studio/sessions/{started.json()['id']}"
    changes = {"is_muted": True, "peak_viewer_connections": 10}
    assert client.patch(path, json=changes).json()["is_muted"]
    assert (
        client.patch(path, json={"peak_viewer_connections": 2}).json()[
            "peak_viewer_connections"
        ]
        == 10
    )
    ended = client.post(path + "/end").json()
    assert ended["stream_status"] == "ended" and ended["ended_at"]
