from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from httpx import ASGITransport, AsyncClient
from sqlalchemy import inspect, text

from app.core.config import Settings
from app.db.connection import Database
from app.main import create_app

BACKEND_DIR = Path(__file__).resolve().parents[2]
SEARCH_PATH = "/api/products/search"
PRODUCTS_PATH = "/api/products"


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
async def client(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> AsyncIterator[AsyncClient]:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv(
        "DATABASE_URL", f"sqlite:///{(tmp_path / 'products.db').as_posix()}"
    )
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    # SQLite에서는 상품 검색에 필요한 기존 상품 테이블을 준비합니다.
    command.upgrade(config, "20261218_live_products")

    app = create_app(Settings())
    database: Database = app.state.database
    with database.get_engine().begin() as connection:
        connection.execute(
            text(
                "INSERT INTO live_products (product_key, broadcast_key, name, price) "
                "VALUES ('offer', 'market', :name, 3000)"
            ),
            {"name": "셰프의 10%_특가! '토마토'"},
        )

    try:
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as test_client:
            yield test_client
    finally:
        database.dispose()
        command.downgrade(config, "base")
        try:
            assert not inspect(database.get_engine()).has_table("live_products")
        finally:
            database.dispose()


@pytest.mark.anyio
async def test_partial_name_search_and_cursor(client: AsyncClient) -> None:
    first = await client.get(SEARCH_PATH, params={"q": "  버섯  ", "limit": 1})
    assert first.status_code == 200
    page = first.json()
    assert len(page["items"]) == 1
    assert page["items"][0]["name"] == "버섯 크림 파스타 밀키트"
    assert page["items"][0]["broadcast_key"] == "pasta"
    assert page["items"][0]["product_key"] == "pastaKit"
    assert page["next_after_id"] == page["items"][0]["id"]

    second = await client.get(
        SEARCH_PATH, params={"q": "버섯", "limit": 1, "after_id": page["next_after_id"]}
    )
    assert second.status_code == 200
    assert [item["name"] for item in second.json()["items"]] == ["갈색 양송이버섯"]
    assert second.json()["next_after_id"] is None


@pytest.mark.anyio
@pytest.mark.parametrize("keyword", ["%", "_", "!", "'토마토'"])
async def test_like_special_characters_are_literal(
    client: AsyncClient, keyword: str
) -> None:
    response = await client.get(SEARCH_PATH, params={"q": keyword})
    assert response.status_code == 200
    assert [item["product_key"] for item in response.json()["items"]] == ["offer"]


@pytest.mark.anyio
async def test_no_matches(client: AsyncClient) -> None:
    response = await client.get(SEARCH_PATH, params={"q": "바나나"})
    assert response.status_code == 200
    assert response.json() == {"items": [], "next_after_id": None}


@pytest.mark.anyio
async def test_product_list_uses_database_and_cursor(client: AsyncClient) -> None:
    first = await client.get(PRODUCTS_PATH, params={"limit": 2})
    assert first.status_code == 200
    first_page = first.json()
    assert [item["product_key"] for item in first_page["items"]] == [
        "tomatoes",
        "herbs",
    ]
    assert first_page["next_after_id"] == first_page["items"][-1]["id"]

    second = await client.get(
        PRODUCTS_PATH,
        params={"after_id": first_page["next_after_id"], "limit": 2},
    )
    assert second.status_code == 200
    assert [item["product_key"] for item in second.json()["items"]] == [
        "pastaKit",
        "mushrooms",
    ]
    assert second.json()["next_after_id"] is not None


@pytest.mark.anyio
async def test_product_list_rejects_invalid_parameters(client: AsyncClient) -> None:
    response = await client.get(PRODUCTS_PATH, params={"limit": 51})
    assert response.status_code == 422


@pytest.mark.anyio
@pytest.mark.parametrize(
    "params",
    [
        {},
        {"q": "  "},
        {"q": "x" * 81},
        {"q": "버섯", "limit": 51},
        {"q": "버섯", "after_id": -1},
    ],
)
async def test_invalid_search_parameters(
    client: AsyncClient, params: dict[str, str | int]
) -> None:
    response = await client.get(SEARCH_PATH, params=params)
    assert response.status_code == 422
