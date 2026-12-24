import json
import logging
from collections.abc import AsyncIterator, Callable
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest
from confluent_kafka import KafkaException
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr
from sqlalchemy import text

from app.core.config import ProductDbLayout, Settings
from user.main import create_app

pytestmark = pytest.mark.anyio

PRODUCTS_PATH = "/api/products"
NEW_PRODUCT = {
    "product_key": "kit",
    "broadcast_id": 1,
    "name": "버섯 파스타",
    "price": 12900,
}
UPDATE = {
    "name": "버섯 파스타 2인분",
    "price": 9900,
    "description": None,
    "image_url": None,
}


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def producer(monkeypatch: pytest.MonkeyPatch) -> Mock:
    producer = Mock()
    monkeypatch.setattr(
        "user.product.product_events.Producer", Mock(return_value=producer)
    )
    return producer


@pytest.fixture(params=["legacy", "split"])
def product_layout(request: pytest.FixtureRequest) -> ProductDbLayout:
    return "split" if request.param == "split" else "legacy"


@pytest.fixture
def app(producer: Mock, tmp_path: Path, product_layout: ProductDbLayout) -> FastAPI:
    app = create_app(
        Settings(
            _env_file=None,
            database_url=SecretStr(f"sqlite:///{(tmp_path / 'write.db').as_posix()}"),
            product_db_layout=product_layout,
            kafka_bootstrap_servers="kafka.test:9092",
            kafka_product_topic="product-events",
        )
    )
    broadcast_table = (
        "broadcast_catalog" if product_layout == "split" else "live_broadcasts"
    )
    product_broadcast_key = (
        "" if product_layout == "split" else "broadcast_key TEXT NOT NULL, "
    )
    with app.state.database.get_engine().begin() as connection:
        for statement in (
            (
                f"CREATE TABLE {broadcast_table} (id INTEGER PRIMARY KEY, "
                "broadcast_key TEXT NOT NULL, title TEXT NOT NULL)"
            ),
            (
                "CREATE TABLE live_products (id INTEGER PRIMARY KEY, "
                "product_key TEXT NOT NULL UNIQUE, broadcast_id INTEGER NOT NULL, "
                f"{product_broadcast_key}name TEXT NOT NULL, price INTEGER NOT NULL, "
                "description TEXT, image_url TEXT, "
                "created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, "
                "updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP)"
            ),
            f"INSERT INTO {broadcast_table} VALUES (1, 'pasta', '파스타 방송')",
        ):
            connection.execute(text(statement))
    return app


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with (
        app.router.lifespan_context(app),
        AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as client,
    ):
        yield client


def count_products(app: FastAPI) -> int:
    with app.state.database.connect() as connection:
        return connection.execute(
            text("SELECT COUNT(*) FROM live_products")
        ).scalar_one()


async def test_product_detail_lists_only_other_products_from_same_broadcast(
    app: FastAPI, client: AsyncClient, producer: Mock, product_layout: ProductDbLayout
) -> None:
    broadcast_table = (
        "broadcast_catalog" if product_layout == "split" else "live_broadcasts"
    )
    key_column = "" if product_layout == "split" else ", broadcast_key"
    key_value = "" if product_layout == "split" else ", :broadcast_key"
    with app.state.database.get_engine().begin() as connection:
        connection.execute(
            text(f"INSERT INTO {broadcast_table} VALUES (2, 'other', '다른 방송')")
        )
        connection.execute(
            text(
                "INSERT INTO live_products "
                f"(id, product_key, broadcast_id{key_column}, name, price) "
                f"VALUES (:id, :key, :broadcast_id{key_value}, '상품', 12900)"
            ),
            [
                {
                    "id": product_id,
                    "key": f"item-{product_id}",
                    "broadcast_id": 1 if product_id != 2 else 2,
                    "broadcast_key": "pasta" if product_id != 2 else "other",
                }
                for product_id in range(1, 8)
            ],
        )

    search = await client.get(f"{PRODUCTS_PATH}/search", params={"q": "상품"})
    assert search.status_code == 200
    product = search.json()["items"][0]
    assert product["id"] == 1
    assert product["broadcast_key"] == "pasta"
    response = await client.get(f"{PRODUCTS_PATH}/{product['id']}")
    assert response.status_code == 200
    assert response.json()["broadcast_title"] == "파스타 방송"
    related = response.json()["related_products"]
    assert [item["id"] for item in related] == [3, 4, 5, 6]
    assert related[0] == {"id": 3, "name": "상품", "price": 12900, "image_url": None}
    response = await client.get(f"{PRODUCTS_PATH}/2")
    assert response.status_code == 200
    assert response.json()["related_products"] == []
    producer.produce.assert_not_called()


