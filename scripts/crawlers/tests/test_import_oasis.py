from sqlalchemy import Connection, text

from scripts.crawlers import import_oasis as oasis
from scripts.crawlers.storage import save_products


def test_oasis_parses_list_price_and_validates_identity() -> None:
    assert oasis.parse_card("141449", "  Product  A  ", "9,900\uc6d0") == oasis.Product(
        "141449", "Product A", 9900
    )
    assert oasis.parse_card("141449", "Product A", "") is None
    product = oasis.parse_card("1", "A", "900", "https://image.test/1/thumb/999")
    assert product is not None
    assert product.image_url == "https://image.test/1/thumb/300"
    assert oasis.parse_card("wrong", "Product A", "9900") is None


def test_oasis_storage_uses_broadcast_key_and_actual_id(conn: Connection) -> None:
    save_products(
        conn,
        {"53": [oasis.Product("141449", "Product A", 9900)]},
        source="oasis",
        category_keys=oasis.CATEGORY_KEYS,
    )
    assert conn.execute(
        text("SELECT product_key, list_price, image_url FROM products")
    ).one() == ("oasis:37:141449", 9900, "https://image.test/37")
    assert (
        conn.execute(text("SELECT broadcast_id FROM broadcast_products")).scalar_one()
        == 37
    )
