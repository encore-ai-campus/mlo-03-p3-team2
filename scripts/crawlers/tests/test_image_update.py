import sys
from types import ModuleType
from unittest.mock import Mock

import pytest
from sqlalchemy import Engine, text

from scripts.crawlers import (
    import_cjthemarket,
    import_kurly,
    import_oasis,
)
from scripts.crawlers.db import Database
from scripts.crawlers.storage import Product

SOURCE_IMAGE = "https://image.test/new.jpg"


@pytest.fixture
def engine(database: Database) -> Engine:
    with database.connect() as connection, connection.begin():
        for source, id_ in (
            ("kurly", 1),
            ("kurly", 2),
            ("cjthemarket", 17),
            ("oasis", 37),
        ):
            for number in (1, 2):
                product_id = connection.execute(
                    text("""
                        INSERT INTO products (product_key, channel_id, name, list_price, image_url)
                        SELECT   :key
                               , channel_id
                               , '옛 이름'
                               , 100
                               , thumbnail_url
                        FROM     broadcasts
                        WHERE    id = :id
                    """),
                    {"key": f"{source}:{id_}:{number}", "id": id_},
                ).lastrowid
                connection.execute(
                    text("""
                        INSERT INTO broadcast_products (broadcast_id, product_id, display_order)
                        VALUES (:id, :product_id, :number)
                    """),
                    {"id": id_, "product_id": product_id, "number": number},
                )
    return database.engine


def read_rows(engine: Engine) -> dict[str, tuple[str, int, str | None]]:
    with engine.connect() as connection:
        rows = connection.execute(
            text("SELECT product_key, name, list_price, image_url FROM products")
        )
        return {key: (name, price, url) for key, name, price, url in rows}


def run(
    monkeypatch: pytest.MonkeyPatch, crawler: ModuleType, category: str, *options: str
) -> int:
    monkeypatch.setattr(
        sys, "argv", ["crawler", "--category", category, "--images-only", *options]
    )
    return crawler.main()


@pytest.mark.parametrize(
    ("crawler", "category", "prefix"),
    [(import_kurly, "907", "kurly:1"), (import_cjthemarket, "0036", "cjthemarket:17")],
)
def test_changes_only_image_of_stored_products(
    engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
    crawler: ModuleType,
    category: str,
    prefix: str,
) -> None:
    before = read_rows(engine)
    products = [
        Product("1", "새 이름", 999, SOURCE_IMAGE),
        Product("2", "이미지 없음", 999),
        Product("3", "새 상품", 999, SOURCE_IMAGE),
    ]
    monkeypatch.setattr(
        crawler, "collect_products", Mock(return_value={category: products})
    )

    assert run(monkeypatch, crawler, category, "--dry-run") == 0
    assert read_rows(engine) == before
    assert run(monkeypatch, crawler, category) == 0
    assert read_rows(engine) == {
        **before,
        f"{prefix}:1": ("옛 이름", 100, SOURCE_IMAGE),
    }


def test_oasis_builds_image_urls_without_reading_lists(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    collect_products = Mock()
    monkeypatch.setattr(import_oasis, "collect_products", collect_products)

    assert run(monkeypatch, import_oasis, "53") == 0
    collect_products.assert_not_called()
    rows = read_rows(engine)
    assert rows["oasis:37:1"] == (
        "옛 이름",
        100,
        "https://oasisprodproduct.edge.naverncp.com/1/thumb/300",
    )


def test_keeps_finished_categories_when_later_one_fails(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        import_kurly,
        "collect_products",
        Mock(
            side_effect=[
                {"907": [Product("1", "감자", 1, SOURCE_IMAGE)]},
                ValueError("접근 실패"),
            ]
        ),
    )

    assert run(monkeypatch, import_kurly, "907", "--category", "908") == 1
    rows = read_rows(engine)
    assert rows["kurly:1:1"][2] == SOURCE_IMAGE
    assert rows["kurly:2:1"][2] is None


def test_rejects_test_copies(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(SystemExit):
        run(monkeypatch, import_kurly, "907", "--copies", "2")