async def test_create_and_update_publish_committed_product(
    app: FastAPI, client: AsyncClient, producer: Mock
) -> None:
    committed: list[int] = []
    # 별도 연결에서 보이는 행 수로 커밋 이후에 발행하는지 확인합니다.
    producer.produce.side_effect = lambda *args, **kwargs: committed.append(
        count_products(app)
    )

    created = await client.post(PRODUCTS_PATH, json=NEW_PRODUCT)
    assert created.status_code == 201
    product = created.json()
    assert product["broadcast_key"] == "pasta"
    assert product["broadcast_title"] == "파스타 방송"

    updated = await client.put(f"{PRODUCTS_PATH}/{product['id']}", json=UPDATE)
    assert updated.status_code == 200
    assert updated.json()["price"] == 9900

    assert committed == [1, 1]
    calls = producer.produce.call_args_list
    assert [call.args for call in calls] == [("product-events",)] * 2
    assert {call.kwargs["key"] for call in calls} == {str(product["id"]).encode()}
    assert [json.loads(call.kwargs["value"]) for call in calls] == [
        {"op": "c", "before": None, "after": product},
        {"op": "u", "before": None, "after": updated.json()},
    ]


@pytest.mark.parametrize(
    ("method", "path", "body", "status", "code"),
    [
        ("POST", "", {**NEW_PRODUCT, "broadcast_id": 99}, 404, "BROADCAST_NOT_FOUND"),
        ("PUT", "/99", UPDATE, 404, "PRODUCT_NOT_FOUND"),
        ("POST", "", {**NEW_PRODUCT, "price": -1}, 422, "VALIDATION_ERROR"),
        ("POST", "", {**NEW_PRODUCT, "name": "  "}, 422, "VALIDATION_ERROR"),
        (
            "POST",
            "",
            {**NEW_PRODUCT, "image_url": "javascript:alert(1)"},
            422,
            "VALIDATION_ERROR",
        ),
        ("PUT", "/1", {"name": "이름", "price": 1}, 422, "VALIDATION_ERROR"),
    ],
)
async def test_rejected_write_does_not_publish(
    client: AsyncClient,
    producer: Mock,
    method: str,
    path: str,
    body: dict[str, Any],
    status: int,
    code: str,
) -> None:
    response = await client.request(method, PRODUCTS_PATH + path, json=body)
    assert response.status_code == status
    assert response.json()["error"]["code"] == code
    producer.produce.assert_not_called()


async def test_duplicate_product_key(
    app: FastAPI, client: AsyncClient, producer: Mock
) -> None:
    assert (await client.post(PRODUCTS_PATH, json=NEW_PRODUCT)).status_code == 201
    duplicate = await client.post(PRODUCTS_PATH, json=NEW_PRODUCT)
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "PRODUCT_ALREADY_EXISTS"
    assert count_products(app) == 1
    producer.produce.assert_called_once()


def report_delivery_error(
    *args: Any, on_delivery: Callable[..., None], **_: Any
) -> None:
    on_delivery("broker unavailable", None)


@pytest.mark.parametrize(
    "failure", [BufferError("full"), KafkaException("down"), report_delivery_error]
)
async def test_publish_failure_keeps_saved_product(
    app: FastAPI,
    client: AsyncClient,
    producer: Mock,
    caplog: pytest.LogCaptureFixture,
    failure: Any,
) -> None:
    producer.produce.side_effect = failure
    with caplog.at_level(logging.ERROR):
        response = await client.post(PRODUCTS_PATH, json=NEW_PRODUCT)
    assert response.status_code == 201
    assert count_products(app) == 1
    assert f"product_id={response.json()['id']}" in caplog.text


async def test_missing_kafka_settings_keeps_saved_product(
    app: FastAPI,
    client: AsyncClient,
    producer: Mock,
    caplog: pytest.LogCaptureFixture,
) -> None:
    app.state.settings.kafka_bootstrap_servers = None
    response = await client.post(PRODUCTS_PATH, json=NEW_PRODUCT)
    assert response.status_code == 201
    assert "Kafka 설정이 없어" in caplog.text
    producer.produce.assert_not_called()


async def test_cors_allows_put(client: AsyncClient) -> None:
    response = await client.options(
        f"{PRODUCTS_PATH}/1",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "PUT",
        },
    )
    assert response.status_code == 200
