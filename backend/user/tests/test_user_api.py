import json
import re
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from sqlite3 import Connection
from uuid import uuid4

import httpx
import jwt
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine, event
from sqlalchemy.pool import StaticPool

from user.application import create_app
from user.config import Settings
from user.sync.broadcast_catalog import BROADCAST_TOPIC, LINK_TOPIC, apply_event

SQL = Path(__file__).parents[1] / "sql"
DDL = (SQL / "003_user_schema.sql").read_text(encoding="utf8")
SEED = (SQL / "004_user_demo_seed.sql").read_text(encoding="utf8")


def sqlite_schema(ddl: str) -> str:
    # 실제 스키마의 외래 키, 유일성, CHECK 제약을 유지합니다.
    schema = ddl.replace(
        "BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY", "INTEGER PRIMARY KEY"
    )
    schema = schema.replace(" ON UPDATE CURRENT_TIMESTAMP(6)", "").replace(
        "CURRENT_TIMESTAMP(6)", "CURRENT_TIMESTAMP"
    )
    schema = schema.replace("CHAR_LENGTH", "length")
    schema = re.sub(r",\n    KEY ix_[^\n,]+ \([^)]*\)", "", schema)
    schema = re.sub(r"UNIQUE KEY (\w+)", r"CONSTRAINT \1 UNIQUE", schema)
    return re.sub(r" ENGINE=InnoDB[^;]+", "", schema)


