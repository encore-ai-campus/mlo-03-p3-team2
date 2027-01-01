from unittest.mock import MagicMock, Mock

import pytest

from scripts.crawlers import import_cjthemarket as crawler
from scripts.crawlers.import_cjthemarket import Product, parse_card


def test_parses_displayed_sale_price() -> None:
    assert parse_card("40189153", " CJ   product ", "45,540") == Product(
        "40189153", "CJ product", 45540
    )
    assert parse_card("40189153", "CJ product", "") is None
    product = parse_card("1", "CJ product", "900", "https://image.test/1.jpg")
    assert product is not None
    assert product.image_url == "https://image.test/1.jpg"
    assert parse_card("40189153", "CJ product", "2,147,483,648") is None


def test_collect_products_starts_at_requested_page(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from playwright import sync_api

    page = Mock()
    page.url = f"{crawler.ORIGIN}{crawler.CATEGORY_PATH}?ctgrId=0048"
    cards = page.locator.return_value.filter.return_value
    cards.evaluate_all.side_effect = [
        [("300", "3페이지 상품", "3000", "https://image.test/3.jpg")],
        [("400", "4페이지 상품", "4000", "https://image.test/4.jpg")],
    ]
    browser = MagicMock()
    browser.__enter__.return_value.chromium.launch.return_value.new_page.return_value = page
    monkeypatch.setattr(sync_api, "sync_playwright", Mock(return_value=browser))
    robots = MagicMock()
    robots.__enter__.return_value.read.return_value = b"User-agent: *\nAllow: /\n"
    monkeypatch.setattr(crawler, "urlopen", Mock(return_value=robots))
    monkeypatch.setattr(crawler.time, "sleep", Mock())
    move = Mock(return_value=True)
    monkeypatch.setattr(crawler, "move_to_page", move)

    products = crawler.collect_products(["0048"], 2, start_page=3)
    assert [product.source_id for product in products["0048"]] == ["300", "400"]
    assert [call.args[2] for call in move.call_args_list] == [2, 3, 4]
    assert cards.evaluate_all.call_count == 2

    move.return_value = False
    with pytest.raises(ValueError, match="시작 페이지 3"):
        crawler.collect_products(["0048"], 1, start_page=3)
