import sys
from unittest.mock import Mock

import pytest

from scripts.crawlers import import_kurly
from scripts.crawlers.import_kurly import Product, parse_card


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
        ("https:///1.jpg", None),
        ("https://image.test/1 2.jpg", None),
        ("https://[invalid/1.jpg", None),
    ],
)
def test_keeps_only_storable_image_url(image_url: str, expected: str | None) -> None:
    product = parse_card("/goods/123", "감자", ["3,900원"], image_url)
    assert product is not None
    assert product.image_url == expected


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
        list(import_kurly.CATEGORIES), 3, {}, start_page=2, continue_past_existing=True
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
