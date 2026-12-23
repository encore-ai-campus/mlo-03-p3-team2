import sys
from pathlib import Path
from unittest.mock import Mock

import pytest
from app.core.config import Settings
from app.main import create_app
from httpx import ASGITransport, AsyncClient

from crawlers import import_kurly
from crawlers.import_kurly import Product, parse_card, save_products


def test_parses_fixed_and_starting_sale_prices() -> None:
    assert parse_card("/goods/123", " 우리밀  식빵 ", ["7,900원"]) == Product(
        "123", "우리밀 식빵", 7900
    )
    assert parse_card("/goods/123", "우리밀 식빵", ["7,900원~"]) == Product(
        "123", "우리밀 식빵", 7900
    )


@pytest.mark.parametrize(
    ("image_url", "expected"),
    [
        ("https://image.test/1.jpg", "https://image.test/1.jpg"),
        ("", None),
        ("data:image/gif;base64,AAAA", None),
        ("https://image.test/" + "a" * 2048, None),
    ],
)
def test_keeps_only_storable_image_url(image_url: str, expected: str | None) -> None:
    product = parse_card("/goods/123", "감자", ["3,900원"], image_url)
    assert product is not None
    assert product.image_url == expected


def test_saves_source_image_and_falls_back_to_broadcast_image(tmp_path: Path) -> None:
    (tmp_path / "12_907_vegetable.png").touch()
    connection = Mock()
    connection.execute.return_value.scalar_one_or_none.return_value = 12
    source_image = "https://image.test/1.jpg"

    save_products(
        connection,
        {"907": [Product("1", "감자", 3900, source_image), Product("2", "양파", 4900)]},
        tmp_path,
    )

    rows = connection.execute.call_args.args[1]
    assert [row["image_url"] for row in rows] == [
        source_image,
        "/api/products/images/12",
    ]


def test_uses_lowest_valid_sale_price() -> None:
    assert parse_card(
        "/goods/123",
        "우리밀 식빵",
        ["12,900원", "7,900원", "5,900원~", "2,147,483,648원"],
    ) == Product("123", "우리밀 식빵", 5900)
    assert (
        parse_card("/goods/123", "우리밀 식빵", ["5,900원~7,900원", "2,147,483,648원"])
        is None
    )


@pytest.mark.parametrize(
    "existing_id, expected", [("1", []), ("2", [Product("1", "감자", 3900)])]
)
def test_newest_page_stops_at_first_existing_product(
    monkeypatch: pytest.MonkeyPatch, existing_id: str, expected: list[Product]
) -> None:
    monkeypatch.setattr(import_kurly.time, "sleep", Mock())
    robots = Mock()
    robots.crawl_delay.return_value = None
    page = Mock(url="https://www.kurly.com/categories/907")
    page.locator.return_value.filter.return_value.evaluate_all.return_value = [
        {"path": "/goods/1", "name": "감자", "prices": ["3,900원"]},
        {"path": "/goods/2", "name": "양파", "prices": ["4,900원~"]},
        {"path": "/goods/3", "name": "대파", "prices": ["2,900원"]},
    ]

    products, reached_existing = import_kurly.read_category_page(
        page, robots, "907", 1, {existing_id}
    )

    assert reached_existing
    assert products == expected
    assert page.goto.call_args.args[0] == (
        "https://www.kurly.com/categories/907?page=1&per_page=96&sorted_type=0"
    )


def test_no_sql_insert_when_every_category_stops_immediately(tmp_path: Path) -> None:
    connection = Mock()
    save_products(connection, {"907": [], "912": []}, tmp_path)
    connection.execute.assert_not_called()


def test_empty_page_stops_category_without_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(import_kurly.time, "sleep", Mock())
    robots = Mock()
    robots.crawl_delay.return_value = None
    page = Mock(url="https://www.kurly.com/categories/919008")
    cards = page.locator.return_value.filter.return_value
    cards.count.return_value = 0

    assert import_kurly.read_category_page(
        page, robots, "919008", 2, set(), continue_past_existing=True
    ) == ([], True)
    cards.evaluate_all.assert_not_called()


def test_cli_uses_requested_start_and_page_count(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    collect_products = Mock(return_value={})
    monkeypatch.setattr(import_kurly, "collect_products", collect_products)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "import_kurly",
            "--start-page",
            "2",
            "--pages",
            "3",
            "--continue-past-existing",
            "--dry-run",
        ],
    )

    assert import_kurly.main() == 0
    collect_products.assert_called_once_with(
        list(import_kurly.CATEGORY_KEYS), 3, start_page=2, continue_past_existing=True
    )


def test_full_page_range_skips_existing_and_keeps_following_product(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(import_kurly.time, "sleep", Mock())
    robots = Mock()
    robots.crawl_delay.return_value = None
    page = Mock(url="https://www.kurly.com/categories/907")
    page.locator.return_value.filter.return_value.evaluate_all.return_value = [
        {"path": "/goods/1", "name": "감자", "prices": ["3,900원"]},
        {"path": "/goods/2", "name": "대파", "prices": ["2,900원"]},
    ]
    products, reached_existing = import_kurly.read_category_page(
        page, robots, "907", 2, {"1"}, continue_past_existing=True
    )

    assert products == [Product("2", "대파", 2900)]
    assert not reached_existing


def test_uses_real_broadcast_id_and_reuses_image_for_sql_insert(tmp_path: Path) -> None:
    (tmp_path / "06_907_unused.png").touch()
    (tmp_path / "12_907_vegetable.png").touch()
    connection = Mock()
    connection.execute.return_value.scalar_one_or_none.return_value = 12

    save_products(
        connection,
        {"907": [Product("123", "감자", 3900), Product("456", "양파", 4900)]},
        tmp_path,
    )

    assert connection.execute.call_args_list[0].args[1] == {
        "key": "KURLY_907_VEGETABLE"
    }
    sql, rows = connection.execute.call_args.args
    assert "INSERT INTO live_products" in str(sql)
    assert [row["product_key"] for row in rows] == ["kurly:12:123", "kurly:12:456"]
    assert [row["image_url"] for row in rows] == ["/api/products/images/12"] * 2


@pytest.mark.anyio
async def test_serves_image_by_exact_broadcast_prefix(tmp_path: Path) -> None:
    (tmp_path / "01_category.png").write_bytes(b"image one")
    (tmp_path / "10_category.png").write_bytes(b"image ten")
    app = create_app(Settings(live_product_image_dir=tmp_path))
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        found = await client.get("/api/products/images/1")
        missing = await client.get("/api/products/images/2")
    assert found.status_code == 200
    assert found.content == b"image one"
    assert missing.status_code == 404
