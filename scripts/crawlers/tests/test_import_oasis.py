from scripts.crawlers import import_oasis as oasis


def test_oasis_parses_list_price_and_validates_identity() -> None:
    assert oasis.parse_card("141449", "  Product  A  ", "9,900\uc6d0") == oasis.Product(
        "141449", "Product A", 9900
    )
    assert oasis.parse_card("141449", "Product A", "") is None
    product = oasis.parse_card("1", "A", "900", "https://image.test/1/thumb/999")
    assert product is not None
    assert product.image_url == "https://image.test/1/thumb/300"
    assert oasis.parse_card("wrong", "Product A", "9900") is None
