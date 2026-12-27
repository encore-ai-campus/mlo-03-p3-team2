from sqlalchemy import Connection, text

from scripts.crawlers.import_cjthemarket import Product, parse_card, save_products


def test_parses_displayed_sale_price() -> None:
    assert parse_card("40189153", " CJ   product ", "45,540") == Product(
        "40189153", "CJ product", 45540
    )
    assert parse_card("40189153", "CJ product", "") is None
    product = parse_card("1", "CJ product", "900", "https://image.test/1.jpg")
    assert product is not None
    assert product.image_url == "https://image.test/1.jpg"
    assert parse_card("40189153", "CJ product", "2,147,483,648") is None


def test_saves_with_cj_product_key_and_broadcast_image(conn: Connection) -> None:
    assert save_products(conn, {"0036": [Product("40189153", "Rice", 45540)]}) == 1
    assert conn.execute(
        text("""
        SELECT   p.product_key
               , p.channel_id
               , p.name
               , p.list_price
               , p.image_url
               , bp.broadcast_id
        FROM     products p
        JOIN     broadcast_products bp
        ON       bp.product_id = p.id
    """)
    ).one() == (
        "cjthemarket:17:40189153",
        13,
        "Rice",
        45540,
        "https://image.test/17",
        17,
    )