def load_sqlite(db: Connection) -> None:
    db.executescript(
        "PRAGMA foreign_keys=ON;\n"
        + sqlite_schema(DDL)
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
    sql = re.sub(r"\bVALUES\(([a-z_]+)\)", r"excluded.\1", sql)
    sql = sql.replace("LEAST(", "min(").replace("GREATEST(", "max(")
    return sql.replace(" FOR UPDATE", "").replace(
        "CURRENT_TIMESTAMP(6)", "CURRENT_TIMESTAMP"
    ), params


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.delenv("AUTH_TOKEN_EXPIRE_MINUTES", raising=False)
    app = create_app(
        Settings(
            _env_file=None,
            auth_secret_key=SecretStr("x" * 48),
            crawler_api_enabled=True,
        )
    )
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
    assert DDL.count("CREATE TABLE ") == DDL.count("AUTO_INCREMENT PRIMARY KEY") == 11
    assert DDL.count("FOREIGN KEY") == 7
    assert (
        DDL.count("ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci")
        == 11
    )
    assert DDL.count("ON UPDATE CURRENT_TIMESTAMP(6)") == 11
    assert "unit_price_snapshot" not in DDL
    assert "INSERT INTO" not in DDL
    with client.app.state.database.connect() as conn:
        tables = conn.exec_driver_sql(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).scalars()
        assert {"channels", "channel_follows"}.isdisjoint(tables)
        assert all(
            column[1] != "channel_id"
            for column in conn.exec_driver_sql("PRAGMA table_info(products)")
        )
        columns = conn.exec_driver_sql("PRAGMA table_info(users)").all()
        assert all(column[1] != "role" for column in columns)
        assert conn.exec_driver_sql("PRAGMA foreign_key_check").all() == []
        assert (
            conn.exec_driver_sql(
                "SELECT COUNT(*) FROM broadcast_product_catalog"
            ).scalar()
            == 4
        )


@pytest.fixture
def legacy_product_channel(client: TestClient) -> None:
    with client.app.state.database.connect() as conn, conn.begin():
        conn.exec_driver_sql("ALTER TABLE products ADD COLUMN channel_id INTEGER")
        conn.exec_driver_sql("UPDATE products SET channel_id = 1 WHERE id = 2")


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
    assert [category["code"] for category in member.get("/api/categories").json()] == [
        "produce",
        "meat",
        "seafood",
        "ready-meal",
        "side-dish",
        "noodle-sauce",
        "snack-bakery",
        "dairy",
        "drink",
        "health",
    ]
    assert member.get("/api/popular-keywords").json()[0]["keyword"] == "수분크림"


def test_channel_endpoints_removed(member: TestClient) -> None:
    assert member.get("/api/channels/1").status_code == 404
    assert member.post("/api/channels/1/follow").status_code == 404
    assert member.delete("/api/channels/1/follow").status_code == 404


@pytest.mark.parametrize("has_legacy_column", [True, False])
def test_user_role_contract(client: TestClient, has_legacy_column: bool) -> None:
    if has_legacy_column:
        with client.app.state.database.connect() as conn, conn.begin():
            conn.exec_driver_sql(
                "ALTER TABLE users ADD COLUMN role VARCHAR(16) NOT NULL DEFAULT 'user'"
            )
    credentials = {"login_id": "role-test", "password": "test-password"}
    account = client.post(
        "/api/signup", json=credentials | {"email": "role@example.org"}
    )
    assert account.status_code == 201
    assert account.json()["role"] == "user"
    account_id = account.json()["id"]
    logged_in = client.post("/api/login", json=credentials).json()
    assert logged_in["user"]["role"] == "user"
    assert logged_in["expires_in"] == 7200

    settings = client.app.state.settings
    key = settings.auth_secret_key.get_secret_value()
    issued = jwt.decode(
        logged_in["access_token"],
        key,
        algorithms=["HS256"],
        issuer=settings.auth_token_issuer,
        audience=settings.auth_token_audience,
    )
    assert issued["role"] == "user"
    assert issued["exp"] - issued["iat"] == 7200
    now = datetime.now(UTC)
    old_claims = {
        "sub": str(account_id),
        "role": "user",
        "iat": now - timedelta(minutes=1),
        "exp": now + timedelta(minutes=20),
        "iss": settings.auth_token_issuer,
        "aud": settings.auth_token_audience,
    }
    old_token = jwt.encode(old_claims, key, algorithm="HS256")
    for token in (old_token, logged_in["access_token"]):
        result = client.get("/api/me", headers={"Authorization": f"Bearer {token}"})
        assert result.status_code == 200
        assert result.json()["role"] == "user"
    denied = jwt.encode(old_claims | {"role": "admin"}, key, algorithm="HS256")
    assert (
        client.get("/api/me", headers={"Authorization": f"Bearer {denied}"}).status_code
        == 401
    )
    with client.app.state.database.connect() as conn, conn.begin():
        conn.exec_driver_sql(
            "UPDATE users SET is_active = 0 WHERE id = ?", (account_id,)
        )
    assert (
        client.get(
            "/api/me", headers={"Authorization": f"Bearer {old_token}"}
        ).status_code
        == 401
    )


def test_guest(client: TestClient) -> None:
    assert client.get("/api/cart").status_code == 401
    assert client.get("/api/broadcasts").status_code == 404
    assert client.get("/api/studio/broadcasts").status_code == 404


CRAWLER_BATCH = "/api/internal/crawler-product-batches"
CRAWLER_IMAGES = "/api/internal/crawler-product-images"


CRAWLER_ITEM = {
    "source_id": "123",
    "name": "수집 상품",
    "list_price": 3000,
    "category_code": "produce",
    "image_url": "/media/products/crawler/sample.jpg",
}


@pytest.mark.usefixtures("legacy_product_channel")
@pytest.mark.parametrize("source", ["kurly", "cjthemarket", "oasis"])
def test_crawler_batch_only_writes_user_product(
    client: TestClient, source: str
) -> None:
    payload = {"source": source, "items": [CRAWLER_ITEM.copy()]}
    response = client.post(CRAWLER_BATCH, json=payload)
    assert response.status_code == 200
    product_id = response.json()["items"][0]["product_id"]
    path = f"/api/products/{product_id}"
    assert client.get(path).json()["broadcast_key"] is None
    assert client.get(path).json()["category_code"] == "produce"
    listed = client.get("/api/products", params={"category": "produce"}).json()["items"]
    assert product_id in {row["id"] for row in listed}

    with client.app.state.database.connect() as conn, conn.begin():
        assert conn.exec_driver_sql(
            "SELECT product_key, channel_id FROM products WHERE id = ?", (product_id,)
        ).one() == (f"{source}:123", None)
        conn.exec_driver_sql(
            "UPDATE products SET channel_id=1, category_id=12, discount_rate=10, stock_qty=20, is_free_shipping=0 WHERE id=?",
            (product_id,),
        )
    payload["items"][0].update(name="새 상품명", list_price=4500)
    assert client.post(CRAWLER_BATCH, json=payload).json() == response.json()
    product = client.get(path).json()
    assert product["sale_price"] == 4050
    assert product["stock_qty"] == 20
    assert product["is_free_shipping"] is False
    assert product["category_code"] == "meat"
    assert product["image_url"] == CRAWLER_ITEM["image_url"]
    assert client.get(
        "/api/internal/crawler-products", params={"source": source}
    ).json() == [
        {
            "source_id": "123",
            "product_id": product_id,
            "category_code": "meat",
            "image_url": CRAWLER_ITEM["image_url"],
        }
    ]


def test_crawler_images_only_matches_source_and_preserves_legacy(
    client: TestClient,
) -> None:
    with client.app.state.database.connect() as conn, conn.begin():
        conn.exec_driver_sql("""
            INSERT INTO products (product_key, name, list_price, image_url)
            VALUES ('kurly:101:999', 'legacy', 1500, '/media/products/old.jpg')
        """)
    another = CRAWLER_ITEM | {"source_id": "124", "category_code": "dairy"}
    payload = {"source": "kurly", "items": [CRAWLER_ITEM, another]}
    saved = client.post(CRAWLER_BATCH, json=payload).json()["items"]
    product_id = saved[0]["product_id"]
    second = client.get(f"/api/products/{saved[1]['product_id']}").json()
    assert second["category_code"] == "dairy"
    url = "/media/products/crawler/new.jpg"
    response = client.patch(
        CRAWLER_IMAGES,
        json={
            "source": "kurly",
            "items": [{"source_id": key, "image_url": url} for key in ("123", "999")],
        },
    )
    assert response.json() == {"matched_count": 1, "skipped_count": 1}
    product = client.get(f"/api/products/{product_id}").json()
    assert (product["image_url"], product["category_code"], product["sale_price"]) == (
        url,
        "produce",
        3000,
    )
    with client.app.state.database.connect() as conn:
        assert (
            conn.exec_driver_sql(
                "SELECT image_url FROM products WHERE product_key = 'kurly:101:999'"
            ).scalar_one()
            == "/media/products/old.jpg"
        )


def test_crawler_default_disabled_and_batch_rollback(client: TestClient) -> None:
    with TestClient(create_app(Settings(_env_file=None))) as disabled:
        assert disabled.post(CRAWLER_BATCH, json={}).status_code == 404
    item = CRAWLER_ITEM
    payload = {"source": "kurly", "items": [item]}
    for invalid in (
        [item, item],
        [item | {"source_id": "a" * 50}],
        [item | {"image_url": "https://images.test/a"}],
        [item | {"image_url": "/media/products/crawler/../a.jpg"}],
    ):
        assert (
            client.post(CRAWLER_BATCH, json=payload | {"items": invalid}).status_code
            == 422
        )
    invalid = item | {"source_id": "456", "category_code": "unknown"}
    response = client.post(CRAWLER_BATCH, json=payload | {"items": [item, invalid]})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_CATEGORY"
    with client.app.state.database.connect() as conn, conn.begin():
        conn.exec_driver_sql("""
            CREATE TRIGGER crawler_test_fail BEFORE INSERT ON products
            WHEN NEW.product_key = 'kurly:456'
            BEGIN SELECT RAISE(ABORT, 'test constraint'); END
        """)
    payload["items"] = [item, item | {"source_id": "456"}]
    assert client.post(CRAWLER_BATCH, json=payload).status_code == 409
    assert (
        client.get("/api/internal/crawler-products", params={"source": "kurly"}).json()
        == []
    )


def test_user_requires_dedicated_database() -> None:
    settings = Settings(
        _env_file=None, database_url=SecretStr("mysql+pymysql://test@localhost/enshora")
    )
    with pytest.raises(ValueError, match="enshora_user"):
        settings.get_database_url()
    settings.user_db_name = "enshora_user"
    assert settings.get_database_url().database == "enshora_user"


def test_broadcast_projection_uses_row_id_and_ignores_replayed_updates(
    client: TestClient,
) -> None:
    with client.app.state.database.connect() as conn, conn.begin():
        broadcast = {"id": 999, "route_key": "from-live", "title": "Live 방송"}
        assert apply_event(conn, BROADCAST_TOPIC, {"op": "c", "after": broadcast}, 0, 1)
        link = {"id": 1000, "broadcast_id": 999, "product_id": 1}
        second = link | {"id": 1001, "product_id": 4}
        assert apply_event(conn, LINK_TOPIC, {"op": "c", "after": link}, 0, 2)
        assert apply_event(conn, LINK_TOPIC, {"op": "c", "after": second}, 0, 3)
        assert apply_event(conn, LINK_TOPIC, {"op": "d", "before": link}, 0, 4)
        assert not apply_event(conn, LINK_TOPIC, None, 0, 5)
        assert not apply_event(conn, LINK_TOPIC, {"op": "u", "after": link}, 0, 2)
        assert conn.exec_driver_sql(
            "SELECT id, is_deleted FROM broadcast_product_catalog WHERE broadcast_id=999 ORDER BY id"
        ).all() == [(1000, 1), (1001, 0)]


def test_search(client: TestClient) -> None:
    listing = client.get("/api/products?limit=1").json()
    assert listing["next_after_id"] == 1
    assert "channel_id" not in listing["items"][0]
    first = client.get("/api/products/search", params={"q": "한우", "limit": 1}).json()
    second = client.get(
        "/api/products/search",
        params={
            "q": "한우",
            "limit": 1,
            "after_id": first["next_after_id"],
        },
    ).json()
    assert first["items"][0]["id"] < second["items"][0]["id"]
    assert first["total_count"] == second["total_count"] == 2
    assert first["items"][0]["broadcast_key"] == "115"
    assert all("channel_id" not in item for item in first["items"] + second["items"])


def test_search_with_category(client: TestClient) -> None:
    result = client.get(
        "/api/products/search", params={"q": "우", "category": "meat"}
    ).json()
    assert [item["id"] for item in result["items"]] == [1, 4]
    assert result["total_count"] == 2


def test_search_offset(client: TestClient) -> None:
    url = "/api/products/search"
    params = {"q": "한우", "limit": 1}
    total_count = client.get(url, params=params).json()["total_count"]
    ids = []
    for offset in range(total_count):
        result = client.get(url, params={**params, "offset": offset}).json()
        assert result["total_count"] == total_count
        ids.extend(item["id"] for item in result["items"])
    assert len(ids) == len(set(ids)) == total_count == 2
    assert ids == sorted(ids)
    for offset in (total_count + 1, 10**20):
        end = client.get(url, params={**params, "offset": offset}).json()
        assert end == {"items": [], "next_after_id": None, "total_count": total_count}


def test_search_elasticsearch_keeps_product_page_contract(client: TestClient) -> None:
    url = "/api/products/search"
    params = {"q": " 한우 ", "category": "meat", "after_id": 1, "limit": 1}
    expected = client.get(url, params=params).json()
    item = expected["items"][0]

    def search(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/products/_search"
        assert request.url.params["allow_partial_search_results"] == "false"
        body = json.loads(request.content)
        assert body["query"]["bool"]["filter"] == [
            {"wildcard": {"name.keyword": "*한우*"}},
            {"term": {"category_id": item["category_id"]}},
        ]
        assert body["post_filter"] == {"range": {"id": {"gt": 1}}}
        assert body["aggs"] == {"total_count": {"filter": {"match_all": {}}}}
        return httpx.Response(
            200,
            json={
                "timed_out": False,
                "_shards": {"failed": 0},
                "aggregations": {"total_count": {"doc_count": 2}},
                "hits": {
                    "hits": [
                        {"_source": {k: item[k] for k in ("id", "name", "category_id")}}
                    ]
                },
            },
        )

    with httpx.Client(
        base_url="http://es.invalid/products/", transport=httpx.MockTransport(search)
    ) as es:
        client.app.state.product_search_es = es
        assert client.get(url, params=params).json() == expected


@pytest.mark.parametrize("failure", ["unavailable", "partial", "stale"])
def test_search_elasticsearch_falls_back_to_existing_sql(
    client: TestClient, failure: str
) -> None:
    url = "/api/products/search"
    params = {"q": "한우", "offset": 1}
    expected = client.get(url, params=params).json()
    calls = 0

    def search(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if failure == "unavailable":
            return httpx.Response(503)
        return httpx.Response(
            200,
            json={
                "timed_out": failure == "partial",
                "_shards": {"failed": 0},
                "aggregations": {"total_count": {"doc_count": 2}},
                "hits": {"hits": [{"_source": {"id": 4, "name": "변경 전 이름"}}]},
            },
        )

    with httpx.Client(
        base_url="http://es.invalid/products/", transport=httpx.MockTransport(search)
    ) as es:
        client.app.state.product_search_es = es
        assert client.get(url, params=params).json() == expected
        assert calls == 1
        for legacy in ({"q": "한_"}, {"q": "한우", "offset": 10**20}):
            assert client.get(url, params=legacy).status_code == 200
        assert calls == 1


def test_product_detail(client: TestClient) -> None:
    response = client.get("/api/products/2")
    assert response.status_code == 200
    product = response.json()
    assert product["id"] == 2
    assert product["price"] == product["sale_price"]
    assert product["broadcast_key"] == "116"
    assert product["broadcast_title"] == "셰프의 식재료 3화 🥚 계란 with 장희은 셰프님"
    assert (product["category_code"], product["category_name"]) == ("meat", "축산물")
    assert [item["id"] for item in product["related_products"]] == [1, 4]
    assert {item["broadcast_key"] for item in product["related_products"]} == {"115"}
    assert "channel_id" not in product
    assert "channel_id" not in product["related_products"][0]


def test_product_category_filter_keeps_cursor(client: TestClient) -> None:
    first = client.get("/api/products", params={"category": "meat", "limit": 2})
    assert first.status_code == 200
    assert [item["id"] for item in first.json()["items"]] == [1, 2]
    assert first.json()["next_after_id"] == 2
    second = client.get(
        "/api/products", params={"category": "meat", "after_id": 2, "limit": 2}
    ).json()
    assert [item["id"] for item in second["items"]] == [4]
    assert second["next_after_id"] is None
    assert client.get("/api/products?category=missing").json() == {
        "items": [],
        "next_after_id": None,
    }


def test_product_not_found(client: TestClient) -> None:
    response = client.get("/api/products/999999")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def product_payload() -> dict:
    return {
        "product_key": "test",
        "name": "테스트",
        "list_price": 2010,
        "discount_rate": 50,
        "stock_qty": 99,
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
            denied = client.request(
                method,
                path,
                json=product_payload(),
                headers={"Authorization": f"Bearer {token}"},
            )
            assert denied.status_code == expected
    created = client.post(
        "/api/products", json=product_payload(), headers=admin_headers
    )
    assert created.status_code == 201
    assert created.json()["category_id"] is None
    updated = client.put(
        f"/api/products/{created.json()['id']}",
        json=product_payload(),
        headers=admin_headers,
    )
    assert updated.status_code == 200


def test_product_category_write_and_clear(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    data = product_payload()
    created = client.post(
        "/api/products", json=data | {"category_id": 18}, headers=admin_headers
    )
    assert created.status_code == 201
    path = f"/api/products/{created.json()['id']}"
    detail = client.get(path).json()
    assert detail["broadcast_key"] is None
    assert detail["category_code"] == "dairy"
    assert [item["id"] for item in detail["related_products"]] == [3]

    unchanged = client.put(path, json=data, headers=admin_headers)
    assert unchanged.status_code == 200
    assert unchanged.json()["category_id"] == 18
    invalid = data | {"category_id": 9999}
    assert (
        client.post("/api/products", json=invalid, headers=admin_headers).status_code
        == 422
    )
    rejected = client.put(path, json=invalid, headers=admin_headers)
    assert rejected.status_code == 422
    assert rejected.json()["error"]["code"] == "INVALID_CATEGORY"
    assert client.get(path).json()["category_id"] == 18

    reassigned = client.put(
        path, json=data | {"category_id": 12}, headers=admin_headers
    )
    assert reassigned.status_code == 200
    assert reassigned.json()["category_id"] == 12
    cleared = client.put(path, json=data | {"category_id": None}, headers=admin_headers)
    assert cleared.status_code == 200
    assert cleared.json()["category_id"] is None
    detail = client.get(path).json()
    assert detail["category_code"] is detail["category_name"] is None
    assert detail["related_products"] == []


@pytest.mark.usefixtures("legacy_product_channel")
def test_product_update_preserves_broadcast_links(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    with client.app.state.database.connect() as conn, conn.begin():
        conn.exec_driver_sql("""
            INSERT INTO broadcast_product_catalog
                (id, broadcast_id, product_id, source_partition, source_offset)
            VALUES (5, 116, 1, 0, -1)
            """)
    path = "/api/products/2"
    data = {"product_key": "demo-2", "name": "수정한 계란", "list_price": 9000}
    schema = client.get("/openapi.json").json()["components"]["schemas"]
    assert "channel_id" not in schema["ProductInput"]["properties"]
    for payload in [data, data | {"channel_id": 2}]:
        updated = client.put(path, json=payload, headers=admin_headers)
        assert updated.status_code == 200
        assert updated.json()["id"] == 2
        assert "channel_id" not in updated.json()
        with client.app.state.database.connect() as conn:
            stored = conn.exec_driver_sql(
                "SELECT channel_id FROM products WHERE id = 2"
            )
            assert stored.scalar_one() == 1

    detail = client.get(path).json()
    assert detail["broadcast_key"] == "116"
    assert [item["id"] for item in detail["related_products"]] == [1, 4]
    assert all("channel_id" not in item for item in detail["related_products"])


@pytest.mark.parametrize("source_broadcast_id", [None, 116])
@pytest.mark.parametrize("existing_product", [True, False])
def test_cart_and_orders(
    member: TestClient,
    admin_headers: dict[str, str],
    source_broadcast_id: int | None,
    existing_product: bool,
) -> None:
    data = {
        "product_key": "test",
        "name": "테스트",
        "list_price": 2010,
        "discount_rate": 50,
        "stock_qty": 99,
    }
    if existing_product:
        saved = member.put("/api/products/2", json=data, headers=admin_headers)
        assert saved.status_code == 200
    else:
        saved = member.post("/api/products", json=data, headers=admin_headers)
        assert saved.status_code == 201
    product = saved.json()
    assert "channel_id" not in product
    assert product["sale_price"] == 1010
    product_path = f"/api/products/{product['id']}"
    detail = member.get(product_path)
    assert detail.status_code == 200
    assert "channel_id" not in detail.json()
    item = {"product_id": product["id"], "quantity": 50}
    if source_broadcast_id is not None:
        item["source_broadcast_id"] = source_broadcast_id
    path = f"/api/cart/items/{product['id']}"
    for _ in range(2):
        cart = member.post("/api/cart/items", json=item).json()
    assert cart["items"][0]["quantity"] == 99
    assert "channel_name" not in cart["items"][0]
    assert "channel_name" not in member.get("/api/cart").json()["items"][0]
    assert member.patch(path, json={"quantity": 100}).status_code == 422
    assert member.delete(path).json()["items"] == []
    member.post("/api/cart/items", json=item)
    cart = member.patch(path, json={"quantity": 2}).json()
    assert "channel_name" not in cart["items"][0]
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
        product_path,
        json={**data, "list_price": 9000},
        headers=admin_headers,
    )
    assert updated.status_code == 200
    assert updated.json()["sale_price"] == 4500
    orders = member.get("/api/orders").json()
    assert orders == [response.json()]
    assert orders[0]["items"][0]["list_price_snapshot"] == 2010
    assert orders[0]["items"][0]["source_broadcast_id"] == source_broadcast_id


@pytest.mark.parametrize(
    ("product_prices", "subtotal", "shipping_fee"),
    [
        ([(5_000, 0, True)], 5_000, 0),
        ([(5_000, 0, False), (5_000, 0, False)], 10_000, 3_000),
        ([(39_980, 50, False), (10_000, 0, True)], 29_990, 3_000),
        ([(40_000, 50, False), (10_000, 0, True)], 30_000, 0),
        ([(25_000, 0, False), (25_000, 0, False)], 50_000, 0),
    ],
)
def test_order_shipping_fee(
    member: TestClient,
    product_prices: list[tuple[int, int, bool]],
    subtotal: int,
    shipping_fee: int,
) -> None:
    empty = member.get("/api/cart").json()
    assert empty["subtotal"] == empty["shipping_fee"] == empty["total_amount"] == 0

    with member.app.state.database.connect() as conn, conn.begin():
        conn.exec_driver_sql(
            """UPDATE products
               SET list_price = ?, discount_rate = ?, is_free_shipping = ?
               WHERE id = ?""",
            [(*product, index) for index, product in enumerate(product_prices, 1)],
        )
    for product_id in range(1, len(product_prices) + 1):
        response = member.post(
            "/api/cart/items", json={"product_id": product_id, "quantity": 1}
        )
        assert response.status_code == 200

    cart = member.get("/api/cart").json()
    assert cart["subtotal"] == subtotal
    assert cart["shipping_fee"] == shipping_fee
    assert cart["total_amount"] == subtotal + shipping_fee

    response = member.post("/api/orders")
    assert response.status_code == 201
    order = response.json()
    assert order["shipping_fee"] == shipping_fee
    assert order["total_amount"] == cart["total_amount"]
    assert member.get("/api/orders").json() == [order]


def test_checkout_rollback(member: TestClient) -> None:
    member.post("/api/cart/items", json={"product_id": 1, "quantity": 1})
    with member.app.state.database.connect() as conn:
        conn.exec_driver_sql("""CREATE TRIGGER fail_snapshot BEFORE INSERT ON order_items
                                BEGIN SELECT RAISE(ABORT,'snapshot'); END""")
    assert member.post("/api/orders").status_code == 409
    assert member.get("/api/orders").json() == []
    assert member.get("/api/cart").json()["items"][0]["quantity"] == 1


def test_checkout_uses_current_user_stock(member: TestClient) -> None:
    member.post("/api/cart/items", json={"product_id": 1, "quantity": 2})
    with member.app.state.database.connect() as conn, conn.begin():
        conn.exec_driver_sql("UPDATE products SET stock_qty = 1 WHERE id = 1")
    result = member.post("/api/orders")
    assert result.status_code == 409
    assert result.json()["error"]["code"] == "INSUFFICIENT_STOCK"
    assert member.get("/api/orders").json() == []
    assert member.get("/api/cart").json()["items"][0]["quantity"] == 2


def test_test_payment_and_refund(member: TestClient) -> None:
    items_path = "/api/cart/items"
    payment_path = "/api/orders/test-payments"
    product_path = "/api/products/1"
    item = {"product_id": 1, "quantity": 2, "source_broadcast_id": 115}
    with member.app.state.database.connect() as conn, conn.begin():
        conn.exec_driver_sql(
            """UPDATE products
               SET list_price = 5000, discount_rate = 0, is_free_shipping = 0
               WHERE id = 1"""
        )
    cart = member.post(items_path, json=item).json()
    stock = member.get(product_path).json()["stock_qty"]
    assert cart["subtotal"] == 10_000
    assert cart["shipping_fee"] == 3_000
    assert cart["total_amount"] == 13_000
    payment = {"request_id": str(uuid4()), "total_amount": cart["total_amount"]}
    assert member.post(payment_path, json=payment).status_code == 404
    member.app.state.settings.test_payment_enabled = True

    wrong_amount = payment | {"total_amount": cart["subtotal"]}
    response = member.post(payment_path, json=wrong_amount)
    assert response.json()["error"]["code"] == "PAYMENT_AMOUNT_CHANGED"
    assert member.get("/api/cart").json() == cart
    assert member.get("/api/orders").json() == []

    response = member.post(payment_path, json=payment)
    assert response.status_code == 201
    order = response.json()
    assert order["status"] == "paid"
    assert "is_stock_deducted" not in order
    assert member.get(product_path).json()["stock_qty"] == stock - 2
    assert order["shipping_fee"] == 3_000
    assert order["total_amount"] == 13_000
    assert order["payment_kind"] == "test"
    assert order["paid_at"]
    assert order["cancelled_at"] is order["refunded_at"] is None
    assert order["items"][0]["quantity"] == 2
    assert order["items"][0]["source_broadcast_id"] == 115
    assert member.get("/api/cart").json()["items"] == []

    new_cart = member.post(items_path, json=item).json()
    assert new_cart["items"][0]["quantity"] == 2
    assert member.post(payment_path, json=payment).json() == order
    assert member.post(payment_path, json=wrong_amount).status_code == 409
    assert member.get("/api/cart").json() == new_cart
    assert member.get("/api/orders").json() == [order]
    assert member.get(product_path).json()["stock_qty"] == stock - 2

    order_path = f"/api/orders/{order['id']}"
    assert member.post(f"{order_path}/cancellations").status_code == 409
    refund_path = f"{order_path}/refunds"
    response = member.post(refund_path)
    assert response.status_code == 200
    refund = response.json()
    assert refund["status"] == "refunded"
    assert refund["shipping_fee"] == order["shipping_fee"]
    assert refund["total_amount"] == order["total_amount"]
    assert refund["paid_at"] == order["paid_at"]
    assert refund["refunded_at"]
    assert member.get(product_path).json()["stock_qty"] == stock
    assert member.post(refund_path).json() == refund
    assert member.post(payment_path, json=payment).json() == refund
    assert member.get("/api/orders").json() == [refund]
    assert member.get(product_path).json()["stock_qty"] == stock


def test_test_payment_rolls_back_if_snapshot_fails(member: TestClient) -> None:
    member.app.state.settings.test_payment_enabled = True
    for product_id in (1, 2):
        member.post("/api/cart/items", json={"product_id": product_id, "quantity": 1})
    cart = member.get("/api/cart").json()
    with member.app.state.database.connect() as conn:
        conn.exec_driver_sql("""CREATE TRIGGER fail_payment_snapshot BEFORE INSERT ON order_items
                                BEGIN SELECT RAISE(ABORT,'snapshot'); END""")
    response = member.post(
        "/api/orders/test-payments",
        json={"request_id": str(uuid4()), "total_amount": cart["total_amount"]},
    )
    assert response.status_code == 409
    assert member.get("/api/cart").json() == cart
    assert member.get("/api/orders").json() == []


def test_test_payment_rejects_insufficient_stock(member: TestClient) -> None:
    member.app.state.settings.test_payment_enabled = True
    with member.app.state.database.connect() as conn, conn.begin():
        conn.exec_driver_sql("UPDATE products SET stock_qty = 1 WHERE id = 1")
    cart = member.post("/api/cart/items", json={"product_id": 1, "quantity": 2}).json()
    response = member.post(
        "/api/orders/test-payments",
        json={"request_id": str(uuid4()), "total_amount": cart["total_amount"]},
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "INSUFFICIENT_STOCK"
    assert member.get("/api/cart").json() == cart
    assert member.get("/api/orders").json() == []


def test_refund_rolls_back_if_stock_restore_fails(member: TestClient) -> None:
    member.app.state.settings.test_payment_enabled = True
    stock = {
        product_id: member.get(f"/api/products/{product_id}").json()["stock_qty"]
        for product_id in (1, 2)
    }
    for product_id in stock:
        member.post("/api/cart/items", json={"product_id": product_id, "quantity": 1})
    cart = member.get("/api/cart").json()
    response = member.post(
        "/api/orders/test-payments",
        json={"request_id": str(uuid4()), "total_amount": cart["total_amount"]},
    )
    assert response.status_code == 201
    order = response.json()
    with member.app.state.database.connect() as conn:
        conn.exec_driver_sql("""CREATE TRIGGER fail_stock_restore BEFORE UPDATE ON products
                                WHEN OLD.id = 2 BEGIN SELECT RAISE(ABORT,'stock'); END""")
    assert member.post(f"/api/orders/{order['id']}/refunds").status_code == 409
    assert member.get("/api/orders").json() == [order]
    for product_id, before in stock.items():
        product = member.get(f"/api/products/{product_id}").json()
        assert product["stock_qty"] == before - 1


def test_refund_legacy_payment_keeps_stock(member: TestClient) -> None:
    stock = member.get("/api/products/1").json()["stock_qty"]
    member.post("/api/cart/items", json={"product_id": 1, "quantity": 2})
    order_id = member.post("/api/orders").json()["id"]
    with member.app.state.database.connect() as conn, conn.begin():
        conn.exec_driver_sql(
            "UPDATE orders SET status = 'paid', payment_kind = 'test' WHERE id = ?",
            (order_id,),
        )
    response = member.post(f"/api/orders/{order_id}/refunds")
    assert response.status_code == 200
    assert response.json()["status"] == "refunded"
    assert member.get("/api/products/1").json()["stock_qty"] == stock


def test_cancel_order_and_reject_other_members(member: TestClient) -> None:
    stock = member.get("/api/products/1").json()["stock_qty"]
    member.post("/api/cart/items", json={"product_id": 1, "quantity": 1})
    order = member.post("/api/orders").json()
    order_path = f"/api/orders/{order['id']}"
    cancel_path = f"{order_path}/cancellations"
    refund_path = f"{order_path}/refunds"
    assert order["status"] == "pending"
    assert member.get("/api/products/1").json()["stock_qty"] == stock
    assert order["paid_at"] is None
    assert member.post(refund_path).status_code == 409

    other = {"login_id": "other", "password": "test-password"}
    assert (
        member.post(
            "/api/signup", json=other | {"email": "other@example.org"}
        ).status_code
        == 201
    )
    token = member.post("/api/login", json=other).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert member.post(cancel_path, headers=headers).status_code == 404
    assert member.post(refund_path, headers=headers).status_code == 404

    response = member.post(cancel_path)
    assert response.status_code == 200
    cancelled = response.json()
    assert cancelled["status"] == "cancelled"
    assert cancelled["cancelled_at"]
    assert cancelled["paid_at"] is cancelled["refunded_at"] is None
    assert member.post(cancel_path).json() == cancelled
    assert member.get("/api/orders").json() == [cancelled]
    assert member.get("/api/products/1").json()["stock_qty"] == stock


def test_broadcast_product_views(client: TestClient) -> None:
    path = "/api/product-views"
    view = {"view_id": str(uuid4()), "product_id": 1, "broadcast_id": 115}
    assert client.get("/api/products/1").status_code == 200
    assert client.post(path, json=view | {"broadcast_id": 116}).status_code == 404
    assert client.post(path, json=view).status_code == 204
    assert client.post(path, json=view).status_code == 204
    assert client.post(path, json=view | {"product_id": 4}).status_code == 409

    second_view = view | {"view_id": str(uuid4())}
    assert client.post(path, json=second_view).status_code == 204
    with client.app.state.database.connect() as conn, conn.begin():
        assert conn.exec_driver_sql("SELECT COUNT(*) FROM product_views").scalar() == 2
        conn.exec_driver_sql(
            "UPDATE broadcast_catalog SET is_deleted = 1 WHERE id = 115"
        )
    assert client.post(path, json=second_view).status_code == 204
    assert client.post(path, json=view | {"view_id": str(uuid4())}).status_code == 404
