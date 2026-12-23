from pathlib import Path
from unittest.mock import Mock

from crawlers.import_cjthemarket import Product, parse_card, save_products


def test_parses_displayed_sale_price() -> None:
    assert parse_card("40189153", " CJ   product ", "45,540") == Product(
        "40189153", "CJ product", 45540
    )
    assert parse_card("40189153", "CJ product", "") is None
    product = parse_card("1", "CJ product", "900", "https://image.test/1.jpg")
    assert product is not None
    assert product.image_url == "https://image.test/1.jpg"
    assert parse_card("40189153", "CJ product", "2,147,483,648") is None


def test_saves_with_cj_product_key_and_broadcast_image(tmp_path: Path) -> None:
    (tmp_path / "17_0036.png").touch()
    connection = Mock()
    connection.execute.return_value.scalar_one_or_none.return_value = "CJ_RICE"
    assert (
        save_products(
            connection, {"0036": [Product("40189153", "Rice", 45540)]}, tmp_path
        )
        == 1
    )
    assert connection.execute.call_args_list[0].args[1] == {"id": 17}
    statement, rows = connection.execute.call_args.args
    assert "ON DUPLICATE KEY UPDATE" in str(statement)
    assert rows == [
        {
            "product_key": "cjthemarket:17:40189153",
            "broadcast_id": 17,
            "broadcast_key": "CJ_RICE",
            "name": "Rice",
            "price": 45540,
            "image_url": "/api/products/images/17",
        }
    ]
