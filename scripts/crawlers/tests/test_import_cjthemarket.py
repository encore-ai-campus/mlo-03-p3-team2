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
