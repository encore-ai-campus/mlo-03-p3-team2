from pathlib import Path
from unittest.mock import Mock

from app.live import import_oasis as oasis
from app.live.import_kurly import save_products


def test_oasis_parses_list_price_and_validates_identity() -> None:
    assert oasis.parse_card("141449", "  Product  A  ", "9,900\uc6d0") == oasis.Product(
        "141449", "Product A", 9900
    )
    assert oasis.parse_card("141449", "Product A", "") is None
    assert oasis.parse_card("wrong", "Product A", "9900") is None


def test_oasis_storage_uses_broadcast_key_and_actual_id(tmp_path: Path) -> None:
    (tmp_path / "37_53_hmr.png").touch()
    connection = Mock()
    connection.execute.return_value.scalar_one_or_none.return_value = 37
    save_products(
        connection,
        {"53": [oasis.Product("141449", "Product A", 9900)]},
        tmp_path,
        source="oasis",
        category_keys=oasis.CATEGORY_KEYS,
    )
    assert connection.execute.call_args_list[0].args[1] == {"key": "OASIS_53_HMR"}
    statement, rows = connection.execute.call_args.args
    assert "INSERT INTO live_products" in str(statement)
    assert rows[0]["product_key"] == "oasis:37:141449"
    assert rows[0]["price"] == 9900
    assert rows[0]["image_url"] == "/api/products/images/37"
